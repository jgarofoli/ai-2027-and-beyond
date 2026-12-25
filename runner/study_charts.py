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
from typing import Any, Dict, List, Optional, Sequence, Tuple

WIDTH = 540
HEIGHT = 316

# Plot area bounds inside viewBox="0 0 540 316"
PLOT_LEFT = 66.0
PLOT_RIGHT = 516.0
PLOT_TOP = 54.0
PLOT_BOTTOM = 256.0
PLOT_W = PLOT_RIGHT - PLOT_LEFT
PLOT_H = PLOT_BOTTOM - PLOT_TOP


def _theme_tokens(theme: str) -> Dict[str, str]:
    if theme == "web":
        return {
            "bg": "transparent",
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
        "--chart-ink:#1c1c1a;--chart-muted:#5d5a52;--chart-faint:#7d796f;"
        "--chart-grid:#e4e1d8;--chart-axis:#6b6860;"
        "--chart-s0:#7a4b2a;--chart-s1:#2c4a52;--chart-s2:#6b6860;"
        "--chart-fill0:rgba(122,75,42,0.16);--chart-fill1:rgba(44,74,82,0.14);"
        "--chart-band-outer:rgba(122,75,42,0.11);--chart-band-inner:rgba(122,75,42,0.24);"
        "}"
        "@media (prefers-color-scheme:dark){:root{"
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


def _fmt_num(val: float, fmt: str = "") -> str:
    if fmt == "pct":
        pct = val * 100.0 if abs(val) <= 1.0001 else val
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


def _line_styles(theme: str) -> List[Tuple[str, str]]:
    tok = _theme_tokens(theme)
    return [
        (tok["s0"], ""),
        (tok["s1"], "5,3"),
        (tok["s2"], "2,2.5"),
    ]


def validate_chart_spec(spec: Dict[str, Any]) -> List[str]:
    """Validate a chart_spec dictionary before rendering SVG."""
    errors: List[str] = []
    if not isinstance(spec, dict):
        return ["chart_spec must be an object"]
    ctype = str(spec.get("type", "")).strip()
    if not str(spec.get("title", "")).strip():
        errors.append("chart_spec.title is required")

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


def _svg_header(spec: Dict[str, Any], theme: str, extra_height: int = 0) -> Tuple[List[str], Dict[str, str], int]:
    h = HEIGHT + extra_height
    tok = _theme_tokens(theme)
    title = _truncate(str(spec.get("title", "")), 72)
    subtitle = _truncate(str(spec.get("subtitle", "")), 92)
    parts = [
        f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {WIDTH} {h}" '
        f'width="{WIDTH}" height="{h}" role="img" aria-label="{_esc(title)}">',
        f"<title>{_esc(title)}</title>",
    ]
    if theme == "web":
        parts.append(_web_style_block())
    else:
        parts.append(f'<rect x="0" y="0" width="{WIDTH}" height="{h}" fill="{tok["bg"]}"/>')

    parts.append(
        f'<text x="16" y="22" font-family="{tok["font_serif"]}" font-size="13.5" '
        f'font-weight="700" fill="{tok["ink"]}">{_esc(title)}</text>'
    )
    if subtitle:
        parts.append(
            f'<text x="16" y="38" font-family="{tok["font_sans"]}" font-size="9.5" '
            f'fill="{tok["muted"]}">{_esc(subtitle)}</text>'
        )
    return parts, tok, h


def _svg_footer(parts: List[str], spec: Dict[str, Any], tok: Dict[str, str], h: int) -> str:
    note = _truncate(str(spec.get("source_note", "")), 96)
    if note:
        parts.append(
            f'<text x="16" y="{h - 8}" font-family="{tok["font_sans"]}" font-size="8.2" '
            f'font-style="italic" fill="{tok["faint"]}">{_esc(note)}</text>'
        )
    parts.append("</svg>")
    return "\n".join(parts) + "\n"


def _map_x(val: float, xmin: float, xmax: float, left: float = PLOT_LEFT, right: float = PLOT_RIGHT, x_log: bool = False) -> float:
    if x_log and xmin > 0 and xmax > xmin and val > 0:
        t = (math.log10(val) - math.log10(xmin)) / (math.log10(xmax) - math.log10(xmin))
    else:
        t = (val - xmin) / (xmax - xmin) if xmax != xmin else 0.5
    return left + max(0.0, min(1.0, t)) * (right - left)


def _map_y(val: float, ymin: float, ymax: float, top: float = PLOT_TOP, bottom: float = PLOT_BOTTOM) -> float:
    t = (val - ymin) / (ymax - ymin) if ymax != ymin else 0.5
    return bottom - max(0.0, min(1.0, t)) * (bottom - top)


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
    top: float = PLOT_TOP,
    bottom: float = PLOT_BOTTOM,
) -> None:
    y_ticks = _nice_ticks(ymin, ymax, 5)
    for yt in y_ticks:
        if yt < ymin - 1e-9 or yt > ymax + 1e-9:
            continue
        py = _map_y(yt, ymin, ymax, top=top, bottom=bottom)
        parts.append(
            f'<line x1="{PLOT_LEFT:.1f}" y1="{py:.1f}" x2="{PLOT_RIGHT:.1f}" y2="{py:.1f}" '
            f'stroke="{tok["grid"]}" stroke-width="0.75"/>'
        )
        parts.append(
            f'<text x="{PLOT_LEFT - 7:.1f}" y="{py + 3.2:.1f}" text-anchor="end" '
            f'font-family="{tok["font_sans"]}" font-size="8.8" fill="{tok["muted"]}">{_esc(_fmt_num(yt, y_fmt))}</text>'
        )

    if x_log and xmin > 0 and xmax > xmin:
        lo_p = math.ceil(math.log10(xmin))
        hi_p = math.floor(math.log10(xmax))
        x_ticks = [10.0 ** p for p in range(lo_p, hi_p + 1)]
        if len(x_ticks) < 3:
            x_ticks = [xmin, math.sqrt(xmin * xmax), xmax]
    else:
        x_ticks = _nice_ticks(xmin, xmax, 6)

    for xt in x_ticks:
        if xt < xmin - 1e-9 or xt > xmax + 1e-9:
            continue
        px = _map_x(xt, xmin, xmax, x_log=x_log)
        parts.append(
            f'<line x1="{px:.1f}" y1="{bottom:.1f}" x2="{px:.1f}" y2="{bottom + 4:.1f}" '
            f'stroke="{tok["axis"]}" stroke-width="0.8"/>'
        )
        parts.append(
            f'<text x="{px:.1f}" y="{bottom + 15.5:.1f}" text-anchor="middle" '
            f'font-family="{tok["font_sans"]}" font-size="8.8" fill="{tok["muted"]}">{_esc(_fmt_num(xt, x_fmt))}</text>'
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
            f'<text x="{(PLOT_LEFT + PLOT_RIGHT) / 2:.1f}" y="{bottom + 31:.1f}" text-anchor="middle" '
            f'font-family="{tok["font_sans"]}" font-size="9.2" fill="{tok["ink"]}">{_esc(_truncate(x_label, 58))}</text>'
        )
    if y_label:
        cy = (top + bottom) / 2
        parts.append(
            f'<text x="16" y="{cy:.1f}" text-anchor="middle" transform="rotate(-90 16 {cy:.1f})" '
            f'font-family="{tok["font_sans"]}" font-size="9.2" fill="{tok["ink"]}">{_esc(_truncate(y_label, 40))}</text>'
        )


