#!/usr/bin/env python3
"""Deterministic, zero-dependency publication SVG chart renderer for Sunday Studies.

Generates crisp, bit-for-bit reproducible vector charts in two themes:
- `print`: True B&W grayscale in Libertinus Serif for the 6x9 Typst paperback
- `web`: Theme-adaptive SVG with CSS variables for light & dark mode on the Hugo site

Supported chart_spec types:
1. threshold_curve      — 1-3 curves with reference thresholds and callout annotations
2. density_comparison   — 1-2 overlaid density/posterior distributions with median lines
3. sensitivity_tornado  — Horizontal tornado bars around a baseline outcome
4. survival_curve       — 1-3 step/smooth survival or cumulative-failure trajectories
5. fan_chart            — Median trajectory with shaded p10-p90 and p25-p75 bands
"""
from __future__ import annotations

import html
import math
import re
from typing import Any, Dict, List, Optional, Sequence, Tuple

WIDTH = 540
HEIGHT = 344

# Plot area horizontal bounds inside viewBox="0 0 540 H"
PLOT_LEFT = 68.0
PLOT_RIGHT = 520.0
PLOT_TOP = 58.0
PLOT_BOTTOM = 278.0
PLOT_W = PLOT_RIGHT - PLOT_LEFT
PLOT_H = PLOT_BOTTOM - PLOT_TOP


def _theme_tokens(theme: str) -> Dict[str, str]:
    if theme == "web":
        return {
            "bg": "transparent",
            "halo": "var(--chart-bg)",
            "ink": "var(--chart-ink)",
            "muted": "var(--chart-muted)",
            "faint": "var(--chart-faint)",
            "grid": "var(--chart-grid)",
            "axis": "var(--chart-axis)",
            "s0": "var(--chart-s0)",
            "s1": "var(--chart-s1)",
            "s2": "var(--chart-s2)",
            "fill0": "var(--chart-fill0)",
            "fill1": "var(--chart-fill1)",
            "band_outer": "var(--chart-band-outer)",
            "band_inner": "var(--chart-band-inner)",
            "font_serif": "Georgia, 'Iowan Old Style', 'Times New Roman', serif",
            "font_sans": "-apple-system, BlinkMacSystemFont, 'Segoe UI', sans-serif",
        }
    return {
        "bg": "#ffffff",
        "halo": "#ffffff",
        "ink": "#111111",
        "muted": "#555555",
        "faint": "#777777",
        "grid": "#dddddd",
        "axis": "#333333",
        "s0": "#111111",
        "s1": "#666666",
        "s2": "#999999",
        "fill0": "rgba(17,17,17,0.14)",
        "fill1": "rgba(102,102,102,0.12)",
        "band_outer": "#e9e9e9",
        "band_inner": "#cfcfcf",
        "font_serif": "'Libertinus Serif', Georgia, serif",
        "font_sans": "'Libertinus Serif', Georgia, serif",
    }


def _web_style_block() -> str:
    return (
        "<style>"
        ":root{"
        "--chart-bg:#fbfaf7;"
        "--chart-ink:#1c1c1a;--chart-muted:#5d5a52;--chart-faint:#7d796f;"
        "--chart-grid:#e4e1d8;--chart-axis:#6b6860;"
        "--chart-s0:#7a4b2a;--chart-s1:#2c4a52;--chart-s2:#6b6860;"
        "--chart-fill0:rgba(122,75,42,0.16);--chart-fill1:rgba(44,74,82,0.14);"
        "--chart-band-outer:rgba(122,75,42,0.11);--chart-band-inner:rgba(122,75,42,0.24);"
        "}"
        "@media (prefers-color-scheme:dark){:root{"
        "--chart-bg:#161614;"
        "--chart-ink:#e8e6df;--chart-muted:#a39f95;--chart-faint:#858178;"
        "--chart-grid:#2f2d28;--chart-axis:#8f8b81;"
        "--chart-s0:#d49b6a;--chart-s1:#7ea8b4;--chart-s2:#a39f95;"
        "--chart-fill0:rgba(212,155,106,0.20);--chart-fill1:rgba(126,168,180,0.18);"
        "--chart-band-outer:rgba(212,155,106,0.13);--chart-band-inner:rgba(212,155,106,0.28);"
        "}}"
        "</style>"
    )


def _esc(val: Any) -> str:
    return html.escape(str(val), quote=True)


_SVG_GREEK = {
    "alpha": "α", "beta": "β", "gamma": "γ", "delta": "δ", "epsilon": "ε",
    "zeta": "ζ", "eta": "η", "theta": "θ", "kappa": "κ", "lambda": "λ",
    "mu": "μ", "nu": "ν", "xi": "ξ", "pi": "π", "rho": "ρ", "sigma": "σ",
    "tau": "τ", "phi": "φ", "chi": "χ", "psi": "ψ", "omega": "ω",
    "Delta": "Δ", "Sigma": "Σ", "Omega": "Ω",
}

_SVG_MATH_TOKEN_RE = re.compile(
    r"(?<!\\)\$([^\n$]+?)\$"
    r"|(?<![A-Za-z0-9_])([A-Za-z])_([A-Za-z0-9]+)\b"
    r"|(?<![A-Za-z0-9_])([A-Z])\*(?![A-Za-z0-9_])"
    r"|(?<![A-Za-z0-9_\\])(" + "|".join(sorted(_SVG_GREEK.keys(), key=len, reverse=True)) + r")(?![A-Za-z0-9_])"
    r"|(<=|>=|!=)"
    r"|(\d+(?:,\d+)*(?:\.\d+)?)x\b"
)


def _svg_sub(txt: str) -> str:
    return f'<tspan font-size="72%" dy="2.2">{html.escape(txt)}</tspan><tspan dy="-2.2">&#8203;</tspan>'


def _svg_sup(txt: str) -> str:
    return f'<tspan font-size="72%" dy="-2.6">{html.escape(txt)}</tspan><tspan dy="2.6">&#8203;</tspan>'


def _latex_inline_to_svg(tex: str) -> str:
    """Convert a simple LaTeX math span to SVG <tspan> markup."""
    s = tex.strip()
    s = re.sub(r"\\(?:text|mathrm|textrm)\{([^{}]*)\}", r"\1", s)
    s = s.replace(r"\le", "≤").replace(r"\leq", "≤")
    s = s.replace(r"\ge", "≥").replace(r"\geq", "≥")
    s = s.replace(r"\ne", "≠").replace(r"\neq", "≠")
    s = s.replace(r"\approx", "≈").replace(r"\times", "×").replace(r"\cdot", "·")
    s = s.replace(r"\,", " ").replace(r"\;", " ").replace(r"\%", "%")
    for name, ch in _SVG_GREEK.items():
        s = re.sub(rf"\\{name}\b", ch, s)
    # Convert braced and simple sub/superscripts
    parts: List[str] = []
    pos = 0
    for m in re.finditer(r"([A-Za-z])_(?:\{([^{}]+)\}|([A-Za-z0-9]+))|([A-Za-z])\^(?:\{([^{}]+)\}|([A-Za-z0-9*]+))", s):
        if m.start() > pos:
            parts.append(html.escape(s[pos:m.start()]))
        if m.group(1):
            sub = m.group(2) if m.group(2) is not None else m.group(3)
            parts.append(f'<tspan font-style="italic">{html.escape(m.group(1))}</tspan>{_svg_sub(sub)}')
        else:
            sup = m.group(5) if m.group(5) is not None else m.group(6)
            parts.append(f'<tspan font-style="italic">{html.escape(m.group(4))}</tspan>{_svg_sup(sup)}')
        pos = m.end()
    if pos < len(s):
        parts.append(html.escape(s[pos:]))
    return "".join(parts)


