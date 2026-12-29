"""Reading a lead's website politely and turning HTML into clean text for the agent (standard library only)."""
from __future__ import annotations

import re
import urllib.robotparser
from html.parser import HTMLParser
from urllib.parse import urljoin, urlparse

USER_AGENT = "coldcrm-research/0.1 (+self-hosted CRM; respects robots.txt)"
SKIP_TAGS = {"script", "style", "noscript", "svg", "template", "iframe"}
BLOCK_TAGS = {"p", "div", "section", "article", "li", "br", "h1", "h2", "h3", "h4", "tr", "header", "footer"}
MAX_CHARS = 12_000


class _TextExtractor(HTMLParser):
    def __init__(self) -> None:
        super().__init__(convert_charrefs=True)
        self.parts: list[str] = []
        self.skip = 0
        self.title = ""
        self._in_title = False
        self.links: list[str] = []

    def handle_starttag(self, tag, attrs):
        if tag in SKIP_TAGS:
            self.skip += 1
        if tag == "title":
            self._in_title = True
        if tag == "a":
            href = dict(attrs).get("href")
            if href:
                self.links.append(href)
        if tag in BLOCK_TAGS:
            self.parts.append("\n")

    def handle_endtag(self, tag):
        if tag in SKIP_TAGS and self.skip:
            self.skip -= 1
        if tag == "title":
            self._in_title = False

    def handle_data(self, data):
        if self._in_title:
            self.title += data
        elif not self.skip:
            self.parts.append(data)


def html_to_text(html: str) -> dict:
    """Returns {"title", "text", "links"}; whitespace collapsed, capped at MAX_CHARS."""
    p = _TextExtractor()
    p.feed(html)
    text = re.sub(r"[ \t\r\f\v]+", " ", "".join(p.parts))
    text = re.sub(r"\n\s*\n+", "\n", text).strip()
    return {"title": p.title.strip(), "text": text[:MAX_CHARS], "links": p.links}


def same_site_links(base_url: str, links: list[str], limit: int = 3) -> list[str]:
    """A few same-domain pages worth reading next (about, services, blog)."""
    host = urlparse(base_url).netloc
    want = re.compile(r"about|service|product|solution|blog|news|team|work|case", re.IGNORECASE)
    out = []
    for href in links:
        u = urljoin(base_url, href).split("#")[0]
        if urlparse(u).netloc == host and want.search(u) and u not in out and u.rstrip("/") != base_url.rstrip("/"):
            out.append(u)
    return out[:limit]


def allowed_by_robots(url: str, robots_txt: str | None) -> bool:
    if not robots_txt:
        return True
    rp = urllib.robotparser.RobotFileParser()
    rp.parse(robots_txt.splitlines())
    return rp.can_fetch(USER_AGENT, url)


def fetch_site(url: str, max_pages: int = 3, timeout: float = 15.0) -> list[dict]:
    """Fetch the home page plus a few same-site pages (needs httpx). Returns [{"url", "title", "text"}]."""
    import httpx

    if not urlparse(url).scheme:
        url = "https://" + url
    pages: list[dict] = []
    with httpx.Client(headers={"User-Agent": USER_AGENT}, timeout=timeout, follow_redirects=True) as c:
        root = f"{urlparse(url).scheme}://{urlparse(url).netloc}"
        try:
            r = c.get(root + "/robots.txt")
            robots = r.text if r.status_code == 200 else None
        except httpx.HTTPError:
            robots = None
        queue = [url]
        while queue and len(pages) < max_pages:
            u = queue.pop(0)
            if not allowed_by_robots(u, robots):
                continue
            try:
                r = c.get(u)
            except httpx.HTTPError:
                continue
            if r.status_code != 200 or "html" not in r.headers.get("content-type", ""):
                continue
            d = html_to_text(r.text)
            pages.append({"url": str(r.url), "title": d["title"], "text": d["text"]})
            if len(pages) == 1:
                queue += same_site_links(str(r.url), d["links"], max_pages - 1)
    return pages
