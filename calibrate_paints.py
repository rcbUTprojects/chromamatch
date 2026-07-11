#!/usr/bin/env python3
"""
ChromaMatch Paint Calibrator
============================
Reads a photo of hand-painted masstone swatches of your actual paints and
writes a `paint_database.json` that ChromaMatch.py can load (via --paint-db,
or automatically if the file sits next to the script).

This replaces the generic published paint colors with the *real* colors of
your tubes (e.g. Art Spectrum) mixed with your medium, so the recipes and
dE match scores reflect what you will actually mix.

Sub-commands:
  template        Printable layout sheet for the simple masstone chart.
  sample          Read a masstone photo -> single-constant paint_database.json.
  template-ramp   Printable layout sheet for the tint-ramp chart (each color
                  mixed with white at several ratios).
  sample-ramp     Read a tint-ramp photo, fit per-pigment absorption (K) and
                  scattering (S), and write a *two-constant* paint_database.json
                  that mixes neutrals and white tints far more accurately.

See CALIBRATION.md for full step-by-step instructions.
"""

import argparse
import json

import cv2
import numpy as np
from PIL import Image, ImageDraw, ImageFont

# Default palette order, names, and tinting-strength weights. The sampling
# order is row-major and must match how you paint the chart left-to-right.
DEFAULT_PAINTS = [
    ("Titanium White", 1.4),
    ("Burnt Umber", 0.8),
    ("French Ultramarine", 1.0),
    ("Cadmium Yellow", 1.1),
    ("Alizarin Crimson", 1.3),
]


def _load_font(size):
    """Best-effort TrueType font with graceful fallback to PIL's default."""
    for candidate in ("arial.ttf", "DejaVuSans.ttf", "Helvetica.ttf"):
        try:
            return ImageFont.truetype(candidate, size)
        except OSError:
            continue
    return ImageFont.load_default()


def _median_rgb(rgb_region):
    """Robust per-channel median RGB (uint8) of an HxWx3 RGB region."""
    pixels = rgb_region.reshape(-1, 3).astype(np.float32)
    return np.median(pixels, axis=0)


def _rgb_to_lab(rgb):
    """Single RGB (0-255) -> CIELAB in ChromaMatch's space (L 0-100)."""
    arr = np.array([[rgb]], dtype=np.float32) / 255.0
    lab = cv2.cvtColor(arr, cv2.COLOR_RGB2LAB)[0][0]
    return [round(float(lab[0]), 1), round(float(lab[1]), 1), round(float(lab[2]), 1)]


def _srgb_to_linear(srgb01):
    """sRGB in [0,1] -> linear-light reflectance (matches ChromaMatch)."""
    s = np.clip(srgb01, 0.0, 1.0)
    return np.where(s <= 0.04045, s / 12.92, ((s + 0.055) / 1.055) ** 2.4)


def _sample_cells(rgb, rows, cols, frac):
    """Median RGB of the central region of each grid cell; returns (cells, preview)."""
    h, w, _ = rgb.shape
    frac = max(0.1, min(0.9, frac))
    cells = np.zeros((rows, cols, 3), dtype=np.float64)
    preview = rgb.copy()
    for r in range(rows):
        for c in range(cols):
            cx0, cx1 = c * w // cols, (c + 1) * w // cols
            cy0, cy1 = r * h // rows, (r + 1) * h // rows
            cw, ch = cx1 - cx0, cy1 - cy0
            sx0 = int(cx0 + cw * (1 - frac) / 2)
            sx1 = int(cx1 - cw * (1 - frac) / 2)
            sy0 = int(cy0 + ch * (1 - frac) / 2)
            sy1 = int(cy1 - ch * (1 - frac) / 2)
            region = rgb[sy0:sy1, sx0:sx1]
            if region.size == 0:
                raise SystemExit(f"Error: empty sample region at row {r}, col {c}. "
                                 f"Check --rows/--cols/--concentrations.")
            cells[r, c] = _median_rgb(region)
            cv2.rectangle(preview, (sx0, sy0), (sx1, sy1), (0, 0, 0), 3)
            cv2.rectangle(preview, (sx0, sy0), (sx1, sy1), (255, 255, 255), 1)
    return cells, preview


