#!/usr/bin/env python3
"""Render a rectangular PDF region to a sharp PNG asset."""

from __future__ import annotations

import argparse
import sys
from pathlib import Path

try:
    import fitz
except ImportError:
    sys.exit("PyMuPDF is required: python3 -m pip install pymupdf")


def parse_bbox(value: str) -> fitz.Rect:
    try:
        numbers = [float(item.strip()) for item in value.split(",")]
    except ValueError as exc:
        raise argparse.ArgumentTypeError("bbox must contain four numbers") from exc
    if len(numbers) != 4:
        raise argparse.ArgumentTypeError("bbox must be x0,y0,x1,y1")
    rect = fitz.Rect(numbers)
    if rect.width <= 0 or rect.height <= 0:
        raise argparse.ArgumentTypeError("bbox must have positive width and height")
    return rect


def main() -> int:
    parser = argparse.ArgumentParser(description="Crop a rendered PDF region to PNG")
    parser.add_argument("pdf", help="input PDF")
    parser.add_argument("--page", type=int, default=1, help="one-based page number")
    parser.add_argument("--bbox", required=True, type=parse_bbox, help="x0,y0,x1,y1 in PDF points")
    parser.add_argument("--padding", type=float, default=0.0, help="extra points on each side")
    parser.add_argument("--dpi", type=int, default=300, help="render DPI")
    parser.add_argument("--out", required=True, help="output PNG")
    args = parser.parse_args()

    pdf = Path(args.pdf).expanduser().resolve()
    output = Path(args.out).expanduser().resolve()
    if not pdf.is_file():
        parser.error(f"PDF not found: {pdf}")
    if args.dpi < 72:
        parser.error("DPI must be at least 72")

    doc = fitz.open(pdf)
    try:
        if args.page < 1 or args.page > doc.page_count:
            parser.error(f"page must be in range 1-{doc.page_count}")
        page = doc[args.page - 1]
        rect = fitz.Rect(args.bbox)
        if args.padding:
            rect = fitz.Rect(
                rect.x0 - args.padding,
                rect.y0 - args.padding,
                rect.x1 + args.padding,
                rect.y1 + args.padding,
            )
        rect &= page.rect
        if rect.is_empty:
            parser.error("crop does not intersect the selected page")
        matrix = fitz.Matrix(args.dpi / 72.0, args.dpi / 72.0)
        pixmap = page.get_pixmap(matrix=matrix, clip=rect, alpha=False, annots=False)
        output.parent.mkdir(parents=True, exist_ok=True)
        pixmap.save(output)
    finally:
        doc.close()

    print(
        f"Saved {output} ({pixmap.width}x{pixmap.height}px, page {args.page}, "
        f"bbox={','.join(f'{value:.2f}' for value in rect)})"
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
