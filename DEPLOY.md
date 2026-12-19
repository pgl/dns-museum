# Build and deploy

The public site is static. It needs Python 3 to build and a static web server to serve the result. PHP and the web-based curator editor are no longer used.

## Edit content

Each exhibit is a Markdown file in `content/exhibits`. Its filename is its permanent URL: `html-over-dns.md` is served at `/exhibits/html-over-dns`. Keep the existing front matter fields. Set `status: draft` to exclude an exhibit from the public build, search index, and sitemap.

Original uploaded images are kept in `content/uploads`. A build copies only images referenced by published exhibits, plus their existing thumbnails. Where available, a 480-pixel WebP and a display-sized WebP in `content/uploads/thumbnails` are served responsively; the original remains available at full size. Body-image WebP display versions use a hash of the original file in their names, so a changed original cannot use a stale derivative. Keep image sources and attribution in the exhibit.

## Build

Build into a new directory. The command fails if the destination already exists, to avoid replacing files accidentally.

```sh
python3 scripts/build.py --output-dir dist
```

The generated directory contains HTML, the search index, sitemap, and required assets. CSS and JavaScript use content-versioned URLs. The production Caddy configuration in `caddy/dns-museum.caddy.conf` caches versioned code and gives images a shorter cache lifetime.

The homepage selects six published exhibits with preview images when the page loads. The selection changes at midnight UTC. The browser uses the same order for all visitors, so there is no daily build or scheduled job. Rebuild the site when exhibits or previews change. Visitors who disable JavaScript see a fixed selection.

## Preview locally

With Caddy installed, run this from the repository root after building `dist`:

```sh
caddy run --config caddy/local.Caddyfile
```

Open `http://127.0.0.1:8081`. The preview listens on the loopback interface and maps extensionless exhibit URLs to their static pages. Do not use the old PHP front controller or publish `content/` directly.

## Deploy

Review and commit changes, then push the deployed commit to GitHub. Build from the reviewed commit and the current editorial content. Confirm that all published exhibits and referenced uploads are present. Back up editorial content before any change to it.

Serve only the generated directory, with HTTPS, compression, and a static file server. Route extensionless exhibit URLs to their `index.html` files without changing their paths. Do not enable PHP for the museum. Deploy to a fresh directory and switch the web server to it after validation. Confirm the home page, categories, exhibit pages, search index, uploaded images, and missing-page responses after the switch. Keep the existing content and uploads outside the public web root.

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