def _esc_math(val: Any) -> str:
    """Escape text for SVG while formatting LaTeX ($...$) and bare math tokens (q_0, L/C_fp, <=, alpha) cleanly."""
    s = str(val)
    if not s:
        return ""
    parts: List[str] = []
    pos = 0
    for m in _SVG_MATH_TOKEN_RE.finditer(s):
        if m.start() > pos:
            parts.append(html.escape(s[pos:m.start()]))
        if m.group(1) is not None:
            parts.append(_latex_inline_to_svg(m.group(1)))
        elif m.group(2) is not None:
            var, sub = m.group(2), m.group(3)
            parts.append(f'<tspan font-style="italic">{html.escape(var)}</tspan>{_svg_sub(sub)}')
        elif m.group(4) is not None:
            parts.append(f'<tspan font-style="italic">{html.escape(m.group(4))}</tspan>{_svg_sup("*")}')
        elif m.group(5) is not None:
            parts.append(_SVG_GREEK[m.group(5)])
        elif m.group(6) is not None:
            parts.append({"<=": "≤", ">=": "≥", "!=": "≠"}[m.group(6)])
        elif m.group(7) is not None:
            parts.append(f"{html.escape(m.group(7))}×")
        pos = m.end()
    if pos < len(s):
        parts.append(html.escape(s[pos:]))
    return "".join(parts)


def _point_to_seg_dist(px: float, py: float, x1: float, y1: float, x2: float, y2: float) -> float:
    dx, dy = x2 - x1, y2 - y1
    l2 = dx * dx + dy * dy
    if l2 <= 1e-9:
        return math.hypot(px - x1, py - y1)
    t = max(0.0, min(1.0, ((px - x1) * dx + (py - y1) * dy) / l2))
    return math.hypot(px - (x1 + t * dx), py - (y1 + t * dy))


def _min_dist_to_polylines(px: float, py: float, polylines: List[List[Tuple[float, float]]]) -> float:
    best = float("inf")
    for poly in polylines:
        for i in range(len(poly) - 1):
            d = _point_to_seg_dist(px, py, poly[i][0], poly[i][1], poly[i + 1][0], poly[i + 1][1])
            if d < best:
                best = d
    return best


def _nice_ticks(vmin: float, vmax: float, count: int = 5) -> List[float]:
    if not (math.isfinite(vmin) and math.isfinite(vmax)):
        return [0.0, 1.0]
    if abs(vmax - vmin) < 1e-12:
        pad = abs(vmin) * 0.1 if vmin != 0 else 1.0
        vmin -= pad
        vmax += pad
    span = vmax - vmin
    raw_step = span / max(1, count - 1)
    mag = 10.0 ** math.floor(math.log10(raw_step))
    norm = raw_step / mag
    if norm <= 1.5:
        step = 1.0 * mag
    elif norm <= 3.0:
        step = 2.0 * mag
    elif norm <= 7.0:
        step = 5.0 * mag
    else:
        step = 10.0 * mag
    start = math.floor(vmin / step) * step
    ticks: List[float] = []
    cur = start
    guard = 0
    while cur <= vmax + step * 0.5001 and guard < 20:
        if cur >= vmin - step * 0.001:
            ticks.append(0.0 if abs(cur) < 1e-12 else round(cur, 10))
        cur += step
        guard += 1
    return ticks or [vmin, vmax]


def _log_ticks(vmin: float, vmax: float) -> List[float]:
    if not (vmin > 0 and vmax > vmin):
        return _nice_ticks(vmin, vmax, 5)
    lo_p = math.ceil(math.log10(vmin) - 1e-9)
    hi_p = math.floor(math.log10(vmax) + 1e-9)
    ticks = [10.0 ** p for p in range(lo_p, hi_p + 1)]
    if len(ticks) < 3:
        ticks = [vmin, math.sqrt(vmin * vmax), vmax]
    return ticks


def _fmt_num(val: float, fmt: str = "") -> str:
    if fmt == "pct":
        pct = val * 100.0 if abs(val) <= 1.0001 else val
        if 0 < abs(pct) < 0.1:
            return f"{pct:.2f}%"
        return f"{pct:.0f}%" if abs(pct - round(pct)) < 0.05 else f"{pct:.1f}%"
    if fmt == "pct_raw":
        return f"{val:.0f}%" if abs(val - round(val)) < 0.05 else f"{val:.1f}%"
    if fmt == "usd":
        if abs(val) >= 1_000_000:
            return f"${val / 1_000_000:.1f}M"
        if abs(val) >= 1_000:
            return f"${val / 1_000:.1f}k"
        return f"${val:.0f}"
    if fmt == "ratio":
        if abs(val) >= 1_000:
            return f"{val:,.0f}×"
        return f"{val:.0f}×" if abs(val - round(val)) < 0.05 else f"{val:.1f}×"
    if abs(val) >= 10_000:
        return f"{val:,.0f}"
    if abs(val) >= 100:
        return f"{val:.0f}"
    if abs(val - round(val)) < 1e-6:
        return f"{int(round(val))}"
    if abs(val) >= 1:
        return f"{val:.2g}" if abs(val * 10 - round(val * 10)) < 1e-6 else f"{val:.1f}"
    return f"{val:.2f}"


def _truncate(text: str, max_chars: int) -> str:
    s = str(text or "").strip()
    if len(s) <= max_chars:
        return s
    return s[: max_chars - 1].rstrip() + "…"


def _wrap_lines(text: str, max_chars: int, max_lines: int = 2) -> List[str]:
    """Deterministically word-wrap text onto at most max_lines lines."""
    s = " ".join(str(text or "").split())
    if not s:
        return []
    if len(s) <= max_chars or max_lines <= 1:
        return [_truncate(s, max_chars)]
    words = s.split(" ")
    lines: List[str] = []
    cur = ""
    for i, w in enumerate(words):
        cand = f"{cur} {w}".strip() if cur else w
        if len(cand) <= max_chars:
            cur = cand
        else:
            if cur:
                lines.append(cur)
                if len(lines) == max_lines - 1:
                    rest = " ".join(words[i:])
                    lines.append(_truncate(rest, max_chars))
                    return lines
                cur = w
            else:
                lines.append(_truncate(w, max_chars))
                if len(lines) == max_lines:
                    return lines
                cur = ""
    if cur:
        lines.append(_truncate(cur, max_chars))
    return lines[:max_lines]


