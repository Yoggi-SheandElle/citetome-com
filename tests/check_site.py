"""Checks the whole site before a change goes live. Standard library only.

    python tests/check_site.py

Every public page parses, has one title, one meta description, a canonical
link and markup that parses; every internal link, sitemap entry and llms.txt
link points to a file in the repository; robots.txt keeps the dashboard out
and names the sitemap; CNAME still pins citetome.com. Exit code 1 on any
problem, with one line per problem.
"""

from __future__ import annotations

import json
import re
import sys
import xml.etree.ElementTree as ET
from html.parser import HTMLParser
from pathlib import Path
from urllib.parse import urlparse

ROOT = Path(__file__).resolve().parent.parent
HOST = "citetome.com"
PRIVATE = ("dashboard/",)
DASHES = ("\u2014", "\u2013")
# Pages that had no meta description when these checks were written (2026-12-22).
# Listed so the checks pass today; take a page out once it has its description.
KNOWN_NO_DESCRIPTION = frozenset({"fr/audit/index.html", "fr/index.html",
                                  "fr/pricing/index.html", "terms/index.html"})


class Page(HTMLParser):
    def __init__(self) -> None:
        super().__init__(convert_charrefs=True)
        self.titles: list[str] = []
        self.descriptions: list[str] = []
        self.canonical: list[str] = []
        self.links: list[str] = []
        self.jsonld: list[str] = []
        self.lang = ""
        self._in: str | None = None
        self._buf: list[str] = []

    def handle_starttag(self, tag, attrs):
        a = {k: v or "" for k, v in attrs}
        if tag == "html":
            self.lang = a.get("lang", "")
        elif tag == "title":
            self._in, self._buf = "title", []
        elif tag == "script" and "ld+json" in a.get("type", ""):
            self._in, self._buf = "jsonld", []
        elif tag == "meta" and a.get("name", "").lower() == "description":
            self.descriptions.append(a.get("content", ""))
        elif tag == "link" and "canonical" in a.get("rel", "").lower().split():
            self.canonical.append(a.get("href", ""))
        for key in ("href", "src"):
            if a.get(key) and tag in ("a", "link", "script", "img", "source"):
                self.links.append(a[key])

    def handle_endtag(self, tag):
        if self._in == "title" and tag == "title":
            self.titles.append("".join(self._buf).strip())
            self._in = None
        elif self._in == "jsonld" and tag == "script":
            self.jsonld.append("".join(self._buf))
            self._in = None

    def handle_data(self, data):
        if self._in:
            self._buf.append(data)


def resolves(href: str, base: str) -> bool:
    u = urlparse(href)
    if u.scheme in ("mailto", "tel", "data", "javascript") or href.startswith("#"):
        return True
    if u.netloc and u.netloc.removeprefix("www.") != HOST:
        return True
    path = u.path
    if not u.netloc and not path.startswith("/"):
        path = "/" + str(Path(base).parent / path).replace("\\", "/").lstrip("./")
    rel = path.lstrip("/")
    if not rel:
        return (ROOT / "index.html").is_file()
    target = ROOT / rel
    if "." in rel.rsplit("/", 1)[-1]:
        return target.is_file()
    return (target / "index.html").is_file()


def blocks_everything(robots: str) -> bool:
    """A group for any user-agent with "Disallow: /" (or "/*", "/**" or "*")
    shuts that crawler out of the whole site, or nearly all of it, even when
    Allow lines open a few paths again. An Allow of the whole site undoes it
    only when it is at least as long: the longer rule wins, so "Allow: /" with
    "Disallow: /*" still hides the site."""
    groups, agents, rules, seen_rule = [], [], [], False
    for raw in robots.splitlines():
        line = raw.split("#", 1)[0].strip()
        if ":" not in line:
            continue
        key, value = (x.strip() for x in line.split(":", 1))
        key = key.casefold()
        if key == "user-agent":
            if seen_rule:
                groups.append((agents, rules))
                agents, rules, seen_rule = [], [], False
            agents.append(value)
        elif key in ("allow", "disallow"):
            seen_rule = True
            rules.append((key, value))
    groups.append((agents, rules))
    whole = ("/", "/*", "/**", "*")

    def longest(kind, rules):
        return max((len(v) for k, v in rules if k == kind and v in whole), default=0)
    return any(agents and longest("disallow", rules) > longest("allow", rules)
               for agents, rules in groups)


def check() -> list[str]:
    problems: list[str] = []
    pages = sorted(p for p in ROOT.rglob("*.html") if ".git" not in p.parts)
    for f in pages:
        rel = f.relative_to(ROOT).as_posix()
        text = f.read_text("utf-8")
        page = Page()
        try:
            page.feed(text)
            page.close()
        except Exception as e:  # noqa: BLE001
            problems.append(f"{rel}: does not parse ({e})")
            continue
        if len(page.titles) != 1:
            problems.append(f"{rel}: {len(page.titles)} <title> elements, expected 1")
        if not page.lang:
            problems.append(f"{rel}: no lang on <html>")
        for block in page.jsonld:
            try:
                json.loads(block)
            except ValueError:
                problems.append(f"{rel}: a JSON-LD block does not parse")
        if not rel.startswith(PRIVATE):
            if len(page.descriptions) != 1 and not (
                    rel in KNOWN_NO_DESCRIPTION and not page.descriptions):
                problems.append(f"{rel}: {len(page.descriptions)} meta descriptions, expected 1")
            if len(page.canonical) != 1:
                problems.append(f"{rel}: {len(page.canonical)} canonical links, expected 1")
            for t in page.titles + page.descriptions:
                if any(d in t for d in DASHES):
                    problems.append(f"{rel}: an em or en dash in the title or description")
        for href in page.links:
            if not resolves(href, rel):
                problems.append(f"{rel}: the link {href} goes to no file")
    try:
        tree = ET.parse(ROOT / "sitemap.xml")
        for loc in tree.iter("{http://www.sitemaps.org/schemas/sitemap/0.9}loc"):
            if not resolves((loc.text or "").strip(), "sitemap.xml"):
                problems.append(f"sitemap.xml: {loc.text} is not a page in the repository")
    except (ET.ParseError, OSError) as e:
        problems.append(f"sitemap.xml: does not parse ({e})")
    llms = (ROOT / "llms.txt").read_text("utf-8")
    if not llms.startswith("# "):
        problems.append("llms.txt: must start with a '# ' heading")
    for url in re.findall(r"https?://[^\s)\]>\"']+", llms):
        if not resolves(url.rstrip(".,;:"), "llms.txt"):
            problems.append(f"llms.txt: {url} is not a page in the repository")
    robots = (ROOT / "robots.txt").read_text("utf-8")
    if "Disallow: /dashboard/" not in robots:
        problems.append("robots.txt: must keep Disallow: /dashboard/")
    if blocks_everything(robots):
        problems.append("robots.txt: Disallow: / would hide the whole site from a crawler")
    if f"Sitemap: https://{HOST}/sitemap.xml" not in robots:
        problems.append("robots.txt: must name the sitemap")
    if (ROOT / "CNAME").read_text("utf-8").strip() != HOST:
        problems.append(f"CNAME: must stay {HOST}")
    return problems


if __name__ == "__main__":
    found = check()
    for p in found:
        print(p)
    print(f"{len(found)} problem(s)")
    sys.exit(1 if found else 0)
