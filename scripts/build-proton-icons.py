#!/usr/bin/env python3
"""Bring back the Proton icons that Firefox's Nova design replaced.

Since Firefox 162, `browser.nova.enabled` is locked to true. Most toolbar and
menu icons are single SVG files that hold both a Proton and a Nova drawing,
and pick one with `@media -moz-pref("browser.nova.enabled")` inside the SVG.
A user stylesheet cannot reach inside an SVG image, so this script:

1. Reads both omni.ja archives of an installed Firefox.
2. Writes a Proton-only copy of every such SVG under chrome/icons/proton/.
3. Walks the stylesheets the browser window loads, plus Lepton's, and writes
   chrome/proton-icons-firefox.css and chrome/proton-icons-lepton.css. Each
   rule repeats a selector that sets one of those icons, with the URL pointed
   at the Proton copy.

The Firefox rules keep their original selectors, so they keep the specificity
order Firefox relies on between generic and specific rules.

Run it again after a Firefox update:

    ./scripts/build-proton-icons.py [/Applications/Firefox.app]
"""

import os
import re
import shutil
import subprocess
import sys
import tempfile
from urllib.parse import quote
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
CHROME_DIR = ROOT / "chrome"
ICON_DIR = CHROME_DIR / "icons" / "proton"
LEPTON_CSS = CHROME_DIR / "css" / "leptonChrome.css"

# The stylesheets linked from browser.xhtml. Their @imports are followed.
# Sheets that only load inside shadow trees are left out on purpose: user
# stylesheets do not reach shadow trees, and their generic selectors could
# match unrelated elements of the browser window.
SEED_SHEETS = [
    "chrome://global/skin/global.css",
    "chrome://global/content/widgets.css",
    "chrome://browser/content/downloads/downloads.css",
    "chrome://browser/content/places/places.css",
    "chrome://browser/content/usercontext/usercontext.css",
    "chrome://browser/skin/browser.css",
    "chrome://browser/skin/controlcenter/panel.css",
    "chrome://browser/skin/customizableui/panelUI.css",
    "chrome://browser/skin/downloads/downloads.css",
    "chrome://browser/skin/translations/panel.css",
    "chrome://browser/skin/places/tree-icons.css",
    "chrome://browser/skin/places/editBookmark.css",
    "chrome://browser/skin/usercontext/container-editor.css",
]

NOVA_QUERY = '-moz-pref("browser.nova.enabled")'
URL_RE = re.compile(r"""url\(\s*(['"]?)([^'")]+)\1\s*\)""")


class Omni:
    """Maps chrome:// URLs to files of the two omni.ja archives.

    omni.ja uses Mozilla's reordered zip layout, which Python's zipfile
    rejects, so both archives are unpacked with the unzip tool first.
    """

    def __init__(self, app: Path, workdir: Path):
        res = app / "Contents" / "Resources"
        if not res.is_dir():
            res = app  # Linux and Windows installs keep omni.ja at the top.
        roots = []
        for name, jar in (("browser", res / "browser" / "omni.ja"), ("gre", res / "omni.ja")):
            dest = workdir / name
            dest.mkdir(parents=True)
            # unzip warns about the layout and exits with 1 or 2 even when it
            # unpacked everything, so only the manifest check below counts.
            subprocess.run(["unzip", "-qo", str(jar), "-d", str(dest)], stderr=subprocess.DEVNULL, check=False)
            if not (dest / "chrome" / "chrome.manifest").is_file():
                sys.exit(f"could not unpack {jar}")
            roots.append(dest)
        self.packages = {}  # (kind, package) -> directory
        self.overrides = {}
        for root in roots:
            for line in (root / "chrome" / "chrome.manifest").read_text().splitlines():
                parts = line.split()
                if len(parts) >= 3 and parts[0] == "content":
                    self.packages[("content", parts[1])] = root / "chrome" / parts[2]
                elif len(parts) >= 4 and parts[0] == "skin":
                    self.packages[("skin", parts[1])] = root / "chrome" / parts[3]
                elif len(parts) == 3 and parts[0] == "override":
                    self.overrides[parts[1]] = parts[2]

    def resolve(self, url):
        """Returns the unpacked file for a chrome:// URL, or None."""
        url = self.overrides.get(url, url)
        m = re.match(r"chrome://([^/]+)/(content|skin)/(.*)$", url)
        if not m:
            return None
        package, kind, path = m.groups()
        if path == "" or path.endswith("/"):
            path += package + ".css"
        directory = self.packages.get((kind, package))
        if not directory:
            return None
        file = directory / path
        return file if file.is_file() else None

    def read(self, url):
        file = self.resolve(url)
        return file.read_text(errors="replace") if file else None