def _line_styles(theme: str) -> List[Tuple[str, str]]:
    tok = _theme_tokens(theme)
    return [
        (tok["s0"], ""),
        (tok["s1"], "5,3"),
        (tok["s2"], "2,2.5"),
    ]


def _label_pill(
    x: float, y: float, text: str, anchor: str, font_size: float, tok: Dict[str, str]
) -> str:
    """SVG 1.1-safe opaque background pill behind an in-plot text label."""
    w = max(14.0, len(text) * font_size * 0.49) + 6.0
    h = font_size * 1.24 + 2.0
    if anchor == "end":
        rx = x - w + 3.0
    elif anchor == "middle":
        rx = x - w / 2.0
    else:
        rx = x - 3.0
    ry = y - font_size * 0.90 - 1.0
    return (
        f'<rect x="{rx:.1f}" y="{ry:.1f}" width="{w:.1f}" height="{h:.1f}" '
        f'rx="2" fill="{tok["halo"]}" opacity="0.92"/>'
    )


class _LabelPlacer:
    """Deterministic 2D bounding-box collision resolver for in-plot SVG labels."""

    def __init__(
        self,
        left: float,
        right: float,
        top: float,
        bottom: float,
        polylines: Optional[List[List[Tuple[float, float]]]] = None,
    ) -> None:
        self.left = left
        self.right = right
        self.top = top
        self.bottom = bottom
        self.boxes: List[Tuple[float, float, float, float]] = []
        self.polylines: List[List[Tuple[float, float]]] = polylines or []

    @staticmethod
    def _estimate_box(
        x: float, y: float, text: str, anchor: str, font_size: float
    ) -> Tuple[float, float, float, float]:
        w = max(14.0, len(text) * font_size * 0.49) + 4.0
        h = font_size * 1.24 + 2.0
        if anchor == "end":
            x0, x1 = x - w, x
        elif anchor == "middle":
            x0, x1 = x - w / 2.0, x + w / 2.0
        else:
            x0, x1 = x, x + w
        y0, y1 = y - font_size * 0.92 - 1.0, y + font_size * 0.30 + 1.0
        return (x0, y0, x1, y1)

    @staticmethod
    def _overlap_area(a: Tuple[float, float, float, float], b: Tuple[float, float, float, float]) -> float:
        ox = min(a[2], b[2]) - max(a[0], b[0])
        oy = min(a[3], b[3]) - max(a[1], b[1])
        return max(0.0, ox) * max(0.0, oy)

    def _curve_penalty(self, box: Tuple[float, float, float, float]) -> float:
        if not self.polylines:
            return 0.0
        x0, y0, x1, y1 = box
        hits = 0
        for poly in self.polylines:
            for px, py in poly:
                if (x0 - 2.0) <= px <= (x1 + 2.0) and (y0 - 2.0) <= py <= (y1 + 2.0):
                    hits += 1
        return hits * 18.0

    def place(
        self,
        x: float,
        y: float,
        text: str,
        anchor: str = "start",
        font_size: float = 9.4,
    ) -> Tuple[float, float, str]:
        """Return non-overlapping (px, py, anchor) clamped inside plot bounds."""
        est_w = max(14.0, len(text) * font_size * 0.49) + 4.0
        px = x
        anc = anchor
        # Keep label horizontally within plot bounds
        if anc == "start" and px + est_w > self.right - 2.0:
            if px - est_w >= self.left + 2.0:
                anc = "end"
                px = x - 8.0
            else:
                px = max(self.left + 3.0, self.right - 3.0 - est_w)
        elif anc == "end" and px - est_w < self.left + 2.0:
            if px + est_w <= self.right - 2.0:
                anc = "start"
                px = x + 8.0
            else:
                px = min(self.right - 3.0, self.left + 3.0 + est_w)
        elif anc == "middle":
            px = max(self.left + 3.0 + est_w / 2.0, min(self.right - 3.0 - est_w / 2.0, px))

        min_y = self.top + font_size + 2.0
        max_y = self.bottom - 4.0
        base_y = max(min_y, min(max_y, y))

        offsets = [0.0, -14.0, 14.0, -28.0, 28.0, -42.0, 42.0]
        best_y = base_y
        best_cost = float("inf")
        best_box: Optional[Tuple[float, float, float, float]] = None

        for dy in offsets:
            cy = max(min_y, min(max_y, base_y + dy))
            box = self._estimate_box(px, cy, text, anc, font_size)
            ov = sum(self._overlap_area(box, existing) for existing in self.boxes)
            cost = ov * 10.0 + self._curve_penalty(box) + abs(dy) * 0.45
            if cost == 0.0:
                self.boxes.append(box)
                return px, cy, anc
            if cost < best_cost:
                best_cost = cost
                best_y = cy
                best_box = box

        if best_box is not None:
            self.boxes.append(best_box)
        return px, best_y, anc


def validate_chart_spec(spec: Dict[str, Any]) -> List[str]:
    """Validate a chart_spec dictionary before rendering SVG."""
    errors: List[str] = []
    if not isinstance(spec, dict):
        return ["chart_spec must be an object"]
    ctype = str(spec.get("type", "")).strip()
    if not str(spec.get("title", "")).strip():
        errors.append("chart_spec.title is required")

    hlines = spec.get("hlines") or []
    vlines = spec.get("vlines") or []
    annotations = spec.get("annotations") or []
    if len(hlines) > 3:
        errors.append("chart_spec.hlines must have at most 3 reference lines")
    if len(vlines) > 2:
        errors.append("chart_spec.vlines must have at most 2 reference lines")
    if len(annotations) > 4:
        errors.append("chart_spec.annotations must have at most 4 callout annotations")

    if ctype in ("threshold_curve", "survival_curve", "density_comparison"):
        series = spec.get("series")
        if not isinstance(series, list) or not (1 <= len(series) <= 3):
            errors.append(f"chart_spec.series must have 1-3 series for {ctype}")
        else:
            for idx, s in enumerate(series):
                if not isinstance(s, dict):
                    errors.append(f"series[{idx}] must be an object")
                    continue
                xs = s.get("x")
                ys = s.get("y")
                if not isinstance(xs, list) or not isinstance(ys, list) or len(xs) < 2 or len(xs) != len(ys):
                    errors.append(f"series[{idx}] requires matching x and y arrays of length >= 2")
                elif any(not isinstance(v, (int, float)) or not math.isfinite(float(v)) for v in xs + ys):
                    errors.append(f"series[{idx}] contains non-numeric or non-finite values")

    elif ctype == "sensitivity_tornado":
        if not isinstance(spec.get("baseline"), (int, float)):
            errors.append("sensitivity_tornado requires numeric baseline")
        bars = spec.get("bars")
        if not isinstance(bars, list) or not (2 <= len(bars) <= 8):
            errors.append("sensitivity_tornado requires 2-8 bars")
        else:
            for idx, b in enumerate(bars):
                if not isinstance(b, dict):
                    errors.append(f"bars[{idx}] must be an object")
                    continue
                if not str(b.get("label", "")).strip():
                    errors.append(f"bars[{idx}] missing label")
                for k in ("low", "high"):
                    if not isinstance(b.get(k), (int, float)) or not math.isfinite(float(b[k])):
                        errors.append(f"bars[{idx}] missing finite numeric {k}")

    elif ctype == "fan_chart":
        xs = spec.get("x")
        p50 = spec.get("p50")
        if not isinstance(xs, list) or not isinstance(p50, list) or len(xs) < 2 or len(xs) != len(p50):
            errors.append("fan_chart requires matching x and p50 arrays of length >= 2")
        for band_key in ("p10", "p25", "p75", "p90"):
            arr = spec.get(band_key)
            if arr is not None and (not isinstance(arr, list) or len(arr) != len(xs or [])):
                errors.append(f"fan_chart.{band_key} must match length of x")
    else:
        errors.append(f"Unsupported chart_spec.type: {ctype!r}")

    return errors


