#!/usr/bin/env python
"""
build.py -- inject the shared header and footer into every page.

Why a build step and not a JavaScript include:
    This is a static site. If the header and footer were fetched with JavaScript,
    crawlers would see an empty nav on first render and the internal links in the
    footer would stop passing signal reliably. A build step keeps the shipped HTML
    fully static while still giving us one place to edit.

Usage:
    python build.py          rebuild every page from partials/
    python build.py --check  report which pages are out of date, change nothing

Edit partials/header.html and partials/footer.html, then run this before committing.

Path tokens available inside the partials:
    {{BASE}}       ""             at root, "../" inside blogs/
    {{HOME}}       ""             on index.html, "index.html" on other root pages,
                                  "../index.html" inside blogs/
    {{HOME_HREF}}  "/"            everywhere, the logo link
"""
import io
import os
import re
import sys
import glob

ROOT = os.path.dirname(os.path.abspath(__file__))
START = "<!-- BUILD:%s -->"
END = "<!-- /BUILD:%s -->"


def read(path):
    with io.open(path, encoding="utf-8") as fh:
        return fh.read()


def write(path, text):
    with io.open(path, "w", encoding="utf-8", newline="") as fh:
        fh.write(text)


def pages():
    out = [os.path.join(ROOT, f) for f in
           ("index.html", "404.html", "about.html", "editorial-policy.html",
            "contact.html", "privacy-policy.html", "terms.html")]
    out += sorted(glob.glob(os.path.join(ROOT, "blogs", "*.html")))
    out += sorted(glob.glob(os.path.join(ROOT, "topics", "*.html")))
    out += sorted(glob.glob(os.path.join(ROOT, "tools", "*.html")))
    out += sorted(glob.glob(os.path.join(ROOT, "design", "*.html")))
    out += sorted(glob.glob(os.path.join(ROOT, "authors", "*.html")))
    out += sorted(glob.glob(os.path.join(ROOT, "statistics", "*.html")))
    out += sorted(glob.glob(os.path.join(ROOT, "guides", "*.html")))
    out += sorted(glob.glob(os.path.join(ROOT, "lists", "*.html")))
    out += sorted(glob.glob(os.path.join(ROOT, "glossary", "*.html")))
    return [p for p in out if os.path.exists(p)]


def tokens_for(path):
    rel = os.path.relpath(path, ROOT).replace("\\", "/")
    in_sub = "/" in rel
    is_index = rel == "index.html"
    return {
        "{{BASE}}": "../" if in_sub else "",
        "{{HOME}}": "../index.html" if in_sub else ("" if is_index else "index.html"),
        "{{HOME_HREF}}": "/",
    }


def render(partial_text, path):
    out = partial_text
    for token, value in tokens_for(path).items():
        out = out.replace(token, value)
    return out.rstrip("\n")


def block(name, body):
    return "%s\n%s\n%s" % (START % name, body, END % name)


def splice(html, name, rendered, fallback_pattern):
    """Replace an existing BUILD block, or first-time-wrap the raw element."""
    marked = re.compile(
        re.escape(START % name) + r".*?" + re.escape(END % name), re.S)
    new = block(name, rendered)
    if marked.search(html):
        return marked.sub(lambda _: new, html, count=1), "updated"
    m = re.search(fallback_pattern, html, re.S)
    if m:
        return html[:m.start()] + new + html[m.end():], "wrapped"
    return html, "MISSING"



# --- vendor homepage screenshots -------------------------------------------
# All or nothing, on purpose. A comparison page that shows a screenshot for some
# products and a blank frame for others reads as favouritism, and a missing file
# renders as a broken image. So the figures appear only once every tool has one.
# Drop raw captures into images/tools/screenshots/_inbox/ and run
# normalize_shots.py, then run this script again.

TOOLS = [
    ("activtrak", "ActivTrak"), ("hubstaff", "Hubstaff"),
    ("teramind", "Teramind"), ("controlio", "Controlio"),
    ("currentware", "CurrentWare"), ("desktime", "DeskTime"),
    ("insightful", "Insightful"), ("kickidler", "Kickidler"),
    ("monitask", "Monitask"), ("timechamp", "Time Champ"),
    ("timedoctor", "Time Doctor"), ("veriato", "Veriato"),
]
SHOT_DIR = os.path.join(ROOT, "images", "tools", "screenshots")
SHOT_PAGE = os.path.join(ROOT, "tools", "best-employee-monitoring-software.html")

