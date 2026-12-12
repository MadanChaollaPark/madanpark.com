"""Prepare a static copy of the portfolio with its translated routes."""
import argparse
import html
from html.parser import HTMLParser
from http.server import SimpleHTTPRequestHandler, ThreadingHTTPServer
import json
from functools import partial
from pathlib import Path
import re
from shutil import copytree
from tempfile import TemporaryDirectory
from urllib.parse import urlsplit, urlunsplit
import xml.etree.ElementTree as ET

PROJECT = Path(__file__).resolve().parents[1]
SOURCE = PROJECT / "site"
ORIGIN = "https://madanpark.com"
LANGUAGES = {
    "en": ("English", "Languages", "en_US"),
    "ko": ("한국어", "언어 선택", "ko_KR"),
    "it": ("Italiano", "Lingue", "it_IT"),
    "fr": ("Français", "Langues", "fr_FR"),
}
LANGUAGE_CODES = tuple(LANGUAGES)[1:]
TEXT_ATTRIBUTES = {"alt", "aria-label", "data-chapter", "title"}
META_DESCRIPTIONS = {"description", "og:title", "og:description", "og:image:alt"}
RUNTIME_MESSAGES = {
    "/atelier.js": (
        "Switch to light mode", "Switch to dark mode", "Animation off: reduced motion preference",
        "Resume animation", "Pause animation", "Let curiosity wander", "Bring it into focus",
        "A little structure. A clearer direction.", "A little curiosity changes the shape of things.",
    ),
    "/directions/directions.js": ("Switch to light mode", "Switch to dark mode"),
    "/directions/patina/wear.js": (
        "10 Lumen · final layer", "{percent}% worn", "All layers revealed",
        "Reveal next layer ↓", "Reveal this layer ↓", "{style} revealed in {section}.",
        "Surface restored to Raw.", "Interactive surface unavailable",
    ),
}
ARCADE_MESSAGES = (
    "QUEST COMPLETE · SOLD", "A focused place for careers in European affairs. Built and sold.",
    "OPEN SOURCE · LOCAL FIRST",
    "A prompt counter for your AI conversations. Understand your habits while keeping your data on your own device.",
    "EXPERIMENT · ACCESSIBILITY", "Exploring webcam ASL fingerspelling as an interface to ChatGPT.",
)
CONTAINS_TEXT = re.compile(r"[a-zA-Z]")
SKIP_ELEMENTS = {"style", "script"}
SITEMAP_NS = "http://www.sitemaps.org/schemas/sitemap/0.9"
XHTML_NS = "http://www.w3.org/1999/xhtml"


def page_route(path):
    return "/" + path.as_posix().removesuffix("index.html")


def localized_route(route, language):
    return route if language == "en" else f"/{language}{route}"


def localized_href(href, language):
    target = urlsplit(href)
    # The dedicated Korean homepage has its own selection of projects.
    if language == "ko" and target.path == "/":
        if target.fragment == "callmemaybe":
            target = target._replace(fragment="work")
        elif target.fragment == "hackathons":
            target = target._replace(path="/directions/", fragment="")
    return urlunsplit(target._replace(path=localized_route(target.path, language)))


def english_pages():
    return {
        page_route(path.relative_to(SOURCE)): path
        for path in SOURCE.rglob("*.html")
        if path.relative_to(SOURCE).parts[0] not in LANGUAGE_CODES
    }


def language_picker(route, language):
    # On an error page the links give visitors a way back into the portfolio.
    target_route = "/" if route == "/404.html" else route
    links = []
    for code, (name, _, _) in LANGUAGES.items():
        current = ' aria-current="page"' if code == language and route != "/404.html" else ""
        links.append(
            f'<li><a href="{localized_route(target_route, code)}" '
            f'lang="{code}" hreflang="{code}"{current}>{name}</a></li>'
        )
    name, label, _ = LANGUAGES[language]
    short = language.upper()
    return (
        f'<details class="language-picker"><summary aria-label="{short} · {label} · {name}">'
        f'{short}</summary><ul>{"".join(links)}</ul></details>'
    )


