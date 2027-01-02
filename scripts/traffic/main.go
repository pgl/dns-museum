// Command traffic writes an aggregate HTML report. Run it on the log host.
package main

import (
	_ "embed"
	"encoding/json"
	"flag"
	"fmt"
	"html/template"
	"log"
	"net/url"
	"os"
	"regexp"
	"sort"
	"strconv"
	"strings"
	"time"
)

//go:embed report.html
var reportHTML string

type entry struct {
	TS      float64
	Status  int
	Size    int64
	Request struct {
		Method, URI string
		Headers     struct {
			Agent                    []string `json:"User-Agent"`
			Mode                     []string `json:"Sec-Fetch-Mode"`
			Dest                     []string `json:"Sec-Fetch-Dest"`
			Accept, Referer, Purpose []string
			SecPurpose               []string `json:"Sec-Purpose"`
		}
	}
	Response struct {
		Content []string `json:"Content-Type"`
	} `json:"resp_headers"`
}

func first(values []string) string {
	if len(values) > 0 {
		return values[0]
	}
	return ""
}

var automation = regexp.MustCompile(`(?i)bot|spider|crawl|slurp|headless|facebookexternal|meta-external|meta-web|preview|httpclient|monitor|lighthouse|synthetic|geedoshop|python|curl/|wget/|go-http|fetcher|whatsapp|compatible;`)

func (e *entry) browser() bool {
	h := &e.Request.Headers
	return first(h.Dest) == "document" && first(h.Mode) == "navigate" &&
		strings.Contains(first(h.Accept), "text/html") && first(h.Agent) != "" &&
		!strings.Contains(strings.ToLower(first(h.Purpose)+first(h.SecPurpose)), "prefetch")
}

// Never copy a client-supplied host or URL into the report.
func source(raw string) string {
	u, err := url.Parse(raw)
	if err != nil || u.Hostname() == "" {
		return "No referrer"
	}
	host := strings.ToLower(u.Hostname())
	for _, s := range []struct{ domain, label string }{
		{"dns.museum", "Museum links"}, {"google.com", "Google"}, {"bing.com", "Bing"},
		{"duckduckgo.com", "DuckDuckGo"}, {"yahoo.com", "Yahoo"}, {"brave.com", "Brave"},
		{"reddit.com", "Reddit"}, {"news.ycombinator.com", "Hacker News"}, {"github.com", "GitHub"}, {"t.co", "X / Twitter"},
	} {
		if host == s.domain || strings.HasSuffix(host, "."+s.domain) {
			return s.label
		}
	}
	return "Other sites"
}

type page struct{ URL, Title string }
type counts struct {
	Requests, Views, Exhibits, HTML, Automated, Missing, Errors int
	InternalMissing                                             int
	Bytes                                                       int64
}
type bucket struct {
	counts
	Label, Detail string
}
type rank struct {
	Title, URL string
	N          int
}
type period struct {
	ID, Label, Dates string
	counts
	Buckets        []bucket
	Pages, Sources []rank
	Gaps           []string
	pages, sources map[string]int
}
type report struct {
	Stamp   string
	Periods []*period
	Bad     int
	Last    time.Time
	Stale   bool
	catalog map[string]page
	today   time.Time
}

func newReport(now time.Time, catalog []page) *report {
	now = now.UTC()
	r := &report{Stamp: now.Format("2 Jan 2006, 15:04 UTC"), today: now.Truncate(24 * time.Hour), catalog: map[string]page{}}
	for _, p := range catalog {
		r.catalog[strings.TrimSuffix(p.URL, "/")] = p
	}
	for _, n := range []int{30, 7, 0} {
		p := &period{ID: strconv.Itoa(n), Label: fmt.Sprintf("%d days", n), pages: map[string]int{}, sources: map[string]int{}}
		if n == 0 {
			p.Label = "Today"
			p.Dates = now.Format("2 Jan 2006, 00:00 to 15:04 UTC")
			for i := 0; i <= now.Hour(); i++ {
				p.Buckets = append(p.Buckets, bucket{Label: fmt.Sprintf("%02d", i), Detail: fmt.Sprintf("%02d:00 UTC", i)})
			}
		} else {
			start := r.today.AddDate(0, 0, -n)
			p.Dates = start.Format("2 Jan 2006") + " to " + r.today.AddDate(0, 0, -1).Format("2 Jan 2006") + " UTC"
			for i := 0; i < n; i++ {
				d := start.AddDate(0, 0, i)
				p.Buckets = append(p.Buckets, bucket{Label: d.Format("2 Jan"), Detail: d.Format("Mon, 2 Jan")})
			}
		}
		r.Periods = append(r.Periods, p)
	}
	return r
}

