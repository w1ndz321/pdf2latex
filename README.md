# PDF2LaTeX Replica

[![Validate](https://github.com/w1ndz321/pdf2latex/actions/workflows/validate.yml/badge.svg)](https://github.com/w1ndz321/pdf2latex/actions/workflows/validate.yml)
[![License: MIT](https://img.shields.io/badge/License-MIT-blue.svg)](LICENSE)
![Status: Public Beta](https://img.shields.io/badge/status-public%20beta-orange)

**Turn the distinctive first page of an academic PDF into a visually faithful, Overleaf-ready, genuinely editable LaTeX template.**

> 把学术论文 PDF 最有辨识度的第一页，重建为高度还原、可在 Overleaf 中继续编辑的 LaTeX 模板。

## Why this exists

A PDF preserves the final appearance of a paper, not the design system that produced it. Existing PDF-to-LaTeX and OCR tools mainly recover text, equations, or reading order; layout-preserving converters often fall back to screenshots or hundreds of absolute coordinates. The result may look close once, but it is painful to edit and quickly breaks when the title, authors, or abstract changes.

PDF2LaTeX Replica takes a different approach: it uses an agent-guided workflow to recover the page's visual grammar—typography, hierarchy, spacing, columns, branding, abstract boxes, rules, and image regions—and rebuilds that grammar as maintainable LaTeX.

## What it does

- analyzes page geometry, text spans, fonts, drawings, and embedded images;
- rebuilds editable content in `content.tex` and reusable layout rules in `template.sty`;
- crops only genuine visual assets such as logos and artwork;
- compiles and visually compares the reconstruction against the source PDF;
- stress-tests longer titles, author lists, affiliations, and abstracts before delivery;
- produces a clean project that can be uploaded directly to Overleaf.

It is deliberately **not** a screenshot wrapper or a one-text-box-per-line converter.

## Install

Requirements: Python 3.10+, [Tectonic](https://tectonic-typesetting.github.io/) or a XeLaTeX/LuaLaTeX installation, plus the Python packages below.

```bash
git clone https://github.com/w1ndz321/pdf2latex.git
cp -R pdf2latex/pdf2latex-replica ~/.codex/skills/
python3 -m pip install -r ~/.codex/skills/pdf2latex-replica/scripts/requirements.txt
```

Restart Codex after installation so the skill is discovered.

## Use

Attach a paper PDF and ask:

```text
Use $pdf2latex-replica to reconstruct this paper's first page as an editable
LaTeX template that I can continue editing in Overleaf.
```

The skill targets the first page by default because that is where academic templates usually carry their most distinctive design. Full-paper reconstruction can be requested explicitly, but remains more experimental.

## Output

```text
output/
├── main.tex
├── content.tex
├── template.sty
├── assets/
└── reference/
```

## Status and responsible use

This project is a **public beta Codex skill**, not a deterministic one-click parser. Final quality depends on the source PDF and the agent's layout judgment. Use it only with documents and branding you are authorized to reproduce. Embedded fonts are never intended for redistribution without an appropriate license.

## License

[MIT](LICENSE)
