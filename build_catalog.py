#!/usr/bin/env python3
"""Build country OPML/JSON catalogs and inspect current public feed XML."""

from __future__ import annotations

import argparse
import concurrent.futures
import datetime as dt
import json
import posixpath
import re
import sys
import time
import urllib.error
import urllib.parse
import urllib.request
import xml.etree.ElementTree as ET
from collections import defaultdict
from pathlib import Path
from typing import Any


ROOT = Path(__file__).resolve().parent
DEFAULT_SOURCES = ROOT.parent
MAX_FEED_BYTES = 8 * 1024 * 1024
USER_AGENT = "rss-centralizado/1.0 (+catalog inspection; one request per feed)"
XML_ENTITY_RE = re.compile(rb"&(?!amp;|lt;|gt;|apos;|quot;|#\d+;|#x[0-9A-Fa-f]+;)")

ALIASES = {
    "hong kong sar china": "HKG",
    "hong kong": "HKG",
    "iran": "IRN",
    "islamic republic of iran": "IRN",
    "myanmar (burma)": "MMR",
    "myanmar": "MMR",
    "russia": "RUS",
    "united states": "USA",
    "united kingdom": "GBR",
}
TERRITORY_NAMES = {
    "BMU": "Bermuda", "VIR": "U.S. Virgin Islands", "PRI": "Puerto Rico",
    "HKG": "Hong Kong", "PSE": "Palestine", "XKK": "Kosovo",
    "GUF": "French Guiana", "MTQ": "Martinique", "FRO": "Faroe Islands",
    "PYF": "French Polynesia", "IMN": "Isle of Man", "CYM": "Cayman Islands",
    "GIB": "Gibraltar",
}


def utc_now() -> str:
    return dt.datetime.now(dt.timezone.utc).replace(microsecond=0).isoformat().replace("+00:00", "Z")


def load_json(path: Path) -> Any:
    with path.open(encoding="utf-8") as stream:
        return json.load(stream)


def normalize_url(url: str) -> str:
    """Normalize only URL components that cannot identify a distinct feed."""
    value = url.strip()
    parts = urllib.parse.urlsplit(value)
    if not parts.scheme or not parts.netloc:
        return value
    host = (parts.hostname or "").lower()
    try:
        port = parts.port
    except ValueError:
        return value
    if ":" in host and not host.startswith("["):
        host = f"[{host}]"
    default_port = (parts.scheme.lower() == "http" and port == 80) or (
        parts.scheme.lower() == "https" and port == 443
    )
    netloc = host if not port or default_port else f"{host}:{port}"
    if parts.username:
        auth = parts.username
        if parts.password:
            auth += f":{parts.password}"
        netloc = f"{auth}@{netloc}"
    return urllib.parse.urlunsplit((parts.scheme.lower(), netloc, parts.path, parts.query, ""))


def clean_xml_bytes(raw: bytes) -> bytes:
    # Some source OPML files contain unescaped ampersands in attribute text.
    return XML_ENTITY_RE.sub(b"&amp;", raw)


def parse_opml(path: Path) -> ET.Element:
    raw = path.read_bytes()
    try:
        return ET.fromstring(raw)
    except ET.ParseError:
        return ET.fromstring(clean_xml_bytes(raw))


def text_attr(element: ET.Element, *names: str) -> str | None:
    for name in names:
        value = element.attrib.get(name)
        if value and value.strip():
            return value.strip()
    return None


def country_name_map(sources: Path) -> dict[str, str]:
    names: dict[str, str] = {"GLOBAL": "Global", **TERRITORY_NAMES}
    for path in sorted((sources / "rss-news-list/data/opml").glob("*.opml")):
        try:
            root = parse_opml(path)
            first = next((node for node in root.iter("outline") if node.attrib.get("text")), None)
            if not first:
                continue
            label = first.attrib.get("text", "").strip()
            match = re.match(r"^(.*?)\s*\(([A-Z]{3,6})\)\s*$", label)
            if match:
                names[match.group(2)] = match.group(1).strip()
        except (OSError, ET.ParseError):
            continue
    return names


def country_code_from_name(name: str, names: dict[str, str]) -> str | None:
    key = " ".join(name.casefold().split())
    if key in ALIASES:
        return ALIASES[key]
    for code, canonical in names.items():
        if " ".join(canonical.casefold().split()) == key:
            return code
    # Minor punctuation/diacritic differences are common across curated lists.
    simplified = re.sub(r"[^a-z0-9]+", "", key.encode("ascii", "ignore").decode("ascii"))
    for code, canonical in names.items():
        other = re.sub(
            r"[^a-z0-9]+", "", canonical.casefold().encode("ascii", "ignore").decode("ascii")
        )
        if simplified and simplified == other:
            return code
    return None