def _draw_ref_lines(
    parts: List[str],
    spec: Dict[str, Any],
    tok: Dict[str, str],
    xmin: float,
    xmax: float,
    ymin: float,
    ymax: float,
    x_log: bool = False,
    top: float = PLOT_TOP,
    bottom: float = PLOT_BOTTOM,
) -> None:
    for hl in spec.get("hlines") or []:
        yv = float(hl["y"])
        if ymin <= yv <= ymax:
            py = _map_y(yv, ymin, ymax, top=top, bottom=bottom)
            parts.append(
                f'<line x1="{PLOT_LEFT:.1f}" y1="{py:.1f}" x2="{PLOT_RIGHT:.1f}" y2="{py:.1f}" '
                f'stroke="{tok["muted"]}" stroke-width="0.9" stroke-dasharray="3,3"/>'
            )
            lbl = _truncate(str(hl.get("label", "")), 34)
            if lbl:
                ly = max(top + 10, py - 4)
                parts.append(
                    f'<text x="{PLOT_RIGHT - 3:.1f}" y="{ly:.1f}" text-anchor="end" '
                    f'font-family="{tok["font_sans"]}" font-size="8.2" font-style="italic" '
                    f'fill="{tok["muted"]}">{_esc(lbl)}</text>'
                )
    for vl in spec.get("vlines") or []:
        xv = float(vl["x"])
        if xmin <= xv <= xmax:
            px = _map_x(xv, xmin, xmax, x_log=x_log)
            parts.append(
                f'<line x1="{px:.1f}" y1="{top:.1f}" x2="{px:.1f}" y2="{bottom:.1f}" '
                f'stroke="{tok["muted"]}" stroke-width="0.9" stroke-dasharray="3,3"/>'
            )
            lbl = _truncate(str(vl.get("label", "")), 28)
            if lbl:
                anchor = "end" if px > PLOT_RIGHT - 100 else "start"
                lx = px - 4 if anchor == "end" else px + 4
                parts.append(
                    f'<text x="{lx:.1f}" y="{top + 11:.1f}" text-anchor="{anchor}" '
                    f'font-family="{tok["font_sans"]}" font-size="8.2" font-style="italic" '
                    f'fill="{tok["ink"]}">{_esc(lbl)}</text>'
                )


