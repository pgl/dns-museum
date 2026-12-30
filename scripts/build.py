#!/usr/bin/env python3
"""Build the DNS Museum's static public pages from content/exhibits Markdown."""

from __future__ import annotations

import argparse
import hashlib
import html
import json
import os
import re
import shutil
import subprocess
import sys
import tempfile
from datetime import date, datetime, timezone
from email.utils import format_datetime
from html.parser import HTMLParser
from pathlib import Path
from urllib.parse import urlparse
from xml.sax.saxutils import escape as xml_escape


ROOT = Path(__file__).resolve().parents[1]
PRODUCTION_EXHIBITS = Path("/var/www/dns.museum/content/exhibits")
DEFAULT_DESCRIPTION = "The DNS Museum is a field guide to unusual uses of the Domain Name System."
TXT_SUMMARY = "List all exhibits with a DNS zone transfer (AXFR). Use dig or nslookup to read TXT summaries and find exhibit links in URI records."
COLLECTION_SUMMARY = "Browse all DNS Museum exhibits in alphabetical order."
CATEGORIES_SUMMARY = "Browse the exhibits by the way they use DNS."
ABOUT_SUMMARY = "Learn how Peter Lowe’s talk about unusual uses of DNS became the DNS Museum."
BASE_CATEGORIES = ["Traceroutes", "DNS over something else", "Tools and toys", "Tunnelling", "Other things"]
CATEGORY_SUMMARIES = {
    "Traceroutes": "The names and IP addresses at each hop spell out lyrics, tell stories, or draw pictures.",
    "DNS over something else": "Unusual ways to look up names or share DNS records, from chat apps to amateur radio.",
    "Tools and toys": "Look up airport details, check your public IP, play games, or explore other DNS-powered experiments.",
    "Tunnelling": "Move files, run commands, or carry network traffic through DNS queries and answers.",
    "Other things": "Dotless domain names, audio sent over DNS, and the story of a broken DNSSEC mug.",
}
FEATURED_EXHIBITS = (
    "doom-over-dns", "ftp-over-dns", "catdns",
    "dns-over-phone", "ipv6-hop-expansion", "llm-over-dns",
)
CATEGORY_COVERS = {
    "Traceroutes": "euro-2020-traceroute",
    "DNS over something else": "dns-over-twitter",
    "Tools and toys": "doom-over-dns-2",
    "Tunnelling": "vpn-over-dns",
    "Other things": "dns-contacts-database",
}
UPLOAD_URL = "/static/images/uploads/"
UPLOADS_DIR = Path("content/uploads")
UPLOAD_RE = re.compile(r"\A(?:body/|thumbnails/)?[a-z0-9-]+\.(?:jpg|png|webp)\Z")


def esc(value: object) -> str:
    return html.escape(str(value), quote=True)


def image_dimensions(path: Path) -> tuple[int, int] | None:
    """Read common raster image dimensions without an image library dependency."""
    try:
        with path.open("rb") as image:
            header = image.read(32)
            if header.startswith(b"\x89PNG\r\n\x1a\n") and len(header) >= 24:
                width, height = int.from_bytes(header[16:20], "big"), int.from_bytes(header[20:24], "big")
                return (width, height) if width and height else None
            if header[:4] == b"RIFF" and header[8:12] == b"WEBP":
                kind = header[12:16]
                if kind == b"VP8X" and len(header) >= 30:
                    width = 1 + int.from_bytes(header[24:27], "little")
                    height = 1 + int.from_bytes(header[27:30], "little")
                    return width, height
                if kind == b"VP8 " and len(header) >= 30 and header[23:26] == b"\x9d\x01\x2a":
                    width = int.from_bytes(header[26:28], "little") & 0x3FFF
                    height = int.from_bytes(header[28:30], "little") & 0x3FFF
                    return (width, height) if width and height else None
                if kind == b"VP8L" and len(header) >= 25 and header[20] == 0x2F:
                    bits = int.from_bytes(header[21:25], "little")
                    return (1 + (bits & 0x3FFF), 1 + ((bits >> 14) & 0x3FFF))
            if header[:2] == b"\xff\xd8":
                image.seek(2)
                while True:
                    marker_start = image.read(1)
                    if not marker_start:
                        break
                    if marker_start != b"\xff":
                        continue
                    marker = image.read(1)
                    while marker == b"\xff":
                        marker = image.read(1)
                    if not marker or marker in (b"\xd8", b"\xd9"):
                        continue
                    length_bytes = image.read(2)
                    if len(length_bytes) != 2:
                        break
                    length = int.from_bytes(length_bytes, "big")
                    if marker[0] in {0xC0, 0xC1, 0xC2, 0xC3, 0xC5, 0xC6, 0xC7, 0xC9, 0xCA, 0xCB, 0xCD, 0xCE, 0xCF}:
                        data = image.read(5)
                        if len(data) == 5:
                            height, width = int.from_bytes(data[1:3], "big"), int.from_bytes(data[3:5], "big")
                            return (width, height) if width and height else None
                        break
                    image.seek(length - 2, os.SEEK_CUR)
    except OSError:
        return None
    return None


def image_sizes(url: str, dimensions: dict[str, tuple[int, int]]) -> str:
    size = dimensions.get(url)
    return f' width="{size[0]}" height="{size[1]}"' if size else ""