def add_record(
    records: dict[str, dict[str, Any]],
    url: str | None,
    country: str | None,
    source: str,
    *,
    title: str | None = None,
    source_short: str | None = None,
    source_long: str | None = None,
    description: str | None = None,
    website: str | None = None,
    categories: list[str] | None = None,
    language_code: str | None = None,
    language_name: str | None = None,
    date_added: str | None = None,
) -> None:
    if not url or not url.strip():
        return
    url = url.strip()
    key = normalize_url(url)
    if not key:
        return
    rec = records.setdefault(
        key,
        {
            "feed_url": url,
            "_countries": set(),
            "_titles": [],
            "_source_short": [],
            "_source_long": [],
            "_summaries": [],
            "_websites": [],
            "_categories": set(),
            "_languages": [],
            "_dates": [],
            "source_records": [],
        },
    )
    if country:
        rec["_countries"].add(country)
    for attr, value in (
        ("_titles", title),
        ("_source_short", source_short),
        ("_source_long", source_long),
        ("_summaries", description),
        ("_websites", website),
        ("_dates", date_added),
    ):
        if value and value.strip() and value.strip() not in rec[attr]:
            rec[attr].append(value.strip())
    if language_code or language_name:
        language = {k: v for k, v in {"code": language_code, "name": language_name}.items() if v}
        if language not in rec["_languages"]:
            rec["_languages"].append(language)
    for category in categories or []:
        if category and category.strip():
            rec["_categories"].add(category.strip())
    raw_record = {
        "repository": source,
        "country": country,
        "title": title,
        "source_name_short": source_short,
        "source_name_long": source_long,
        "description": description,
        "website_url": website,
        "categories": sorted(set(categories or [])),
        "language_code": language_code,
        "language_name": language_name,
        "date_added": date_added,
    }
    if raw_record not in rec["source_records"]:
        rec["source_records"].append(raw_record)


def collect_awesome(sources: Path, records: dict[str, dict[str, Any]], names: dict[str, str]) -> int:
    count = 0
    directory = sources / "awesome-rss-feeds/countries/with_category"
    for path in sorted(directory.glob("*.opml")):
        code = country_code_from_name(path.stem, names)
        if not code:
            print(f"warning: country name not mapped: {path.stem}", file=sys.stderr)
            continue
        try:
            root = parse_opml(path)
        except (OSError, ET.ParseError) as exc:
            recovered = recover_outline_lines(path)
            if not recovered:
                print(f"warning: skipped malformed OPML {path}: {exc}", file=sys.stderr)
                continue
            print(f"warning: recovered {len(recovered)} outlines from malformed OPML {path}", file=sys.stderr)
            for row in recovered:
                add_record(
                    records, row.get("xmlUrl"), code, "awesome-rss-feeds",
                    title=row.get("title") or row.get("text"), description=row.get("description"),
                    website=row.get("htmlUrl"),
                    categories=[x.strip() for x in row.get("category", "").split(",") if x.strip()],
                )
                count += 1
            continue

        def walk(node: ET.Element, inherited_categories: list[str]) -> None:
            nonlocal count
            for child in list(node):
                if child.tag != "outline":
                    walk(child, inherited_categories)
                    continue
                feed_url = text_attr(child, "xmlUrl", "url")
                label = text_attr(child, "title", "text")
                cats = list(inherited_categories)
                cat_attr = text_attr(child, "category")
                if cat_attr:
                    cats.extend(x.strip() for x in cat_attr.split(",") if x.strip())
                if feed_url:
                    add_record(
                        records,
                        feed_url,
                        code,
                        "awesome-rss-feeds",
                        title=label,
                        description=text_attr(child, "description"),
                        website=text_attr(child, "htmlUrl", "htmlURL"),
                        categories=cats,
                    )
                    count += 1
                elif label:
                    walk(child, cats + [label])
                else:
                    walk(child, cats)

        body = root.find("body")
        if body is None:
            walk(root, [])
        else:
            # The first outline is the country wrapper, not a category.
            for country_outline in body.findall("outline"):
                for child in list(country_outline):
                    if child.tag == "outline":
                        feed_url = text_attr(child, "xmlUrl", "url")
                        label = text_attr(child, "title", "text")
                        cats = [x.strip() for x in (text_attr(child, "category") or "").split(",") if x.strip()]
                        if feed_url:
                            add_record(records, feed_url, code, "awesome-rss-feeds", title=label,
                                       description=text_attr(child, "description"),
                                       website=text_attr(child, "htmlUrl", "htmlURL"), categories=cats)
                            count += 1
                        elif label:
                            walk(child, [label])
                        else:
                            walk(child, [])
    return count


