package main

import (
	"encoding/json"
	"strings"
	"testing"
	"time"
)

func caddyRecord(ts time.Time, method, uri string, status int, content, agent, mode, dest, accept, referer, purpose string, size int64) []byte {
	raw := map[string]any{
		"ts": float64(ts.Unix()), "status": status, "size": size,
		"request": map[string]any{
			"method": method, "uri": uri,
			"headers": map[string]any{
				"User-Agent": []string{agent}, "Sec-Fetch-Mode": []string{mode},
				"Sec-Fetch-Dest": []string{dest}, "Accept": []string{accept},
				"Referer": []string{referer}, "Purpose": []string{purpose},
			},
		},
		"resp_headers": map[string]any{"Content-Type": []string{content}},
	}
	b, err := json.Marshal(raw)
	if err != nil {
		panic(err)
	}
	return b
}

func TestNewReportUTCWindowsAndMidnight(t *testing.T) {
	now := time.Date(2027, 1, 2, 0, 15, 0, 0, time.FixedZone("local", -7*3600))
	r := newReport(now, nil)
	if r.today.Location() != time.UTC || r.today.Format(time.RFC3339) != "2027-01-02T00:00:00Z" {
		t.Fatalf("today = %s", r.today)
	}
	if len(r.Periods) != 3 || len(r.Periods[0].Buckets) != 30 || len(r.Periods[1].Buckets) != 7 || len(r.Periods[2].Buckets) != 8 {
		t.Fatalf("window buckets = %d, %d, %d", len(r.Periods[0].Buckets), len(r.Periods[1].Buckets), len(r.Periods[2].Buckets))
	}
	if !strings.Contains(r.Periods[2].Dates, "07:15 UTC") {
		t.Fatalf("today dates = %q", r.Periods[2].Dates)
	}

	r.consume(caddyRecord(time.Date(2027, 1, 2, 0, 0, 0, 0, time.UTC), "GET", "/", 200, "text/html", "Mozilla/5.0", "navigate", "document", "text/html", "", "", 20))
	r.consume(caddyRecord(time.Date(2027, 1, 1, 23, 59, 59, 0, time.UTC), "GET", "/", 200, "text/html", "Mozilla/5.0", "navigate", "document", "text/html", "", "", 20))
	if r.Periods[2].Buckets[0].Requests != 1 || r.Periods[2].Requests != 1 {
		t.Fatal("midnight request was not assigned to today's first UTC bucket")
	}
	if r.Periods[0].Buckets[29].Requests != 1 || r.Periods[1].Buckets[6].Requests != 1 {
		t.Fatal("prior UTC date was not assigned to the final historical bucket")
	}
}

func TestConsumeClassificationAndCanonicalExhibit(t *testing.T) {
	now := time.Date(2027, 1, 2, 12, 30, 0, 0, time.UTC)
	r := newReport(now, []page{{URL: "/exhibits/example", Title: "Example exhibit"}})
	base := func(uri, agent, dest, purpose string, status int, content string) []byte {
		return caddyRecord(now.Add(-time.Minute), "GET", uri, status, content, agent, "navigate", dest, "text/html,*/*", "https://evil.example/path?secret=token", purpose, 100)
	}
	r.consume(base("/exhibits/example/index.html?campaign=private", "Mozilla/5.0", "document", "", 200, "text/html; charset=utf-8"))
	r.consume(base("/exhibits/example", "Googlebot/2.1", "document", "", 200, "text/html"))
	r.consume(caddyRecord(now, "GET", "/exhibits/example/image.png", 200, "image/png", "Mozilla/5.0", "no-cors", "image", "*/*", "", "", 100))
	r.consume(base("/exhibits/example", "Mozilla/5.0", "document", "prefetch", 200, "text/html"))
	r.consume(caddyRecord(now, "GET", "/exhibits/example", 404, "text/html", "Mozilla/5.0", "navigate", "document", "text/html", "", "", 100))
	r.consume(caddyRecord(now, "GET", "/exhibits/example", 503, "text/html", "Mozilla/5.0", "navigate", "document", "text/html", "", "", 100))
	if err := r.finish(now); err != nil {
		t.Fatal(err)
	}
	p := r.Periods[2]
	if p.Requests != 6 || p.HTML != 3 || p.Automated != 1 || p.Views != 1 || p.Exhibits != 1 || p.Missing != 1 || p.Errors != 1 {
		t.Fatalf("counts = %+v", p.counts)
	}
	if len(p.Pages) != 1 || p.Pages[0].URL != "https://dns.museum/exhibits/example" || p.Pages[0].N != 1 {
		t.Fatalf("canonical pages = %+v", p.Pages)
	}
	if len(p.Sources) != 1 || p.Sources[0].Title != "Other sites" || strings.Contains(p.Sources[0].Title, "evil.example") || strings.Contains(p.Sources[0].Title, "token") {
		t.Fatalf("referrer privacy = %+v", p.Sources)
	}
}