def upload_webp_urls(url: str, uploads_dir: Path) -> list[tuple[str, int]]:
    if not url.startswith(UPLOAD_URL):
        return []
    rel = url[len(UPLOAD_URL):]
    path = Path(rel)
    if path.parent != Path(".") or path.suffix.lower() not in {".png", ".jpg", ".webp"}:
        return []
    candidates = [f"thumbnails/{path.stem}.webp", f"thumbnails/{path.stem}-1280.webp"]
    found: list[tuple[str, int]] = []
    for derivative in candidates:
        size = image_dimensions(uploads_dir / derivative)
        if size:
            found.append((UPLOAD_URL + derivative, size[0]))
    return found


def body_webp_url(url: str, uploads_dir: Path) -> tuple[str, int, int] | None:
    if not url.startswith(UPLOAD_URL):
        return None
    rel = Path(url[len(UPLOAD_URL):])
    if rel.parent != Path("body") or rel.suffix.lower() not in {".png", ".jpg"}:
        return None
    source = uploads_dir / rel
    if not source.is_file():
        return None
    version = hashlib.blake2s(source.read_bytes(), digest_size=6).hexdigest()
    filename = f"{rel.stem}-{version}.webp"
    derivative = uploads_dir / "body" / filename
    size = image_dimensions(derivative)
    return (UPLOAD_URL + f"body/{filename}", size[0], size[1]) if size else None


def parse_entry(path: Path) -> dict[str, object]:
    text = path.read_text(encoding="utf-8")
    match = re.match(r"\A---\r?\n(.*?)\r?\n---\r?\n?(.*)\Z", text, re.S)
    if not match:
        raise ValueError(f"Invalid Markdown front matter in {path.name}.")
    entry: dict[str, object] = {
        "slug": path.stem, "title": "", "summary": "", "category": "", "tags": [],
        "image": "", "source": "", "status": "draft", "updated": "", "body": match.group(2).strip(),
    }
    for line in match.group(1).splitlines():
        key, _, value = line.partition(":")
        key, value = key.strip(), value.strip()
        if key == "tags":
            entry["tags"] = [tag.strip() for tag in value.split(",") if tag.strip()]
        elif key == "slug" and value != path.stem:
            raise ValueError(f"Slug {value!r} in {path.name} must match the filename.")
        elif key in entry:
            entry[key] = value
    if not entry["title"]:
        raise ValueError(f"Exhibit has no title: {path.name}.")
    if not re.fullmatch(r"[a-z0-9]+(?:-[a-z0-9]+)*", str(entry["slug"])):
        raise ValueError(f"Invalid exhibit path in {path.name}.")
    return entry


def safe_url(value: str) -> bool:
    parts = urlparse(value)
    return not parts.scheme or parts.scheme.lower() in {"http", "https", "mailto"}


def render_inline(source: str, body_responsive: dict[str, tuple[str, int, int]] | None = None) -> str:
    body_responsive = body_responsive or {}
    value = esc(source)

    def image(match: re.Match[str]) -> str:
        alt, raw_url, width = match.group(1), match.group(2), match.group(3) or "100"
        url = html.unescape(raw_url)
        parsed = urlparse(url)
        if not ((not parsed.scheme and url.startswith("/") and not url.startswith("//")) or parsed.scheme.lower() in {"http", "https"}):
            return match.group(0)
        derivative = body_responsive.get(parsed.path) if not parsed.scheme and not parsed.netloc else None
        dimensions = f' width="{derivative[1]}" height="{derivative[2]}"' if derivative else ""
        image = (f'<img class="body-image body-image-size-{width}" data-width="{width}" src="{esc(url)}" alt="{alt}"{dimensions} loading="lazy">')
        if derivative:
            derivative_url, derivative_width, _ = derivative
            image = (f'<picture><source type="image/webp" srcset="{esc(derivative_url)} {derivative_width}w">'
                     f'{image}</picture>')
        return (f'<a class="full-size-image-link" href="{esc(url)}" aria-label="View full-size image: {alt}">'
                f'{image}</a>')

    value = re.sub(r"!\[([^\]]*)\]\(([^)\s]+)\)(?:\{width=(25|50|75|100)%\})?", image, value)

    def link(match: re.Match[str]) -> str:
        label, raw_url = match.group(1), match.group(2)
        url = html.unescape(raw_url)
        return f'<a href="{esc(url)}" rel="noopener noreferrer">{label}</a>' if safe_url(url) else label

    value = re.sub(r"\[([^\]]+)\]\(([^\s)]+)\)", link, value)

    def inline_code(match: re.Match[str]) -> str:
        text = match.group(1)
        marker = " data-copy-command" if text.startswith(("dig ", "nslookup ")) else ""
        return f"<code{marker}>{text}</code>"

    value = re.sub(r"`([^`]+)`", inline_code, value)
    value = re.sub(r"\*\*\*([^*]+)\*\*\*", r"<strong><em>\1</em></strong>", value)
    value = re.sub(r"\*\*([^*]+)\*\*", r"<strong>\1</strong>", value)
    return re.sub(r"\*([^*]+)\*", r"<em>\1</em>", value)