CAPTURED = {  # month each vendor homepage was captured
    "activtrak": "August 2026", "controlio": "August 2026", "desktime": "August 2026",
    "monitask": "August 2026", "timechamp": "August 2026", "veriato": "August 2026",
    "hubstaff": "October 2026", "teramind": "October 2026", "currentware": "October 2026",
    "insightful": "October 2026", "kickidler": "October 2026", "timedoctor": "October 2026",
}

FIGURE = '''<figure class="tool-shot">
            <img src="../images/tools/screenshots/%s.webp" alt="%s homepage"
                 width="1280" height="640" loading="lazy" decoding="async" />
            <figcaption>%s homepage, captured %s.</figcaption>
          </figure>'''

INTRO = '''Each card opens with the vendor's own homepage as it looked when captured, in August or October 2026. Those are
        marketing pages, not the product interface, so treat them as a look at how each company
        pitches itself rather than as evidence of what the software does.'''

NL = chr(10)


def shot_path(slug):
    return os.path.join(SHOT_DIR, slug + ".webp")


def have_all_shots():
    return all(os.path.exists(shot_path(slug)) for slug, _ in TOOLS)


def fill(html, name, body, indent):
    """Set the contents of a <!-- SHOT:name --> ... <!-- /SHOT:name --> region."""
    open_tag = "<!-- SHOT:%s -->" % name
    close_tag = "<!-- /SHOT:%s -->" % name
    pat = re.compile(re.escape(open_tag) + r".*?" + re.escape(close_tag), re.S)
    if body:
        inner = NL + indent + body + NL + indent
    else:
        inner = NL + indent
    return pat.sub(lambda _: open_tag + inner + close_tag, html, count=1)


def sync_shots(check):
    """Show the screenshot figures only when every tool has an image on disk."""
    if not os.path.exists(SHOT_PAGE):
        return None
    original = read(SHOT_PAGE)
    html = original
    on = have_all_shots()
    for slug, label in TOOLS:
        body = FIGURE % (slug, label, label, CAPTURED.get(slug, "2026")) if on else ""
        html = fill(html, slug, body, " " * 10)
    html = fill(html, "intro", INTRO if on else "", " " * 8)
    moved = html != original
    if moved and not check:
        write(SHOT_PAGE, html)
    have = sum(1 for slug, _ in TOOLS if os.path.exists(shot_path(slug)))
    return on, have, len(TOOLS), moved


def report_shots(shots, check):
    if not shots:
        return
    on, have, want, moved = shots
    if on:
        state = "figures shown"
    else:
        state = "figures hidden until all %d exist" % want
    if moved:
        state += ", page needs rebuild" if check else ", page updated"
    print("screenshots: %d of %d present, %s" % (have, want, state))


# --- author headshots ------------------------------------------------------
# Same instinct as the vendor screenshots above: never ship a broken image.
# A byline is authored as <span class="avatar" data-author="slug">X</span>.
# If images/authors/<slug>.{jpg,png,webp} exists the span becomes that photo,
# otherwise it falls back to the author's initial. So adding a headshot is just
# dropping the file in and running this script, and removing it reverts cleanly.

AUTHORS = {"pavan": "P", "tarun": "T"}
AVATAR_DIR = os.path.join(ROOT, "images", "authors")
AVATAR_EXTS = (".jpg", ".jpeg", ".png", ".webp")
AVATAR_RE = re.compile(r'<span class="avatar(?: avatar--photo)?"([^>]*)>.*?</span>')
AUTHOR_ATTR = re.compile(r'data-author="([a-z0-9-]+)"')
AVATAR_IMG = ('<img src="/images/authors/%s" alt="" width="96" height="96" '
              'loading="lazy" decoding="async" />')


def avatar_file(slug):
    for ext in AVATAR_EXTS:
        if os.path.exists(os.path.join(AVATAR_DIR, slug + ext)):
            return slug + ext
    return None


def swap_avatar(m):
    attrs = m.group(1)
    found = AUTHOR_ATTR.search(attrs)
    if not found:
        return m.group(0)  # an avatar we do not manage, leave it alone
    slug = found.group(1)
    photo = avatar_file(slug)
    if photo:
        return '<span class="avatar avatar--photo"%s>%s</span>' % (
            attrs, AVATAR_IMG % photo)
    return '<span class="avatar"%s>%s</span>' % (attrs, AUTHORS.get(slug, "?"))


def sync_avatars(html):
    return AVATAR_RE.sub(swap_avatar, html)