def make_template(args):
    names = [n for n, _ in DEFAULT_PAINTS] if args.names is None else \
        [s.strip() for s in args.names.split(",") if s.strip()]
    cols = args.cols if args.cols else len(names)
    rows = args.rows if args.rows else 1

    dpi = 150
    cell_w, cell_h = int(2.0 * dpi), int(2.0 * dpi)   # 2" swatch cells
    pad = int(0.4 * dpi)
    label_h = int(0.45 * dpi)
    width = pad + cols * (cell_w + pad)
    height = pad + int(0.7 * dpi) + rows * (cell_h + label_h + pad)

    img = Image.new("RGB", (width, height), "white")
    draw = ImageDraw.Draw(img)
    title_font = _load_font(int(0.22 * dpi))
    label_font = _load_font(int(0.18 * dpi))

    draw.text((pad, int(0.2 * dpi)),
              "ChromaMatch Calibration Chart - paint one opaque masstone per box",
              fill="black", font=title_font)

    top0 = int(0.7 * dpi)
    for idx, name in enumerate(names):
        r, c = divmod(idx, cols)
        x0 = pad + c * (cell_w + pad)
        y0 = top0 + r * (cell_h + label_h + pad)
        draw.rectangle([x0, y0, x0 + cell_w, y0 + cell_h], outline="black", width=3)
        draw.text((x0, y0 + cell_h + 6), f"{idx + 1}. {name}", fill="black", font=label_font)

    out = args.out or "calibration_template.png"
    img.save(out)
    print(f"Wrote calibration template: {out}")
    print(f"Layout: {rows} row(s) x {cols} col(s), paint order (row-major): "
          + ", ".join(names))


def _white_balance(rgb_image, white_ref_path):
    """Scale channels so a neutral gray/white reference becomes neutral."""
    ref = cv2.imread(white_ref_path)
    if ref is None:
        raise SystemExit(f"Error: could not read white-reference image: {white_ref_path}")
    ref_rgb = cv2.cvtColor(ref, cv2.COLOR_BGR2RGB)
    ref_median = _median_rgb(ref_rgb)
    if np.any(ref_median <= 0):
        raise SystemExit("Error: white-reference is too dark to use for balancing.")
    gray_target = float(np.mean(ref_median))
    gain = gray_target / ref_median
    balanced = np.clip(rgb_image.astype(np.float32) * gain, 0, 255).astype(np.uint8)
    return balanced, gain


def sample(args):
    names = [n for n, _ in DEFAULT_PAINTS] if args.names is None else \
        [s.strip() for s in args.names.split(",") if s.strip()]
    weight_lookup = {n: w for n, w in DEFAULT_PAINTS}
    if args.weights:
        wlist = [float(w) for w in args.weights.split(",")]
        if len(wlist) != len(names):
            raise SystemExit("Error: --weights count must match --names count.")
        weight_lookup = {n: w for n, w in zip(names, wlist)}

    cols = args.cols if args.cols else len(names)
    rows = args.rows if args.rows else 1
    if rows * cols < len(names):
        raise SystemExit(f"Error: grid {rows}x{cols} has fewer cells than {len(names)} paints.")

    bgr = cv2.imread(args.photo)
    if bgr is None:
        raise SystemExit(f"Error: could not read photo: {args.photo}")
    rgb = cv2.cvtColor(bgr, cv2.COLOR_BGR2RGB)

    gain = None
    if args.white_ref:
        rgb, gain = _white_balance(rgb, args.white_ref)

    cells, preview = _sample_cells(rgb, rows, cols, args.sample_frac)
    database = {}
    for idx, name in enumerate(names):
        r, c = divmod(idx, cols)
        med = cells[r, c]
        lab = _rgb_to_lab(med)
        database[name] = {"lab": lab, "weight": float(weight_lookup.get(name, 1.0))}
        print(f"  {idx + 1}. {name:22} RGB={tuple(int(v) for v in med)}  LAB={lab}")

    out = args.out or "paint_database.json"
    with open(out, "w", encoding="utf-8") as fh:
        json.dump(database, fh, indent=2)
    print(f"\nWrote calibrated paint database (masstone / single-constant): {out}")
    if gain is not None:
        print(f"Applied white balance gains (R,G,B): {tuple(round(float(g), 3) for g in gain)}")

    preview_path = args.preview or "calibration_preview.png"
    Image.fromarray(preview).save(preview_path)
    print(f"Wrote sampling preview (verify the boxes land on each swatch): {preview_path}")


def _concentration_label(c):
    """Human ratio label for a colorant volume-fraction c (colorant : white)."""
    if abs(c - 1.0) < 1e-9:
        return "Masstone"
    white_parts = (1.0 - c) / c
    return f"1:{white_parts:g}"


def _parse_concentrations(text):
    vals = [float(x) for x in text.split(",") if x.strip()]
    if len(vals) < 2:
        raise SystemExit("Error: --concentrations needs at least 2 steps (e.g. '1,0.5,0.25').")
    if abs(vals[0] - 1.0) > 1e-6:
        raise SystemExit("Error: first concentration must be 1.0 (the masstone).")
    if any(v <= 0 or v > 1 for v in vals):
        raise SystemExit("Error: concentrations must be in (0, 1].")
    return vals


