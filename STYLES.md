# ChromaMatch Style Profiles

ChromaMatch style profiles reshape **how your subject is simplified for painting** ù region
boundaries, value masses, edge emphasis, and warm/cool organization ù while keeping the
**palette colors and mixing recipes** tied to your reference photo.

Style does **not** mean brushstroke imitation or neural ùmake it look like Van Gogh.ù It
means: *if you were blocking in this portrait using that masterùs habitual decisions, what
would the posterized map and outline plates look like?*

---

## How styles differ in the pipeline

Each profile is a preset over parameters ChromaMatch already computes (or will compute):

| Lever | What it controls |
| --- | --- |
| **Value bands** | How many tonal masses the block-in uses (3-value notan vs 5-value, etc.) |
| **Region merge** | How aggressively adjacent similar areas are combined into broader shapes |
| **Edge keep %** | What fraction of detected edges survive on the outline plates |
| **Lost-edge bias** | Whether soft boundaries fade in shadow, halftone, or background |
| **Temperature push** | How strongly warm lights and cool shadows are separated for planning |
| **Focal edge bias** | Whether hard edges cluster on eyes, mouth, nose, hair silhouette |
| **Chroma discipline** | How tightly colors are pulled toward neutrals vs allowed to stay vivid |

Styled outputs are planned as separate files (e.g. `chromamatch_canvas_posterized_sargent.pdf`).
The palette companion and recipes stay unchanged.

---

## Recommended implementation order

| Priority | Style | Why first |
| --- | --- | --- |
| 1 | **Sargent** | Best general portrait block-in; broad masses + selective hard edges |
| 2 | **Zorn** | Natural fit for ChromaMatchùs limited palette; few values, warm/cool via white |
| 3 | **Rembrandt** | Classic chiaroscuro portrait logic; strong teaching value |
| 4 | **Vermeer** | Soft north-light portraits; quiet edges and subtle transitions |
| 5 | **Velùzquez** | Atmospheric lost edges; excellent for pushing edge-map workflow |
| 6 | **Caravaggio** | Extreme light/dark; good for dramatic single-source setups |
| 7 | **Fechin** | Painterly portraits with broken edges; bridges realism and looseness |
| 8 | **Hals** | Fast, direct alla prima; minimal edge commitment |
| 9 | **Bouguereau** | Academic smooth skin; many subtle value steps, almost no hard outlines |
| 10 | **Repin** | Structured Russian realism; clear value architecture |
| 11 | **Titian** | Renaissance warmth; temperature-led form building |
| 12 | **Van Gogh** | Expressive contour and color vibration; less ideal for subtle portraits |
| 13 | **Degas** | Asymmetric cropping and cut silhouettes; more compositional than color |
| 14 | **Toulouse-Lautrec** | Poster-flat planes; graphic outline emphasis |

---

## Style profiles at a glance

| Style | Value masses | Region merge | Edges kept | Lost edges | Temperature | Best for |
| --- | --- | --- | --- | --- | --- | --- |
| **Sargent** | 4ù5 | High | Few (~30%) | Background + shadow | Moderate | General portraits, confident block-in |
| **Zorn** | 3ù4 | High | Very few (~25%) | Heavy in shadow | Strong warm/cool | Limited-palette painters, outdoor light |
| **Rembrandt** | 3ù4 | Medium | Medium (~45%) | Heavy in dark half | Strong warm light / cool shadow | Dramatic studio light, older subjects |
| **Vermeer** | 5ù6 | Medium-low | Few (~30%) | Soft everywhere | Subtle | Quiet north light, young skin, stillness |
| **Velùzquez** | 4ù5 | High | Very few (~20%) | Very heavy | Moderate | Atmospheric portraits, soft backgrounds |
| **Caravaggio** | 2ù3 | High | Medium (~40%) | Extreme in shadow | Moderate | Single hard light, theatrical mood |
| **Fechin** | 4ù5 | Low | Many (~55%) | Selective (detail areas) | Moderate | Painterly realism, visible brush logic |
| **Hals** | 4 | Medium | Few (~30%) | Medium | Light | Quick studies, lively expression |
| **Bouguereau** | 6ù8 | Low | Very few (~15%) | Ubiquitous | Subtle | Smooth blended skin, academic finish |
| **Repin** | 5 | Medium | Medium (~40%) | Medium in shadow | Moderate | Narrative portraits, clear structure |
| **Titian** | 4ù5 | Medium | Medium (~35%) | Soft transitions | Strong warm | Warm Renaissance glow, rich skin |
| **Van Gogh** | 5ù6 | Low | Many (~60%) | Low (contour-forward) | Strong complements | Expressive color, less photographic |
| **Degas** | 4 | Medium-high | Medium (~40%) | Silhouette-led | Moderate | Off-center crops, movement, pastels/oil |
| **Toulouse-Lautrec** | 3ù4 | Very high | Many (~50%) | Low | Flat zones | Graphic shapes, strong outlines |