def recover_outline_lines(path: Path) -> list[dict[str, str]]:
    """Recover feed outlines from OPML containing invalid quote characters."""
    source = path.read_bytes().decode("utf-8", "replace")
    recovered: list[dict[str, str]] = []
    for match in re.finditer(r"<outline\b([^<>]*?)(?:/?>)", source, flags=re.IGNORECASE | re.DOTALL):
        raw = match.group(1)
        url_match = re.search(r'\bxmlUrl\s*=\s*"([^"]+)"', raw, flags=re.IGNORECASE)
        if not url_match:
            continue
        attrs = {"xmlUrl": url_match.group(1)}
        for key, next_key in (("text", "title"), ("title", "description"), ("description", "xmlUrl"), ("htmlUrl", "type")):
            found = re.search(
                rf'\b{key}\s*=\s*"(.*?)"\s+{next_key}\s*=', raw,
                flags=re.IGNORECASE | re.DOTALL,
            )
            if found:
                attrs[key] = found.group(1).strip()
        for key in ("category", "type"):
            found = re.search(rf'\b{key}\s*=\s*"([^"]*)"', raw, flags=re.IGNORECASE)
            if found:
                attrs[key] = found.group(1).strip()
        recovered.append(attrs)
    return recovered


def collect_recommended_categories(sources: Path, records: dict[str, dict[str, Any]]) -> int:
    count = 0
    directory = sources / "awesome-rss-feeds/recommended/with_category"
    for path in sorted(directory.glob("*.opml")):
        category = path.stem.strip()
        try:
            root = parse_opml(path)
            entries = [node for node in root.iter("outline") if text_attr(node, "xmlUrl", "url")]
            rows = [
                (text_attr(node, "xmlUrl", "url"), text_attr(node, "title", "text"),
                 text_attr(node, "description"), text_attr(node, "htmlUrl", "htmlURL"))
                for node in entries
            ]
        except (OSError, ET.ParseError):
            rows = [
                (row.get("xmlUrl"), row.get("title") or row.get("text"), row.get("description"), row.get("htmlUrl"))
                for row in recover_outline_lines(path)
            ]
        for url, title, description, website in rows:
            if normalize_url(url or "") not in records:
                continue
            add_record(records, url, None, "awesome-rss-feeds/recommended", title=title,
                       description=description, website=website, categories=[category])
            count += 1
    return count


def collect_rss_news(sources: Path, records: dict[str, dict[str, Any]]) -> int:
    path = sources / "rss-news-list/data/news_list.json"
    rows = load_json(path)
    for row in rows:
        country = row.get("src_country")
        add_record(
            records,
            row.get("URL"),
            country,
            "rss-news-list",
            title=row.get("name"),
            source_short=row.get("src_name_short"),
            source_long=row.get("src_name_long"),
            date_added=row.get("date_added"),
        )
    return len(rows)


def collect_country_json(sources: Path, records: dict[str, dict[str, Any]]) -> int:
    database_path = sources / "news-feed-list-of-countries/database/news-feed-list-of-countries.json"
    active_path = sources / "news-feed-list-of-countries/active-feeds-auto-generated.json"
    database = load_json(database_path)
    active = load_json(active_path) if active_path.exists() else {}
    languages: dict[tuple[str, str], tuple[str | None, str | None]] = {}
    for country, publications in active.items():
        for publication in publications:
            for feed in publication.get("publication_rss_feed_uris", []):
                url = feed.get("uri")
                if url:
                    languages[(country, normalize_url(url))] = (
                        feed.get("language_code"), feed.get("language_name")
                    )
    count = 0
    for country, publications in database.items():
        for publication in publications:
            for feed in publication.get("publication_rss_feed_uris", []):
                url = feed.get("uri")
                language_code, language_name = languages.get((country, normalize_url(url or "")), (None, None))
                add_record(
                    records,
                    url,
                    country,
                    "news-feed-list-of-countries",
                    title=publication.get("publication_name"),
                    source_long=publication.get("publication_name"),
                    website=publication.get("publication_website_uri"),
                    language_code=language_code or feed.get("language_code"),
                    language_name=language_name or feed.get("language_name"),
                )
                count += 1
    return count


def choose(values: list[str], fallback: str | None = None) -> str | None:
    return values[0] if values else fallback