def _svg_header(
    spec: Dict[str, Any], theme: str, extra_height: int = 0
) -> Tuple[List[str], Dict[str, str], int, float]:
    """Emit SVG header, wrapped title & subtitle; return (parts, tokens, height, header_bottom_y)."""
    tok = _theme_tokens(theme)
    title_lines = _wrap_lines(str(spec.get("title", "")), max_chars=66, max_lines=2)
    subtitle_lines = _wrap_lines(str(spec.get("subtitle", "")), max_chars=104, max_lines=2)
    note_lines = _wrap_lines(str(spec.get("source_note", "")), max_chars=136, max_lines=3)

    header_extra = max(0, len(title_lines) - 1) * 18 + max(0, len(subtitle_lines) - 1) * 14
    footer_extra = max(0, len(note_lines) - 1) * 13
    h = HEIGHT + extra_height + header_extra + footer_extra

    aria_title = " ".join(title_lines)
    parts = [
        f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {WIDTH} {h}" '
        f'width="{WIDTH}" height="{h}" role="img" aria-label="{_esc(aria_title)}">',
        f"<title>{_esc(aria_title)}</title>",
    ]
    if theme == "web":
        parts.append(_web_style_block())
    else:
        parts.append(f'<rect x="0" y="0" width="{WIDTH}" height="{h}" fill="{tok["bg"]}"/>')

    cur_y = 22.0
    for idx, line in enumerate(title_lines):
        if idx > 0:
            cur_y += 18.0
        parts.append(
            f'<text x="16" y="{cur_y:.1f}" font-family="{tok["font_serif"]}" font-size="15.0" '
            f'font-weight="700" fill="{tok["ink"]}">{_esc(line)}</text>'
        )

    for idx, line in enumerate(subtitle_lines):
        cur_y += 16.5 if idx == 0 else 13.5
        parts.append(
            f'<text x="16" y="{cur_y:.1f}" font-family="{tok["font_sans"]}" font-size="10.8" '
            f'fill="{tok["muted"]}">{_esc_math(line)}</text>'
        )

    return parts, tok, h, cur_y


def _svg_footer(parts: List[str], spec: Dict[str, Any], tok: Dict[str, str], h: int) -> str:
    note_lines = _wrap_lines(str(spec.get("source_note", "")), max_chars=136, max_lines=3)
    if note_lines:
        start_y = h - 8.0 - (len(note_lines) - 1) * 12.5
        for idx, line in enumerate(note_lines):
            parts.append(
                f'<text x="16" y="{start_y + idx * 12.5:.1f}" font-family="{tok["font_sans"]}" '
                f'font-size="9.4" font-style="italic" fill="{tok["faint"]}">{_esc_math(line)}</text>'
            )
    parts.append("</svg>")
    return "\n".join(parts) + "\n"


def _map_x(
    val: float,
    xmin: float,
    xmax: float,
    left: float = PLOT_LEFT,
    right: float = PLOT_RIGHT,
    x_log: bool = False,
) -> float:
    if x_log and xmin > 0 and xmax > xmin and val > 0:
        t = (math.log10(val) - math.log10(xmin)) / (math.log10(xmax) - math.log10(xmin))
    else:
        t = (val - xmin) / (xmax - xmin) if xmax != xmin else 0.5
    return left + max(0.0, min(1.0, t)) * (right - left)


def _map_y(
    val: float,
    ymin: float,
    ymax: float,
    top: float = PLOT_TOP,
    bottom: float = PLOT_BOTTOM,
    y_log: bool = False,
    clamp: bool = True,
) -> float:
    if y_log and ymin > 0 and ymax > ymin and val > 0:
        t = (math.log10(val) - math.log10(ymin)) / (math.log10(ymax) - math.log10(ymin))
    else:
        t = (val - ymin) / (ymax - ymin) if ymax != ymin else 0.5
    if clamp:
        t = max(0.0, min(1.0, t))
    return bottom - t * (bottom - top)


def _draw_xy_axes(
    parts: List[str],
    tok: Dict[str, str],
    xmin: float,
    xmax: float,
    ymin: float,
    ymax: float,
    x_label: str,
    y_label: str,
    x_fmt: str = "",
    y_fmt: str = "",
    x_log: bool = False,
    y_log: bool = False,
    top: float = PLOT_TOP,
    bottom: float = PLOT_BOTTOM,
) -> None:
    y_ticks = _log_ticks(ymin, ymax) if y_log else _nice_ticks(ymin, ymax, 5)
    for yt in y_ticks:
        if yt < ymin - 1e-9 or yt > ymax + 1e-9:
            continue
        py = _map_y(yt, ymin, ymax, top=top, bottom=bottom, y_log=y_log)
        parts.append(
            f'<line x1="{PLOT_LEFT:.1f}" y1="{py:.1f}" x2="{PLOT_RIGHT:.1f}" y2="{py:.1f}" '
            f'stroke="{tok["grid"]}" stroke-width="0.75"/>'
        )
        parts.append(
            f'<text x="{PLOT_LEFT - 7:.1f}" y="{py + 3.4:.1f}" text-anchor="end" '
            f'font-family="{tok["font_sans"]}" font-size="9.6" fill="{tok["muted"]}">{_esc(_fmt_num(yt, y_fmt))}</text>'
        )

    x_ticks = _log_ticks(xmin, xmax) if x_log else _nice_ticks(xmin, xmax, 6)
    for xt in x_ticks:
        if xt < xmin - 1e-9 or xt > xmax + 1e-9:
            continue
        px = _map_x(xt, xmin, xmax, x_log=x_log)
        parts.append(
            f'<line x1="{px:.1f}" y1="{bottom:.1f}" x2="{px:.1f}" y2="{bottom + 4:.1f}" '
            f'stroke="{tok["axis"]}" stroke-width="0.8"/>'
        )
        parts.append(
            f'<text x="{px:.1f}" y="{bottom + 16.5:.1f}" text-anchor="middle" '
            f'font-family="{tok["font_sans"]}" font-size="9.6" fill="{tok["muted"]}">{_esc(_fmt_num(xt, x_fmt))}</text>'
        )

    # Axes
    parts.append(
        f'<line x1="{PLOT_LEFT:.1f}" y1="{bottom:.1f}" x2="{PLOT_RIGHT:.1f}" y2="{bottom:.1f}" '
        f'stroke="{tok["axis"]}" stroke-width="1"/>'
    )
    parts.append(
        f'<line x1="{PLOT_LEFT:.1f}" y1="{top:.1f}" x2="{PLOT_LEFT:.1f}" y2="{bottom:.1f}" '
        f'stroke="{tok["axis"]}" stroke-width="0.8"/>'
    )

    if x_label:
        parts.append(
            f'<text x="{(PLOT_LEFT + PLOT_RIGHT) / 2:.1f}" y="{bottom + 33:.1f}" text-anchor="middle" '
            f'font-family="{tok["font_sans"]}" font-size="10.5" fill="{tok["ink"]}">{_esc_math(_truncate(x_label, 64))}</text>'
        )
    if y_label:
        cy = (top + bottom) / 2
        parts.append(
            f'<text x="16" y="{cy:.1f}" text-anchor="middle" transform="rotate(-90 16 {cy:.1f})" '
            f'font-family="{tok["font_sans"]}" font-size="10.5" fill="{tok["ink"]}">{_esc_math(_truncate(y_label, 48))}</text>'
        )


