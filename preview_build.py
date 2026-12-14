#!/usr/bin/env python3
"""Builds dist_preview/ from dist/ for the Claude-artifact live preview.

The real site (dist/) is deployed at a domain root (griin.com.tr), so every
internal link and asset path is written root-relative ("/css/site.css",
"/urunler/"). A Claude artifact is served under its own nested URL, so those
same root-relative paths resolve to the wrong place and the page loads with
no styling and broken links. This script rewrites every such reference into
a page-relative one (e.g. "../../css/site.css"), so the exact same built
HTML works when published as a multi-file artifact.

Run this *after* build.py, whenever dist/ changes and the artifact preview
needs refreshing:

    python3 build.py && python3 preview_build.py
"""
import json
import posixpath
import re
import shutil
from pathlib import Path

ROOT = Path(__file__).parent
DIST = ROOT / "dist"
PREVIEW = ROOT / "dist_preview"

ATTR_RE = re.compile(r'(href|src)="(/(?!/)[^"]*)"')
CATALOG_RE = re.compile(r'(<script type="application/json" id="griin-catalog">)(.*?)(</script>)', re.S)

# Files that only make sense with the real GitHub-backed CMS / are pure
# metadata for crawlers; skip them in the artifact preview.
SKIP_DIRS = {"admin"}


def route_for(path: Path) -> str:
    rel = path.relative_to(DIST).as_posix()
    if rel == "index.html":
        return "/"
    if rel.endswith("/index.html"):
        return "/" + rel[: -len("index.html")]
    return "/" + rel


def dir_of(route: str) -> str:
    if route.endswith("/"):
        return route
    d = posixpath.dirname(route)
    return (d.rstrip("/") + "/") if d else "/"


def relativize(route_from: str, target: str) -> str:
    if not target.startswith("/") or target.startswith("//"):
        return target
    from_dir = dir_of(route_from)
    r = posixpath.relpath(target, from_dir)
    if target.endswith("/") and target != "/" and not r.endswith("/"):
        r += "/"
    if r == "":
        r = "./"
    return r


def rewrite_html(text: str, route_from: str) -> str:
    def attr_repl(m):
        return f'{m.group(1)}="{relativize(route_from, m.group(2))}"'

    text = ATTR_RE.sub(attr_repl, text)

    def catalog_repl(m):
        try:
            data = json.loads(m.group(2))
        except ValueError:
            return m.group(0)
        for item in data.values():
            if isinstance(item.get("url"), str):
                item["url"] = relativize(route_from, item["url"])
            if isinstance(item.get("image"), str) and item["image"]:
                item["image"] = relativize(route_from, item["image"])
        return m.group(1) + json.dumps(data, ensure_ascii=False) + m.group(3)

    return CATALOG_RE.sub(catalog_repl, text)


def build():
    if PREVIEW.exists():
        shutil.rmtree(PREVIEW)
    PREVIEW.mkdir(parents=True)

    for path in sorted(DIST.rglob("*")):
        if path.is_dir():
            continue
        rel_parts = path.relative_to(DIST).parts
        if rel_parts and rel_parts[0] in SKIP_DIRS:
            continue
        target = PREVIEW / path.relative_to(DIST)
        target.parent.mkdir(parents=True, exist_ok=True)
        if path.suffix == ".html":
            route = route_for(path)
            html = path.read_text(encoding="utf-8")
            target.write_text(rewrite_html(html, route), encoding="utf-8")
        else:
            shutil.copyfile(path, target)

    count = sum(1 for p in PREVIEW.rglob("*") if p.is_file())
    print(f"Built {count} preview files into {PREVIEW}")


if __name__ == "__main__":
    build()
