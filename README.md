# ChromaMatch

ChromaMatch turns a reference photo into a set of **print-ready studio PDFs** for
painting: an organized, named color palette with physically-motivated mixing
recipes (Kubelka–Munk), 1:1 gridded reference sheets, per-color outline plates,
a value/notan study, a warm/cool temperature map, and a lost-and-found edge map.
It's built for **portrait realism** with a limited palette (the Mark Carder /
DrawMixPaint set by default), but works for any image.

- **Perceptual clustering** in CIELAB (k-means) into a chosen number of colors.
- **Palette organization** by color family and dark→light ordering.
- **Descriptive color names** (e.g. "Deep Scarlet", "Rich Espresso").
- **Paint recipes** via Kubelka–Munk subtractive mixing, expressed as a
  chromatic **base mix + white tinting ratio** (the way painters work), with
  **ΔE (CIEDE2000)** match scores so you know how close each mix really is.
- **Coverage report** — how much canvas area each color occupies, so you know
  which mixes to prepare most of.
- **Portrait mode** that spends more palette colors on facial skin tones.
- **Source white balance** (gray-world or gray-card) so recipes aren't built on a
  color cast, plus **`--suggest-k`** guidance for choosing the palette size.
- **Calibration** to your *actual* tubes via `calibrate_paints.py`
  (see [CALIBRATION.md](CALIBRATION.md)).

---

## 1. Install

ChromaMatch needs Python 3.9+ and a few scientific packages. Using the existing
conda environment named `chromamatch`:

```bash
conda activate chromamatch
pip install opencv-python numpy scikit-learn scipy Pillow reportlab
```

Or with plain `pip` / a virtual environment:

```bash
python -m venv .venv
# Windows PowerShell:
.venv\Scripts\Activate.ps1
# macOS/Linux:
source .venv/bin/activate

pip install opencv-python numpy scikit-learn scipy Pillow reportlab
```

| Package | Used for |
| --- | --- |
| `opencv-python` (`cv2`) | image loading, color conversions, face detection |
| `numpy` | numerical core |
| `scikit-learn` | k-means color clustering |
| `scipy` | recipe optimization (SLSQP) |
| `Pillow` | image handling for PDFs |
| `reportlab` | PDF generation |

---

## 2. Quick start

Put your reference photo in the `input/` folder, then:

```bash
python Chromamatch.py -i input/myphoto.jpg
```

