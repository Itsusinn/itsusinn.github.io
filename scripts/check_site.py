"""Validate the built blog with the Python standard library only."""

import argparse
import json
import re
from datetime import datetime
from email.utils import parsedate_to_datetime
from html.parser import HTMLParser
from pathlib import Path
from urllib.parse import unquote, urljoin, urlsplit
from xml.etree import ElementTree


ROOT = Path(__file__).resolve().parents[1] / "site"
ORIGIN = "https://blogs.ihsin.dev/"
POSTS = {
    "p/linux-tips/": "Linux Tips",
    "p/java-secure-random/": "Java Secure Random",
}
PUBLISHED = {
    "Linux Tips": "2023-08-27T21:55:07+08:00",
    "Java Secure Random": "2023-08-23T00:12:51+08:00",
}


class Page(HTMLParser):
    def __init__(self, path):
        super().__init__(convert_charrefs=True)
        self.ids = set()
        self.links = []
        self.canonical = None
        self.html = path.read_text(encoding="utf-8")
        self.feed(self.html)

    def handle_starttag(self, tag, attributes):
        attributes = dict(attributes)
        if "id" in attributes:
            self.ids.add(attributes["id"])
        for key in ("href", "src"):
            if attributes.get(key):
                self.links.append(attributes[key])
        if tag == "link" and attributes.get("rel") == "canonical":
            self.canonical = attributes.get("href")


def listing_paths(directory):
    pages = sorted(
        (path for path in directory.glob("page/*/index.html") if path.parent.name.isdecimal()),
        key=lambda path: int(path.parent.name),
    )
    return [directory / "index.html", *pages]


def check(physics_simulation_sha=None):
    assert ROOT.is_dir(), "Run just build first"
    pages = {path: Page(path) for path in ROOT.rglob("*.html")}
    errors = []
    for path, page in pages.items():
        relative = path.relative_to(ROOT).as_posix()
        url = urljoin(ORIGIN, relative.removesuffix("index.html"))
        for link in page.links:
            target = urlsplit(urljoin(url, link))
            if target.scheme not in ("http", "https") or target.netloc != urlsplit(ORIGIN).netloc:
                continue
            destination = ROOT / unquote(target.path).lstrip("/")
            if destination.is_dir():
                destination /= "index.html"
            if not destination.is_file():
                errors.append(f"{relative}: missing target {link}")
            elif target.fragment and destination in pages:
                if unquote(target.fragment) not in pages[destination].ids:
                    errors.append(f"{relative}: missing anchor {link}")
    assert not errors, "\n".join(errors)

    home = pages[ROOT / "index.html"]
    assert home.canonical == ORIGIN, "Incorrect homepage canonical URL"
    listing_links = [
        urljoin(f"{ORIGIN}{path.relative_to(ROOT).as_posix()}", link)
        for path in listing_paths(ROOT)
        for link in pages[path].links
    ]
    linux_post = urljoin(ORIGIN, "p/linux-tips/")
    java_post = urljoin(ORIGIN, "p/java-secure-random/")
    assert linux_post in listing_links and java_post in listing_links, "Posts missing from blog listings"
    assert listing_links.index(linux_post) < listing_links.index(java_post), "Posts must be newest first"
    assert "FileInputStream.readBytes" not in home.html, "Homepage should contain excerpts, not full posts"
    for route, title in POSTS.items():
        page = pages[ROOT / route / "index.html"]
        assert page.canonical == urljoin(ORIGIN, route), f"Changed post URL: {route}"
        assert title in page.html

    for route, titles in {
        "archives/2023/": POSTS.values(),
        "categories/linux/": ["Linux Tips"],
        "categories/java/": ["Java Secure Random"],
        "author/ihsin/": POSTS.values(),
    }.items():
        listing = [pages[path] for path in listing_paths(ROOT / route)]
        for title in titles:
            assert any(title in page.html for page in listing), f"Missing {title} in {route}"

    for route, target in {"archives/": "", "search/": "", "post/": "", "support/": "links/", "apps/three-body/": "apps/physics-simulation/"}.items():
        page = pages[ROOT / route / "index.html"]
        assert urljoin(urljoin(ORIGIN, route), page.canonical) == urljoin(ORIGIN, target), f"Broken redirect: {route}"
        assert 'http-equiv="refresh"' in page.html

    for filename in ("index.xml", "feed_rss_updated.xml"):
        feed = ElementTree.parse(ROOT / filename)
        assert feed.findtext("./channel/link") == ORIGIN, f"Incorrect site URL in {filename}"
        self_link = feed.find("./channel/{http://www.w3.org/2005/Atom}link[@rel='self']")
        assert self_link is not None and self_link.get("href") == urljoin(ORIGIN, filename), f"Incorrect feed URL in {filename}"
        items = feed.findall("./channel/item")
        links = [item.findtext("link") for item in items]
        for route in POSTS:
            assert urljoin(ORIGIN, route) in links, f"Missing post in {filename}: {route}"
        assert all(link.startswith(urljoin(ORIGIN, "p/")) for link in links), "RSS must contain only posts"
        assert len(links) == len(set(links)), "Duplicate RSS posts"
        for item in items:
            assert item.findtext("pubDate"), "RSS date missing"
            if filename == "index.xml" and item.findtext("title") in PUBLISHED:
                assert parsedate_to_datetime(item.findtext("pubDate")) == datetime.fromisoformat(PUBLISHED[item.findtext("title")]), "Original publication date changed"
            if item.findtext("title") == "Java Secure Random":
                assert "FileInputStream.readBytes" in item.findtext("description", ""), "RSS must contain full posts"

    search = json.loads((ROOT / "search.json").read_text(encoding="utf-8"))
    locations = {item["location"].split("#")[0] for item in search["items"]}
    assert set(POSTS) <= locations, "Posts missing from native search index"
    if physics_simulation_sha is not None:
        assert re.fullmatch(r"[0-9a-f]{40}", physics_simulation_sha), "Invalid physics-simulation commit"
        app = ROOT / "apps/physics-simulation"
        manifest = json.loads((app / "version.json").read_text(encoding="utf-8"))
        assert manifest == {"repository": "Itsusinn/physics-simulation", "commit": physics_simulation_sha}, "Unexpected physics-simulation build"
        html = pages[app / "index.html"].html
        assert 'id="simulation"' in html, "Application canvas missing; placeholder was not replaced"
        assert "live_reload" not in html, "Development server output must not be published"
        assert list(app.glob("*.js")), "JavaScript loader missing"
        wasm_files = list(app.glob("*.wasm"))
        assert wasm_files, "WASM bundle missing"
        for wasm in wasm_files:
            with wasm.open("rb") as stream:
                assert stream.read(8) == b"\x00asm\x01\x00\x00\x00", f"Invalid WASM header: {wasm.name}"
        print(f"Validated physics-simulation application at commit {physics_simulation_sha}.")
    print(f"Validated {len(pages)} HTML pages: local links and anchors, legacy URLs, blog views, RSS and search.")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--require-physics-simulation", metavar="COMMIT", help="Require a production app bundle from this exact source commit")
    check(parser.parse_args().require_physics_simulation)
