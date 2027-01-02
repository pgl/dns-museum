# Build and deploy

The public site is static. It needs Python 3 to build and a static web server to serve the result. PHP and the web-based curator editor are no longer used.

## Edit content

Each exhibit is a Markdown file in `content/exhibits`. Its filename determines its permanent URL. For example, `html-over-dns.md` is served at `/exhibits/html-over-dns`. Keep the existing front matter fields. Only exhibits with `status: published` appear on the site, in search, in the RSS feed, and in the sitemap.

Original uploaded images are kept in `content/uploads`. A build copies only images referenced by published exhibits, plus their existing thumbnails. Where available, a 480-pixel WebP and a display-sized WebP in `content/uploads/thumbnails` are served responsively; the original remains available at full size. Body-image WebP display versions use a hash of the original file in their names, so a changed original cannot use a stale derivative. Keep image sources and attribution in the exhibit.

## Build

Build into a new directory. The command fails if the destination already exists, to avoid replacing files accidentally.

```sh
python3 scripts/build.py --output-dir dist
```

The generated directory contains HTML, the search index, sitemap, and required assets. CSS and JavaScript use content-versioned URLs. The production Caddy configuration in `caddy/dns-museum.caddy.conf` caches versioned code and gives images a shorter cache lifetime.

The builder selects six published exhibits with previews for the current UTC date. It advances six places each day through a stable order. All visitors receive the same static HTML, including visitors who disable JavaScript. Rebuild the full site when exhibits or previews change.

The homepage and collection count all published exhibits, including those without a preview. Each has one entry in `search-index.json` and one item in `rss.xml`. The feed uses the exhibit's `updated` date, newest first. Entries without a valid date appear last and omit `pubDate`.

Quick search (`museum-search.json`) and `sitemap.xml` also include site and category pages. Count only paths beginning with `/exhibits/` when comparing totals. Run `python3 -B -m unittest discover -s scripts` before deployment. Caddy asks browsers to revalidate pages, search indexes, the feed, and the sitemap on each request so they pick up the latest build.

## Preview locally

With Caddy installed, run this from the repository root after building `dist`:

```sh
caddy run --config caddy/local.Caddyfile
```

Open `http://127.0.0.1:8081`. The preview listens on the loopback interface and maps extensionless exhibit URLs to their static pages. Do not use the old PHP front controller or publish `content/` directly.

## Deploy

Review and commit changes, then push the deployed commit to GitHub. Build from the reviewed commit and the current editorial content. Confirm that all published exhibits and referenced uploads are present. Back up editorial content before any change to it.

### Check the exhibit DNS records before switching sites

On escher, run the full build from the reviewed checkout. Use a fresh output directory for each release. The build needs `dig` and TCP port 53 access to both authoritative nameservers.

```sh
cd /var/www/dns.museum/source
python3 -I scripts/build.py --check-dns --content-dir ../content/exhibits --uploads-dir ../content/uploads --output-dir "../site-$(git rev-parse --short HEAD)"
```

Full builds that use `/var/www/dns.museum/content/exhibits` always run the check, even if you omit `--check-dns`. Use the flag to check a build elsewhere. Local previews and the daily `--home-only` refresh work offline by default.

The check compares the staged exhibit pages and `search-index.json` with the public `exhibit.dns.museum` zone on both ns1.domainintelligence.uk and ns2.domainintelligence.uk. Each published exhibit needs an explicit A record matching the wildcard, a TXT record matching its summary, and a URI record with priority 10, weight 1, and its canonical HTTPS URL. The two servers must agree on the wildcard address. The check ignores zone administration records and the delegated certificate challenge.

Update DNS for additions, removals, renames, and summary changes before the final build. Wait for both servers to serve the new records. If a transfer fails or a record is missing, extra, or incorrect, the build exits with an error and does not create the release directory. Check the reported server and record, correct the zone or transfer problem, and rebuild. The check never writes DNS records.

### Switch and verify the site

Serve only the generated directory, with HTTPS, compression, and a static file server. Route extensionless exhibit URLs to their `index.html` files without changing their paths. Do not enable PHP for the museum. Deploy to a fresh directory and switch the web server to it after validation. Confirm the home page, categories, exhibit pages, search index, uploaded images, and missing-page responses after the switch. Keep the existing content and uploads outside the public web root.