This uses the defaults (12 colors, 8"×8" canvas, 1" grid) and writes ten PDFs
plus PNG exports into the `output/` folder. For a portrait at a real canvas size,
see the examples below.

```bash
# Named project folder + Sargent style at half strength + printer tiles
python Chromamatch.py -i input/portrait.jpg -k 20 --portrait -wi 18 -he 24 \
  --project maria_18x24 --style sargent --style-strength 0.7 --tile-print

# Compare all fourteen master-painter styles in one run
python Chromamatch.py -i input/portrait.jpg -k 18 --portrait -wi 16 -he 20 --style all
```

### Project folders

| Folder | Purpose |
| --- | --- |
| `input/` | Your reference photos and gray-card crops (not committed to git). |
| `output/` | Generated PDFs and PNGs from each run (not committed to git). |
| `output/<project>/` | Per-run subfolder when `--project` is set. |
| `output/<project>/tiles/` | Printer-page tiles when `--tile-print` is used. |

Both folders are created automatically on first use if they don't exist.

---

## 3. Command-line options

```bash
python Chromamatch.py -i INPUT [options]
```

| Option | Default | Description |
| --- | --- | --- |
| `-i, --input PATH` | *(required)* | Input image (JPEG, PNG, etc.). |
| `-k N` | `12` | Number of palette colors to cluster into (2–40). |
| `-p, --portrait` | off | Portrait mode: detect the face and spend more colors on skin tones. |
| `--face-weight F` | `6.0` | Strength of skin emphasis in portrait mode (higher = more colors on the face). |
| `-wi, --canvas-width IN` | `8.0` | Canvas width in inches (4–48). |
| `-he, --canvas-height IN` | `8.0` | Canvas height in inches (4–48). |
| `-g, --grid-size IN` | `1` | Reference grid square size in inches. |
| `--white-balance MODE` | `none` | Color-manage the source photo before clustering: `none` or `gray-world`. |
| `--wb-ref FILE` | — | Crop of a neutral gray/white card for accurate source white balance (overrides `--white-balance`). |
| `--suggest-k` | off | Analyze the image, print a recommended `-k`, and exit (no PDFs). |
| `--style` | `none` | Also emit styled posterized/outlines. Use `all` for every profile, or a slug from `styles.json`. |
| `--styles FILE` | `styles.json` | Custom style profiles JSON (merged over built-ins). |
| `--batch PATH ...` | — | Process multiple images; each gets `output/<filename>/` unless `--project` is set. |
| `--batch-dir DIR` | — | Process every image in a folder. |
| `--style-strength F` | `1.0` | Style effect 0.0–1.0 (weaker merge/edge filter at lower values). |
| `--project NAME` | — | Write outputs to `output/<NAME>/` instead of `output/`. |
| `--tile-print` | off | Split large reference PNGs into printer-page tiles + assembly guide. |
| `--printer-page` | `letter` | Page size for tiling: `letter` or `a4`. |
| `--print-margin IN` | `0.5` | Margin in inches on tiled pages. |
| `--print-overlap IN` | `0.25` | Overlap between adjacent tiles (inches). |
| `--paint-db FILE` | auto | Calibrated paint database JSON (auto-loads `paint_database.json` if present). |
| `--out-palette FILE` | `output/chromamatch_palette.pdf` | Palette & recipe companion PDF. |
| `--out-prep FILE` | `output/chromamatch_prep.pdf` | Painting prep sheet (block-in order, mix estimates, outline priority). |
| `--out-focal-report FILE` | `output/chromamatch_focal_report.pdf` | Face/skin/focal palette usage vs whole canvas. |
| `--out-canvas-original FILE` | `output/chromamatch_canvas_original.pdf` | 1:1 gridded original (2 duplicate pages). |
| `--out-canvas-posterized FILE` | `output/chromamatch_canvas_posterized.pdf` | 1:1 posterized reference map. |
| `--out-canvas-outlines FILE` | `output/chromamatch_canvas_outlines.pdf` | 1:1 per-color outline plates. |
| `--out-canvas-original-image FILE` | `output/chromamatch_canvas_original.png` | Original reference grid as a PNG (grid, index labels, registration marks, and banner burned in). Set to `""` to skip. |
| `--out-canvas-outlines-image FILE` | `output/chromamatch_canvas_outlines.png` | Outline plates as one PNG per color (`_NN_<color>` inserted before the suffix, e.g. `output/chromamatch_canvas_outlines_03_Deep_Scarlet.png`). Set to `""` to skip. |
| `--out-canvas-posterized-image FILE` | `output/chromamatch_canvas_posterized.png` | Posterized reference as a PNG. Set to `""` to skip. |
| `--out-assembly-guide FILE` | `output/chromamatch_assembly_guide.pdf` | Tile assembly guide (with `--tile-print`). |
| `--out-style-compare FILE` | `output/chromamatch_style_compare.pdf` | Side-by-side style comparison contact sheet (2+ styles). |
| `--out-value-study FILE` | `output/chromamatch_value_study.pdf` | Grayscale value map + 3- and 5-value notan. |
| `--out-temperature FILE` | `output/chromamatch_temperature.pdf` | Warm/cool tint map + warm/neutral/cool zones. |
| `--out-edge-map FILE` | `output/chromamatch_edge_map.pdf` | Lost-and-found edge map + hard-edges plate. |

> **Note:** the canvas-height flag is `-he` (not `-h`, which is reserved for
> `--help`).

---

## 4. What gets generated

Each run prints progress (`[1/11] … [11/11]`) and the active mixing model, then
writes eleven PDFs (plus PNGs and optional tiles):

1. **Palette companion** (`output/chromamatch_palette.pdf`) — A4. Every palette color as
   a labeled swatch with its name, the mixing recipe (percentages that sum to
   100%), and a color-coded **ΔE match score** (excellent / good / fair / poor).
2. **Painting prep** (`output/chromamatch_prep.pdf`) — Block-in order (dark masses →
   accents), estimated mix quantities (ml/tsp), and which outline plates to print first.
3. **Focal-region report** (`output/chromamatch_focal_report.pdf`) — How each palette
   colour is used in the face, skin, and focal areas compared to the whole canvas.
4. **Original reference** (`output/chromamatch_canvas_original.pdf`) — your photo at the
   target canvas size with the grid overlaid, **duplicated to 2 pages**.
5. **Posterized reference** (`output/chromamatch_canvas_posterized.pdf`) — the image
   reduced to the flat palette colors, gridded, for blocking in.
6. **Outline plates** (`output/chromamatch_canvas_outlines.pdf`) — one page per palette
   color showing exactly where that color goes (paint-by-region), each banner
   labeled with the color name and ΔE.

In addition to the PDFs, the **original** and **outline** sheets are also
exported as **PNG images** (`output/chromamatch_canvas_original.png` and one
`output/chromamatch_canvas_outlines_NN_<color>.png` per color) with the grid, index
labels, registration marks, and banner burned in — handy for viewing on a tablet
or importing into other software. Pass `--out-canvas-original-image ""` and/or
`--out-canvas-outlines-image ""` to skip the image exports.

With `--style <name>` or `--style all`, additional **styled** posterized, outline,
value-study, temperature, and **edge-map** files are written alongside the standard outputs
(e.g. `chromamatch_canvas_posterized_sargent.pdf`, `chromamatch_edge_map_titian.pdf`).
Profiles with `temperature_push` (e.g. Titian in `styles.json`) warm-shift posterized
and temperature maps. With two or more styles, a **style comparison** contact sheet
(`output/chromamatch_style_compare.pdf`) is also generated.
See [STYLES.md](STYLES.md) and `styles.json` for all fourteen profiles. The palette PDF and recipes are unchanged.

**Color profile warnings** print after the palette sheet when the source lacks ICC data,
recipe matches are weak, or palette colours may exceed printer gamut.

**Batch mode:** `--batch img1.jpg img2.jpg` or `--batch-dir input/` processes each image
into its own `output/<stem>/` folder automatically.

With `--tile-print`, large PNGs are also split into `output/<project>/tiles/` with an
**assembly guide** PDF listing each row/column tile.

7. **Value & notan study** (`output/chromamatch_value_study.pdf`) — grayscale value map
   plus simplified 3-value and 5-value notans for tonal planning.
8. **Temperature map** (`output/chromamatch_temperature.pdf`) — a warm/cool tint of the
   image (orange = warm, blue = cool, gray = neutral) plus a simplified
   warm/neutral/cool zone block-in, for planning color-temperature shifts (key
   for believable skin).
9. **Edge map** (`output/chromamatch_edge_map.pdf`) — a "lost-and-found" plate where
   line darkness scales with local contrast (hard edges crisp, soft edges
   faint), plus a hard-edges-only plate showing the edges to keep sharp.
10. **Style comparison** (`output/chromamatch_style_compare.pdf`) — when `--style all`
    or multiple styles are requested, a contact sheet of posterized previews.

The 1:1 sheets are sized to your `--canvas-width`/`--canvas-height` and tile
across multiple printer pages. Each sheet has **corner crop marks and
edge-midpoint registration crosses** to help you align the assembled pages.

The console also prints a **coverage report** (the % of canvas area each color
occupies, largest first) so you know how much of each mix to prepare. The same
percentages appear on the palette sheet and the outline plates, and recipes are
shown as a **base mix + white ratio** (e.g. `54% French, 46% Cadmium
(+white 1:6.7)`).

---

## 5. Examples

**Portrait, 18×24" canvas, 1" grid, 20 colors, emphasize the face:**

```bash
python Chromamatch.py -i input/portrait.jpg -k 20 -wi 18 -he 24 -g 1 --portrait
```

**Stronger skin emphasis (more palette colors land on the face):**

```bash
python Chromamatch.py -i input/portrait.jpg -k 24 --portrait --face-weight 9
```

**Landscape / still life (no portrait weighting), 16×12":**

```bash
python Chromamatch.py -i input/landscape.jpg -k 16 -wi 16 -he 12 -g 2
```

**Ask for a recommended color count first:**

```bash
python Chromamatch.py -i input/portrait.jpg --suggest-k
```

**Correct a color cast with a gray card (or gray-world auto):**

```bash
python Chromamatch.py -i input/portrait.jpg -k 20 --portrait --wb-ref input/graycard.jpg
python Chromamatch.py -i input/portrait.jpg -k 20 --portrait --white-balance gray-world
```

**Use a specific calibrated paint database:**

```bash
python Chromamatch.py -i input/portrait.jpg -k 20 --portrait --paint-db my_artspectrum.json
```

**Custom output names / folder:**

```bash
python Chromamatch.py -i input/portrait.jpg --out-palette output/palette.pdf --out-canvas-outlines output/outlines.pdf
```

---

## 6. Choosing settings

- **`-k` (colors):** start around **12–16** for simple subjects, **18–24** for
  portraits where you want smooth skin transitions. More colors = finer mixes but
  more swatches to manage. Run `--suggest-k` first to get a data-driven starting
  point for your specific image.
- **White balance:** if the photo has a color cast, use `--wb-ref graycard.jpg`
  (most accurate) or `--white-balance gray-world`, so recipes match the subject's
  true colors rather than the cast.
- **Canvas size / grid:** set `-wi`/`-he` to your actual canvas and `-g` to the
  grid you'll draw on it (commonly 1"–2"). The reference prints at 1:1 so the
  grid matches your surface.
- **`--portrait`:** turn on for faces. It detects the face and weights skin
  pixels so k-means assigns more clusters to the critical skin band instead of a
  large flat background. If no face is found it falls back to normal clustering
  and tells you so in the `[2/6]` line.

---

## 7. Accuracy: calibrate to your real paints

By default ChromaMatch uses published masstone values for the limited palette.
For recipes and ΔE scores that reflect **your** tubes and medium, calibrate with
`calibrate_paints.py`. There are two levels:

- **Masstone (quick):** one swatch per paint → single-constant mixing.
- **Tint-ramp (accurate):** each color also mixed with white at several ratios →
  fits per-pigment absorption (K) and scattering (S) for **two-constant** mixing,
  which reproduces white tints and muted neutrals/grays far better.

When a calibrated `paint_database.json` is present, ChromaMatch loads it
automatically and prints `Mixing model: two-constant Kubelka-Munk` (or
`single-constant`). Full step-by-step instructions, including the exact commands,
are in **[CALIBRATION.md](CALIBRATION.md)**.

Quick reference:

```bash
# quick masstone calibration
python calibrate_paints.py template
python calibrate_paints.py sample swatches.jpg --white-ref graycard.jpg

# accurate tint-ramp calibration
python calibrate_paints.py template-ramp
python calibrate_paints.py sample-ramp ramp.jpg --white-ref graycard.jpg
```

---

## 8. Recommended workflow

1. **(Once)** Calibrate your paints — ideally the tint ramp — so recipes match
   your tubes. See [CALIBRATION.md](CALIBRATION.md).
2. Pick and lightly prepare your reference photo (good lighting, correct
   orientation).
3. Run ChromaMatch with your canvas size and color count (use `--portrait` for
   faces).
4. Check the **palette PDF**: review names, recipes, and ΔE scores. Anything
   "poor" usually means a muted color that benefits from tint-ramp calibration.
5. Print the **original** and **outline/posterized** sheets at 1:1; assemble the
   tiled pages.
6. Use the **value/notan study** to plan your tonal structure before color.
7. Mix from the recipes, block in by value, then refine using the outline plates.

---

## 9. Troubleshooting

- **`error: the following arguments are required: -i/--input`** — you must pass an
  input image with `-i`.
- **Canvas/`-k` out of range** — `-k` must be 2–40; canvas width/height 4–48".
- **`-h` doesn't set height** — use **`-he`** for height; `-h` is `--help`.
- **No face detected in portrait mode** — the `[2/6]` line will say so and fall
  back to normal clustering. Try a clearer, front-facing, well-lit photo, or omit
  `--portrait`.
- **ΔE scores poor on grays/neutrals** — switch to tint-ramp (two-constant)
  calibration (see [CALIBRATION.md](CALIBRATION.md)).
- **Recipes/colors look off** — calibrate your paints, and make sure any custom
  `--paint-db` file is valid JSON.

---

## Files

| File | Purpose |
| --- | --- |
| `Chromamatch.py` | Main tool — generates the studio PDFs. |
| `calibrate_paints.py` | Calibrate the paint database to your real tubes. |
| `CALIBRATION.md` | Step-by-step calibration instructions. |
| `STYLES.md` | Planned master-painter style profiles (Sargent, Zorn, Rembrandt, etc.) and how they differ. |
| `paint_database.json` | Your calibrated paints (auto-loaded if present). |
