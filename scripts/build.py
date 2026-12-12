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
import sys
import tempfile
from datetime import datetime
from html.parser import HTMLParser
from pathlib import Path
from urllib.parse import urlparse
from xml.sax.saxutils import escape as xml_escape


ROOT = Path(__file__).resolve().parents[1]
DEFAULT_DESCRIPTION = "The DNS Museum is a field guide to unusual uses of the Domain Name System."
BASE_CATEGORIES = ["Traceroutes", "DNS over something else", "Tools and toys", "Tunnelling", "Other things"]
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
    value = re.sub(r"`([^`]+)`", r"<code>\1</code>", value)
    value = re.sub(r"\*\*\*([^*]+)\*\*\*", r"<strong><em>\1</em></strong>", value)
    value = re.sub(r"\*\*([^*]+)\*\*", r"<strong>\1</strong>", value)
    return re.sub(r"\*([^*]+)\*", r"<em>\1</em>", value)


def render_markdown(markdown: str, body_responsive: dict[str, tuple[str, int, int]] | None = None) -> str:
    output: list[str] = []
    in_code = in_list = False
    for raw in markdown.splitlines():
        line = raw.strip()
        if line.startswith("```"):
            if in_list:
                output.append("</ul>")
                in_list = False
            output.append("</code></pre>" if in_code else "<pre><code>")
            in_code = not in_code
            continue
        if in_code:
            output.append(esc(raw) + "\n")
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
    if in_code:
        output.append("</code></pre>")
    return "\n".join(output)


def section_anchor(category: str) -> str:
    return category.replace(" something else", "").lower().replace(" ", "-")


def collection_sections(entries: list[dict[str, object]]) -> tuple[dict[str, str], dict[str, list[dict[str, object]]]]:
    labels = {category: ("DNS over..." if category == "DNS over something else" else category) for category in BASE_CATEGORIES}
    sections = {category: [] for category in BASE_CATEGORIES}
    for entry in entries:
        category = str(entry["category"])
        labels.setdefault(category, "DNS over..." if category == "DNS over something else" else category)
        sections.setdefault(category, []).append(entry)
    return labels, sections


def layout(title: str, content: str, description: str, assets: Path) -> str:
    def asset_version(path: Path) -> str:
        return hashlib.blake2s(path.read_bytes(), digest_size=6).hexdigest() if path.is_file() else "1"

    css_version = asset_version(assets / "css/site.css")
    js_version = asset_version(assets / "js/museum.js")
    return f'''<!doctype html><html lang="en"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width, initial-scale=1"><meta name="description" content="{esc(description)}"><title>{esc(title)}</title><link rel="icon" type="image/webp" href="/static/images/museum-logo-small.webp"><link rel="stylesheet" href="/static/css/site.css?v={css_version}"></head><body>
<a class="skip-link" href="#content">Skip to content</a><header class="site-header"><a class="wordmark" href="/"><img class="museum-logo" src="/static/images/museum-logo-small.webp" alt="" width="40" height="40"><span>The</span><strong>DNS</strong><span>Museum</span></a><nav class="site-nav" aria-label="Main navigation"><a href="/#collection">Collection</a><a href="/categories/">Categories</a><a href="/about/">About</a><button type="button" class="quick-search-trigger" data-search-open aria-haspopup="dialog" aria-keyshortcuts="Meta+K Control+K"><span class="search-icon" aria-hidden="true"></span>Search <kbd>⌘ K</kbd></button></nav></header><main id="content">{content}</main>
<dialog class="quick-search" data-quick-search aria-labelledby="quick-search-title"><div class="quick-search-heading"><h2 id="quick-search-title">Search exhibits</h2><button type="button" data-search-close aria-label="Close search">×</button></div><label for="quick-search-input">Search all exhibits</label><input id="quick-search-input" type="search" placeholder="Search titles, topics, and text" autocomplete="off" role="combobox" aria-autocomplete="list" aria-expanded="false" aria-controls="quick-search-results" aria-describedby="quick-search-help"><small id="quick-search-help">Use Tab or the arrow keys to choose a result, then press Enter.</small><p class="quick-search-status" role="status" aria-live="polite"></p><ul id="quick-search-results" class="quick-search-results" role="listbox"></ul></dialog><footer><p>A field guide to unusual uses of DNS. Original content by Peter Lowe is licensed under <a href="https://creativecommons.org/licenses/by/4.0/">CC BY 4.0</a>; third-party material is excluded. <span class="footer-separator" aria-hidden="true">•</span> <a href="/about/">About</a> <span class="footer-separator" aria-hidden="true">•</span> <a href="https://github.com/pgl/dns-museum">GitHub</a></p></footer><script src="/static/js/museum.js?v={js_version}" defer></script></body></html>'''