class LocalizedPage(HTMLParser):
    def __init__(self, source, routes, route, language, messages):
        super().__init__(convert_charrefs=True)
        self.source = source
        self.routes = routes
        self.route = route
        self.language = language
        self.messages = messages
        self.offsets = [0, *(match.end() for match in re.finditer("\n", source))]
        self.edits = []
        self.skip = None
        self.in_header = False
        self.has_header_controls = False

    def source_position(self):
        line, column = self.getpos()
        return self.offsets[line - 1] + column

    def translate(self, value):
        text = " ".join(value.split())
        if self.language == "en" or not CONTAINS_TEXT.search(text):
            return value
        if text not in self.messages:
            raise ValueError(f"Missing {self.language} translation on {self.route}: {text!r}")
        return self.messages[text]

    def localize_link(self, url):
        target = urlsplit(url)
        if target.scheme or target.netloc or target.path not in self.routes:
            return url
        return localized_href(url, self.language)

    def handle_starttag(self, tag, attrs):
        attributes = dict(attrs)
        position = self.source_position()
        if tag in SKIP_ELEMENTS or attributes.get("translate") == "no":
            self.skip = tag
        if tag == "header":
            self.in_header = True

        changes = {}
        if tag == "html":
            changes["lang"] = self.language
            if self.language != "en":
                keys = dict.fromkeys(
                    key
                    for script, messages in RUNTIME_MESSAGES.items()
                    if f'src="{script}"' in self.source
                    for key in messages
                )
                if self.route == "/directions/arcade/":
                    keys.update(dict.fromkeys(ARCADE_MESSAGES))
                if keys:
                    changes["data-copy"] = json.dumps(
                        {key: self.translate(key) for key in keys}, ensure_ascii=False, separators=(",", ":")
                    )
        if tag == "a" and "href" in attributes:
            changes["href"] = self.localize_link(attributes["href"])
        if tag == "link" and attributes.get("rel") == "canonical":
            changes["href"] = ORIGIN + localized_route(self.route, self.language)
        if tag == "meta":
            key = attributes.get("name", attributes.get("property"))
            if key in META_DESCRIPTIONS:
                changes["content"] = self.translate(attributes["content"])
            elif key == "og:url":
                changes["content"] = ORIGIN + localized_route(self.route, self.language)

        for name, value in attrs:
            if name in TEXT_ATTRIBUTES and value:
                changes[name] = self.translate(value)
        if any(attributes.get(name) != value for name, value in changes.items()):
            start_tag = self.get_starttag_text()
            # Preserve untouched start tags, including the original SVG geometry.
            attributes.update(changes)
            formatted = "".join(
                f' {name}="{html.escape(value, quote=True)}"' if value is not None else f" {name}"
                for name, value in attributes.items()
            )
            end = "/>" if start_tag.endswith("/>") else ">"
            self.edits.append((position, position + len(start_tag), f"<{tag}{formatted}{end}"))

        if tag == "script" and attributes.get("src") in RUNTIME_MESSAGES:
            earlier_scripts = self.source[:position]
            if not any(f'src="{script}"' in earlier_scripts for script in RUNTIME_MESSAGES):
                self.edits.append((position, position, '<script src="/locale.js" defer></script>'))
        if self.in_header and "header-controls" in attributes.get("class", "").split():
            after_tag = position + len(self.get_starttag_text())
            self.edits.append((after_tag, after_tag, language_picker(self.route, self.language)))
            self.has_header_controls = True

    def handle_endtag(self, tag):
        position = self.source_position()
        if self.skip == tag:
            self.skip = None
        if tag == "header":
            if not self.has_header_controls:
                self.edits.append((position, position, language_picker(self.route, self.language)))
            self.in_header = False
        if tag == "head":
            additions = ['<link rel="stylesheet" href="/locale.css">']
            if self.route != "/404.html":
                additions.extend(
                    f'<link rel="alternate" hreflang="{code}" href="{ORIGIN}{localized_route(self.route, target)}">'
                    for code, target in [(code, code) for code in LANGUAGES] + [("x-default", "en")]
                )
            if 'property="og:type"' in self.source:
                additions.append(f'<meta property="og:locale" content="{LANGUAGES[self.language][2]}">')
            self.edits.append((position, position, "\n  ".join(additions) + "\n"))

    def handle_data(self, data):
        if self.skip or self.language == "en":
            return
        translation = self.translate(data)
        if translation != data and translation != " ".join(data.split()):
            position = self.source_position()
            end = self.source.find("<", position)
            raw = self.source[position:end]
            leading = raw[:len(raw) - len(raw.lstrip())]
            trailing = raw[len(raw.rstrip()):]
            if translation.startswith((".", ",")):
                leading = ""
            self.edits.append((position, end, leading + html.escape(translation, quote=False) + trailing))

    def render(self):
        self.feed(self.source)
        self.close()
        result = self.source
        for start, end, value in sorted(self.edits, reverse=True):
            result = result[:start] + value + result[end:]
        return result


