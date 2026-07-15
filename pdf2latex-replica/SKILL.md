---
name: pdf2latex-replica
description: Reconstruct the distinctive first page of an academic paper PDF as a visually faithful, normally editable LaTeX template. Use when Codex needs to turn another institution's paper design into reusable LaTeX while preserving typography, title/author/affiliation/abstract modules, column geometry, logos, images, rules, and colored regions. Extract raster assets from rendered PDF regions, but rebuild textual content as semantic LaTeX rather than a screenshot or one absolutely positioned box per line.
---

# PDF to Editable LaTeX Replica

Rebuild a PDF's first-page design as an editable LaTeX project. Treat the source PDF as a visual reference, not as a stream of lines to pin to coordinates. Complete the reconstruction, compilation, and visual QA autonomously; extraction alone is not a finished result.

## Required outcome

Deliver:

```text
output/
├── main.tex          # compilable entry point
├── content.tex       # title, authors, affiliations, abstract, metadata
├── template.sty      # layout, fonts, colors, reusable first-page macros
├── assets/           # cropped logos and genuine image elements only
└── reference/        # source-page render and final visual diff
```

The user must be able to edit `content.tex`, change title length, authors, affiliations, abstract text, and body text, then recompile without manually changing coordinates.

## Core constraints

- Rebuild text as LaTeX text. Never screenshot a title, author list, affiliation, abstract, footer, or other content the user may edit.
- Use raster crops only for genuine image content: logos, photographs, complex illustrations, or decorative artwork that cannot be reproduced economically in TikZ.
- Prefer normal vertical flow, `minipage`, `tabularx`, `parbox`, `multicol`, and reusable macros.
- Permit absolute positioning only for top-level decorative assets or stable modules. Never emit one `textblock` per PDF line as the final template.
- Preserve design hierarchy before body-page fidelity. The first page is the primary target unless the user explicitly requests the whole paper.
- Do not silently redistribute extracted embedded fonts. Record the exact PDF font names; package font files only when the user owns or is licensed to use them.
- Isolate branding behind macros such as `\LabLogoFile` and `\LabName`. When the user provides replacement branding, fit it into the detected source module while preserving aspect ratio. Otherwise retain a clearly marked placeholder rather than implying source-institution affiliation.

## Workflow

### 1. Inspect and extract the source

Resolve `SKILL_DIR` to the directory containing this loaded `SKILL.md`; never
assume a fixed installation path. Run the bundled analyzer, defaulting to the
first page and using a fresh work directory for each source PDF:

```bash
PY="${PYTHON:-python3}"
SKILL_DIR="/absolute/path/to/pdf2latex-replica"
$PY "$SKILL_DIR/scripts/extract.py" paper.pdf --out work/reference --pages 1
```

This writes page renders, `layout.json`, `fonts.json`, and screenshot crops of embedded image regions. Read `layout.json` and inspect `page-001.png` visually before writing LaTeX.

For a logo or artwork that is composed of vector paths, masks, or several PDF objects, crop the rendered region explicitly:

```bash
$PY "$SKILL_DIR/scripts/crop_region.py" paper.pdf --page 1 --bbox x0,y0,x1,y1 \
  --out output/assets/lab-logo.png --dpi 300
```

Coordinates are PDF points from the top-left and can be taken from `layout.json`. Expand the crop slightly to avoid clipped antialiasing. Crop from the page render rather than extracting raw XObjects when masks or color spaces render incorrectly.

### 2. Build a page model

Identify these modules from the screenshot and extraction data:

1. page geometry and margins;
2. branding/header band, logo, project or lab name;
3. title block;
4. author and affiliation block;
5. abstract, metadata, keywords, or highlights box;
6. first-page body columns and section start;
7. rules, boxes, background fills, and decorative assets;
8. footer, page number, or publication metadata.

Record module bounds, alignment, internal padding, dominant font family, font size, weight, line spacing, and colors. Use span-level font data from `layout.json`; use the screenshot to resolve grouping and visual intent.

### 3. Reconstruct semantically

Put editable values in `content.tex`, for example:

```latex
\newcommand{\PaperTitle}{Editable paper title}
\newcommand{\PaperAuthors}{First Author, Second Author}
\newcommand{\PaperAffiliations}{Institution or laboratory}
\newcommand{\PaperAbstract}{Editable abstract text.}
```

Put design rules in `template.sty`. Define a first-page macro that consumes the content macros. Keep title, authors, affiliations, and abstract as flowing text inside bounded modules.

Use `fontspec` with LuaLaTeX/XeLaTeX when the exact licensed font is available. Otherwise choose the closest metrically compatible TeX/Overleaf font and document the substitution in a source comment. Do not depend on a local system font unless the user accepts a machine-specific template; prefer a portable TeX Gyre family when appropriate. Match in this order: family class, width, x-height, weight, then exact glyph appearance.

Recreate solid fills, thin rules, rounded boxes, and simple vector motifs with `xcolor`, `tcolorbox`, or TikZ. Rasterize only genuinely complex artwork. Keep body text in normal one- or two-column LaTeX flow.

### 4. Compile and compare

Compile from the output directory:

```bash
tectonic --untrusted --keep-logs --print main.tex
```

If Tectonic cannot access its package cache, use an installed `xelatex`/`lualatex` toolchain or obtain the required network approval. Inspect the first actual `!` error in the log, fix it, and compile again; never treat package-fetch noise as a layout result.

Render and compare page 1:

```bash
$PY "$SKILL_DIR/scripts/compare_pages.py" paper.pdf output/main.pdf \
  --reference-page 1 --candidate-page 1 --out output/reference
```

Inspect `reference.png`, `candidate.png`, and `diff.png`. Iterate on geometry in this order:

1. page size, margins, and column widths;
2. module positions and dimensions;
3. font family and metrics;
4. font sizes, leading, and paragraph spacing;
5. colors, rules, and image crops.

Do not optimize only for a numeric pixel score: antialiasing and font rasterizers vary. Use the diff to locate errors, then inspect the actual pages.

### 5. Prove editability

Before delivery:

1. replace the title with a version about 30% longer;
2. add one author and one affiliation;
3. add two sentences to the abstract;
4. compile and inspect for clipping, overlap, or broken column flow;
5. restore the requested content and compile again.

If a module cannot tolerate realistic content changes, refactor it to flow normally. A visually exact but line-pinned replica is a reference artifact, not an editable template.

## Special cases

- **Text rendered as outlines:** use OCR or visual transcription, then rebuild as real text. Do not preserve outlined text as the editable result.
- **Scanned PDF:** OCR page 1 first; verify every title, author, and affiliation manually.
- **Mixed fonts within one line:** preserve span-level emphasis in semantic LaTeX; do not collapse the whole line to one style.
- **Unknown proprietary font:** report the PDF font name and use a close substitute. Do not claim an exact match.
- **Logos containing text:** keep the complete official mark as an image if it is a brand asset; do not OCR and reconstruct the lettering.
- **Copyright and branding:** produce an editable technical replica for the user's authorized use. Do not imply affiliation with the source institution.

## Acceptance checks

- `main.tex` compiles without manual edits.
- The first page matches the source's module geometry, hierarchy, typography, colors, and assets closely.
- Editable content is centralized in `content.tex`.
- No editable text is baked into screenshots.
- No per-line absolute-positioning strategy is used in the final template.
- Logo and image crops are sharp, correctly colored, and not clipped.
- A longer-title/author/abstract smoke test compiles and remains usable.
- Final page renders and visual diff are included under `reference/`.
- Shared JSON reports contain no absolute local paths unless the user explicitly
  requests them.
