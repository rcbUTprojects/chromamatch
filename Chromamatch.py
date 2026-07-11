#!/usr/bin/env python3
"""
ChromaMatch Artist Helper (CIELAB Split PDF & Organized Palette Edition)
Performs perceptual color clustering, sorts the color palette by family
(Blacks/Grays, Browns, Greens, Reds, Yellows, etc.) and lightness (dark to light),
computes physically-motivated paint recipes via Kubelka-Munk subtractive mixing,
and exports a set of PDFs:
1. A standard A4 Palette & Mixing Recipe Companion.
2. An A4 Painting Prep sheet (block-in order, mix quantities, outline priority).
3. A 1:1 scale Original reference grid (duplicated).
4. A 1:1 scale Posterized reference map.
5. A 1:1 scale pack of per-color Outline plates.
6. An A4 Focal-region report (face/skin palette usage vs whole canvas).
7. A 1:1 scale Value & Notan study (grayscale value map + 3- and 5-value notan).
8. A 1:1 scale Temperature map (warm/cool tint + warm/neutral/cool zones).
9. A 1:1 scale Edge map (lost-and-found edges + hard-edges plate).
10. Optional styled studies, style comparison contact sheet, printer tiles, and assembly guide.
"""

import argparse
import json
import os
import re
import sys
from itertools import combinations
from math import comb
import cv2
import numpy as np
from sklearn.cluster import KMeans
from scipy.optimize import minimize
from PIL import Image, ImageDraw, ImageFont
from reportlab.lib.pagesizes import A4, letter
from reportlab.pdfgen import canvas
from reportlab.lib import colors

# --- USER DEFINED PHYSICAL DATABASE ---
# Mark Carder / Geneva limited palette (drawmixpaint.com). LAB values are the
# masstone (full-strength) colors of each tube in the pipeline's CIELAB space.
PAINT_DATABASE = {
    "Titanium White":       {"lab": [98,   0,   0], "weight": 1.4},
    "Burnt Umber":          {"lab": [23,  22,  10], "weight": 0.8},
    "French Ultramarine":   {"lab": [13,  43, -59], "weight": 1.0},
    "Cadmium Yellow":       {"lab": [88, -10,  87], "weight": 1.1},
    "Alizarin Crimson":     {"lab": [23,  40,  18], "weight": 1.3}
}

# If a calibration file produced by calibrate_paints.py sits next to this
# script, it is loaded automatically (overridable with --paint-db).
DEFAULT_PAINT_DB_FILE = "paint_database.json"
DEFAULT_STYLES_FILE = "styles.json"
OUTPUT_DIR = "output"

# Style profiles reshape posterized regions and outline edges; palette/recipes stay fixed.
# edge_keep_percentile: strength percentile cutoff (higher = fewer edges kept).
STYLE_PROFILES = {
    "sargent": {
        "display_name": "Sargent",
        "value_bands": 5,
        "merge_value_threshold": 12.0,
        "edge_keep_percentile": 70.0,
        "shadow_l_threshold": 45.0,
        "shadow_edge_extra_percentile": 18.0,
        "focal_face_percentile_relief": 22.0,
    },
    "zorn": {
        "display_name": "Zorn",
        "value_bands": 4,
        "merge_value_threshold": 18.0,
        "merge_all_same_band": True,
        "edge_keep_percentile": 75.0,
        "shadow_l_threshold": 48.0,
        "shadow_edge_extra_percentile": 22.0,
        "focal_face_percentile_relief": 18.0,
    },
    "rembrandt": {
        "display_name": "Rembrandt",
        "value_bands": 4,
        "merge_value_threshold": 10.0,
        "dark_band_merge_bonus": 10.0,
        "edge_keep_percentile": 55.0,
        "shadow_l_threshold": 50.0,
        "shadow_edge_extra_percentile": 28.0,
        "focal_face_percentile_relief": 20.0,
    },
    "vermeer": {
        "display_name": "Vermeer",
        "value_bands": 6,
        "merge_value_threshold": 8.0,
        "edge_keep_percentile": 72.0,
        "global_edge_extra_percentile": 8.0,
        "shadow_l_threshold": 42.0,
        "shadow_edge_extra_percentile": 12.0,
        "focal_face_percentile_relief": 15.0,
    },
    "velazquez": {
        "display_name": "Velazquez",
        "value_bands": 5,
        "merge_value_threshold": 16.0,
        "merge_all_same_band": True,
        "edge_keep_percentile": 80.0,
        "shadow_l_threshold": 46.0,
        "shadow_edge_extra_percentile": 25.0,
        "focal_face_percentile_relief": 28.0,
        "peripheral_edge_extra_percentile": 12.0,
    },
    "caravaggio": {
        "display_name": "Caravaggio",
        "value_bands": 3,
        "merge_value_threshold": 15.0,
        "merge_all_same_band": True,
        "edge_keep_percentile": 60.0,
        "shadow_l_threshold": 52.0,
        "shadow_edge_extra_percentile": 32.0,
        "focal_face_percentile_relief": 18.0,
    },
    "fechin": {
        "display_name": "Fechin",
        "value_bands": 5,
        "merge_value_threshold": 7.0,
        "edge_keep_percentile": 45.0,
        "shadow_l_threshold": 45.0,
        "shadow_edge_extra_percentile": 15.0,
        "focal_face_percentile_relief": 25.0,
        "lit_l_threshold": 55.0,
        "lit_edge_percentile_relief": 18.0,
    },
    "hals": {
        "display_name": "Hals",
        "value_bands": 4,
        "merge_value_threshold": 11.0,
        "edge_keep_percentile": 70.0,
        "shadow_l_threshold": 44.0,
        "shadow_edge_extra_percentile": 14.0,
        "focal_face_percentile_relief": 25.0,
    },
    "bouguereau": {
        "display_name": "Bouguereau",
        "value_bands": 7,
        "merge_value_threshold": 5.0,
        "edge_keep_percentile": 85.0,
        "global_edge_extra_percentile": 10.0,
        "shadow_l_threshold": 40.0,
        "shadow_edge_extra_percentile": 8.0,
        "focal_face_percentile_relief": 10.0,
    },
    "repin": {
        "display_name": "Repin",
        "value_bands": 5,
        "merge_value_threshold": 10.0,
        "edge_keep_percentile": 60.0,
        "shadow_l_threshold": 45.0,
        "shadow_edge_extra_percentile": 18.0,
        "focal_face_percentile_relief": 18.0,
    },
    "titian": {
        "display_name": "Titian",
        "value_bands": 5,
        "merge_value_threshold": 10.0,
        "edge_keep_percentile": 65.0,
        "shadow_l_threshold": 44.0,
        "shadow_edge_extra_percentile": 14.0,
        "focal_face_percentile_relief": 16.0,
        "temperature_push": 0.35,
    },
    "van-gogh": {
        "display_name": "Van Gogh",
        "value_bands": 6,
        "merge_value_threshold": 6.0,
        "edge_keep_percentile": 40.0,
        "shadow_l_threshold": 40.0,
        "shadow_edge_extra_percentile": 8.0,
        "focal_face_percentile_relief": 12.0,
    },
    "degas": {
        "display_name": "Degas",
        "value_bands": 4,
        "merge_value_threshold": 13.0,
        "edge_keep_percentile": 60.0,
        "shadow_l_threshold": 45.0,
        "shadow_edge_extra_percentile": 12.0,
        "focal_face_percentile_relief": 15.0,
        "silhouette_edge_boost": True,
    },
    "toulouse-lautrec": {
        "display_name": "Toulouse-Lautrec",
        "value_bands": 4,
        "merge_value_threshold": 20.0,
        "merge_all_same_band": True,
        "cross_band_merge_threshold": 10.0,
        "edge_keep_percentile": 50.0,
        "shadow_l_threshold": 42.0,
        "shadow_edge_extra_percentile": 10.0,
        "focal_face_percentile_relief": 10.0,
    },
}

_BUILTIN_STYLE_PROFILES = STYLE_PROFILES.copy()


def refresh_style_choices():
    """Rebuild CLI style choices after loading custom profiles."""
    global STYLE_CHOICES
    STYLE_CHOICES = ["none", "all"] + sorted(STYLE_PROFILES.keys())


refresh_style_choices()

TOTAL_STEPS = 11
PREP_PAINT_ML_PER_SQIN = 0.12  # rough block-in pool scaling (ml per sq in, all colours)
PRINTER_FORMATS = {"letter": letter, "a4": A4}
DEFAULT_OUTPUT_FILES = {
    "out_palette": "chromamatch_palette.pdf",
    "out_prep": "chromamatch_prep.pdf",
    "out_canvas_original": "chromamatch_canvas_original.pdf",
    "out_canvas_posterized": "chromamatch_canvas_posterized.pdf",
    "out_canvas_outlines": "chromamatch_canvas_outlines.pdf",
    "out_canvas_original_image": "chromamatch_canvas_original.png",
    "out_canvas_posterized_image": "chromamatch_canvas_posterized.png",
    "out_canvas_outlines_image": "chromamatch_canvas_outlines.png",
    "out_value_study": "chromamatch_value_study.pdf",
    "out_temperature": "chromamatch_temperature.pdf",
    "out_edge_map": "chromamatch_edge_map.pdf",
    "out_assembly_guide": "chromamatch_assembly_guide.pdf",
    "out_focal_report": "chromamatch_focal_report.pdf",
    "out_style_compare": "chromamatch_style_compare.pdf",
}


def _sanitize_project_name(name):
    return re.sub(r"[^A-Za-z0-9._-]+", "_", str(name)).strip("_") or "run"


def resolve_output_dir(project=None):
    if project:
        return os.path.join(OUTPUT_DIR, _sanitize_project_name(project))
    return OUTPUT_DIR


def apply_project_to_output_paths(args):
    """Route default output filenames into output/<project>/ when --project is set."""
    out_root = resolve_output_dir(args.project)
    os.makedirs(out_root, exist_ok=True)
    for attr, basename in DEFAULT_OUTPUT_FILES.items():
        path = getattr(args, attr, None)
        if not path:
            continue
        default_path = os.path.join(OUTPUT_DIR, basename)
        if path == default_path or os.path.basename(path) == basename:
            setattr(args, attr, os.path.join(out_root, basename))


def scale_style_profile(profile, strength):
    """
    Scale a style profile by strength in [0, 1].
    At 0 the styled pass is skipped; at 1 the full profile applies.
    """
    if strength >= 1.0:
        return dict(profile)
    if strength <= 0.0:
        return None

    s = float(strength)
    scaled = dict(profile)
    max_bands = 12
    target_bands = int(profile.get("value_bands", 5))
    scaled["value_bands"] = int(round(max_bands - (max_bands - target_bands) * s))

    for key in (
        "merge_value_threshold", "dark_band_merge_bonus",
        "global_edge_extra_percentile", "shadow_edge_extra_percentile",
        "focal_face_percentile_relief", "peripheral_edge_extra_percentile",
        "lit_edge_percentile_relief", "temperature_push",
    ):
        if key in profile:
            scaled[key] = float(profile[key]) * s

    scaled["edge_keep_percentile"] = float(profile.get("edge_keep_percentile", 70.0)) * s

    if profile.get("merge_all_same_band"):
        scaled["merge_all_same_band"] = s >= 0.35
    if profile.get("cross_band_merge_threshold") is not None:
        scaled["cross_band_merge_threshold"] = float(profile["cross_band_merge_threshold"]) * s
    if profile.get("silhouette_edge_boost"):
        scaled["silhouette_edge_boost"] = s >= 0.4

    return scaled


def get_style_profile(style_name):
    """Return a style profile dict, or None when style is disabled."""
    if not style_name or style_name in ("none", "all"):
        return None
    key = style_name.lower()
    if key not in STYLE_PROFILES:
        raise ValueError(f"Unknown style '{style_name}'. Available: {', '.join(STYLE_PROFILES)}")
    return STYLE_PROFILES[key]


def resolve_style_list(style_name):
    """Return style slugs to render; empty when styles are off."""
    if not style_name or style_name == "none":
        return []
    if style_name == "all":
        return sorted(STYLE_PROFILES.keys())
    return [style_name.lower()]


_STYLE_NUMERIC_KEYS = {
    "value_bands", "merge_value_threshold", "edge_keep_percentile",
    "shadow_l_threshold", "shadow_edge_extra_percentile", "focal_face_percentile_relief",
    "dark_band_merge_bonus", "global_edge_extra_percentile", "peripheral_edge_extra_percentile",
    "lit_l_threshold", "lit_edge_percentile_relief", "cross_band_merge_threshold",
    "temperature_push",
}


def _validate_style_profile(profile, slug):
    """Normalize and validate one style profile entry from JSON."""
    if not isinstance(profile, dict):
        raise ValueError(f"Style '{slug}' must be a JSON object.")
    cleaned = dict(profile)
    if "display_name" not in cleaned:
        cleaned["display_name"] = slug.replace("-", " ").title()
    if "value_bands" not in cleaned:
        cleaned["value_bands"] = 5
    if "merge_value_threshold" not in cleaned:
        cleaned["merge_value_threshold"] = 12.0
    if "edge_keep_percentile" not in cleaned:
        cleaned["edge_keep_percentile"] = 70.0
    for key in _STYLE_NUMERIC_KEYS:
        if key in cleaned:
            cleaned[key] = float(cleaned[key]) if key != "value_bands" else int(cleaned[key])
    for key in ("merge_all_same_band", "silhouette_edge_boost"):
        if key in cleaned:
            cleaned[key] = bool(cleaned[key])
    return cleaned


def load_style_profiles(path):
    """Load/override style profiles from a JSON file (e.g. styles.json)."""
    with open(path, "r", encoding="utf-8") as fh:
        data = json.load(fh)
    if not isinstance(data, dict) or not data:
        raise ValueError("Style profiles file must be a non-empty JSON object.")
    for key, profile in data.items():
        slug = str(key).lower().strip()
        STYLE_PROFILES[slug] = _validate_style_profile(profile, slug)
    refresh_style_choices()
    return STYLE_PROFILES


def _lab_rows_to_rgb(lab_rows):
    """Convert palette LAB rows to display RGB uint8."""
    batch = np.asarray(lab_rows, dtype=np.float32).reshape(1, -1, 3)
    rgb = cv2.cvtColor(batch, cv2.COLOR_LAB2RGB)[0]
    return (np.clip(rgb, 0, 1) * 255).astype(np.uint8)


def _temperature_push_lab(palette_lab, push):
    """Shift palette warmth in LAB. Positive push = warmer (Titian-style)."""
    if not push:
        return np.asarray(palette_lab, dtype=np.float32)
    lab = np.asarray(palette_lab, dtype=np.float32).copy()
    lab[:, 1] = np.clip(lab[:, 1] + push * 2.5, -128.0, 127.0)
    lab[:, 2] = np.clip(lab[:, 2] + push * 6.0, -128.0, 127.0)
    return lab


def print_color_profile_warnings(image_path, palette_lab, recipes):
    """Print display/print gamut cautions for the source photo and palette."""
    warnings = []
    try:
        with Image.open(image_path) as im:
            if im.info.get("icc_profile"):
                warnings.append(
                    "Source image embeds an ICC profile. ChromaMatch clusters decoded RGB "
                    "pixels — colours may differ on unmanaged or wide-gamut displays."
                )
            else:
                warnings.append(
                    "Source image has no embedded ICC profile; assuming sRGB. "
                    "Reference prints may not match your monitor without color management."
                )
    except OSError:
        pass

    poor = sum(1 for r in recipes if r.get("delta_e", 0) >= 7.0)
    fair = sum(1 for r in recipes if 4.0 <= r.get("delta_e", 0) < 7.0)
    if poor:
        warnings.append(
            f"{poor} palette colour(s) have poor paint matches (dE >= 7). "
            "Calibrate with calibrate_paints.py or reduce -k."
        )
    elif fair:
        warnings.append(
            f"{fair} palette colour(s) have only fair paint matches (dE 4-7). "
            "Consider calibration for print-critical work."
        )

    chroma = np.hypot(palette_lab[:, 1], palette_lab[:, 2])
    if float(np.max(chroma)) > 55.0:
        warnings.append(
            "Palette includes high-chroma colours that may exceed home-printer gamut; "
            "verify mixes on canvas under your studio lighting."
        )

    if warnings:
        print("Color profile / gamut notes:")
        for note in warnings:
            print(f"  ! {note}")