def finalize_record(key: str, raw: dict[str, Any], names: dict[str, str]) -> dict[str, Any]:
    countries = sorted(raw["_countries"], key=lambda code: (code == "GLOBAL", code))
    if not countries:
        # Unassigned thematic recommendations are intentionally outside the country catalog.
        raise ValueError("country-less record")
    title = choose(raw["_titles"], raw["_source_long"][0] if raw["_source_long"] else None)
    source_name = choose(raw["_source_long"], raw["_source_short"])
    result = {
        "id": key,
        "feed_url": raw["feed_url"],
        "title": title or urllib.parse.urlsplit(raw["feed_url"]).hostname or raw["feed_url"],
        "summary": choose(raw["_summaries"]),
        "website_url": choose(raw["_websites"]),
        "source_name": source_name,
        "source_name_short": choose(raw["_source_short"]),
        "source_name_long": choose(raw["_source_long"]),
        "countries": [{"code": code, "name": names.get(code, "Global" if code == "GLOBAL" else code)} for code in countries],
        "categories": sorted(raw["_categories"], key=str.casefold),
        "languages": raw["_languages"],
        "date_added": choose(raw["_dates"]),
        "source_records": sorted(raw["source_records"], key=lambda row: (row["repository"], row["country"] or "")),
        "inspection": {
            "status": "not_checked",
            "checked_at": None,
            "http_status": None,
            "final_url": None,
            "format": None,
            "namespaces": [],
            "modules": [],
            "article_fields": {},
            "article_nodes": [],
            "error": "Inspection has not run.",
        },
    }
    return result


def local_name(tag: str) -> str:
    return tag.rsplit("}", 1)[-1] if "}" in tag else tag


def qname_display(tag: str, prefixes: dict[str, str]) -> str:
    if tag.startswith("{"):
        uri, local = tag[1:].split("}", 1)
        prefix = prefixes.get(uri)
        return f"{prefix}:{local}" if prefix else f"{{{uri}}}{local}"
    return tag


def inspect_body(body: bytes, final_url: str, http_status: int) -> dict[str, Any]:
    body = body.lstrip(b"\xef\xbb\xbf \t\r\n")
    body = strip_external_doctype(body)
    try:
        root = ET.fromstring(body)
    except ET.ParseError:
        body = clean_xml_bytes(body)
        root = ET.fromstring(body)
    declarations: list[tuple[str, str]] = []
    for _, ns in ET.iterparse(__import__("io").BytesIO(body), events=("start-ns",)):
        declarations.append((ns[0] or "", ns[1]))
    uri_prefix: dict[str, str] = {}
    namespaces = []
    for prefix, uri in declarations:
        if uri not in uri_prefix:
            uri_prefix[uri] = prefix
        item = {"prefix": prefix or None, "uri": uri}
        if item not in namespaces:
            namespaces.append(item)

    entries = [node for node in root.iter() if local_name(node.tag) in {"item", "entry"}]
    root_local = local_name(root.tag).lower()
    format_name = "atom" if root_local == "feed" else "rss"
    if root_local == "rdf" or any(local_name(node.tag) == "item" and node.tag.startswith("{") for node in entries):
        format_name = "rss1"
    observed: dict[str, set[str]] = defaultdict(set)
    all_nodes: set[str] = set()
    for entry in entries:
        entry_kind = local_name(entry.tag)
        def collect_paths(node: ET.Element, prefix: str) -> None:
            for child in list(node):
                path = f"{prefix}/{qname_display(child.tag, uri_prefix)}"
                all_nodes.add(path)
                collect_paths(child, path)
        collect_paths(entry, entry_kind)
        for child in list(entry):
            name = local_name(child.tag).lower()
            display = qname_display(child.tag, uri_prefix)
            if name == "title":
                observed["title"].add(f"{entry_kind}/{display}")
            elif name in {"description", "summary"}:
                observed["summary"].add(f"{entry_kind}/{display}")
            elif name == "content" or (name == "encoded" and child.tag.startswith("{")):
                observed["content"].add(f"{entry_kind}/{display}")
            elif name == "link":
                if entry_kind == "entry":
                    if child.attrib.get("rel", "alternate") == "alternate" and child.attrib.get("href"):
                        observed["url"].add(f"{entry_kind}/{display}/@href")
                elif (child.text or "").strip():
                    observed["url"].add(f"{entry_kind}/{display}")
            elif name in {"pubdate", "published"}:
                observed["published_date"].add(f"{entry_kind}/{display}")
            elif name == "updated":
                observed["updated_date"].add(f"{entry_kind}/{display}")
            elif name == "category":
                if entry_kind == "entry" and child.attrib.get("term"):
                    observed["categories"].add(f"{entry_kind}/{display}/@term")
                else:
                    observed["categories"].add(f"{entry_kind}/{display}")
    namespaces.sort(key=lambda x: (x["uri"], x["prefix"] or ""))
    modules = [
        ns for ns in namespaces
        if ns["uri"] not in {
            "http://www.w3.org/2005/Atom",
            "http://www.w3.org/1999/02/22-rdf-syntax-ns#",
            "http://purl.org/rss/1.0/",
        }
    ]
    return {
        "status": "ok",
        "checked_at": utc_now(),
        "http_status": http_status,
        "final_url": final_url,
        "format": format_name,
        "namespaces": namespaces,
        "modules": modules,
        "article_fields": {key: sorted(paths) for key, paths in sorted(observed.items())},
        "article_nodes": sorted(all_nodes),
        "error": None,
    }