def localize_sitemap(destination):
    ET.register_namespace("", SITEMAP_NS)
    ET.register_namespace("xhtml", XHTML_NS)
    sitemap = destination / "sitemap.xml"
    tree = ET.parse(sitemap)
    root = tree.getroot()
    for english in list(root):
        location = english.find(f"{{{SITEMAP_NS}}}loc")
        route = urlsplit(location.text).path
        for code in LANGUAGES:
            item = english if code == "en" else ET.SubElement(root, f"{{{SITEMAP_NS}}}url")
            if code != "en":
                ET.SubElement(item, f"{{{SITEMAP_NS}}}loc").text = ORIGIN + localized_route(route, code)
            for alternate in [*LANGUAGES, "x-default"]:
                url = ORIGIN + localized_route(route, "en" if alternate == "x-default" else alternate)
                ET.SubElement(item, f"{{{XHTML_NS}}}link", rel="alternate", hreflang=alternate, href=url)
    ET.indent(tree, space="  ")
    tree.write(sitemap, encoding="utf-8", xml_declaration=True)


def localize_redirects(destination):
    redirects = destination / "_redirects"
    original = redirects.read_text(encoding="utf-8")
    localized = []
    for line in original.splitlines():
        parts = line.split()
        if len(parts) != 3 or not parts[1].startswith("/#"):
            continue
        route, target, status = parts
        localized.extend(
            f"{localized_route(route, code)} {localized_href(target, code)} {status}"
            for code in LANGUAGE_CODES
        )
    redirects.write_text(original.rstrip() + "\n" + "\n".join(localized) + "\n", encoding="utf-8")


def prepare_site(destination):
    copytree(SOURCE, destination, dirs_exist_ok=True)
    pages = english_pages()
    translations = {
        code: json.loads((PROJECT / "locales" / f"{code}.json").read_text(encoding="utf-8"))
        for code in LANGUAGE_CODES
    }
    for route, path in pages.items():
        english = path.read_text(encoding="utf-8")
        relative = path.relative_to(SOURCE)
        for code in LANGUAGES:
            if code != "en" and (SOURCE / code / relative).is_file():
                continue
            page = LocalizedPage(english, pages, route, code, translations.get(code, {}))
            parent = destination if code == "en" else destination / code
            target = parent / relative
            target.parent.mkdir(parents=True, exist_ok=True)
            target.write_text(page.render(), encoding="utf-8")
    localize_sitemap(destination)
    localize_redirects(destination)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    action = parser.add_mutually_exclusive_group(required=True)
    action.add_argument("--output", type=Path)
    action.add_argument("--serve", type=int, metavar="PORT")
    args = parser.parse_args()
    if args.output is not None:
        prepare_site(args.output)
        return
    with TemporaryDirectory(prefix="madanpark-") as temp:
        prepare_site(Path(temp))
        handler = partial(SimpleHTTPRequestHandler, directory=temp)
        with ThreadingHTTPServer(("127.0.0.1", args.serve), handler) as server:
            print(f"Serving the portfolio at http://127.0.0.1:{args.serve}", flush=True)
            try:
                server.serve_forever()
            except KeyboardInterrupt:
                pass


if __name__ == "__main__":
    main()
