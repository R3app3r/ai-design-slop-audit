#!/usr/bin/env python3
"""AI design slop audit: scan a codebase's HTML/CSS/templates for the 35
SLOP-01..SLOP-35 indicators and print a Markdown, JSON or SARIF report.

Usage:
    python scripts/slop_audit.py <path> [--format md|compact|json|sarif] [--min-severity low|medium|high]
                                 [--min-confidence low|medium|high] [--ignore X ...]
                                 [--fail-on N] [-o FILE]

Standard library only, Python 3.9+. Static analysis only: it never runs or
renders your code, so every finding carries a confidence level and should be
reviewed by a human. To add a rule, append a Rule(...) to RULES (see the
"RULES" section) and, for anything beyond a regex, write a small check function.

Suppress a finding in source with a comment containing `slop-ignore` (this or
the previous line), optionally followed by IDs: `slop-ignore SLOP-24`.
Suppress a whole file with `slop-ignore-file` in its first 2000 characters.
"""
from __future__ import annotations

import argparse
import bisect
import colorsys
import fnmatch
import hashlib
import html
import json
import os
import re
import sys
from dataclasses import dataclass, field
from typing import Callable, Dict, Iterable, List, Optional, Tuple

__version__ = "1.6.0"

# --------------------------------------------------------------------------
# Configuration
# --------------------------------------------------------------------------

SKIP_DIRS = {
    "node_modules", "bower_components", "vendor", "dist", "build", "out", "output",
    "coverage", "target", "tmp", "temp", "__pycache__", "venv", "env", "site-packages",
    "_site", "storybook-static", "jspm_packages",
}
CSS_EXT = {".css", ".scss", ".sass", ".less", ".pcss", ".postcss"}
MARKUP_EXT = {
    ".html", ".htm", ".xhtml", ".jsx", ".tsx", ".vue", ".svelte", ".astro", ".php", ".phtml",
    ".twig", ".liquid", ".hbs", ".handlebars", ".mustache", ".njk", ".erb", ".ejs",
    ".cshtml", ".razor", ".jinja", ".jinja2", ".j2",
}
SCRIPT_EXT = {".js", ".mjs", ".cjs", ".ts", ".mts"}
JSX_LIKE = {".jsx", ".tsx", ".vue", ".svelte", ".astro"}
SCRIPTY = JSX_LIKE | SCRIPT_EXT
MAX_FILE_BYTES = 1_500_000

LEVELS = {"low": 0, "medium": 1, "high": 2}
SEV_WEIGHT = {"low": 1, "medium": 2, "high": 3}
CONF_FACTOR = {"low": 0.4, "medium": 0.7, "high": 1.0}

# --------------------------------------------------------------------------
# Small helpers
# --------------------------------------------------------------------------

_NONNL = re.compile(r"[^\n]")


def blank(s: str, rx: "re.Pattern[str]") -> str:
    """Replace every match with spaces (newlines kept) so offsets stay valid."""
    return rx.sub(lambda m: _NONNL.sub(" ", m.group(0)), s)


def keep_spans(raw: str, spans: Iterable[Tuple[int, int]]) -> str:
    """Return a same-length string that only keeps the given spans of raw."""
    buf = list(_NONNL.sub(" ", raw))
    for a, b in spans:
        buf[a:b] = raw[a:b]
    return "".join(buf)


def match_close(s: str, i: int, op: str, cl: str, limit: int = 1200) -> int:
    depth = 0
    for j in range(i, min(len(s), i + limit)):
        c = s[j]
        if c == op:
            depth += 1
        elif c == cl:
            depth -= 1
            if depth == 0:
                return j
    return -1


def parse_color(tok: str) -> Optional[Tuple[float, float, float]]:
    """Return (hue 0-360, saturation 0-1, lightness 0-1) for hex/rgb()/hsl()."""
    tok = tok.strip().lower()
    try:
        if tok.startswith("#"):
            h = tok[1:]
            if len(h) in (3, 4):
                h = "".join(c * 2 for c in h[:3])
            if len(h) in (6, 8):
                r, g, b = (int(h[i:i + 2], 16) / 255.0 for i in (0, 2, 4))
            else:
                return None
        elif tok.startswith("rgb"):
            nums = re.findall(r"[\d.]+", tok)[:3]
            r, g, b = (float(n) / 255.0 for n in nums)
        elif tok.startswith("hsl"):
            nums = re.findall(r"[\d.]+", tok)[:3]
            return (float(nums[0]), float(nums[1]) / 100.0, float(nums[2]) / 100.0)
        else:
            return None
    except (ValueError, IndexError):
        return None
    h_, l_, s_ = colorsys.rgb_to_hls(r, g, b)
    return (h_ * 360.0, s_, l_)


def is_cream(tok: str) -> bool:
    c = parse_color(tok)
    if not c:
        return False
    h, s, l = c
    return 28 <= h <= 56 and 0.2 <= s <= 1.0 and 0.82 <= l <= 0.985


def is_green(tok: str) -> bool:
    c = parse_color(tok)
    if not c:
        return False
    h, s, l = c
    return 85 <= h <= 175 and s >= 0.35 and 0.2 <= l <= 0.8


COLOR_RX = re.compile(
    r"#(?:[0-9a-fA-F]{8}|[0-9a-fA-F]{6}|[0-9a-fA-F]{3})\b|rgba?\(\s*\d+[\s,]+\d+[\s,]+\d+[^)]*\)|hsla?\([^)]*\)"
)

# --------------------------------------------------------------------------
# Context: one parsed file with several offset-aligned "views"
# --------------------------------------------------------------------------

STYLE_BLOCK = re.compile(r"<style\b[^>]*>([\s\S]*?)</style>", re.I)
SCRIPT_BLOCK = re.compile(r"<script\b[^>]*>([\s\S]*?)</script>", re.I)
STYLE_ATTR = re.compile(r"(?<![\w-])(?::|v-bind:)?style\s*=\s*(?:\"([^\"]*)\"|'([^']*)')", re.I)
JSX_STYLE = re.compile(r"(?<![\w-])style\s*=\s*\{\{([\s\S]{0,800}?)\}\}")
CSS_IN_JS = re.compile(
    r"(?:\bcss|\bkeyframes|\bcreateGlobalStyle|\binjectGlobal|\bstyled(?:\.\w+|\([^)\n]*\))(?:\.attrs\([^)]*\))?)"
    r"\s*(?:<[^`>]*>)?\s*`([^`]*)`"
)
CSS_COMMENT = re.compile(r"/\*[\s\S]*?\*/")
CSS_LINE_COMMENT = re.compile(r"(?<![:\w\"'(])//[^\n]*")
HTML_COMMENT = re.compile(r"<!--[\s\S]*?-->")
CLASS_ATTR_Q = re.compile(
    r"(?<![\w-])(?:class|className|:class|v-bind:class|\[ngClass\]|ngClass|class:list|tw)\s*=\s*(?:\"([^\"]*)\"|'([^']*)')"
)
CLASS_ATTR_B = re.compile(r"(?<![\w-])(?:className|:class|class:list|class|\[ngClass\]|ngClass)\s*=\s*\{")
CLASS_CALL = re.compile(r"(?<![\w.])(?:clsx|cn|cva|twMerge|twJoin|classnames|classNames|cx|tv)\s*\(")
TW_TAG = re.compile(r"(?<![\w.])tw\s*`([^`]*)`")
APPLY = re.compile(r"@apply\s+([^;}\n]+)")
STRING_LIT = re.compile(r"([\"'`])((?:\\.|(?!\1)[^\\\n])*)\1")
# Strings and comments scanned together, left to right: an apostrophe inside a comment
# ("TOW's unit_size ...") must not open a string, and a quote inside a comment is not copy.
STRING_OR_COMMENT = re.compile(r"([\"'`])((?:\\.|(?!\1)[^\\\n])*)\1|(?<![:\\])//[^\n]*|/\*[\s\S]*?\*/")

TEXT_MASKS = [re.compile(p, re.I) for p in (
    r"<script\b[\s\S]*?</script>", r"<style\b[\s\S]*?</style>", r"<!--[\s\S]*?-->", r"<svg\b[\s\S]*?</svg>",
    r"<pre\b[\s\S]*?</pre>", r"<code\b[\s\S]*?</code>", r"<textarea\b[\s\S]*?</textarea>",
    r"<\?[\s\S]*?\?>", r"\{\{[\s\S]*?\}\}", r"\{%[\s\S]*?%\}", r"\{#[\s\S]*?#\}", r"<%[\s\S]*?%>",
    r"@\{[\s\S]*?\n\}", r"@code\s*\{[\s\S]*?\n\}",
)]
ASTRO_FRONT = re.compile(r"\A---[\s\S]*?\n---", re.M)
CONTEXT_TAG_NAMES = ("blockquote", "q", "cite", "figure", "figcaption", "details", "footer", "li", "dd", "dt", "td", "th")
CONTEXT_TAGS = re.compile(r"<(/?)(%s)\b([^>]*)>" % "|".join(CONTEXT_TAG_NAMES), re.I)
ATTR_SCOPED = re.compile(r"<([A-Za-z][\w-]*)\b([^>]*\b(?:lang|itemprop)\s*=[^>]*)>")
QUOTE_TAGS = ("blockquote", "q", "cite")
REVIEW_ATTR = re.compile(r"\bitemprop\s*=\s*[\"']?reviewBody", re.I)
LANG_ATTR = re.compile(r"(?<![\w:-])lang\s*=\s*[\"']?([A-Za-z]{2,3}(?:-[A-Za-z0-9]+)*)")
JSX_BRACES = re.compile(r"\{[^{}]*\}")
ANY_TAG = re.compile(r"<[A-Za-z/!][^>]*>")
# A JSX tag or fragment: "<" then a name or ">" at once, so a comparison like "a < b" never opens one.
# Attributes may hold {expressions} nested three deep. An opening tag right after a name, ")" or "]" is a
# TypeScript generic (useState<string>, Map<K, V>) or a comparison (a<b), not markup; "</" is always markup.
_JSX_EXPR = r"\{(?:[^{}]|\{(?:[^{}]|\{[^{}]*\})*\})*\}"
JSX_TAG = re.compile(
    r"(?:<(/)|(?<![\w$.\])\]])<)(?:([A-Za-z][\w.:-]*)"
    r"((?:\s+(?:[^\s{}<>\"'=/]+(?:\s*=\s*(?:\"[^\"]*\"|'[^']*'|" + _JSX_EXPR + r"))?|" + _JSX_EXPR + r"))*)"
    r"\s*(/?))?>")
JSX_FILES = {".jsx", ".tsx"}   # markup inside JavaScript: function bodies are braces too


# --------------------------------------------------------------------------
# Project config (.slop-audit.json)
# --------------------------------------------------------------------------

CONFIG_NAME = ".slop-audit.json"
CONFIG_KEYS = {"lang", "brand", "ignore", "ignore_selectors", "levels", "lexicon"}
LEVEL_NAMES = ("off", "info", "warn", "error")
DEFAULT_INFO = {"SLOP-08", "SLOP-09", "SLOP-18"}   # volume heuristics: one line each, never scored
OPEN_TAG = re.compile(r"<([A-Za-z][\w-]*)\b([^>]*)>")
SIMPLE_SEL = re.compile(r"([A-Za-z][\w-]*)?((?:\.[\w-]+|#[\w-]+|\[[\w:-]+(?:=\"[^\"\]]*\"|='[^'\]]*'|=[^\]\"'\s]*)?\])*)")


class ConfigError(ValueError):
    pass


def compile_compound(compound: str):
    """('tag' or '', test(attrs) -> bool) for a simple selector: tag, .class, #id, [attr], [attr=value]."""
    m = SIMPLE_SEL.fullmatch(compound)
    if not compound or not m:
        raise ConfigError("unsupported selector %r: use tag, .class, #id, [attr] or [attr=value], separated by spaces" % compound)
    tag = (m.group(1) or "").lower()
    parts = re.findall(r"\.([\w-]+)|#([\w-]+)|\[([\w:-]+)(?:=[\"']?([^\]\"']*)[\"']?)?\]", m.group(2))

    def test(attrs: str) -> bool:
        for cls, id_, an, av in parts:
            if cls and not re.search(r"\bclass(?:Name)?\s*=\s*[\"'][^\"']*(?<![\w-])%s(?![\w-])" % re.escape(cls), attrs):
                return False
            if id_ and not re.search(r"\bid\s*=\s*[\"']?%s(?![\w-])" % re.escape(id_), attrs):
                return False
            if an:
                am = re.search(r"(?<![\w:-])%s(?:\s*=\s*(?:\"([^\"]*)\"|'([^']*)'|([^\s>]+)))?" % re.escape(an), attrs)
                if not am or (av and (am.group(1) or am.group(2) or am.group(3) or "") != av):
                    return False
        return True
    return tag, test


def norm_color(tok: str) -> str:
    t = tok.strip().lower().replace(" ", "")
    if re.fullmatch(r"#[0-9a-f]{3,4}", t):
        t = "#" + "".join(c * 2 for c in t[1:4])
    return t[:7] if re.fullmatch(r"#[0-9a-f]{8}", t) else t


# Word lists of the language-sensitive rules (SLOP-12, 32, 34), per language. Built-in "filler" entries are
# regex fragments; a project adds plain phrases and words under "lexicon" in .slop-audit.json.
# A language without "filler" is never judged by the filler check: no list, no finding.
LEXICON_KEYS = ("filler", "stop_words", "abbreviations", "courtesy")
LEXICON: Dict[str, Dict[str, List[str]]] = {
    "en": {
        "filler": [
            r"in today'?s (?:fast-paced|digital|ever-changing)", r"seamless(?:ly)?", r"elevate your",
            r"unlock the (?:power|potential)", r"game-?chang(?:er|ing)", r"cutting-edge", r"next-level", r"supercharge",
            r"revolutioni[sz]e", r"leverage", r"empower(?:s|ing)?", r"delve", r"tapestry",
            r"navigate the (?:complexities|landscape)", r"world-class", r"best-in-class", r"all-in-one",
            r"effortless(?:ly)?",
        ],
        "stop_words": "the a an and or of to in for with on at by your our you we is are be it this that from as".split(),
        "abbreviations": ["mr", "mrs", "ms", "dr", "st", "vs", "inc", "ltd", "no", "fig", "etc"],
        "courtesy": ["thank you", "thanks again", "thanks everyone", "welcome back", "coming soon", "good luck",
                     "see you", "well done", "all done", "no results"],
    },
    "hu": {
        "stop_words": ("hogy vagy mint csak amely amelyek amit akik ahol amikor akkor ezért mert pedig illetve valamint "
                       "minden nagyon lehet kell volt lesz között után előtt alatt felett által számára most még "
                       "tehát azonban viszont").split(),
    },
}


def merge_lexicon(extra: Optional[dict] = None) -> Dict[str, Dict[str, List[str]]]:
    """Built-in lexicon plus a project's additions; added filler phrases are matched literally."""
    out = {lang: {k: list(v) for k, v in sec.items()} for lang, sec in LEXICON.items()}
    for lang, sec in (extra or {}).items():
        dst = out.setdefault(lang.lower().split("-")[0], {})
        for key, words in sec.items():
            items = [re.escape(w.strip()) if key == "filler" else w.strip().lower() for w in words if w.strip()]
            dst.setdefault(key, []).extend(items)
    return out


def lexicon_rx(cfg: "Config", lang: str, key: str) -> Optional["re.Pattern[str]"]:
    ck = (lang, key)
    if ck not in cfg.rx_cache:
        frags = cfg.lexicon.get(lang, {}).get(key, [])
        cfg.rx_cache[ck] = re.compile(r"(?<![\w-])(?:%s)(?![\w-])" % "|".join(frags), re.I) if frags else None
    return cfg.rx_cache[ck]


@dataclass
class Waiver:
    rules: Optional[set]   # None = every rule
    path: str
    selector: str
    reason: str

    def applies(self, rule: str, rel: str) -> bool:
        return (self.rules is None or rule in self.rules) and (not self.path or is_ignored(rel, [self.path]))


@dataclass
class Config:
    path: str = ""
    lang: str = ""                       # language of text with no lang attribute
    allow_colors: set = field(default_factory=set)
    allow_fonts: List[str] = field(default_factory=list)
    waivers: List[Waiver] = field(default_factory=list)
    levels: Dict[str, str] = field(default_factory=dict)
    notes: List[str] = field(default_factory=list)
    today: str = ""                      # YYYY-MM-DD for waiver expiry (tests set it)
    lexicon: Dict[str, Dict[str, List[str]]] = field(default_factory=merge_lexicon)
    rx_cache: dict = field(default_factory=dict, repr=False)


def today_iso(today: str = "") -> str:
    import datetime
    return today or datetime.date.today().isoformat()


INLINE_REASON = re.compile(r"""reason\s*[:=]\s*(?:"([^"]*)"|'([^']*)')""", re.I)
INLINE_EXPIRES = re.compile(r"expires\s*[:=]\s*(\d{4}-\d{2}-\d{2})", re.I)


def parse_inline(m: "re.Match[str]", line: str) -> Tuple[set, str, str]:
    """IDs, reason and expiry date of a slop-ignore comment:
    slop-ignore SLOP-03 reason:"judge quotations" expires:2027-01-01"""
    ids = set(re.findall(r"SLOP-\d+", (m.group(1) or "").upper()))
    rest = line[m.end():]
    r = INLINE_REASON.search(rest)
    e = INLINE_EXPIRES.search(rest)
    return ids, ((r.group(1) or r.group(2) or "").strip() if r else ""), (e.group(1) if e else "")