def render_markdown(markdown: str, body_responsive: dict[str, tuple[str, int, int]] | None = None) -> str:
    output: list[str] = []
    in_list = False
    lines = iter(markdown.splitlines())
    for raw in lines:
        line = raw.strip()
        if line.startswith("```"):
            if in_list:
                output.append("</ul>")
                in_list = False
            code = []
            for code_line in lines:
                if code_line.strip().startswith("```"):
                    break
                code.append(esc(code_line))
            output.append("<pre><code>" + "\n".join(code) + "</code></pre>")
            continue
        if not line:
            if in_list:
                output.append("</ul>")
                in_list = False
            continue
        heading = re.match(r"^(#{1,3}) (.*)$", line)
        if heading:
            if in_list:
                output.append("</ul>")
                in_list = False
            level = len(heading.group(1))
            output.append(f"<h{level}>{render_inline(heading.group(2), body_responsive)}</h{level}>")
        elif line.startswith("- "):
            if not in_list:
                output.append("<ul>")
                in_list = True
            output.append(f"<li>{render_inline(line[2:], body_responsive)}</li>")
        else:
            if in_list:
                output.append("</ul>")
                in_list = False
            output.append(f"<p>{render_inline(line, body_responsive)}</p>")
    if in_list:
        output.append("</ul>")
    return "\n".join(output)


def section_anchor(category: str) -> str:
    label = "DNS over" if category == "DNS over something else" else category
    return re.sub(r"[^a-z0-9]+", "-", label.lower()).strip("-") or "uncategorized"


def category_url(category: str) -> str:
    return f"/categories/{section_anchor(category)}/"


def exhibit_url(entry: dict[str, object]) -> str:
    return f'/exhibits/{entry["slug"]}'


def category_summary(category: str) -> str:
    return CATEGORY_SUMMARIES.get(category, f"Explore {category.lower()} and related uses of DNS.")


def collection_sections(entries: list[dict[str, object]]) -> dict[str, list[dict[str, object]]]:
    sections = {category: [] for category in BASE_CATEGORIES}
    for entry in entries:
        category = str(entry["category"])
        sections.setdefault(category, []).append(entry)
    return sections


def layout(title: str, content: str, description: str, assets: Path, page_url: str) -> str:
    def asset_version(path: Path) -> str:
        return hashlib.blake2s(path.read_bytes(), digest_size=6).hexdigest() if path.is_file() else "1"

    def nav_link(url: str, label: str) -> str:
        current = ''
        if page_url == url:
            current = ' aria-current="page"'
        elif page_url.startswith(url) or (url == "/collection/" and page_url.startswith("/exhibits/")):
            current = ' aria-current="location"'
        return f'<a href="{url}"{current}>{label}</a>'

    css_version = asset_version(assets / "css/site.css")
    js_version = asset_version(assets / "js/museum.js")
    logo_version = asset_version(assets / "images/museum-logo.svg")
    favicon_version = asset_version(assets / "images/favicon.svg")
    home_current = ' aria-current="page"' if page_url == "/" else ''
    navigation = ''.join(nav_link(url, label) for url, label in (("/collection/", "Collection"), ("/categories/", "Categories"), ("/txt/", "TXT records"), ("/about/", "About")))
    return f'''<!doctype html><html lang="en"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width, initial-scale=1"><meta name="description" content="{esc(description)}"><title>{esc(title)}</title><link rel="icon" type="image/svg+xml" href="/static/images/favicon.svg?v={favicon_version}"><link rel="stylesheet" href="/static/css/site.css?v={css_version}"><link rel="alternate" type="application/rss+xml" title="DNS Museum exhibits" href="/rss.xml"></head><body>
<a class="skip-link" href="#content">Skip to content</a><header class="site-header"><a class="wordmark" href="/"{home_current}><img class="museum-logo" src="/static/images/museum-logo.svg?v={logo_version}" alt="" width="44" height="44"><span>The</span><strong>DNS</strong><span>Museum</span></a><nav class="site-nav" aria-label="Main navigation">{navigation}<button type="button" class="quick-search-trigger" data-search-open aria-haspopup="dialog" aria-keyshortcuts="Meta+K Control+K"><span class="search-icon" aria-hidden="true"></span>Search <kbd>⌘ K</kbd></button></nav></header><main id="content">{content}</main>
<dialog class="quick-search" data-quick-search aria-labelledby="quick-search-title"><div class="quick-search-heading"><h2 id="quick-search-title">Search the museum</h2><button type="button" data-search-close aria-label="Close search">×</button></div><label for="quick-search-input">Search exhibits and pages</label><input id="quick-search-input" type="search" placeholder="Search titles, topics, and text" autocomplete="off" role="combobox" aria-autocomplete="list" aria-expanded="false" aria-controls="quick-search-results" aria-describedby="quick-search-help"><small id="quick-search-help">Use Tab or the arrow keys to choose a result, then press Enter.</small><p class="quick-search-status" role="status" aria-live="polite"></p><ul id="quick-search-results" class="quick-search-results" role="listbox"></ul></dialog><footer><p>A field guide to unusual uses of DNS. Original content by Peter Lowe is licensed under <a href="https://creativecommons.org/licenses/by/4.0/">CC BY 4.0</a>; third-party material is excluded. <span class="footer-separator" aria-hidden="true">•</span> <a href="/about/">About</a> <span class="footer-separator" aria-hidden="true">•</span> <a href="/rss.xml">RSS</a> <span class="footer-separator" aria-hidden="true">•</span> <a href="https://github.com/pgl/dns-museum">GitHub</a></p></footer><script src="/static/js/museum.js?v={js_version}" defer></script></body></html>'''