def _draw_legend(parts: List[str], items: List[Tuple[str, str, str]], tok: Dict[str, str], y: float = 51.0) -> None:
    if len(items) <= 1:
        return
    x = PLOT_LEFT
    for label, color, dash in items:
        short = _truncate(label, 28)
        dash_attr = f' stroke-dasharray="{dash}"' if dash else ""
        parts.append(
            f'<line x1="{x:.1f}" y1="{y - 3:.1f}" x2="{x + 16:.1f}" y2="{y - 3:.1f}" '
            f'stroke="{color}" stroke-width="2"{dash_attr}/>'
        )
        parts.append(
            f'<text x="{x + 20:.1f}" y="{y:.1f}" font-family="{tok["font_sans"]}" '
            f'font-size="8.5" fill="{tok["ink"]}">{_esc(short)}</text>'
        )
        x += 26 + len(short) * 5.2 + 12
        if x > PLOT_RIGHT - 60:
            break


def _render_curve_chart(spec: Dict[str, Any], theme: str, step: bool = False) -> str:
    parts, tok, h = _svg_header(spec, theme)
    series = spec["series"]
    x_log = bool(spec.get("x_log", False))
    all_x = [float(v) for s in series for v in s["x"]]
    all_y = [float(v) for s in series for v in s["y"]]
    for hl in spec.get("hlines") or []:
        all_y.append(float(hl["y"]))
    for vl in spec.get("vlines") or []:
        all_x.append(float(vl["x"]))

    xmin = float(spec["x_min"]) if spec.get("x_min") is not None else min(all_x)
    xmax = float(spec["x_max"]) if spec.get("x_max") is not None else max(all_x)
    ymin = float(spec["y_min"]) if spec.get("y_min") is not None else min(all_y)
    ymax = float(spec["y_max"]) if spec.get("y_max") is not None else max(all_y)
    if spec.get("y_min") is None and ymin > 0 and ymin < (ymax - ymin) * 0.25:
        ymin = 0.0
    ypad = (ymax - ymin) * 0.06 if ymax > ymin else 0.1
    if spec.get("y_max") is None:
        ymax += ypad

    top = PLOT_TOP + (14.0 if len(series) > 1 else 0.0)
    styles = _line_styles(theme)
    _draw_legend(
        parts,
        [(str(s.get("label", f"Series {i + 1}")), styles[i % len(styles)][0], styles[i % len(styles)][1]) for i, s in enumerate(series)],
        tok,
        y=53.0,
    )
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
        top=top,
    )
    _draw_ref_lines(parts, spec, tok, xmin, xmax, ymin, ymax, x_log=x_log, top=top)

    for idx, s in enumerate(series):
        color, dash = styles[idx % len(styles)]
        pts_raw = [(float(x), float(y)) for x, y in zip(s["x"], s["y"])]
        coords: List[Tuple[float, float]] = []
        for i, (xv, yv) in enumerate(pts_raw):
            px = _map_x(xv, xmin, xmax, x_log=x_log)
            py = _map_y(yv, ymin, ymax, top=top)
            if step and i > 0:
                coords.append((px, coords[-1][1]))
            coords.append((px, py))
        d = "M " + " L ".join(f"{x:.1f},{y:.1f}" for x, y in coords)
        dash_attr = f' stroke-dasharray="{dash}"' if dash else ""
        parts.append(
            f'<path d="{d}" fill="none" stroke="{color}" stroke-width="2.0" '
            f'stroke-linejoin="round" stroke-linecap="round"{dash_attr}/>'
        )

    for ann in spec.get("annotations") or []:
        ax = _map_x(float(ann["x"]), xmin, xmax, x_log=x_log)
        ay = _map_y(float(ann["y"]), ymin, ymax, top=top)
        parts.append(f'<circle cx="{ax:.1f}" cy="{ay:.1f}" r="3.2" fill="{tok["ink"]}"/>')
        lbl = _truncate(str(ann.get("label", "")), 30)
        if lbl:
            anchor = "end" if ax > PLOT_RIGHT - 110 else "start"
            lx = ax - 6 if anchor == "end" else ax + 6
            ly = max(top + 11, ay - 6)
            parts.append(
                f'<text x="{lx:.1f}" y="{ly:.1f}" text-anchor="{anchor}" '
                f'font-family="{tok["font_sans"]}" font-size="8.4" font-weight="600" '
                f'fill="{tok["ink"]}">{_esc(lbl)}</text>'
            )

    return _svg_footer(parts, spec, tok, h)