*(Percentages are illustrative targets for the edge-map filter, not final tuned values.)*

---

## Individual profiles

### Sargent *(recommended default)*

**Habit:** Alla prima, big brush, resolve the big value relationships first, add hard detail
only where the viewer lands ù eyes, mouth, hair against sky.

| Aspect | Sargent approach |
| --- | --- |
| Posterized | Broad, clean shadow shapes; fewer color switches in the face |
| Outlines | Sparse; hard edges at focal features and silhouette only |
| Values | 4ù5 masses; shadow often one flat shape |
| Temperature | Warm lights, cooler shadows ù visible but not exaggerated |
| Risk if over-applied | Face can look too simplified; needs focal edge bias on features |

**Good reference mindset:** *ùDonùt paint the nostril until the cheek shadow is right.ù*

---

### Zorn

**Habit:** Limited palette (white + yellow ochre + cadmium red + ivory black + optional blue),
few values, outdoor Scandinavian light. ChromaMatchùs default Geneva/Carder set is already
close to this world.

| Aspect | Zorn approach |
| --- | --- |
| Posterized | Aggressive merge to 3ù4 value families |
| Outlines | Minimal; silhouette and one or two facial accents |
| Values | Strong separation: light / halftone / shadow (+ optional deep accent) |
| Temperature | Warm skin in light, cool grey-violet in shadow ù pushed harder than Sargent |
| Risk if over-applied | Midtones can collapse; needs enough `-k` for skin nuance |

**Good reference mindset:** *ùMix fewer paints, but get the temperature shift right.ù*

---

### Rembrandt

**Habit:** Chiaroscuro ù a cone of warm light in a cool dark room. Form emerges from
light; shadow is mostly lost edge and suggestion.

| Aspect | Rembrandt approach |
| --- | --- |
| Posterized | Dark half simplified; lit side keeps more structure |
| Outlines | Edges preserved on lit form; dissolved in shadow and background |
| Values | 3ù4 dramatic bands; midtones compressed |
| Temperature | Warm highlight, cool shadow ù strong teaching contrast |
| Risk if over-applied | Portrait can go muddy if shadow merges too aggressively |

**Good reference mindset:** *ùPaint the light, not the local color in shadow.ù*

---

### Vermeer

**Habit:** Soft north-window light, restrained palette, slow transitions, almost no hard
contour. Quiet, luminous, domestic.

| Aspect | Vermeer approach |
| --- | --- |
| Posterized | More regions than Zorn but soft boundaries between them |
| Outlines | Very sparse; edges avoided in favour of value shift |
| Values | 5ù6 gentle steps; narrow total range |
| Temperature | Subtle; cool window light on warm skin |
| Risk if over-applied | Can look flat without enough value separation |

**Good reference mindset:** *ùTurn the form with value, not line.ù*

---

### Velùzquez

**Habit:** Atmosphere dissolves edges; only the kingùs face (or your focal point) stays
sharp. Background and costume melt into air.

