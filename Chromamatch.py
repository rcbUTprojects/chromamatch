#!/usr/bin/env python3
"""
ChromaMatch Artist Helper (CIELAB Split PDF & Organized Palette Edition)
Performs perceptual color clustering, sorts the color palette by family 
(Blacks/Grays, Browns, Greens, Reds, Yellows, etc.) and lghtness (dark to light),
and exports two separate PDFS:
1. A standard A4 Palette & Mixing Recipe Companion
2. A 1:1 Scale Custom Canvas Print Pack containing the grid-indexed layouts.
"""

import argparse
import os
import sys
import cv2
import numpy as np
from sklearn.cluster import KMeans
from scipy.optimize import minimize
from PIL import Image
from reportlab.lib.pagesizes import A4
from reportlab.pdfgen import canvas
from reportlab.lib import colors

# --- USER DEFINED PHYSICAL DATABASE ---
PAINT_DATABASE = {
    "Titanium White":       {"lab": [95, -1,  -2], "weight": 1.4},
    "Burnt Umber":          {"lab": [25,  6,  12], "weight": 0.8},
    "French Ultramarine":   {"lab": [20, 15, -45], "weight": 1.0},
    "Cadmium Yellow":       {"lab": [80,  5,  85], "weight": 1.1},
    "Alizarin Crimson":     {"lab": [30, 45,  15], "weight": 1.3}
}

def calculate_paint_recipe(target_lab, paint_db=PAINT_DATABASE):
    names = list(paint_db.keys())
    lab_matrix = np.array([paint_db[name]["lab"] for name in names])
    weights = np.array([paint_db[name]["weight"] for name in names])
    num_paints = len(names)

    def objective(v):
        scaled_mix = v * weights
        sum_scaled = np.sum(scaled_mix)
        if sum_scaled == 0:
            return 1e6
        p = scaled_mix / sum_scaled
        mixed_lab = np.dot(p, lab_matrix)
        return np.sum((mixed_lab - target_lab) ** 2)

    constraints = ({'type': 'eq', 'fun': lambda v: np.sum(v) - 1.0})
    bounds = [(0.0, 1.0) for _ in range(num_paints)]
    init_guess = np.ones(num_paints) / num_paints
    result = minimize(objective, init_guess, method='SLSQP', bounds=bounds, constraints=constraints)

    recipe = {}
    if result.success:
        scaled = result.x * 100
        floored = np.floor(scaled).astype(int)
        remainder = 100 - floored.sum()
        if remainder > 0:
            order = np.argsort(-(scaled - floored))
            for i in order[:remainder]:
                floored[i] += 1
        for idx, percentage in enumerate(floored):
            if percentage >= 1:
                recipe[names[idx]] = int(percentage)
    else:
        recipe["No match found"] = 100

    return recipe


def get_color_sort_key(rgb, lab):
    """
    Heuristic calssifier to sort colors into intuitive art families,
    and sort from dark to light (using LAB lightness) within each family.
    Order: Grayscales -> Brown -> Greens -> Reds -> Oranges -> Yellows -> Blues -> Purples
    """

    # COnvert single RGB pixel to HSV to assist with hue/saturation classification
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


def process_image(image_path, k_clusters):
    if not os.path.exists(image_path):
        print(f"Error: Image file not found: {image_path}")
        sys.exit(1)
    
    print(f"[1/5] Loading image: {image_path}...") 
    img = cv2.imread(image_path)
    if img is None:
        print(f"Error: Could not read or decode image: {image_path}")
        sys.exit(1)
    
    img_rgb = cv2.cvtColor(img, cv2.COLOR_BGR2RGB)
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

    print(f"[2/5] Clustering colors into {k_clusters} clusters...")
    pixels_lab = img_lab.reshape(-1, 3)
    kmeans = KMeans(n_clusters=k_clusters, random_state=42, n_init=3)
    labels = kmeans.fit_predict(pixels_lab)
    palette_lab = kmeans.cluster_centers_

    # Convert original clustered swatches to display RGB values
    palette_lab_batch = np.array([palette_lab], dtype=np.float32)
    palette_rgb_batch = cv2.cvtColor(palette_lab_batch, cv2.COLOR_LAB2RGB)
    palette_rgb = (np.clip(palette_rgb_batch[0], 0, 1) * 255).astype(np.uint8)

    print(f"[3/5] Sorting colors by family and lightness...")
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

    return palette_lab, palette_rgb, palette_names, labels_2d, img_rgb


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


