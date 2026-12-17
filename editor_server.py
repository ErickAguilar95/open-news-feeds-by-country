#!/usr/bin/env python3
"""Local web editor for country OPML and JSON feed catalogs."""

from __future__ import annotations

import json
import ipaddress
import re
import socket
import tempfile
import urllib.error
import urllib.request
import xml.etree.ElementTree as ET
from http.server import SimpleHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.parse import parse_qs, urlparse

ROOT = Path(__file__).resolve().parent
DATA = ROOT / "data" / "countries"
WEB = ROOT / "web-editor"
CODE_RE = re.compile(r"^[A-Z0-9]{2,8}$")
PREVIEW_LIMIT = 1_000_000


def validate_preview_url(url: str) -> str:
    parsed = urlparse(url)
    if parsed.scheme not in ("http", "https") or not parsed.hostname or parsed.username or parsed.password:
        raise ValueError("URL de feed no válida.")
    port = parsed.port or (443 if parsed.scheme == "https" else 80)
    try:
        addresses = socket.getaddrinfo(parsed.hostname, port, type=socket.SOCK_STREAM)
    except OSError as error:
        raise ValueError("No se pudo resolver el servidor del feed.") from error
    if not addresses or any(not ipaddress.ip_address(address[4][0]).is_global for address in addresses):
        raise ValueError("La vista previa solo admite servidores públicos.")
    return url


class PublicFeedRedirect(urllib.request.HTTPRedirectHandler):
    def redirect_request(self, req, fp, code, msg, headers, newurl):
        validate_preview_url(newurl)
        return super().redirect_request(req, fp, code, msg, headers, newurl)


def read_feed_preview(url: str) -> str:
    validate_preview_url(url)
    request = urllib.request.Request(url, headers={
        "User-Agent": "RSS-Catalog-Editor/1.0",
        "Accept": "application/rss+xml, application/atom+xml, application/xml, text/xml, */*;q=0.5",
    })
    opener = urllib.request.build_opener(PublicFeedRedirect())
    with opener.open(request, timeout=10) as response:
        raw = response.read(PREVIEW_LIMIT + 1)
        if len(raw) > PREVIEW_LIMIT:
            raise ValueError("El feed supera el límite de vista previa de 1 MB.")
        charset = response.headers.get_content_charset()
    if not charset:
        declaration = re.search(rb"<\?xml[^>]+encoding=[\"']([^\"']+)", raw[:256], re.IGNORECASE)
        charset = declaration.group(1).decode("ascii", "ignore") if declaration else "utf-8"
    try:
        return raw.decode(charset, errors="replace")
    except LookupError:
        return raw.decode("utf-8", errors="replace")


def country_files(code: str) -> tuple[Path, Path]:
    code = code.upper()
    if not CODE_RE.fullmatch(code):
        raise ValueError("Código de país inválido.")
    return DATA / f"{code}.opml", DATA / f"{code}.json"


def get_outline_nodes(parent: ET.Element) -> list[ET.Element]:
    return [node for node in parent.iter("outline") if node.get("xmlUrl")]


def read_country(code: str) -> dict:
    opml_path, json_path = country_files(code)
    if not opml_path.is_file() or not json_path.is_file():
        raise FileNotFoundError("No existen ambos archivos para ese país.")
    root = ET.parse(opml_path).getroot()
    body = root.find("body")
    json_doc = json.loads(json_path.read_text(encoding="utf-8"))
    json_feeds = json_doc.get("feeds", [])
    by_url = {str(feed.get("feed_url", "")): feed for feed in json_feeds}
    country_outline = next((node for node in root.iter("outline") if not node.get("xmlUrl")), None)
    name = json_doc.get("country", {}).get("name") or (country_outline.get("text") if country_outline is not None else code)
    feeds = []
    for node in get_outline_nodes(body or root):
        url = node.get("xmlUrl", "")
        extra = by_url.get(url, {})
        feeds.append({
            "id": extra.get("id", url), "feed_url": url,
            "title": node.get("title") or node.get("text") or extra.get("title", ""),
            "text": node.get("text") or node.get("title") or extra.get("title", ""),
            "description": node.get("description", ""), "website_url": node.get("htmlUrl", ""),
            "category": node.get("category", ""), "type": node.get("type", "rss"),
            "article_fields": extra.get("article_fields", {}),
            "article_nodes": extra.get("article_nodes", []), "languages": extra.get("languages", []),
        })
    return {"country": {"code": code.upper(), "name": name}, "feeds": feeds}


def validate_feed(feed: dict, index: int) -> dict:
    if not isinstance(feed, dict):
        raise ValueError(f"Registro {index}: formato inválido.")
    url = str(feed.get("feed_url", "")).strip()
    if urlparse(url).scheme not in ("http", "https") or not urlparse(url).netloc:
        raise ValueError(f"Registro {index}: URL del feed debe usar http o https.")
    for key in ("title", "text"):
        if not str(feed.get(key, "")).strip():
            raise ValueError(f"Registro {index}: {key} es obligatorio.")
    fields, nodes, languages = feed.get("article_fields"), feed.get("article_nodes"), feed.get("languages")
    if not isinstance(fields, dict) or not isinstance(nodes, list) or not isinstance(languages, list):
        raise ValueError(f"Registro {index}: completa configuración JSON (article_fields, article_nodes y languages).")
    return {**feed, "feed_url": url, "title": str(feed["title"]).strip(), "text": str(feed["text"]).strip(),
            "article_fields": fields, "article_nodes": nodes, "languages": languages}