def render_rss(entries: list[dict[str, object]]) -> str:
    """Use each exhibit's editorial update time. Leave undated items at the end."""
    dated: list[tuple[datetime | None, dict[str, object]]] = []
    for entry in entries:
        published: datetime | None = None
        raw_date = str(entry.get("updated", "")).strip()
        if raw_date:
            try:
                published = datetime.fromisoformat(raw_date.replace("Z", "+00:00"))
                if published.tzinfo is None:
                    published = published.replace(tzinfo=timezone.utc)
                published = published.astimezone(timezone.utc)
            except ValueError:
                published = None
        dated.append((published, entry))
    # Stable sorting preserves the collection's title order for equal dates.
    earliest = datetime.min.replace(tzinfo=timezone.utc)
    dated.sort(key=lambda pair: pair[0] or earliest, reverse=True)

    items = []
    for published, entry in dated:
        url = f'https://dns.museum{exhibit_url(entry)}'
        pub_date = f'<pubDate>{format_datetime(published, usegmt=True)}</pubDate>' if published else ""
        items.append(
            "<item>"
            f'<title>{xml_escape(str(entry["title"]))}</title>'
            f'<link>{xml_escape(url)}</link>'
            f'<description>{xml_escape(str(entry["summary"]))}</description>'
            f'<guid isPermaLink="true">{xml_escape(url)}</guid>'
            f"{pub_date}</item>"
        )
    return ('<?xml version="1.0" encoding="UTF-8"?>\n'
            '<rss version="2.0"><channel>'
            '<title>DNS Museum exhibits</title>'
            '<link>https://dns.museum/</link>'
            f'<description>{xml_escape(DEFAULT_DESCRIPTION)}</description>'
            + "".join(items) + "</channel></rss>\n")


def exhibit_count(count: int) -> str:
    return f"{count} {'exhibit' if count == 1 else 'exhibits'}"


def preview_candidates(url: str, dimensions: dict[str, tuple[int, int]],
                       responsive_uploads: dict[str, list[tuple[str, int]]], assets: Path) -> list[tuple[str, int]]:
    if url.startswith("/static/images/talk/") and url in dimensions:
        filename = Path(urlparse(url).path).name
        thumbnail = f"images/talk/thumbnails/{filename}"
        if size := image_dimensions(assets / thumbnail):
            return [(f"/static/{thumbnail}", size[0]), (url, dimensions[url][0])]
    return responsive_uploads.get(url, [])


def preview_image(url: str, dimensions: dict[str, tuple[int, int]],
                  responsive_uploads: dict[str, list[tuple[str, int]]], assets: Path) -> str:
    if url not in dimensions and urlparse(url).scheme != "https":
        return ""
    candidates = preview_candidates(url, dimensions, responsive_uploads, assets)
    src = candidates[0][0] if candidates else url
    responsive = ""
    if len(candidates) > 1:
        srcset = ", ".join(f"{esc(candidate)} {width}w" for candidate, width in candidates)
        responsive = f' srcset="{srcset}" sizes="(max-width: 625px) 90vw, (max-width: 900px) 46vw, 360px"'
    return f'<img src="{esc(src)}" alt=""{image_sizes(url, dimensions)}{responsive} loading="lazy" decoding="async">'


def render_preview_card(entry: dict[str, object], images: dict[str, str], *, heading: str, show_category: bool = True) -> str:
    slug = esc(entry["slug"])
    category = esc(entry["category"])
    image = images.get(str(entry["image"]))
    media = f'<div class="preview-card-image">{image}</div>' if image else ""
    label = f'<p class="preview-card-category">{category}</p>' if show_category else ""
    return f'<li><a class="preview-card" href="{esc(exhibit_url(entry))}" aria-labelledby="preview-{slug}">{media}<div class="preview-card-body">{label}<{heading} class="preview-card-title" id="preview-{slug}">{esc(entry["title"])}</{heading}><p class="preview-card-summary">{esc(entry["summary"])}</p></div></a></li>'


def render_home(entries: list[dict[str, object]], images: dict[str, str], *, utc_date: date | None = None) -> str:
    illustrated = {entry["slug"]: entry for entry in entries if images.get(str(entry["image"]))}
    mixed = sorted(illustrated, key=lambda slug: hashlib.blake2s(str(slug).encode()).digest())
    order = dict.fromkeys((*FEATURED_EXHIBITS, *mixed))
    pool = [illustrated[slug] for slug in order if slug in illustrated]
    if not pool:
        raise ValueError("No published exhibits have preview images for the homepage.")
    day = ((utc_date or datetime.now(timezone.utc).date()) - date(1970, 1, 1)).days
    count = min(len(FEATURED_EXHIBITS), len(pool))
    # Consecutive UTC days take consecutive cards from one circular list.
    start = day * count % len(pool)
    cards = ''.join(render_preview_card(pool[(start + index) % len(pool)], images, heading="h3") for index in range(count))
    anchors = ''.join(f'<span id="{section_anchor(category)}"></span>' for category in BASE_CATEGORIES)
    return f'''<div class="museum-home collection"><header class="home-masthead"><h1>The DNS Museum</h1><p>A field guide to unusual uses of the Domain Name System.</p></header><section class="home-featured" id="collection" aria-labelledby="featured-heading">{anchors}<div class="featured-heading"><h2 id="featured-heading">Featured exhibits</h2><a href="/collection/">View all {exhibit_count(len(entries))} <span aria-hidden="true">→</span></a></div><ul class="home-featured-grid preview-card-grid" role="list">{cards}</ul></section></div>'''


def render_gallery(title: str, summary: str, entries: list[dict[str, object]], images: dict[str, str],
                   *, category: bool = False) -> str:
    page_class = "category-gallery" if category else "collection-page"
    back = '<a class="back-link" href="/categories/">← All categories</a>' if category else ""
    items = ''.join(render_preview_card(entry, images, heading="h2", show_category=not category) for entry in entries)
    cards = f'<ul class="preview-card-grid" role="list">{items}</ul>'
    return f'<section class="collection {page_class}">{back}<header class="section-heading"><h1>{esc(title)}</h1><p>{esc(summary)}</p><p class="gallery-count">{exhibit_count(len(entries))}</p></header>{cards}</section>'