def render_home(entries: list[dict[str, object]], dimensions: dict[str, tuple[int, int]] | None = None) -> str:
    dimensions = dimensions or {}
    labels, sections = collection_sections(entries)
    parts = ['<section class="collection" id="collection"><div class="journal-mast"><div><p class="eyebrow">A field guide to unusual uses of DNS</p><h1>The DNS Museum</h1></div><p>Stories, experiments, and unexpected uses of a system that usually works quietly in the background.</p></div>']
    featured = next((item for item in entries if item["slug"] == "dns-text-adventure"), None)
    if featured:
        image_url = str(featured["image"])
        responsive = (' srcset="/static/images/talk/thumbnails/slide-33.webp 480w, /static/images/talk/slide-33.webp 1316w" sizes="(max-width: 700px) 100vw, 55vw"' if image_url == "/static/images/talk/slide-33.webp" else "")
        image = f'<figure><a href="/exhibits/{esc(featured["slug"])}"><img src="{esc(image_url)}"{responsive} alt="Slide from the original talk about DNS text adventure"{image_sizes(image_url, dimensions)} fetchpriority="high"></a><figcaption><span>From the original talk</span><span>DNS text adventure</span></figcaption></figure>' if image_url else ""
        parts.append(f'<section class="journal-feature" aria-labelledby="feature-title"><div class="feature-copy"><p class="eyebrow">Featured exhibit / {esc(featured["category"])}</p><h2 id="feature-title">A game played<br>in DNS.</h2><p class="feature-lede">The DNS text adventure turns queries into moves, and answers into the next part of the story.</p><p>Craig Mayhew\'s game makes DNS an interaction loop: query, receive state, and choose what to do next.</p><a class="feature-link" href="/exhibits/{esc(featured["slug"])}">Explore DNS text adventure <span aria-hidden="true">↗</span></a></div>{image}</section>')
    parts.append('<div class="journal-collection"><aside class="collection-aside"><p class="eyebrow">The collection</p><h2>Find something unexpected.</h2><p>Browse by subject, or search for a particular idea.</p><div class="collection-search"><label for="collection-search">Search the collection</label><input id="collection-search" type="search" placeholder="Search the collection" autocomplete="off" aria-describedby="search-status" data-collection-search><p id="search-status" class="search-status" role="status" aria-live="polite">' + str(len(entries)) + ' exhibits</p></div><p class="category-label">Browse by category</p><nav class="category-index" aria-label="Collection sections">')
    for category, items in sections.items():
        if items:
            parts.append(f'<a href="#{esc(section_anchor(category))}"><span>{esc(labels[category])}</span><small>{len(items)}</small></a>')
    parts.append('</nav></aside><div class="collection-entries">')
    for category, items in sections.items():
        if not items:
            continue
        cards = ''.join(f'<article class="exhibit-card" data-exhibit-card data-search-text="{esc(" ".join([str(item["title"]), str(item["summary"]), str(item["category"]), " ".join(item["tags"])]))}"><div class="card-heading"><div class="card-title-line"><h3><a href="/exhibits/{esc(item["slug"])}">{esc(item["title"])}</a></h3></div><p class="card-summary">{esc(item["summary"])}</p></div><a class="card-arrow" href="/exhibits/{esc(item["slug"])}" aria-label="Read {esc(item["title"])}">↗</a></article>' for item in items)
        parts.append(f'<section class="collection-section" id="{esc(section_anchor(category))}"><div class="collection-section-heading"><h2><a class="category-heading-link" href="/categories/#{esc(section_anchor(category))}">{esc(labels[category])}</a></h2><span>{len(items)} entries</span></div><div class="exhibit-grid">{cards}</div></section>')
    parts.append('<p class="no-search-results" data-no-search-results hidden>No exhibits match your search.</p></div></div></section>')
    return ''.join(parts)


def render_categories(entries: list[dict[str, object]]) -> str:
    labels, sections = collection_sections(entries)
    parts = [f'<section class="categories-page"><div class="section-heading"><p class="eyebrow">DNS Museum · {len(entries)} entries</p><h1>Categories</h1><p>Every entry, grouped by the way DNS is being used.</p></div><nav class="category-index" aria-label="Category sections">']
    for category, items in sections.items():
        if items:
            parts.append(f'<a href="#{esc(section_anchor(category))}"><span>{esc(labels[category])}</span><small>{len(items)}</small></a>')
    parts.append('</nav>')
    for category, items in sections.items():
        if not items:
            continue
        rows = ''.join(f'<li><div class="entry-title-line"><a href="/exhibits/{esc(item["slug"])}">{esc(item["title"])}</a></div><span>{esc(item["summary"])}</span></li>' for item in items)
        parts.append(f'<section class="category-list-section" id="{esc(section_anchor(category))}"><div class="collection-section-heading"><h2>{esc(labels[category])}</h2><span>{len(items)} entries</span></div><ul class="entry-list">{rows}</ul></section>')
    parts.append('</section>')
    return ''.join(parts)


