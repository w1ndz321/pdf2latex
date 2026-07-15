#!/usr/bin/env python3
"""Render two PDF pages and produce visual comparison artifacts and metrics."""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

try:
    import fitz
    from PIL import Image, ImageChops, ImageEnhance, ImageStat
except ImportError:
    sys.exit("PyMuPDF and Pillow are required: python3 -m pip install pymupdf pillow")


def render_page(pdf: Path, page_number: int, dpi: int) -> Image.Image:
    doc = fitz.open(pdf)
    try:
        if page_number < 1 or page_number > doc.page_count:
            raise ValueError(f"{pdf.name}: page must be in range 1-{doc.page_count}")
        page = doc[page_number - 1]
        pixmap = page.get_pixmap(
            matrix=fitz.Matrix(dpi / 72.0, dpi / 72.0),
            colorspace=fitz.csRGB,
            alpha=False,
            annots=False,
        )
        return Image.frombytes("RGB", (pixmap.width, pixmap.height), pixmap.samples)
    finally:
        doc.close()


def pad_to_same_size(first: Image.Image, second: Image.Image) -> tuple[Image.Image, Image.Image]:
    width = max(first.width, second.width)
    height = max(first.height, second.height)

    def pad(image: Image.Image) -> Image.Image:
        canvas = Image.new("RGB", (width, height), "white")
        canvas.paste(image, (0, 0))
        return canvas

    return pad(first), pad(second)


def main() -> int:
    parser = argparse.ArgumentParser(description="Compare one page from two PDFs")
    parser.add_argument("reference_pdf")
    parser.add_argument("candidate_pdf")
    parser.add_argument("--reference-page", type=int, default=1)
    parser.add_argument("--candidate-page", type=int, default=1)
    parser.add_argument("--dpi", type=int, default=180)
    parser.add_argument("--threshold", type=int, default=20, help="changed-pixel threshold 0-255")
    parser.add_argument("--out", default="reference", help="output directory")
    parser.add_argument(
        "--include-source-paths",
        action="store_true",
        help="store absolute PDF paths in metrics.json (off by default for privacy)",
    )
    args = parser.parse_args()

    reference_pdf = Path(args.reference_pdf).expanduser().resolve()
    candidate_pdf = Path(args.candidate_pdf).expanduser().resolve()
    for path in (reference_pdf, candidate_pdf):
        if not path.is_file():
            parser.error(f"PDF not found: {path}")
    if args.dpi < 72:
        parser.error("DPI must be at least 72")
    if not 0 <= args.threshold <= 255:
        parser.error("threshold must be between 0 and 255")

    try:
        reference = render_page(reference_pdf, args.reference_page, args.dpi)
        candidate = render_page(candidate_pdf, args.candidate_page, args.dpi)
    except ValueError as exc:
        parser.error(str(exc))
    reference, candidate = pad_to_same_size(reference, candidate)

    out = Path(args.out).expanduser().resolve()
    out.mkdir(parents=True, exist_ok=True)
    reference.save(out / "reference.png")
    candidate.save(out / "candidate.png")
    Image.blend(reference, candidate, 0.5).save(out / "overlay.png")

    raw_diff = ImageChops.difference(reference, candidate)
    emphasized_diff = ImageEnhance.Contrast(raw_diff).enhance(3.0)
    emphasized_diff.save(out / "diff.png")

    grayscale = raw_diff.convert("L")
    histogram = grayscale.histogram()
    total_pixels = reference.width * reference.height
    unchanged = sum(histogram[: args.threshold + 1])
    stats = ImageStat.Stat(raw_diff)
    metrics = {
        "reference_pdf": str(reference_pdf) if args.include_source_paths else reference_pdf.name,
        "candidate_pdf": str(candidate_pdf) if args.include_source_paths else candidate_pdf.name,
        "reference_page": args.reference_page,
        "candidate_page": args.candidate_page,
        "dpi": args.dpi,
        "canvas_px": [reference.width, reference.height],
        "mean_absolute_error_rgb": [round(value, 3) for value in stats.mean],
        "root_mean_square_error_rgb": [round(value, 3) for value in stats.rms],
        "changed_pixel_fraction": round(1 - unchanged / total_pixels, 6),
        "changed_pixel_threshold": args.threshold,
        "note": "Use metrics to locate regressions, not as the sole fidelity criterion.",
    }
    (out / "metrics.json").write_text(
        json.dumps(metrics, indent=2), encoding="utf-8"
    )
    print(json.dumps(metrics, indent=2))
    print(f"Comparison artifacts: {out}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
