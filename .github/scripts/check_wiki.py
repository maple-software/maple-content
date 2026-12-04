import argparse
from dataclasses import dataclass, field
import json
import os
from pathlib import Path
import re
import subprocess
import sys
import unicodedata
from urllib.parse import unquote, urlsplit

from babel.localedata import locale_identifiers
from markdown_it import MarkdownIt
from mdit_py_plugins.footnote import footnote_plugin
from ruamel.yaml import YAML, YAMLError


IMAGE_TYPES = {".png", ".jpg", ".jpeg", ".webp", ".gif", ".svg"}
LANGUAGES = {name.replace("_", "-") for name in locale_identifiers()}
LANGUAGES.update(f"{parts[0]}-{parts[2]}" for name in locale_identifiers()
                 if len(parts := name.split("_")) == 3 and len(parts[1]) == 4)
SLUG_PART = re.compile(r"[a-z0-9](?:[a-z0-9-]*[a-z0-9])?")
NOTICES = {"legal", "incomplete", "stub"}


@dataclass
class Report:
    errors: int = 0

    def issue(self, path, message, line=1, *, warning=False):
        level = "warning" if warning else "error"
        if not warning:
            self.errors += 1
        if os.environ.get("GITHUB_ACTIONS") == "true":
            def escape(value):
                return str(value).replace("%", "%25").replace("\r", "%0D").replace("\n", "%0A")
            name = escape(path.as_posix()).replace(",", "%2C").replace(":", "%3A")
            print(f"::{level} file={name},line={line}::{escape(message)}")
        else:
            print(f"{path}:{line}: {level}: {message}")


@dataclass
class Page:
    path: Path
    slug: str
    language: str
    anchors: set[str] = field(default_factory=set)
    links: list[tuple[str, bool, int]] = field(default_factory=list)


def field_error(page, key, value):
    if key in {"title", "description"}:
        if not isinstance(value, str):
            return f"{key} must be text."
    elif key == "outdated_translation":
        if not isinstance(value, bool):
            return "outdated_translation must be a boolean."
        if value and page.language == "en":
            return "Only translations can be marked outdated."
    elif key == "notices":
        if not isinstance(value, list) or any(not isinstance(n, str) or n not in NOTICES for n in value):
            return "notices must be a list of legal, incomplete, or stub."
        if value and not page.slug:
            return "Notices belong on articles."
    else:
        return f"Unknown front matter key {key!r}."


def front_matter(text, page, report):
    lines = text.splitlines(keepends=True)
    if not lines or lines[0].rstrip() != "---":
        return "", text, 0
    end = next((i for i in range(1, len(lines)) if lines[i].rstrip() in {"---", "..."}), None)
    if end is None:
        if len(lines) > 1 and re.match(r"^[\w-]+:", lines[1]):
            report.issue(page.path, "Unclosed YAML front matter.")
        return "", text, 0

    fields = "".join(lines[1:end])
    title = ""
    try:
        yaml = YAML(typ="safe")
        meta = yaml.load(fields)
        if meta is not None and not isinstance(meta, dict):
            report.issue(page.path, "Front matter must be a mapping.", 2)
        elif meta:
            if isinstance(meta.get("title"), str):
                title = meta["title"].strip()
            errors = {key: message for key, value in meta.items() if (message := field_error(page, key, value))}
            if errors:
                positions = {str(k.value): k.start_mark.line + 2 for k, _ in yaml.compose(fields).value}
                for key, message in errors.items():
                    report.issue(page.path, message, positions.get(str(key), 2))
    except (YAMLError, ValueError, OverflowError) as exc:
        mark = getattr(exc, "problem_mark", None)
        report.issue(page.path, getattr(exc, "problem", None) or str(exc), mark.line + 2 if mark else 2)
    return title, "".join(lines[end + 1:]), end + 1


def markdown_parser(home):
    parser = MarkdownIt("commonmark", {"html": not home}).enable(["table", "strikethrough"])
    if not home:
        parser.use(footnote_plugin)
    parser.validateLink = lambda url: True
    return parser


ARTICLE = markdown_parser(home=False)
HOME = markdown_parser(home=True)


def heading_id(text):
    result = []
    for char in text:
        if char == " ":
            result.append("-")
        elif char in "-_İ":
            result.append(char)
        elif ord(char) <= 0xFFFF and (char.isalpha() or unicodedata.category(char) == "Nd"):
            result.append(char.lower())
    return "".join(result)