| Aspect | Velùzquez approach |
| --- | --- |
| Posterized | Focal zone detailed; periphery merged into atmosphere |
| Outlines | Extremely few; silhouette + focal features |
| Values | 4ù5 masses with soft transitions |
| Temperature | Silvery neutrals; restrained chroma |
| Risk if over-applied | Everything except the face can disappear |

**Good reference mindset:** *ùOne sharp area; let the rest breathe.ù*

---

### Caravaggio

**Habit:** Binary light ù figure lit, ground dark. Sculpture-in-a-spotlight. Even more
extreme than Rembrandt.

| Aspect | Caravaggio approach |
| --- | --- |
| Posterized | Near-binary light/shadow split |
| Outlines | Edges on lit contour; shadow side often one shape |
| Values | 2ù3 bands |
| Temperature | Moderate; drama comes from value, not hue |
| Risk if over-applied | Harsh on gentle portraits; best for strong single-source setups |

**Good reference mindset:** *ùIs the subject in the light or in the dark? Pick one.ù*

---

### Fechin

**Habit:** Russian-American painterly realism ù broken colour, lively edges in the lit
areas, abstraction in shadow. Teaches *where* to be precise.

| Aspect | Fechin approach |
| --- | --- |
| Posterized | More regions than Sargent; lit side stays active |
| Outlines | Moderate-to-many; detail clusters on face and hands |
| Values | 4ù5 with energetic midtone variation |
| Temperature | Visible warm/cool shifts |
| Risk if over-applied | Can feel busy; needs portrait mode for skin priority |

**Good reference mindset:** *ùLoose everywhere except where the soul of the face is.ù*

---

### Hals (Frans Hals)

**Habit:** Direct, fast, swagger portraits. A few slashing dark accents, otherwise broad
and fresh.

| Aspect | Hals approach |
| --- | --- |
| Posterized | Simple masses; dark accents separate from mid-light |
| Outlines | Few; eyes and mouth priority |
| Values | 4 clear bands |
| Temperature | Light touch |
| Risk if over-applied | Can look cartoonish without enough value range |

**Good reference mindset:** *ùSay it in four strokes, not forty.ù*

---

### Bouguereau

**Habit:** Academic perfection ù porcelain skin, imperceptible transitions, almost no
visible contour. The opposite of Sargentùs block-in logic.

| Aspect | Bouguereau approach |
| --- | --- |
| Posterized | Many subtle value steps in skin (high `-k` helpful) |
| Outlines | Nearly none; anti-outline workflow |
| Values | 6ù8 gentle steps |
| Temperature | Very subtle |
| Risk if over-applied | Overwhelming number of mixes; poor match for limited-palette painters |

**Good reference mindset:** *ùBlend until the edge vanishes.ù* (Useful as a *finish* reference, not a block-in map.)

---

### Repin

**Habit:** Russian narrative realism ù solid drawing, clear value architecture, emotional
directness without expressionist distortion.

| Aspect | Repin approach |
| --- | --- |
| Posterized | Structured; shadow shapes readable and purposeful |
| Outlines | Moderate; supports narrative clarity |
| Values | 5 balanced bands |
| Temperature | Moderate |
| Risk if over-applied | Can feel illustrative if edges are too uniform |

**Good reference mindset:** *ùEvery shadow shape should tell you about the form.ù*

---

### Titian

**Habit:** Renaissance warmth ù build form through glazed temperature shifts more than
hard value jumps.

| Aspect | Titian approach |
| --- | --- |
| Posterized | Temperature zones slightly more important than value zones |
| Outlines | Soft; contour secondary to warm/cool |
| Values | 4ù5 with warm bias in lights |
| Temperature | Strong ù primary teaching axis |
| Risk if over-applied | Value structure can feel weak without enough edge discipline |

**Good reference mindset:** *ùWarm the light, cool the turn, warm the shadow bounce.ù*

---

### Van Gogh