def _ensure_parent_dir(path):
    """Create the parent directory for a file path if needed."""
    parent = os.path.dirname(path)
    if parent:
        os.makedirs(parent, exist_ok=True)


def load_paint_database(path):
    """Load a calibrated paint database (JSON) and replace PAINT_DATABASE in place."""
    with open(path, "r", encoding="utf-8") as fh:
        data = json.load(fh)

    if not isinstance(data, dict) or not data:
        raise ValueError("Paint database must be a non-empty JSON object.")

    cleaned = {}
    for name, entry in data.items():
        lab = entry.get("lab")
        if not (isinstance(lab, (list, tuple)) and len(lab) == 3):
            raise ValueError(f"Paint '{name}' must have a 3-value 'lab' list.")
        weight = float(entry.get("weight", 1.0))
        cleaned[name] = {"lab": [float(c) for c in lab], "weight": weight}

        # Optional two-constant Kubelka-Munk coefficients (per RGB channel).
        has_k = "K" in entry
        has_s = "S" in entry
        if has_k and has_s:
            k_vals, s_vals = entry["K"], entry["S"]
            if not (isinstance(k_vals, (list, tuple)) and len(k_vals) == 3
                    and isinstance(s_vals, (list, tuple)) and len(s_vals) == 3):
                raise ValueError(f"Paint '{name}' K/S must each be 3-value lists.")
            cleaned[name]["K"] = [max(0.0, float(c)) for c in k_vals]
            cleaned[name]["S"] = [max(1e-6, float(c)) for c in s_vals]
        elif has_k or has_s:
            raise ValueError(
                f"Paint '{name}' must include both 'K' and 'S' for two-constant mixing, or neither."
            )

    # Mutate in place so existing references (e.g. default args) see the update.
    PAINT_DATABASE.clear()
    PAINT_DATABASE.update(cleaned)
    return PAINT_DATABASE


# --- Kubelka-Munk subtractive mixing helpers ---
# Real paint mixes subtractively and non-linearly, so we model each pigment's
# reflectance, convert to a Kubelka-Munk K/S ratio, blend in K/S space, then
# invert back to reflectance. This predicts the darkening/muddying that a naive
# linear average in LAB cannot.

def _srgb_to_linear(srgb):
    srgb = np.clip(srgb, 0.0, 1.0)
    return np.where(srgb <= 0.04045, srgb / 12.92, ((srgb + 0.055) / 1.055) ** 2.4)


def _linear_to_srgb(linear):
    linear = np.clip(linear, 0.0, 1.0)
    return np.where(linear <= 0.0031308, linear * 12.92, 1.055 * (linear ** (1.0 / 2.4)) - 0.055)


def lab_to_linear_reflectance(lab_rows):
    """Convert rows of CIELAB values to linear-light RGB reflectance in (0, 1]."""
    lab = np.asarray(lab_rows, dtype=np.float32).reshape(1, -1, 3)
    srgb = cv2.cvtColor(lab, cv2.COLOR_LAB2RGB)[0].astype(np.float64)
    linear = _srgb_to_linear(srgb)
    return np.clip(linear, 1e-6, 1.0)


def linear_reflectance_to_lab(linear_rows):
    """Convert linear-light RGB reflectance rows back to CIELAB."""
    srgb = _linear_to_srgb(np.asarray(linear_rows, dtype=np.float32))
    srgb = np.clip(srgb, 0.0, 1.0).astype(np.float32).reshape(1, -1, 3)
    return cv2.cvtColor(srgb, cv2.COLOR_RGB2LAB)[0]


_D65_WHITE = np.array([0.95047, 1.0, 1.08883])
_RGB_TO_XYZ = np.array([
    [0.4124564, 0.3575761, 0.1804375],
    [0.2126729, 0.7151522, 0.0721750],
    [0.0193339, 0.1191920, 0.9503041],
])


def _linear_rgb_to_lab64(linear_rgb):
    """float64 linear-RGB -> CIELAB (D65). Accepts a single (3,) row or a batch (M, 3)."""
    rgb = np.clip(np.asarray(linear_rgb, dtype=np.float64), 0.0, 1.0)
    single = rgb.ndim == 1
    rgb2 = np.atleast_2d(rgb)
    xyz = rgb2 @ _RGB_TO_XYZ.T
    t = xyz / _D65_WHITE
    f = np.where(t > 0.008856, np.cbrt(t), 7.787 * t + 16.0 / 116.0)
    lab = np.empty_like(xyz)
    lab[:, 0] = 116.0 * f[:, 1] - 16.0
    lab[:, 1] = 500.0 * (f[:, 0] - f[:, 1])
    lab[:, 2] = 200.0 * (f[:, 1] - f[:, 2])
    return lab[0] if single else lab


def _simplex_compositions(n_parts, q):
    """All volume-fraction vectors on the n-simplex using integer steps of 1/q."""
    rows = []
    for bars in combinations(range(q + n_parts - 1), n_parts - 1):
        prev = -1
        parts = []
        for b in bars:
            parts.append(b - prev - 1)
            prev = b
        parts.append(q + n_parts - 1 - prev - 1)
        rows.append(parts)
    return np.array(rows, dtype=np.float64) / q


def reflectance_to_ks(reflectance):
    r = np.clip(reflectance, 1e-6, 1.0)
    return ((1.0 - r) ** 2) / (2.0 * r)


def ks_to_reflectance(ks):
    ks = np.maximum(ks, 0.0)
    return 1.0 + ks - np.sqrt(ks * ks + 2.0 * ks)


def delta_e_2000(lab1, lab2):
    """Perceptual color difference (CIEDE2000) between two CIELAB colors."""
    L1, a1, b1 = (float(v) for v in lab1)
    L2, a2, b2 = (float(v) for v in lab2)

    C1 = np.hypot(a1, b1)
    C2 = np.hypot(a2, b2)
    avg_C = (C1 + C2) / 2.0
    G = 0.5 * (1.0 - np.sqrt(avg_C ** 7 / (avg_C ** 7 + 25.0 ** 7)))

    a1p = (1.0 + G) * a1
    a2p = (1.0 + G) * a2
    C1p = np.hypot(a1p, b1)
    C2p = np.hypot(a2p, b2)

    h1p = np.degrees(np.arctan2(b1, a1p)) % 360.0
    h2p = np.degrees(np.arctan2(b2, a2p)) % 360.0

    dLp = L2 - L1
    dCp = C2p - C1p

    if C1p * C2p == 0:
        dhp = 0.0
    else:
        dhp = h2p - h1p
        if dhp > 180.0:
            dhp -= 360.0
        elif dhp < -180.0:
            dhp += 360.0
    dHp = 2.0 * np.sqrt(C1p * C2p) * np.sin(np.radians(dhp) / 2.0)

    avg_Lp = (L1 + L2) / 2.0
    avg_Cp = (C1p + C2p) / 2.0
    if C1p * C2p == 0:
        avg_hp = h1p + h2p
    elif abs(h1p - h2p) > 180.0:
        avg_hp = (h1p + h2p + 360.0) / 2.0
    else:
        avg_hp = (h1p + h2p) / 2.0

    T = (1.0
         - 0.17 * np.cos(np.radians(avg_hp - 30.0))
         + 0.24 * np.cos(np.radians(2.0 * avg_hp))
         + 0.32 * np.cos(np.radians(3.0 * avg_hp + 6.0))
         - 0.20 * np.cos(np.radians(4.0 * avg_hp - 63.0)))

    delta_theta = 30.0 * np.exp(-(((avg_hp - 275.0) / 25.0) ** 2))
    Rc = 2.0 * np.sqrt(avg_Cp ** 7 / (avg_Cp ** 7 + 25.0 ** 7))
    Sl = 1.0 + (0.015 * (avg_Lp - 50.0) ** 2) / np.sqrt(20.0 + (avg_Lp - 50.0) ** 2)
    Sc = 1.0 + 0.045 * avg_Cp
    Sh = 1.0 + 0.015 * avg_Cp * T
    Rt = -np.sin(np.radians(2.0 * delta_theta)) * Rc

    return float(np.sqrt(
        (dLp / Sl) ** 2 + (dCp / Sc) ** 2 + (dHp / Sh) ** 2
        + Rt * (dCp / Sc) * (dHp / Sh)
    ))


def match_quality(delta_e):
    """Map a CIEDE2000 value to a human label and display color."""
    if not np.isfinite(delta_e):
        return "out of gamut", "#c00000"
    if delta_e < 2.0:
        return "excellent", "#1a7f37"
    if delta_e < 4.0:
        return "good", "#1a7f37"
    if delta_e < 7.0:
        return "fair", "#b06f00"
    return "poor", "#c00000"


def _identify_white_name(paint_db):
    """Find the palette's white (by name, else the lightest near-neutral paint)."""
    for name in paint_db:
        if "white" in name.lower():
            return name
    best, best_score = None, -1e9
    for name, entry in paint_db.items():
        lab = entry["lab"]
        score = lab[0] - float(np.hypot(lab[1], lab[2]))  # bright + neutral
        if score > best_score:
            best, best_score = name, score
    return best


def format_mix_with_white(recipe, white_name):
    """
    Recast a recipe as a chromatic *base mix* plus a *white tinting ratio*, the
    way painters actually work (mix the mother color, then tint to value).

    Returns (base_mix, white_info) where base_mix is the non-white pigments
    re-normalized to 100%, and white_info is (white_pct, ratio) with ratio = the
    parts of white per 1 part base mix (or None when there is no white to add).
    """
    if white_name not in recipe:
        return dict(recipe), None
    white_pct = recipe[white_name]
    base = {k: v for k, v in recipe.items() if k != white_name}
    base_sum = sum(base.values())
    if base_sum <= 0:
        return {white_name: 100}, None  # effectively pure white
    base_mix = {k: int(round(v * 100.0 / base_sum)) for k, v in base.items()}
    ratio = white_pct / base_sum
    return base_mix, (white_pct, ratio)


def _build_mixing_model(paint_db, names):
    """
    Decide which Kubelka-Munk model to use.

    If every paint carries calibrated absorption (K) and scattering (S) arrays,
    use the accurate *two-constant* model (K and S mix independently, which
    reproduces white tinting and muted neutrals). Otherwise fall back to the
    *single-constant* model derived from each paint's masstone color.
    """
    if all("K" in paint_db[n] and "S" in paint_db[n] for n in names):
        K = np.array([paint_db[n]["K"] for n in names], dtype=np.float64)
        S = np.maximum(np.array([paint_db[n]["S"] for n in names], dtype=np.float64), 1e-6)
        return "two-constant", K, S

    lab_matrix = np.array([paint_db[n]["lab"] for n in names], dtype=np.float32)
    ks_matrix = reflectance_to_ks(lab_to_linear_reflectance(lab_matrix)).astype(np.float64)
    return "single-constant", ks_matrix, None


def calculate_paint_recipe(target_lab, paint_db=PAINT_DATABASE):
    names = list(paint_db.keys())
    weights = np.array([paint_db[name]["weight"] for name in names])
    num_paints = len(names)

    model_kind, mat_a, mat_b = _build_mixing_model(paint_db, names)

    def mix_lab(volume_fractions):
        eff = volume_fractions * weights
        totals = eff.sum(axis=-1, keepdims=True)
        totals = np.where(totals <= 0, 1.0, totals)
        p = eff / totals
        if model_kind == "two-constant":
            ks = (p @ mat_a) / (p @ mat_b)
        else:
            ks = p @ mat_a
        return _linear_rgb_to_lab64(ks_to_reflectance(ks))

    def objective(v):
        if np.sum(v * weights) <= 0:
            return 1e6
        return float(np.sum((mix_lab(v) - target_lab) ** 2))

    constraints = ({'type': 'eq', 'fun': lambda v: np.sum(v) - 1.0})
    bounds = [(0.0, 1.0) for _ in range(num_paints)]

    # The subtractive (KM) objective is multimodal, so gradient descent alone
    # gets trapped on pure-pigment vertices. Seed with a coarse global search
    # over the composition simplex, then refine the best seed with SLSQP.
    q = 10
    while num_paints > 1 and comb(q + num_paints - 1, num_paints - 1) > 4000 and q > 2:
        q -= 1
    grid = _simplex_compositions(num_paints, q)
    grid_labs = mix_lab(grid)
    grid_d2 = np.sum((grid_labs - target_lab) ** 2, axis=1)
    seed = grid[int(np.argmin(grid_d2))]

    best_x = seed
    best_val = float(np.min(grid_d2))
    for x0 in (seed, np.ones(num_paints) / num_paints):
        result = minimize(
            objective, x0, method='SLSQP', bounds=bounds, constraints=constraints,
            options={'maxiter': 300, 'ftol': 1e-10},
        )
        candidate = np.clip(result.x, 0.0, 1.0)
        total = candidate.sum()
        if total <= 0:
            continue
        candidate = candidate / total
        val = objective(candidate)
        if val < best_val:
            best_val = val
            best_x = candidate

    recipe = {}
    if best_x is None:
        recipe["No match found"] = 100
        return recipe, float('inf')

    scaled = best_x * 100
    floored = np.floor(scaled).astype(int)
    remainder = 100 - floored.sum()
    if remainder > 0:
        order = np.argsort(-(scaled - floored))
        for i in order[:remainder]:
            floored[i] += 1
    for idx, percentage in enumerate(floored):
        if percentage >= 1:
            recipe[names[idx]] = int(percentage)

    # Score how closely the (rounded) mix actually reproduces the target.
    final_lab = mix_lab(floored.astype(np.float64) / 100.0)
    delta_e = delta_e_2000(final_lab, np.asarray(target_lab, dtype=np.float64))

    return recipe, delta_e


def get_color_sort_key(rgb, lab):
    """
    Heuristic classifier to sort colors into intuitive art families,
    and sort from dark to light (using LAB lightness) within each family.
    Order: Grayscales -> Brown -> Greens -> Reds -> Oranges -> Yellows -> Blues -> Purples
    """

    # Convert single RGB pixel to HSV to assist with hue/saturation classification
    hsv = cv2.cvtColor(np.uint8([[rgb]]), cv2.COLOR_RGB2HSV)[0][0]
    h, s, v = hsv[0], hsv[1], hsv[2]
    l_val = lab[0] # Lightness coordinate from CIELAB (0 = Blacj, 100 = White)

    # Classify into families

    if s < 38 or v < 35:
        group_idx = 0 # Achomatic / Grayscale / White
    elif 10 <= h <= 45 and v < 145:
        group_idx = 1 # Browns
    elif 65 <= h <= 165:
        group_idx = 2 # Greens
    elif h < 15 or h > 330:
        group_idx = 3 # Reds
    elif 15 <= h <= 45:
        group_idx = 4 # Oranges
    elif 45 <= h <= 65:
        group_idx = 5 # Yellows
    elif 165 <= h <= 244:
        group_idx = 6 # Blues
    else:
        group_idx = 7 # Purples
    
    return (group_idx, l_val)