def _render_density_chart(spec: Dict[str, Any], theme: str) -> str:
    parts, tok, h = _svg_header(spec, theme)
    series = spec["series"]
    all_x = [float(v) for s in series for v in s["x"]]
    all_y = [float(v) for s in series for v in s["y"]]
    xmin = float(spec["x_min"]) if spec.get("x_min") is not None else min(all_x)
    xmax = float(spec["x_max"]) if spec.get("x_max") is not None else max(all_x)
    ymin = 0.0
    ymax = max(all_y) * 1.12 if all_y else 1.0

    top = PLOT_TOP + (14.0 if len(series) > 1 else 0.0)
    styles = _line_styles(theme)
    fills = [tok["fill0"], tok["fill1"], tok["fill1"]]
    _draw_legend(
        parts,
        [(str(s.get("label", f"Dist {i + 1}")), styles[i % len(styles)][0], styles[i % len(styles)][1]) for i, s in enumerate(series)],
        tok,
        y=53.0,
    )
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
    )
    _draw_ref_lines(parts, spec, tok, xmin, xmax, ymin, ymax, top=top)

    for idx, s in enumerate(series):
        color, dash = styles[idx % len(styles)]
        fill = fills[idx % len(fills)]
        coords = [(_map_x(float(x), xmin, xmax), _map_y(float(y), ymin, ymax, top=top)) for x, y in zip(s["x"], s["y"])]
        line_d = "M " + " L ".join(f"{x:.1f},{y:.1f}" for x, y in coords)
        area_d = f"{line_d} L {coords[-1][0]:.1f},{PLOT_BOTTOM:.1f} L {coords[0][0]:.1f},{PLOT_BOTTOM:.1f} Z"
        parts.append(f'<path d="{area_d}" fill="{fill}" stroke="none"/>')
        dash_attr = f' stroke-dasharray="{dash}"' if dash else ""
        parts.append(f'<path d="{line_d}" fill="none" stroke="{color}" stroke-width="1.9"{dash_attr}/>')
        if s.get("median") is not None:
            mx = _map_x(float(s["median"]), xmin, xmax)
            parts.append(
                f'<line x1="{mx:.1f}" y1="{top + 6:.1f}" x2="{mx:.1f}" y2="{PLOT_BOTTOM:.1f}" '
                f'stroke="{color}" stroke-width="1.1" stroke-dasharray="2,2"/>'
            )
            mlbl = f"Median {_fmt_num(float(s['median']), str(spec.get('x_fmt', '')))}"
            anchor = "end" if mx > PLOT_RIGHT - 90 else "start"
            lx = mx - 4 if anchor == "end" else mx + 4
            ly = top + 14 + idx * 12
            parts.append(
                f'<text x="{lx:.1f}" y="{ly:.1f}" text-anchor="{anchor}" '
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
    parts, tok, h = _svg_header(spec, theme, extra_height=extra_h)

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
    top = 58.0
    bottom = float(h - 54)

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

        # Split bar at baseline for visual clarity (below vs above baseline)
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
            f'font-family="{tok["font_sans"]}" font-size="8.8" fill="{tok["ink"]}">{_esc(_truncate(b["label"], 26))}</text>'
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
            f'font-family="{tok["font_sans"]}" font-size="9.2" fill="{tok["ink"]}">{_esc(_truncate(x_label, 52))}</text>'
        )

    return _svg_footer(parts, spec, tok, h)