def parse_config(data: dict, path: str = "", today: str = "") -> Config:
    """Build a Config from the parsed JSON; raise ConfigError on anything it does not understand."""
    today = today_iso(today)
    if not isinstance(data, dict):
        raise ConfigError("the config must be a JSON object")
    unknown = sorted(k for k in data if k not in CONFIG_KEYS and not k.startswith("_"))
    if unknown:
        raise ConfigError("unknown config key(s): %s (known: %s)" % (", ".join(unknown), ", ".join(sorted(CONFIG_KEYS))))
    cfg = Config(path=path, today=today)
    lang = data.get("lang", "")
    lang = lang[0] if isinstance(lang, list) and lang else lang
    if not isinstance(lang, str):
        raise ConfigError("lang must be a language code or a list of codes")
    cfg.lang = lang.lower()
    lex = data.get("lexicon", {})
    if not isinstance(lex, dict):
        raise ConfigError("lexicon: an object per language code, for example {\"hu\": {\"filler\": [...]}}")
    for code, sec in lex.items():
        if not re.fullmatch(r"[A-Za-z]{2,3}(?:-[A-Za-z0-9]+)*", str(code)) or not isinstance(sec, dict):
            raise ConfigError("lexicon: %r is not a language code with an object of word lists" % code)
        bad = sorted(set(sec) - set(LEXICON_KEYS))
        if bad or not all(isinstance(v, list) and all(isinstance(w, str) for w in v) for v in sec.values()):
            raise ConfigError("lexicon.%s: lists of strings under %s%s" % (
                code, ", ".join(LEXICON_KEYS), " (unknown: %s)" % ", ".join(bad) if bad else ""))
    cfg.lexicon = merge_lexicon(lex)
    brand = data.get("brand", {})
    if not isinstance(brand, dict) or set(brand) - {"allow_colors", "allow_fonts"}:
        raise ConfigError("brand takes allow_colors and allow_fonts")
    cfg.allow_colors = {norm_color(c) for c in brand.get("allow_colors", [])}
    cfg.allow_fonts = [str(f) for f in brand.get("allow_fonts", [])]
    for rid, lvl in (data.get("levels") or {}).items():
        if rid.upper() not in RULES_BY_ID or lvl not in LEVEL_NAMES:
            raise ConfigError("levels: %r: %r (rule SLOP-01..35, level one of %s)" % (rid, lvl, ", ".join(LEVEL_NAMES)))
        cfg.levels[rid.upper()] = lvl
    for sel in data.get("ignore_selectors", []):
        for c in str(sel).split():
            compile_compound(c)
        cfg.waivers.append(Waiver(None, "", str(sel), "ignore_selectors: %s" % sel))
    for i, item in enumerate(data.get("ignore", [])):
        if not isinstance(item, dict) or set(item) - {"rule", "path", "selector", "reason", "expires"}:
            raise ConfigError("ignore[%d]: an object with rule, path, selector, reason, expires" % i)
        if not (item.get("rule") or item.get("path") or item.get("selector")):
            raise ConfigError("ignore[%d]: give at least one of rule, path, selector" % i)
        rules = item.get("rule")
        rules = None if rules in (None, "", "*") else {r.upper() for r in ([rules] if isinstance(rules, str) else rules)}
        if rules and rules - set(RULES_BY_ID):
            raise ConfigError("ignore[%d]: unknown rule %s" % (i, ", ".join(sorted(rules - set(RULES_BY_ID)))))
        for c in str(item.get("selector", "")).split():
            compile_compound(c)
        label = " ".join(x for x in (", ".join(sorted(rules)) if rules else "all rules", item.get("path", ""), item.get("selector", "")) if x)
        expires = str(item.get("expires", ""))
        if expires and not re.fullmatch(r"\d{4}-\d{2}-\d{2}", expires):
            raise ConfigError("ignore[%d]: expires must be YYYY-MM-DD" % i)
        if expires and expires < today:
            cfg.notes.append("waiver expired %s, findings reported again: %s" % (expires, label))
            continue
        reason = str(item.get("reason", "")).strip()
        if not reason:
            cfg.notes.append("waiver without a reason: %s" % label)
        cfg.waivers.append(Waiver(rules, item.get("path", ""), item.get("selector", ""), reason or "no reason given"))
    return cfg


def find_config(scan_path: str) -> str:
    """Look for .slop-audit.json in the scanned folder and its parents, up to the repository root."""
    d = os.path.abspath(scan_path if os.path.isdir(scan_path) else os.path.dirname(scan_path) or ".")
    while True:
        cand = os.path.join(d, CONFIG_NAME)
        if os.path.isfile(cand):
            return cand
        parent = os.path.dirname(d)
        if os.path.isdir(os.path.join(d, ".git")) or parent == d:
            return ""
        d = parent


def load_config(spec, scan_path: str, today: str = "") -> Config:
    """spec: None = look for .slop-audit.json, False = none, a path, or an already parsed dict."""
    if spec is False:
        return Config(today=today_iso(today))
    if isinstance(spec, dict):
        return parse_config(spec, "", today)
    path = spec or find_config(scan_path)
    if not path:
        return Config(today=today_iso(today))
    try:
        with open(path, encoding="utf-8") as fh:
            data = json.load(fh)
    except (OSError, ValueError) as exc:
        raise ConfigError("cannot read %s: %s" % (path, exc))
    return parse_config(data, path, today)


def config_waiver(f: "Finding", cfg: Config) -> str:
    """Reason a finding is waived by a path/rule entry or the brand allowlist ('' if it is not)."""
    for w in cfg.waivers:
        if not w.selector and w.applies(f.rule, f.file):
            return w.reason
    if f.rule == "SLOP-25" and cfg.allow_colors:
        cols = {norm_color(c) for c in COLOR_RX.findall(f.message)} or {norm_color(c) for c in COLOR_RX.findall(f.snippet)}
        if cols and cols <= cfg.allow_colors:
            return "brand colour (allow_colors)"
    if f.rule in ("SLOP-05", "SLOP-19") and cfg.allow_fonts:
        text = (f.message + " " + f.snippet).lower()
        if any(font.lower() in text for font in cfg.allow_fonts):
            return "brand font (allow_fonts)"
    return ""


@dataclass
class Finding:
    rule: str
    file: str
    line: int
    confidence: str
    message: str
    snippet: str
    tier: str = ""      # scored | review | info | waived (set after the scan)
    note: str = ""      # why a finding is waived
    fingerprint: str = ""  # stable ID for baselines and SARIF (set after the scan)


class Ctx:
    def __init__(self, rel: str, ext: str, raw: str, cfg: Optional["Config"] = None):
        self.rel = rel
        self.ext = ext
        self.raw = raw
        self.kind = "css" if ext in CSS_EXT else ("markup" if ext in MARKUP_EXT else "script")
        self.findings: List[Finding] = []
        self.lines = raw.split("\n")
        pos, starts = 0, [0]
        for ln in self.lines:
            pos += len(ln) + 1
            starts.append(pos)
        self.starts = starts
        self._cache: Dict[str, object] = {}
        self.grid_classes: set = set()   # 3/4-column grid classes defined anywhere in the project
        self.rule_id = ""                # rule being run, for the skipped counter
        self.skipped: Dict[Tuple[str, str], int] = {}
        self.cfg = cfg or Config()
        self.today = today_iso(self.cfg.today)
        # inline waivers: dropped (no reason), waived (with a reason), expired (reported again)
        self.inline: Dict[str, int] = {"no_reason": 0, "waived": 0, "expired": 0}
        self.inline_expired: List[str] = []
        head = raw[:2000]
        m = re.search(r"slop-ignore-file(?:\s*[:=]?\s*((?:SLOP-\d+[,\s]*)+))?", head, re.I)
        self.file_ignore: Optional[set] = None
        self.file_reason = self.file_expires = ""
        if m:
            line_end = head.find("\n", m.end())
            ids, self.file_reason, self.file_expires = parse_inline(m, head[:line_end if line_end >= 0 else len(head)])
            self.file_ignore = ids or {"*"}

    # -- positions -----------------------------------------------------
    def line_of(self, off: int) -> int:
        return bisect.bisect_right(self.starts, off)

    def snippet(self, off: int) -> str:
        ln = self.line_of(off) - 1
        text = self.lines[ln] if 0 <= ln < len(self.lines) else ""
        col = off - self.starts[ln]
        if len(text) > 170:
            a = max(0, col - 70)
            text = ("..." if a else "") + text[a:a + 160] + "..."
        return text.strip()

    def inline_waiver(self, rule: str, off: int) -> Tuple[str, str, str]:
        """(kind, reason, expires) of the slop-ignore comment covering this finding, kind '' when none.
        kind 'file' or 'line'; a later expiry check decides whether it still applies."""
        if self.file_ignore and ("*" in self.file_ignore or rule in self.file_ignore):
            return "file", self.file_reason, self.file_expires
        ln = self.line_of(off) - 1
        for k in (ln, ln - 1):
            if 0 <= k < len(self.lines):
                m = re.search(r"slop-ignore(?!-file)(?:\s*[:=]?\s*((?:SLOP-\d+[,\s]*)+))?", self.lines[k], re.I)
                if m:
                    ids, reason, expires = parse_inline(m, self.lines[k])
                    if not ids or rule in ids:
                        return "line", reason, expires
        return "", "", ""

    def emit(self, rule: str, off: int, conf: str, msg: str) -> None:
        kind, reason, expires = self.inline_waiver(rule, off)
        f = Finding(rule, self.rel, self.line_of(off), conf, msg, self.snippet(off))
        if kind and expires and expires < self.today:
            # an expired waiver puts the finding back, with the date, so it is not missed
            self.inline["expired"] += 1
            f.message += " (slop-ignore expired %s)" % expires
            self.inline_expired.append("%s:%d %s expired %s" % (self.rel, f.line, rule, expires))
        elif kind and not reason:
            self.inline["no_reason"] += 1   # legacy comment: dropped, but counted in the summary
            return
        elif kind:
            self.inline["waived"] += 1
            f.tier, f.note = "waived", "slop-ignore: %s%s" % (reason, " (until %s)" % expires if expires else "")
        if not f.tier:
            why = self.selector_waiver(rule, off)
            if why:
                f.tier, f.note = "waived", why
        self.findings.append(f)

    # -- config selectors (ignore_selectors and ignore entries with a selector) ----
    def selector_spans(self, compound: str) -> List[Tuple[int, int]]:
        """Extents of the elements matching one simple selector such as 'p', '.note', 'div[data-ugc]'."""
        key = "sel:" + compound
        if key not in self._cache:
            spans: List[Tuple[int, int]] = []
            if self.kind == "markup":
                tag, test = compile_compound(compound)
                mk = self.view("markup")
                for m in OPEN_TAG.finditer(mk):
                    name = m.group(1).lower()
                    if (tag and name != tag) or not test(m.group(2)):
                        continue
                    depth, end = 1, m.end()
                    if not m.group(2).rstrip().endswith("/"):
                        for t in re.finditer(r"<(/?)%s\b[^>]*>" % re.escape(name), mk[m.end():m.end() + 60000], re.I):
                            depth += -1 if t.group(1) else 1
                            if depth == 0:
                                end = m.end() + t.end()
                                break
                    spans.append((m.start(), end))
            self._cache[key] = spans
        return self._cache[key]  # type: ignore[return-value]

    def selector_count(self, selector: str) -> int:
        """Elements of this file a CSS selector list matches; 0 when the file has no markup or the selector
        is beyond tag/.class/#id/[attr] with descendant or child combinators (pseudo-classes, siblings, *)."""
        if self.kind != "markup" or selector == "inline style":
            return 0
        total = 0
        for part in selector.split(","):
            part = re.sub(r"\s*>\s*", " ", part.strip())
            if not part or re.search(r"[:+~*]", part):
                continue
            comps = part.split()
            if not all(SIMPLE_SEL.fullmatch(c) for c in comps):
                continue
            outer = [self.selector_spans(c) for c in comps[:-1]]
            total += sum(1 for a, b in self.selector_spans(comps[-1])
                         if all(any(x <= a and b <= y for x, y in sp) for sp in outer))
        return total

    def css_weight(self, off: int) -> int:
        """How many elements the CSS rule around off styles (at least 1): one rule on three cards counts three times."""
        blk = self.block_at(off)
        return max(1, self.selector_count(blk[2])) if blk else 1

    def matches_selector(self, off: int, selector: str) -> bool:
        """Every compound of a descendant selector ('details p') has an element around off (order not checked)."""
        return all(any(a <= off < b for a, b in self.selector_spans(c)) for c in selector.split())

    def selector_waiver(self, rule: str, off: int) -> str:
        for w in self.cfg.waivers:
            if w.selector and w.applies(rule, self.rel) and self.matches_selector(off, w.selector):
                return w.reason
        return ""

    # -- views ---------------------------------------------------------
    def view(self, name: str):
        if name == "raw":
            return self.raw
        if name not in self._cache:
            self._cache[name] = getattr(self, "_build_" + name)()
        return self._cache[name]

    def _css_regions(self) -> List[Tuple[int, int]]:
        raw = self.raw
        if self.kind == "css":
            return [(0, len(raw))]
        regs: List[Tuple[int, int]] = []
        for m in STYLE_BLOCK.finditer(raw):
            regs.append(m.span(1))
        for m in STYLE_ATTR.finditer(raw):
            regs.append(m.span(1) if m.group(1) is not None else m.span(2))
        for m in JSX_STYLE.finditer(raw):
            regs.append(m.span(1))
        for m in CSS_IN_JS.finditer(raw):
            regs.append(m.span(1))
        return regs

    def _build_css(self) -> str:
        t = keep_spans(self.raw, self._css_regions())
        t = blank(t, CSS_COMMENT)
        if self.ext in (".scss", ".sass", ".less"):
            t = blank(t, CSS_LINE_COMMENT)
        return t

    def _build_class_spans(self) -> List[Tuple[int, int]]:
        raw, spans = self.raw, []
        if self.kind != "css":
            for m in CLASS_ATTR_Q.finditer(raw):
                spans.append(m.span(1) if m.group(1) is not None else m.span(2))
            for m in CLASS_ATTR_B.finditer(raw):
                i = m.end() - 1
                j = match_close(raw, i, "{", "}", 1500)
                if j > 0:
                    spans.append((i + 1, j))
            for m in CLASS_CALL.finditer(raw):
                i = m.end() - 1
                j = match_close(raw, i, "(", ")", 1500)
                if j > 0:
                    spans.append((i + 1, j))
            for m in TW_TAG.finditer(raw):
                spans.append(m.span(1))
        for m in APPLY.finditer(raw):
            spans.append(m.span(1))
        return sorted(set(spans))

    def _build_tw(self) -> str:
        return keep_spans(self.raw, self.view("class_spans"))

    def _build_markup(self) -> str:
        if self.kind != "markup":
            return ""
        t = blank(self.raw, HTML_COMMENT)
        if self.ext not in JSX_LIKE:
            t = blank(t, re.compile(r"<script\b[\s\S]*?</script>", re.I))
        t = blank(t, re.compile(r"<style\b[\s\S]*?</style>", re.I))
        return t

    def _build_script(self) -> str:
        if self.kind == "css":
            return ""
        if self.kind == "script" or self.ext in JSX_LIKE:
            return self.raw
        return keep_spans(self.raw, [m.span(1) for m in SCRIPT_BLOCK.finditer(self.raw)])

    def _build_text(self) -> str:
        if self.kind != "markup":
            return ""
        s = self.raw
        if self.ext == ".astro":
            s = blank(s, ASTRO_FRONT)
        for rx in TEXT_MASKS:
            s = blank(s, rx)
        if self.ext in JSX_FILES:
            return self._jsx_text(s)
        if self.ext in JSX_LIKE:
            for _ in range(3):
                s = blank(s, JSX_BRACES)
        return blank(s, ANY_TAG)

    @staticmethod
    def _jsx_text(s: str) -> str:
        """Text nodes of .jsx/.tsx: the stretches between tags while inside an element. Blanking every {...} instead
        (as for Vue or Svelte) also blanks a component's function body, and with it all of its copy."""
        spans, depth, prev = [], 0, None
        for m in JSX_TAG.finditer(s):
            if depth > 0 and prev is not None and m.start() > prev:
                spans.append((prev, m.start()))
            if m.group(1):
                depth = max(0, depth - 1)
            elif not m.group(4):
                depth += 1
            prev = m.end()
        buf = list(_NONNL.sub(" ", s))
        for a, b in spans:   # one text node at a time, so a {cond && <p>..</p>} never swallows the <p>'s text
            seg = s[a:b]
            for _ in range(3):
                seg = blank(seg, JSX_BRACES)
            i = seg.find("{")   # code before nested JSX: {items.map(i => (<li>
            if i >= 0:
                seg = seg[:i] + _NONNL.sub(" ", seg[i:])
            j = seg.rfind("}")   # and after it: ))}
            if j >= 0:
                seg = _NONNL.sub(" ", seg[:j + 1]) + seg[j + 1:]
            buf[a:b] = seg
        return "".join(buf)

    def _build_strings(self) -> str:
        if self.ext not in SCRIPTY and self.ext != ".php":
            return ""
        raw = self.raw
        buf = list(_NONNL.sub(" ", raw))
        for m in STRING_OR_COMMENT.finditer(raw):
            s = m.group(2)
            if s is None:   # a comment
                continue
            if re.search(r"[A-Za-z]{2,}\s+[A-Za-z]{2,}", s):
                a = m.start(2)
                buf[a:a + len(s)] = s
        return "".join(buf)

    def _build_blocks(self) -> List[Tuple[int, int, str]]:
        out = []
        css = self.view("css")
        # Find each innermost {...} and take the selector back to the previous brace. A single
        # "([^{}]+)\{" regex rescans the long blanked stretches of an HTML file's CSS view from
        # every position, which is quadratic and hangs on large pages.
        for m in re.finditer(r"\{([^{}]*)\}", css):
            a = m.start()
            j = max(css.rfind("{", 0, a), css.rfind("}", 0, a)) + 1
            if j < a:
                out.append((m.start(1), m.end(1), css[j:a].strip()))
        if self.kind != "css":   # inline styles behave like one-declaration-block rules
            for rx in (STYLE_ATTR, JSX_STYLE):
                for m in rx.finditer(self.raw):
                    a, b = m.span(1) if m.group(1) is not None else m.span(2)
                    out.append((a, b, "inline style"))
            out.sort()
        return out

    def blocks(self) -> List[Tuple[int, int, str]]:
        return self.view("blocks")

    def block_at(self, off: int) -> Optional[Tuple[int, int, str]]:
        bl = self.blocks()
        starts = [b[0] for b in bl]
        i = bisect.bisect_right(starts, off) - 1
        if i >= 0 and bl[i][0] <= off <= bl[i][1]:
            return bl[i]
        return None

    def class_spans(self) -> List[Tuple[int, int]]:
        return self.view("class_spans")

    def css_text(self) -> str:
        return self.view("css")

    # -- element context (used by filters to skip quotations, lists, other languages) ----
    def _build_elements(self) -> List[Tuple[int, int, str, str]]:
        """(start, end, tag, attrs) of the containers the context filters ask about, sorted by start."""
        out: List[Tuple[int, int, str, str]] = []
        if self.kind != "markup":
            return out
        mk = self.view("markup")
        stacks: Dict[str, List[Tuple[int, str]]] = {}
        for m in CONTEXT_TAGS.finditer(mk):
            tag = m.group(2).lower()
            if m.group(1):
                st = stacks.get(tag)
                if st:
                    a, attrs = st.pop()
                    out.append((a, m.end(), tag, attrs))
            elif not m.group(3).rstrip().endswith("/"):
                stacks.setdefault(tag, []).append((m.start(), m.group(3)))
        for m in ATTR_SCOPED.finditer(mk):
            tag = m.group(1).lower()
            if tag in CONTEXT_TAG_NAMES or m.group(2).rstrip().endswith("/"):
                continue
            if tag == "html":
                out.append((0, len(mk), tag, m.group(2)))
                continue
            depth, end = 1, m.end()
            for t in re.finditer(r"<(/?)%s\b[^>]*>" % re.escape(tag), mk[m.end():m.end() + 60000], re.I):
                depth += -1 if t.group(1) else 1
                if depth == 0:
                    end = m.end() + t.end()
                    break
            out.append((m.start(), end, tag, m.group(2)))
        out.sort()
        return out

    def containers(self, off: int) -> List[Tuple[int, int, str, str]]:
        """Elements that contain off, outermost first."""
        res = []
        for el in self.view("elements"):
            if el[0] > off:
                break
            if off < el[1]:
                res.append(el)
        return res

    def inside(self, off: int, tags: Iterable[str]) -> bool:
        tags = set(tags)
        return any(el[2] in tags for el in self.containers(off))

    def in_quotation(self, off: int) -> bool:
        """Inside <blockquote>, <q>, <cite>, a <figure> with a <figcaption>, or an itemprop=reviewBody element:
        someone else's words, which the copy and typography rules should not judge."""
        mk = self.view("markup")
        for a, b, tag, attrs in self.containers(off):
            if tag in QUOTE_TAGS or REVIEW_ATTR.search(attrs):
                return True
            if tag == "figure" and "<figcaption" in mk[a:b].lower():
                return True
        return False

    def lang_at(self, off: int) -> str:
        """Language of the innermost element with a lang attribute around off ("" when unknown)."""
        lang = ""
        for el in self.containers(off):
            m = LANG_ATTR.search(el[3])
            if m:
                lang = m.group(1).lower()
        return lang or self.cfg.lang

    def lang_code(self, off: int) -> str:
        """Primary language subtag of the text at off; unmarked text counts as English."""
        return (self.lang_at(off) or "en").split("-")[0]

    def is_english(self, off: int) -> bool:
        """The word lists are English: true for English or unmarked text."""
        lang = self.lang_at(off)
        return not lang or lang.split("-")[0] == "en"

    def foreign(self, off: int) -> bool:
        """Text marked with a language other than the document's own."""
        lang, doc = self.lang_at(off), self.lang_at(0)
        return bool(lang and doc and lang.split("-")[0] != doc.split("-")[0])

    def skip(self, reason: str) -> bool:
        """Count a finding a context filter dropped (reported as 'skipped'); always returns False."""
        key = (self.rule_id, reason)
        self.skipped[key] = self.skipped.get(key, 0) + 1
        return False