def proton_only(svg):
    """Makes a dual SVG always draw its Proton half.

    The pref queries are rewritten rather than the Nova group cut out, so
    nested groups and any other style rules in the file stay intact.
    """
    svg = svg.replace("not " + NOVA_QUERY, "all")
    return svg.replace(NOVA_QUERY, "not all")


def data_url(path):
    svg = re.sub(r"<!--.*?-->\s*", "", path.read_text(), flags=re.S)
    svg = re.sub(r"\s+", " ", svg).strip()
    return "data:image/svg+xml," + quote(svg, safe=" =:/;,'-.()")


def is_dual_svg(text):
    return NOVA_QUERY in text and 'class="proton"' in text


# CSS parsing. Firefox's sheets use CSS nesting, so rules are parsed into a
# tree and nested selectors are expanded to plain ones.


def strip_comments(css):
    return re.sub(r"/\*.*?\*/", "", css, flags=re.S)


def split_top(text, sep):
    """Splits on `sep` outside of parentheses, brackets and strings."""
    out, depth, quote, cur = [], 0, None, []
    for ch in text:
        if quote:
            cur.append(ch)
            if ch == quote:
                quote = None
            continue
        if ch in "\"'":
            quote = ch
        elif ch in "([":
            depth += 1
        elif ch in ")]":
            depth -= 1
        elif ch == sep and depth == 0:
            out.append("".join(cur))
            cur = []
            continue
        cur.append(ch)
    out.append("".join(cur))
    return [s.strip() for s in out if s.strip()]


def parse_block(css, i=0):
    """Parses declarations and nested rules until the matching '}'.

    Returns (nodes, next index). A node is ("decl", text) or
    ("rule", prelude, children).
    """
    nodes, start, depth, quote = [], i, 0, None
    while i < len(css):
        ch = css[i]
        if quote:
            if ch == quote:
                quote = None
        elif ch in "\"'":
            quote = ch
        elif ch == "(":
            depth += 1
        elif ch == ")":
            depth -= 1
        elif depth == 0 and ch == ";":
            text = css[start:i].strip()
            if text:
                nodes.append(("decl", text))
            start = i + 1
        elif depth == 0 and ch == "{":
            prelude = css[start:i].strip()
            children, i = parse_block(css, i + 1)
            nodes.append(("rule", prelude, children))
            start = i + 1
        elif depth == 0 and ch == "}":
            text = css[start:i].strip()
            if text:
                nodes.append(("decl", text))
            return nodes, i
        i += 1
    text = css[start:].strip()
    if text:
        nodes.append(("decl", text))
    return nodes, i


def nest(parents, prelude):
    """Expands a nested selector list against its parent selectors."""
    children = split_top(prelude, ",")
    if not parents:
        return children
    out = []
    for p in parents:
        # `&` stands for the whole parent selector. Pasting a parent such as
        # `a > b` after `x >` would make x the parent of b instead of a, so
        # it is wrapped in :is(), which keeps the same specificity.
        wrapped = f":is({p})" if re.search(r"[\s>+~]", p) else p
        for c in children:
            if "&" not in c:
                out.append(f"{p} {c}")
            elif c.startswith("&"):
                out.append(p + c[1:].replace("&", wrapped))
            else:
                out.append(c.replace("&", wrapped))
    return out


def strip_namespaces(selector, prefixes):
    for prefix in prefixes:
        selector = re.sub(rf"(?<![\w-]){re.escape(prefix)}\|(?=[\w*])", "", selector)
    return selector


def collect(nodes, selectors, media, on_decl):
    """Calls on_decl(selectors, media, decl) for every declaration."""
    for node in nodes:
        if node[0] == "decl":
            if selectors:
                on_decl(selectors, media, node[1])
            continue
        _, prelude, children = node
        if prelude.startswith("@"):
            name = prelude.split(None, 1)[0]
            if name in ("@media", "@supports", "@container"):
                collect(children, selectors, media + [prelude], on_decl)
            elif name == "@layer":
                # Layers are dropped: a layered !important rule would beat
                # every unlayered one, which is not what the original did.
                collect(children, selectors, media, on_decl)
            # @keyframes, @font-face and the like hold no icon selectors.
            continue
        collect(children, nest(selectors, prelude), media, on_decl)