def render_about() -> str:
    return '''<article class="exhibit"><a class="back-link" href="/#collection">← Back to collection</a><header><p class="eyebrow">About this project</p><h1>A museum of DNS</h1><p class="lede">A reference for the odd, inventive, and impractical things people have done with DNS.</p></header><section class="prose"><p>Hi. I'm Peter Lowe, and I made this site.</p><p>This site was created from a talk I've done a few times, "<a href="https://www.youtube.com/watch?v=Alz6e-95w4M">Bizarre and Unusual Uses of DNS</a>". At the start of the presentation, I joke that many of the things I describe are no longer online, so it's more like a "Museum of DNS" than a list of live services. I finally got around to putting up the site.</p><p>The collection records unusual and inventive ways people have used the Domain Name System. Each entry describes the idea, explains how DNS fits into it, and points to an original source where one is available. Some examples are historical exhibits; their original services may have changed or disappeared.</p><p>I'm also the founder of <a href="https://domainintelligence.uk/" rel="noopener noreferrer">Domain Intelligence</a>, a feed of malicious domains extracted from actively exploited malware with zero false positives.</p><p>For questions about the DNS Museum, email <a href="mailto:pgl@yoyo.org">pgl@yoyo.org</a>.</p><p>Unless a work states otherwise, original content by Peter Lowe is licensed under <a href="https://creativecommons.org/licenses/by/4.0/" rel="noopener noreferrer">CC BY 4.0</a>. The license does not cover third-party material.</p><p>AI helped create this site, but I'm responsible for the content, so please let me know about any mistakes.</p></section></article>'''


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
    category = "DNS over..." if entry["category"] == "DNS over something else" else entry["category"]
    content = f'<article class="exhibit journal-exhibit"><div class="exhibit-toolbar"><a class="back-link" href="/#collection">← Collection</a></div><header><div><p class="eyebrow"><a href="/categories/#{esc(section_anchor(str(entry["category"]))) }">{esc(category)}</a> / Exhibit</p><h1>{esc(entry["title"])}</h1></div><p class="lede">{esc(entry["summary"])}</p></header><div class="exhibit-meta"><p class="tags">{tags}</p>{date_label}</div><div class="exhibit-content"><div><section class="prose">{render_markdown(str(entry["body"]), body_responsive)}</section>{source}</div>{media}</div></article>'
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


def build(content_dir: Path, output: Path, uploads_dir: Path, assets: Path, source_public: Path) -> int:
    entries = [parse_entry(path) for path in sorted(content_dir.glob("*.md"))]
    entries = sorted((entry for entry in entries if entry["status"] == "published"), key=lambda item: str(item["title"]).casefold())
    upload_refs = local_upload_references(entries)
    dimensions = local_image_dimensions(entries, uploads_dir, assets)
    responsive_uploads = {
        str(entry["image"]): derivatives
        for entry in entries
        if entry["image"] and (derivatives := upload_webp_urls(str(entry["image"]), uploads_dir))
    }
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

    pages = {
        "index.html": layout("The DNS Museum", render_home(entries, dimensions), DEFAULT_DESCRIPTION, assets),
        "categories/index.html": layout("Categories · DNS Museum", render_categories(entries), "Browse the DNS Museum exhibits by the way they use DNS.", assets),
        "about/index.html": layout("About · DNS Museum", render_about(), "Learn how Peter Lowe’s talk about unusual uses of DNS became the DNS Museum.", assets),
    }
    for entry in entries:
        content, description = render_exhibit(entry, dimensions, responsive_uploads, body_responsive)
        pages[f'exhibits/{entry["slug"]}/index.html'] = layout(f'{entry["title"]} · DNS Museum', content, description, assets)

    search_index = [{"slug": item["slug"], "title": item["title"], "summary": item["summary"],
                     "text": " ".join([str(item["category"]), " ".join(item["tags"]), str(item["body"])])}
                    for item in entries]
    pages["search-index.json"] = json.dumps(search_index, ensure_ascii=False, separators=(",", ":")) + "\n"
    locations = ["/", "/categories/", "/about/"] + [f'/exhibits/{item["slug"]}' for item in entries]
    sitemap = '<?xml version="1.0" encoding="UTF-8"?>\n<urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9">' + ''.join(f'<url><loc>https://dns.museum{xml_escape(location)}</loc></url>' for location in locations) + '</urlset>\n'
    pages["sitemap.xml"] = sitemap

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
    parser.add_argument("--output-dir", type=Path, help="new static web root; it must not already exist; defaults to ROOT/dist")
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
    if output.exists():
        print(f"Static build failed: output directory already exists: {output}. Choose a new versioned directory.", file=sys.stderr)
        return 1
    try:
        output.parent.mkdir(parents=True, exist_ok=True)
        with tempfile.TemporaryDirectory(prefix=".dns-museum-build-", dir=output.parent) as temporary:
            staged = Path(temporary) / "site"
            count = build(content_dir, staged, uploads_dir, assets, source_public)
            os.replace(staged, output)
    except (OSError, ValueError) as error:
        print(f"Static build failed: {error}", file=sys.stderr)
        return 1
    print(f"Built {count} static files in {output}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