def _render_fan_chart(spec: Dict[str, Any], theme: str) -> str:
    parts, tok, h = _svg_header(spec, theme)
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
    for hl in spec.get("hlines") or []:
        all_y.append(float(hl["y"]))

    xmin = float(spec["x_min"]) if spec.get("x_min") is not None else min(xs)
    xmax = float(spec["x_max"]) if spec.get("x_max") is not None else max(xs)
    ymin = float(spec["y_min"]) if spec.get("y_min") is not None else min(all_y)
    ymax = float(spec["y_max"]) if spec.get("y_max") is not None else max(all_y)
    if spec.get("y_max") is None and ymax > ymin:
        ymax += (ymax - ymin) * 0.06

    top = PLOT_TOP + 12.0
    _draw_legend(
        parts,
        [
            ("Median (p50)", tok["s0"], ""),
            ("IQR (p25–p75)", tok["band_inner"], ""),
            ("80% band (p10–p90)", tok["band_outer"], ""),
        ],
        tok,
        y=53.0,
    )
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
    )
    _draw_ref_lines(parts, spec, tok, xmin, xmax, ymin, ymax, top=top)

    def _band_path(lo_arr: Sequence[float], hi_arr: Sequence[float], fill: str) -> None:
        upper = [(_map_x(x, xmin, xmax), _map_y(y, ymin, ymax, top=top)) for x, y in zip(xs, hi_arr)]
        lower = [(_map_x(x, xmin, xmax), _map_y(y, ymin, ymax, top=top)) for x, y in reversed(list(zip(xs, lo_arr)))]
        pts = upper + lower
        d = "M " + " L ".join(f"{x:.1f},{y:.1f}" for x, y in pts) + " Z"
        parts.append(f'<path d="{d}" fill="{fill}" stroke="none"/>')

    if p10 and p90:
        _band_path(p10, p90, tok["band_outer"])
    if p25 and p75:
        _band_path(p25, p75, tok["band_inner"])

    med_pts = [(_map_x(x, xmin, xmax), _map_y(y, ymin, ymax, top=top)) for x, y in zip(xs, p50)]
    d_med = "M " + " L ".join(f"{x:.1f},{y:.1f}" for x, y in med_pts)
    parts.append(
        f'<path d="{d_med}" fill="none" stroke="{tok["s0"]}" stroke-width="2.1" stroke-linejoin="round"/>'
    )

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