def get_hue_name(rgb, lab):
    """Return a descriptive paint-style name from RGB and CIELAB values."""
    hsv = cv2.cvtColor(np.uint8([[rgb]]), cv2.COLOR_RGB2HSV)[0][0]
    h, s, v = int(hsv[0]), int(hsv[1]), int(hsv[2])
    l_val = float(lab[0])

    if s < 38 or v < 35:
        if l_val < 15:
            return "Black"
        if l_val < 30:
            return "Charcoal"
        if l_val < 45:
            return "Dark Gray"
        if l_val < 60:
            return "Gray"
        if l_val < 75:
            return "Light Gray"
        if l_val < 88:
            return "Silver"
        return "White"

    if 10 <= h <= 45 and v < 145:
        warm = h < 25
        if l_val < 22:
            return "Espresso" if warm else "Dark Umber"
        if l_val < 32:
            return "Chocolate" if warm else "Umber"
        if l_val < 42:
            return "Dark Brown" if warm else "Olive Brown"
        if l_val < 52:
            return "Sienna" if warm else "Khaki"
        if l_val < 62:
            return "Tan" if warm else "Taupe"
        if l_val < 72:
            return "Sand" if warm else "Fawn"
        return "Beige" if warm else "Cream"

    if l_val >= 88:
        light = "Pale"
    elif l_val >= 72:
        light = "Light"
    elif l_val >= 55:
        light = ""
    elif l_val >= 40:
        light = "Medium"
    elif l_val >= 25:
        light = "Dark"
    else:
        light = "Deep"

    if h < 8 or h >= 165:
        hue = "Red"
    elif h < 16:
        hue = "Scarlet"
    elif h < 25:
        hue = "Orange"
    elif h < 35:
        hue = "Amber"
    elif h < 45:
        hue = "Yellow"
    elif h < 55:
        hue = "Chartreuse"
    elif h < 75:
        hue = "Green"
    elif h < 95:
        hue = "Teal"
    elif h < 115:
        hue = "Cyan"
    elif h < 135:
        hue = "Blue"
    elif h < 150:
        hue = "Violet"
    else:
        hue = "Magenta"

    return f"{light} {hue}".strip()


def assign_palette_names(palette_rgb, palette_lab):
    """Assign unique hue-based names to each palette swatch."""
    names = []
    used = set()
    for rgb, lab in zip(palette_rgb, palette_lab):
        base = get_hue_name(rgb, lab)
        if base not in used:
            name = base
        else:
            hsv = cv2.cvtColor(np.uint8([[rgb]]), cv2.COLOR_RGB2HSV)[0][0]
            s = int(hsv[1])
            qualifiers = ["Rich", "Muted", "Soft"]
            if s < 80:
                qualifiers = ["Muted", "Soft", "Dusty"]
            elif s > 160:
                qualifiers = ["Rich", "Vivid", "Bold"]
            name = None
            for qualifier in qualifiers:
                if base.startswith(qualifier):
                    continue
                candidate = f"{qualifier} {base}"
                if candidate not in used:
                    name = candidate
                    break
            if name is None:
                suffix = 2
                while f"{base} ({suffix})" in used:
                    suffix += 1
                name = f"{base} ({suffix})"
        used.add(name)
        names.append(name)
    return names


def _skin_mask(img_rgb):
    """Boolean mask of likely skin pixels using YCrCb thresholds (all skin tones)."""
    ycrcb = cv2.cvtColor(img_rgb, cv2.COLOR_RGB2YCrCb)
    cr = ycrcb[:, :, 1].astype(np.int16)
    cb = ycrcb[:, :, 2].astype(np.int16)
    return (cr >= 133) & (cr <= 173) & (cb >= 77) & (cb <= 127)