# --------------------------------------------------------------------------
# Rule model
# --------------------------------------------------------------------------

VARIANT = r"(?:[\w\[\]&>*=.()\-]+:)*"


def TW(body: str, flags: int = 0) -> "re.Pattern[str]":
    """Compile a Tailwind-style utility token matcher (handles variants like md:hover:)."""
    return re.compile(r"(?<![^\s\"'`{(,\[])" + VARIANT + r"!?(?:" + body + r")(?![\w\-])", flags)


@dataclass
class Pat:
    scope: str          # css | tw | text | copy | markup | script | raw
    rx: "re.Pattern[str]"
    conf: str
    msg: str
    min_count: int = 1  # only report when at least this many matches exist in the file
    flt: Optional[Callable] = None   # (match, ctx, view) -> bool | confidence string
    kinds: Optional[Tuple[str, ...]] = None


def P(scope: str, rx, conf: str, msg: str, min_count: int = 1, flt=None, kinds=None, flags=re.I) -> Pat:
    if isinstance(rx, str):
        rx = re.compile(rx, flags)
    return Pat(scope, rx, conf, msg, min_count, flt, kinds)


@dataclass
class Rule:
    id: str
    name: str
    group: str
    severity: str
    avoid: str
    instead: str
    pats: List[Pat] = field(default_factory=list)
    check: Optional[Callable[[Ctx, "Rule"], None]] = None
    heuristic: bool = False   # True when the signals are weak by nature (review by hand)
    lang_sensitive: bool = False  # word lists: judged only on text in a language the lexicon covers


def views_for(ctx: Ctx, scope: str) -> List[str]:
    if scope == "copy":
        return [ctx.view("text"), ctx.view("strings")]
    return [ctx.view(scope)]


def run_rule(ctx: Ctx, rule: Rule) -> None:
    ctx.rule_id = rule.id
    for p in rule.pats:
        if p.kinds and ctx.kind not in p.kinds:
            continue
        hits = []
        for v in views_for(ctx, p.scope):
            if not v:
                continue
            for m in p.rx.finditer(v):
                conf = p.conf
                if p.flt:
                    r = p.flt(m, ctx, v)
                    if not r:
                        continue
                    if isinstance(r, str):
                        conf = r
                hits.append((m, conf))
        count = len(hits)
        if p.scope == "css" and p.min_count > 1:   # count styled elements, not declarations
            count = sum(ctx.css_weight(m.start()) for m, _ in hits)
        if count >= p.min_count:
            suffix = ""
            if p.min_count > 1:
                suffix = " (x%d in file)" % count if count == len(hits) else " (on %d elements in file)" % count
            for m, conf in hits:
                ctx.emit(rule.id, m.start(), conf, p.msg + suffix)
    if rule.check:
        rule.check(ctx, rule)


# --------------------------------------------------------------------------
# Filters and checks used by the rules below
# --------------------------------------------------------------------------

NON_NEUTRAL = re.compile(
    r"#(?!(?:0{3,6}|f{3,6})\b)[0-9a-f]{3,8}\b|hsla?\(|var\(|"
    r"rgba?\(\s*(?!0\s*,\s*0\s*,\s*0|255\s*,\s*255\s*,\s*255)|"
    r"\b(?:red|orange|yellow|amber|lime|green|emerald|teal|cyan|sky|blue|indigo|violet|purple|fuchsia|pink|rose|"
    r"gold|crimson|magenta|navy|coral|salmon|tomato|aqua|turquoise)\b", re.I)


def flt_gradient_colored(m, ctx, v):
    i = m.end() - 1
    j = match_close(v, i, "(", ")", 600)
    inner = v[i:j + 1] if j > 0 else v[i:i + 200]
    return bool(NON_NEUTRAL.search(inner))


def flt_letter_spacing(m, ctx, v):
    num = float(m.group(1).replace(" ", ""))
    unit = (m.group(2) or "").lower()
    a = abs(num)
    if unit in ("em", "rem"):
        return "high" if a >= 0.02 else ("medium" if a >= 0.01 else False)
    if unit == "px":
        return "high" if a >= 0.5 else ("medium" if a >= 0.3 else False)
    return False


def flt_radius_large(m, ctx, v):
    n, unit = float(m.group(1)), m.group(2).lower()
    px = n if unit == "px" else n * 16
    return 24 <= px <= 96


def flt_not_quote(m, ctx, v):
    """Drop matches inside a quotation (a review, a judge's comment): the words are not the site's own."""
    return ctx.skip("in a quotation") if ctx.in_quotation(m.start()) else True


def flt_copy_en(m, ctx, v):
    """English word lists only judge English or unmarked text that is not a quotation."""
    if ctx.in_quotation(m.start()):
        return ctx.skip("in a quotation")
    if not ctx.is_english(m.start()):
        return ctx.skip("in another language")
    return True


QUOTE_SEL = re.compile(r"(?:^|[\s,>+~])(?:blockquote|q|cite|em|i|address|dfn|var)(?![\w-])", re.I)


def flt_css_italic(m, ctx, v):
    blk = ctx.block_at(m.start())
    if blk and QUOTE_SEL.search(blk[2]):
        return ctx.skip("on a quotation or emphasis selector")
    return True


def flt_real(m, ctx, v):
    tail = v[m.end():m.end() + 14].lower()
    if re.match(r"[- ]?(?:estate|time|numbers?|property|madrid|id\b)", tail):
        return False
    return flt_copy_en(m, ctx, v)


# A plain link is not a source: hero stats usually sit next to the call-to-action buttons.
# Only links that look like citations count (footnote anchors, DOI/arXiv/PubMed, PDFs, research pages).
CITATION_LINK = (r"<a\s[^>]*href\s*=\s*[\"'][^\"']*(?:#(?:fn|footnote|note|ref|cite|source)|doi\.org|arxiv\.org|pubmed|"
                 r"\.pdf\b|/(?:research|stud(?:y|ies)|reports?|methodology|sources?)\b)")
SOURCE_NEAR = re.compile(
    r"\bsources?\b|according to|\bstudy\b|\bsurvey\b|\breport\b|footnote|as of\b|data from|based on|\bn\s?=|"
    + CITATION_LINK + r"|<sup|cite|methodology|(?<!/)\*(?!/)", re.I)


# "Collection 24+", "Collection décorative EGGER 24+", "Edition 2x", "v3+" are names, not claims.
PRODUCT_BEFORE = re.compile(
    r"\b(?:collections?|collezione|colecci[oó]n|kollektion|kolekcija|kollekci[oó]|edition|series|version|model|release|generation|gen|v)"
    r"(?:\s+[^\s<>]+){0,2}?\s*$", re.I)


def flt_pill_label(m, ctx, v):
    head = re.match(r"<(\w+)\b([^>]*)>([\s\S]*?)</\1>", m.group(0))
    if not head:
        return True
    cls = re.search(r"class(?:Name)?\s*=\s*[\"']([^\"']*)", head.group(2))
    toks = [t.split(":")[-1] for t in (cls.group(1).split() if cls else [])]
    if "absolute" in toks or "fixed" in toks:
        return ctx.skip("positioned out of flow (close button, corner badge), not above the headline")
    before_heading = re.split(r"<h[12]\b", m.group(0), maxsplit=1)[0]
    if not re.search(r"[^\W\d_]{2,}", re.sub(r"<[^>]+>", "", before_heading)):
        return ctx.skip("icon-only control, not a label pill")
    return True


def flt_stat(m, ctx, v):
    if ctx.in_quotation(m.start()):
        return ctx.skip("in a quotation")
    a, b = max(0, m.start() - 250), min(len(ctx.raw), m.end() + 250)
    if SOURCE_NEAR.search(ctx.raw[a:b]):
        return False
    if PRODUCT_BEFORE.search(v[max(0, m.start() - 40):m.start()]):
        return False
    after = v[m.end():m.end() + 12].lower()
    if re.match(r"\s*(?:off|discount)", after):
        return False
    return True


DIMENSION_AFTER = re.compile(r"\s*\d")   # "60 x 35mm", "1920x1080": a size, not a multiplier


def flt_multiplier(m, ctx, v):
    if DIMENSION_AFTER.match(v, m.end()):
        return ctx.skip("dimension (N x M), not a multiplier")
    if ctx.inside(m.start(), ("dd", "dt", "td", "th")):
        return ctx.skip("definition or table value")
    return flt_stat(m, ctx, v)


CSS_FUNC_BEFORE = re.compile(r"(?:color-mix|rgba?|hsla?|hwb|oklch|oklab|lab|lch|calc|clamp|min|max|"
                             r"(?:linear|radial|conic)-gradient|translate[XY]?|scale)\((?:[^()]|\([^()]*\))*$", re.I)
PCT_SUFFIX = re.compile(r"-?[a-zà-ɏ]", re.I)   # Hungarian and similar: 100%-os, 100%ig, 50%-kal
SCORE_WORDS = re.compile(r"\b(?:score[sd]?|scoring|result|points?|grade|rating|marks?|judg\w*|jury|entries|pontsz\w*|eredmény\w*|zsűri\w*)\b", re.I)


def flt_percent(m, ctx, v):
    if CSS_FUNC_BEFORE.search(v[max(0, m.start() - 120):m.start()]):
        return ctx.skip("CSS value (color-mix, rgba, calc, gradient)")
    if not flt_stat(m, ctx, v):
        return False
    if PCT_SUFFIX.match(v, m.end()):
        return ctx.skip("percent with a case suffix")
    if ctx.inside(m.start(), ("dd", "dt", "td", "th")):
        return ctx.skip("definition or table value")
    sent_a = max(v.rfind(".", 0, m.start()), v.rfind("\n", 0, m.start()), m.start() - 160) + 1
    sent_b = v.find(".", m.end())
    sent = v[sent_a:sent_b if 0 <= sent_b < m.end() + 160 else m.end() + 160]
    if SCORE_WORDS.search(sent):
        return ctx.skip("scoring rule, not a claim")
    near = v[max(0, m.start() - 40):m.end() + 50].lower()
    if re.search(r"uptime|satisf|faster|increase|growth|accura|success|guarantee|customers|users|of (?:our|all)|"
                 r"improv|reduc|boost|saved|savings|roi|retention|conversion", near):
        return "medium"
    return "low"


def flt_solid_border(m, ctx, v):
    seg = v[m.end():m.end() + 60]
    if re.match(r"\s*(?:transparent|currentcolor|inherit|none)\b", seg, re.I):
        return False
    c = re.match(r"\s*(#[0-9a-fA-F]{3,8}|rgba?\([^)]*\)|hsla?\([^)]*\))", seg)
    if c:
        col = parse_color(c.group(1))
        if col and col[1] < 0.15:      # grey / black / white borders are not "accent" borders
            return False
        return "high"
    if re.match(r"\s*var\(\s*--[\w-]*(?:accent|primary|brand|color|theme|secondary)", seg, re.I):
        return "high"
    blk = ctx.block_at(m.start())
    if blk and re.search(r"(?:^|[\s,>+~])(?:blockquote|q)(?![\w-])", blk[2], re.I):
        return ctx.skip("quotation bar without an accent colour")
    return "medium"


def flt_css_quote_bar(m, ctx, v):
    blk = ctx.block_at(m.start())
    if blk and re.search(r"(?:^|[\s,>+~])(?:blockquote|q)(?![\w-])", blk[2], re.I):
        return ctx.skip("quotation bar without an accent colour")
    return True


def flt_border_width(m, ctx, v):
    """A width-only left border (no colour token) on a quotation is the standard quote bar."""
    return ctx.skip("quotation bar without an accent colour") if ctx.in_quotation(m.start()) else True


def check_pills(ctx: Ctx, rule: Rule) -> None:
    sem = re.compile(r"(?:^|[\s_-])(?:badge|pill|chip|tag|label-pill)s?(?:$|[\s_-])", re.I)
    hits = []
    for a, b in ctx.class_spans():
        flat = " ".join(ctx.raw[a:b].split())
        tokens = [t.split(":")[-1] for t in flat.split()]
        if sem.search(flat):
            hits.append((a, "semantic badge/pill/chip/tag class"))
        elif ("rounded-full" in tokens and any(re.match(r"px-\d", t) for t in tokens)
              and any(re.match(r"text-(?:xs|sm|\[1\d?px\])", t) for t in tokens)
              and any(t == "border" or t.startswith("bg-") or t.startswith("border-") for t in tokens)):
            hits.append((a, "utility-built pill (rounded-full + px + small text + border/bg)"))
    if len(hits) >= 3:
        conf = "high" if len(hits) >= 8 else "medium"
        for off, why in hits:
            ctx.emit(rule.id, off, conf, "%s; %d pill-like elements in file" % (why, len(hits)))


TRAFFIC = re.compile(r"#ff5f5[67]|#ffbd2e|#febc2e|#27c93f|#28c840|#28ca42|#ff605c|#ffbd44|#00ca4e", re.I)


def check_mock_ui(ctx: Ctx, rule: Rule) -> None:
    raw = ctx.raw
    lights = set(m.group(0).lower() for m in TRAFFIC.finditer(raw))
    if len(lights) >= 2:
        m = TRAFFIC.search(raw)
        if m:
            ctx.emit(rule.id, m.start(), "high", "macOS-style window dots (red/yellow/green) used to fake an app window")
    tw = ctx.view("tw")
    reds = [m.start() for m in re.finditer(r"bg-(?:red|rose)-[45]00", tw)]
    yel = [m.start() for m in re.finditer(r"bg-(?:yellow|amber)-[3-5]00", tw)]
    grn = [m.start() for m in re.finditer(r"bg-(?:green|emerald)-[45]00", tw)]
    if reds and yel and grn and max(reds[0], yel[0], grn[0]) - min(reds[0], yel[0], grn[0]) < 700:
        ctx.emit(rule.id, reds[0], "medium", "red/yellow/green dot trio built from utilities (fake window chrome)")
    names = re.compile(
        r"(?:class|className|id)\s*=\s*[\"'{`][^\"'`}]*?\b[\w-]*(?:mockup|mock-up|device-frame|phone-frame|browser-frame|"
        r"browser-mock|window-chrome|fake-ui|mock-ui|laptop-frame|device-mock|hero-mock)[\w-]*", re.I)
    for m in names.finditer(ctx.view("markup")):
        ctx.emit(rule.id, m.start(), "medium", "mock device/browser/UI frame used as decoration")
    for m in re.finditer(r"\.[\w-]*(?:mockup|device-frame|phone-frame|browser-frame|window-chrome|fake-ui|mock-ui)[\w-]*\s*[{,]",
                         ctx.css_text(), re.I):
        ctx.emit(rule.id, m.start(), "medium", "CSS for a mock device/browser/UI frame")
    if ctx.kind == "markup":
        depth, worst, at = 0, 0, 0
        void = {"br", "hr", "img", "input", "meta", "link", "source", "area", "base", "col", "embed", "wbr", "track", "path"}
        for m in re.finditer(r"<(/?)([A-Za-z][\w:-]*)\b[^>]*?(/?)>", ctx.view("markup")):
            closing, name, selfc = m.group(1), m.group(2).lower(), m.group(3)
            if closing:
                depth = max(0, depth - 1)
            elif not selfc and name not in void:
                depth += 1
                if depth > worst:
                    worst, at = depth, m.start()
        if worst >= 18:
            ctx.emit(rule.id, at, "low", "very deep DOM nesting (%d levels): possible over-built UI" % worst)