func TestMalformedStaleAndMissingCoverage(t *testing.T) {
	now := time.Date(2027, 1, 2, 12, 0, 0, 0, time.UTC)
	r := newReport(now, nil)
	r.consume([]byte("not json"))
	r.consume([]byte(`{"ts":1,"status":200}`))
	if r.Bad != 2 {
		t.Fatalf("bad records = %d", r.Bad)
	}
	if err := r.finish(now); err == nil || !strings.Contains(err.Error(), "no valid records") {
		t.Fatalf("finish with no valid records = %v", err)
	}

	r.consume(caddyRecord(now.Add(-31*24*time.Hour), "GET", "/", 200, "text/html", "Mozilla/5.0", "navigate", "document", "text/html", "", "", 1))
	if err := r.finish(now); err == nil || !strings.Contains(err.Error(), "last request") {
		t.Fatalf("stale log finish = %v", err)
	}
	if r.Periods[0].Requests != 0 || r.Periods[1].Requests != 0 || r.Periods[2].Requests != 0 {
		t.Fatal("stale record entered a reporting window")
	}
	if len(r.Periods[0].Gaps) != 30 || len(r.Periods[1].Gaps) != 7 || len(r.Periods[2].Gaps) != 13 {
		t.Fatalf("missing coverage gaps = %d, %d, %d", len(r.Periods[0].Gaps), len(r.Periods[1].Gaps), len(r.Periods[2].Gaps))
	}
}

func TestPrivateReportWithQuietHours(t *testing.T) {
	now := time.Date(2027, 1, 2, 12, 0, 0, 0, time.UTC)
	r := newReport(now, []page{{URL: "/exhibits/test", Title: "Test <script> & title"}})
	for _, status := range []int{200, 404} {
		r.consume(caddyRecord(now.Add(-2*time.Hour), "GET", "/exhibits/test?private=value", status, "text/html", "Mozilla/5.0", "navigate", "document", "text/html", "https://dns.museum/secret", "", 100))
	}
	if err := r.finish(now); err != nil || !r.Stale || r.Periods[2].InternalMissing != 1 {
		t.Fatalf("quiet hours or internal 404 missing: %v", err)
	}
	var out strings.Builder
	if err := stats.Execute(&out, r); err != nil {
		t.Fatal(err)
	}
	for _, want := range []string{"The last request was at", "Test &lt;script&gt; &amp; title", "https://dns.museum/exhibits/test", "Museum traffic statistics"} {
		if !strings.Contains(out.String(), want) {
			t.Errorf("missing %q", want)
		}
	}
	for _, s := range []string{"private=value", "/secret", "Mozilla/5.0", "Test <script>", "ZgotmplZ"} {
		if strings.Contains(out.String(), s) {
			t.Errorf("unsafe or unexpected %q in report", s)
		}
	}
}