def render_categories(sections: dict[str, list[dict[str, object]]], images: dict[str, str]) -> str:
    parts = [f'<section class="categories-page"><header class="section-heading"><h1>Categories</h1><p>{CATEGORIES_SUMMARY}</p></header><ul class="category-card-grid" role="list">']
    for category, items in sections.items():
        cover_slug = CATEGORY_COVERS.get(category)
        covers = [(item["slug"], images[str(item["image"])]) for item in items if images.get(str(item["image"]))]
        cover = dict(covers).get(cover_slug) or (covers[0][1] if covers else "")
        media = f'<div class="category-card-image">{cover}</div>' if cover else ""
        anchor = esc(section_anchor(category))
        parts.append(f'<li id="{anchor}"><a class="category-card" href="{esc(category_url(category))}" aria-labelledby="category-{anchor}">{media}<div class="category-card-body"><h2 class="category-card-title" id="category-{anchor}">{esc(category)}</h2><p class="category-card-summary">{esc(category_summary(category))}</p><p class="category-card-count">{exhibit_count(len(items))}</p></div></a></li>')
    parts.append('</ul></section>')
    return ''.join(parts)


def render_txt() -> str:
    return '''<article class="exhibit txt-guide">
<header><p class="eyebrow">Using the collection</p><h1>Exhibits over DNS TXT records</h1>
<p class="lede">Each exhibit has a DNS name. Its TXT record gives you the summary. Its URI record points to the full exhibit on the web.</p></header>
<section class="prose">
<h2>List all exhibit names</h2>
<p>The museum allows public zone transfers (AXFR) for <code>exhibit.dns.museum</code>. This command lists the DNS names of all exhibits in alphabetical order.</p>
<pre><code data-copy-command>dig @ns1.domainintelligence.uk exhibit.dns.museum. AXFR +noall +answer | awk '$4 == "TXT" {print $1}' | sort -u</code></pre>
<p>Choose a name from the list and use it in a TXT or URI lookup. If a zone transfer is unavailable, choose an exhibit from the <a href="/collection/">collection</a>.</p>
<h2>Try a lookup</h2>
<p>Open a terminal and ask for the TXT record for <a href="/exhibits/doom-over-dns">Doom over DNS</a>.</p>
<pre><code data-copy-command>dig +short TXT doom-over-dns.exhibit.dns.museum.</code></pre>
<p>You should get this answer.</p>
<pre class="dns-answer"><samp>"Doom encoded into TXT records"</samp></pre>
<p>On Windows, or if you do not have <code>dig</code>, use <code>nslookup</code>.</p>
<pre><code data-copy-command>nslookup -type=TXT doom-over-dns.exhibit.dns.museum.</code></pre>
<h2>Look up another exhibit</h2>
<p>Choose an exhibit from the <a href="/collection/">collection</a>. Take the part of its address after <code>/exhibits/</code> and add <code>.exhibit.dns.museum.</code> to it. Keep any hyphens.</p>
<p>For example, the address of <a href="/exhibits/catdns">CatDNS</a> ends in <code>/exhibits/catdns</code>. This command gets its summary.</p>
<pre><code data-copy-command>dig +short TXT catdns.exhibit.dns.museum.</code></pre>
<h2>Get the full exhibit address</h2>
<p>Change the record type to <code>URI</code> and keep the same name.</p>
<pre><code data-copy-command>dig +short URI catdns.exhibit.dns.museum.</code></pre>
<pre class="dns-answer"><samp>10 1 "https://dns.museum/exhibits/catdns"</samp></pre>
<p>The first two numbers give the priority and weight. Open the address in quotes to see the exhibit.</p>
</section></article>'''


def render_about() -> str:
    return '''<article class="exhibit"><a class="back-link" href="/collection/">← Back to collection</a><header><p class="eyebrow">About this project</p><h1>A museum of DNS</h1><p class="lede">A reference for the odd, inventive, and impractical things people have done with DNS.</p></header><section class="prose"><p>Hi. I'm Peter Lowe, and I made this site.</p><p>This site was created from a talk I've done a few times, "<a href="https://www.youtube.com/watch?v=Alz6e-95w4M">Bizarre and Unusual Uses of DNS</a>". At the start of the presentation, I joke that many of the things I describe are no longer online, so it's more like a "Museum of DNS" than a list of live services. I finally got around to putting up the site.</p><p>The collection records unusual and inventive ways people have used the Domain Name System. Each entry describes the idea, explains how DNS fits into it, and points to an original source where one is available. Some examples are historical exhibits; their original services may have changed or disappeared.</p><p>I'm also the founder of <a href="https://domainintelligence.uk/" rel="noopener noreferrer">Domain Intelligence</a>, a feed of malicious domains extracted from actively exploited malware with zero false positives.</p><p>For questions about the DNS Museum, email <a href="mailto:pgl@yoyo.org">pgl@yoyo.org</a>.</p><p>Unless a work states otherwise, original content by Peter Lowe is licensed under <a href="https://creativecommons.org/licenses/by/4.0/" rel="noopener noreferrer">CC BY 4.0</a>. The license does not cover third-party material.</p><p>AI helped create this site, but I'm responsible for the content, so please let me know about any mistakes.</p></section></article>'''


