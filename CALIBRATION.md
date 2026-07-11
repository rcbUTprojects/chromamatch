# ChromaMatch Paint Calibration

Calibrate ChromaMatch to the **real colors of your own paints** (Art Spectrum
tubes + your DrawMixPaint slow-drying medium) instead of the generic published
values. After calibration, the mixing recipes and **dE match scores** reflect
what *you* will actually mix on your palette.

This is done with the standalone `calibrate_paints.py` tool. You paint a small
chart of your 5 paints, photograph it, and the tool reads each color and writes
`paint_database.json`, which `Chromamatch.py` then uses automatically.

There are **two levels** of calibration:

1. **Masstone (quick)**  one full-strength swatch per paint. Fast, good enough
   for vivid colors. Uses the *single-constant* mixing model. (Steps 17 below.)
2. **Tint-ramp (accurate)**  each color also painted mixed with white at a few
   ratios. The tool then fits each pigment's **absorption (K)** and
   **scattering (S)** separately, enabling the *two-constant* model that
   reproduces **white tints and muted neutrals/grays** far more faithfully.
   (See "Advanced: tint-ramp calibration" near the end.)

Start with masstone; move to the tint ramp if your grays/skin tints score
"fair" or "poor".

---

## What you need

- Your 5 paints: Titanium White, Burnt Umber, French Ultramarine, Cadmium
  Yellow, Alizarin Crimson (plus your usual medium).
- A white painting surface (canvas/board/primed paper).
- A camera or phone.
- **Optional but recommended:** a neutral **gray card** (or any known-neutral
  gray/white card) for accurate white balance.

---

## Step 1  Print the layout sheet (optional helper)

This generates a reference sheet showing the boxes and the **exact paint order**.
Keep it beside you while painting so the order matches what the tool expects.

```bash
python calibrate_paints.py template
```

Output: `calibration_template.png`. Paint order (left to right) is:

1. Titanium White
2. Burnt Umber
3. French Ultramarine
4. Cadmium Yellow
5. Alizarin Crimson

> You do **not** paint on the printout. It's just a reference for layout/order.

---

## Step 2  Paint the chart

On your white surface, paint **5 swatches in a single row, left to right, in the
order above**. For each swatch:

- Use the paint at **full strength (masstone)**  straight from the tube mixed
  only with your normal amount of medium. **Do not add white** (white is its own
  swatch).
- Make each patch **opaque and even** (no streaks, no visible ground showing
  through), at least ~3-4 cm square.
- Leave a clear white gap between swatches.

Let it set enough to photograph without wet glare if possible.

---

## Step 3  Photograph it

- Shoot in **even, neutral light**  north-facing daylight or a 5000-5500K lamp.
  Avoid mixed lighting (window + warm bulb) and colored walls nearby.
- Keep the surface **flat and parallel** to the camera; fill the frame with the
  chart.
- **Avoid glare/specular highlights** on the wet paint  angle slightly or use
  diffuse light.
- Turn **off** any "auto enhance / vivid / HDR" filters. Shoot as plain as
  possible.
- If you have a gray card, photograph it **in the same light**, either in the
  same shot or a separate close-up.

Transfer the photo(s) to the `chromamatch` folder.

---

## Step 4  Crop

Crop the chart photo **tightly to the swatch row**  the left edge of the first
swatch to the right edge of the last, top and bottom just outside the paint.
Even spacing helps the tool center on each patch. Save it (e.g. `swatches.jpg`).

If using a gray card, also save a crop of just the card (e.g. `graycard.jpg`).

---

## Step 5  Run the calibrator

**Without a gray card:**

```bash
python calibrate_paints.py sample swatches.jpg
```

**With a gray card (recommended  corrects color casts):**

```bash
python calibrate_paints.py sample swatches.jpg --white-ref graycard.jpg
```

You'll see each paint's measured color, for example:

```
  1. Titanium White         RGB=(251, 251, 251)  LAB=[98.5, 0.0, 0.0]
  2. Burnt Umber            RGB=(88, 41, 41)      LAB=[23.0, 21.5, 10.0]
  ...
Wrote calibrated paint database: paint_database.json
Wrote sampling preview (verify the boxes land on each swatch): calibration_preview.png
```

Two files are written:

- **`paint_database.json`**  your calibrated paints.
- **`calibration_preview.png`**  your photo with a box drawn where each color
  was sampled.

---

## Step 6  Verify

Open **`calibration_preview.png`** and confirm each sampling box sits **inside a
swatch** (not on a gap, edge, or glare spot) and that the order is correct.

If a box is off, re-crop more tightly and re-run, or adjust the sampled area:

```bash
# Sample a smaller central region of each cell (default 0.4)
python calibrate_paints.py sample swatches.jpg --sample-frac 0.3
```

---

## Step 7  Use it in ChromaMatch

If `paint_database.json` is in the same folder, ChromaMatch loads it
**automatically**:

```bash
python Chromamatch.py -i myphoto.jpg -k 20 -wi 18 -he 24 --grid-size 1
```

You'll see: `Using calibrated paint database: paint_database.json (5 paints)`.

To use a specific file or keep several:

```bash
python Chromamatch.py -i myphoto.jpg --paint-db my_artspectrum.json
```

To temporarily ignore calibration, rename/move `paint_database.json`.

When the database carries K/S data, ChromaMatch prints
`Mixing model: two-constant Kubelka-Munk`; otherwise it prints
`single-constant`.

---

## Advanced: tint-ramp (two-constant) calibration

This upgrade is the proper fix for muted neutrals, grays, and skin tints scoring
"fair"/"poor". Instead of one masstone per paint, you paint each **colored**
paint as a small **ramp**: full strength, then mixed with white at a few ratios.
The tool fits each pigment's absorption **K** and scattering **S** per channel,
which models white tinting correctly.

### A. Print the ramp layout

```bash
python calibrate_paints.py template-ramp
```

Output `calibration_ramp_template.png`. Rows are paints (white first), columns
are colorant:white ratios. With the default `--concentrations 1,0.5,0.25,0.125`
the columns are **Masstone, 1:1, 1:3, 1:7** (colorant : white, by volume).

### B. Paint the ramp

- **Mix by VOLUME**  equal blobs = 1:1, one part color to three parts white =
  1:3, etc. Be consistent; the ratios are what the fit relies on.
- **Titanium White row:** paint **only the masstone** (first cell). The other
  white cells stay blank.
- **Each colored row:** masstone in the first cell, then the white mixes across.
- Keep patches opaque, even, and well separated, same as before.

### C. Photograph & crop

Same rules as Steps 34: neutral light, no glare, no "vivid" filter, gray card
if you have one. Crop **tightly to the full grid** (all rows and columns). Save
as e.g. `ramp.jpg`.

### D. Fit K and S

```bash
# without gray card
python calibrate_paints.py sample-ramp ramp.jpg

# with gray card (recommended)
python calibrate_paints.py sample-ramp ramp.jpg --white-ref graycard.jpg
```

You'll see fitted coefficients per paint, e.g.:

```
  Titanium White         (reference)  K=[0.002, 0.002, 0.002]  S=[1, 1, 1]
  Burnt Umber            K=[0.21, 0.61, 1.2]  S=[0.42, 0.4, 0.39]
  ...
Wrote calibrated paint database (tint-ramp / two-constant): paint_database.json
```

The output `paint_database.json` now contains `lab`, `weight`, **`K`**, and
**`S`** for each paint. ChromaMatch auto-detects K/S and switches to the
two-constant model  no other change needed.

### Notes

- **Custom ratios:** use any steps you like via `--concentrations`, but the
  first must be `1.0` (masstone) and you need **at least 2 steps** (more steps =
  a more robust fit). Use the *same* `--concentrations` for `template-ramp` and
  `sample-ramp`.
- **Custom paints/order:** `--names` and `--white-name` work the same as for
  `sample` (white must be one of the names).
- **Mixed result:** if any paint lacks K/S, ChromaMatch falls back to the
  single-constant model for the whole palette, so always calibrate the full set
  in one ramp pass.

---

## Tips & troubleshooting

- **Colors look off / too saturated:** lighting or a phone "vivid" filter is the
  usual cause. Reshoot in neutral light with enhancements off, and use a gray
  card with `--white-ref`.
- **dE scores still show "poor" on grays:** single-constant (masstone-only)
  Kubelka-Munk overshoots chroma for muted neutrals. Switch to the **tint-ramp
  (two-constant)** calibration above; it models white tinting properly and
  brings grays/skin tints back into range.
- **Different layout:** if you paint a 5x1 row it just works. For other grids,
  pass `--rows` / `--cols`. The names map **row-major** (left-to-right, then top
  -to-bottom).
- **Different paints / names:** override with
  `--names "Titanium White,Burnt Umber,..."` (and optionally
  `--weights "1.4,0.8,..."`). Use the same `--names` for both `template` and
  `sample`.
- **Re-calibrate** whenever you change brand, a specific tube, or your medium
  ratio.

---

## Command reference

| Command | Purpose |
| --- | --- |
| `python calibrate_paints.py template` | Write `calibration_template.png` layout/order sheet. |
| `python calibrate_paints.py sample PHOTO` | Sample swatches ? `paint_database.json` + preview. |
| `python calibrate_paints.py sample PHOTO --white-ref CARD` | Same, with gray-card white balance. |
| `python calibrate_paints.py template-ramp` | Write `calibration_ramp_template.png` tint-ramp sheet. |
| `python calibrate_paints.py sample-ramp PHOTO` | Fit K/S from a ramp photo -> two-constant `paint_database.json`. |
| `python Chromamatch.py -i IMG ...` | Auto-loads `paint_database.json` if present. |
| `python Chromamatch.py -i IMG --portrait` | Portrait mode: weight palette toward facial skin tones. |
| `python Chromamatch.py -i IMG --paint-db FILE` | Load a specific calibrated database. |

Key `sample` options: `--names`, `--weights`, `--rows`, `--cols`,
`--white-ref`, `--sample-frac`, `--out`, `--preview`.

Key `sample-ramp` options: `--names`, `--white-name`, `--weights`,
`--concentrations`, `--white-ref`, `--sample-frac`, `--out`, `--preview`.