class Generator:
    def __init__(self, omni):
        self.omni = omni
        self.dual = {}  # chrome URL -> local path relative to chrome/
        self.seen_sheets = set()

    def local_icon(self, url):
        """Returns the Proton copy's path for a dual SVG URL, or None."""
        if url in self.dual:
            return self.dual[url]
        if not url.endswith(".svg"):
            return None
        text = self.omni.read(url)
        if text is None or not is_dual_svg(text):
            self.dual[url] = None
            return None
        rel = "icons/proton/" + url[len("chrome://") :]
        dest = CHROME_DIR / rel
        dest.parent.mkdir(parents=True, exist_ok=True)
        dest.write_text(proton_only(text))
        self.dual[url] = rel
        return rel

    def rewrite_decl(self, decl, base):
        """Points the dual SVG URLs of a declaration at their Proton copies."""
        name, sep, value = decl.partition(":")
        if not sep or "url(" not in value:
            return None
        changed = False

        def swap(m):
            nonlocal changed
            target = m.group(2).strip()
            absolute = target if target.startswith("chrome://") else (base and resolve_relative(base, target))
            if not absolute:
                return m.group(0)
            local = self.local_icon(absolute)
            if not local:
                return m.group(0)
            changed = True
            if name.strip().startswith("--"):
                # A url() held in a custom property resolves against the
                # stylesheet that reads the property, which is Firefox's or
                # Lepton's, not this one. A data: URL needs no base.
                return f'url("{data_url(CHROME_DIR / local)}")'
            return f'url("{local}")'

        value = URL_RE.sub(swap, value)
        if not changed:
            return None
        value = re.sub(r"\s*!important\s*$", "", value.strip())
        return f"{name.strip()}: {value} !important;"

    def rules_for(self, css, base, skip_proton_only):
        css = strip_comments(css)
        prefixes = re.findall(r"@namespace\s+(\w+)\s", css)
        css = re.sub(r"@(namespace|import)[^;]*;", "", css)
        nodes, _ = parse_block(css)
        rules = []

        def on_decl(selectors, media, decl):
            if skip_proton_only and any("not" in m and NOVA_QUERY in m for m in media):
                return  # Inactive while Nova is locked on.
            if any(s.startswith(":host") or "::part(" in s for s in selectors):
                return
            new = self.rewrite_decl(decl, base)
            if new:
                sels = [strip_namespaces(s, prefixes) for s in selectors]
                rules.append((tuple(media), ",\n".join(sels), new))

        collect(nodes, [], [], on_decl)
        return rules

    def walk_sheet(self, url, out):
        url = self.omni.overrides.get(url, url)
        if url in self.seen_sheets:
            return
        self.seen_sheets.add(url)
        css = self.omni.read(url)
        if css is None:
            return
        for m in re.finditer(r"""@import\s+(?:url\()?\s*['"]([^'"]+)['"]""", css):
            target = m.group(1)
            self.walk_sheet(target if "://" in target else resolve_relative(url, target), out)
        out.extend(self.rules_for(css, url, skip_proton_only=True))


def resolve_relative(base, target):
    if "://" in target or target.startswith("data:"):
        return target
    return os.path.normpath(os.path.join(os.path.dirname(base.replace("chrome://", "/")), target)).replace("/", "chrome://", 1)


def write_css(path, rules, header):
    lines = [header, ""]
    seen = set()
    for media, selector, decl in rules:
        key = (media, selector, decl)
        if key in seen:
            continue
        seen.add(key)
        rule = f"{selector} {{\n  {decl}\n}}"
        for m in reversed(media):
            rule = f"{m} {{\n" + "\n".join("  " + line for line in rule.splitlines()) + "\n}"
        lines.append(rule)
    path.write_text("\n".join(lines) + "\n")
    return len(seen)


def main():
    app = Path(sys.argv[1] if len(sys.argv) > 1 else "/Applications/Firefox.app")
    with tempfile.TemporaryDirectory() as tmp:
        build(Omni(app, Path(tmp)))


def build(omni):
    if ICON_DIR.exists():
        shutil.rmtree(ICON_DIR)

    gen = Generator(omni)
    firefox_rules = []
    for sheet in SEED_SHEETS:
        gen.walk_sheet(sheet, firefox_rules)
    lepton_rules = gen.rules_for(LEPTON_CSS.read_text(), None, skip_proton_only=False)

    header = (
        "/* Generated by scripts/build-proton-icons.py. Do not edit by hand.\n"
        " * Points icon rules at Proton-only copies of Firefox's dual Proton and\n"
        " * Nova SVG icons, since browser.nova.enabled is locked on. */"
    )
    n_ff = write_css(CHROME_DIR / "proton-icons-firefox.css", firefox_rules, header)
    n_lp = write_css(CHROME_DIR / "proton-icons-lepton.css", lepton_rules, header)
    icons = sum(1 for v in gen.dual.values() if v)
    print(f"{icons} Proton icons, {n_ff} Firefox rules, {n_lp} Lepton rules")


if __name__ == "__main__":
    main()