def strip_external_doctype(body: bytes) -> bytes:
    """Remove external DTD declarations without loading external or internal entities."""
    start = re.search(rb"<!DOCTYPE\b", body, flags=re.IGNORECASE)
    if not start:
        return body
    quote = None
    end = None
    for index in range(start.end(), len(body)):
        char = body[index:index + 1]
        if quote:
            if char == quote:
                quote = None
            continue
        if char in (b"'", b'"'):
            quote = char
        elif char == b"[":
            raise ValueError("Internal DTD rejected for safe feed inspection")
        elif char == b">":
            end = index + 1
            break
    if end is None:
        raise ValueError("Unterminated DOCTYPE declaration")
    return body[:start.start()] + body[end:]


def inspect_feed(url: str) -> tuple[str, dict[str, Any]]:
    key = normalize_url(url)
    last_error = "Unknown inspection failure"
    for attempt in range(2):
        request = urllib.request.Request(url, headers={"User-Agent": USER_AGENT, "Accept": "application/rss+xml, application/atom+xml, application/xml, text/xml, */*"})
        try:
            class PermanentRedirectHandler(urllib.request.HTTPRedirectHandler):
                def http_error_308(self, req, fp, code, msg, headers):
                    # For these read-only GETs, 308 has same follow behavior as 307.
                    return self.http_error_307(req, fp, 307, msg, headers)

            opener = urllib.request.build_opener(PermanentRedirectHandler())
            with opener.open(request, timeout=20) as response:
                status = response.status
                final_url = response.geturl()
                body = response.read(MAX_FEED_BYTES + 1)
                if len(body) > MAX_FEED_BYTES:
                    return key, {
                        "status": "partial", "checked_at": utc_now(), "http_status": status,
                        "final_url": final_url, "format": None, "namespaces": [], "modules": [],
                        "article_fields": {}, "article_nodes": [],
                        "error": f"Response exceeds {MAX_FEED_BYTES} bytes; XML not inspected.",
                    }
                return key, inspect_body(body, final_url, status)
        except urllib.error.HTTPError as exc:
            last_error = f"HTTP {exc.code}"
            retry = exc.code in {408, 425, 429} or 500 <= exc.code <= 599
            if not retry or attempt:
                return key, inspection_error(last_error, exc.code)
        except (urllib.error.URLError, TimeoutError, OSError, ET.ParseError, ValueError) as exc:
            last_error = f"{type(exc).__name__}: {exc}"
            if attempt:
                return key, inspection_error(last_error)
        time.sleep(1.0)
    return key, inspection_error(last_error)


def inspection_error(message: str, status: int | None = None) -> dict[str, Any]:
    return {
        "status": "error", "checked_at": utc_now(), "http_status": status,
        "final_url": None, "format": None, "namespaces": [], "modules": [],
        "article_fields": {}, "article_nodes": [], "error": message[:500],
    }


def inspect_all(
    feeds: list[dict[str, Any]], cache_path: Path, force: bool = False,
    retry_failures: bool = False, retry_doctype: bool = False, workers: int = 3,
) -> dict[str, Any]:
    if cache_path.exists() and not force:
        try:
            results: dict[str, Any] = load_json(cache_path)
        except (OSError, json.JSONDecodeError):
            results = {}
    else:
        results = {}
    pending = [
        feed for feed in feeds
        if force
        or results.get(normalize_url(feed["feed_url"]), {}).get("status") in (None, "not_checked")
        or (retry_failures and results.get(normalize_url(feed["feed_url"]), {}).get("status") in ("error", "partial"))
        or (retry_doctype and any(token in (results.get(normalize_url(feed["feed_url"]), {}).get("error") or "")
                                  for token in ("DTD rejected", "DOCTYPE is not accepted")))
    ]
    if not pending:
        return results
    completed = 0
    with concurrent.futures.ThreadPoolExecutor(max_workers=workers) as executor:
        futures = {executor.submit(inspect_feed, feed["feed_url"]): feed for feed in pending}
        for index, future in enumerate(concurrent.futures.as_completed(futures), 1):
            feed = futures[future]
            try:
                key, inspection = future.result()
            except Exception as exc:  # Keep unexpected per-feed failures local.
                key = normalize_url(feed["feed_url"])
                inspection = inspection_error(f"{type(exc).__name__}: {exc}")
            results[key] = inspection
            completed += 1
            if completed % 25 == 0 or completed == len(futures):
                dump_json(cache_path, results)
            if index % 50 == 0 or index == len(futures):
                print(f"Inspected {index}/{len(futures)} pending feeds", file=sys.stderr)
    return results


