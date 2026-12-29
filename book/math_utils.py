"""Shared LaTeX math parsing and conversion utilities for book (Typst), site (KaTeX + HTML), and email."""
from __future__ import annotations

import html
import re
from typing import Dict, List, Tuple

# Greek letters: LaTeX command name -> (Typst symbol, Unicode char)
GREEK_MAP: Dict[str, Tuple[str, str]] = {
    "alpha": ("alpha", "α"),
    "beta": ("beta", "β"),
    "gamma": ("gamma", "γ"),
    "delta": ("delta", "δ"),
    "epsilon": ("epsilon.alt", "ϵ"),
    "varepsilon": ("epsilon", "ε"),
    "zeta": ("zeta", "ζ"),
    "eta": ("eta", "η"),
    "theta": ("theta", "θ"),
    "vartheta": ("theta.alt", "ϑ"),
    "iota": ("iota", "ι"),
    "kappa": ("kappa", "κ"),
    "lambda": ("lambda", "λ"),
    "mu": ("mu", "μ"),
    "nu": ("nu", "ν"),
    "xi": ("xi", "ξ"),
    "pi": ("pi", "π"),
    "rho": ("rho", "ρ"),
    "sigma": ("sigma", "σ"),
    "tau": ("tau", "τ"),
    "upsilon": ("upsilon", "υ"),
    "phi": ("phi.alt", "ϕ"),
    "varphi": ("phi", "φ"),
    "chi": ("chi", "χ"),
    "psi": ("psi", "ψ"),
    "omega": ("omega", "ω"),
    "Gamma": ("Gamma", "Γ"),
    "Delta": ("Delta", "Δ"),
    "Theta": ("Theta", "Θ"),
    "Lambda": ("Lambda", "Λ"),
    "Xi": ("Xi", "Ξ"),
    "Pi": ("Pi", "Π"),
    "Sigma": ("Sigma", "Σ"),
    "Upsilon": ("Upsilon", "Υ"),
    "Phi": ("Phi", "Φ"),
    "Psi": ("Psi", "Ψ"),
    "Omega": ("Omega", "Ω"),
}

# Operators / relations / symbols: LaTeX command name -> (Typst, Unicode)
SYMBOL_MAP: Dict[str, Tuple[str, str]] = {
    "le": ("<=", "≤"),
    "leq": ("<=", "≤"),
    "ge": (">=", "≥"),
    "geq": (">=", "≥"),
    "ne": ("!=", "≠"),
    "neq": ("!=", "≠"),
    "approx": ("approx", "≈"),
    "sim": ("tilde.op", "~"),
    "equiv": ("equiv", "≡"),
    "propto": ("prop", "∝"),
    "times": ("times", "×"),
    "cdot": ("dot.op", "·"),
    "pm": ("plus.minus", "±"),
    "mp": ("minus.plus", "∓"),
    "to": ("->", "→"),
    "rightarrow": ("->", "→"),
    "leftarrow": ("<-", "←"),
    "Rightarrow": ("=>", "⇒"),
    "iff": ("<=>", "⇔"),
    "infty": ("infinity", "∞"),
    "in": ("in", "∈"),
    "notin": ("in.not", "∉"),
    "subset": ("subset", "⊂"),
    "subseteq": ("subset.eq", "⊆"),
    "cup": ("union", "∪"),
    "cap": ("sect", "∩"),
    "forall": ("forall", "∀"),
    "exists": ("exists", "∃"),
    "partial": ("diff", "∂"),
    "nabla": ("nabla", "∇"),
    "sum": ("sum", "∑"),
    "prod": ("product", "∏"),
    "int": ("integral", "∫"),
    "dots": ("dots.h", "…"),
    "ldots": ("dots.h", "…"),
    "cdots": ("dots.c", "⋯"),
    "mid": ("mid(|)", "|"),
    "ast": ("ast.op", "*"),
    "star": ("star.op", "⋆"),
    "ell": ("ell", "ℓ"),
    "mathbb": ("bb", ""),
    "ln": ("ln", "ln"),
    "log": ("log", "log"),
    "exp": ("exp", "exp"),
    "sin": ("sin", "sin"),
    "cos": ("cos", "cos"),
    "tan": ("tan", "tan"),
    "min": ("min", "min"),
    "max": ("max", "max"),
    "arg": ("arg", "arg"),
    "Pr": ("Pr", "Pr"),
    "det": ("det", "det"),
    "lim": ("lim", "lim"),
    "sup": ("sup", "sup"),
    "inf": ("inf", "inf"),
}