def render_exhibit(entry: dict[str, object], dimensions: dict[str, tuple[int, int]] | None = None,
                   responsive_uploads: dict[str, list[tuple[str, int]]] | None = None,
                   body_responsive: dict[str, tuple[str, int, int]] | None = None) -> tuple[str, str]:
    dimensions = dimensions or {}
    responsive_uploads = responsive_uploads or {}
    body_responsive = body_responsive or {}
    date_label = ""
    if entry["updated"]:
        try:
            date = datetime.fromisoformat(str(entry["updated"]).replace("Z", "+00:00"))
            date_label = f'<p class="updated-at">Updated <a href="https://github.com/pgl/dns-museum/commits/main/content/exhibits/{esc(entry["slug"])}.md" rel="noopener noreferrer"><time datetime="{esc(entry["updated"])}">{date.strftime("%-d %B %Y")}</time></a></p>'
        except ValueError:
            pass
    tags = ''.join(f'<span>{esc(tag)}</span>' for tag in entry["tags"])
    source = f'<p class="source-link"><strong>Primary source</strong><a href="{esc(entry["source"])}">{esc(entry["source"])}</a></p>' if entry["source"] and safe_url(str(entry["source"])) else ""
    is_talk_slide = str(entry["image"]).startswith("/static/images/talk/")
    image_label = ("Screenshot used in the talk for " if is_talk_slide else "Image for ") + str(entry["title"])
    caption = "From the original talk" if is_talk_slide else "Exhibit image"
    image_url = str(entry["image"])
    derivatives = responsive_uploads.get(image_url, [])
    original_size = dimensions.get(image_url)
    if len(derivatives) == 1 and original_size and derivatives[0][1] < original_size[0]:
        derivatives = []
    if derivatives:
        srcset = ", ".join(f"{esc(url)} {width}w" for url, width in derivatives)
        image_element = (f'<picture><source type="image/webp" srcset="{srcset}" sizes="(max-width: 700px) 100vw, 40vw">'
                         f'<img src="{esc(image_url)}" alt="{esc(image_label)}"{image_sizes(image_url, dimensions)} loading="lazy"></picture>')
    else:
        image_element = f'<img src="{esc(image_url)}" alt="{esc(image_label)}"{image_sizes(image_url, dimensions)} loading="lazy">'
    media = f'<aside class="exhibit-media"><figure><a class="full-size-image-link" href="{esc(image_url)}" aria-label="View full-size image: {esc(image_label)}">{image_element}</a><figcaption><span>{caption}</span><span>View full size ↗</span></figcaption></figure></aside>' if image_url else ""
    category = str(entry["category"])
    content = f'<article class="exhibit journal-exhibit"><div class="exhibit-toolbar"><a class="back-link" href="/collection/">← Collection</a></div><header><div><p class="eyebrow"><a href="{esc(category_url(category))}">{esc(category)}</a> / Exhibit</p><h1>{esc(entry["title"])}</h1></div><p class="lede">{esc(entry["summary"])}</p></header><div class="exhibit-meta"><p class="tags">{tags}</p>{date_label}</div><div class="exhibit-content"><div><section class="prose">{render_markdown(str(entry["body"]), body_responsive)}</section>{source}<details class="txt-lookup"><summary>Read the summary over DNS</summary><pre><code data-copy-command>dig +short TXT {esc(entry["slug"])}.exhibit.dns.museum.</code></pre><a href="/txt/">How to look up exhibits over DNS</a></details></div>{media}</div></article>'
    return content, str(entry["summary"])


def local_upload_references(entries: list[dict[str, object]]) -> set[str]:
    found: set[str] = set()
    class References(HTMLParser):
        def __init__(self) -> None:
            super().__init__()
            self.values: list[str] = []

        def handle_starttag(self, tag: str, attrs: list[tuple[str, str | None]]) -> None:
            self.values.extend(value for name, value in attrs if name in {"href", "src"} and value)

    for entry in entries:
        parser = References()
        parser.feed(render_markdown(str(entry["body"])))
        refs = [str(entry["image"]), *parser.values]
        for ref in refs:
            if not ref.startswith(UPLOAD_URL):
                continue
            rel = ref[len(UPLOAD_URL):].split("#", 1)[0].split("?", 1)[0]
            if not UPLOAD_RE.fullmatch(rel):
                raise ValueError(f"Invalid published upload reference in {entry['slug']}: {ref}")
            found.add(rel)
    return found


def local_image_dimensions(entries: list[dict[str, object]], uploads_dir: Path, assets: Path) -> dict[str, tuple[int, int]]:
    found: dict[str, tuple[int, int]] = {}
    for entry in entries:
        url = str(entry["image"])
        parts = urlparse(url)
        if not url or parts.scheme or parts.netloc or not url.startswith("/") or url.startswith("//"):
            continue
        if parts.path.startswith(UPLOAD_URL):
            base, relative = uploads_dir, parts.path[len(UPLOAD_URL):]
        elif parts.path.startswith("/static/"):
            base, relative = assets, parts.path[len("/static/"):]
        else:
            continue
        source = (base / relative).resolve()
        if not source.is_relative_to(base.resolve()):
            continue
        size = image_dimensions(source)
        if size:
            found[url] = size
    return found


def published_entries(content_dir: Path) -> list[dict[str, object]]:
    entries = [parse_entry(path) for path in sorted(content_dir.glob("*.md"))]
    return sorted((entry for entry in entries if entry["status"] == "published"), key=lambda item: str(item["title"]).casefold())