**Habit:** Expressive contour, complementary colour vibration, directional rhythm. Teaches
colour energy more than accurate portrait structure.

| Aspect | Van Gogh approach |
| --- | --- |
| Posterized | More regions; neighbours often complementary |
| Outlines | Many; contour is structural |
| Values | 5ù6 active bands |
| Temperature | Strong complementary push |
| Risk if over-applied | Poor fit for subtle likeness; best for colour-study portraits |

**Good reference mindset:** *ùLet adjacent colours argue and harmonise.ù*

---

### Degas

**Habit:** Cropped, asymmetric compositions; cut silhouettes; movement over finish. More
about **design** than classical portrait block-in.

| Aspect | Degas approach |
| --- | --- |
| Posterized | Silhouette-first; interior simplified |
| Outlines | Medium; contour of cut-off forms matters |
| Values | 4 masses |
| Temperature | Moderate |
| Risk if over-applied | Style is compositional ù less useful without crop/aspect control |

**Good reference mindset:** *ùThe edge of the hat against the wall is the painting.ù*

---

### Toulouse-Lautrec

**Habit:** Poster-flat colour areas, strong outline, graphic simplification. Closer to
printmaking than oil glazing.

| Aspect | Toulouse-Lautrec approach |
| --- | --- |
| Posterized | Very few flat planes |
| Outlines | Strong; outline *is* the style |
| Values | 3ù4 flat zones |
| Temperature | Zone-based (warm skin / cool background blocks) |
| Risk if over-applied | Likeness suffers; best for character studies |

**Good reference mindset:** *ùColour shapes first, modelling second.ù*

---

## Choosing a style for your portrait

| Your goal | Start with |
| --- | --- |
| First time using styled outputs | **Sargent** |
| Painting with a limited palette (Carder / Zorn set) | **Zorn** |
| Dramatic single studio light | **Rembrandt** or **Caravaggio** |
| Soft window light, young subject | **Vermeer** |
| Atmospheric background, sharp face | **Velùzquez** |
| Painterly but realistic | **Fechin** |
| Quick expressive study | **Hals** |
| Smooth academic skin (finish reference) | **Bouguereau** |
| Colour-energy study | **Van Gogh** or **Titian** |
| Graphic / poster-like simplification | **Toulouse-Lautrec** |

---

## CLI

```bash
# Default (no style) ù current behaviour
python Chromamatch.py -i input/portrait.jpg -k 20 --portrait

# Styled posterized + outlines alongside standard outputs
python Chromamatch.py -i input/portrait.jpg -k 20 --portrait --style sargent
python Chromamatch.py -i input/portrait.jpg -k 20 --portrait --style zorn
python Chromamatch.py -i input/portrait.jpg -k 20 --portrait --style rembrandt
```

**Implemented:** all fourteen profiles (`sargent`, `zorn`, `rembrandt`, `vermeer`,
`velazquez`, `caravaggio`, `fechin`, `hals`, `bouguereau`, `repin`, `titian`,
`van-gogh`, `degas`, `toulouse-lautrec`).

Edit or extend profiles in **`styles.json`** (auto-loaded). Optional fields include
`temperature_push` (warm-shift for Titian-style posterized/temperature maps) and all
merge/edge parameters documented per profile below.

Styled files will use a suffix, e.g.:

- `output/chromamatch_canvas_posterized_sargent.pdf`
- `output/chromamatch_canvas_outlines_sargent_03_Deep_Scarlet.png`

The palette PDF and recipes are **not** suffixed ù they always describe your photoùs colours.

---

## What styles are *not* (yet)

- **Brushstroke texture** ù no impasto simulation in v1
- **Neural style transfer** ù no ùmake my photo look like a Van Gogh paintingù
- **Palette changes** ù styles do not swap your tube recipes for historical pigments
- **Composition crop** ù Degas-style asymmetry would need a separate crop tool

These may appear later as optional experimental modes, clearly separated from the
paintable workflow.