def _draw_ref_lines(
    parts: List[str],
    spec: Dict[str, Any],
    tok: Dict[str, str],
    xmin: float,
    xmax: float,
    ymin: float,
    ymax: float,
    placer: _LabelPlacer,
    x_log: bool = False,
    y_log: bool = False,
    top: float = PLOT_TOP,
    bottom: float = PLOT_BOTTOM,
) -> None:
    for hl in spec.get("hlines") or []:
        yv = float(hl["y"])
        if ymin <= yv <= ymax:
            py = _map_y(yv, ymin, ymax, top=top, bottom=bottom, y_log=y_log)
            parts.append(
                f'<line x1="{PLOT_LEFT:.1f}" y1="{py:.1f}" x2="{PLOT_RIGHT:.1f}" y2="{py:.1f}" '
                f'stroke="{tok["muted"]}" stroke-width="0.9" stroke-dasharray="3,3"/>'
            )
            lbl = _truncate(str(hl.get("label", "")), 64)
            if lbl:
                lx, ly, anc = placer.place(PLOT_RIGHT - 4.0, py - 4.5, lbl, anchor="end", font_size=9.2)
                parts.append(_label_pill(lx, ly, lbl, anc, 9.2, tok))
                parts.append(
                    f'<text x="{lx:.1f}" y="{ly:.1f}" text-anchor="{anc}" '
                    f'font-family="{tok["font_sans"]}" font-size="9.2" font-style="italic" '
                    f'fill="{tok["muted"]}">{_esc_math(lbl)}</text>'
                )
    for vl in spec.get("vlines") or []:
        xv = float(vl["x"])
        if xmin <= xv <= xmax:
            px = _map_x(xv, xmin, xmax, x_log=x_log)
            parts.append(
                f'<line x1="{px:.1f}" y1="{top:.1f}" x2="{px:.1f}" y2="{bottom:.1f}" '
                f'stroke="{tok["muted"]}" stroke-width="0.9" stroke-dasharray="3,3"/>'
            )
            lbl = _truncate(str(vl.get("label", "")), 56)
            if lbl:
                anchor = "end" if px > PLOT_RIGHT - 140 else "start"
                pref_x = px - 5.0 if anchor == "end" else px + 5.0
                lx, ly, anc = placer.place(pref_x, top + 12.0, lbl, anchor=anchor, font_size=9.2)
                parts.append(_label_pill(lx, ly, lbl, anc, 9.2, tok))
                parts.append(
                    f'<text x="{lx:.1f}" y="{ly:.1f}" text-anchor="{anc}" '
                    f'font-family="{tok["font_sans"]}" font-size="9.2" font-style="italic" '
                    f'fill="{tok["ink"]}">{_esc_math(lbl)}</text>'
                )


def _measure_legend_rows(items: List[Tuple[str, str, str]]) -> List[List[Tuple[str, str, str, float]]]:
    """Partition legend items into rows fitting cleanly within [PLOT_LEFT, PLOT_RIGHT]."""
    if len(items) <= 1:
        return []
    rows: List[List[Tuple[str, str, str, float]]] = [[]]
    x = PLOT_LEFT
    for label, color, dash in items:
        short = _truncate(label, 64)
        item_w = 22.0 + len(short) * 5.0 + 16.0
        if rows[-1] and x + item_w > PLOT_RIGHT + 4.0:
            rows.append([])
            x = PLOT_LEFT
        rows[-1].append((short, color, dash, x))
        x += item_w
    return rows


def _draw_legend(
    parts: List[str], items: List[Tuple[str, str, str]], tok: Dict[str, str], start_y: float
) -> float:
    """Draw a wrapping multi-row legend and return its bottom y coordinate."""
    rows = _measure_legend_rows(items)
    if not rows:
        return start_y
    y = start_y
    for row_idx, row in enumerate(rows):
        if row_idx > 0:
            y += 15.0
        for short, color, dash, x in row:
            dash_attr = f' stroke-dasharray="{dash}"' if dash else ""
            parts.append(
                f'<line x1="{x:.1f}" y1="{y - 3.5:.1f}" x2="{x + 16:.1f}" y2="{y - 3.5:.1f}" '
                f'stroke="{color}" stroke-width="2"{dash_attr}/>'
            )
            parts.append(
                f'<text x="{x + 20:.1f}" y="{y:.1f}" font-family="{tok["font_sans"]}" '
                f'font-size="9.8" fill="{tok["ink"]}">{_esc_math(short)}</text>'
            )
    return y


def _plot_clip_def(parts: List[str], top: float, bottom: float) -> None:
    parts.append(
        f'<defs><clipPath id="plot-clip">'
        f'<rect x="{PLOT_LEFT:.1f}" y="{top:.1f}" width="{PLOT_W:.1f}" height="{bottom - top:.1f}"/>'
        f"</clipPath></defs>"
    )


