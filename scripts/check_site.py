from html.parser import HTMLParser
from pathlib import Path
from tempfile import TemporaryDirectory
from urllib.parse import unquote, urlsplit
import json
import xml.etree.ElementTree as ET

from localize import (
    LANGUAGES, ORIGIN, PROJECT, SITEMAP_NS, SOURCE, XHTML_NS,
    english_pages, localized_href, localized_route, page_route, prepare_site,
)


class Page(HTMLParser):
    def __init__(self, source):
        super().__init__()
        self.links = []
        self.ids = set()
        self.h1 = 0
        self.title = False
        self.description = False
        self.canonical = ""
        self.meta = {}
        self.id_references = set()
        self.lang = ""
        self.alternates = {}
        self.language_links = {}
        self.feed(source)

    def handle_starttag(self, tag, attrs):
        attributes = dict(attrs)
        for attr in ("aria-labelledby", "aria-describedby", "aria-controls"):
            self.id_references.update(attributes.get(attr, "").split())
        if "id" in attributes:
            identifier = attributes["id"]
            assert identifier not in self.ids, f"Duplicate ID {identifier}"
            self.ids.add(identifier)
        if tag == "html":
            self.lang = attributes.get("lang")
        elif tag == "title":
            self.title = True
        elif tag == "h1":
            self.h1 += 1
        elif tag == "meta":
            key = attributes.get("property") or attributes.get("name")
            if key:
                self.meta[key] = attributes.get("content", "")
            if key == "description":
                self.description = bool(self.meta[key])
        elif tag == "link" and attributes.get("rel") == "canonical":
            self.canonical = attributes.get("href", "")
        elif tag == "link" and attributes.get("rel") == "alternate":
            self.alternates[attributes["hreflang"]] = attributes["href"]
        elif tag == "a" and "hreflang" in attributes:
            self.language_links[attributes["hreflang"]] = attributes["href"]
        elif tag == "img":
            assert "alt" in attributes, "Image missing alt"

        if tag in {"a", "link"} and attributes.get("href"):
            self.links.append(attributes["href"])
        if tag in {"img", "script"} and attributes.get("src"):
            self.links.append(attributes["src"])


def verify_references():
    references = json.loads((PROJECT / "design-references.json").read_text())
    assert len(references) == 10
    for ref in references:
        assert len(ref["evidence"]) == 5, ref["reference"]
        assert len({item["publisher"] for item in ref["evidence"]}) == 5, ref["reference"]
        assert len({urlsplit(item["url"]).netloc for item in ref["evidence"]}) == 5, ref["reference"]
    directions = json.loads((PROJECT / "directions.json").read_text())
    for direction in directions:
        slug = direction["slug"]
        content = (SOURCE / "directions" / slug / "index.html").read_text(encoding="utf-8")
        assert "Reference research is being verified" not in content
        assert content.count("<li>") == (50 if slug in {"mosaic", "patina"} else 5), slug
        assert all(item in content for item in [
            "OpenAI", "Zed", "ElevenLabs", "EUJobs", "x.com/mcpark", "github.com/MadanChaollaPark",
        ]), slug
    assert len(directions) == 12
    print("PASS: 12 directions, 10 original design references, and required portfolio content.")