def preview_uploads(entries: list[dict[str, object]], uploads_dir: Path) -> dict[str, list[tuple[str, int]]]:
    return {
        str(entry["image"]): derivatives
        for entry in entries
        if entry["image"] and (derivatives := upload_webp_urls(str(entry["image"]), uploads_dir))
    }


def preview_images(entries: list[dict[str, object]], dimensions: dict[str, tuple[int, int]],
                   responsive_uploads: dict[str, list[tuple[str, int]]], assets: Path) -> dict[str, str]:
    return {url: preview_image(url, dimensions, responsive_uploads, assets)
            for url in {str(entry["image"]) for entry in entries if entry["image"]}}


def refresh_home(content_dir: Path, output: Path, uploads_dir: Path) -> None:
    destination = output / "index.html"
    if destination.is_symlink() or not destination.is_file():
        raise ValueError(f"Homepage refresh requires an existing static homepage: {destination}")

    assets = output / "static"
    served_uploads = output / UPLOAD_URL.lstrip("/")
    for relative in ("css/site.css", "js/museum.js", "images/museum-logo.svg", "images/favicon.svg"):
        if not (assets / relative).is_file():
            raise ValueError(f"Published homepage asset is missing: {assets / relative}")

    entries = published_entries(content_dir)
    # A partial editorial update must not change the homepage ahead of the collection.
    index = json.loads((output / "search-index.json").read_text(encoding="utf-8"))
    if [(item["slug"], item["title"], item["summary"]) for item in index] != [
        (entry["slug"], entry["title"], entry["summary"]) for entry in entries
    ]:
        raise ValueError("Editorial content differs from the published collection. Deploy a full build before refreshing.")
    for relative in sorted(local_upload_references(entries)):
        for directory in (uploads_dir, served_uploads):
            if not (directory / relative).is_file():
                raise ValueError(f"Published exhibit references a missing upload: {directory / relative}")
    for entry in entries:
        page = output / exhibit_url(entry).lstrip("/") / "index.html"
        if not page.is_file():
            raise ValueError(f"Published exhibit page is missing: {page}. Run a full build to publish editorial changes.")
        image = str(entry["image"])
        if image.startswith("/static/") and not image.startswith(UPLOAD_URL):
            source = output / urlparse(image).path.lstrip("/")
            if not source.is_file():
                raise ValueError(f"Published exhibit preview image is missing: {source}")

    dimensions = local_image_dimensions(entries, served_uploads, assets)
    images = preview_images(entries, dimensions, preview_uploads(entries, served_uploads), assets)
    page = layout("The DNS Museum", render_home(entries, images), DEFAULT_DESCRIPTION, assets, "/")
    if destination.read_text(encoding="utf-8") == page:
        return
    with tempfile.TemporaryDirectory(prefix=".dns-museum-home-", dir=output) as temporary:
        staged = Path(temporary) / "index.html"
        staged.write_text(page, encoding="utf-8")
        staged.chmod(0o644)
        os.replace(staged, destination)