def check_opacities(ctx: Ctx, rule: Rule) -> None:
    tw = ctx.view("tw")
    seen: Dict[str, int] = {}
    rx = re.compile(
        r"(?<![^\s\"'`{(,\[])" + VARIANT + r"!?((?:bg|text|border|ring|from|via|to|shadow|divide|outline|fill|stroke|"
        r"decoration|accent|caret)-[a-z]+(?:-\d{2,3})?/(?:\d{1,3}|\[[\d.]+\]))(?![\w\-])")
    for m in rx.finditer(tw):
        seen.setdefault(m.group(1), m.start())
    if len(seen) >= 5:
        conf = "medium" if len(seen) >= 8 else "low"
        ctx.emit(rule.id, min(seen.values()), conf, "%d distinct colour/opacity utilities (e.g. %s)" % (
            len(seen), ", ".join(sorted(seen)[:4])))
    css = ctx.css_text()
    alphas: Dict[str, int] = {}
    for m in re.finditer(r"(?:rgba|hsla)\(([^)]*)\)", css, re.I):
        parts = re.split(r"[,/]", m.group(1))
        if len(parts) >= 4:
            alphas.setdefault(parts[-1].strip(), m.start())
    for m in re.finditer(r"#[0-9a-fA-F]{6}([0-9a-fA-F]{2})\b", css):
        alphas.setdefault(m.group(1).lower(), m.start())
    if len(alphas) >= 6:
        ctx.emit(rule.id, min(alphas.values()), "medium" if len(alphas) >= 9 else "low",
                 "%d distinct alpha values in colours" % len(alphas))
    hexes = {m.group(0).lower() for m in re.finditer(r"#(?:[0-9a-fA-F]{6}|[0-9a-fA-F]{3})\b", css)}
    if len(hexes) >= 20:
        m = re.search(r"#(?:[0-9a-fA-F]{6}|[0-9a-fA-F]{3})\b", css)
        ctx.emit(rule.id, m.start() if m else 0, "low", "%d distinct hex colours in one file" % len(hexes))
    ops = {m.group(1) for m in re.finditer(r"(?<![\w-])opacity\s*:\s*(0?\.\d+)", css)}
    if len(ops) >= 5:
        m = re.search(r"(?<![\w-])opacity\s*:\s*0?\.\d+", css)
        ctx.emit(rule.id, m.start() if m else 0, "low", "%d distinct opacity values in one file" % len(ops))


def _is_border_token(t: str) -> bool:
    if t == "border" or re.fullmatch(r"border-(?:[1-9]|\[\d+px\])", t):
        return True
    return bool(re.fullmatch(
        r"border-(?:gray|slate|zinc|neutral|stone|black|white|border|input|[a-z]+-\d{2,3}|primary|accent|muted|\[#[0-9a-fA-F]+\])(?:/\d+)?", t))


def check_cards(ctx: Ctx, rule: Rule) -> None:
    cards = []
    for a, b in ctx.class_spans():
        tokens = [t.split(":")[-1] for t in ctx.raw[a:b].split()]
        has_border = any(_is_border_token(t) for t in tokens)
        has_round = any(re.fullmatch(r"rounded-(?:lg|xl|2xl|3xl|\[\d+px\])|rounded", t) for t in tokens)
        has_depth = any(re.fullmatch(r"shadow(?:-\w+)?", t) for t in tokens) or any(t.startswith("bg-") for t in tokens)
        if has_border and has_round and has_depth:
            cards.append(a)
    css_cards, styled = [], 0
    css = ctx.css_text()
    for a, b, sel in ctx.blocks():
        body = css[a:b]
        if not (re.search(r"(?<![\w-])border(?:-width)?\s*:\s*[\d.]+(?:px|rem)", body, re.I)
                and re.search(r"border-?radius\s*:\s*(?:[89]|\d{2,})", body, re.I)):
            continue
        shadow = re.search(r"box-?shadow\s*:", body, re.I)
        # a fill instead of a shadow only with a clearly large radius, and never on buttons or form fields
        filled = (re.search(r"background(?:-color)?\s*:\s*(?!\s*(?:none|transparent|inherit)\b)", body, re.I)
                  and re.search(r"border-?radius\s*:\s*(?:1[2-9]|[2-9]\d|\d{3,})(?:\.\d+)?px", body, re.I)
                  and not re.search(r"btn|button|input|field|select|badge|pill|chip|tag\b", sel, re.I))
        if shadow or filled:
            css_cards.append(a)
            styled += ctx.css_weight(a)
    for group, n, label in ((cards, len(cards), "bordered+rounded+shadowed/filled container (utility classes)"),
                            (css_cards, styled, "CSS rule combining border + radius + shadow or fill (card style)")):
        if n >= 3:
            conf = "medium" if n >= 6 else "low"
            for off in group:
                ctx.emit(rule.id, off, conf, "%s; %d in file" % (label, n))


def check_diagrams(ctx: Ctx, rule: Rule) -> None:
    if ctx.kind != "markup":
        return
    for m in re.finditer(r"<svg\b[\s\S]*?</svg>", ctx.view("markup"), re.I):
        blob = m.group(0)
        shapes = len(re.findall(r"<(?:rect|circle|path|line|polyline|polygon|ellipse)\b", blob))
        texts = len(re.findall(r"<text\b", blob))
        arrows = len(re.findall(r"marker-end|<marker\b", blob))
        if shapes >= 20 and (texts >= 5 or arrows >= 2):
            ctx.emit(rule.id, m.start(), "low",
                     "inline SVG with %d shapes, %d text labels, %d connectors: possibly an over-detailed diagram" % (shapes, texts, arrows))
    for m in re.finditer(r"class(?:Name)?\s*=\s*[\"'][^\"']*\b(?:mermaid|flowchart|architecture-diagram|schematic|process-diagram)\b",
                         ctx.view("markup"), re.I):
        ctx.emit(rule.id, m.start(), "low", "diagram container (mermaid/flowchart/architecture/process diagram)")


WORD_RX = re.compile(r"[^\W\d_]+(?:['’][^\W\d_]+)?")   # letters in any script, so accented words stay whole


def check_filler(ctx: Ctx, rule: Rule) -> None:
    """Filler phrases from the lexicon, each language's list only on text in that language
    (English also on unmarked text); three or more in a file make a finding."""
    hits: List[int] = []
    for v in (ctx.view("text"), ctx.view("strings")):
        if not v:
            continue
        for lang in sorted(ctx.cfg.lexicon):
            rx = lexicon_rx(ctx.cfg, lang, "filler")
            if rx is None:
                continue
            for m in rx.finditer(v):
                off = m.start()
                if ctx.in_quotation(off):
                    ctx.skip("in a quotation")
                elif ctx.lang_code(off) != lang:
                    if lang == "en":
                        ctx.skip("in another language")
                else:
                    hits.append(off)
    if len(hits) >= 3:
        for off in hits:
            ctx.emit(rule.id, off, "low", "AI-style filler phrase (x%d in file)" % len(hits))


def check_verbose(ctx: Ctx, rule: Rule) -> None:
    check_filler(ctx, rule)
    if ctx.kind != "markup":
        return
    mk = ctx.view("markup")
    for m in re.finditer(r"<p\b[^>]*>([\s\S]*?)</p>", mk, re.I):
        txt = re.sub(r"<[^>]+>|\{[^{}]*\}", " ", m.group(1))
        words = len(txt.split())
        if words < 110:
            continue
        if ctx.inside(m.start(), ("details",)):
            ctx.skip("in collapsed <details>")
        elif ctx.in_quotation(m.start()):
            ctx.skip("in a quotation")
        elif ctx.foreign(m.start() + 2):
            ctx.skip("in another language")
        else:
            ctx.emit(rule.id, m.start(), "low", "very long paragraph (%d words); check for padding" % words)
    for m in re.finditer(r"<h([1-3])\b[^>]*>([\s\S]*?)</h\1>\s*<p\b[^>]*>([\s\S]*?)</p>", mk, re.I):
        # English drops its stop words; other languages keep words of 4+ letters, which removes most
        # articles and conjunctions, minus the longer stop words their lexicon lists (if any).
        lang = ctx.lang_code(m.start(3))
        stop = set(ctx.cfg.lexicon.get(lang, {}).get("stop_words", []))
        keep = (lambda w: w not in stop) if lang == "en" else (lambda w: len(w) >= 4 and w not in stop)
        h = {w for w in WORD_RX.findall(re.sub(r"<[^>]+>", " ", m.group(2)).lower()) if keep(w)}
        p = {w for w in WORD_RX.findall(re.sub(r"<[^>]+>", " ", m.group(3)).lower()) if keep(w)}
        if len(h) >= 3 and len(h & p) / float(len(h)) >= 0.75:
            ctx.emit(rule.id, m.start(), "low", "paragraph restates the heading above it (%d%% word overlap)" % int(100 * len(h & p) / len(h)))


EYEBROW_RX = re.compile(r"<(p|span|div|small|h5|h6)\b([^>]*)>\s*([^<>{}]{2,60}?)\s*</\1>\s*(?=<h[1-4]\b)", re.I)
EYEBROW_NAME = re.compile(r"eyebrow|kicker|overline|pre-?title|super-?title|section-(?:label|tag)", re.I)


def check_eyebrows(ctx: Ctx, rule: Rule) -> None:
    for m in EYEBROW_RX.finditer(ctx.view("markup")):
        attrs, text = m.group(2), m.group(3)
        caps = bool(re.search(r"uppercase|text-transform", attrs, re.I)) or (len(text) >= 3 and text.isupper())
        track = bool(re.search(r"tracking-(?:wide|wider|widest|\[)|letter-?spacing", attrs, re.I))
        named = bool(EYEBROW_NAME.search(attrs))
        small = bool(re.search(r"text-(?:xs|sm|\[1\d)|font-size|\bsmall\b", attrs, re.I))
        if named or (caps and track):
            ctx.emit(rule.id, m.start(), "high", "small label directly above a heading: %r" % text[:40])
        elif caps and small:
            ctx.emit(rule.id, m.start(), "medium", "small all-caps label directly above a heading: %r" % text[:40])


def check_numbering(ctx: Ctx, rule: Rule) -> None:
    found: List[Tuple[int, str]] = []
    mk = ctx.view("markup")
    for m in re.finditer(r">\s*(0[1-9])\s*<", mk):
        found.append((m.start(), m.group(1)))
    for m in re.finditer(r">\s*(0[1-9])\s*(?:[./\u2014\u2013-]|/\s*0\d)\s*[A-Za-z0-9]", mk):
        found.append((m.start(), m.group(1)))
    if ctx.kind != "css":
        for m in re.finditer(r"(?:number|step|num|index|label|no)\s*:\s*[\"'](0[1-9])[\"']", ctx.raw, re.I):
            found.append((m.start(), m.group(1)))
    distinct = {n for _, n in found}
    if len(distinct) >= 2:
        conf = "high" if len(distinct) >= 3 else "medium"
        for off, n in sorted(set(found)):
            ctx.emit(rule.id, off, conf, "zero-padded section/step number %s (%d distinct numbers in file)" % (n, len(distinct)))


def check_ascii(ctx: Ctx, rule: Rule) -> None:
    if ctx.kind != "markup":
        return
    for m in re.finditer(r"<pre\b[^>]*>([\s\S]*?)</pre>", ctx.view("markup"), re.I):
        body = html.unescape(re.sub(r"<[^>]+>", "", m.group(1)))
        lines = [l for l in body.split("\n") if l.strip()]
        if len(lines) < 4:
            continue
        if re.search(r"\b(?:function|const|import|def|class|return|SELECT|npm|pip|git|curl)\b|<\?php|\$ [a-z]", body):
            continue
        chars = [c for c in body if not c.isspace()]
        sym = sum(1 for c in chars if not c.isalnum())
        avg = sum(len(l) for l in lines) / float(len(lines))
        if chars and sym / float(len(chars)) >= 0.55 and avg >= 8:
            boxy = bool(re.search(r"[\u2500-\u259F]", body))
            ctx.emit(rule.id, m.start(), "high" if boxy else "medium",
                     "<pre> block made mostly of symbols (%d lines): ASCII art" % len(lines))


MONO = re.compile(
    r"monospace|ui-monospace|SFMono|SF Mono|Menlo|Consolas|Courier|JetBrains Mono|IBM Plex Mono|Space Mono|Geist Mono|"
    r"Fira (?:Code|Mono)|DM Mono|Roboto Mono|Source Code Pro|Inconsolata|Martian Mono|Commit Mono", re.I)
TEXTISH_SEL = re.compile(
    r"(?:^|[\s,>+~])(?:html|body|:root|\*|h[1-6]|p|a|button|li|nav|label|span|small)(?![\w-])|"
    r"\.(?:btn|button|nav|menu|label|caption|subtitle|heading|title|badge|tag|eyebrow|kicker|text|lead|hero|card)\b", re.I)
CODEISH_SEL = re.compile(r"\b(?:code|pre|kbd|samp|tt|hljs|prism|editor|terminal|mono|codeblock|highlight)\b", re.I)


def check_mono(ctx: Ctx, rule: Rule) -> None:
    other = []
    css = ctx.css_text()
    for a, b, sel in ctx.blocks():
        body = css[a:b]
        m = re.search(r"font-?family\s*:\s*([^;}]*)", body, re.I)
        if m and MONO.search(m.group(1)):
            if CODEISH_SEL.search(sel):
                continue
            if TEXTISH_SEL.search(sel):
                strong = re.search(r"(?:^|[\s,])(?:html|body|:root|\*|p)(?![\w-])", sel)
                ctx.emit(rule.id, a, "high" if strong else "medium", "monospace font on UI text selector %r" % sel[:50])
            else:
                other.append(a)
    for m in re.finditer(r"--font-(?:sans|body|base|heading|display|primary)[\w-]*\s*:\s*([^;}]*)", css, re.I):
        if MONO.search(m.group(1)):
            ctx.emit(rule.id, m.start(), "high", "main font variable points at a monospace font")
    if len(other) >= 4:
        for off in other:
            ctx.emit(rule.id, off, "low", "monospace font on many non-code selectors (%d)" % len(other))
    mono_tokens = [m.start() for m in TW(r"font-mono").finditer(ctx.view("tw"))]
    if len(mono_tokens) >= 3:
        conf = "medium" if len(mono_tokens) >= 5 else "low"
        for off in mono_tokens:
            ctx.emit(rule.id, off, conf, "font-mono used %d times in file" % len(mono_tokens))


SUBTITLE_SEL = re.compile(r"sub|eyebrow|kicker|overline|label|caption|tagline|lead|heading|title|h[2-6]|small|tag|badge|meta|category|section", re.I)
CAPS_NODE = re.compile(r"<(p|h[2-6]|span|div|small|li)\b[^>]*>\s*([^<>{}]{14,90}?)\s*</\1>", re.I)


def check_caps(ctx: Ctx, rule: Rule) -> None:
    css = ctx.css_text()
    generic = []
    for a, b, sel in ctx.blocks():
        body = css[a:b]
        if not re.search(r"text-?transform\s*:\s*[\"']?uppercase", body, re.I):
            continue
        wide = re.search(r"letter-?spacing\s*:\s*[\"']?(?:0?\.(?:[1-9]\d*)em|[2-9]px)", body, re.I)
        if wide:
            ctx.emit(rule.id, a, "medium", "uppercase with wide letter-spacing on %r" % sel[:50])
        elif SUBTITLE_SEL.search(sel):
            ctx.emit(rule.id, a, "medium", "uppercase on subtitle/label-like selector %r" % sel[:50])
        else:
            generic.append(a)
    if len(generic) >= 6:
        for off in generic:
            ctx.emit(rule.id, off, "low", "text-transform: uppercase used in %d rules" % len(generic))
    plain = []
    for a, b in ctx.class_spans():
        tokens = [t.split(":")[-1] for t in ctx.raw[a:b].split()]
        if "uppercase" in tokens:
            if any(re.fullmatch(r"tracking-(?:wide|wider|widest|\[0?\.\d+em\])", t) for t in tokens):
                ctx.emit(rule.id, a, "medium", "uppercase + wide tracking utilities")
            else:
                plain.append(a)
    if len(plain) >= 6:
        for off in plain:
            ctx.emit(rule.id, off, "low", "uppercase utility used %d times" % len(plain))
    nodes = []
    for m in CAPS_NODE.finditer(ctx.view("markup")):
        t = m.group(2)
        if len([c for c in t if c.isalpha()]) >= 10 and t == t.upper() and len(t.split()) >= 2:
            nodes.append((m.start(), t))
    if len(nodes) >= 2:
        for off, t in nodes:
            ctx.emit(rule.id, off, "medium", "copy typed in capitals: %r" % t[:40])


HERO_SEL = re.compile(r"hero|banner|body|html|:root|section|header|main|page|landing|wrapper|container|\.bg|background|app", re.I)


def split_args(s: str) -> List[str]:
    """Split a CSS function's argument list on top-level commas."""
    out, depth, cur = [], 0, ""
    for c in s:
        if c == "(":
            depth += 1
        elif c == ")":
            depth -= 1
        if c == "," and depth == 0:
            out.append(cur.strip())
            cur = ""
        else:
            cur += c
    return out + [cur.strip()]


def solid_gradient(args: List[str]) -> bool:
    """linear-gradient(90deg, x, x): every colour stop the same colour, so it paints a flat fill."""
    if args and re.match(r"(?:to\s|-?[\d.]+(?:deg|turn|rad|grad)\b|circle|ellipse|at\s|from\s)", args[0], re.I):
        args = args[1:]
    stops = {re.sub(r"\s+-?[\d.]+(?:%|px|r?em)?(?:\s+-?[\d.]+(?:%|px|r?em)?)?$", "", a).lower() for a in args}
    return len(args) >= 2 and len(stops) == 1


def check_gradients(ctx: Ctx, rule: Rule) -> None:
    css = ctx.css_text()
    for m in re.finditer(r"(?:repeating-)?(?:linear|radial|conic)-gradient\s*\(", css, re.I):
        if not flt_gradient_colored(m, ctx, css):
            continue
        j = match_close(css, m.end() - 1, "(", ")", 600)
        if j > 0 and solid_gradient(split_args(css[m.end():j])):
            ctx.skip("single-colour gradient (a flat fill)")
            continue
        blk = ctx.block_at(m.start())
        sel = blk[2] if blk else ""
        body = css[blk[0]:blk[1]] if blk else ""
        if re.search(r"background-size\s*:[^;}]*\s(?:[0-4](?:\.\d+)?px|0?\.\d+r?em)\s*(?:[;}]|$)", body, re.I):
            ctx.skip("hairline or underline drawn with a gradient")
            continue
        if m.group(0).lower().startswith("repeating"):
            ctx.emit(rule.id, m.start(), "low", "repeating gradient (stripe or pattern; check it is not a decorative background)")
            continue
        prop = css[max(0, m.start() - 60):m.start()]
        is_bg = re.search(r"background(?:-image)?\s*:[^;{}]*$", prop, re.I) is not None
        if blk and is_bg and HERO_SEL.search(sel):
            ctx.emit(rule.id, m.start(), "high", "gradient used as a page/section/hero background (%s)" % sel[:40])
        else:
            ctx.emit(rule.id, m.start(), "medium", "colour gradient")