func (r *report) consume(line []byte) {
	var e entry
	if json.Unmarshal(line, &e) != nil || e.TS <= 0 || e.Request.Method == "" || e.Status == 0 {
		r.Bad++
		return
	}
	t := time.Unix(int64(e.TS), 0).UTC()
	if t.After(r.Last) {
		r.Last = t
	}
	age := int(r.today.Sub(t.Truncate(24*time.Hour)) / (24 * time.Hour))
	if age < 0 || age > 30 {
		return
	}
	mime, _, _ := strings.Cut(first(e.Response.Content), ";")
	html := e.Status == 200 && e.Request.Method == "GET" && strings.EqualFold(strings.TrimSpace(mime), "text/html")
	bot := html && automation.MatchString(first(e.Request.Headers.Agent))
	view := html && !bot && e.browser()
	var path, ref string
	if view {
		path, _, _ = strings.Cut(e.Request.URI, "?")
		path = strings.TrimSuffix(strings.TrimSuffix(path, "/index.html"), "/")
	}
	if view || e.Status == 404 {
		ref = source(first(e.Request.Headers.Referer))
	}
	exhibit := strings.HasPrefix(path, "/exhibits/")
	for _, p := range r.Periods {
		i := len(p.Buckets) - age
		if p.ID == "0" {
			if age != 0 {
				continue
			}
			i = t.Hour()
		}
		if i < 0 || i >= len(p.Buckets) {
			continue
		}
		for _, c := range []*counts{&p.counts, &p.Buckets[i].counts} {
			c.Requests++
			c.Bytes += e.Size
			if e.Status == 404 {
				c.Missing++
				if ref == "Museum links" {
					c.InternalMissing++
				}
			}
			if e.Status >= 500 {
				c.Errors++
			}
			if html {
				c.HTML++
			}
			if bot {
				c.Automated++
			}
			if view {
				c.Views++
			}
			if exhibit {
				c.Exhibits++
			}
		}
		if view {
			p.sources[ref]++
			if exhibit {
				p.pages[path]++
			}
		}
	}
}

func ranking(items map[string]int, catalog map[string]page) []rank {
	var out []rank
	for key, n := range items {
		if catalog == nil {
			out = append(out, rank{Title: key, N: n})
			continue
		}
		if p, ok := catalog[key]; ok {
			out = append(out, rank{Title: p.Title, URL: "https://dns.museum" + p.URL, N: n})
		}
	}
	sort.Slice(out, func(i, j int) bool {
		if out[i].N == out[j].N {
			return out[i].Title < out[j].Title
		}
		return out[i].N > out[j].N
	})
	return out
}

func (r *report) finish(now time.Time) error {
	if r.Last.IsZero() {
		return fmt.Errorf("no valid records, check Caddy log format and permissions")
	}
	for _, p := range r.Periods {
		p.Pages = ranking(p.pages, r.catalog)
		p.Sources = ranking(p.sources, nil)
		for _, b := range p.Buckets {
			if b.Requests == 0 {
				p.Gaps = append(p.Gaps, b.Detail)
			}
		}
	}
	if r.Last.Before(r.today.AddDate(0, 0, -30)) {
		return fmt.Errorf("no recent records, last request at %s, check Caddy logging", r.Last.Format(time.RFC3339))
	}
	r.Stale = now.Sub(r.Last) > time.Hour
	return nil
}

func number(n int) string {
	s := strconv.Itoa(n)
	for i := len(s) - 3; i > 0; i -= 3 {
		s = s[:i] + "," + s[i:]
	}
	return s
}

var stats = template.Must(template.New("stats").Funcs(template.FuncMap{
	"num": number, "mb": func(n int64) string { return number(int(n / 1000000)) },
	"pct": func(n, total int) string {
		if total == 0 {
			return "0"
		}
		if n > 0 && n*100 < total {
			return "<1"
		}
		return strconv.Itoa((100*n + total/2) / total)
	},
	"avg": func(n, d int) string { return strconv.FormatFloat(float64(n)/float64(d), 'f', 1, 64) },
}).Parse(reportHTML))

func main() {
	log.SetFlags(0)
	dir := flag.String("logs", "/var/log/caddy", "museum access log directory")
	index := flag.String("index", "/var/www/dns.museum/site-static/museum-search.json", "published search index")
	flag.Parse()
	data, err := os.ReadFile(*index)
	if err != nil {
		log.Fatal(err)
	}
	var catalog []page
	if err = json.Unmarshal(data, &catalog); err != nil || len(catalog) == 0 {
		log.Fatalf("check published pages in %s: empty or invalid index", *index)
	}
	now := time.Now().UTC()
	r := newReport(now, catalog)
	if err = readLogs(*dir, r.consume); err != nil {
		log.Fatal(err)
	}
	if err = r.finish(now); err != nil {
		log.Fatal(err)
	}
	if r.Bad > 0 {
		log.Printf("Skipped %d invalid log records. Check Caddy JSON logs in %s.", r.Bad, *dir)
	}
	if r.Stale {
		log.Printf("Last request at %s. Check Caddy logging if this is unexpected.", r.Last.Format(time.RFC3339))
	}
	for _, p := range r.Periods {
		if len(p.Gaps) > 0 {
			log.Printf("Check log coverage for %s: no records for %s", p.Label, strings.Join(p.Gaps, ", "))
		}
	}
	if err = stats.Execute(os.Stdout, r); err != nil {
		log.Fatal(err)
	}
}