def feed_display_names(feeds: list[dict[str, Any]]) -> dict[str, str]:
    by_host: dict[str, list[dict[str, Any]]] = defaultdict(list)
    parsed: dict[str, tuple[str, list[str], list[str]]] = {}
    for feed in feeds:
        parts = urllib.parse.urlsplit(feed["feed_url"])
        host = (parts.hostname or "").removeprefix("www.")
        path_parts = [urllib.parse.unquote(piece) for piece in parts.path.split("/") if piece]
        if path_parts:
            stem, extension = posixpath.splitext(path_parts[-1])
            path_parts[-1] = stem if extension else path_parts[-1]
        suffixes = list(reversed(path_parts))
        if parts.query:
            suffixes.append(f"?{parts.query}")
        if parts.port:
            suffixes.append(f"port-{parts.port}")
        suffixes.append(parts.scheme)
        if parts.username:
            suffixes.append(f"user-{parts.username}")
        parsed[feed["feed_url"]] = (host, suffixes, path_parts)
        by_host[host].append(feed)

    labels: dict[str, str] = {}
    for host, group in by_host.items():
        if not host:
            for feed in group:
                labels[feed["feed_url"]] = feed["feed_url"]
            continue

        suffixes = {feed["feed_url"]: parsed[feed["feed_url"]][1] for feed in group}
        if len(group) == 1:
            feed = group[0]
            path_parts = parsed[feed["feed_url"]][2]
            if path_parts and path_parts[-1].casefold() in {"feed", "rss", "atom"}:
                labels[feed["feed_url"]] = f"{host} - {path_parts[-1]}"
            else:
                labels[feed["feed_url"]] = host
            continue

        depths = {feed["feed_url"]: 1 for feed in group}

        def candidate(url: str) -> str:
            tokens = suffixes[url]
            suffix = tokens[:depths[url]]
            if depths[url] > len(tokens):
                suffix = [*tokens, url]
            return f"{host} - " + " - ".join(suffix) if suffix else host

        while True:
            buckets: dict[str, list[str]] = defaultdict(list)
            for feed in group:
                buckets[candidate(feed["feed_url"])].append(feed["feed_url"])
            collisions = [urls for urls in buckets.values() if len(urls) > 1]
            if not collisions:
                break
            for urls in collisions:
                for url in urls:
                    depths[url] += 1

        for feed in group:
            labels[feed["feed_url"]] = candidate(feed["feed_url"])
    return labels


def country_feed_record(feed: dict[str, Any], title: str) -> dict[str, Any]:
    inspection = feed.get("inspection") or {}
    return {
        "id": feed["id"],
        "feed_url": feed["feed_url"],
        "title": title,
        "article_fields": inspection.get("article_fields", {}),
        "article_nodes": inspection.get("article_nodes", []),
        "languages": feed.get("languages", []),
    }


def unique_country_feeds(feeds: list[dict[str, Any]]) -> list[dict[str, Any]]:
    unique: list[dict[str, Any]] = []
    seen_urls: set[str] = set()
    for feed in feeds:
        url = feed["feed_url"]
        if url in seen_urls:
            continue
        seen_urls.add(url)
        unique.append(feed)
    return unique


def opml_document(
    country_code: str,
    country_name: str,
    feeds: list[dict[str, Any]],
    display_names: dict[str, str],
) -> bytes:
    root = ET.Element("opml", {"version": "2.0"})
    head = ET.SubElement(root, "head")
    ET.SubElement(head, "title").text = f"RSS feeds: {country_name} ({country_code})"
    body = ET.SubElement(root, "body")
    country = ET.SubElement(body, "outline", {"text": country_name, "title": country_name})
    for feed in feeds:
        display_name = display_names[feed["feed_url"]]
        attrs = {
            "type": "rss",
            "text": display_name,
            "title": display_name,
            "xmlUrl": feed["feed_url"],
        }
        if feed.get("summary"):
            attrs["description"] = feed["summary"]
        if feed.get("website_url"):
            attrs["htmlUrl"] = feed["website_url"]
        if feed.get("categories"):
            attrs["category"] = ",".join(feed["categories"])
        ET.SubElement(country, "outline", attrs)
    ET.indent(root, space="  ")
    return ET.tostring(root, encoding="utf-8", xml_declaration=True) + b"\n"