def generate_palette_pdf(output_path, palette_lab, palette_rgb, palette_names):
    print(f"[4/5] Generating palette & recipe sheet PDF: {output_path}...")
    pdf_canvas = canvas.Canvas(output_path, pagesize=A4)
    page_w, page_h = A4

    pdf_canvas.setFont("Helvetica-Bold", 22)
    pdf_canvas.drawString(50, page_h - 50, "ChromaMatch Palette & Recipe")
    pdf_canvas.setFont("Helvetica", 10)
    pdf_canvas.setFillColor(colors.HexColor("#444444"))
    pdf_canvas.drawString(50, page_h - 68, "Colours grouped systemically by family and ordered from dark to light.")

    margin = 50
    start_y = page_h - 130
    box_w, box_h = 100, 60
    gap_x = 31
    recipe_text_h = 25 + (len(PAINT_DATABASE) - 1) * 10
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
        recipe = calculate_paint_recipe(target_lab_coords, PAINT_DATABASE)
        computed_recipes.append(recipe)

        pdf_canvas.setFont("Helvetica", 8)
        pdf_canvas.setFillColor(colors.HexColor("#222222"))
        text_y_offset = 25
        for pigment_name, percent in recipe.items():
            pdf_canvas.drawString(x, y - text_y_offset, f"{percent}: {pigment_name}")
            text_y_offset += 10

        page_item_idx += 1

    pdf_canvas.save()
    return computed_recipes


def generate_canvas_pdf(output_path, palette_rgb, palette_names, labels_2d, original_img_rgb, canvas_w, canvas_h, grid_size, computed_recipes):
    print(f"[5/5] Generating 1:1 scale canvas print pack ({canvas_w}x{canvas_h}): {output_path}...")

    dpi = 150
    target_w_px = int(canvas_w * dpi)
    target_h_px = int(canvas_h * dpi)

    original_rescaled = cv2.resize(original_img_rgb, (target_w_px, target_h_px), interpolation=cv2.INTER_CUBIC)
    labels_high_res = cv2.resize(labels_2d, (target_w_px, target_h_px), interpolation=cv2.INTER_NEAREST)
    posterized_high_res = palette_rgb[labels_high_res]

    temp_orig_path = "temp_original.png"
    temp_ref_path = "temp_ref.png"
    Image.fromarray(original_rescaled).save(temp_orig_path)
    Image.fromarray(posterized_high_res).save(temp_ref_path)

    c_w_pts = canvas_w * 72
    c_h_pts = canvas_h * 72

    pdf_canvas = canvas.Canvas(output_path, pagesize=(c_w_pts, c_h_pts))

    # Page 1 ORGIGINAL PICTURE GRID SHEET
    pdf_canvas.drawImage(temp_orig_path, 0, 0, width=c_w_pts, height=c_h_pts)
    draw_canvas_grid(pdf_canvas, canvas_w, canvas_h, grid_size)

    pdf_canvas.setFillColor(colors.HexColor("#FFFFFF"))
    pdf_canvas.rect(12, c_h_pts -32, 250, 20, fill=True, stroke=False)
    pdf_canvas.setFillColor(colors.HexColor("#000000"))
    pdf_canvas.setFont("Helvetica-Bold", 10)
    pdf_canvas.drawString(18, c_h_pts - 26, f"Original Reference Grid ({canvas_w}x{canvas_h})")
    pdf_canvas.showPage()

    # Page 2: POSTERIZED REFERENCE MAP SHEET
    pdf_canvas.setPageSize((c_w_pts, c_h_pts))
    pdf_canvas.drawImage(temp_ref_path, 0, 0, width=c_w_pts, height=c_h_pts)
    draw_canvas_grid(pdf_canvas, canvas_w, canvas_h, grid_size)

    pdf_canvas.setFillColor(colors.HexColor("#FFFFFF"))
    pdf_canvas.rect(12, c_h_pts -32, 250, 20, fill=True, stroke=False)
    pdf_canvas.setFillColor(colors.HexColor("#000000"))
    pdf_canvas.setFont("Helvetica-Bold", 10)
    pdf_canvas.drawString(18, c_h_pts - 26, f"Posterized Reference Map ({canvas_w}x{canvas_h})")
    pdf_canvas.showPage()

    # Subsequent pages: INDIVIDUAL CLEAN COLOR PLATES (Ordered Dark to Light)
    kernel = cv2.getStructuringElement(cv2.MORPH_RECT, (3, 3))

    for idx in range(len(palette_rgb)):
        mask = (labels_high_res == idx).astype(np.uint8) * 255
        contour_mask = cv2.morphologyEx(mask, cv2.MORPH_GRADIENT, kernel)

        outline_plate = np.ones((target_h_px, target_w_px, 3), dtype=np.uint8) * 255
        outline_plate[contour_mask > 0] = [0, 0, 0]

        temp_contour_path = f"temp_contour_{idx}.png"
        Image.fromarray(outline_plate).save(temp_contour_path)

        pdf_canvas.setPageSize((c_w_pts, c_h_pts))
        pdf_canvas.drawImage(temp_contour_path, 0, 0, width=c_w_pts, height=c_h_pts)
        draw_canvas_grid(pdf_canvas, canvas_w, canvas_h, grid_size)

        # Info block banner showing exact palette index and recipe makeup details
        pdf_canvas.setFillColor(colors.HexColor("#FFFFFF"))
        pdf_canvas.rect(12, c_h_pts -35, 380, 23, fill=True, stroke=False)
        pdf_canvas.setFillColor(colors.HexColor("#000000"))
        pdf_canvas.setFont("Helvetica-Bold", 10)

        recipe_summary = ", ".join([f"{v}% {k.split()[0]}" for k, v in computed_recipes[idx].items()])
        pdf_canvas.drawString(18, c_h_pts - 28, f"{palette_names[idx]} Outline | Mix Profile: {recipe_summary}")

        pdf_canvas.showPage()

        if os.path.exists(temp_contour_path):
            os.remove(temp_contour_path)

    pdf_canvas.save()

    for path in [temp_orig_path, temp_ref_path]:
        if os.path.exists(path):
            os.remove(path)

    print("Success! Canvas size template print configuration compiled.")