def verify_site(root):
    documents = {path: path.read_text(encoding="utf-8") for path in root.rglob("*.html")}
    pages = {path: Page(source) for path, source in documents.items()}
    routes = {page_route(path.relative_to(root)): page for path, page in pages.items()}
    source_routes = english_pages()
    local_links = 0
    for path, page in pages.items():
        assert page.h1 == 1 and page.title and page.description, f"{path}: missing title, description, or one h1"
        missing_ids = page.id_references - page.ids
        assert not missing_ids, f"{path}: missing accessibility targets {missing_ids}"
        for href in page.links:
            url = urlsplit(href)
            if url.scheme or url.netloc:
                continue
            local_links += 1
            if url.path.startswith("/"):
                target = root / unquote(url.path).lstrip("/")
            else:
                target = path.parent / unquote(url.path) if url.path else path
            if target.is_dir():
                target = target / "index.html"
            assert target.is_file(), f"{path}: broken link {href}"
            if url.fragment:
                assert url.fragment in pages[target].ids, f"{path}: missing anchor {href}"

    expected_routes = set()
    for source, source_path in source_routes.items():
        alternates = {code: localized_route(source, code) for code in LANGUAGES}
        expected_routes.update(alternates.values())
        for code, route in alternates.items():
            page = routes[route]
            assert page.canonical == ORIGIN + route, f"{route}: invalid canonical"
            assert page.lang == code, f"{route}: invalid lang"
            if not (SOURCE / code / source_path.relative_to(SOURCE)).is_file():
                assert page.ids == routes[source].ids, f"{route}: inconsistent anchors"
            if source == "/404.html":
                assert page.language_links == {lang: localized_route("/", lang) for lang in LANGUAGES}
            else:
                assert page.language_links == alternates, f"{route}: mismatched language picker"
                expected_alternates = {lang: ORIGIN + target for lang, target in alternates.items()}
                expected_alternates["x-default"] = ORIGIN + source
                assert page.alternates == expected_alternates, f"{route}: mismatched hreflang"

            for href in page.links:
                url = urlsplit(href)
                if code != "en" and not url.netloc and url.path in source_routes:
                    assert url.path in page.language_links.values(), f"{route}: untranslated link {href}"
    assert routes.keys() == expected_routes, "Missing or unexpected localized pages"

    redirects = (root / "_redirects").read_text(encoding="utf-8").splitlines()
    for original in (SOURCE / "_redirects").read_text(encoding="utf-8").splitlines():
        alias, destination, status = original.split()
        for code in LANGUAGES:
            target = localized_href(destination, code)
            assert f"{localized_route(alias, code)} {target} {status}" in redirects
            url = urlsplit(target)
            assert url.path in routes, f"Broken redirect {target}"
            assert not url.fragment or url.fragment in routes[url.path].ids, f"Broken redirect {target}"

    sitemap = ET.parse(root / "sitemap.xml")
    listed_routes = set()
    for item in sitemap.getroot():
        url = item.find(f"{{{SITEMAP_NS}}}loc").text
        route = urlsplit(url).path
        assert route not in listed_routes and routes[route].canonical == url
        listed_routes.add(route)
        alternate_entries = {
            entry.get("hreflang"): entry.get("href") for entry in item.findall(f"{{{XHTML_NS}}}link")
        }
        assert alternate_entries == routes[route].alternates, f"{route}: mismatched sitemap alternates"
    assert listed_routes == {
        route for route, page in routes.items() if "noindex" not in page.meta.get("robots", "")
    }, "Sitemap must include exactly the indexable pages"
    for route in listed_routes:
        page = routes[route]
        assert page.meta["og:url"] == page.canonical, f"{route}: mismatched sharing URL"
        assert page.meta["og:locale"] == LANGUAGES[page.lang][2], f"{route}: mismatched sharing locale"
        image = page.meta["og:image"]
        assert image.startswith(ORIGIN + "/") and (root / image.removeprefix(ORIGIN + "/")).is_file(), image

    original_sitemap = ET.parse(SOURCE / "sitemap.xml")
    assert listed_routes == {
        localized_route(urlsplit(item.text).path, code)
        for item in original_sitemap.iter(f"{{{SITEMAP_NS}}}loc") for code in LANGUAGES
    }

    contact_forms = set()
    for code in LANGUAGES:
        home = routes[localized_route("/", code)]
        assert {"main", "work", "opengo", "about", "contact"} <= home.ids
        assert home.meta.get("og:image:alt") and "/locale.js" in home.links
        assert "https://github.com/MadanChaollaPark/opengo" in home.links
        extension = routes[localized_route("/work/gptandme/", code)]
        assert "https://chromewebstore.google.com/detail/jkejkpkndbbkfjpbjecbaldjgnhjiilf" in extension.links
        for page in (home, routes[localized_route("/work/itcck/", code)]):
            forms = [href for href in page.links if href.startswith("https://docs.google.com/forms/")]
            assert len(forms) == 1 and forms[0].endswith("/viewform"), f"{page.canonical}: contact form"
            assert localized_route("/privacy/", code) in page.links, f"{page.canonical}: privacy link"
            contact_forms.update(forms)
    assert len(contact_forms) == 1, "Contact links point to different forms"

    manifest = json.loads((root / "site.webmanifest").read_text())
    for icon in manifest["icons"]:
        assert (root / icon["src"].lstrip("/")).is_file()
    assert all("mailto:" not in source for source in documents.values()), "Email contact forbidden by user"
    print(f"PASS: {len(pages)} HTML pages, {local_links} local links and assets, language links, metadata, and sitemap.")


if __name__ == "__main__":
    with TemporaryDirectory(prefix="madanpark-check-") as directory:
        root = Path(directory)
        prepare_site(root)
        verify_site(root)
    verify_references()