# Currency-safe math regex:
# - Display math: $$...$$ (non-empty, not preceded by \)
# - Inline math: $...$ where:
#   * not preceded by \ or $
#   * opening $ not followed by whitespace or $
#   * content has no blank lines (\n\n) and no unescaped $
#   * closing $ not preceded by whitespace or \
#   * closing $ not immediately followed by a digit (\d) or $
MATH_SPAN_RE = re.compile(
    r"(?<!\\)\$\$(.+?)(?<!\\)\$\$"
    r"|"
    r"(?<![\\$])\$(?!\s|\$)([^\n$]+?(?<!\s)(?<!\\))\$(?![\d$])",
    re.DOTALL,
)

_GREEK_BARE_RE = re.compile(
    r"(?<![\\A-Za-z])(" + "|".join(sorted(GREEK_MAP.keys(), key=len, reverse=True)) + r")(?![A-Za-z])"
)
_MULTI_SUB_RE = re.compile(r"_([A-Za-z]{2,})(?![A-Za-z0-9_{])")
_TRAILING_STAR_RE = re.compile(r"([A-Za-z0-9}])\*(?!\w)")


def has_math(text: str) -> bool:
    """Return True if text contains at least one inline or display LaTeX math span."""
    return bool(text and MATH_SPAN_RE.search(text))


def split_math_tokens(text: str) -> List[Dict[str, str]]:
    """Split text into raw 'text', 'math', and 'display_math' tokens."""
    if not text:
        return []
    out: List[Dict[str, str]] = []
    pos = 0
    for m in MATH_SPAN_RE.finditer(text):
        if m.start() > pos:
            out.append({"type": "text", "text": text[pos:m.start()]})
        if m.group(1) is not None:
            tex = m.group(1).strip()
            if tex:
                out.append({"type": "display_math", "tex": tex})
            else:
                out.append({"type": "text", "text": m.group(0)})
        else:
            tex = m.group(2).strip()
            if tex:
                out.append({"type": "math", "tex": tex})
            else:
                out.append({"type": "text", "text": m.group(0)})
        pos = m.end()
    if pos < len(text):
        out.append({"type": "text", "text": text[pos:]})
    return out


def normalize_symbol_to_latex(symbol: str) -> str:
    """Normalize a parameter symbol (bare ASCII like 'alpha', 'q_eff', 'M*' or LaTeX) into clean LaTeX."""
    s = str(symbol or "").strip()
    if not s:
        return ""
    # Strip optional outer $...$
    if len(s) >= 2 and s.startswith("$") and s.endswith("$"):
        s = s[1:-1].strip()
    # If already contains LaTeX commands or braces, only clean obvious bare subscripts
    if "\\" not in s and "{" not in s:
        # Convert multi-letter subscripts like q_eff -> q_{\text{eff}} before Greek substitution
        s = _MULTI_SUB_RE.sub(r"_{\\text{\1}}", s)
        # Convert trailing * like M* -> M^*
        s = _TRAILING_STAR_RE.sub(r"\1^*", s)
        # Convert bare Greek names outside \text{...}
        parts = re.split(r"(\\text\{[^}]*\})", s)
        for idx in range(0, len(parts), 2):
            parts[idx] = _GREEK_BARE_RE.sub(r"\\\1", parts[idx])
        s = "".join(parts)
    return s


# ---------------------------------------------------------------------------
# Recursive brace-aware LaTeX -> Typst math converter
# ---------------------------------------------------------------------------

def _read_brace_group(s: str, i: int) -> Tuple[str, int]:
    """Read a {...} group starting at index i (where s[i] == '{'). Returns (inner, next_index)."""
    if i >= len(s) or s[i] != "{":
        return "", i
    depth = 0
    start = i + 1
    j = i
    while j < len(s):
        ch = s[j]
        if ch == "\\" and j + 1 < len(s):
            j += 2
            continue
        if ch == "{":
            depth += 1
        elif ch == "}":
            depth -= 1
            if depth == 0:
                return s[start:j], j + 1
        j += 1
    return s[start:], len(s)