def check_cream(ctx: Ctx, rule: Rule) -> None:
    hits = []
    for view in (ctx.css_text(), ctx.view("tw")):
        for m in COLOR_RX.finditer(view):
            if not is_cream(m.group(0)):
                continue
            ls = view.rfind("\n", 0, m.start()) + 1
            pre = view[ls:m.start()].lower()
            if re.search(r"background|bg-|\bbg\b|surface|canvas|paper|--bg|body|page|cream|ivory|parchment|beige", pre):
                hits.append((m.start(), m.group(0)))
    if hits:
        conf = "high" if len(hits) >= 3 else "medium"
        for off, col in hits:
            ctx.emit(rule.id, off, conf, "cream/ivory/parchment background colour %s" % col)


def check_pulse_dot(ctx: Ctx, rule: Rule) -> None:
    css = ctx.css_text()
    for a, b, sel in ctx.blocks():
        body = css[a:b]
        if not re.search(r"animation(?:-name)?\s*:[^;]*(?:pulse|ping|beacon|blink|breathe)", body, re.I):
            continue
        greenish = any(is_green(c.group(0)) for c in COLOR_RX.finditer(body)) or re.search(
            r"\b(?:green|limegreen|lime|seagreen|mediumseagreen)\b|var\(--[\w-]*(?:green|success|online|live|ok)[\w-]*\)", body, re.I)
        dotlike = re.search(r"border-?radius\s*:\s*(?:50%|9{3,}px|100%)", body, re.I) or re.search(r"pulse-?dot|status-?dot|live-?dot|online|dot", sel, re.I)
        if greenish and dotlike:
            ctx.emit(rule.id, a, "high", "pulsing green dot (%s)" % sel[:40])
        elif dotlike:
            ctx.emit(rule.id, a, "medium", "pulsing dot (%s)" % sel[:40])
    for a, b in ctx.class_spans():
        tokens = [t.split(":")[-1] for t in ctx.raw[a:b].split()]
        if not any(t in ("animate-ping", "animate-pulse") for t in tokens):
            continue
        rounded = "rounded-full" in tokens
        green = any(re.match(r"bg-(?:green|emerald|lime|teal)-\d", t) for t in tokens)
        small = any(re.fullmatch(r"(?:w|h|size)-(?:1|1\.5|2|2\.5|3|4|\[\d+px\])", t) for t in tokens)
        if rounded and green:
            ctx.emit(rule.id, a, "high", "pulsing green dot (animate-ping/pulse + green + rounded-full)")
        elif "animate-ping" in tokens or (rounded and small):
            ctx.emit(rule.id, a, "medium", "pulsing status dot")


def check_glow(ctx: Ctx, rule: Rule) -> None:
    css = ctx.css_text()
    for a, b, sel in ctx.blocks():
        body = css[a:b]
        m = re.search(r"(?<![\w-])filter\s*:\s*blur\(\s*(\d+)px", body, re.I)
        if m and int(m.group(1)) >= 40:
            orb = re.search(r"position\s*:\s*(?:absolute|fixed)", body, re.I) and re.search(
                r"border-?radius\s*:\s*(?:50%|9{3,}px)|background", body, re.I)
            ctx.emit(rule.id, a, "high" if orb else "medium", "large blur(%spx) element: glow/aura behind content (%s)" % (m.group(1), sel[:40]))
        m = re.search(r"box-?shadow\s*:[^;}]*?\b0\s+0\s+(\d+)px(?:\s+-?\d+px)?\s+(?:rgba?\(|hsla?\(|#|var\()", body, re.I)
        if m and int(m.group(1)) >= 40:
            ctx.emit(rule.id, a, "medium", "wide coloured box-shadow glow (%spx) on %s" % (m.group(1), sel[:40]))
        if re.search(r"(?:^|[\s.#])[\w-]*(?:glow|aurora|orb|blob|halo|spotlight)[\w-]*", sel, re.I) and re.search(r"gradient|blur|box-?shadow", body, re.I):
            ctx.emit(rule.id, a, "medium", "glow/aurora/orb/blob decoration selector %r" % sel[:40])
    for a, b in ctx.class_spans():
        tokens = [t.split(":")[-1] for t in ctx.raw[a:b].split()]
        blur = any(re.fullmatch(r"blur-(?:xl|2xl|3xl|\[(?:[4-9]\d|\d{3,})px\])", t) for t in tokens)
        pos = any(t in ("absolute", "fixed") for t in tokens)
        colored = any(re.match(r"bg-(?:[a-z]+-\d{2,3}|\[#[0-9a-fA-F]+\]|gradient|linear|radial)", t) for t in tokens)
        if blur and pos and colored:
            ctx.emit(rule.id, a, "high", "absolutely positioned coloured blob with heavy blur (glow behind content)")
        elif blur:
            ctx.emit(rule.id, a, "medium", "heavy blur utility (blur-xl or larger)")


GRIDISH = re.compile(
    r"(?<![\w-])(?:(?:[\w-]+:)*grid-cols-[34]|(?:feature|benefit|service|value|pillar|why|highlight)s?[\w-]*(?:grid|cards|list|row|items)|"
    r"(?:grid|cards)[\w-]*(?:feature|benefit)s?|three-col|features?-grid|cards?-grid)(?![\w])", re.I)
ICON_HINT = re.compile(
    r"<svg\b|<i\b|<img\b[^>]*icon|[\U0001F300-\U0001FAFF\u2600-\u27BF]|<(?:\w*Icon|Lucide\w+|Fa[A-Z]\w+|Hi[A-Z]\w+)\b|data-lucide|"
    r"class(?:Name)?\s*=\s*[\"'][^\"']*(?:icon|\bfa-|\bbi-)", re.I)


FR = r"(?:minmax\([^()]*\)|[\d.]+fr)"
GRID_COLS_CSS = re.compile(
    r"\.([\w-]+)\s*\{[^{}]*?grid-template-columns\s*:\s*(?:repeat\(\s*[34]\s*,|" + FR + r"(?:\s+" + FR + r"){2,3}\s*[;}])", re.I)


def grid_classes_in(ctx: Ctx) -> set:
    """Class names whose CSS rule lays children out in 3 or 4 equal-ish columns."""
    return {m.group(1) for m in GRID_COLS_CSS.finditer(ctx.view("css"))}


def check_icon_cards(ctx: Ctx, rule: Rule) -> None:
    if ctx.kind == "markup":
        mk = ctx.view("markup")
        grid_cls = ctx.grid_classes | grid_classes_in(ctx)
        for m in re.finditer(r"<(div|ul|section|ol)\b([^>]*)>", mk, re.I):
            gridish = GRIDISH.search(m.group(2))
            if not gridish and grid_cls:
                cm = re.search(r"class(?:Name)?\s*=\s*[\"']([^\"']*)", m.group(2))
                gridish = bool(cm and set(cm.group(1).split()) & grid_cls)
            if not gridish:
                continue
            tag = m.group(1).lower()
            depth, end = 1, -1
            for t in re.finditer(r"<(/?)%s\b[^>]*>" % tag, mk[m.end():m.end() + 14000], re.I):
                depth += -1 if t.group(1) else 1
                if depth == 0:
                    end = m.end() + t.start()
                    break
            if end < 0:
                continue
            body = mk[m.end():end]
            heads = len(re.findall(r"<h[2-5]\b", body, re.I))
            icons = len(ICON_HINT.findall(body))
            paras = len(re.findall(r"<p\b", body, re.I))
            if 3 <= heads <= 6 and icons >= 3 and paras >= 3:
                ctx.emit(rule.id, m.start(), "medium" if heads == 3 else "low", "grid of %d icon + heading + text cards" % heads)
    if ctx.ext in SCRIPTY:
        scr = ctx.raw
        icons = len(re.findall(r"\bicon\s*:", scr))
        titles = len(re.findall(r"\b(?:title|heading)\s*:", scr))
        descs = len(re.findall(r"\b(?:description|text|body|desc)\s*:", scr))
        if 3 <= icons <= 6 and titles >= icons and descs >= icons:
            m = re.search(r"\bicon\s*:", scr)
            ctx.emit(rule.id, m.start() if m else 0, "low", "data array of %d {icon, title, description} items: likely an icon-card row" % icons)


# Items in a list, cells, terms and footers are labels, not body copy.
LABEL_TAGS = ("li", "dd", "dt", "td", "th", "footer", "figcaption")


def check_two_word(ctx: Ctx, rule: Rule) -> None:
    hits: List[Tuple[int, str]] = []
    en = ctx.cfg.lexicon.get("en", {})
    abbr, courtesy = set(en.get("abbreviations", [])), set(en.get("courtesy", []))
    for m in re.finditer(r">([^<>{}]+)<", ctx.view("markup")):
        text = m.group(1)
        for s in re.split(r"(?<=[.!?])\s+", text.strip()):
            words = s.rstrip(".!?").split()
            if not (len(words) == 2 and s[-1] in ".!" and words[0][:1].isupper()
                    and all(re.fullmatch(r"[A-Za-z][A-Za-z'\u2019-]*", w) for w in words)
                    and words[0].lower() not in abbr):
                continue
            off = m.start(1) + max(0, text.find(s))
            if is_initial(s.split()[-1]):
                ctx.skip("name with an initial")
            elif s.endswith(("..", "…")):
                ctx.skip("placeholder with an ellipsis")
            elif " ".join(words).lower() in courtesy:
                ctx.skip("courtesy phrase")
            elif ctx.inside(off, LABEL_TAGS):
                ctx.skip("in a list item, table cell or footer")
            elif ctx.in_quotation(off):
                ctx.skip("in a quotation")
            elif not ctx.is_english(off):
                ctx.skip("in another language")
            else:
                hits.append((off, s))
    for m in re.finditer(r"(?<=[\"'`])[A-Z][A-Za-z'\u2019-]*\s[A-Za-z][A-Za-z'\u2019-]*[.!](?=[\"'`])", ctx.view("strings") or ""):
        hits.append((m.start(), m.group(0)))
    if hits:
        conf = "medium" if len(hits) >= 3 else "low"
        for off, s in hits:
            ctx.emit(rule.id, off, conf, "two-word sentence %r (%d in file)" % (s[:30], len(hits)))


HEAD_RX = re.compile(r"<h([1-3])\b[^>]*>([\s\S]*?)</h\1\s*>", re.I)
TITLE_ABBR = re.compile(r"\b(?:Inc|Ltd|Co|Corp|Dr|Mr|Ms|St|vs|etc|No)\.$")
INITIAL = re.compile(r"(?:[^\W\d_]|Cs|Dzs?|Gy|Ly|Ny|Sz|Ty|Zs|Ch|Th|Sh)\.")


def is_initial(w: str) -> bool:
    """'K.', 'Sz.', 'Gy.', 'Dzs.': a capital initial, including the digraph initials of Hungarian names."""
    return bool(INITIAL.fullmatch(w)) and w[0].isupper()


def ends_with_initial(t: str) -> bool:
    """'Gergely S.', '2. Gergely Sz.': a name whose last word is an initial and a period."""
    parts = t.split()
    return len(parts) >= 2 and is_initial(parts[-1])


def check_heading_periods(ctx: Ctx, rule: Rule) -> None:
    mk = ctx.view("markup")
    for m in HEAD_RX.finditer(mk):
        inner = re.sub(r"\{\{[\s\S]*?\}\}|\{[^{}]*\}|<\?[\s\S]*?\?>|<%[\s\S]*?%>|<[^>]+>", "", m.group(2))
        t = " ".join(html.unescape(inner).split())
        if len(t) >= 3 and t.endswith(".") and not t.endswith("..") and not TITLE_ABBR.search(t):
            if ends_with_initial(t):
                ctx.skip("name with an initial")
                continue
            ctx.emit(rule.id, m.start(), "high" if m.group(1) in "12" else "medium", "h%s ends with a period: %r" % (m.group(1), t[-40:]))
    for m in re.finditer(r"<title\b[^>]*>([^<{]*)</title>", mk, re.I):
        t = m.group(1).strip()
        if len(t) >= 3 and t.endswith(".") and not t.endswith(".."):
            ctx.emit(rule.id, m.start(), "medium", "<title> ends with a period: %r" % t[-40:])
    big = (r"<(p|div|span)\b[^>]*class(?:Name)?\s*=\s*[\"'][^\"']*(?:text-(?:[4-9])xl|font-display|hero-title|headline|display-\d)"
           r"[^\"']*[\"'][^>]*>\s*([^<>{}]{3,100}\.)\s*</\1>")
    for m in re.finditer(big, mk, re.I):
        ctx.emit(rule.id, m.start(), "medium", "heading-styled text ends with a period: %r" % m.group(2)[-40:])


def check_scroll_reveal(ctx: Ctx, rule: Rule) -> None:
    scr = ctx.view("script")
    for m in re.finditer(r"IntersectionObserver", scr or ""):
        seg = scr[m.start():m.start() + 1500]
        end = seg.find(".observe(")
        cb = seg[:end] if end > 0 else seg
        if (re.search(r"isIntersecting", cb)
                and not re.search(r"classList|\.style\b|setAttribute|\.animate\(|opacity|transform|className|dataset\.\w+\s*=", cb)):
            ctx.skip("observer only sets a flag or starts/pauses work off screen")
            continue
        if re.search(r"classList\.(?:add|toggle)\(\s*[\"'][\w-]*(?:visible|show|in-view|inview|animate|active|revealed?|fade|appear)|style\.opacity|isIntersecting", seg):
            ctx.emit(rule.id, m.start(), "high" if re.search(r"classList|style\.opacity", seg) else "medium",
                     "IntersectionObserver toggling visibility classes/opacity (scroll reveal)")
        else:
            ctx.emit(rule.id, m.start(), "low", "IntersectionObserver in use; confirm it is not a scroll-reveal effect")
    observer = bool(re.search(r"IntersectionObserver", scr or ""))
    for a, b in ctx.class_spans():
        base = [t for t in ctx.raw[a:b].split() if ":" not in t]
        if "opacity-0" not in base:
            continue
        # translate-x/y-1/2 centres an element (with left-1/2 / top-1/2); it is not an entrance offset
        moves = [t for t in base if re.match(r"-?(?:translate-[xy]-(?!1/2(?![\w/]))|scale-9|blur-sm)", t)]
        fades = [t for t in base if re.match(r"(?:transition|duration-)", t)]
        if "pointer-events-none" in base:
            ctx.skip("hidden interactive control (toggled, not revealed on scroll)")
        elif moves:
            ctx.emit(rule.id, a, "high" if observer else "medium",
                     "opacity-0 entrance state with a transform offset (reveal-on-scroll pattern)")
        elif fades:
            ctx.emit(rule.id, a, "medium" if observer else "low",
                     "opacity-0 with a transition; check whether it is revealed on scroll or toggled")


# --------------------------------------------------------------------------
# RULES: edit this table to tune or extend the audit
# --------------------------------------------------------------------------
# Rule(id, name, group, severity, avoid, instead, pats=[P(scope, regex, confidence, message, ...)], check=fn)
# scopes: css (CSS incl. <style>, style="", CSS-in-JS) | tw (class attribute values, @apply, clsx/cn calls)
#         text (visible copy of templates) | copy (text + string literals in JS/JSX/Vue/...) | markup (HTML/JSX w/o comments,
#         scripts, styles) | script (JS) | raw (whole file)

ICON_ARROW = (r"[\u2192\u27F6\u2794\u279C\u2197\u2198\u279D\u00BB\u203A\u25B6\u25B8]|Arrow(?:Right|UpRight|Up-Right)|arrow-(?:right|up-right)|"
              r"ChevronRight|chevron-right|MoveRight|arrow_forward|FaArrow|BsArrow|HiArrow|IconArrow|bi-arrow|fa-arrow")
ARROW_CONTROL = re.compile(r"<(button|a)\b[^>]*>(?:(?!</\1>)[\s\S]){0,400}?(?:" + ICON_ARROW + r")")
BUTTON_LIKE = re.compile(r"<(?:button|Button)\b|<a\b[^>]*class(?:Name)?\s*=\s*[\"'][^\"']*(?<![\w-])(?:btn|button|cta)(?![\w])")


def check_arrows(ctx: Ctx, rule: Rule) -> None:
    """Three or more arrow controls, or every button-like control (at least two) carrying an arrow."""
    mk = ctx.view("markup")
    if not mk:
        return
    hits = list(ARROW_CONTROL.finditer(mk))
    if len(hits) >= 3:
        for m in hits:
            ctx.emit(rule.id, m.start(), "medium", "button/link with an arrow glyph or icon (x%d in file)" % len(hits))
        return
    buttons = len(BUTTON_LIKE.findall(mk))
    if len(hits) == 2 and buttons == 2 and all(BUTTON_LIKE.match(m.group(0)) for m in hits):
        for m in hits:
            ctx.emit(rule.id, m.start(), "medium", "every button in the file has an arrow (2 of 2)")