def inlines(children):
    for token in children:
        yield token
        if token.children:
            yield from inlines(token.children)


def read_page(page, report):
    title, body, offset = front_matter(page.path.read_text(encoding="utf-8-sig"), page, report)
    tokens = (ARTICLE if page.slug else HOME).parse(body)
    top_blocks = [t for t in tokens if t.level == 0 and t.nesting >= 0]
    card_count = 0
    line = offset + 1
    for i, token in enumerate(tokens):
        if token.map:
            line = offset + token.map[0] + 1
        if token.type == "heading_open":
            children = list(inlines(tokens[i + 1].children or []))
            label = "".join(t.content for t in children if t.type in {"text", "code_inline"})
            base = heading_id(label) or "section"
            anchor = base
            number = 0
            while anchor in page.anchors:
                number += 1
                anchor = f"{base}-{number}"
            page.anchors.add(anchor)
            if not page.slug and token.level == 0 and token.tag == "h1":
                card_count += 1
                if not label.strip():
                    report.issue(page.path, "Each home card needs a title.", line)
        for child in inlines(token.children or []):
            if child.type == "link_open":
                page.links.append((child.attrs["href"], False, line))
            elif child.type == "image":
                page.links.append((child.attrs["src"], True, line))

    if page.slug:
        if title:
            page.anchors.add(heading_id(title))
        else:
            report.issue(page.path, "Each article edition needs a nonblank title in its front matter.")
    else:
        page.anchors.add("maple-wiki")
        if not card_count or top_blocks[0].tag != "h1":
            report.issue(page.path, "Start the wiki home with a # card heading.", offset + 1)
        for i, block in enumerate(top_blocks):
            if block.tag == "h1" and (i + 1 == len(top_blocks) or top_blocks[i + 1].type != "paragraph_open"):
                report.issue(page.path, "Add a description paragraph after the card heading.", offset + block.map[0] + 1)


def resolve_wiki_path(path, article_slug):
    if path == "/wiki" or path.startswith("/wiki/"):
        parts = []
        path = path.removeprefix("/wiki").removeprefix("/")
    else:
        parts = article_slug.split("/") if article_slug else []
    if path.startswith("/") or "//" in path:
        raise ValueError("Invalid wiki path")
    for raw in path.split("/"):
        if not raw:
            continue
        part = unquote(raw)
        if "/" in part or ":" in part:
            raise ValueError("Invalid wiki path")
        if part == "..":
            if not parts:
                raise ValueError("Path leaves the wiki")
            parts.pop()
        elif part != ".":
            parts.append(part)
    return "/".join(parts)


def check_link(url, image, page, pages, assets):
    try:
        dest = urlsplit(url)
        decoded = unquote(url)
        if not url or "\\" in decoded or any(unicodedata.category(c) == "Cc" for c in decoded) or url.startswith("//"):
            return f"Unsupported destination {url!r}."
        if dest.scheme or (url.startswith("/") and dest.path != "/wiki" and not dest.path.startswith("/wiki/")):
            if image:
                return f"Expected an image inside the wiki: {url!r}."
            if dest.scheme in {"http", "https"}:
                if not dest.hostname:
                    return f"Invalid URL {url!r}."
                _ = dest.port
                return
            if url.startswith("/") or (dest.scheme == "mailto" and dest.path):
                return
            return f"Unsupported link {url!r}."
        if url.startswith("#") and not image:
            slug = page.slug
        else:
            if not dest.path:
                return f"Missing destination in {url!r}."
            slug = resolve_wiki_path(dest.path, page.slug)
            if not dest.path.endswith("/") and Path(slug).suffix.lower() in IMAGE_TYPES:
                if slug not in assets:
                    return f"Missing image {url!r}."
                return
            if image:
                return f"Expected a supported wiki image: {url!r}."
    except ValueError as exc:
        return f"{exc}: {url!r}."

    if (slug, "en") not in pages:
        return f"Missing article {url!r}."
    target = pages.get((slug, page.language), pages[slug, "en"])
    if dest.fragment and unquote(dest.fragment) not in target.anchors:
        return f"Missing heading {url!r} in {target.path}."