def _read_latex_arg(s: str, i: int) -> Tuple[str, int]:
    """Read one LaTeX argument (a {...} group, a \\cmd, or a single char)."""
    while i < len(s) and s[i].isspace():
        i += 1
    if i >= len(s):
        return "", i
    if s[i] == "{":
        return _read_brace_group(s, i)
    if s[i] == "\\":
        j = i + 1
        if j < len(s) and s[j].isalpha():
            while j < len(s) and s[j].isalpha():
                j += 1
        elif j < len(s):
            j += 1
        return s[i:j], j
    return s[i], i + 1


def _typst_escape_str(txt: str) -> str:
    return txt.replace("\\", "\\\\").replace('"', '\\"')


def _needs_typst_parens(expr: str) -> bool:
    """Return True if a converted Typst sub/superscript expression needs (...) grouping."""
    e = expr.strip()
    if not e:
        return False
    # Single char, single quoted string "...", or single identifier/number
    if len(e) == 1:
        return False
    if e.startswith('"') and e.endswith('"') and e.count('"') == 2:
        return False
    if re.fullmatch(r"[A-Za-z0-9]+", e):
        return False
    if e.startswith("(") and e.endswith(")"):
        # Check balanced outer parens
        depth = 0
        for idx, ch in enumerate(e):
            if ch == "(":
                depth += 1
            elif ch == ")":
                depth -= 1
                if depth == 0 and idx < len(e) - 1:
                    return True
        if depth == 0:
            return False
    return True


def _typst_wrap_script(inner_latex: str) -> str:
    """Convert a subscript/superscript argument to Typst."""
    inner_latex = inner_latex.strip()
    # Special case: \text{...} or \mathrm{...} alone
    m_txt = re.fullmatch(r"\\(?:text|mathrm|textrm)\{([^{}]*)\}", inner_latex)
    if m_txt:
        return f'"{_typst_escape_str(m_txt.group(1))}"'
    # Special case: bare asterisk for M^*
    if inner_latex in {"*", r"\ast", r"\star"}:
        return "*"
    conv = latex_to_typst(inner_latex).strip()
    if not conv:
        return '""'
    if _needs_typst_parens(conv):
        return f"({conv})"
    return conv