def compute_pixel_weights(img_rgb, face_weight):
    """
    Per-pixel clustering weights that emphasize facial skin so k-means spends
    more palette colors on subtle skin transitions. Returns (flat_weights, info).
    """
    h, w, _ = img_rgb.shape
    weights = np.ones((h, w), dtype=np.float64)
    if face_weight <= 1.0:
        return weights.reshape(-1), "uniform (portrait emphasis off)"

    gray = cv2.cvtColor(img_rgb, cv2.COLOR_RGB2GRAY)
    cascade_path = cv2.data.haarcascades + "haarcascade_frontalface_default.xml"
    cascade = cv2.CascadeClassifier(cascade_path)
    faces = []
    if not cascade.empty():
        faces = cascade.detectMultiScale(gray, scaleFactor=1.1, minNeighbors=5,
                                         minSize=(max(20, w // 12), max(20, h // 12)))

    if len(faces) == 0:
        return weights.reshape(-1), "no face detected (uniform weighting)"

    skin = _skin_mask(img_rgb)
    face_region = np.zeros((h, w), dtype=bool)
    for (fx, fy, fw, fh) in faces:
        # Expand the box a little to include jaw/neck skin transitions.
        pad_x, pad_y = int(fw * 0.10), int(fh * 0.15)
        x0, y0 = max(0, fx - pad_x), max(0, fy - pad_y)
        x1, y1 = min(w, fx + fw + pad_x), min(h, fy + fh + pad_y)
        face_region[y0:y1, x0:x1] = True

    emphasis = face_region & skin
    if not emphasis.any():
        # Skin detection found nothing usable; fall back to the whole face box.
        emphasis = face_region
    weights[emphasis] = face_weight
    pct = 100.0 * emphasis.sum() / (h * w)
    return weights.reshape(-1), f"{len(faces)} face(s), weighting {pct:.1f}% skin x{face_weight:g}"


def white_balance_image(img_rgb, mode="none", ref_path=None):
    """
    Color-manage the source photo so recipes aren't built on a color cast.

    - ref_path: crop of a neutral gray/white card shot in the same light; its
      median is forced neutral (most accurate).
    - mode 'gray-world': assume the scene averages to neutral gray.
    Returns (balanced_rgb, gain) where gain is None if no correction applied.
    """
    if ref_path:
        ref = cv2.imread(ref_path)
        if ref is None:
            print(f"Error: could not read white-balance reference: {ref_path}")
            sys.exit(1)
        ref_rgb = cv2.cvtColor(ref, cv2.COLOR_BGR2RGB)
        med = np.median(ref_rgb.reshape(-1, 3).astype(np.float32), axis=0)
        if np.any(med <= 0):
            print("Warning: white-balance reference too dark; skipping correction.")
            return img_rgb, None
        gain = float(np.mean(med)) / med
    elif mode == "gray-world":
        means = img_rgb.reshape(-1, 3).astype(np.float32).mean(axis=0)
        gain = float(np.mean(means)) / np.maximum(means, 1e-6)
    else:
        return img_rgb, None

    balanced = np.clip(img_rgb.astype(np.float32) * gain, 0, 255).astype(np.uint8)
    return balanced, gain


def process_image(image_path, k_clusters, face_weight=0.0, wb_mode="none", wb_ref=None):
    if not os.path.exists(image_path):
        print(f"Error: Image file not found: {image_path}")
        sys.exit(1)
    
    print(f"[1/{TOTAL_STEPS}] Loading image: {image_path}...") 
    img = cv2.imread(image_path)
    if img is None:
        print(f"Error: Could not read or decode image: {image_path}")
        sys.exit(1)
    
    img_rgb = cv2.cvtColor(img, cv2.COLOR_BGR2RGB)

    img_rgb, wb_gain = white_balance_image(img_rgb, wb_mode, wb_ref)
    if wb_gain is not None:
        mode_label = "gray-card" if wb_ref else "gray-world"
        print(f"      White balance ({mode_label}) gains R,G,B: "
              f"{tuple(round(float(g), 3) for g in wb_gain)}")

    h, w, _ = img_rgb.shape

    # Downscale for lightning fast optimization processing
    max_dim = 800
    img_clustered_rgb = img_rgb.copy()
    if max(h, w) > max_dim:
        scale = max_dim / max(h, w)
        new_w, new_h = int(w * scale), int(h * scale)
        img_clustered_rgb = cv2.resize(img_clustered_rgb, (new_w, new_h), interpolation=cv2.INTER_AREA)

    h_c, w_c, _ = img_clustered_rgb.shape
    img_rgb_f = img_clustered_rgb.astype(np.float32) / 255.0
    img_lab = cv2.cvtColor(img_rgb_f, cv2.COLOR_RGB2LAB)

    pixel_weights, weight_info = compute_pixel_weights(img_clustered_rgb, face_weight)

    print(f"[2/{TOTAL_STEPS}] Clustering colors into {k_clusters} clusters [{weight_info}]...")
    pixels_lab = img_lab.reshape(-1, 3)
    kmeans = KMeans(n_clusters=k_clusters, random_state=42, n_init=3)
    labels = kmeans.fit_predict(pixels_lab, sample_weight=pixel_weights)
    palette_lab = kmeans.cluster_centers_

    # Convert original clustered swatches to display RGB values
    palette_lab_batch = np.array([palette_lab], dtype=np.float32)
    palette_rgb_batch = cv2.cvtColor(palette_lab_batch, cv2.COLOR_LAB2RGB)
    palette_rgb = (np.clip(palette_rgb_batch[0], 0, 1) * 255).astype(np.uint8)

    print(f"[3/{TOTAL_STEPS}] Sorting colors by family and lightness...")
    # Generate sorting indices based on the aesthetic heuristic
    sort_keys = [get_color_sort_key(palette_rgb[i], palette_lab[i]) for i in range(k_clusters)]
    sorted_indices = sorted(range(k_clusters), key=lambda i: sort_keys[i])

    # Rearrange palette entries
    palette_lab = palette_lab[sorted_indices]
    palette_rgb = palette_rgb[sorted_indices]

    # Map old labels array to match the new ordered sorted indexing arrays
    old_to_new_lookup = np.zeros(k_clusters, dtype=np.uint8)
    for new_idx, old_idx in enumerate(sorted_indices):
        old_to_new_lookup[old_idx] = new_idx

    labels_2d = old_to_new_lookup[labels.reshape(h_c, w_c).astype(np.uint8)]
    palette_names = assign_palette_names(palette_rgb, palette_lab)

    counts = np.bincount(labels_2d.reshape(-1), minlength=k_clusters).astype(np.float64)
    coverage = counts / max(counts.sum(), 1.0)

    return palette_lab, palette_rgb, palette_names, labels_2d, img_rgb, coverage


def draw_canvas_grid(pdf_canvas, w_in, h_in, grid_in):
    w_pts = w_in * 72
    h_pts = h_in * 72
    g_pts = grid_in * 72

    pdf_canvas.saveState()
    pdf_canvas.setStrokeColor(colors.Color(0.4, 0.4, 0.4, alpha = 0.5))
    pdf_canvas.setLineWidth(0.5)

    # Grid Line Generation
    for x in np.arange(g_pts, w_pts, g_pts):
        pdf_canvas.line(x, 0, x, h_pts)
    for y in np.arange(g_pts, h_pts, g_pts):
        pdf_canvas.line(0, y, w_pts, y)

    # Text Tracking Index Notations
    pdf_canvas.setFillColor(colors.HexColor("#333333"))
    pdf_canvas.setFont("Helvetica-Bold", 10)

    # Columns Index Markers (A, B, C...)
    col_idx = 0
    for x in np.arange(0, w_pts, g_pts):
        label = chr(65 + (col_idx % 26)) + (str(col_idx // 26) if col_idx >= 26 else "")
        pdf_canvas.drawString(x + 4, h_pts - 12, label)
        col_idx += 1

    # Rows Index Markers (Top-Down: 1, 2, 3...)
    row_idx = 1
    for y in np.arange(h_pts - g_pts, 0, -g_pts):
        pdf_canvas.drawString(4, y + 12, str(row_idx))
        row_idx += 1
    
    pdf_canvas.restoreState()
    _draw_registration_marks(pdf_canvas, w_pts, h_pts)


def _draw_registration_marks(pdf_canvas, w_pts, h_pts):
    """Corner crop marks + edge-midpoint registration crosses for tiled assembly."""
    pdf_canvas.saveState()
    pdf_canvas.setStrokeColor(colors.black)
    pdf_canvas.setLineWidth(1.0)

    ln = 16  # corner mark length
    for cx, cy, dx, dy in ((0, 0, 1, 1), (w_pts, 0, -1, 1),
                           (0, h_pts, 1, -1), (w_pts, h_pts, -1, -1)):
        pdf_canvas.line(cx, cy, cx + dx * ln, cy)
        pdf_canvas.line(cx, cy, cx, cy + dy * ln)

    cs = 7  # edge-midpoint cross half-size
    for mx, my in ((w_pts / 2, 0), (w_pts / 2, h_pts), (0, h_pts / 2), (w_pts, h_pts / 2)):
        pdf_canvas.line(mx - cs, my, mx + cs, my)
        pdf_canvas.line(mx, my - cs, mx, my + cs)

    pdf_canvas.restoreState()


def _draw_grid_reference_page(pdf_canvas, image_path, c_w_pts, c_h_pts, canvas_w, canvas_h, grid_size, label):
    pdf_canvas.setPageSize((c_w_pts, c_h_pts))
    pdf_canvas.drawImage(image_path, 0, 0, width=c_w_pts, height=c_h_pts)
    draw_canvas_grid(pdf_canvas, canvas_w, canvas_h, grid_size)

    pdf_canvas.setFillColor(colors.HexColor("#FFFFFF"))
    pdf_canvas.rect(28, 14, 300, 20, fill=True, stroke=False)
    pdf_canvas.setFillColor(colors.HexColor("#000000"))
    pdf_canvas.setFont("Helvetica-Bold", 10)
    pdf_canvas.drawString(34, 20, label)


def _load_overlay_font(size_pt, dpi, bold=True):
    """Best-effort TrueType font at a point size scaled to the export DPI."""
    size_px = max(1, int(round(size_pt * dpi / 72.0)))
    candidates = (
        ["arialbd.ttf", "Arial-Bold.ttf", "DejaVuSans-Bold.ttf", "Helvetica-Bold.ttf"]
        if bold else
        ["arial.ttf", "Arial.ttf", "DejaVuSans.ttf", "Helvetica.ttf"]
    )
    for name in candidates:
        try:
            return ImageFont.truetype(name, size_px)
        except (OSError, IOError):
            continue
    return ImageFont.load_default()


def _draw_reference_overlay_image(img_rgb, canvas_w, canvas_h, grid_size, label, dpi=150):
    """
    Burn the grid, A/B/C + 1/2/3 index labels, registration marks and the label
    banner onto a copy of img_rgb, so an exported PNG matches the PDF sheet.

    img_rgb is a top-left-origin RGB array already rendered at canvas_w/canvas_h
    inches * dpi. Returns a PIL RGB image.
    """
    pil = Image.fromarray(img_rgb).convert("RGBA")
    w_px, h_px = pil.size
    scale = dpi / 72.0          # points -> pixels (overlay metrics are in PDF points)
    g_px = grid_size * dpi

    # Semi-transparent gray grid (matches the PDF's 0.4 gray @ alpha 0.5).
    grid_layer = Image.new("RGBA", (w_px, h_px), (0, 0, 0, 0))
    gdraw = ImageDraw.Draw(grid_layer)
    grid_color = (102, 102, 102, 128)
    grid_w = max(1, int(round(0.5 * scale)))
    x = g_px
    while x < w_px - 0.5:
        gdraw.line([(x, 0), (x, h_px)], fill=grid_color, width=grid_w)
        x += g_px
    y = g_px
    while y < h_px - 0.5:
        gdraw.line([(0, y), (w_px, y)], fill=grid_color, width=grid_w)
        y += g_px
    pil = Image.alpha_composite(pil, grid_layer)

    draw = ImageDraw.Draw(pil)
    idx_font = _load_overlay_font(10, dpi, bold=True)

    # Column markers A, B, C, ... across the top.
    col_idx = 0
    x = 0.0
    while x < w_px:
        lbl = chr(65 + (col_idx % 26)) + (str(col_idx // 26) if col_idx >= 26 else "")
        draw.text((x + 4 * scale, 2 * scale), lbl, fill="#333333", font=idx_font)
        col_idx += 1
        x += g_px

    # Row markers 1, 2, 3, ... down the left edge (top to bottom).
    row_idx = 1
    y = 0.0
    while y < h_px:
        draw.text((4 * scale, y + 2 * scale), str(row_idx), fill="#333333", font=idx_font)
        row_idx += 1
        y += g_px

    # Corner crop marks + edge-midpoint registration crosses (opaque black).
    reg_w = max(1, int(round(1.0 * scale)))
    ln = 16 * scale
    for cx, cy, dx, dy in ((0, 0, 1, 1), (w_px, 0, -1, 1),
                           (0, h_px, 1, -1), (w_px, h_px, -1, -1)):
        draw.line([(cx, cy), (cx + dx * ln, cy)], fill="black", width=reg_w)
        draw.line([(cx, cy), (cx, cy + dy * ln)], fill="black", width=reg_w)
    cs = 7 * scale
    for mx, my in ((w_px / 2, 0), (w_px / 2, h_px), (0, h_px / 2), (w_px, h_px / 2)):
        draw.line([(mx - cs, my), (mx + cs, my)], fill="black", width=reg_w)
        draw.line([(mx, my - cs), (mx, my + cs)], fill="black", width=reg_w)

    # Label banner anchored to the bottom-left (PDF draws it ~14 pt from bottom).
    banner_font = _load_overlay_font(10, dpi, bold=True)
    pad = 6 * scale
    tb = draw.textbbox((0, 0), label, font=banner_font)
    text_w, text_h = tb[2] - tb[0], tb[3] - tb[1]
    bx = 28 * scale
    bw = text_w + 2 * pad
    bh = text_h + 2 * pad
    by_bottom = h_px - 12 * scale
    by_top = by_bottom - bh
    draw.rectangle([bx, by_top, bx + bw, by_bottom], fill="white")
    draw.text((bx + pad - tb[0], by_top + pad - tb[1]), label, fill="black", font=banner_font)

    return pil.convert("RGB")


def _styled_output_path(path, style):
    """Insert a style slug before the file suffix (e.g. *_sargent.pdf)."""
    if not style or style == "none":
        return path
    root, ext = os.path.splitext(path)
    return f"{root}_{style}{ext}"


def _palette_value_bands(l_values, n_bands):
    """Assign each palette entry to one of n evenly spaced lightness bands."""
    edges = np.linspace(0.0, 100.0, n_bands + 1)[1:-1]
    return np.clip(np.digitize(np.asarray(l_values, dtype=np.float64), edges), 0, n_bands - 1)


def _label_adjacency_pairs(labels):
    """Undirected pairs of palette indices that share a boundary."""
    h, w = labels.shape
    pairs = set()
    for y in range(h - 1):
        row = labels[y]
        row_below = labels[y + 1]
        for x in range(w - 1):
            a, b = int(row[x]), int(row[x + 1])
            if a != b:
                pairs.add((min(a, b), max(a, b)))
            a, b = int(row[x]), int(row_below[x])
            if a != b:
                pairs.add((min(a, b), max(a, b)))
    return pairs


def _merge_labels(a, b, bands, lab, profile):
    """Return True when palette labels *a* and *b* should union under *profile*."""
    cross_thr = profile.get("cross_band_merge_threshold")
    if cross_thr is not None and abs(float(lab[a, 0]) - float(lab[b, 0])) <= float(cross_thr):
        return True
    if profile.get("merge_all_same_band") and bands[a] == bands[b]:
        return True
    if bands[a] != bands[b]:
        return False
    merge_l = float(profile.get("merge_value_threshold", 12.0))
    dark_bonus = float(profile.get("dark_band_merge_bonus", 0.0))
    if dark_bonus and min(bands[a], bands[b]) <= 1:
        merge_l += dark_bonus
    return abs(float(lab[a, 0]) - float(lab[b, 0])) <= merge_l


def apply_style_to_labels(labels_2d, palette_lab, profile):
    """
    Style-guided simplification: merge adjacent regions per the active profile,
    favouring the palette colour with more coverage in each merged group.
    """
    labels = labels_2d.astype(np.uint8)
    n = len(palette_lab)
    lab = np.asarray(palette_lab, dtype=np.float32)
    bands = _palette_value_bands(lab[:, 0], profile["value_bands"])
    counts = np.bincount(labels.ravel(), minlength=n).astype(np.int64)

    parent = list(range(n))

    def find(x):
        while parent[x] != x:
            parent[x] = parent[parent[x]]
            x = parent[x]
        return x

    def union(a, b):
        ra, rb = find(a), find(b)
        if ra != rb:
            if counts[ra] >= counts[rb]:
                parent[rb] = ra
            else:
                parent[ra] = rb

    for a, b in _label_adjacency_pairs(labels):
        if _merge_labels(a, b, bands, lab, profile):
            union(a, b)

    groups = {}
    for idx in range(n):
        groups.setdefault(find(idx), []).append(idx)

    label_map = np.arange(n, dtype=np.uint8)
    for members in groups.values():
        rep = max(members, key=lambda m: counts[m])
        for m in members:
            label_map[m] = rep

    return label_map[labels]


def _compute_lab_edge_strength(palette_lab, labels_high_res):
    """Per-pixel edge strength from CIELAB gradients across posterized boundaries."""
    lab_img = np.asarray(palette_lab, dtype=np.float32)[labels_high_res]
    gx = cv2.Sobel(lab_img, cv2.CV_32F, 1, 0, ksize=3)
    gy = cv2.Sobel(lab_img, cv2.CV_32F, 0, 1, ksize=3)
    strength = np.sqrt(np.sum(gx * gx + gy * gy, axis=2))
    kernel = cv2.getStructuringElement(cv2.MORPH_RECT, (3, 3))
    return cv2.dilate(strength, kernel)


def _face_emphasis_map(img_rgb, target_shape):
    """Soft 0-1 map peaking on detected face boxes (for focal edge bias)."""
    th, tw = target_shape
    if img_rgb.shape[0] != th or img_rgb.shape[1] != tw:
        img = cv2.resize(img_rgb, (tw, th), interpolation=cv2.INTER_AREA)
    else:
        img = img_rgb

    emphasis = np.zeros((th, tw), dtype=np.float32)
    gray = cv2.cvtColor(img, cv2.COLOR_RGB2GRAY)
    cascade = cv2.CascadeClassifier(cv2.data.haarcascades + "haarcascade_frontalface_default.xml")
    if cascade.empty():
        return emphasis

    faces = cascade.detectMultiScale(
        gray, scaleFactor=1.1, minNeighbors=5,
        minSize=(max(20, tw // 12), max(20, th // 12)),
    )
    for (fx, fy, fw, fh) in faces:
        pad_x, pad_y = int(fw * 0.15), int(fh * 0.20)
        x0, y0 = max(0, fx - pad_x), max(0, fy - pad_y)
        x1, y1 = min(tw, fx + fw + pad_x), min(th, fy + fh + pad_y)
        cx, cy = (x0 + x1) / 2.0, (y0 + y1) / 2.0
        rx, ry = max((x1 - x0) / 2.0, 1.0), max((y1 - y0) / 2.0, 1.0)
        yy, xx = np.ogrid[:th, :tw]
        dist2 = ((xx - cx) / rx) ** 2 + ((yy - cy) / ry) ** 2
        blob = np.exp(-0.5 * dist2).astype(np.float32)
        emphasis = np.maximum(emphasis, blob)
    return np.clip(emphasis, 0.0, 1.0)


def _silhouette_edge_map(labels):
    """Boundary of the foreground subject (corner-voted background label)."""
    corners = [int(labels[0, 0]), int(labels[0, -1]), int(labels[-1, 0]), int(labels[-1, -1])]
    bg = max(set(corners), key=corners.count)
    fg = (labels != bg).astype(np.uint8) * 255
    kernel = cv2.getStructuringElement(cv2.MORPH_RECT, (3, 3))
    return cv2.morphologyEx(fg, cv2.MORPH_GRADIENT, kernel) > 0


def _style_edge_keep_mask(strength, labels_styled, palette_lab, profile, img_rgb):
    """
    Decide which boundary pixels survive on styled outline plates.
    Thresholds are tuned per profile (shadow loss, face bias, lit-area detail, etc.).
    """
    nonzero = strength[strength > 1e-6]
    if nonzero.size == 0:
        return np.zeros_like(strength, dtype=bool)

    base_pct = float(profile.get("edge_keep_percentile", 70.0))
    base_pct += float(profile.get("global_edge_extra_percentile", 0.0))
    shadow_extra = float(profile.get("shadow_edge_extra_percentile", 18.0))
    face_relief = float(profile.get("focal_face_percentile_relief", 22.0))
    lit_relief = float(profile.get("lit_edge_percentile_relief", 0.0))
    peripheral_extra = float(profile.get("peripheral_edge_extra_percentile", 0.0))

    base_thr = float(np.percentile(nonzero, base_pct))
    shadow_thr = float(np.percentile(nonzero, min(98.0, base_pct + shadow_extra)))
    face_thr = float(np.percentile(nonzero, max(0.0, base_pct - face_relief)))
    lit_thr = float(np.percentile(nonzero, max(0.0, base_pct - lit_relief))) if lit_relief else base_thr
    peripheral_thr = float(np.percentile(nonzero, min(98.0, base_pct + peripheral_extra)))

    lightness = np.asarray(palette_lab, dtype=np.float32)[labels_styled, 0]
    in_shadow = lightness < float(profile.get("shadow_l_threshold", 45.0))
    lit_mask = lightness >= float(profile.get("lit_l_threshold", 100.0))

    if lit_relief:
        keep = np.where(
            lit_mask,
            strength >= lit_thr,
            np.where(in_shadow, strength >= shadow_thr, strength >= base_thr),
        )
    else:
        keep = np.where(in_shadow, strength >= shadow_thr, strength >= base_thr)

    face_map = _face_emphasis_map(img_rgb, labels_styled.shape)
    if peripheral_extra:
        keep |= (face_map > 0.20) & (strength >= face_thr)
        keep |= (face_map <= 0.20) & (strength >= peripheral_thr)
    else:
        keep |= (face_map > 0.25) & (strength >= face_thr)

    if profile.get("silhouette_edge_boost"):
        silhouette = _silhouette_edge_map(labels_styled)
        keep |= silhouette & (strength >= face_thr)

    return keep


def _write_posterized_outlines_bundle(
    labels_high_res,
    posterized_path,
    outlines_path,
    outlines_image_path,
    posterized_label,
    palette_rgb,
    palette_names,
    computed_recipes,
    canvas_w,
    canvas_h,
    grid_size,
    dpi,
    work_dir,
    c_w_pts,
    c_h_pts,
    edge_keep_mask=None,
    posterized_image_path=None,
    temp_tag="",
):
    """Write one posterized sheet and per-colour outline plates for a label map."""
    _ensure_parent_dir(posterized_path)
    _ensure_parent_dir(outlines_path)
    if outlines_image_path:
        _ensure_parent_dir(outlines_image_path)

    target_h_px, target_w_px = labels_high_res.shape
    posterized = palette_rgb[labels_high_res]
    temp_ref = os.path.join(work_dir, f"temp_ref{temp_tag}.png")
    Image.fromarray(posterized).save(temp_ref)

    posterized_pdf = canvas.Canvas(posterized_path, pagesize=(c_w_pts, c_h_pts))
    _draw_grid_reference_page(
        posterized_pdf, temp_ref, c_w_pts, c_h_pts, canvas_w, canvas_h, grid_size, posterized_label
    )
    posterized_pdf.save()
    print(f"  Posterized reference: {posterized_path}")

    if posterized_image_path:
        _draw_reference_overlay_image(
            posterized, canvas_w, canvas_h, grid_size, posterized_label, dpi
        ).save(posterized_image_path, dpi=(dpi, dpi))

    outlines_pdf = canvas.Canvas(outlines_path, pagesize=(c_w_pts, c_h_pts))
    kernel = cv2.getStructuringElement(cv2.MORPH_RECT, (3, 3))
    white_name = _identify_white_name(PAINT_DATABASE)
    pages_written = 0

    for idx in range(len(palette_rgb)):
        if not np.any(labels_high_res == idx):
            continue

        mask = (labels_high_res == idx).astype(np.uint8) * 255
        contour_mask = cv2.morphologyEx(mask, cv2.MORPH_GRADIENT, kernel)
        if edge_keep_mask is not None:
            contour_mask = np.where(edge_keep_mask & (contour_mask > 0), 255, 0).astype(np.uint8)
        if not np.any(contour_mask):
            continue

        outline_plate = np.ones((target_h_px, target_w_px, 3), dtype=np.uint8) * 255
        outline_plate[contour_mask > 0] = [0, 0, 0]

        temp_contour = os.path.join(work_dir, f"temp_contour{temp_tag}_{idx}.png")
        Image.fromarray(outline_plate).save(temp_contour)

        if pages_written > 0:
            outlines_pdf.showPage()
        pages_written += 1

        outlines_pdf.setPageSize((c_w_pts, c_h_pts))
        outlines_pdf.drawImage(temp_contour, 0, 0, width=c_w_pts, height=c_h_pts)
        draw_canvas_grid(outlines_pdf, canvas_w, canvas_h, grid_size)

        outlines_pdf.setFillColor(colors.HexColor("#FFFFFF"))
        outlines_pdf.rect(28, 14, 520, 22, fill=True, stroke=False)
        outlines_pdf.setFillColor(colors.HexColor("#000000"))
        outlines_pdf.setFont("Helvetica-Bold", 10)

        entry = computed_recipes[idx]
        mix = entry["mix"]
        delta_e = entry["delta_e"]
        cover = entry.get("coverage")
        base_mix, white_info = format_mix_with_white(mix, white_name)
        recipe_summary = ", ".join([f"{v}% {k.split()[0]}" for k, v in base_mix.items()])
        if white_info:
            recipe_summary += f" (+white 1:{white_info[1]:.1f})"
        de_txt = "dE n/a" if not np.isfinite(delta_e) else f"dE {delta_e:.1f}"
        cover_txt = f" | {cover * 100:.0f}% area" if cover is not None else ""
        banner_text = f"{palette_names[idx]} | {de_txt}{cover_txt} | Mix: {recipe_summary}"
        outlines_pdf.drawString(34, 20, banner_text)

        if outlines_image_path:
            plate_path = _indexed_image_path(outlines_image_path, idx + 1, palette_names[idx])
            _draw_reference_overlay_image(
                outline_plate, canvas_w, canvas_h, grid_size, banner_text, dpi
            ).save(plate_path, dpi=(dpi, dpi))

        if os.path.exists(temp_contour):
            os.remove(temp_contour)

    outlines_pdf.save()
    print(f"  Outline plates ({pages_written} pages): {outlines_path}")
    if outlines_image_path:
        root, ext = os.path.splitext(outlines_image_path)
        print(f"  Outline plate images ({pages_written} files): {root}_NN_<color>{ext}")

    if os.path.exists(temp_ref):
        os.remove(temp_ref)


def _indexed_image_path(base_path, index, name):
    """Insert a 1-based index and a filesystem-safe color name before the suffix."""
    root, ext = os.path.splitext(base_path)
    safe = re.sub(r"[^A-Za-z0-9._-]+", "_", name).strip("_") or f"color{index}"
    return f"{root}_{index:02d}_{safe}{ext}"


def generate_canvas_pdfs(
    out_original_path,
    out_posterized_path,
    out_outlines_path,
    out_original_image,
    out_outlines_image,
    out_posterized_image,
    palette_rgb,
    palette_names,
    labels_2d,
    original_img_rgb,
    canvas_w,
    canvas_h,
    grid_size,
    computed_recipes,
    palette_lab=None,
    styles=None,
    style_strength=1.0,
):
    print(f"[7/{TOTAL_STEPS}] Generating canvas print PDFs ({canvas_w}x{canvas_h})...")

    _ensure_parent_dir(out_original_path)
    _ensure_parent_dir(out_posterized_path)
    _ensure_parent_dir(out_outlines_path)
    if out_original_image:
        _ensure_parent_dir(out_original_image)
    if out_outlines_image:
        _ensure_parent_dir(out_outlines_image)
    if out_posterized_image:
        _ensure_parent_dir(out_posterized_image)

    dpi = 150
    target_w_px = int(canvas_w * dpi)
    target_h_px = int(canvas_h * dpi)

    original_rescaled = cv2.resize(original_img_rgb, (target_w_px, target_h_px), interpolation=cv2.INTER_CUBIC)
    labels_high_res = cv2.resize(labels_2d, (target_w_px, target_h_px), interpolation=cv2.INTER_NEAREST)

    work_dir = os.path.dirname(out_original_path) or "."
    os.makedirs(work_dir, exist_ok=True)

    temp_orig_path = os.path.join(work_dir, "temp_original.png")
    Image.fromarray(original_rescaled).save(temp_orig_path)

    c_w_pts = canvas_w * 72
    c_h_pts = canvas_h * 72
    original_label = f"Original Reference Grid ({canvas_w}x{canvas_h})"
    posterized_label = f"Posterized Reference Map ({canvas_w}x{canvas_h})"

    original_pdf = canvas.Canvas(out_original_path, pagesize=(c_w_pts, c_h_pts))
    _draw_grid_reference_page(
        original_pdf, temp_orig_path, c_w_pts, c_h_pts, canvas_w, canvas_h, grid_size, original_label
    )
    original_pdf.showPage()
    _draw_grid_reference_page(
        original_pdf, temp_orig_path, c_w_pts, c_h_pts, canvas_w, canvas_h, grid_size, original_label
    )
    original_pdf.save()
    print(f"  Original grid (2 pages): {out_original_path}")

    if out_original_image:
        _draw_reference_overlay_image(
            original_rescaled, canvas_w, canvas_h, grid_size, original_label, dpi
        ).save(out_original_image, dpi=(dpi, dpi))
        print(f"  Original grid image: {out_original_image}")

    _write_posterized_outlines_bundle(
        labels_high_res,
        out_posterized_path,
        out_outlines_path,
        out_outlines_image,
        posterized_label,
        palette_rgb,
        palette_names,
        computed_recipes,
        canvas_w,
        canvas_h,
        grid_size,
        dpi,
        work_dir,
        c_w_pts,
        c_h_pts,
        posterized_image_path=out_posterized_image,
    )

    style_previews = {}
    styles = styles or []

    for style_slug in styles:
        profile = get_style_profile(style_slug)
        scaled = scale_style_profile(profile, style_strength) if profile else None
        if not scaled or palette_lab is None:
            continue

        display = profile.get("display_name", style_slug.title())
        strength_pct = int(round(style_strength * 100))
        print(f"  Applying {display} style at {strength_pct}% "
              f"(value bands: {scaled['value_bands']}, "
              f"edge keep ~{max(0, 100 - scaled['edge_keep_percentile']):.0f}%)...")

        labels_styled_low = apply_style_to_labels(labels_2d, palette_lab, scaled)
        labels_styled_high = cv2.resize(
            labels_styled_low, (target_w_px, target_h_px), interpolation=cv2.INTER_NEAREST
        )
        edge_strength = _compute_lab_edge_strength(palette_lab, labels_styled_high)
        edge_keep = _style_edge_keep_mask(
            edge_strength, labels_styled_high, palette_lab, scaled, original_rescaled
        )

        styled_posterized_label = (
            f"Posterized Reference Map - {display} style ({canvas_w}x{canvas_h})"
        )
        styled_posterized_image = (
            _styled_output_path(out_posterized_image, style_slug) if out_posterized_image else None
        )
        push = float(scaled.get("temperature_push", 0) or 0)
        style_palette_rgb = palette_rgb
        if push:
            style_palette_rgb = _lab_rows_to_rgb(_temperature_push_lab(palette_lab, push))
        _write_posterized_outlines_bundle(
            labels_styled_high,
            _styled_output_path(out_posterized_path, style_slug),
            _styled_output_path(out_outlines_path, style_slug),
            _styled_output_path(out_outlines_image, style_slug) if out_outlines_image else None,
            styled_posterized_label,
            style_palette_rgb,
            palette_names,
            computed_recipes,
            canvas_w,
            canvas_h,
            grid_size,
            dpi,
            work_dir,
            c_w_pts,
            c_h_pts,
            edge_keep_mask=edge_keep,
            temp_tag=f"_{style_slug}",
            posterized_image_path=styled_posterized_image,
        )
        style_previews[style_slug] = _posterized_thumbnail(labels_styled_low, palette_rgb)

    if os.path.exists(temp_orig_path):
        os.remove(temp_orig_path)

    print("Success! Canvas print PDFs compiled.")
    return style_previews


def _lab_l_to_gray(l_values):
    """Map CIELAB lightness values to neutral gray RGB rows (perceptually even)."""
    lab = np.zeros((1, len(l_values), 3), dtype=np.float32)
    lab[0, :, 0] = np.clip(l_values, 0.0, 100.0)
    rgb = cv2.cvtColor(lab, cv2.COLOR_LAB2RGB)[0]
    return (np.clip(rgb, 0.0, 1.0) * 255).astype(np.uint8)


def _value_band_grays(l_values, n_bands):
    """Quantize lightness into n evenly spaced value bands and return gray rows."""
    edges = np.linspace(0.0, 100.0, n_bands + 1)[1:-1]
    bands = np.clip(np.digitize(l_values, edges), 0, n_bands - 1)
    rep = np.linspace(25.0, 235.0, n_bands)
    gray = rep[bands]
    return np.repeat(gray[:, None], 3, axis=1).astype(np.uint8)


def _posterized_thumbnail(labels_2d, palette_rgb, max_dim=320):
    """Small RGB preview of a posterized label map for contact sheets."""
    rgb = palette_rgb[labels_2d]
    h, w = rgb.shape[:2]
    scale = min(1.0, max_dim / max(h, w, 1))
    if scale < 1.0:
        new_w, new_h = max(1, int(w * scale)), max(1, int(h * scale))
        return cv2.resize(rgb, (new_w, new_h), interpolation=cv2.INTER_AREA)
    return rgb


def _coverage_in_mask(labels_2d, mask, n_colors):
    """Palette coverage fractions restricted to True pixels in *mask*."""
    flat_labels = labels_2d.reshape(-1)
    flat_mask = mask.reshape(-1)
    if not flat_mask.any():
        return np.zeros(n_colors, dtype=np.float64)
    subset = flat_labels[flat_mask]
    counts = np.bincount(subset.astype(np.int64), minlength=n_colors).astype(np.float64)
    return counts / max(counts.sum(), 1.0)


def _compute_focal_regions(img_rgb, target_shape):
    """Face, skin-in-face, and focal emphasis masks at *target_shape* (h, w)."""
    th, tw = target_shape
    if img_rgb.shape[0] != th or img_rgb.shape[1] != tw:
        img = cv2.resize(img_rgb, (tw, th), interpolation=cv2.INTER_AREA)
    else:
        img = img_rgb

    gray = cv2.cvtColor(img, cv2.COLOR_RGB2GRAY)
    cascade = cv2.CascadeClassifier(cv2.data.haarcascades + "haarcascade_frontalface_default.xml")
    face_region = np.zeros((th, tw), dtype=bool)
    faces_detected = 0
    if not cascade.empty():
        faces = cascade.detectMultiScale(
            gray, scaleFactor=1.1, minNeighbors=5,
            minSize=(max(20, tw // 12), max(20, th // 12)),
        )
        faces_detected = len(faces)
        for (fx, fy, fw, fh) in faces:
            pad_x, pad_y = int(fw * 0.12), int(fh * 0.18)
            x0, y0 = max(0, fx - pad_x), max(0, fy - pad_y)
            x1, y1 = min(tw, fx + fw + pad_x), min(th, fy + fh + pad_y)
            face_region[y0:y1, x0:x1] = True

    skin = _skin_mask(img)
    skin_face = face_region & skin
    if face_region.any() and not skin_face.any():
        skin_face = face_region

    focal_map = _face_emphasis_map(img, (th, tw))
    focal_region = focal_map > 0.35

    return {
        "face": face_region,
        "skin_face": skin_face,
        "focal": focal_region,
        "faces_detected": faces_detected,
    }


def generate_focal_report_pdf(
    output_path,
    palette_lab,
    palette_rgb,
    palette_names,
    labels_2d,
    original_img_rgb,
    coverage,
    computed_recipes,
):
    print(f"[6/{TOTAL_STEPS}] Generating focal-region report: {output_path}...")
    _ensure_parent_dir(output_path)

    n = len(palette_names)
    regions = _compute_focal_regions(original_img_rgb, labels_2d.shape)
    face_cov = _coverage_in_mask(labels_2d, regions["face"], n)
    skin_cov = _coverage_in_mask(labels_2d, regions["skin_face"], n)
    focal_cov = _coverage_in_mask(labels_2d, regions["focal"], n)

    page_w, page_h = A4
    pdf = canvas.Canvas(output_path, pagesize=A4)
    margin = 50
    y = page_h - 50

    def newline(lines=1, size=11):
        nonlocal y
        y -= lines * size
        if y < margin + 40:
            pdf.showPage()
            y = page_h - 50

    pdf.setFont("Helvetica-Bold", 22)
    pdf.drawString(margin, y, "ChromaMatch Focal Region Report")
    y -= 28
    pdf.setFont("Helvetica", 10)
    pdf.setFillColor(colors.HexColor("#444444"))
    pdf.drawString(
        margin, y,
        f"Faces detected: {regions['faces_detected']}  |  "
        "Compares palette use in face/skin/focal areas vs whole canvas.",
    )
    y -= 22
    pdf.setFillColor(colors.black)

    pdf.setFont("Helvetica-Bold", 12)
    pdf.drawString(margin, y, "Palette emphasis in focal areas")
    y -= 16
    pdf.setFont("Helvetica-Bold", 8)
    pdf.drawString(margin, y, "Colour")
    pdf.drawString(margin + 130, y, "Global")
    pdf.drawString(margin + 175, y, "Face")
    pdf.drawString(margin + 215, y, "Skin")
    pdf.drawString(margin + 255, y, "Focal")
    pdf.drawString(margin + 300, y, "L*")
    pdf.drawString(margin + 335, y, "Recipe")
    y -= 12
    pdf.setFont("Helvetica", 8)

    order = sorted(range(n), key=lambda i: -focal_cov[i])
    for idx in order:
        if coverage[idx] < 0.003 and focal_cov[idx] < 0.003:
            continue
        newline()
        l_val = float(palette_lab[idx, 0])
        white_name = _identify_white_name(PAINT_DATABASE)
        base_mix, white_info = format_mix_with_white(computed_recipes[idx]["mix"], white_name)
        recipe_short = ", ".join(f"{v}% {k.split()[0]}" for k, v in base_mix.items())
        if white_info:
            recipe_short += f" (+w 1:{white_info[1]:.1f})"
        pdf.drawString(margin, y, palette_names[idx][:20])
        pdf.drawString(margin + 130, y, f"{coverage[idx] * 100:5.1f}%")
        pdf.drawString(margin + 175, y, f"{face_cov[idx] * 100:5.1f}%")
        pdf.drawString(margin + 215, y, f"{skin_cov[idx] * 100:5.1f}%")
        pdf.drawString(margin + 255, y, f"{focal_cov[idx] * 100:5.1f}%")
        pdf.drawString(margin + 300, y, f"{l_val:4.0f}")
        pdf.drawString(margin + 335, y, recipe_short[:42])

    pdf.setFont("Helvetica-Bold", 12)
    newline(2)
    pdf.drawString(margin, y, "Top colours in focal region")
    y -= 16
    pdf.setFont("Helvetica", 9)
    focal_order = sorted(range(n), key=lambda i: -focal_cov[i])
    rank = 1
    for idx in focal_order:
        if focal_cov[idx] < 0.005:
            continue
        newline()
        delta = (focal_cov[idx] - coverage[idx]) * 100.0
        sign = "+" if delta >= 0 else ""
        pdf.drawString(
            margin + 8, y,
            f"{rank:2d}. {palette_names[idx]}  "
            f"{focal_cov[idx] * 100:.1f}% focal ({sign}{delta:.1f}% vs global)",
        )
        rank += 1
        if rank > 10:
            break

    if regions["faces_detected"] == 0:
        pdf.setFont("Helvetica-Oblique", 9)
        newline(2)
        pdf.drawString(
            margin, y,
            "No face detected — focal column uses soft face-emphasis map; "
            "try --portrait for stronger skin weighting.",
        )

    pdf.save()
    print(f"  Focal report: {output_path}")


def generate_style_comparison_pdf(output_path, style_previews, canvas_w, canvas_h):
    """A4 contact sheet comparing posterized previews across styles."""
    if not style_previews or len(style_previews) < 2:
        return

    print(f"[11/{TOTAL_STEPS}] Generating style comparison sheet: {output_path}...")
    _ensure_parent_dir(output_path)
    work_dir = os.path.dirname(output_path) or "."
    page_w, page_h = A4
    pdf = canvas.Canvas(output_path, pagesize=A4)
    margin = 36
    cols = 4
    cell_w = (page_w - 2 * margin) / cols
    cell_h = cell_w * (canvas_h / max(canvas_w, 1e-6)) + 28
    rows_per_page = max(1, int((page_h - 80 - margin) / cell_h))

    pdf.setFont("Helvetica-Bold", 18)
    pdf.drawString(margin, page_h - 40, "ChromaMatch Style Comparison")
    pdf.setFont("Helvetica", 9)
    pdf.drawString(margin, page_h - 56, f"Posterized previews at {canvas_w:g}\" x {canvas_h:g}\" scale")

    items = sorted(style_previews.items(), key=lambda kv: kv[0])
    x0, y_top = margin, page_h - 72
    col = row = 0

    for style_slug, thumb in items:
        if row >= rows_per_page:
            pdf.showPage()
            row = col = 0
            y_top = page_h - margin
            pdf.setFont("Helvetica-Bold", 14)
            pdf.drawString(margin, page_h - 36, "ChromaMatch Style Comparison (cont.)")

        display = STYLE_PROFILES.get(style_slug, {}).get("display_name", style_slug.title())
        cx = x0 + col * cell_w
        cy = y_top - row * cell_h

        temp_path = os.path.join(work_dir, f"temp_compare_{style_slug}.png")
        Image.fromarray(thumb).save(temp_path)
        img_w = cell_w - 8
        img_h = img_w * (thumb.shape[0] / max(thumb.shape[1], 1))
        pdf.drawImage(temp_path, cx + 4, cy - img_h - 4, width=img_w, height=img_h)
        pdf.setFont("Helvetica-Bold", 8)
        pdf.drawString(cx + 4, cy - img_h - 16, display)
        os.remove(temp_path)

        col += 1
        if col >= cols:
            col = 0
            row += 1

    pdf.save()
    print(f"  Style comparison ({len(items)} styles): {output_path}")


def generate_value_study_pdf(
    output_path, palette_lab, labels_2d, canvas_w, canvas_h, grid_size, style_display=None,
):
    prefix = f"[8/{TOTAL_STEPS}]" if not style_display else "       "
    label_tag = f" ({style_display} style)" if style_display else ""
    print(f"{prefix} Generating value & notan study{label_tag}: {output_path}...")

    _ensure_parent_dir(output_path)
    work_dir = os.path.dirname(output_path) or "."

    dpi = 150
    target_w_px = int(canvas_w * dpi)
    target_h_px = int(canvas_h * dpi)
    labels_high_res = cv2.resize(labels_2d, (target_w_px, target_h_px), interpolation=cv2.INTER_NEAREST)

    l_values = np.asarray(palette_lab, dtype=np.float32)[:, 0]

    value_map = _lab_l_to_gray(l_values)[labels_high_res]
    notan3 = _value_band_grays(l_values, 3)[labels_high_res]
    notan5 = _value_band_grays(l_values, 5)[labels_high_res]

    c_w_pts = canvas_w * 72
    c_h_pts = canvas_h * 72

    style_suffix = f" - {style_display} style" if style_display else ""
    pages = [
        (value_map, os.path.join(work_dir, "temp_value_map.png"), f"Value Map - Grayscale{style_suffix} ({canvas_w}x{canvas_h})"),
        (notan3, os.path.join(work_dir, "temp_notan3.png"), f"3-Value Notan Block-in{style_suffix} ({canvas_w}x{canvas_h})"),
        (notan5, os.path.join(work_dir, "temp_notan5.png"), f"5-Value Study{style_suffix} ({canvas_w}x{canvas_h})"),
    ]

    value_pdf = canvas.Canvas(output_path, pagesize=(c_w_pts, c_h_pts))
    for i, (img, temp_path, label) in enumerate(pages):
        Image.fromarray(img).save(temp_path)
        _draw_grid_reference_page(value_pdf, temp_path, c_w_pts, c_h_pts, canvas_w, canvas_h, grid_size, label)
        if i < len(pages) - 1:
            value_pdf.showPage()
    value_pdf.save()

    for _, temp_path, _ in pages:
        if os.path.exists(temp_path):
            os.remove(temp_path)

    print(f"  Value study ({len(pages)} pages): {output_path}")
    print("Success! Value study compiled.")


# Warmest hue direction in CIELAB (a*,b*): orange sits near ~55 degrees.
_WARM_DIRECTION_DEG = 55.0


def _palette_warmth(palette_lab):
    """
    Signed warm/cool score per palette color.

    Projects each color's (a*, b*) onto the orange<->blue axis (the strongest
    perceptual warm/cool axis) and scales by chroma, so vivid colors read as
    strongly warm/cool while near-neutrals stay close to zero.
    Returns (warmth, chroma).
    """
    lab = np.asarray(palette_lab, dtype=np.float64)
    a, b = lab[:, 1], lab[:, 2]
    chroma = np.hypot(a, b)
    hue = np.arctan2(b, a)
    warmth = chroma * np.cos(hue - np.radians(_WARM_DIRECTION_DEG))
    return warmth, chroma


def _lerp_color(c0, c1, t):
    """Linear RGB interpolation; t in [0,1]."""
    t = np.clip(t, 0.0, 1.0)
    return tuple(int(round(c0[i] + (c1[i] - c0[i]) * t)) for i in range(3))


def generate_temperature_pdf(
    output_path, palette_lab, labels_2d, canvas_w, canvas_h, grid_size,
    style_display=None, temperature_push=0.0,
):
    prefix = f"[9/{TOTAL_STEPS}]" if not style_display else "       "
    label_tag = f" ({style_display} style)" if style_display else ""
    print(f"{prefix} Generating temperature map{label_tag}: {output_path}...")

    _ensure_parent_dir(output_path)
    work_dir = os.path.dirname(output_path) or "."

    dpi = 150
    target_w_px = int(canvas_w * dpi)
    target_h_px = int(canvas_h * dpi)
    labels_high_res = cv2.resize(labels_2d, (target_w_px, target_h_px), interpolation=cv2.INTER_NEAREST)

    warmth, chroma = _palette_warmth(palette_lab)
    max_abs = float(np.max(np.abs(warmth))) if warmth.size else 0.0
    if max_abs <= 1e-6:
        max_abs = 1.0
    t_norm = warmth / max_abs  # [-1, 1]
    if temperature_push:
        t_norm = np.clip(t_norm + float(temperature_push), -1.0, 1.0)

    warm_rgb = (212, 104, 38)     # orange
    cool_rgb = (54, 110, 206)     # blue
    neutral_rgb = (224, 224, 224)  # light gray

    # Continuous diverging tint per palette color.
    cont_lut = np.zeros((len(palette_lab), 3), dtype=np.uint8)
    for i, t in enumerate(t_norm):
        if t >= 0:
            cont_lut[i] = _lerp_color(neutral_rgb, warm_rgb, t)
        else:
            cont_lut[i] = _lerp_color(neutral_rgb, cool_rgb, -t)

    # 3-zone classification: truly low-chroma colors are neutral; otherwise the
    # sign decides, with a small dead-band so near-neutrals don't get forced.
    zone_lut = np.zeros((len(palette_lab), 3), dtype=np.uint8)
    warm_zone = (224, 132, 56)
    cool_zone = (72, 124, 214)
    neutral_zone = (200, 200, 200)
    for i in range(len(palette_lab)):
        if chroma[i] < 6.0 or abs(t_norm[i]) < 0.15:
            zone_lut[i] = neutral_zone
        elif warmth[i] > 0:
            zone_lut[i] = warm_zone
        else:
            zone_lut[i] = cool_zone

    temp_map = cont_lut[labels_high_res]
    zone_map = zone_lut[labels_high_res]

    c_w_pts = canvas_w * 72
    c_h_pts = canvas_h * 72
    style_suffix = f" - {style_display} style" if style_display else ""
    pages = [
        (temp_map, os.path.join(work_dir, "temp_temperature.png"), f"Temperature Map - warm/cool{style_suffix} ({canvas_w}x{canvas_h})"),
        (zone_map, os.path.join(work_dir, "temp_temp_zones.png"), f"Warm / Neutral / Cool Zones{style_suffix} ({canvas_w}x{canvas_h})"),
    ]

    temp_pdf = canvas.Canvas(output_path, pagesize=(c_w_pts, c_h_pts))
    for i, (img, temp_path, label) in enumerate(pages):
        Image.fromarray(img).save(temp_path)
        _draw_grid_reference_page(temp_pdf, temp_path, c_w_pts, c_h_pts, canvas_w, canvas_h, grid_size, label)
        if i < len(pages) - 1:
            temp_pdf.showPage()
    temp_pdf.save()

    for _, temp_path, _ in pages:
        if os.path.exists(temp_path):
            os.remove(temp_path)

    print(f"  Temperature map ({len(pages)} pages): {output_path}")
    print("Success! Temperature map compiled.")


def _compute_edge_map_images(palette_lab, labels_high_res, edge_keep_mask=None):
    """Build lost-and-found and hard-edge RGB plates from posterized labels."""
    lab_img = np.asarray(palette_lab, dtype=np.float32)[labels_high_res]
    gx = cv2.Sobel(lab_img, cv2.CV_32F, 1, 0, ksize=3)
    gy = cv2.Sobel(lab_img, cv2.CV_32F, 0, 1, ksize=3)
    strength = np.sqrt(np.sum(gx * gx + gy * gy, axis=2))
    kernel = cv2.getStructuringElement(cv2.MORPH_RECT, (3, 3))
    strength = cv2.dilate(strength, kernel)

    if edge_keep_mask is not None:
        strength = np.where(edge_keep_mask, strength, 0.0)

    smax = float(strength.max())
    if smax <= 1e-6:
        norm = np.zeros_like(strength)
    else:
        norm = strength / smax

    vis = np.power(norm, 0.6)
    lost_found = (255.0 * (1.0 - vis)).astype(np.uint8)
    lost_found_rgb = np.repeat(lost_found[:, :, None], 3, axis=2)

    nonzero = strength[strength > 1e-6]
    if nonzero.size:
        thr = np.percentile(nonzero, 65.0)
        hard = strength >= max(thr, 1e-6)
    else:
        hard = np.zeros_like(strength, dtype=bool)
    target_h_px, target_w_px = labels_high_res.shape
    hard_img = np.full((target_h_px, target_w_px), 255, dtype=np.uint8)
    hard_img[hard] = 0
    hard_rgb = np.repeat(hard_img[:, :, None], 3, axis=2)
    return lost_found_rgb, hard_rgb


def generate_edge_map_pdf(
    output_path, palette_lab, labels_2d, canvas_w, canvas_h, grid_size,
    style_display=None, edge_keep_mask=None,
):
    prefix = f"[10/{TOTAL_STEPS}]" if not style_display else "       "
    label_tag = f" ({style_display} style)" if style_display else ""
    print(f"{prefix} Generating edge map{label_tag}: {output_path}...")

    _ensure_parent_dir(output_path)
    work_dir = os.path.dirname(output_path) or "."

    dpi = 150
    target_w_px = int(canvas_w * dpi)
    target_h_px = int(canvas_h * dpi)
    labels_high_res = cv2.resize(labels_2d, (target_w_px, target_h_px), interpolation=cv2.INTER_NEAREST)
    if edge_keep_mask is not None and edge_keep_mask.shape != labels_high_res.shape:
        edge_keep_mask = cv2.resize(
            edge_keep_mask.astype(np.uint8), (target_w_px, target_h_px), interpolation=cv2.INTER_NEAREST
        ) > 0

    lost_found_rgb, hard_rgb = _compute_edge_map_images(
        palette_lab, labels_high_res, edge_keep_mask=edge_keep_mask,
    )

    c_w_pts = canvas_w * 72
    c_h_pts = canvas_h * 72
    style_suffix = f" - {style_display} style" if style_display else ""
    pages = [
        (lost_found_rgb, os.path.join(work_dir, "temp_edges_lf.png"), f"Edge Map - lost & found{style_suffix} ({canvas_w}x{canvas_h})"),
        (hard_rgb, os.path.join(work_dir, "temp_edges_hard.png"), f"Hard Edges - commit crisp{style_suffix} ({canvas_w}x{canvas_h})"),
    ]

    edge_pdf = canvas.Canvas(output_path, pagesize=(c_w_pts, c_h_pts))
    for i, (img, temp_path, label) in enumerate(pages):
        Image.fromarray(img).save(temp_path)
        _draw_grid_reference_page(edge_pdf, temp_path, c_w_pts, c_h_pts, canvas_w, canvas_h, grid_size, label)
        if i < len(pages) - 1:
            edge_pdf.showPage()
    edge_pdf.save()

    for _, temp_path, _ in pages:
        if os.path.exists(temp_path):
            os.remove(temp_path)

    print(f"  Edge map ({len(pages)} pages): {output_path}")
    print("Success! Edge map compiled.")


def generate_palette_pdf(output_path, palette_lab, palette_rgb, palette_names, coverage=None):
    print(f"[4/{TOTAL_STEPS}] Generating palette & recipe sheet PDF: {output_path}...")
    _ensure_parent_dir(output_path)
    pdf_canvas = canvas.Canvas(output_path, pagesize=A4)
    page_w, page_h = A4
    white_name = _identify_white_name(PAINT_DATABASE)

    pdf_canvas.setFont("Helvetica-Bold", 22)
    pdf_canvas.drawString(50, page_h - 50, "ChromaMatch Palette & Recipe")
    pdf_canvas.setFont("Helvetica", 10)
    pdf_canvas.setFillColor(colors.HexColor("#444444"))
    pdf_canvas.drawString(50, page_h - 68, "Colours grouped systemically by family and ordered from dark to light.")

    margin = 50
    start_y = page_h - 130
    box_w, box_h = 100, 60
    gap_x = 31
    recipe_text_h = 37 + len(PAINT_DATABASE) * 10
    row_stride = box_h + recipe_text_h + 8
    cols = 4

    page_item_idx = 0
    computed_recipes = []

    for idx, color_rgb in enumerate(palette_rgb):
        col = page_item_idx % cols
        row = page_item_idx // cols
        x = margin + col * (box_w + gap_x)
        y = start_y - row * row_stride

        if y < margin + recipe_text_h:
            pdf_canvas.showPage()
            pdf_canvas.setFont("Helvetica-Bold", 22)
            pdf_canvas.setFillColor(colors.black)
            pdf_canvas.drawString(50, page_h - 50, "ChromaMatch Palette & Recipe")
            start_y = page_h - 110
            page_item_idx = 0
            col = page_item_idx % cols
            row = page_item_idx // cols
            x = margin + col * (box_w + gap_x)
            y = start_y - row * row_stride

        pdf_canvas.setFillColor(colors.Color(color_rgb[0]/255.0, color_rgb[1]/255.0, color_rgb[2]/255.0))
        pdf_canvas.rect(x, y, box_w, box_h, stroke=True, fill=True)

        pdf_canvas.setFillColor(colors.black)
        pdf_canvas.setFont("Helvetica", 10)
        pdf_canvas.drawString(x, y - 14, palette_names[idx])

        target_lab_coords = palette_lab[idx]
        recipe, delta_e = calculate_paint_recipe(target_lab_coords, PAINT_DATABASE)
        cover = float(coverage[idx]) if coverage is not None else None
        computed_recipes.append({"mix": recipe, "delta_e": delta_e, "coverage": cover})

        quality_label, quality_hex = match_quality(delta_e)
        de_text = "Match dE: n/a" if not np.isfinite(delta_e) else f"Match dE {delta_e:.1f} ({quality_label})"
        if cover is not None:
            de_text += f"  -  {cover * 100:.0f}% area"
        pdf_canvas.setFont("Helvetica-Oblique", 8)
        pdf_canvas.setFillColor(colors.HexColor(quality_hex))
        pdf_canvas.drawString(x, y - 25, de_text)

        base_mix, white_info = format_mix_with_white(recipe, white_name)
        pdf_canvas.setFont("Helvetica", 8)
        pdf_canvas.setFillColor(colors.HexColor("#222222"))
        text_y_offset = 37
        for pigment_name, percent in base_mix.items():
            pdf_canvas.drawString(x, y - text_y_offset, f"{percent}%: {pigment_name}")
            text_y_offset += 10
        if white_info:
            white_pct, ratio = white_info
            pdf_canvas.setFont("Helvetica-Bold", 8)
            pdf_canvas.drawString(x, y - text_y_offset,
                                  f"+ White  (mix:white 1:{ratio:.1f}, {white_pct}%)")
            text_y_offset += 10

        page_item_idx += 1

    pdf_canvas.save()
    return computed_recipes


def _blockin_phase(lab_row):
    """Return (sort order, phase label) for painting block-in sequence."""
    l_val = float(lab_row[0])
    chroma = float(np.hypot(lab_row[1], lab_row[2]))
    if l_val < 35.0:
        return 1, "Dark masses"
    if l_val < 60.0:
        return 2, "Midtones"
    if l_val < 80.0 or chroma < 18.0:
        return 3, "Lights"
    return 4, "Accents"


def _color_edge_density(labels_2d, idx):
    """Boundary pixel density for one palette label (outline complexity proxy)."""
    mask = (labels_2d == idx).astype(np.uint8)
    area = int(mask.sum())
    if area == 0:
        return 0.0
    kernel = cv2.getStructuringElement(cv2.MORPH_RECT, (3, 3))
    contour = cv2.morphologyEx(mask * 255, cv2.MORPH_GRADIENT, kernel)
    return float(np.count_nonzero(contour)) / area


def _estimate_mix_ml(coverage_frac, canvas_w, canvas_h):
    """Rough ml of premixed paint for one colour (block-in pass)."""
    area = float(canvas_w) * float(canvas_h)
    return area * PREP_PAINT_ML_PER_SQIN * float(coverage_frac)


def generate_prep_sheet_pdf(
    output_path,
    palette_lab,
    palette_rgb,
    palette_names,
    coverage,
    computed_recipes,
    labels_2d,
    canvas_w,
    canvas_h,
    style=None,
):
    print(f"[5/{TOTAL_STEPS}] Generating painting prep sheet: {output_path}...")
    _ensure_parent_dir(output_path)
    page_w, page_h = A4
    pdf = canvas.Canvas(output_path, pagesize=A4)
    white_name = _identify_white_name(PAINT_DATABASE)
    margin = 50
    y = page_h - 50

    def newline(lines=1, size=11):
        nonlocal y
        y -= lines * size
        if y < margin + 40:
            pdf.showPage()
            y = page_h - 50

    pdf.setFont("Helvetica-Bold", 22)
    pdf.drawString(margin, y, "ChromaMatch Painting Prep")
    y -= 28
    pdf.setFont("Helvetica", 10)
    pdf.setFillColor(colors.HexColor("#444444"))
    canvas_area = canvas_w * canvas_h
    pdf.drawString(margin, y, f"Canvas {canvas_w:g}\" x {canvas_h:g}\"  ({canvas_area:g} sq in)")
    y -= 14
    if style and style != "none":
        if style == "all":
            style_line = "Style guide: all master-painter outline plates"
        else:
            prof = get_style_profile(style)
            style_line = f"Style guide: {prof.get('display_name', style)} outline plates"
        pdf.drawString(margin, y, style_line)
        y -= 14
    pdf.drawString(
        margin, y,
        "Quantities are rough block-in estimates. Mix largest pools first; refine on the palette.",
    )
    y -= 22

    n = len(palette_names)
    edge_density = np.array([_color_edge_density(labels_2d, i) for i in range(n)])
    outline_score = coverage * (1.0 + edge_density)

    blockin_rows = []
    for idx in range(n):
        phase_order, phase_name = _blockin_phase(palette_lab[idx])
        blockin_rows.append((phase_order, -coverage[idx], idx, phase_name))
    blockin_rows.sort()

    pdf.setFillColor(colors.black)
    pdf.setFont("Helvetica-Bold", 14)
    pdf.drawString(margin, y, "1. Block-in order (dark masses -> accents)")
    y -= 18
    pdf.setFont("Helvetica", 9)
    step = 1
    for _, __, idx, phase_name in blockin_rows:
        if coverage[idx] < 0.005:
            continue
        newline()
        pdf.drawString(
            margin + 8, y,
            f"{step:2d}. [{phase_name}] {palette_names[idx]}  "
            f"({coverage[idx] * 100:.1f}% of canvas)",
        )
        step += 1
    y -= 10

    pdf.setFont("Helvetica-Bold", 14)
    newline(2)
    pdf.drawString(margin, y, "2. Mix prep (largest areas first)")
    y -= 18
    pdf.setFont("Helvetica-Bold", 8)
    pdf.drawString(margin, y, "Colour")
    pdf.drawString(margin + 150, y, "Coverage")
    pdf.drawString(margin + 210, y, "Est. ml")
    pdf.drawString(margin + 260, y, "Est. tsp")
    pdf.drawString(margin + 310, y, "Recipe (base mix)")
    y -= 12
    pdf.setFont("Helvetica", 8)

    mix_order = sorted(range(n), key=lambda i: -coverage[i])
    for idx in mix_order:
        if coverage[idx] < 0.005:
            continue
        newline()
        ml = _estimate_mix_ml(coverage[idx], canvas_w, canvas_h)
        tsp = ml / 5.0
        base_mix, white_info = format_mix_with_white(computed_recipes[idx]["mix"], white_name)
        recipe_short = ", ".join(f"{v}% {k.split()[0]}" for k, v in base_mix.items())
        if white_info:
            recipe_short += f" (+w 1:{white_info[1]:.1f})"
        pdf.drawString(margin, y, palette_names[idx][:22])
        pdf.drawString(margin + 150, y, f"{coverage[idx] * 100:5.1f}%")
        pdf.drawString(margin + 210, y, f"{ml:4.1f}")
        pdf.drawString(margin + 260, y, f"{tsp:4.2f}")
        pdf.drawString(margin + 310, y, recipe_short[:58])

    pdf.setFont("Helvetica-Bold", 14)
    newline(2)
    pdf.drawString(margin, y, "3. Outline plates to print first")
    y -= 18
    pdf.setFont("Helvetica", 9)
    outline_hint = "chromamatch_canvas_outlines"
    if style and style != "none":
        if style == "all":
            outline_hint += "_<style>"
        else:
            outline_hint += f"_{style.lower()}"
    pdf.drawString(margin, y, f"Source file prefix: {outline_hint}_NN_<color>.png")
    y -= 14

    outline_order = sorted(range(n), key=lambda i: -outline_score[i])
    rank = 1
    for idx in outline_order:
        if coverage[idx] < 0.005:
            continue
        newline()
        pdf.drawString(
            margin + 8, y,
            f"{rank:2d}. {palette_names[idx]}  "
            f"({coverage[idx] * 100:.1f}% area, edge load {edge_density[idx]:.3f})",
        )
        rank += 1
        if rank > 12:
            break

    pdf.save()
    print(f"  Prep sheet: {output_path}")


def _printable_size_in(page_format, margin_in):
    page_w_pt, page_h_pt = PRINTER_FORMATS[page_format]
    page_w_in = page_w_pt / 72.0
    page_h_in = page_h_pt / 72.0
    return page_w_in - 2 * margin_in, page_h_in - 2 * margin_in


def _canvas_needs_tiling(canvas_w, canvas_h, page_format, margin_in):
    pw, ph = _printable_size_in(page_format, margin_in)
    return canvas_w > pw + 1e-6 or canvas_h > ph + 1e-6, pw, ph


def _tile_crop_rects(canvas_w, canvas_h, printable_w, printable_h, overlap_in):
    cols = max(1, int(np.ceil(canvas_w / printable_w)))
    rows = max(1, int(np.ceil(canvas_h / printable_h)))
    rects = []
    for row in range(rows):
        for col in range(cols):
            x0 = col * printable_w - (overlap_in if col > 0 else 0.0)
            y0 = row * printable_h - (overlap_in if row > 0 else 0.0)
            x0 = max(0.0, x0)
            y0 = max(0.0, y0)
            x1 = min(canvas_w, x0 + printable_w + (overlap_in if col < cols - 1 else 0.0))
            y1 = min(canvas_h, y0 + printable_h + (overlap_in if row < rows - 1 else 0.0))
            rects.append((row, col, rows, cols, x0, y0, x1, y1))
    return rects


def _render_print_tile(crop_rgb, label, page_format, margin_in, dpi):
    """Place a canvas crop on a printer page with margins and a label banner."""
    page_w_pt, page_h_pt = PRINTER_FORMATS[page_format]
    page_w_px = int(round(page_w_pt / 72.0 * dpi))
    page_h_px = int(round(page_h_pt / 72.0 * dpi))
    margin_px = int(round(margin_in * dpi))
    banner_px = int(round(0.35 * dpi))

    page = np.ones((page_h_px, page_w_px, 3), dtype=np.uint8) * 255
    ch, cw = crop_rgb.shape[:2]
    max_w = page_w_px - 2 * margin_px
    max_h = page_h_px - 2 * margin_px - banner_px
    scale = min(max_w / cw, max_h / ch, 1.0)
    if scale < 1.0:
        new_w, new_h = max(1, int(cw * scale)), max(1, int(ch * scale))
        crop_rgb = cv2.resize(crop_rgb, (new_w, new_h), interpolation=cv2.INTER_AREA)
        ch, cw = crop_rgb.shape[:2]

    x_off = margin_px + (max_w - cw) // 2
    y_off = margin_px + banner_px + (max_h - ch) // 2
    page[y_off:y_off + ch, x_off:x_off + cw] = crop_rgb

    pil = Image.fromarray(page)
    draw = ImageDraw.Draw(pil)
    font = _load_overlay_font(9, dpi, bold=True)
    draw.rectangle([margin_px, margin_px // 2, page_w_px - margin_px, margin_px // 2 + banner_px], fill="white")
    draw.text((margin_px + 4, margin_px // 2 + 2), label, fill="black", font=font)
    return pil


def generate_print_tiles(
    tile_sources,
    canvas_w,
    canvas_h,
    tiles_dir,
    page_format,
    margin_in,
    overlap_in,
    dpi=150,
):
    """
    Split large reference PNGs into printer-page tiles.
    tile_sources: list of (display_name, image_path) pairs.
    Returns metadata used by the assembly guide.
    """
    needs, printable_w, printable_h = _canvas_needs_tiling(canvas_w, canvas_h, page_format, margin_in)
    if not needs:
        print("  Tile print: canvas fits one page; skipping tile split.")
        return []

    os.makedirs(tiles_dir, exist_ok=True)
    rects = _tile_crop_rects(canvas_w, canvas_h, printable_w, printable_h, overlap_in)
    all_records = []

    for sheet_name, image_path in tile_sources:
        if not image_path or not os.path.exists(image_path):
            continue
        img = np.array(Image.open(image_path).convert("RGB"))
        ih, iw = img.shape[:2]
        safe = re.sub(r"[^A-Za-z0-9._-]+", "_", sheet_name).strip("_") or "sheet"
        sheet_dir = os.path.join(tiles_dir, safe)
        os.makedirs(sheet_dir, exist_ok=True)

        for row, col, rows, cols, x0, y0, x1, y1 in rects:
            px0, py0 = int(round(x0 * dpi)), int(round(y0 * dpi))
            px1, py1 = int(round(x1 * dpi)), int(round(y1 * dpi))
            px0 = min(px0, iw - 1)
            py0 = min(py0, ih - 1)
            px1 = min(max(px1, px0 + 1), iw)
            py1 = min(max(py1, py0 + 1), ih)
            crop = img[py0:py1, px0:px1]
            label = f"{sheet_name}  tile R{row + 1}C{col + 1} of {rows}x{cols}"
            tile_img = _render_print_tile(crop, label, page_format, margin_in, dpi)
            out_path = os.path.join(sheet_dir, f"tile_R{row + 1:02d}_C{col + 1:02d}.png")
            tile_img.save(out_path, dpi=(dpi, dpi))
            all_records.append({
                "sheet": sheet_name,
                "path": out_path,
                "row": row + 1,
                "col": col + 1,
                "rows": rows,
                "cols": cols,
            })

        print(f"  Tiles ({len(rects)}): {sheet_dir}")

    return all_records


def generate_assembly_guide_pdf(output_path, tile_records, canvas_w, canvas_h, page_format, margin_in):
    """Summary PDF for aligning tiled printouts."""
    if not tile_records:
        return
    _ensure_parent_dir(output_path)
    page_w, page_h = A4
    pdf = canvas.Canvas(output_path, pagesize=A4)
    margin = 50
    y = page_h - 50

    pdf.setFont("Helvetica-Bold", 22)
    pdf.drawString(margin, y, "ChromaMatch Tile Assembly Guide")
    y -= 28
    pdf.setFont("Helvetica", 10)
    printable_w, printable_h = _printable_size_in(page_format, margin_in)
    pdf.drawString(margin, y, f"Canvas {canvas_w:g}\" x {canvas_h:g}\" on {page_format} pages "
                              f"({printable_w:g}\" x {printable_h:g}\" printable)")
    y -= 20

    sheets = {}
    for rec in tile_records:
        sheets.setdefault(rec["sheet"], []).append(rec)

    pdf.setFont("Helvetica-Bold", 12)
    for sheet_name, recs in sheets.items():
        rows, cols = recs[0]["rows"], recs[0]["cols"]
        pdf.drawString(margin, y, f"{sheet_name}  ({rows} rows x {cols} cols)")
        y -= 16
        pdf.setFont("Helvetica", 9)
        for rec in sorted(recs, key=lambda r: (r["row"], r["col"])):
            if y < margin + 30:
                pdf.showPage()
                y = page_h - 50
            pdf.drawString(
                margin + 12, y,
                f"R{rec['row']}C{rec['col']}: {os.path.basename(rec['path'])}",
            )
            y -= 12
        y -= 8
        pdf.setFont("Helvetica-Bold", 12)

    pdf.setFont("Helvetica", 9)
    if y < margin + 80:
        pdf.showPage()
        y = page_h - 50
    pdf.drawString(margin, y, "Align using registration crosses on the full-size sheets and overlap strips.")
    y -= 12
    pdf.drawString(margin, y, "Print tiles at 100% / actual size. Trim overlap or tape from behind.")

    pdf.save()
    print(f"  Assembly guide: {output_path}")


def suggest_cluster_count(image_path, wb_mode="none", wb_ref=None):
    """Quick elbow analysis over a range of k to recommend a palette size."""
    if not os.path.exists(image_path):
        print(f"Error: Image file not found: {image_path}")
        sys.exit(1)
    img = cv2.imread(image_path)
    if img is None:
        print(f"Error: Could not read or decode image: {image_path}")
        sys.exit(1)
    rgb = cv2.cvtColor(img, cv2.COLOR_BGR2RGB)
    rgb, _ = white_balance_image(rgb, wb_mode, wb_ref)

    h, w, _ = rgb.shape
    max_dim = 400
    if max(h, w) > max_dim:
        scale = max_dim / max(h, w)
        rgb = cv2.resize(rgb, (int(w * scale), int(h * scale)), interpolation=cv2.INTER_AREA)
    lab = cv2.cvtColor(rgb.astype(np.float32) / 255.0, cv2.COLOR_RGB2LAB).reshape(-1, 3)

    rng = np.random.default_rng(42)
    if len(lab) > 20000:
        lab = lab[rng.choice(len(lab), 20000, replace=False)]

    ks = [4, 6, 8, 10, 12, 14, 16, 18, 20, 24, 28, 32]
    inertias = []
    print("Analyzing color complexity (this takes a few seconds)...")
    for k in ks:
        km = KMeans(n_clusters=k, random_state=42, n_init=2).fit(lab)
        inertias.append(km.inertia_)

    x = np.array(ks, dtype=np.float64)
    y = np.array(inertias, dtype=np.float64)
    xn = (x - x.min()) / (x.max() - x.min())
    yn = (y - y.min()) / (y.max() - y.min())
    # Perpendicular distance from each point to the first->last chord; the knee
    # (point of diminishing returns) is the farthest point.
    x1, y1, x2, y2 = xn[0], yn[0], xn[-1], yn[-1]
    denom = np.hypot(y2 - y1, x2 - x1)
    dist = np.abs((y2 - y1) * xn - (x2 - x1) * yn + x2 * y1 - y2 * x1) / max(denom, 1e-9)
    knee_k = int(ks[int(np.argmax(dist))])

    print("\n  k   within-cluster error")
    for k, inertia in zip(ks, inertias):
        bar = "#" * int(40 * (inertia - y.min()) / max(y.max() - y.min(), 1e-9))
        print(f"  {k:2d}  {bar}")
    print(f"\nSuggested -k {knee_k} (diminishing detail beyond this). "
          f"For portraits, consider {knee_k}-{knee_k + 6} to resolve skin tones.")


def collect_input_paths(args):
    """Gather image paths from -i, --batch, and/or --batch-dir."""
    paths = []
    if args.input:
        paths.append(args.input)
    if args.batch:
        paths.extend(args.batch)
    if args.batch_dir:
        if not os.path.isdir(args.batch_dir):
            print(f"Error: Batch directory not found: {args.batch_dir}")
            sys.exit(1)
        exts = {".jpg", ".jpeg", ".png", ".webp", ".tif", ".tiff", ".bmp"}
        for fname in sorted(os.listdir(args.batch_dir)):
            if os.path.splitext(fname)[1].lower() in exts:
                paths.append(os.path.join(args.batch_dir, fname))
    # Deduplicate while preserving order
    seen = set()
    unique = []
    for p in paths:
        norm = os.path.normpath(p)
        if norm not in seen:
            seen.add(norm)
            unique.append(norm)
    return unique


def run_pipeline(args):
    """Generate the full ChromaMatch output set for one input image."""
    apply_project_to_output_paths(args)

    styles = resolve_style_list(args.style)
    if args.style == "all":
        print(f"Generating all {len(styles)} master-painter styles.")

    if args.project:
        print(f"Project output folder: {resolve_output_dir(args.project)}")

    face_weight = args.face_weight if args.portrait else 0.0
    palette_lab, palette_rgb, palette_names, labels_2d, original_img_rgb, coverage = process_image(
        args.input, args.k, face_weight=face_weight, wb_mode=args.wb_mode, wb_ref=args.wb_ref
    )

    order = np.argsort(-coverage)
    print("Canvas coverage by color (largest first):")
    for idx in order:
        print(f"  {coverage[idx] * 100:5.1f}%  {palette_names[idx]}")

    recipes = generate_palette_pdf(args.out_palette, palette_lab, palette_rgb, palette_names, coverage)
    print_color_profile_warnings(args.input, palette_lab, recipes)

    generate_prep_sheet_pdf(
        args.out_prep,
        palette_lab,
        palette_rgb,
        palette_names,
        coverage,
        recipes,
        labels_2d,
        args.canvas_width,
        args.canvas_height,
        style=args.style,
    )
    generate_focal_report_pdf(
        args.out_focal_report,
        palette_lab,
        palette_rgb,
        palette_names,
        labels_2d,
        original_img_rgb,
        coverage,
        recipes,
    )
    style_previews = generate_canvas_pdfs(
        args.out_canvas_original,
        args.out_canvas_posterized,
        args.out_canvas_outlines,
        args.out_canvas_original_image,
        args.out_canvas_outlines_image,
        args.out_canvas_posterized_image,
        palette_rgb,
        palette_names,
        labels_2d,
        original_img_rgb,
        args.canvas_width,
        args.canvas_height,
        args.grid_size,
        recipes,
        palette_lab=palette_lab,
        styles=styles,
        style_strength=args.style_strength,
    )

    if args.tile_print:
        tile_sources = []
        if args.out_canvas_original_image:
            tile_sources.append(("original", args.out_canvas_original_image))
        if args.out_canvas_posterized_image:
            tile_sources.append(("posterized", args.out_canvas_posterized_image))
        if args.style != "none" and args.style_strength > 0 and args.out_canvas_posterized_image:
            for slug in styles:
                tile_sources.append((
                    f"posterized_{slug}",
                    _styled_output_path(args.out_canvas_posterized_image, slug),
                ))
        if args.out_canvas_outlines_image:
            out_dir = os.path.dirname(args.out_canvas_outlines_image) or "."
            prefix = os.path.splitext(os.path.basename(args.out_canvas_outlines_image))[0]
            if os.path.isdir(out_dir):
                for fname in sorted(os.listdir(out_dir)):
                    if fname.startswith(prefix + "_") and fname.lower().endswith(".png"):
                        tile_sources.append((fname[:-4], os.path.join(out_dir, fname)))

        tiles_dir = os.path.join(resolve_output_dir(args.project), "tiles")
        tile_records = generate_print_tiles(
            tile_sources,
            args.canvas_width,
            args.canvas_height,
            tiles_dir,
            args.printer_page,
            args.print_margin,
            args.print_overlap,
        )
        generate_assembly_guide_pdf(
            args.out_assembly_guide,
            tile_records,
            args.canvas_width,
            args.canvas_height,
            args.printer_page,
            args.print_margin,
        )

    generate_value_study_pdf(
        args.out_value_study,
        palette_lab,
        labels_2d,
        args.canvas_width,
        args.canvas_height,
        args.grid_size,
    )
    generate_temperature_pdf(
        args.out_temperature,
        palette_lab,
        labels_2d,
        args.canvas_width,
        args.canvas_height,
        args.grid_size,
    )
    generate_edge_map_pdf(
        args.out_edge_map,
        palette_lab,
        labels_2d,
        args.canvas_width,
        args.canvas_height,
        args.grid_size,
    )

    dpi = 150
    target_w_px = int(args.canvas_width * dpi)
    target_h_px = int(args.canvas_height * dpi)
    original_rescaled = cv2.resize(
        original_img_rgb, (target_w_px, target_h_px), interpolation=cv2.INTER_CUBIC
    )

    for style_slug in styles:
        profile = get_style_profile(style_slug)
        scaled = scale_style_profile(profile, args.style_strength) if profile else None
        if not scaled:
            continue
        labels_styled = apply_style_to_labels(labels_2d, palette_lab, scaled)
        labels_styled_high = cv2.resize(
            labels_styled, (target_w_px, target_h_px), interpolation=cv2.INTER_NEAREST
        )
        display = profile.get("display_name", style_slug)
        temp_push = float(scaled.get("temperature_push", 0) or 0)
        temp_lab = _temperature_push_lab(palette_lab, temp_push) if temp_push else palette_lab

        generate_value_study_pdf(
            _styled_output_path(args.out_value_study, style_slug),
            palette_lab,
            labels_styled,
            args.canvas_width,
            args.canvas_height,
            args.grid_size,
            style_display=display,
        )
        generate_temperature_pdf(
            _styled_output_path(args.out_temperature, style_slug),
            temp_lab,
            labels_styled,
            args.canvas_width,
            args.canvas_height,
            args.grid_size,
            style_display=display,
            temperature_push=temp_push,
        )
        edge_strength = _compute_lab_edge_strength(palette_lab, labels_styled_high)
        edge_keep = _style_edge_keep_mask(
            edge_strength, labels_styled_high, palette_lab, scaled, original_rescaled
        )
        generate_edge_map_pdf(
            _styled_output_path(args.out_edge_map, style_slug),
            palette_lab,
            labels_styled,
            args.canvas_width,
            args.canvas_height,
            args.grid_size,
            style_display=display,
            edge_keep_mask=edge_keep,
        )

    generate_style_comparison_pdf(
        args.out_style_compare,
        style_previews,
        args.canvas_width,
        args.canvas_height,
    )
    print("Success! All PDFs generated successfully.")


def main():
    parser = argparse.ArgumentParser(description="ChromaMatch Artist Helper - Structured Multi-PDF Studio Engine.")
    parser.add_argument("-i", "--input", default=None, help="Path to the input image file (JPEG, PNG, etc.)")
    parser.add_argument(
        "--batch", nargs="+", default=None,
        help="Additional input images to process in one run (each gets its own output folder)",
    )
    parser.add_argument(
        "--batch-dir", default=None, dest="batch_dir",
        help="Process every image in a folder (jpg/png/webp/tif)",
    )
    parser.add_argument("--out-palette", default=os.path.join(OUTPUT_DIR, "chromamatch_palette.pdf"), help="Output Palette Companion PDF")
    parser.add_argument(
        "--out-canvas-original",
        default=os.path.join(OUTPUT_DIR, "chromamatch_canvas_original.pdf"),
        help="Output original reference grid PDF (2 duplicate pages)",
    )
    parser.add_argument(
        "--out-canvas-posterized",
        default=os.path.join(OUTPUT_DIR, "chromamatch_canvas_posterized.pdf"),
        help="Output posterized reference map PDF",
    )
    parser.add_argument(
        "--out-canvas-outlines",
        default=os.path.join(OUTPUT_DIR, "chromamatch_canvas_outlines.pdf"),
        help="Output outline plates PDF (all colors in one file)",
    )
    parser.add_argument(
        "--out-canvas-original-image",
        default=os.path.join(OUTPUT_DIR, "chromamatch_canvas_original.png"),
        dest="out_canvas_original_image",
        help="Output original reference grid as a PNG (set to '' to skip)",
    )
    parser.add_argument(
        "--out-canvas-outlines-image",
        default=os.path.join(OUTPUT_DIR, "chromamatch_canvas_outlines.png"),
        dest="out_canvas_outlines_image",
        help="Output outline plates as one PNG per color "
             "('_NN_<color>' is inserted before the suffix; set to '' to skip)",
    )
    parser.add_argument(
        "--out-canvas-posterized-image",
        default=os.path.join(OUTPUT_DIR, "chromamatch_canvas_posterized.png"),
        dest="out_canvas_posterized_image",
        help="Output posterized reference as a PNG (set to '' to skip)",
    )
    parser.add_argument(
        "--out-prep",
        default=os.path.join(OUTPUT_DIR, "chromamatch_prep.pdf"),
        help="Output painting prep sheet PDF (block-in order, mix quantities, outline priority)",
    )
    parser.add_argument(
        "--out-focal-report",
        default=os.path.join(OUTPUT_DIR, "chromamatch_focal_report.pdf"),
        dest="out_focal_report",
        help="Output focal-region report PDF (face/skin palette usage)",
    )
    parser.add_argument(
        "--out-value-study",
        default=os.path.join(OUTPUT_DIR, "chromamatch_value_study.pdf"),
        help="Output value/notan study PDF (grayscale value map + 3- and 5-value notan)",
    )
    parser.add_argument(
        "--out-temperature",
        default=os.path.join(OUTPUT_DIR, "chromamatch_temperature.pdf"),
        help="Output temperature map PDF (warm/cool tint + warm/neutral/cool zones)",
    )
    parser.add_argument(
        "--out-edge-map",
        default=os.path.join(OUTPUT_DIR, "chromamatch_edge_map.pdf"),
        dest="out_edge_map",
        help="Output edge map PDF (lost-and-found edges + hard-edges plate)",
    )
    parser.add_argument(
        "--paint-db",
        default=None,
        dest="paint_db",
        help=f"Calibrated paint database JSON from calibrate_paints.py "
             f"(defaults to '{DEFAULT_PAINT_DB_FILE}' if present)",
    )
    parser.add_argument("-k", type=int, default=12, help="Number of palette color intervals (default: 12)")
    parser.add_argument(
        "-p", "--portrait", action="store_true",
        help="Portrait mode: detect the face and spend more palette colors on skin tones",
    )
    parser.add_argument(
        "--face-weight", type=float, default=6.0, dest="face_weight",
        help="How strongly to emphasize facial skin in portrait mode (default: 6.0)",
    )
    parser.add_argument("-wi", "--canvas-width", type=float, default=8.0, dest="canvas_width", help="Canvas width in inches (default: 8.0)")
    parser.add_argument("-he", "--canvas-height", type=float, default=8.0, dest="canvas_height", help="Canvas height in inches (default: 8.0)")
    parser.add_argument("-g", "--grid-size", type=float, default=1, dest="grid_size", help="Grid size in inches (default: 1)")
    parser.add_argument(
        "--white-balance", choices=["none", "gray-world"], default="none", dest="wb_mode",
        help="Color-manage the source photo before clustering (default: none)",
    )
    parser.add_argument(
        "--wb-ref", default=None, dest="wb_ref",
        help="Crop of a neutral gray/white card for accurate source white balance",
    )
    parser.add_argument(
        "--suggest-k", action="store_true", dest="suggest_k",
        help="Analyze the image, print a recommended -k value, and exit",
    )
    parser.add_argument(
        "--styles",
        default=None,
        dest="styles_file",
        help=f"Custom style profiles JSON (defaults to '{DEFAULT_STYLES_FILE}' if present)",
    )
    parser.add_argument(
        "--style",
        default="none",
        help="Also emit styled posterized/outlines (palette and recipes unchanged). "
             "Use 'all' for every profile, or a style slug from styles.json.",
    )
    parser.add_argument(
        "--style-strength",
        type=float,
        default=1.0,
        dest="style_strength",
        help="Style effect strength 0.0-1.0 (default: 1.0). Ignored when --style none.",
    )
    parser.add_argument(
        "--project",
        default=None,
        help="Write outputs under output/<project>/ instead of output/ root",
    )
    parser.add_argument(
        "--tile-print",
        action="store_true",
        dest="tile_print",
        help="Split large reference PNGs into printer-page tiles (when canvas exceeds page)",
    )
    parser.add_argument(
        "--printer-page",
        choices=list(PRINTER_FORMATS.keys()),
        default="letter",
        dest="printer_page",
        help="Printer page format for --tile-print (default: letter)",
    )
    parser.add_argument(
        "--print-margin",
        type=float,
        default=0.5,
        dest="print_margin",
        help="Page margin in inches for --tile-print (default: 0.5)",
    )
    parser.add_argument(
        "--print-overlap",
        type=float,
        default=0.25,
        dest="print_overlap",
        help="Tile overlap in inches for --tile-print alignment (default: 0.25)",
    )
    parser.add_argument(
        "--out-assembly-guide",
        default=os.path.join(OUTPUT_DIR, "chromamatch_assembly_guide.pdf"),
        dest="out_assembly_guide",
        help="Assembly guide PDF for tiled printouts",
    )
    parser.add_argument(
        "--out-style-compare",
        default=os.path.join(OUTPUT_DIR, "chromamatch_style_compare.pdf"),
        dest="out_style_compare",
        help="Style comparison contact sheet (when multiple styles are generated)",
    )
   
    args = parser.parse_args()

    styles_path = args.styles_file
    if styles_path is None and os.path.exists(DEFAULT_STYLES_FILE):
        styles_path = DEFAULT_STYLES_FILE
    if styles_path:
        if not os.path.exists(styles_path):
            print(f"Error: Style profiles not found: {styles_path}")
            sys.exit(1)
        try:
            load_style_profiles(styles_path)
        except (ValueError, json.JSONDecodeError) as exc:
            print(f"Error: Could not load style profiles '{styles_path}': {exc}")
            sys.exit(1)
        print(f"Using style profiles: {styles_path} ({len(STYLE_PROFILES)} styles)")

    inputs = collect_input_paths(args)
    if not inputs:
        print("Error: Provide -i/--input, --batch, or --batch-dir.")
        sys.exit(1)

    if args.suggest_k:
        if len(inputs) != 1:
            print("Error: --suggest-k accepts exactly one input image.")
            sys.exit(1)
        suggest_cluster_count(inputs[0], args.wb_mode, args.wb_ref)
        sys.exit(0)

    db_path = args.paint_db
    if db_path is None and os.path.exists(DEFAULT_PAINT_DB_FILE):
        db_path = DEFAULT_PAINT_DB_FILE
    if db_path:
        if not os.path.exists(db_path):
            print(f"Error: Paint database not found: {db_path}")
            sys.exit(1)
        try:
            load_paint_database(db_path)
        except (ValueError, json.JSONDecodeError) as exc:
            print(f"Error: Could not load paint database '{db_path}': {exc}")
            sys.exit(1)
        print(f"Using calibrated paint database: {db_path} ({len(PAINT_DATABASE)} paints)")

    model_kind, *_ = _build_mixing_model(PAINT_DATABASE, list(PAINT_DATABASE))
    print(f"Mixing model: {model_kind} Kubelka-Munk")

    if args.k < 2 or args.k > 40:
        print("Error: Number of palette color intervals must be between 2 and 40.")
        sys.exit(1)

    if args.canvas_width < 4 or args.canvas_width > 48:
        print("Error: Canvas width must be between 4 and 48 inches.")
        sys.exit(1)

    if args.canvas_height < 4 or args.canvas_height > 48:
        print("Error: Canvas height must be between 4 and 48 inches.")
        sys.exit(1)

    if args.style not in STYLE_CHOICES:
        print(f"Error: Unknown style '{args.style}'. Available: {', '.join(STYLE_CHOICES)}")
        sys.exit(1)

    try:
        get_style_profile(args.style)
    except ValueError as exc:
        print(f"Error: {exc}")
        sys.exit(1)

    if not (0.0 <= args.style_strength <= 1.0):
        print("Error: --style-strength must be between 0.0 and 1.0.")
        sys.exit(1)

    saved_project = args.project
    for batch_idx, input_path in enumerate(inputs):
        if len(inputs) > 1:
            print(f"\n=== Batch {batch_idx + 1}/{len(inputs)}: {input_path} ===")
            args.input = input_path
            if not saved_project:
                stem = os.path.splitext(os.path.basename(input_path))[0]
                args.project = _sanitize_project_name(stem)
            else:
                args.project = saved_project
        else:
            args.input = input_path
            args.project = saved_project

        run_pipeline(args)

if __name__ == "__main__":
    main()