def dump_json(path: Path, value: Any) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    temporary = path.with_suffix(path.suffix + ".tmp")
    temporary.write_text(json.dumps(value, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    temporary.replace(path)


def render_readme(feeds: list[dict[str, Any]], country_counts: dict[str, int], source_counts: dict[str, int]) -> str:
    successful = sum(feed["inspection"]["status"] == "ok" for feed in feeds)
    failed = sum(feed["inspection"]["status"] == "error" for feed in feeds)
    partial = sum(feed["inspection"]["status"] == "partial" for feed in feeds)
    checked = sum(feed["inspection"]["status"] != "not_checked" for feed in feeds)
    country_list = ", ".join(sorted(country_counts))
    source_lines = "\n".join(f"- `{name}`: {count} registros leídos." for name, count in sorted(source_counts.items()))
    return f"""# Catálogo RSS centralizado

Catálogo consolidado de fuentes RSS/Atom, organizado por país. OPML permite importar feeds en lectores compatibles; `data/feeds.json` conserva el registro completo y los JSON por país exponen una selección compacta de campos.

## Archivos

- `data/feeds.json`: registro canónico, una ficha por URL normalizada, con todas las asignaciones de país.
- `data/inspection-cache.json`: resultados por URL que permiten reanudar consultas interrumpidas.
- `data/countries/<ISO3>.json`: fichas de feeds correspondientes al país.
- `data/countries/<ISO3>.opml`: exportación importable de esos mismos feeds.
- `build_catalog.py`: regenera catálogos consultando los feeds actuales.

Países disponibles ({len(country_counts)}): {country_list}.

## Estructura de cada ficha JSON

- `data/feeds.json` conserva fichas completas, metadatos de procedencia e inspección.
- Cada `data/countries/<ISO3>.json` conserva su envoltura `country`, `feed_count`, `feeds`; cada feed incluye `id`, `feed_url`, `title`, `article_fields`, `article_nodes` y `languages`.
- Los nombres usan el dominio cuando basta para distinguir el feed; si se repite, añaden segmentos de ruta desde el último hacia atrás. Las fichas por país siguen el orden de su OPML.

## Campos OPML

Cada `outline` de feed usa `text` y `title` para el nombre, `description` para el resumen, `xmlUrl` para la URL RSS/Atom, `htmlUrl` para el sitio web, `category` para categorías disponibles y `type="rss"` para compatibilidad con lectores.

## Nodos de artículos RSS y Atom

El sondeo registra nodos presentes en los artículos XML servidos en la consulta. Feeds pueden omitir campos o usar extensiones.

| Campo | RSS 2.0 | Atom 1.0 |
|---|---|---|
| Título | `item/title` | `entry/title` |
| Resumen | `item/description` | `entry/summary` |
| Nota completa | `item/content:encoded` (extensión); algunos feeds usan `description` | `entry/content` |
| URL | `item/link` | `entry/link/@href` (enlace alternativo) |
| Fecha de publicación | `item/pubDate` | `entry/published` |
| Categorías | `item/category` | `entry/category/@term` |

`inspection.article_fields` guarda rutas observadas para esos campos; `inspection.article_nodes` lista nodos observados en artículos. `inspection.namespaces` enumera namespaces del documento; `inspection.modules` excluye namespaces base RSS/Atom/RDF para destacar extensiones declaradas. Una extensión declarada no siempre se usa en cada artículo.

Referencias: [RSS 2.0](https://www.rssboard.org/rss-specification), [Atom RFC 4287](https://www.rfc-editor.org/rfc/rfc4287.html), [RSS Content Module](https://www.w3.org/wiki/RssContent).

## Fuentes y consolidación

{source_lines}

Deduplicación compara URL con host en minúsculas, fragmento eliminado y puerto HTTP/HTTPS predeterminado omitido. Conserva esquema, ruta y query. Los registros sin país se excluyen; códigos `GLOBAL` explícitos se conservan en archivo `GLOBAL`. Asignaciones múltiples comparten una ficha en `feeds.json` y aparecen en cada archivo de país correspondiente. Los metadatos de cada fuente se conservan en `source_records`.

## Estado del sondeo

- Feeds canónicos: {len(feeds)}; países/grupos: {len(country_counts)}.
- Consultados: {checked}; correctos: {successful}; parciales: {partial}; errores: {failed}.
- Los errores de red, HTTP o XML quedan registrados por feed; no eliminan su entrada.

## Regeneración

Desde este directorio, ejecutar `python3 build_catalog.py`. El script reusa resultados de `data/inspection-cache.json`; use `--refresh-inspection` para volver a consultar todo, `--retry-failures` para reintentar errores/parciales o `--retry-doctype` para volver a inspeccionar feeds con DTD externo. DTD internos se rechazan. Para omitir consultas de red: `python3 build_catalog.py --skip-inspection`. Se puede indicar otra ubicación de los repos fuente con `--sources-dir RUTA`.
"""


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--sources-dir", type=Path, default=DEFAULT_SOURCES, help="Directorio que contiene los tres repositorios fuente")
    parser.add_argument("--skip-inspection", action="store_true", help="Genera catálogos sin peticiones de red")
    parser.add_argument("--refresh-inspection", action="store_true", help="Vuelve a consultar todos los feeds aunque exista cache")
    parser.add_argument("--retry-failures", action="store_true", help="Vuelve a consultar solo feeds previamente fallidos o parciales")
    parser.add_argument("--retry-doctype", action="store_true", help="Inspecciona feeds fallidos con DTD externo; DTD interno sigue bloqueado")
    args = parser.parse_args()
    sources = args.sources_dir.resolve()
    required = [
        sources / "awesome-rss-feeds",
        sources / "rss-news-list/data/news_list.json",
        sources / "news-feed-list-of-countries/database/news-feed-list-of-countries.json",
    ]
    missing = [str(path) for path in required if not path.exists()]
    if missing:
        parser.error("No se encuentran fuentes requeridas: " + ", ".join(missing))

    names = country_name_map(sources)
    raw: dict[str, dict[str, Any]] = {}
    source_counts = {
        "awesome-rss-feeds/countries/with_category": collect_awesome(sources, raw, names),
        "rss-news-list/data/news_list.json": collect_rss_news(sources, raw),
        "news-feed-list-of-countries/database + active language metadata": collect_country_json(sources, raw),
    }
    source_counts["awesome-rss-feeds/recommended/with_category (solo coincidencias con país)"] = collect_recommended_categories(sources, raw)
    feeds = [finalize_record(key, rec, names) for key, rec in sorted(raw.items()) if rec["_countries"]]
    if not args.skip_inspection:
        inspections = inspect_all(feeds, ROOT / "data/inspection-cache.json", force=args.refresh_inspection,
                                  retry_failures=args.retry_failures, retry_doctype=args.retry_doctype)
        for feed in feeds:
            feed["inspection"] = inspections.get(normalize_url(feed["feed_url"]), inspection_error("No result returned."))
        feeds = [
            feed for feed in feeds
            if not (
                feed["inspection"].get("status") == "error"
                and feed["inspection"].get("http_status") == 404
            )
        ]

    countries: dict[str, list[dict[str, Any]]] = defaultdict(list)
    for feed in feeds:
        for country in feed["countries"]:
            countries[country["code"]].append(feed)
    data_dir = ROOT / "data"
    dump_json(data_dir / "feeds.json", {"generated_at": utc_now(), "feed_count": len(feeds), "feeds": feeds})
    for code, rows in sorted(countries.items()):
        country_name = names.get(code, "Global" if code == "GLOBAL" else code)
        country_dir = data_dir / "countries"
        rows = unique_country_feeds(rows)
        display_names = feed_display_names(rows)
        rows.sort(key=lambda item: (display_names[item["feed_url"]].casefold(), item["feed_url"].casefold()))
        dump_json(
            country_dir / f"{code}.json",
            {
                "country": {"code": code, "name": country_name},
                "feed_count": len(rows),
                "feeds": [country_feed_record(feed, display_names[feed["feed_url"]]) for feed in rows],
            },
        )
        country_dir.mkdir(parents=True, exist_ok=True)
        (country_dir / f"{code}.opml").write_bytes(opml_document(code, country_name, rows, display_names))
    (ROOT / "README.md").write_text(
        render_readme(feeds, {code: len(rows) for code, rows in countries.items()}, source_counts), encoding="utf-8"
    )
    print(f"Generated {len(feeds)} unique feeds across {len(countries)} countries/groups in {ROOT}")
    for key, count in sorted(source_counts.items()):
        print(f"  {key}: {count} source records")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