def latex_to_typst(tex: str) -> str:
    """Convert a LaTeX math expression into valid Typst math mode syntax."""
    s = str(tex or "").strip()
    if not s:
        return ""
    out: List[str] = []
    i = 0
    n = len(s)
    while i < n:
        ch = s[i]
        if ch == "\\":
            if i + 1 >= n:
                break
            nxt = s[i + 1]
            # Spacing & escaped single-char commands
            if nxt == ",":
                out.append(" thin ")
                i += 2
                continue
            if nxt in {";", ":"}:
                out.append(" med ")
                i += 2
                continue
            if nxt == "!":
                i += 2
                continue
            if nxt == " ":
                out.append(" space ")
                i += 2
                continue
            if nxt == "%":
                out.append("%")
                i += 2
                continue
            if nxt in {"{", "}", "[", "]", "|", "_", "$", "#"}:
                out.append(f"\\{nxt}" if nxt in {"{", "}", "$", "#"} else nxt)
                i += 2
                continue
            # Named command
            j = i + 1
            while j < n and s[j].isalpha():
                j += 1
            cmd = s[i + 1:j]
            i = j

            if cmd in {"left", "right", "big", "Big", "bigg", "Bigg"}:
                # Consume following delimiter if present (e.g., \left( or \left.)
                while i < n and s[i].isspace():
                    i += 1
                if i < n:
                    if s[i] == ".":
                        i += 1
                    elif s[i] == "\\" and i + 1 < n and s[i + 1] in {"{", "}", "|"}:
                        out.append(f"\\{s[i + 1]}" if s[i + 1] in {"{", "}"} else "|")
                        i += 2
                    else:
                        out.append(s[i])
                        i += 1
                continue

            if cmd in {"frac", "dfrac", "tfrac"}:
                num_raw, i = _read_latex_arg(s, i)
                den_raw, i = _read_latex_arg(s, i)
                num_t = latex_to_typst(num_raw).strip()
                den_t = latex_to_typst(den_raw).strip()
                out.append(f"({num_t})/({den_t})")
                continue

            if cmd == "sqrt":
                # Optional [n] root
                while i < n and s[i].isspace():
                    i += 1
                root_n = ""
                if i < n and s[i] == "[":
                    end_b = s.find("]", i + 1)
                    if end_b != -1:
                        root_n = latex_to_typst(s[i + 1:end_b]).strip()
                        i = end_b + 1
                arg_raw, i = _read_latex_arg(s, i)
                arg_t = latex_to_typst(arg_raw).strip()
                if root_n:
                    out.append(f"root({root_n}, {arg_t})")
                else:
                    out.append(f"sqrt({arg_t})")
                continue

            if cmd in {"text", "textrm", "mathrm", "mathbf", "textbf"}:
                arg_raw, i = _read_latex_arg(s, i)
                if cmd in {"mathbf", "textbf"}:
                    out.append(f'bold("{_typst_escape_str(arg_raw)}")')
                else:
                    out.append(f'"{_typst_escape_str(arg_raw)}"')
                continue

            if cmd == "operatorname":
                arg_raw, i = _read_latex_arg(s, i)
                out.append(f'op("{_typst_escape_str(arg_raw)}")')
                continue

            if cmd in {"hat", "bar", "tilde", "vec", "dot", "overline", "underline"}:
                arg_raw, i = _read_latex_arg(s, i)
                arg_t = latex_to_typst(arg_raw).strip()
                typ_fn = {"overline": "macron", "bar": "macron", "vec": "arrow"}.get(cmd, cmd)
                out.append(f"{typ_fn}({arg_t})")
                continue

            if cmd in {"quad", "qquad"}:
                out.append(" quad " if cmd == "quad" else " wide ")
                continue

            if cmd in GREEK_MAP:
                out.append(f" {GREEK_MAP[cmd][0]} ")
                continue

            if cmd in SYMBOL_MAP:
                out.append(f" {SYMBOL_MAP[cmd][0]} ")
                continue

            # Unknown command: pass through as upright text or identifier
            out.append(f'"{_typst_escape_str(cmd)}"')
            continue

        if ch in {"_", "^"}:
            i += 1
            arg_raw, i = _read_latex_arg(s, i)
            # Attach directly to previous token (strip trailing whitespace in out)
            if out and out[-1].endswith(" "):
                out[-1] = out[-1].rstrip(" ")
            out.append(f"{ch}{_typst_wrap_script(arg_raw)}")
            continue

        if ch == "{":
            inner, i = _read_brace_group(s, i)
            out.append(latex_to_typst(inner))
            continue

        if ch == "}":
            i += 1
            continue

        if ch == "/":
            # Preserve literal inline slash (e.g. L / C_fp); \frac{a}{b} produces stacked fractions
            out.append("\\/")
            i += 1
            continue

        if ch == "%":
            out.append("%")
            i += 1
            continue

        # In Typst math, a bare multi-letter Latin word like "LogUniform" would be parsed as a symbol lookup
        # unless quoted or an operator; single letters are math variables.
        if ch.isalpha():
            j = i
            while j < n and s[j].isalpha():
                j += 1
            word = s[i:j]
            i = j
            if len(word) == 1:
                out.append(word)
            elif word in {"ln", "log", "exp", "sin", "cos", "tan", "min", "max", "Pr", "lim", "det", "sup", "inf"}:
                out.append(f" {word} ")
            elif word in GREEK_MAP:
                out.append(f" {GREEK_MAP[word][0]} ")
            else:
                out.append(f'"{_typst_escape_str(word)}"')
            continue

        out.append(ch)
        i += 1

    res = "".join(out)
    # Collapse excessive spaces while preserving syntax
    res = re.sub(r" {2,}", " ", res)
    res = re.sub(r" ([)\],;])", r"\1", res).strip()
    return res


# ---------------------------------------------------------------------------
# Clean HTML & Unicode fallbacks (for RSS, Resend email, and no-JS web)
# ---------------------------------------------------------------------------

def _is_simple_atom(expr: str) -> bool:
    """Return True if an HTML or text expression doesn't need extra parens in a/b."""
    plain = re.sub(r"<[^>]+>", "", expr).strip()
    return bool(re.fullmatch(r"[A-Za-z0-9α-ωΑ-Ω_.*]+", plain))