def main():
    parser = argparse.ArgumentParser(description="ChromaMatch Artist Helper - Structured Multi-PDF Studio Engine.")
    parser.add_argument("-i", "--input", required=True, help="Path to the input image file (JPEG, PNG, etc.)")
    parser.add_argument("--out-palette", default = "chromamatch_palette.pdf", help="Output Palette Companion PDF")
    parser.add_argument("--out-canvas", default = "chromamatch_canvas.pdf", help="Output Canvas Print Pack PDF")
    parser.add_argument("-k", type=int, default=12, help="Number of palette color intervals (default: 12)")
    parser.add_argument("-wi", "--canvas-width", type=float, default=8.0, dest="canvas_width", help="Canvas width in inches (default: 8.0)")
    parser.add_argument("-he", "--canvas-height", type=float, default=8.0, dest="canvas_height", help="Canvas height in inches (default: 8.0)")
    parser.add_argument("-g", "--grid-size", type=float, default=1, dest="grid_size", help="Grid size in inches (default: 1)")
   
    args = parser.parse_args()

    if args.k < 2 or args.k > 40:
        print("Error: Number of palette color intervals must be between 2 and 40.")
        sys.exit(1)
    
    if args.canvas_width < 4 or args.canvas_width > 48:
        print("Error: Canvas width must be between 4 and 48 inches.")
        sys.exit(1)
    
    if args.canvas_height < 4 or args.canvas_height > 48:
        print("Error: Canvas height must be between 4 and 48 inches.")
        sys.exit(1)

    palette_lab, palette_rgb, palette_names, labels_2d, original_img_rgb = process_image(args.input, args.k)
    recipes = generate_palette_pdf(args.out_palette, palette_lab, palette_rgb, palette_names)
    generate_canvas_pdf(args.out_canvas, palette_rgb, palette_names, labels_2d, original_img_rgb, args.canvas_width, args.canvas_height, args.grid_size, recipes)
    print("Success! All PDFs generated successfully.")

if __name__ == "__main__":
    main()