RULES: List[Rule] = [
    # ---- Typography ----------------------------------------------------
    Rule("SLOP-01", "Tags / pills", "Typography", "medium",
         "Do not wrap labels, categories or statuses in pill/chip/badge components.",
         "Use plain sentence-case text; keep one badge style only where the value is operational (e.g. status).",
         [P("css", r"\.(?:badge|pill|chip|tag)s?\b[^{;]*\{", "low", "badge/pill/chip/tag component styles")],
         check_pills, heuristic=True),
    Rule("SLOP-03", "Excessive italics", "Typography", "low",
         "Do not italicize body copy, blurbs or pull-quotes as decoration.",
         "Use regular weight; reserve italics for a genuine quotation or a title of a work.",
         [P("css", r"font-?style[\"']?\s*:\s*[\"']?italic", "low", "font-style: italic", min_count=3, flt=flt_css_italic),
          P("tw", TW(r"italic"), "low", "italic utility", min_count=3, flt=flt_not_quote),
          P("markup", r"<(?:em|i)\b(?![^>]*(?:class|className)\s*=\s*[\"'][^\"']*(?:\bfa\b|\bfa-|\bfas\b|\bfar\b|\bfab\b|\bbi\b|\bbi-|icon|material|lucide|\bri-|\bti-))[^>]*>",
            "low", "<em>/<i> used many times", min_count=6, flt=flt_not_quote)]),
    Rule("SLOP-04", "One italic word in the headline", "Typography", "high",
         "Do not italicize a single word or phrase inside a heading for emphasis.",
         "Set the whole heading in one style; emphasize with weight or rewrite the line.",
         [P("markup", r"<h([1-3])\b[^>]*>(?:(?!</h\1>)[\s\S]){0,300}?<(?:em|i)\b(?![^>]*(?:fa|bi|icon|material|lucide))", "high",
            "emphasis tag (<em>/<i>) inside a heading"),
          P("markup", r"<h([1-3])\b[^>]*>(?:(?!</h\1>)[\s\S]){0,300}?<(?:span|mark|b|strong)\b[^>]*(?:\bitalic\b|font-?style\s*:\s*italic)", "high",
            "italic span inside a heading"),
          P("css", r"\bh[1-6]\s+(?:em|i)\b[^{}]*\{[^{}]*font-?style\s*:\s*italic", "medium", "CSS italicizes <em>/<i> inside headings"),
          P("css", r"\.(?:hero|title|headline|heading)[\w-]*\s+(?:em|i)\b[^{}]*\{", "medium", "CSS styles <em>/<i> inside a title class")]),
    Rule("SLOP-05", "Instrument Serif", "Typography", "high",
         "Do not use Instrument Serif (or a lookalike trend serif) as the heading face.",
         "Pick a body and a heading face that fit the brand instead of the current AI default.",
         [P("raw", r"Instrument[\s+_-]?Serif", "high", "Instrument Serif font referenced"),
          P("raw", r"Instrument[\s+_-]?Sans", "low", "Instrument Sans (same trend pairing) referenced")]),
    Rule("SLOP-06", "Negative letter-spacing", "Typography", "medium",
         "Do not tighten tracking on headings or big numerals.",
         "Use letter-spacing: 0 or slightly positive tracking; never tighten display type.",
         [P("css", r"letter-?spacing[\"']?\s*:\s*[\"']?\s*(-\s*\d*\.?\d+)\s*(em|px|rem)?", "high", "negative letter-spacing", flt=flt_letter_spacing),
          P("css", r"--[\w-]*tracking[\w-]*\s*:\s*-\s*[\d.]", "medium", "negative tracking custom property"),
          P("tw", TW(r"tracking-(?:tight|tighter)"), "medium", "tracking-tight/tighter (negative in default Tailwind; verify the theme)"),
          P("tw", TW(r"tracking-\[-[\d.]+(?:em|px|rem)\]"), "high", "arbitrary negative tracking utility")]),
    Rule("SLOP-19", "Excessive mono fonts", "Typography", "medium",
         "Do not set UI copy, headings or labels in a monospace font.",
         "Use a proportional face for interface text; keep mono for real code or tabular identifiers.",
         [], check_mono),
    Rule("SLOP-20", "ALL CAPS subtitles", "Typography", "medium",
         "Do not set subtitles, section labels or supporting lines in all caps.",
         "Use sentence case; if a tiny badge must be caps keep it short and never use caps for subtitles.",
         [], check_caps),
    Rule("SLOP-22", "Periods in titles", "Typography", "low",
         "Do not end headings or display titles with a period.",
         "Write titles as labels; if a line needs a full stop it is body text, not a title.",
         [], check_heading_periods),

    # ---- Layout & containers ---------------------------------------------
    Rule("SLOP-02", "Pills above the headline", "Layout & containers", "high",
         "Do not place a pill, chip or badge directly above the page or section headline.",
         "Start with the heading; put any needed action or label in the intro paragraph or button row.",
         [P("markup", r"<(span|div|p|a|button)\b[^>]*(?<![\w-])(?:rounded-full|pill|badge|chip|tag)(?![\w])[^>]*>(?:<\1\b[^>]*>(?:(?!</\1>)[\s\S]){0,120}</\1>|(?!</?\1\b)[\s\S]){1,200}</\1>(?:\s*</(?:div|span|p|a|button)>)?\s*<h[12]\b",
            "high", "pill/badge/chip element directly above an h1/h2", flt=flt_pill_label),
          P("markup", r"<(span|div|p|a|button)\b[^>]*(?<![\w-])(?:rounded-full|pill|badge|chip|tag)(?![\w])[^>]*>(?:<\1\b[^>]*>(?:(?!</\1>)[\s\S]){0,120}</\1>|(?!</?\1\b)[\s\S]){1,200}</\1>(?:\s*</(?:div|span|p|a|button)>)?"
                      r"\s*<(p|span|div|small)\b[^>]*>[^<>{}]{1,80}</\2>\s*<h[12]\b",
            "high", "pill/badge/chip above an h1/h2, with only a short label line between", flt=flt_pill_label),
          P("markup", r"<(Badge|Pill|Chip|Tag)\b[^>]*>[\s\S]{1,200}?</\1>\s*<h[12]\b", "high", "Badge/Pill/Chip component directly above an h1/h2", flags=0)]),
    Rule("SLOP-07", "Over-the-top detailed UI", "Layout & containers", "medium",
         "Do not decorate pages with miniature fake interfaces (device frames, mock toolbars, nested cards, status dots).",
         "Show one real screenshot or one simple product surface; keep detail for the working app.",
         [], check_mock_ui, heuristic=True),
    Rule("SLOP-08", "Overusing dividers", "Layout & containers", "low",
         "Do not separate every block, step or list item with a rule.",
         "Separate with spacing; keep a single rule only where two major regions would collide.",
         [P("markup", r"<hr\b", "low", "<hr> divider", min_count=4),
          P("markup", r"<(?:Separator|Divider|Hr)\b", "low", "Separator/Divider component", min_count=3, flags=0),
          P("tw", TW(r"divide-[xy](?:-\d+)?"), "low", "divide-x/y utility", min_count=2),
          P("tw", TW(r"border-[tb](?:-\d+)?"), "low", "many border-t/border-b rules", min_count=6),
          P("tw", TW(r"h-px"), "low", "h-px hairline rules", min_count=3),
          P("css", r"border-(?:top|bottom)\s*:\s*\d+(?:\.\d+)?px\s+(?:solid|dashed|dotted)", "low", "many 1px top/bottom borders", min_count=6),
          P("css", r"\.(?:divider|separator|hairline)\b[^{;]*\{", "low", "divider component styles")],
         heuristic=True),
    Rule("SLOP-10", "Containers with borders / everything in a card", "Layout & containers", "medium",
         "Do not put every section, feature or paragraph in a bordered or shadowed card.",
         "Let the page background carry content; card only clickable or truly distinct items and prefer spacing over strokes.",
         [], check_cards, heuristic=True),
    Rule("SLOP-11", "Overly detailed diagrams", "Layout & containers", "low",
         "Do not ship ornate illustration-like diagrams where a sentence would do.",
         "Use a short sentence, a numbered list or a plain diagram with a few shapes.",
         [], check_diagrams, heuristic=True),
    Rule("SLOP-13", "Code breadcrumbs", "Layout & containers", "medium",
         "Do not style nav crumbs or kickers as a code path or terminal prompt.",
         "Use ordinary page titles with a simple chevron, or no breadcrumb; do not fake a repository path.",
         [P("markup", r">\s*(?://\s?[A-Za-z]|~/|\$\s[a-z])[^<>{}\n]{1,60}<", "medium", "label styled like a code comment, home path or shell prompt"),
          P("copy", r"(?<![\w/])~/[\w.\-]+(?:/[\w.\-]+)*", "medium", "home-directory style path (~/...) in visible copy"),
          P("copy", r"\b(?:src|app|components|pages|lib)/[\w.\-\[\]]+(?:/[\w.\-\[\]]+)*\.(?:tsx?|jsx?|py|rs|go|vue|svelte|css)\b", "low", "source file path shown as visible copy"),
          P("markup", r"class(?:Name)?\s*=\s*[\"'][^\"']*\b(?:breadcrumbs?|crumbs?)\b[^\"']*\bfont-mono\b|class(?:Name)?\s*=\s*[\"'][^\"']*\bfont-mono\b[^\"']*\b(?:breadcrumbs?|crumbs?)\b",
            "medium", "breadcrumb set in a monospace font")]),
    Rule("SLOP-14", "Section numbering", "Layout & containers", "medium",
         "Do not number marketing sections or steps 01, 02, 03 as decoration.",
         "Use a plain <ol> if order matters (no styled zero-padded numerals); otherwise do not number.",
         [P("css", r"decimal-leading-zero", "medium", "zero-padded counters via CSS")], check_numbering),
    Rule("SLOP-15", "Overused eyebrows", "Layout & containers", "high",
         "Do not put a small uppercase label above every heading.",
         "Let the heading stand alone; add a kicker only when it carries information the heading lacks.",
         [P("css", r"\.[\w-]*(?:eyebrow|kicker|overline|pretitle|pre-title|supertitle|super-title|section-label|section-tag)[\w-]*\s*[{,.:\s]", "medium", "eyebrow/kicker/overline style"),
          P("tw", re.compile(r"(?<![\w-])(?:eyebrow|kicker|overline|pretitle|pre-title|supertitle|super-title|section-label|section-tag)[\w-]*", re.I),
            "medium", "eyebrow/kicker class")],
         check_eyebrows),
    Rule("SLOP-18", "Squircles", "Layout & containers", "low",
         "Do not use squircle/superellipse corners or oversized radii on every card as a default look.",
         "Use a modest, consistent radius (a few px to 0.5rem) or sharp corners; reserve full rounding for pills and avatars.",
         [P("css", r"corner-?shape[\"']?\s*:\s*[\"']?(?:squircle|superellipse)", "high", "corner-shape squircle/superellipse"),
          P("raw", r"squircle|superellipse|figma-squircle|smooth-corners", "medium", "squircle / superellipse reference"),
          P("css", r"border-?radius[\"']?\s*:\s*[\"']?\s*(\d+(?:\.\d+)?)(px|rem)\b", "low", "large corner radius on many elements", min_count=4, flt=flt_radius_large),
          P("tw", TW(r"rounded-(?:2xl|3xl|\[(?:2\d|3\d|4\d)px\])"), "low", "very rounded utility on many elements", min_count=4)],
         heuristic=True),
    Rule("SLOP-31", "Three icon cards in a row", "Layout & containers", "medium",
         "Do not build a feature row of three (or four) icon-plus-heading-plus-sentence cards.",
         "Write the features as a list, or lead with one feature and a real image.",
         [], check_icon_cards, heuristic=True),

    # ---- Color & effects --------------------------------------------------
    Rule("SLOP-09", "Lots of color shades and opacities", "Color & effects", "low",
         "Do not build the palette from many tints, shades and alpha variants of the same hues.",
         "Use one brand colour, one neutral, one accent and a small fixed set of opacities.",
         [], check_opacities, heuristic=True),
    Rule("SLOP-16", "Dithering", "Color & effects", "low",
         "Do not use dither, bitmap or stipple textures as decoration.",
         "Use a flat colour; if texture is needed keep it photographic, not stylized dither.",
         [P("raw", r"dither(?:ed|ing|s)?\b|dither[-_]", "high", "dither reference (class, file name or library)"),
          P("css", r"image-?rendering\s*:\s*(?:pixelated|crisp-edges)", "medium", "pixelated image-rendering"),
          P("raw", r"\bhalftone\b|\bbayer(?:-?matrix)?\b|\bstipple\b", "low", "halftone/bayer/stipple reference"),
          P("raw", r"feComponentTransfer[\s\S]{0,300}?type\s*=\s*[\"']discrete[\"']", "medium", "SVG discrete-transfer filter (dither effect)")]),
    Rule("SLOP-21", "Gradient backgrounds", "Color & effects", "medium",
         "Do not fill page or hero backgrounds with gradients.",
         "Use a flat background colour; for depth use photography or a single solid overlay.",
         [P("tw", TW(r"bg-(?:gradient-to-\w+|linear-to-\w+|linear-\[[^\]]+\]|radial[\w\-\[\]\(\),.%]*|conic[\w\-\[\]\(\)]*)"), "medium", "gradient background utility"),
          P("tw", TW(r"bg-clip-text"), "medium", "gradient text (bg-clip-text)"),
          P("css", r"(?:-webkit-)?background-clip\s*:\s*text", "medium", "background-clip: text (gradient text)")],
         check_gradients),
    Rule("SLOP-25", "Cream backgrounds", "Color & effects", "medium",
         "Do not default the page to a cream, ivory, parchment or warm off-white canvas.",
         "Use white or a cool neutral unless warm paper is an explicit documented brand colour.",
         [P("css", r"--[\w-]*(?:cream|ivory|parchment|beige|eggshell)[\w-]*\s*:", "medium", "cream/ivory/parchment colour token"),
          P("tw", TW(r"bg-(?:cream|ivory|parchment|beige|eggshell|linen|warm-white|off-white|paper)[\w\-/]*"), "medium", "cream-named background utility"),
          P("tw", TW(r"bg-(?:amber|orange|yellow)-50(?:/\d+)?"), "medium", "amber/orange/yellow-50 (cream) background"),
          P("tw", TW(r"bg-stone-(?:50|100)(?:/\d+)?"), "low", "warm stone-50/100 background"),
          P("script", r"\b(?:cream|ivory|parchment|beige|eggshell)\b[\"']?\s*:\s*[\"']#", "medium", "cream colour in theme config", kinds=("script",))],
         check_cream),
    Rule("SLOP-29", "Blurry glows behind the hero", "Color & effects", "high",
         "Do not place a blurred coloured glow, aura or orb behind hero text or imagery.",
         "Set type on the photograph or a flat panel; no coloured haze.",
         [P("tw", TW(r"(?:drop-)?shadow-\[0_0_(?:[4-9]\d|\d{3,})px[^\]]*\]"), "medium", "wide arbitrary glow shadow"),
          P("tw", re.compile(r"(?<![\w-])[\w-]*(?:aurora|hero-glow|glow-blob|bg-glow|blur-blob|orb)[\w-]*", re.I), "low", "glow/aurora/orb class name")],
         check_glow),
    Rule("SLOP-30", "Colored left borders", "Color & effects", "high",
         "Do not accent quotes, cards or callouts with a coloured left border.",
         "Use spacing, typography or a quotation mark; if framed, use a full neutral border or none.",
         [P("css", r"border-?(?:left|inline-start)[\"']?\s*:\s*[\"']?\s*(?:[2-9]|\d{2,})(?:\.\d+)?px\s+solid\s*", "medium", "thick solid left border", flt=flt_solid_border),
          P("css", r"border-(?:left|inline-start)-width\s*:\s*(?:[3-9]|\d{2,})px", "low", "thick left border width", flt=flt_css_quote_bar),
          P("tw", TW(r"border-l-(?:[2-9]|\d{2,}|\[\d+px\])"), "medium", "border-l-2+ accent utility", flt=flt_border_width),
          P("tw", TW(r"border-l-(?:[a-z]+-\d{2,3}|primary|accent|brand)(?:/\d+)?"), "high", "coloured left border utility")]),

    # ---- Iconography & decoration -------------------------------------------
    Rule("SLOP-17", "ASCII images", "Iconography & decoration", "medium",
         "Do not draw pictures, logos or heroes with ASCII or box-drawing characters.",
         "Use a real image or SVG, or none; mono text is for code.",
         [P("raw", r"ascii[-_ ]?(?:art|banner|logo|image)|figlet|asciify", "medium", "ASCII art reference"),
          P("raw", r"[\u2500-\u257F]{6,}|[\u2580-\u259F\u2588\u2593\u2592\u2591]{4,}", "medium", "run of box-drawing/block characters")],
         check_ascii),
    Rule("SLOP-24", "Little dots between words (·)", "Iconography & decoration", "medium",
         "Do not join words, meta or labels with a middle dot, bullet or similar separator.",
         "Use a comma, an en dash, a new line or a plain sentence.",
         [P("copy", r"(?<=\S)[ \t\u00a0]+[\u00b7\u2022\u2219\u22c5\u2027][ \t\u00a0]+(?=\S)", "medium", "middle-dot/bullet separator between words", min_count=2),
          P("markup", r"\s(?:&middot;|&bull;|&#183;|&#8226;|&#x[bB]7;|&centerdot;)\s", "medium", "middle-dot entity separator between words", min_count=2),
          P("css", r"content\s*:\s*[\"']\s*(?:[\u00b7\u2022]|\\0*b7|\\2022)\s*[\"']", "medium", "CSS-generated dot separator")]),
    Rule("SLOP-26", "Sparkle icons", "Iconography & decoration", "high",
         "Do not use sparkle, star-burst or magic-wand icons as decoration or as an 'AI' affordance.",
         "Use no icon, or a literal icon for the action (search, add, settings).",
         [P("raw", "[\u2726\u2727\u2728\u22c6\u2b52\u2b51\u2734\u2736\U0001F31F\U0001F4AB]", "high", "sparkle glyph/emoji"),
          P("raw", r"<(?:Sparkles?|SparklesIcon|HiSparkles|IoSparkles|BsStars|PiSparkle\w*|TbSparkles|LuSparkles|RiSparkling\w*|FaMagic|FaWandMagicSparkles|Wand2|WandSparkles)\b", "high", "sparkle icon component", flags=0),
          P("raw", r"import\s*\{[^}]*\b(?:Sparkles?|SparklesIcon|HiSparkles|IoSparkles|BsStars|PiSparkle\w*|TbSparkles|LuSparkles|WandSparkles|Wand2)\b[^}]*\}\s*from", "high", "sparkle icon import", flags=0),
          P("raw", r"lucide-sparkles|sparkles?-icon|icon-sparkles?|i-lucide-sparkles|ph-sparkle|bi-stars|fa-wand-magic-sparkles|fa-magic\b|fa-sparkles|data-lucide=[\"']sparkles|name=[\"']sparkles|sparkles?\.svg", "high", "sparkle icon name/class/file"),
          P("css", r"@keyframes\s+(?:sparkle|twinkle)|\.sparkles?\b[^{;]*\{", "low", "sparkle/twinkle styles")]),
    Rule("SLOP-28", "Pulsing green dots", "Iconography & decoration", "high",
         "Do not show a pulsing or decorative green status dot.",
         "If a status is real use a static label ('Live', 'Online'); if not, omit the dot.",
         [P("css", r"@keyframes\s+(?![\w-]*(?:skel|shimmer|load|spin|placeholder))[\w-]*(?:pulse|ping|beacon|blink)[\w-]*", "low", "pulse/ping keyframes (check whether they animate a status dot)"),
          P("css", r"\.[\w-]*(?:pulse-?dot|dot-?pulse|live-?dot|status-?dot|online-?dot|pulsing)[\w-]*\s*[{,]", "medium", "pulsing/status dot class")],
         check_pulse_dot),
    Rule("SLOP-23", "Arrows on every button", "Iconography & decoration", "medium",
         "Do not add an arrow to every button or call to action.",
         "Use an arrow only on a genuine continue/next control; primary actions are a verb with no arrow.",
         [P("css", r"content\s*:\s*[\"'](?:\u2192|\u2197|\u203a|\u00bb|\\2192|\\2197|\\203a)[\"']", "medium", "CSS-generated arrow on a control")],
         check_arrows),

    # ---- Motion ---------------------------------------------------------------
    Rule("SLOP-35", "Sections fading in on scroll", "Motion", "high",
         "Do not fade, slide or stagger sections into view on scroll.",
         "Render sections visible; keep motion user-triggered (hover/toggle) or one functional animation.",
         [P("raw", r"data-aos|AOS\.init|from\s+[\"']aos[\"']|aos\.css|aos@|whileInView|useInView|ScrollReveal|scrollreveal|new\s+WOW\b|wow\.(?:min\.)?js|"
                   r"\bsr\.reveal|scrollmagic|sal\.js", "high", "scroll-reveal library or prop (AOS, whileInView, ScrollReveal, WOW, ...)", flags=0),
          P("raw", r"animation-timeline\s*:\s*view|scroll-timeline|@vueuse/motion|v-motion|svelte-inview|use:inview|x-intersect|waypoints?\b|ScrollTrigger", "medium", "scroll-driven animation hook"),
          P("css", r"\.(?:reveal|fade-in|fade-up|fade-in-up|animate-on-scroll|scroll-reveal|js-reveal|sr-reveal)\b[^{}]*\{[^{}]*opacity\s*:\s*0", "high", "CSS class hides content until revealed"),
          P("tw", TW(r"animate-(?:fade-in|fade-up|fade-in-up|slide-up)|fade-in-\d+"), "medium", "entrance animation utility"),
          P("tw", re.compile(r"(?<![\w-])(?:reveal|fade-up|fade-in-up|animate-on-scroll|scroll-reveal|js-reveal)(?![\w-])"), "medium", "reveal/fade-up class"),
          P("markup", r"initial=\{\{[^}]*opacity:\s*0", "medium", "motion component starting at opacity 0 (entrance animation)")],
         check_scroll_reveal),

    # ---- Copy -------------------------------------------------------------------
    Rule("SLOP-12", "Verbose, redundant text", "Copy", "low",
         "Do not restate the heading in the paragraph or stack kicker, heading, tagline and body that say the same thing.",
         "One heading, one sentence; move long help or FAQ to its own page.",
         [], check_verbose, heuristic=True, lang_sensitive=True),
    Rule("SLOP-27", "The word \"quiet\"", "Copy", "medium",
         "Do not use \"quiet\" (or vibe synonyms) in UI copy.",
         "Describe the product concretely; if you mean less visual noise, fix the design.",
         [P("copy", r"\bquiet(?:ly|ness|er|est|ude)?\b", "high", "the word 'quiet'"),
          P("copy", r"\b(?:hushed|understated)\b", "low", "vibe word (hushed/understated)"),
          P("markup", r"(?:alt|title|aria-label|placeholder|content)\s*=\s*\"[^\"]*\bquiet\w*\b", "high", "the word 'quiet' in an attribute")]),
    Rule("SLOP-32", "The word \"real\"", "Copy", "medium",
         "Do not use \"real\", \"really\" or \"truly\" as intensifiers or authenticity signals.",
         "Delete the intensifier or name the specific fact.",
         [P("copy", r"\breal(?:ly)?\b", "medium", "the word 'real'/'really'", flt=flt_real),
          P("copy", r"\b(?:truly|genuine(?:ly)?|authentic(?:ally)?)\b", "low", "authenticity filler (truly/genuine/authentic)", flt=flt_copy_en)],
         lang_sensitive=True),
    Rule("SLOP-33", "Made-up stats", "Copy", "medium",
         "Do not publish impressive numbers that are unsourced, rounded for effect or invented.",
         "Use only figures you can source; put the source and as-of date next to the number, or omit it.",
         [P("copy", r"(?<![\w.#$/-])\d{1,3}(?:\.\d+)?\s?[x\u00d7](?![\w])", "medium", "'Nx' multiplier claim without a nearby source", flt=flt_multiplier),
          P("copy", r"(?<![\w.#$/-])\d{2,3}(?:\.\d+)?\s?%", "low", "percentage claim without a nearby source", flt=flt_percent),
          P("copy", r"(?<![\w.#$/-])\d{1,3}(?:,\d{3})*\+(?![\w])", "medium", "'N+' count claim without a nearby source", flt=flt_stat),
          P("copy", r"(?<![\w.#$/-])\d+(?:\.\d+)?[kKM]\+(?![\w])|(?<![\w.#$/-])\d+(?:\.\d+)?[kKM]\s+(?:users|customers|downloads|stars|teams)\b", "medium", "'10k+' style count without a nearby source", flt=flt_stat),
          P("copy", r"(?<![\w/])24\s?/\s?7(?![\w/])", "medium", "24/7 claim without a nearby source", flt=flt_stat),
          P("copy", r"\d[\d,.]*\+?\s+(?:million|billion)\b|\d[\d,]*\+?\s+(?:happy\s+)?(?:customers|users|clients|downloads|companies|businesses|teams|developers|members|brands|creators|countries)\b",
            "medium", "audience-size claim without a nearby source", flt=flt_stat)]),
    Rule("SLOP-34", "Two-word sentences", "Copy", "low",
         "Do not write punchy two-word sentence fragments as body copy.",
         "Write a complete sentence, or drop the line and let the heading stand.",
         [], check_two_word, lang_sensitive=True),
]