def build(content_dir: Path, output: Path, uploads_dir: Path, assets: Path, source_public: Path) -> int:
    entries = published_entries(content_dir)
    upload_refs = local_upload_references(entries)
    dimensions = local_image_dimensions(entries, uploads_dir, assets)
    responsive_uploads = preview_uploads(entries, uploads_dir)
    body_responsive = {}
    for rel in upload_refs:
        original = UPLOAD_URL + rel
        derivative = body_webp_url(original, uploads_dir)
        if derivative:
            body_responsive[original] = derivative
    copied: list[tuple[Path, Path]] = []
    for rel in sorted(upload_refs):
        source = uploads_dir / rel
        if not source.is_file():
            raise ValueError(f"Published exhibit references a missing upload: {source}")
        copied.append((source, output / UPLOAD_URL.lstrip("/") / rel))
        upload_path = Path(rel)
        if upload_path.parent == Path("."):
            thumbnail = uploads_dir / "thumbnails" / (upload_path.stem + ".webp")
            if thumbnail.is_file():
                copied.append((thumbnail, output / UPLOAD_URL.lstrip("/") / "thumbnails" / thumbnail.name))
            large_thumbnail = uploads_dir / "thumbnails" / (upload_path.stem + "-1280.webp")
            if large_thumbnail.is_file():
                copied.append((large_thumbnail, output / UPLOAD_URL.lstrip("/") / "thumbnails" / large_thumbnail.name))
        elif upload_path.parent == Path("body") and upload_path.suffix.lower() in {".png", ".jpg"}:
            derivative = body_responsive.get(UPLOAD_URL + rel)
            if derivative:
                derivative_path = Path(derivative[0][len(UPLOAD_URL):])
                copied.append((uploads_dir / derivative_path, output / UPLOAD_URL.lstrip("/") / derivative_path))

    images = preview_images(entries, dimensions, responsive_uploads, assets)
    sections = {category: items for category, items in collection_sections(entries).items() if items}
    site_pages = [
        ("/", "The DNS Museum", DEFAULT_DESCRIPTION, render_home(entries, images)),
        ("/collection/", "Collection", COLLECTION_SUMMARY, render_gallery("Collection", COLLECTION_SUMMARY, entries, images)),
        ("/categories/", "Categories", CATEGORIES_SUMMARY, render_categories(sections, images)),
        ("/txt/", "Exhibits over DNS TXT records", TXT_SUMMARY, render_txt()),
        ("/about/", "About", ABOUT_SUMMARY, render_about()),
    ]
    for category, items in sections.items():
        summary = category_summary(category)
        site_pages.append((category_url(category), category, summary, render_gallery(category, summary, items, images, category=True)))

    pages = {}
    search_index = []
    for url, title, description, content in site_pages:
        browser_title = title if url == "/" else f"{title} · DNS Museum"
        destination = f'{url.lstrip("/")}index.html'
        if destination in pages:
            raise ValueError(f"Duplicate page URL {url}. Check the category names.")
        pages[destination] = layout(browser_title, content, description, assets, url)
        search_title = "TXT records" if url == "/txt/" else title
        aliases = {"/": "home", "/txt/": title}.get(url, "")
        search_index.append({"url": url, "title": search_title, "summary": description, "text": aliases})
    exhibits = []
    for entry in entries:
        url = exhibit_url(entry)
        content, description = render_exhibit(entry, dimensions, responsive_uploads, body_responsive)
        pages[f'{url.lstrip("/")}/index.html'] = layout(f'{entry["title"]} · DNS Museum', content, description, assets, url)
        exhibit = {"url": url, "slug": entry["slug"], "title": entry["title"], "summary": description,
                   "text": " ".join([str(entry["category"]), " ".join(entry["tags"]), str(entry["body"])])}
        exhibits.append(exhibit)
        image = str(entry["image"])
        candidates = preview_candidates(image, dimensions, responsive_uploads, assets)
        if image in dimensions and candidates and candidates[0][0] != image:
            search_index.append({**exhibit, "thumbnail": candidates[0][0]})
        else:
            search_index.append(exhibit)
    # Older tabs construct exhibit links from slugs and cannot display site pages.
    pages["search-index.json"] = json.dumps(exhibits, ensure_ascii=False, separators=(",", ":")) + "\n"
    pages["museum-search.json"] = json.dumps(search_index, ensure_ascii=False, separators=(",", ":")) + "\n"
    sitemap = '<?xml version="1.0" encoding="UTF-8"?>\n<urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9">' + ''.join(f'<url><loc>https://dns.museum{xml_escape(item["url"])}</loc></url>' for item in search_index) + '</urlset>\n'
    pages["sitemap.xml"] = sitemap
    pages["rss.xml"] = render_rss(entries)

    output.mkdir(parents=True, exist_ok=True)
    if not assets.is_dir():
        raise ValueError(f"Static assets directory is missing: {assets}")
    def ignore_uploads(directory: str, names: list[str]) -> set[str]:
        return {"uploads"} if Path(directory) == assets / "images" and "uploads" in names else set()

    shutil.copytree(assets, output / "static", dirs_exist_ok=True, ignore=ignore_uploads)
    robots = source_public / "robots.txt"
    if robots.is_file():
        shutil.copy2(robots, output / "robots.txt")
    for relative, data in pages.items():
        destination = output / relative
        destination.parent.mkdir(parents=True, exist_ok=True)
        destination.write_text(data, encoding="utf-8")
    for source, destination in copied:
        destination.parent.mkdir(parents=True, exist_ok=True)
        shutil.copy2(source, destination)
    return len(pages)


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--root", type=Path, default=ROOT, help="repository root (defaults to this script's parent repository)")
    parser.add_argument("--content-dir", type=Path, help="directory containing exhibit Markdown files; defaults to ROOT/content/exhibits")
    parser.add_argument("--uploads-dir", type=Path, help="directory containing uploads; defaults to the content directory's sibling uploads directory")
    parser.add_argument("--output-dir", type=Path, help="static web root; defaults to ROOT/dist")
    mode = parser.add_mutually_exclusive_group()
    mode.add_argument("--home-only", action="store_true", help="refresh index.html in an existing static web root")
    mode.add_argument("--check-dns", action="store_true", help="verify exhibit DNS before releasing the build (automatic for production content)")
    args = parser.parse_args()
    root = args.root.resolve()
    content_dir = (args.content_dir or (root / "content/exhibits")).resolve()
    uploads_dir = (args.uploads_dir or (content_dir.parent / "uploads")).resolve()
    output = (args.output_dir or (root / "dist")).resolve()
    source_public = root / "public"
    assets = source_public / "static"
    if not content_dir.is_dir():
        print(f"Static build failed: content directory does not exist: {content_dir}", file=sys.stderr)
        return 1
    if output in {root, source_public} or output in root.parents or output.is_relative_to(source_public):
        print("Static build failed: output directory must be separate from the repository and source public directory.", file=sys.stderr)
        return 1
    if not args.home_only and output.exists():
        print(f"Static build failed: output directory already exists: {output}. Choose a new versioned directory.", file=sys.stderr)
        return 1
    try:
        if args.home_only:
            refresh_home(content_dir, output, uploads_dir)
            print(f"Refreshed homepage in {output}")
            return 0
        output.parent.mkdir(parents=True, exist_ok=True)
        with tempfile.TemporaryDirectory(prefix=".dns-museum-build-", dir=output.parent) as temporary:
            staged = Path(temporary) / "site"
            count = build(content_dir, staged, uploads_dir, assets, source_public)
            if args.check_dns or content_dir == PRODUCTION_EXHIBITS.resolve():
                check = subprocess.run([sys.executable, "-I", ROOT / "scripts/check_exhibit_dns.py", staged])
                if check.returncode:
                    raise ValueError("Exhibit DNS verification failed. Fix the mismatch or transfer error and rebuild.")
            os.replace(staged, output)
    except (OSError, ValueError) as error:
        print(f"Static build failed: {error}", file=sys.stderr)
        return 1
    print(f"Built {count} static files in {output}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