def report_avatars():
    have = [s for s in sorted(AUTHORS) if avatar_file(s)]
    missing = [s for s in sorted(AUTHORS) if not avatar_file(s)]
    print("author photos: %d of %d (%s)" % (
        len(have), len(AUTHORS),
        ", ".join("%s yes" % s for s in have) +
        ("; " if have and missing else "") +
        ", ".join("%s falls back to initial" % s for s in missing)))


# --- home page auto blocks: counts and recently published ------------------
import html as _html
from email.utils import parsedate_to_datetime as _pdt

def _count_guides():
    return len([f for f in os.listdir(os.path.join(ROOT, "blogs")) if f.endswith(".html") and f != "index.html"])

def _count_downloads():
    return sum(len(fs) for _, _, fs in os.walk(os.path.join(ROOT, "downloads")))

def _count_reviews():
    m = re.search(r"All (\d+) lists", read(os.path.join(ROOT, "lists", "index.html")))
    return int(m.group(1)) if m else None

def _kind(path):
    if path.startswith("tools/"):
        return "Review"
    if path.startswith("glossary/"):
        return "Glossary"
    if "statistics" in path:
        return "Statistics"
    if "by-state" in path:
        return "State law"
    if "template" in path:
        return "Template"
    return "Guide"

def _author(path):
    f = os.path.join(ROOT, path + ".html")
    if os.path.isfile(f):
        m = re.search(r'<meta name="author" content="([^"]+)"', read(f))
        if m:
            return m.group(1)
    return "WorkIntel Hub"

def _recent_cards(n=6):
    feed = read(os.path.join(ROOT, "feed.xml"))
    out = []
    for i, it in enumerate(re.findall(r"<item>(.*?)</item>", feed, re.S)[:n], 1):
        g = lambda tag: _html.unescape(re.search(r"<%s>(.*?)</%s>" % (tag, tag), it, re.S).group(1).strip())
        link, title, desc = g("link"), g("title"), g("description")
        path = link.replace("https://workintelhub.com/", "").strip("/")
        title = re.sub(r"\s*\(20\d\d\)$", "", title)
        d = _pdt(g("pubDate"))
        date = "%s %d, %d" % (d.strftime("%B"), d.day, d.year)
        e = _html.escape
        out.append('      <a class="hm-card hm-recent" href="/%s"><span class="hm-recent__top"><span>%02d</span>'
                   '<span class="hm-kind">%s</span></span><b>%s</b><span>%s</span><small>%s &middot; %s</small></a>'
                   % (path, i, _kind(path), e(title), e(desc), e(_author(path)), date))
    return "\n".join(out)

def home_auto(html):
    vals = {"guides": _count_guides(), "downloads": _count_downloads(), "reviews": _count_reviews()}
    for k, v in vals.items():
        if v is not None:
            html = re.sub(r"(<!-- AUTO:%s -->).*?(<!-- /AUTO:%s -->)" % (k, k), r"\g<1>%s\g<2>" % v, html, flags=re.S)
    html = re.sub(r"(<!-- AUTO:recent -->).*?(<!-- /AUTO:recent -->)",
                  lambda m: m.group(1) + "\n" + _recent_cards() + "\n" + m.group(2), html, flags=re.S)
    return html


def main():
    check = "--check" in sys.argv
    header = read(os.path.join(ROOT, "partials", "header.html"))
    footer = read(os.path.join(ROOT, "partials", "footer.html"))

    changed, stale, missing = 0, [], []
    for path in pages():
        original = read(path)
        html = original
        html, h_state = splice(html, "header", render(header, path),
                               r'<header class="site-header">.*?</header>')
        html, f_state = splice(html, "footer", render(footer, path),
                               r'<footer class="site-footer">.*?</footer>')
        html = sync_avatars(html)
        rel = os.path.relpath(path, ROOT).replace("\\", "/")
        if rel == "index.html":
            html = home_auto(html)
        if "MISSING" in (h_state, f_state):
            missing.append("%s (header=%s footer=%s)" % (rel, h_state, f_state))
        if html != original:
            stale.append(rel)
            if not check:
                write(path, html)
                changed += 1

    shots = sync_shots(check)

    total = len(pages())
    if check:
        print("checked %d pages" % total)
        print("out of date: %s" % (", ".join(stale) if stale else "none"))
        report_shots(shots, check)
    else:
        print("built %d of %d pages" % (changed, total))
        report_shots(shots, check)
    report_avatars()
    if missing:
        print("COULD NOT PLACE BLOCK:")
        for m in missing:
            print("  " + m)
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