def make_template_ramp(args):
    names = [n for n, _ in DEFAULT_PAINTS] if args.names is None else \
        [s.strip() for s in args.names.split(",") if s.strip()]
    concentrations = _parse_concentrations(args.concentrations)
    white_name = args.white_name
    cols = len(concentrations)
    rows = len(names)

    dpi = 150
    cell = int(1.6 * dpi)
    pad = int(0.35 * dpi)
    name_w = int(2.0 * dpi)
    top = int(1.0 * dpi)
    width = name_w + cols * (cell + pad) + pad
    height = top + rows * (cell + pad) + pad

    img = Image.new("RGB", (width, height), "white")
    draw = ImageDraw.Draw(img)
    title_font = _load_font(int(0.20 * dpi))
    label_font = _load_font(int(0.15 * dpi))

    draw.text((pad, int(0.2 * dpi)),
              "ChromaMatch Tint-Ramp Chart - mix each color with white by VOLUME",
              fill="black", font=title_font)
    draw.text((pad, int(0.5 * dpi)),
              "Columns = colorant:white ratio. White row: paint masstone only.",
              fill="black", font=label_font)

    for c, conc in enumerate(concentrations):
        x = name_w + c * (cell + pad)
        draw.text((x, top - int(0.28 * dpi)), _concentration_label(conc),
                  fill="black", font=label_font)

    for r, name in enumerate(names):
        y = top + r * (cell + pad)
        draw.text((pad, y + cell // 2), name, fill="black", font=label_font)
        for c in range(cols):
            x = name_w + c * (cell + pad)
            if name == white_name and c > 0:
                continue  # white only needs its masstone
            draw.rectangle([x, y, x + cell, y + cell], outline="black", width=3)

    out = args.out or "calibration_ramp_template.png"
    img.save(out)
    print(f"Wrote tint-ramp template: {out}")
    print(f"Rows (paints): {', '.join(names)}")
    print(f"Columns (ratios): {', '.join(_concentration_label(c) for c in concentrations)}")


def _fit_ks(concentrations, refl_row, kw, sw):
    """
    Solve two-constant K,S for one colorant from its tint ramp, per RGB channel.

    Single-constant identity:  K/S = (1-R)^2 / (2R).
    Mixture with white:         (cK_c + (1-c)K_w) / (cS_c + (1-c)S_w) = (K/S)_meas
    Rearranged it is linear in (K_c, S_c), so we least-squares fit across the ramp.
    """
    kc = np.zeros(3)
    sc = np.zeros(3)
    for ch in range(3):
        rows_a, rows_b = [], []
        for j, c in enumerate(concentrations):
            R = float(np.clip(refl_row[j, ch], 1e-6, 1.0))
            y = (1.0 - R) ** 2 / (2.0 * R)
            rows_a.append([c, -y * c])
            rows_b.append((1.0 - c) * (y * sw[ch] - kw[ch]))
        sol, *_ = np.linalg.lstsq(np.array(rows_a), np.array(rows_b), rcond=None)
        kc[ch] = max(0.0, float(sol[0]))
        sc[ch] = max(1e-6, float(sol[1]))
    return kc, sc


def sample_ramp(args):
    names = [n for n, _ in DEFAULT_PAINTS] if args.names is None else \
        [s.strip() for s in args.names.split(",") if s.strip()]
    weight_lookup = {n: w for n, w in DEFAULT_PAINTS}
    if args.weights:
        wlist = [float(w) for w in args.weights.split(",")]
        if len(wlist) != len(names):
            raise SystemExit("Error: --weights count must match --names count.")
        weight_lookup = {n: w for n, w in zip(names, wlist)}

    concentrations = _parse_concentrations(args.concentrations)
    white_name = args.white_name
    if white_name not in names:
        raise SystemExit(f"Error: white paint '{white_name}' is not in --names.")

    rows, cols = len(names), len(concentrations)
    bgr = cv2.imread(args.photo)
    if bgr is None:
        raise SystemExit(f"Error: could not read photo: {args.photo}")
    rgb = cv2.cvtColor(bgr, cv2.COLOR_BGR2RGB)

    gain = None
    if args.white_ref:
        rgb, gain = _white_balance(rgb, args.white_ref)

    cells, preview = _sample_cells(rgb, rows, cols, args.sample_frac)
    refl = np.clip(_srgb_to_linear(cells / 255.0), 1e-6, 1.0)  # rows x cols x 3

    # White is the scattering reference: S_w = 1, K_w from its masstone.
    wr = names.index(white_name)
    rw = refl[wr, 0]
    kw = (1.0 - rw) ** 2 / (2.0 * rw)
    sw = np.ones(3)

    database = {}
    database[white_name] = {
        "lab": _rgb_to_lab(cells[wr, 0]),
        "weight": float(weight_lookup.get(white_name, 1.0)),
        "K": [round(float(v), 6) for v in kw],
        "S": [round(float(v), 6) for v in sw],
    }
    print(f"  {white_name:22} (reference)  K={np.round(kw, 4).tolist()}  S=[1, 1, 1]")

    for r, name in enumerate(names):
        if name == white_name:
            continue
        kc, sc = _fit_ks(concentrations, refl[r], kw, sw)
        database[name] = {
            "lab": _rgb_to_lab(cells[r, 0]),
            "weight": float(weight_lookup.get(name, 1.0)),
            "K": [round(float(v), 6) for v in kc],
            "S": [round(float(v), 6) for v in sc],
        }
        print(f"  {name:22} K={np.round(kc, 3).tolist()}  S={np.round(sc, 3).tolist()}")

    out = args.out or "paint_database.json"
    with open(out, "w", encoding="utf-8") as fh:
        json.dump(database, fh, indent=2)
    print(f"\nWrote calibrated paint database (tint-ramp / two-constant): {out}")
    if gain is not None:
        print(f"Applied white balance gains (R,G,B): {tuple(round(float(g), 3) for g in gain)}")

    preview_path = args.preview or "calibration_preview.png"
    Image.fromarray(preview).save(preview_path)
    print(f"Wrote sampling preview (verify the boxes land on each swatch): {preview_path}")


def main():
    parser = argparse.ArgumentParser(
        description="ChromaMatch paint calibrator - extract real paint colors from a photo."
    )
    sub = parser.add_subparsers(dest="command", required=True)

    t = sub.add_parser("template", help="Generate a printable layout/order sheet.")
    t.add_argument("--names", default=None, help="Comma-separated paint names (in paint order).")
    t.add_argument("--rows", type=int, default=0, help="Grid rows (default 1).")
    t.add_argument("--cols", type=int, default=0, help="Grid columns (default = number of paints).")
    t.add_argument("--out", default=None, help="Output PNG (default calibration_template.png).")
    t.set_defaults(func=make_template)

    s = sub.add_parser("sample", help="Sample swatch colors from a cropped photo.")
    s.add_argument("photo", help="Photo cropped tightly to the painted swatch grid.")
    s.add_argument("--names", default=None, help="Comma-separated paint names (must match paint order).")
    s.add_argument("--weights", default=None, help="Comma-separated tinting-strength weights (optional).")
    s.add_argument("--rows", type=int, default=0, help="Grid rows (default 1).")
    s.add_argument("--cols", type=int, default=0, help="Grid columns (default = number of paints).")
    s.add_argument("--white-ref", default=None, dest="white_ref",
                   help="Optional crop of a neutral gray/white card for white balance.")
    s.add_argument("--sample-frac", type=float, default=0.4, dest="sample_frac",
                   help="Central fraction of each cell to sample (default 0.4).")
    s.add_argument("--out", default=None, help="Output JSON (default paint_database.json).")
    s.add_argument("--preview", default=None, help="Output preview PNG (default calibration_preview.png).")
    s.set_defaults(func=sample)

    tr = sub.add_parser("template-ramp", help="Printable tint-ramp layout sheet.")
    tr.add_argument("--names", default=None, help="Comma-separated paint names (rows, white first).")
    tr.add_argument("--white-name", default="Titanium White", dest="white_name",
                    help="Which paint is the white (default 'Titanium White').")
    tr.add_argument("--concentrations", default="1,0.5,0.25,0.125",
                    help="Colorant volume fractions per column (first must be 1.0).")
    tr.add_argument("--out", default=None, help="Output PNG (default calibration_ramp_template.png).")
    tr.set_defaults(func=make_template_ramp)

    sr = sub.add_parser("sample-ramp",
                        help="Fit two-constant K/S from a tint-ramp photo.")
    sr.add_argument("photo", help="Photo cropped to the tint-ramp grid.")
    sr.add_argument("--names", default=None, help="Comma-separated paint names (rows, white first).")
    sr.add_argument("--white-name", default="Titanium White", dest="white_name",
                    help="Which paint is the white (default 'Titanium White').")
    sr.add_argument("--weights", default=None, help="Comma-separated tinting-strength weights (optional).")
    sr.add_argument("--concentrations", default="1,0.5,0.25,0.125",
                    help="Colorant volume fractions per column (first must be 1.0).")
    sr.add_argument("--white-ref", default=None, dest="white_ref",
                    help="Optional crop of a neutral gray/white card for white balance.")
    sr.add_argument("--sample-frac", type=float, default=0.4, dest="sample_frac",
                    help="Central fraction of each cell to sample (default 0.4).")
    sr.add_argument("--out", default=None, help="Output JSON (default paint_database.json).")
    sr.add_argument("--preview", default=None, help="Output preview PNG (default calibration_preview.png).")
    sr.set_defaults(func=sample_ramp)

    args = parser.parse_args()
    args.func(args)


if __name__ == "__main__":
    main()