RULES_BY_ID = {r.id: r for r in RULES}
assert len(RULES) == 35 and len(RULES_BY_ID) == 35, "rules table must define SLOP-01..SLOP-35 exactly once"
RULES.sort(key=lambda r: r.id)

# --------------------------------------------------------------------------
# File walking and scanning
# --------------------------------------------------------------------------


def is_ignored(rel: str, globs: List[str]) -> bool:
    base = rel.rsplit("/", 1)[-1]
    for g in globs:
        if g.endswith("/") or g.endswith("/**"):
            g2 = g[:-3] if g.endswith("/**") else g.rstrip("/")
            if rel == g2 or rel.startswith(g2 + "/"):
                return True
        if fnmatch.fnmatch(rel, g) or fnmatch.fnmatch(base, g):
            return True
    return False


def iter_files(root: str, globs: List[str]) -> Iterable[Tuple[str, str]]:
    exts = CSS_EXT | MARKUP_EXT | SCRIPT_EXT
    if os.path.isfile(root):
        yield root, os.path.basename(root)
        return
    for dp, dns, fns in os.walk(root):
        dns[:] = sorted(d for d in dns if d not in SKIP_DIRS and not d.startswith("."))
        for fn in sorted(fns):
            ext = os.path.splitext(fn)[1].lower()
            if ext not in exts:
                continue
            low = fn.lower()
            if ".min." in low or low.endswith("-min" + ext) or ".bundle." in low or low.endswith(".d.ts"):
                continue
            full = os.path.join(dp, fn)
            rel = os.path.relpath(full, root).replace(os.sep, "/")
            if is_ignored(rel, globs):
                continue
            yield full, rel


def read_text(path: str) -> Optional[str]:
    try:
        if os.path.getsize(path) > MAX_FILE_BYTES:
            return None
        with open(path, "rb") as fh:
            data = fh.read()
    except OSError:
        return None
    if b"\0" in data[:4096]:
        return None
    try:
        text = data.decode("utf-8")
    except UnicodeDecodeError:
        text = data.decode("latin-1")
    lines = text.split("\n")
    if len(text) > 2000 and (max(len(l) for l in lines) > 5000 or len(text) / max(1, len(lines)) > 600):
        return None   # looks minified
    return text.replace("\r\n", "\n").replace("\r", "\n")


def dedupe(findings: List[Finding]) -> List[Finding]:
    best: Dict[Tuple[str, str, int], Finding] = {}
    for f in findings:
        k = (f.rule, f.file, f.line)
        # a live finding beats a waived one on the same line, then the higher confidence wins
        rank = lambda x: (x.tier != "waived", LEVELS[x.confidence])  # noqa: E731
        if k not in best or rank(f) > rank(best[k]):
            best[k] = f
    return sorted(best.values(), key=lambda f: (f.rule, f.file, f.line))


def set_fingerprints(findings: List[Finding]) -> None:
    """A stable ID per finding: rule, file, the snippet's text and its occurrence number in that file.
    Line numbers are left out, so an edit above a finding does not make it new."""
    seen: Dict[str, int] = {}
    for f in findings:
        key = "%s|%s|%s" % (f.rule, f.file, " ".join(f.snippet.split()))
        seen[key] = seen.get(key, 0) + 1
        f.fingerprint = hashlib.sha1(("%s|%d" % (key, seen[key])).encode("utf-8")).hexdigest()


def load_baseline(path: str) -> set:
    try:
        with open(path, encoding="utf-8") as fh:
            data = json.load(fh)
    except (OSError, ValueError) as exc:
        raise ConfigError("cannot read baseline %s: %s" % (path, exc))
    fps = data.get("fingerprints") if isinstance(data, dict) else None
    if data.get("baseline") != 1 or not isinstance(fps, list) or not all(isinstance(x, str) for x in fps):
        raise ConfigError("%s is not a slop-audit baseline (write one with --write-baseline)" % path)
    return set(fps)


def baseline_doc(res: dict) -> dict:
    """Every finding except info counts, so a legacy project fails only on what is added later."""
    return {"baseline": 1, "tool": "ai-design-slop-audit", "version": res["version"], "path": res["path"],
            "created": today_iso(), "findings": sum(1 for f in res["findings"] if f["tier"] != "info"),
            "fingerprints": sorted({f["fingerprint"] for f in res["findings"] if f["tier"] != "info"})}


def classify(findings: List[Finding], cfg: Config) -> None:
    """Give every finding its tier: waived (config), info (volume heuristics), review (heuristic or
    low confidence) or scored (everything the score and verdict rest on)."""
    for f in findings:
        if f.tier == "waived":
            continue
        why = config_waiver(f, cfg)
        if why:
            f.tier, f.note = "waived", why
            continue
        lvl = cfg.levels.get(f.rule, "")
        if lvl == "info" or (not lvl and f.rule in DEFAULT_INFO):
            f.tier = "info"
        elif lvl == "error":
            f.tier = "scored"
        elif RULES_BY_ID[f.rule].heuristic or f.confidence == "low":
            f.tier = "review"
        else:
            f.tier = "scored"


def group_findings(findings: List[Finding]) -> List[dict]:
    """One entry per (rule, tier, snippet): shared headers and footers are listed once with every place they occur."""
    groups: Dict[Tuple[str, str, str], dict] = {}
    for f in findings:
        key = (f.rule, f.tier, " ".join(f.snippet.split()))
        g = groups.get(key)
        if g is None:
            g = groups[key] = {"rule": f.rule, "tier": f.tier, "confidence": f.confidence, "message": f.message,
                               "snippet": f.snippet, "note": f.note, "locations": []}
        elif LEVELS[f.confidence] > LEVELS[g["confidence"]]:
            g["confidence"], g["message"] = f.confidence, f.message
        g["locations"].append("%s:%d" % (f.file, f.line))
    return sorted(groups.values(), key=lambda g: (g["rule"], -LEVELS[g["confidence"]], -len(g["locations"]), g["locations"][0]))


def audit(path: str, ignore: Optional[List[str]] = None, min_severity: str = "low", min_confidence: str = "low",
          config=None, today: str = "", baseline: Optional[set] = None) -> dict:
    """Scan path and return a result dict (the same data the JSON report holds).

    config: None looks for .slop-audit.json from path upwards, False uses none, a str is a config file,
    a dict is an already parsed config. Raises ConfigError for a config it cannot use.
    baseline: fingerprints of known findings (load_baseline); those are waived, new ones are not."""
    cfg = load_config(config, path, today)
    ignore = ignore or []
    rule_ignore = {x.upper() for x in ignore if re.fullmatch(r"(?i)slop-\d+", x)}
    rule_ignore |= {rid for rid, lvl in cfg.levels.items() if lvl == "off"}
    globs = [x for x in ignore if x.upper() not in rule_ignore]
    active = [r for r in RULES if r.id not in rule_ignore and LEVELS[r.severity] >= LEVELS[min_severity]]
    findings: List[Finding] = []
    by_kind: Dict[str, int] = {}
    skipped: Dict[str, Dict[str, int]] = {}   # rule -> reason -> matches a context filter dropped
    inline: Dict[str, int] = {"no_reason": 0, "waived": 0, "expired": 0}
    inline_expired: List[str] = []
    scanned = 0
    targets = list(iter_files(path, globs))
    # First pass: grid classes from every stylesheet and <style> block, so a card row styled
    # in a separate .css file is still recognised in the markup.
    grid_classes: set = set()
    for full, rel in targets:
        ext = os.path.splitext(full)[1].lower()
        if ext in CSS_EXT or ext in MARKUP_EXT:
            raw = read_text(full)
            if raw is not None:
                grid_classes |= grid_classes_in(Ctx(rel, ext, raw))
    for full, rel in targets:
        raw = read_text(full)
        if raw is None:
            continue
        ext = os.path.splitext(full)[1].lower()
        ctx = Ctx(rel, ext, raw, cfg)
        ctx.grid_classes = grid_classes
        scanned += 1
        by_kind[ext] = by_kind.get(ext, 0) + 1
        for rule in active:
            try:
                run_rule(ctx, rule)
            except Exception as exc:  # a broken heuristic must never abort the scan
                sys.stderr.write("warning: %s failed on %s: %s\n" % (rule.id, rel, exc))
        findings.extend(ctx.findings)
        for (rid, why), n in ctx.skipped.items():
            skipped.setdefault(rid, {})
            skipped[rid][why] = skipped[rid].get(why, 0) + n
        for k, n in ctx.inline.items():
            inline[k] += n
        inline_expired.extend(ctx.inline_expired)
    findings = [f for f in dedupe(findings) if LEVELS[f.confidence] >= LEVELS[min_confidence]]
    classify(findings, cfg)
    set_fingerprints(findings)
    notes = list(cfg.notes)
    notes += ["slop-ignore expired, finding reported again: %s" % x for x in inline_expired]
    if inline["no_reason"]:
        notes.append("%d match(es) dropped by slop-ignore comments without a reason; add reason:\"...\" so they "
                     "show as waived" % inline["no_reason"])
    base_info = None
    if baseline is not None:
        matched = 0
        for f in findings:
            if f.tier in ("scored", "review") and f.fingerprint in baseline:
                f.tier, f.note = "waived", "baseline"
                matched += 1
        stale = len(baseline - {f.fingerprint for f in findings})
        base_info = {"known": len(baseline), "matched": matched, "no_longer_found": stale}
        notes.append("baseline: %d known finding(s) waived%s" % (
            matched, ", %d baseline entr(ies) no longer found (fixed or moved)" % stale if stale else ""))
    groups = group_findings(findings)

    indicators = []
    total_w = sum(SEV_WEIGHT[r.severity] for r in active) or 1
    got = legacy = 0.0
    for r in active:
        fs = [f for f in findings if f.rule == r.id]
        live = [f for f in fs if f.tier != "waived"]
        tiers = {t: sum(1 for f in fs if f.tier == t) for t in ("scored", "review", "info", "waived")}
        top = max((f.confidence for f in live), key=lambda c: LEVELS[c]) if live else None
        top_scored = max((f.confidence for f in live if f.tier == "scored"), key=lambda c: LEVELS[c], default=None)
        if top_scored:
            got += SEV_WEIGHT[r.severity] * CONF_FACTOR[top_scored]
        if top:
            legacy += SEV_WEIGHT[r.severity] * CONF_FACTOR[top]
        status = ("TRIPPED" if tiers["scored"] else "REVIEW" if tiers["review"] else "INFO" if tiers["info"]
                  else "WAIVED" if tiers["waived"] else "clean")
        indicators.append({
            "id": r.id, "name": r.name, "group": r.group, "severity": r.severity,
            "heuristic": r.heuristic, "level": cfg.levels.get(r.id, "info" if r.id in DEFAULT_INFO else "warn"),
            "status": status, "tripped": status in ("TRIPPED", "REVIEW"),
            "findings": len(live), "unique": sum(1 for g in groups if g["rule"] == r.id and g["tier"] != "waived"),
            "files": len({f.file for f in live}), "max_confidence": top, "tiers": tiers,
            "avoid": r.avoid, "do_instead": r.instead,
        })
    n_scored = sum(1 for i in indicators if i["status"] == "TRIPPED")
    n_review = sum(1 for i in indicators if i["status"] == "REVIEW")
    verdict = "FINDINGS" if n_scored else ("INCOMPLETE" if n_review else "CLEAN")
    errors = sorted(i["id"] for i in indicators if i["level"] == "error" and i["tiers"]["scored"])
    return {
        "tool": "slop_audit.py", "version": __version__, "path": path, "config": cfg.path or None,
        "files_scanned": scanned, "files_by_extension": dict(sorted(by_kind.items())),
        "filters": {"min_severity": min_severity, "min_confidence": min_confidence, "ignore": ignore},
        "summary": {
            "verdict": verdict, "score": int(round(100.0 * got / total_w)),
            "legacy_score": int(round(100.0 * legacy / total_w)),
            "indicators_checked": len(active), "indicators_tripped": n_scored + n_review,
            "indicators_scored": n_scored, "indicators_review": n_review, "error_rules": errors,
            "total_findings": sum(i["findings"] for i in indicators),
            "unique_findings": sum(1 for g in groups if g["tier"] != "waived"),
            "by_tier": {t: sum(i["tiers"][t] for i in indicators) for t in ("scored", "review", "info", "waived")},
            "skipped": {k: dict(sorted(v.items())) for k, v in sorted(skipped.items())},
            "inline_waivers": inline,
            "baseline": base_info,
            "notes": notes,
        },
        "indicators": indicators,
        "groups": groups,
        "findings": [f.__dict__ for f in findings],
    }