def save_country(code: str, payload: dict) -> None:
    opml_path, json_path = country_files(code)
    current = read_country(code)
    rows = [validate_feed(feed, i + 1) for i, feed in enumerate(payload.get("feeds", []))]
    urls = [feed["feed_url"] for feed in rows]
    if len(urls) != len(set(urls)):
        raise ValueError("Hay URLs duplicadas en este país.")

    tree = ET.parse(opml_path)
    root = tree.getroot()
    body = root.find("body")
    if body is None:
        body = ET.SubElement(root, "body")
    parent = next((node for node in body.iter("outline") if not node.get("xmlUrl")), body)
    # Remove current feed rows while preserving country/group outline metadata.
    for node in list(parent):
        if node.tag == "outline" and node.get("xmlUrl"):
            parent.remove(node)
    for feed in rows:
        attrs = {"type": feed.get("type") or "rss", "text": feed["text"], "title": feed["title"],
                 "xmlUrl": feed["feed_url"]}
        for key, attr in (("description", "description"), ("website_url", "htmlUrl"), ("category", "category")):
            if str(feed.get(key, "")).strip():
                attrs[attr] = str(feed[key]).strip()
        ET.SubElement(parent, "outline", attrs)
    country = current["country"]
    json_doc = {"country": country, "feed_count": len(rows), "feeds": [
        {"id": str(feed.get("id") or feed["feed_url"]), "feed_url": feed["feed_url"], "title": feed["title"],
         "article_fields": feed["article_fields"], "article_nodes": feed["article_nodes"], "languages": feed["languages"]}
        for feed in rows
    ]}
    ET.indent(tree, space="  ")
    opml_bytes = ET.tostring(root, encoding="utf-8", xml_declaration=True)
    json_bytes = (json.dumps(json_doc, ensure_ascii=False, indent=2) + "\n").encode("utf-8")
    staged = []
    try:
        for target, content in ((opml_path, opml_bytes), (json_path, json_bytes)):
            with tempfile.NamedTemporaryFile(dir=target.parent, delete=False) as temp:
                temp.write(content)
                staged.append((Path(temp.name), target))
        for temp, target in staged:
            temp.replace(target)
    finally:
        for temp, _ in staged:
            temp.unlink(missing_ok=True)


class Handler(SimpleHTTPRequestHandler):
    def __init__(self, *args, **kwargs):
        super().__init__(*args, directory=str(WEB), **kwargs)

    def do_GET(self):
        parsed = urlparse(self.path)
        if parsed.path == "/api/countries":
            countries = []
            for path in sorted(DATA.glob("*.json")):
                if not (DATA / f"{path.stem}.opml").exists():
                    continue
                try:
                    country = json.loads(path.read_text(encoding="utf-8")).get("country", {})
                    countries.append({"code": path.stem, "name": country.get("name") or path.stem})
                except (OSError, json.JSONDecodeError):
                    countries.append({"code": path.stem, "name": path.stem})
            return self.send_json({"countries": countries})
        if parsed.path == "/api/country":
            try:
                code = parse_qs(parsed.query).get("code", [""])[0]
                return self.send_json(read_country(code))
            except (ValueError, FileNotFoundError, ET.ParseError, json.JSONDecodeError) as error:
                return self.send_json({"error": str(error)}, 400)
        if parsed.path == "/api/feed-preview":
            try:
                url = parse_qs(parsed.query).get("url", [""])[0]
                return self.send_json({"content": read_feed_preview(url)})
            except (ValueError, OSError, urllib.error.URLError, TimeoutError) as error:
                reason = str(error.reason) if isinstance(error, urllib.error.URLError) else str(error)
                return self.send_json({"error": reason or "No se pudo obtener el feed."}, 502)
        return super().do_GET()

    def do_POST(self):
        if urlparse(self.path).path != "/api/country":
            self.send_error(404)
            return
        try:
            length = int(self.headers.get("Content-Length", "0"))
            payload = json.loads(self.rfile.read(length))
            code = str(payload.get("country", {}).get("code", ""))
            save_country(code, payload)
            self.send_json({"ok": True})
        except (ValueError, FileNotFoundError, ET.ParseError, json.JSONDecodeError) as error:
            self.send_json({"error": str(error)}, 400)

    def send_json(self, value: dict, status: int = 200):
        raw = json.dumps(value, ensure_ascii=False).encode("utf-8")
        self.send_response(status)
        self.send_header("Content-Type", "application/json; charset=utf-8")
        self.send_header("Content-Length", str(len(raw)))
        self.send_header("Cache-Control", "no-store")
        self.end_headers()
        self.wfile.write(raw)


if __name__ == "__main__":
    server = ThreadingHTTPServer(("127.0.0.1", 8000), Handler)
    print("Editor disponible en http://127.0.0.1:8000")
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        print("\nEditor detenido.")
    finally:
        server.server_close()