def _render_curve_chart(spec: Dict[str, Any], theme: str, step: bool = False) -> str:
    series = spec["series"]
    styles = _line_styles(theme)
    legend_items = [
        (str(s.get("label", f"Series {i + 1}")), styles[i % len(styles)][0], styles[i % len(styles)][1])
        for i, s in enumerate(series)
    ]
    legend_rows = _measure_legend_rows(legend_items)
    extra_h = max(0, len(legend_rows) - 1) * 14

    parts, tok, h, hdr_y = _svg_header(spec, theme, extra_height=extra_h)
    x_log = bool(spec.get("x_log", False))
    y_log = bool(spec.get("y_log", False))
    all_x = [float(v) for s in series for v in s["x"]]
    all_y = [float(v) for s in series for v in s["y"]]
    if spec.get("y_max") is None and spec.get("y_min") is None:
        for hl in spec.get("hlines") or []:
            all_y.append(float(hl["y"]))
    if spec.get("x_max") is None and spec.get("x_min") is None:
        for vl in spec.get("vlines") or []:
            all_x.append(float(vl["x"]))

    xmin = float(spec["x_min"]) if spec.get("x_min") is not None else min(all_x)
    xmax = float(spec["x_max"]) if spec.get("x_max") is not None else max(all_x)
    ymin = float(spec["y_min"]) if spec.get("y_min") is not None else min(all_y)
    ymax = float(spec["y_max"]) if spec.get("y_max") is not None else max(all_y)
    if not y_log:
        if spec.get("y_min") is None and ymin > 0 and ymin < (ymax - ymin) * 0.25:
            ymin = 0.0
        ypad = (ymax - ymin) * 0.14 if ymax > ymin else 0.1
        if spec.get("y_max") is None:
            ymax += ypad
    else:
        ymin = max(1e-9, ymin)
        if spec.get("y_max") is None:
            ymax *= 1.15

    if legend_rows:
        leg_bottom = _draw_legend(parts, legend_items, tok, start_y=hdr_y + 15.0)
        top = leg_bottom + 13.0
    else:
        top = max(PLOT_TOP, hdr_y + 14.0)

    note_lines = _wrap_lines(str(spec.get("source_note", "")), max_chars=136, max_lines=3)
    bottom = float(h - 62 - max(0, len(note_lines) - 1) * 12.5)

    _plot_clip_def(parts, top, bottom)
    _draw_xy_axes(
        parts,
        tok,
        xmin,
        xmax,
        ymin,
        ymax,
        str(spec.get("x_label", "")),
        str(spec.get("y_label", "")),
        x_fmt=str(spec.get("x_fmt", "")),
        y_fmt=str(spec.get("y_fmt", "")),
        x_log=x_log,
        y_log=y_log,
        top=top,
        bottom=bottom,
    )

    # Pre-compute series polylines so _LabelPlacer can avoid overlapping curves
    plotted_polylines: List[List[Tuple[float, float]]] = []
    for s in series:
        pts_raw = [(float(x), float(y)) for x, y in zip(s["x"], s["y"])]
        coords: List[Tuple[float, float]] = []
        for i, (xv, yv) in enumerate(pts_raw):
            px = _map_x(xv, xmin, xmax, x_log=x_log)
            py = _map_y(yv, ymin, ymax, top=top, bottom=bottom, y_log=y_log, clamp=False)
            if step and i > 0:
                coords.append((px, coords[-1][1]))
            coords.append((px, py))
        plotted_polylines.append(coords)

    placer = _LabelPlacer(PLOT_LEFT, PLOT_RIGHT, top, bottom, polylines=plotted_polylines)
    _draw_ref_lines(
        parts, spec, tok, xmin, xmax, ymin, ymax, placer, x_log=x_log, y_log=y_log, top=top, bottom=bottom
    )

    parts.append('<g clip-path="url(#plot-clip)">')
    for idx, coords in enumerate(plotted_polylines):
        color, dash = styles[idx % len(styles)]
        d = "M " + " L ".join(f"{x:.1f},{y:.1f}" for x, y in coords)
        dash_attr = f' stroke-dasharray="{dash}"' if dash else ""
        parts.append(
            f'<path d="{d}" fill="none" stroke="{color}" stroke-width="2.0" '
            f'stroke-linejoin="round" stroke-linecap="round"{dash_attr}/>'
        )
    parts.append("</g>")

    for ann in spec.get("annotations") or []:
        ax_val = float(ann["x"])
        ay_val = float(ann["y"])
        if ay_val < ymin or ay_val > ymax or ax_val < xmin or ax_val > xmax:
            continue
        ax = _map_x(ax_val, xmin, xmax, x_log=x_log)
        ay = _map_y(ay_val, ymin, ymax, top=top, bottom=bottom, y_log=y_log)
        explicit_dot = ann.get("dot")
        on_curve = _min_dist_to_polylines(ax, ay, plotted_polylines) <= 7.0
        draw_dot = (explicit_dot is True) or (explicit_dot is not False and on_curve)
        if draw_dot:
            parts.append(f'<circle cx="{ax:.1f}" cy="{ay:.1f}" r="3.4" fill="{tok["ink"]}"/>')
        lbl = _truncate(str(ann.get("label", "")), 64)
        if lbl:
            if draw_dot:
                anchor = "end" if ax > PLOT_RIGHT - 140 else "start"
                pref_x = ax - 6.0 if anchor == "end" else ax + 6.0
                pref_y = ay - 6.0
            else:
                if ax > PLOT_LEFT + PLOT_W * 0.62:
                    anchor = "end"
                    pref_x = PLOT_RIGHT - 6.0
                else:
                    anchor = "middle"
                    pref_x = ax
                pref_y = ay
            lx, ly, anc = placer.place(pref_x, pref_y, lbl, anchor=anchor, font_size=9.5)
            if draw_dot and math.hypot(lx - ax, ly - ay) > 14.0:
                end_x = lx + 2.0 if anc == "end" else lx - 2.0
                parts.append(
                    f'<line x1="{ax:.1f}" y1="{ay:.1f}" x2="{end_x:.1f}" y2="{ly - 2.5:.1f}" '
                    f'stroke="{tok["muted"]}" stroke-width="0.75"/>'
                )
            parts.append(_label_pill(lx, ly, lbl, anc, 9.5, tok))
            parts.append(
                f'<text x="{lx:.1f}" y="{ly:.1f}" text-anchor="{anc}" '
                f'font-family="{tok["font_sans"]}" font-size="9.5" font-weight="600" '
                f'fill="{tok["ink"]}">{_esc_math(lbl)}</text>'
            )

    return _svg_footer(parts, spec, tok, h)