# --------------------------------------------------------------------------
# Reports
# --------------------------------------------------------------------------

VERDICT_TEXT = {
    "FINDINGS": "slop indicators found",
    "INCOMPLETE": "nothing certain, but review items are open; not a pass until they are checked",
    "CLEAN": "no indicators found",
}


def _where(g: dict, limit: int = 4) -> str:
    locs = g["locations"]
    if len(locs) == 1:
        return "`%s`" % locs[0]
    files = sorted({l.rsplit(":", 1)[0] for l in locs})
    shown = ", ".join("`%s`" % l for l in locs[:limit])
    more = " and %d more" % (len(locs) - limit) if len(locs) > limit else ""
    return "x%d in %d file(s): %s%s" % (len(locs), len(files), shown, more)


def render_md(res: dict, max_per_rule: int = 8) -> str:
    s = res["summary"]
    out: List[str] = []
    out.append("# AI Design Slop Audit\n")
    out.append("- Path: `%s`" % res["path"])
    kinds = ", ".join("%s %d" % (k, v) for k, v in res["files_by_extension"].items()) or "none"
    out.append("- Files scanned: %d (%s)" % (res["files_scanned"], kinds))
    out.append("- Indicators checked: %d | Tool: slop_audit.py v%s" % (s["indicators_checked"], res["version"]))
    out.append("- Config: %s" % ("`%s`" % res["config"] if res.get("config") else "none"))
    out.append("- Filters: min-severity=%s, min-confidence=%s%s\n" % (
        res["filters"]["min_severity"], res["filters"]["min_confidence"],
        ", ignore=" + ", ".join(res["filters"]["ignore"]) if res["filters"]["ignore"] else ""))
    out.append("## Summary\n")
    out.append("**Verdict: %s** (%s) | Slop score: %d/100 (0 = clean)\n" % (s["verdict"], VERDICT_TEXT[s["verdict"]], s["score"]))
    t = s["by_tier"]
    out.append("Indicators: %d scored, %d to review, of %d checked | Findings: %d (%d unique) | "
               "scored %d, review %d, info %d, waived %d\n" % (
                   s["indicators_scored"], s["indicators_review"], s["indicators_checked"], s["total_findings"],
                   s["unique_findings"], t["scored"], t["review"], t["info"], t["waived"]))
    for n in s.get("notes", []):
        out.append("> Note: %s" % n)
    if s.get("notes"):
        out.append("")
    out.append("| ID | Indicator | Group | Severity | Status | Findings | Unique | Files | Top confidence |")
    out.append("| --- | --- | --- | --- | --- | ---: | ---: | ---: | --- |")
    for i in res["indicators"]:
        out.append("| %s | %s%s | %s | %s | %s | %d | %d | %d | %s |" % (
            i["id"], i["name"], " (heuristic)" if i["heuristic"] else "", i["group"], i["severity"],
            i["status"], i["findings"], i["unique"], i["files"], i["max_confidence"] or "-"))
    out.append("\n> Static analysis only. **Scored** findings are specific signatures at medium or high confidence; they set "
               "the score and the verdict. **Review** findings (heuristic indicators or low confidence) are listed for a human "
               "and never scored. **Info** indicators (dividers, palette size, radii) are volume counts, one line each. "
               "**Waived** findings match the project config (`.slop-audit.json`).\n")
    groups = res["groups"]
    for title, tier, intro in (("Findings", "scored", ""), ("Review", "review", "Heuristic or low-confidence: check each one; none of them count toward the score.\n")):
        shown = [i for i in res["indicators"] if i["tiers"][tier]]
        if not shown:
            continue
        out.append("## %s\n" % title)
        if intro:
            out.append(intro)
        for i in shown:
            gs = [g for g in groups if g["rule"] == i["id"] and g["tier"] == tier]
            n = sum(len(g["locations"]) for g in gs)
            out.append("### %s: %s" % (i["id"], i["name"]))
            out.append("%s | %d finding(s), %d unique | top confidence: %s%s\n" % (
                i["severity"].upper(), n, len(gs), max((g["confidence"] for g in gs), key=lambda c: LEVELS[c]),
                " | heuristic" if i["heuristic"] else ""))
            out.append("- **Avoid:** %s" % i["avoid"])
            out.append("- **Do instead:** %s\n" % i["do_instead"])
            for g in gs[:max_per_rule]:
                out.append("- %s [%s] %s\n  `%s`" % (_where(g), g["confidence"], g["message"], g["snippet"].replace("`", "'")))
            if len(gs) > max_per_rule:
                out.append("- ... and %d more (use --format json for the full list)" % (len(gs) - max_per_rule))
            out.append("")
    info = [i for i in res["indicators"] if i["tiers"]["info"]]
    if info:
        out.append("## Info (volume counts, not scored)\n")
        for i in info:
            out.append("- %s %s: %d occurrence(s) in %d file(s). %s" % (i["id"], i["name"], i["tiers"]["info"], i["files"], i["do_instead"]))
        out.append("")
    waived = [g for g in groups if g["tier"] == "waived"]
    if waived:
        out.append("## Waived by the project config\n")
        for g in waived[:max_per_rule * 3]:
            out.append("- %s %s: %s (%s)" % (g["rule"], _where(g, 2), g["message"], g["note"]))
        if len(waived) > max_per_rule * 3:
            out.append("- ... and %d more" % (len(waived) - max_per_rule * 3))
        out.append("")
    if s.get("skipped"):
        out.append("## Skipped by context\n")
        out.append("Matches dropped because of where they sit (not counted above):\n")
        for rid, reasons in s["skipped"].items():
            out.append("- %s: %s" % (rid, ", ".join("%d %s" % (n, why) for why, n in reasons.items())))
        out.append("")
    clean = [i["id"] for i in res["indicators"] if i["status"] == "clean"]
    if clean:
        out.append("## Not tripped\n")
        out.append(", ".join(clean) + "\n")
    out.append("## How to use this report\n")
    out.append("1. Fix the **Findings** first, using each indicator's **Do instead** line.\n"
               "2. Check the **Review** items by hand; they are often right, but code alone cannot prove them.\n"
               "3. For a legitimate exception, add a `slop-ignore SLOP-NN` comment in source, or an entry with a reason "
               "(and an `expires` date) to `.slop-audit.json`; a documented brand colour or font goes under `brand`.\n"
               "4. Full rule text: `references/slop-indicators.md`.")
    return "\n".join(out) + "\n"


def render_compact(res: dict, max_per_rule: int = 8, width: int = 60) -> str:
    """The report for an agent: one line per finding, each rule's advice once. Same findings and order as render_md."""
    s, t = res["summary"], res["summary"]["by_tier"]
    ignored = res["filters"]["ignore"]
    out = ["# Slop audit: %s, score %d/100 (0 = clean)" % (s["verdict"], s["score"]),
           "`%s` | %d files | %d indicators scored, %d to review, of %d | findings: %d scored, %d review, %d info, %d waived"
           " | min-severity=%s, min-confidence=%s%s | config: %s | v%s" % (
               res["path"], res["files_scanned"], s["indicators_scored"], s["indicators_review"], s["indicators_checked"],
               t["scored"], t["review"], t["info"], t["waived"], res["filters"]["min_severity"],
               res["filters"]["min_confidence"], ", ignore=" + ",".join(ignored) if ignored else "",
               res.get("config") or "none", res["version"])]
    out += ["> Note: %s" % n for n in s.get("notes", [])]
    out.append("Rule (severity) -> what to do instead; then one line per finding: place [confidence] what: `code` "
               "(no \"what\" = as on the line above).")
    advised = set()
    for title, tier in (("Findings (scored: fix these)", "scored"), ("Review (not scored: check each by eye)", "review")):
        shown = [i for i in res["indicators"] if i["tiers"][tier]]
        if shown:
            out.append("\n## %s" % title)
        for i in shown:
            gs = [g for g in res["groups"] if g["rule"] == i["id"] and g["tier"] == tier]
            out.append("%s %s (%s)%s" % (i["id"], i["name"], i["severity"],
                                         ", advice above" if i["id"] in advised else " -> " + i["do_instead"]))
            advised.add(i["id"])
            said = None
            for g in gs[:max_per_rule]:
                snippet = " ".join(g["snippet"].replace("`", "'").split())
                if len(snippet) > width:
                    snippet = snippet[:width - 3].rstrip() + "..."
                out.append("- %s [%s]%s `%s`" % (_where(g).replace("`", ""), g["confidence"],
                                                 "" if g["message"] == said else " " + g["message"] + ":", snippet))
                said = g["message"]
            if len(gs) > max_per_rule:
                out.append("- and %d more (--max-per-rule or --format json)" % (len(gs) - max_per_rule))
    info = [i for i in res["indicators"] if i["tiers"]["info"]]
    if info:
        out.append("\n## Info (volume counts, not scored)")
        out += ["%s %s: %d in %d file(s)%s" % (i["id"], i["name"], i["tiers"]["info"], i["files"],
                                               ", advice above" if i["id"] in advised else " -> " + i["do_instead"]) for i in info]
    waived = [g for g in res["groups"] if g["tier"] == "waived"]
    if waived:
        out.append("\n## Waived")
        out += ["- %s %s (%s)" % (g["rule"], _where(g, 2).replace("`", ""), g["note"]) for g in waived[:max_per_rule * 3]]
        if len(waived) > max_per_rule * 3:
            out.append("- and %d more" % (len(waived) - max_per_rule * 3))
    if s.get("skipped"):
        out.append("\nSkipped by context: " + "; ".join(
            "%s %s" % (rid, ", ".join("%d %s" % (n, why) for why, n in reasons.items())) for rid, reasons in s["skipped"].items()))
    return "\n".join(out) + "\n"


def render_json(res: dict) -> str:
    return json.dumps(res, indent=2, ensure_ascii=False) + "\n"


SARIF_RULE_LEVEL = {"high": "error", "medium": "warning", "low": "note"}


def _sarif_uri(scan_path: str, rel: str) -> str:
    """Finding paths are relative to the scanned folder; SARIF wants them relative to the
    working directory (the repository root in CI), so code scanning can place them."""
    base = scan_path if os.path.isdir(scan_path) else os.path.dirname(scan_path)
    full = os.path.abspath(os.path.join(base, rel))
    try:
        out = os.path.relpath(full)
    except ValueError:  # another drive on Windows
        out = full
    if out.startswith(".."):
        out = full
    return out.replace(os.sep, "/")


def render_sarif(res: dict) -> str:
    """SARIF 2.1.0 for GitHub code scanning and other SARIF viewers. Scored findings are errors
    (high-severity rules) or warnings, review findings are notes, waived findings are notes with
    an external suppression; info counts are left out (they are volume counts, not places to fix)."""
    rules, index = [], {}
    for r in RULES:
        index[r.id] = len(rules)
        tags = (["design", "ai-slop", r.group] + (["heuristic"] if r.heuristic else [])
                + (["language-sensitive"] if r.lang_sensitive else []))
        rules.append({
            "id": r.id,
            "name": re.sub(r"[^A-Za-z0-9]+", " ", r.name).title().replace(" ", ""),
            "shortDescription": {"text": r.name},
            "fullDescription": {"text": r.avoid},
            "help": {"text": "Do instead: " + r.instead, "markdown": "**Avoid:** %s\n\n**Do instead:** %s" % (r.avoid, r.instead)},
            "helpUri": "https://github.com/R3app3r/ai-design-slop-audit/blob/main/references/slop-indicators.md",
            "defaultConfiguration": {"level": SARIF_RULE_LEVEL[r.severity]},
            "properties": {"tags": tags, "severity": r.severity},
        })
    results: List[dict] = []
    for f in res["findings"]:
        if f["tier"] == "info":
            continue
        rule = RULES_BY_ID[f["rule"]]
        if f["tier"] == "scored":
            level = "error" if rule.severity == "high" else "warning"
        else:
            level = "note"
        uri = _sarif_uri(res["path"], f["file"])
        fp = f["fingerprint"]
        item = {
            "ruleId": f["rule"],
            "ruleIndex": index[f["rule"]],
            "level": level,
            "message": {"text": "%s: %s" % (rule.name, f["message"])},
            "locations": [{"physicalLocation": {
                "artifactLocation": {"uri": uri},
                "region": {"startLine": max(1, int(f["line"])), "snippet": {"text": f["snippet"]}},
            }}],
            "partialFingerprints": {"slopAudit/v1": fp},
            "properties": {"confidence": f["confidence"], "tier": f["tier"]},
        }
        if f["tier"] == "waived":
            item["suppressions"] = [{"kind": "external", "justification": f["note"] or "waived in %s" % CONFIG_NAME}]
        results.append(item)
    doc = {
        "$schema": "https://json.schemastore.org/sarif-2.1.0.json",
        "version": "2.1.0",
        "runs": [{
            "tool": {"driver": {
                "name": "ai-design-slop-audit",
                "version": __version__,
                "semanticVersion": __version__,
                "informationUri": "https://github.com/R3app3r/ai-design-slop-audit",
                "rules": rules,
            }},
            "results": results,
            "properties": {"verdict": res["summary"]["verdict"], "score": res["summary"]["score"]},
        }],
    }
    return json.dumps(doc, indent=2, ensure_ascii=False) + "\n"


def list_rules() -> str:
    rows = ["%-8s %-8s %-26s %s" % ("ID", "SEVERITY", "GROUP", "NAME")]
    for r in RULES:
        tags = [t for t, on in (("heuristic", r.heuristic), ("language-sensitive", r.lang_sensitive)) if on]
        rows.append("%-8s %-8s %-26s %s%s" % (r.id, r.severity, r.group, r.name, " (%s)" % ", ".join(tags) if tags else ""))
    rows.append("")
    rows.append("language-sensitive: the word lists are English; text in another language is skipped unless "
                "\"lexicon\" in %s gives that language its own list." % CONFIG_NAME)
    return "\n".join(rows) + "\n"


# --------------------------------------------------------------------------
# CLI
# --------------------------------------------------------------------------


def main(argv: Optional[List[str]] = None) -> int:
    # Piped or NUL-redirected output on Windows defaults to cp1252, which cannot encode characters
    # like "→" (NUL even reports itself as a TTY); a real console is already UTF-8.
    enc = (getattr(sys.stdout, "encoding", "") or "").lower().replace("-", "").replace("_", "")
    if enc != "utf8" and hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8")
    ap = argparse.ArgumentParser(
        prog="slop_audit.py",
        description="Audit HTML/CSS/templates for the 35 AI design slop indicators (SLOP-01..SLOP-35).")
    ap.add_argument("path", nargs="?", help="project directory or single file to scan")
    ap.add_argument("--format", choices=("md", "compact", "json", "sarif"), default="md",
                    help="report format: md, compact (one line per finding, about half the length), json, or sarif for "
                         "code scanning (default: md)")
    ap.add_argument("-o", "--output", help="write the report to this file instead of stdout")
    ap.add_argument("--min-severity", choices=("low", "medium", "high"), default="low",
                    help="only run rules at or above this severity (default: low = all)")
    ap.add_argument("--min-confidence", choices=("low", "medium", "high"), default="low",
                    help="only report findings at or above this confidence (default: low = all)")
    ap.add_argument("--ignore", action="append", default=[], metavar="X",
                    help="rule ID (SLOP-12) or path glob (legacy/**, *.test.html); repeatable or comma-separated")
    ap.add_argument("--fail-on", type=int, default=0, metavar="N",
                    help="exit 1 when at least N indicators have scored findings (review and info items never count; "
                         "0 = never fail; default)")
    ap.add_argument("--config", metavar="FILE", help="project config (default: %s in the scanned folder or a parent)" % CONFIG_NAME)
    ap.add_argument("--no-config", action="store_true", help="ignore any %s" % CONFIG_NAME)
    ap.add_argument("--baseline", metavar="FILE",
                    help="waive the findings recorded in this baseline; only new findings count")
    ap.add_argument("--write-baseline", metavar="FILE",
                    help="record every current finding (except info counts) in FILE, then exit 0")
    ap.add_argument("--max-per-rule", type=int, default=8, help="max findings listed per indicator in the md and compact reports (default: 8)")
    ap.add_argument("--list-rules", action="store_true", help="print the rule table and exit")
    ap.add_argument("--version", action="version", version="slop_audit.py %s" % __version__)
    args = ap.parse_args(argv)
    if args.list_rules:
        sys.stdout.write(list_rules())
        return 0
    if not args.path:
        ap.error("path is required")
    if not os.path.exists(args.path):
        sys.stderr.write("error: path not found: %s\n" % args.path)
        return 2
    ignore = [x.strip() for item in args.ignore for x in item.split(",") if x.strip()]
    if args.config and not os.path.isfile(args.config):
        sys.stderr.write("error: config not found: %s\n" % args.config)
        return 2
    if args.baseline and args.write_baseline:
        ap.error("use --baseline or --write-baseline, not both")
    try:
        known = load_baseline(args.baseline) if args.baseline else None
    except ConfigError as exc:
        sys.stderr.write("error: %s\n" % exc)
        return 2
    try:
        res = audit(args.path, ignore, args.min_severity, args.min_confidence,
                    config=False if args.no_config else (args.config or None), baseline=known)
    except ConfigError as exc:
        sys.stderr.write("error: %s: %s\n" % (CONFIG_NAME, exc))
        return 2
    if args.format == "json":
        text = render_json(res)
    elif args.format == "sarif":
        text = render_sarif(res)
    elif args.format == "compact":
        text = render_compact(res, args.max_per_rule)
    else:
        text = render_md(res, args.max_per_rule)
    if args.output:
        with open(args.output, "w", encoding="utf-8") as fh:
            fh.write(text)
    else:
        sys.stdout.write(text)
    if args.write_baseline:
        doc = baseline_doc(res)
        with open(args.write_baseline, "w", encoding="utf-8") as fh:
            fh.write(json.dumps(doc, indent=2) + "\n")
        sys.stderr.write("slop-audit: baseline with %d finding(s) written to %s\n" % (len(doc["fingerprints"]), args.write_baseline))
        return 0
    s = res["summary"]
    if s["error_rules"]:
        sys.stderr.write("slop-audit: rules set to error have findings: %s\n" % ", ".join(s["error_rules"]))
        return 1
    if args.fail_on > 0 and s["indicators_scored"] >= args.fail_on:
        sys.stderr.write("slop-audit: %d indicators with scored findings (>= --fail-on %d)\n" % (s["indicators_scored"], args.fail_on))
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