def check_settings(path, pages, report):
    if path.is_symlink():
        report.issue(path, "meta.json must be a regular file.")
        return
    if not path.exists():
        return
    try:
        settings = json.loads(path.read_text(encoding="utf-8-sig"))
    except json.JSONDecodeError as exc:
        report.issue(path, exc.msg, exc.lineno)
        return
    except (OSError, UnicodeError) as exc:
        report.issue(path, str(exc))
        return
    if not isinstance(settings, dict):
        report.issue(path, "Expected a mapping from article slugs to settings.")
        return
    for slug, values in settings.items():
        if not slug or (slug, "en") not in pages:
            report.issue(path, f"No English article for {slug!r}.")
        if not isinstance(values, dict):
            report.issue(path, f"Expected settings for {slug!r} to be a mapping.")
            continue
        for key, value in values.items():
            if key == "icon" and isinstance(value, str) and SLUG_PART.fullmatch(value):
                continue
            if key == "hidden" and isinstance(value, bool):
                continue
            report.issue(path, f"Invalid setting for {slug!r}: {key} = {value!r}.")


def check_file_sizes(wiki, changed_since, report):
    directory = wiki.parent if (wiki.parent / ".git").exists() else wiki
    changed = set()
    if changed_since:
        names = subprocess.check_output(["git", "-C", directory, "diff", "--relative", "--no-renames",
                                         "--diff-filter=AM", "--name-only", "-z", changed_since, "HEAD", "--", "."])
        changed = {os.fsdecode(name) for name in names.split(b"\0") if name}
    if (directory / ".git").exists():
        names = subprocess.check_output(["git", "-C", directory, "ls-files", "--cached", "--others",
                                         "--exclude-standard", "-z"])
        paths = (directory / os.fsdecode(name) for name in names.split(b"\0") if name)
    else:
        paths = directory.rglob("*")
    for path in paths:
        if path.is_symlink() or not path.is_file():
            continue
        size = path.stat().st_size
        if size > 1_000_000:
            report.issue(path, f"File is {size:,} bytes (limit: 1,000,000).")
        elif size > 500_000 and path.relative_to(directory).as_posix() in changed:
            report.issue(path, f"File is {size:,} bytes (over 500,000).", warning=True)


def check(root, changed_since, report):
    pages = {}
    assets = set()
    if not root.is_dir() or root.is_symlink():
        report.issue(root, "Expected a wiki directory.")
        return
    check_file_sizes(root, changed_since, report)

    for directory, dirs, files in root.walk(on_error=lambda exc: report.issue(Path(exc.filename), str(exc))):
        dirs[:] = sorted(d for d in dirs if not d.startswith("."))
        for name in sorted(files):
            path = directory / name
            if name.startswith(".") or path.is_symlink() or not path.is_file():
                continue
            rel = path.relative_to(root)
            if path.suffix.lower() in IMAGE_TYPES:
                assets.add(rel.as_posix())
                continue
            if path.suffix.lower() != ".md":
                continue
            if path.suffix != ".md":
                report.issue(path, "Use the lowercase .md extension for wiki pages.")
                continue
            slug = "/".join(rel.parts[:-1])
            if slug and (not all(SLUG_PART.fullmatch(p) for p in rel.parts[:-1]) or rel.parts[0] in LANGUAGES):
                report.issue(path, "Expected a lowercase article path without a leading language tag.")
            if path.stem not in LANGUAGES:
                report.issue(path, f"Invalid language filename {name!r}.")
            page = Page(path, slug, path.stem)
            pages[slug, path.stem] = page
            try:
                read_page(page, report)
            except (OSError, UnicodeError) as exc:
                report.issue(path, str(exc))

    if ("", "en") not in pages:
        report.issue(root / "en.md", "Missing English wiki home.")
    check_settings(root / "meta.json", pages, report)
    for (slug, language), page in pages.items():
        if language != "en" and (slug, "en") not in pages:
            report.issue(page.path, "Missing English original.")
        parent = slug.rpartition("/")[0]
        if slug and (parent, "en") not in pages:
            report.issue(page.path, f"Missing English parent: {parent or 'wiki home'}.")
        for url, image, line in page.links:
            if message := check_link(url, image, page, pages, assets):
                report.issue(page.path, message, line)
    print(f"Checked {len(pages)} wiki documents and {len(assets)} images. Errors: {report.errors}.")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("wiki", nargs="?", type=Path, default=Path("wiki"))
    parser.add_argument("--changed-since", metavar="COMMIT")
    args = parser.parse_args()
    report = Report()
    try:
        check(args.wiki, args.changed_since, report)
    except (OSError, UnicodeError, subprocess.CalledProcessError) as exc:
        report.issue(args.wiki, str(exc))
    sys.exit(1 if report.errors else 0)