After switching sites, run the same check against the live directory.

```sh
cd /var/www/dns.museum/source
python3 -I scripts/check_exhibit_dns.py ../site-static
```

## Daily homepage refresh on escher

`dns-museum-homepage.timer` runs at midnight UTC and catches up after downtime.
The service runs as `pgl` and uses the deployed builder, the editorial files in
`/var/www/dns.museum/content`, and the existing static site. The `--home-only`
option replaces `site-static/index.html` atomically. Caddy serves the new file
without a reload.

After deploying the matching build, install or update the units from the reviewed checkout.

```sh
cd /var/www/dns.museum/source
sudo -n systemd-analyze verify systemd/dns-museum-homepage.{service,timer}
sudo -n install -m 0644 systemd/dns-museum-homepage.{service,timer} /etc/systemd/system/
sudo -n systemctl daemon-reload
sudo -n systemctl enable --now dns-museum-homepage.timer
sudo -n systemctl start dns-museum-homepage.service
systemctl list-timers --all dns-museum-homepage.timer
```

If a refresh fails, the previous homepage stays in place. Check the service log
for the failing path or input. Correct the problem, run a full deployment if the
published files have changed, and start the service again. Verify the six links
and images on the homepage.

```sh
sudo -n journalctl -u dns-museum-homepage.service -n 25 --no-pager
```

Before reverting to a builder without `--home-only`, disable the timer with
`sudo -n systemctl disable --now dns-museum-homepage.timer`.

## Exhibit hostnames

Exhibit hostnames redirect to the page whose slug is the first DNS label. The
wildcard HTTPS certificate is managed by Certbot with the RFC 2136 plugin. Its
DNS challenge uses the separately delegated `_acme-challenge.exhibit.dns.museum`
zone, with a key limited to TXT records at that name. Install the reviewed `scripts/install-exhibit-certificate.sh` as the root-owned
`/etc/letsencrypt/renewal-hooks/deploy/dns-museum-exhibit` hook. After renewal,
it installs the certificate for Caddy, signals Caddy to reload, and checks the
certificate served on loopback. Check the Certbot and Caddy logs for failures.
Keep the Certbot timer, credentials, DNS delegation, and both authoritative
nameservers working. Check certificate renewal and Caddy after changes to them.
Publicly trusted TLS certificates currently use conventional cryptography;
post-quantum certificate signatures are not available in this setup.

The wildcard address does not apply to a name that already has TXT or URI
records. When adding or updating those records, also add an A record for each
exhibit name, using the same address as the wildcard. The helper
`scripts/exhibit_zone_addresses.py` adds missing addresses and advances the
zone serial in a text zone supplied on standard input. It expects fully qualified owners with explicit TTLs, as in the current exhibit zone. Pass `--address` and a
`--serial` greater than the serials served by both authoritative nameservers.
Validate the result with `named-checkzone` before installation, reload BIND,
and check both servers and a validating resolver. Preserve existing records.

## Private traffic report

On the owner's Mac, double-click `scripts/refresh-traffic.command` to refresh
and open the report. The shortcut uses the existing SSH connection to escher.
Use `scripts/refresh-traffic.command --save-only` to skip opening the browser.
The local copy is `private-reports/dns-museum-traffic.html`. It works offline
and stays unchanged until the next successful refresh. Use Cmd+K in the report
to find sections and exhibits.

The command runs the Go program under `source/scripts/traffic` on escher.
It needs Go 1.22 or later, the live museum search index, and read access to
the active and rotated museum Caddy logs. It uses only the standard library.
Only aggregate HTML comes back over SSH. Keep the report out of the web root,
public search, sitemap, and Git. There is no public statistics route.

For a report-only change, test the program with `cd scripts/traffic && go test ./...`,
fast-forward the source checkout to the reviewed merge, and verify a refresh.
The report reads the existing site. No public rebuild or Caddy reload is needed.
Check the timestamp, reporting dates, empty intervals, and any warnings before
using the totals. If refresh fails, check access to the named log or index and
retry after log rotation finishes.