def _render_density_chart(spec: Dict[str, Any], theme: str) -> str:
    series = spec["series"]
    styles = _line_styles(theme)
    legend_items = [
        (str(s.get("label", f"Dist {i + 1}")), styles[i % len(styles)][0], styles[i % len(styles)][1])
        for i, s in enumerate(series)
    ]
    legend_rows = _measure_legend_rows(legend_items)
    extra_h = max(0, len(legend_rows) - 1) * 14

    parts, tok, h, hdr_y = _svg_header(spec, theme, extra_height=extra_h)
    all_x = [float(v) for s in series for v in s["x"]]
    all_y = [float(v) for s in series for v in s["y"]]
    xmin = float(spec["x_min"]) if spec.get("x_min") is not None else min(all_x)
    xmax = float(spec["x_max"]) if spec.get("x_max") is not None else max(all_x)
    ymin = 0.0
    ymax = max(all_y) * 1.12 if all_y else 1.0

    if legend_rows:
        leg_bottom = _draw_legend(parts, legend_items, tok, start_y=hdr_y + 15.0)
        top = leg_bottom + 13.0
    else:
        top = max(PLOT_TOP, hdr_y + 14.0)

    note_lines = _wrap_lines(str(spec.get("source_note", "")), max_chars=100, max_lines=3)
    bottom = float(h - 60 - max(0, len(note_lines) - 1) * 11)
    fills = [tok["fill0"], tok["fill1"], tok["fill1"]]

    _plot_clip_def(parts, top, bottom)
    _draw_xy_axes(
        parts,
        tok,
        xmin,
        xmax,
        ymin,
        ymax,
        str(spec.get("x_label", "")),
        str(spec.get("y_label", "Density")),
        x_fmt=str(spec.get("x_fmt", "")),
        y_fmt=str(spec.get("y_fmt", "")),
        top=top,
        bottom=bottom,
    )
    placer = _LabelPlacer(PLOT_LEFT, PLOT_RIGHT, top, bottom)
    _draw_ref_lines(parts, spec, tok, xmin, xmax, ymin, ymax, placer, top=top, bottom=bottom)

    parts.append('<g clip-path="url(#plot-clip)">')
    for idx, s in enumerate(series):
        color, dash = styles[idx % len(styles)]
        fill = fills[idx % len(fills)]
        coords = [
            (_map_x(float(x), xmin, xmax), _map_y(float(y), ymin, ymax, top=top, bottom=bottom))
            for x, y in zip(s["x"], s["y"])
        ]
        line_d = "M " + " L ".join(f"{x:.1f},{y:.1f}" for x, y in coords)
        area_d = f"{line_d} L {coords[-1][0]:.1f},{bottom:.1f} L {coords[0][0]:.1f},{bottom:.1f} Z"
        parts.append(f'<path d="{area_d}" fill="{fill}" stroke="none"/>')
        dash_attr = f' stroke-dasharray="{dash}"' if dash else ""
        parts.append(f'<path d="{line_d}" fill="none" stroke="{color}" stroke-width="1.9"{dash_attr}/>')
    parts.append("</g>")

    for idx, s in enumerate(series):
        color, _ = styles[idx % len(styles)]
        if s.get("median") is not None:
            mx = _map_x(float(s["median"]), xmin, xmax)
            parts.append(
                f'<line x1="{mx:.1f}" y1="{top + 6:.1f}" x2="{mx:.1f}" y2="{bottom:.1f}" '
                f'stroke="{color}" stroke-width="1.1" stroke-dasharray="2,2"/>'
            )
            mlbl = f"Median {_fmt_num(float(s['median']), str(spec.get('x_fmt', '')))}"
            anchor = "end" if mx > PLOT_RIGHT - 90 else "start"
            pref_x = mx - 4.0 if anchor == "end" else mx + 4.0
            lx, ly, anc = placer.place(pref_x, top + 14.0 + idx * 13.0, mlbl, anchor=anchor, font_size=8.2)
            parts.append(_label_pill(lx, ly, mlbl, anc, 8.2, tok))
            parts.append(
                f'<text x="{lx:.1f}" y="{ly:.1f}" text-anchor="{anc}" '
                f'font-family="{tok["font_sans"]}" font-size="8.2" font-weight="600" '
                f'fill="{color}">{_esc(mlbl)}</text>'
            )

    return _svg_footer(parts, spec, tok, h)


def _render_tornado_chart(spec: Dict[str, Any], theme: str) -> str:
    bars = sorted(
        spec["bars"],
        key=lambda b: abs(float(b["high"]) - float(b["low"])),
        reverse=True,
    )
    extra_h = max(0, (len(bars) - 5) * 26)
    parts, tok, h, hdr_y = _svg_header(spec, theme, extra_height=extra_h)

    baseline = float(spec["baseline"])
    x_fmt = str(spec.get("x_fmt", ""))
    all_vals = [baseline] + [float(b["low"]) for b in bars] + [float(b["high"]) for b in bars]
    vmin = min(all_vals)
    vmax = max(all_vals)
    span = vmax - vmin if vmax > vmin else 1.0
    xmin = vmin - span * 0.14
    xmax = vmax + span * 0.14

    left = 172.0
    right = 508.0
    top = max(58.0, hdr_y + 20.0)
    note_lines = _wrap_lines(str(spec.get("source_note", "")), max_chars=100, max_lines=3)
    bottom = float(h - 54 - max(0, len(note_lines) - 1) * 11)

    # Vertical grid & x ticks
    x_ticks = _nice_ticks(xmin, xmax, 5)
    for xt in x_ticks:
        if xt < xmin - 1e-9 or xt > xmax + 1e-9:
            continue
        px = _map_x(xt, xmin, xmax, left=left, right=right)
        parts.append(
            f'<line x1="{px:.1f}" y1="{top:.1f}" x2="{px:.1f}" y2="{bottom:.1f}" '
            f'stroke="{tok["grid"]}" stroke-width="0.75"/>'
        )
        parts.append(
            f'<text x="{px:.1f}" y="{bottom + 14:.1f}" text-anchor="middle" '
            f'font-family="{tok["font_sans"]}" font-size="8.6" fill="{tok["muted"]}">{_esc(_fmt_num(xt, x_fmt))}</text>'
        )

    parts.append(
        f'<line x1="{left:.1f}" y1="{bottom:.1f}" x2="{right:.1f}" y2="{bottom:.1f}" '
        f'stroke="{tok["axis"]}" stroke-width="1"/>'
    )

    bx = _map_x(baseline, xmin, xmax, left=left, right=right)
    row_h = (bottom - top) / max(1, len(bars))
    bar_h = min(20.0, row_h * 0.54)

    for idx, b in enumerate(bars):
        cy = top + (idx + 0.5) * row_h
        lo = float(b["low"])
        hi = float(b["high"])
        x_lo = _map_x(min(lo, hi), xmin, xmax, left=left, right=right)
        x_hi = _map_x(max(lo, hi), xmin, xmax, left=left, right=right)

        if x_lo < bx:
            w_left = max(1.0, min(x_hi, bx) - x_lo)
            parts.append(
                f'<rect x="{x_lo:.1f}" y="{cy - bar_h / 2:.1f}" width="{w_left:.1f}" height="{bar_h:.1f}" '
                f'fill="{tok["band_inner"]}" stroke="{tok["s1"]}" stroke-width="0.8"/>'
            )
        if x_hi > bx:
            x_start = max(x_lo, bx)
            w_right = max(1.0, x_hi - x_start)
            parts.append(
                f'<rect x="{x_start:.1f}" y="{cy - bar_h / 2:.1f}" width="{w_right:.1f}" height="{bar_h:.1f}" '
                f'fill="{tok["s0"]}" opacity="0.82"/>'
            )

        parts.append(
            f'<text x="{left - 8:.1f}" y="{cy + 3.2:.1f}" text-anchor="end" '
            f'font-family="{tok["font_sans"]}" font-size="8.8" fill="{tok["ink"]}">{_esc_math(_truncate(b["label"], 26))}</text>'
        )

        lo_txt = _fmt_num(min(lo, hi), x_fmt)
        hi_txt = _fmt_num(max(lo, hi), x_fmt)
        parts.append(
            f'<text x="{x_lo - 4:.1f}" y="{cy + 3:.1f}" text-anchor="end" '
            f'font-family="{tok["font_sans"]}" font-size="7.8" fill="{tok["muted"]}">{_esc(lo_txt)}</text>'
        )
        parts.append(
            f'<text x="{x_hi + 4:.1f}" y="{cy + 3:.1f}" text-anchor="start" '
            f'font-family="{tok["font_sans"]}" font-size="7.8" fill="{tok["muted"]}">{_esc(hi_txt)}</text>'
        )

    # Baseline dashed line on top of bars
    parts.append(
        f'<line x1="{bx:.1f}" y1="{top - 4:.1f}" x2="{bx:.1f}" y2="{bottom:.1f}" '
        f'stroke="{tok["ink"]}" stroke-width="1.2" stroke-dasharray="3,2.5"/>'
    )
    blbl = f"Baseline {_fmt_num(baseline, x_fmt)}"
    parts.append(
        f'<text x="{bx:.1f}" y="{top - 7:.1f}" text-anchor="middle" '
        f'font-family="{tok["font_sans"]}" font-size="8.2" font-weight="600" fill="{tok["ink"]}">{_esc(blbl)}</text>'
    )

    x_label = str(spec.get("x_label", ""))
    if x_label:
        parts.append(
            f'<text x="{(left + right) / 2:.1f}" y="{bottom + 30:.1f}" text-anchor="middle" '
            f'font-family="{tok["font_sans"]}" font-size="9.2" fill="{tok["ink"]}">{_esc_math(_truncate(x_label, 52))}</text>'
        )

    return _svg_footer(parts, spec, tok, h)