def latex_to_html_fallback(tex: str) -> str:
    """Render LaTeX math into clean, readable typographic HTML (for RSS, email, and no-JS fallback)."""
    s = str(tex or "").strip()
    if not s:
        return ""
    out: List[str] = []
    i = 0
    n = len(s)
    while i < n:
        ch = s[i]
        if ch == "\\":
            if i + 1 >= n:
                break
            nxt = s[i + 1]
            if nxt in {",", ";", ":", " "}:
                out.append("&thinsp;" if nxt == "," else " ")
                i += 2
                continue
            if nxt == "!":
                i += 2
                continue
            if nxt in {"%", "{", "}", "[", "]", "|", "_", "$", "#"}:
                out.append(html.escape(nxt))
                i += 2
                continue
            j = i + 1
            while j < n and s[j].isalpha():
                j += 1
            cmd = s[i + 1:j]
            i = j

            if cmd in {"left", "right", "big", "Big", "bigg", "Bigg"}:
                while i < n and s[i].isspace():
                    i += 1
                if i < n:
                    if s[i] == ".":
                        i += 1
                    elif s[i] == "\\" and i + 1 < n:
                        out.append(html.escape(s[i + 1]))
                        i += 2
                    else:
                        out.append(html.escape(s[i]))
                        i += 1
                continue

            if cmd in {"frac", "dfrac", "tfrac"}:
                num_raw, i = _read_latex_arg(s, i)
                den_raw, i = _read_latex_arg(s, i)
                num_h = latex_to_html_fallback(num_raw).strip()
                den_h = latex_to_html_fallback(den_raw).strip()
                n_disp = num_h if _is_simple_atom(num_h) else f"({num_h})"
                d_disp = den_h if _is_simple_atom(den_h) else f"({den_h})"
                out.append(f"{n_disp} / {d_disp}")
                continue

            if cmd == "sqrt":
                arg_raw, i = _read_latex_arg(s, i)
                arg_h = latex_to_html_fallback(arg_raw).strip()
                out.append(f"√({arg_h})")
                continue

            if cmd in {"text", "textrm", "mathrm", "operatorname"}:
                arg_raw, i = _read_latex_arg(s, i)
                out.append(html.escape(arg_raw))
                continue

            if cmd in {"mathbf", "textbf"}:
                arg_raw, i = _read_latex_arg(s, i)
                out.append(f"<strong>{html.escape(arg_raw)}</strong>")
                continue

            if cmd in {"quad", "qquad"}:
                out.append(" &nbsp; ")
                continue

            if cmd in GREEK_MAP:
                out.append(GREEK_MAP[cmd][1])
                continue

            if cmd in SYMBOL_MAP:
                sym = SYMBOL_MAP[cmd][1]
                if sym in {"≤", "≥", "≠", "≈", "≡", "∝", "×", "±", "∓", "→", "←", "⇒", "⇔", "∈", "∉"}:
                    out.append(f" {sym} ")
                else:
                    out.append(sym)
                continue

            out.append(html.escape(cmd))
            continue

        if ch in {"_", "^"}:
            tag = "sub" if ch == "_" else "sup"
            i += 1
            arg_raw, i = _read_latex_arg(s, i)
            arg_h = latex_to_html_fallback(arg_raw).strip()
            out.append(f"<{tag}>{arg_h}</{tag}>")
            continue

        if ch == "{":
            inner, i = _read_brace_group(s, i)
            out.append(latex_to_html_fallback(inner))
            continue

        if ch == "}":
            i += 1
            continue

        if ch.isalpha():
            j = i
            while j < n and s[j].isalpha():
                j += 1
            word = s[i:j]
            i = j
            if len(word) == 1:
                out.append(f"<i>{html.escape(word)}</i>")
            elif word in GREEK_MAP:
                out.append(GREEK_MAP[word][1])
            else:
                out.append(html.escape(word))
            continue

        if ch == "-":
            # Use proper mathematical minus sign between terms
            out.append("−")
            i += 1
            continue

        out.append(html.escape(ch))
        i += 1

    res = "".join(out)
    res = re.sub(r" {2,}", " ", res).strip()
    return res


def latex_to_unicode(tex: str) -> str:
    """Render LaTeX math into clean plain-text Unicode (for plain-text emails)."""
    h = latex_to_html_fallback(tex)
    # Strip italic/strong wrappers first so <sub><i>e</i></sub> becomes <sub>e</sub>
    h = re.sub(r"</?(?:i|strong|em)>", "", h)
    # Convert <sub>foo</sub> -> _foo and <sup>*</sup> -> *
    h = re.sub(r"<sub>([^<]+)</sub>", r"_\1", h)
    h = re.sub(r"<sup>\*</sup>", "*", h)
    h = re.sub(r"<sup>([^<]+)</sup>", r"^\1", h)
    h = re.sub(r"<[^>]+>", "", h)
    h = h.replace("&thinsp;", " ")
    h = re.sub(r" {2,}", " ", h)
    return html.unescape(h).strip()