def _render_fan_chart(spec: Dict[str, Any], theme: str) -> str:
    parts, tok, h, hdr_y = _svg_header(spec, theme)
    xs = [float(v) for v in spec["x"]]
    p50 = [float(v) for v in spec["p50"]]
    p10 = [float(v) for v in spec["p10"]] if spec.get("p10") else None
    p25 = [float(v) for v in spec["p25"]] if spec.get("p25") else None
    p75 = [float(v) for v in spec["p75"]] if spec.get("p75") else None
    p90 = [float(v) for v in spec["p90"]] if spec.get("p90") else None

    all_y = list(p50)
    for arr in (p10, p25, p75, p90):
        if arr:
            all_y.extend(arr)
    if spec.get("y_max") is None and spec.get("y_min") is None:
        for hl in spec.get("hlines") or []:
            all_y.append(float(hl["y"]))

    xmin = float(spec["x_min"]) if spec.get("x_min") is not None else min(xs)
    xmax = float(spec["x_max"]) if spec.get("x_max") is not None else max(xs)
    ymin = float(spec["y_min"]) if spec.get("y_min") is not None else min(all_y)
    ymax = float(spec["y_max"]) if spec.get("y_max") is not None else max(all_y)
    if spec.get("y_max") is None and ymax > ymin:
        ymax += (ymax - ymin) * 0.06

    leg_bottom = _draw_legend(
        parts,
        [
            ("Median (p50)", tok["s0"], ""),
            ("IQR (p25–p75)", tok["band_inner"], ""),
            ("80% band (p10–p90)", tok["band_outer"], ""),
        ],
        tok,
        start_y=hdr_y + 15.0,
    )
    top = leg_bottom + 13.0
    note_lines = _wrap_lines(str(spec.get("source_note", "")), max_chars=100, max_lines=3)
    bottom = float(h - 60 - max(0, len(note_lines) - 1) * 11)

    _plot_clip_def(parts, top, bottom)
    _draw_xy_axes(
        parts,
        tok,
        xmin,
        xmax,
        ymin,
        ymax,
        str(spec.get("x_label", "")),
        str(spec.get("y_label", "")),
        x_fmt=str(spec.get("x_fmt", "")),
        y_fmt=str(spec.get("y_fmt", "")),
        top=top,
        bottom=bottom,
    )
    placer = _LabelPlacer(PLOT_LEFT, PLOT_RIGHT, top, bottom)
    _draw_ref_lines(parts, spec, tok, xmin, xmax, ymin, ymax, placer, top=top, bottom=bottom)

    def _band_path(lo_arr: Sequence[float], hi_arr: Sequence[float], fill: str) -> None:
        upper = [(_map_x(x, xmin, xmax), _map_y(y, ymin, ymax, top=top, bottom=bottom, clamp=False)) for x, y in zip(xs, hi_arr)]
        lower = [(_map_x(x, xmin, xmax), _map_y(y, ymin, ymax, top=top, bottom=bottom, clamp=False)) for x, y in reversed(list(zip(xs, lo_arr)))]
        pts = upper + lower
        d = "M " + " L ".join(f"{x:.1f},{y:.1f}" for x, y in pts) + " Z"
        parts.append(f'<path d="{d}" fill="{fill}" stroke="none"/>')

    parts.append('<g clip-path="url(#plot-clip)">')
    if p10 and p90:
        _band_path(p10, p90, tok["band_outer"])
    if p25 and p75:
        _band_path(p25, p75, tok["band_inner"])

    med_pts = [(_map_x(x, xmin, xmax), _map_y(y, ymin, ymax, top=top, bottom=bottom, clamp=False)) for x, y in zip(xs, p50)]
    d_med = "M " + " L ".join(f"{x:.1f},{y:.1f}" for x, y in med_pts)
    parts.append(
        f'<path d="{d_med}" fill="none" stroke="{tok["s0"]}" stroke-width="2.1" stroke-linejoin="round"/>'
    )
    parts.append("</g>")

    return _svg_footer(parts, spec, tok, h)


def render_chart_svg(spec: Dict[str, Any], theme: str = "print") -> str:
    """Render a validated chart_spec into a deterministic standalone SVG string."""
    errs = validate_chart_spec(spec)
    if errs:
        raise ValueError("Invalid chart_spec:\n- " + "\n- ".join(errs))
    ctype = str(spec["type"]).strip()
    if ctype == "threshold_curve":
        return _render_curve_chart(spec, theme=theme, step=False)
    if ctype == "survival_curve":
        return _render_curve_chart(spec, theme=theme, step=bool(spec.get("step", True)))
    if ctype == "density_comparison":
        return _render_density_chart(spec, theme=theme)
    if ctype == "sensitivity_tornado":
        return _render_tornado_chart(spec, theme=theme)
    if ctype == "fan_chart":
        return _render_fan_chart(spec, theme=theme)
    raise ValueError(f"Unsupported chart_spec type: {ctype!r}")
