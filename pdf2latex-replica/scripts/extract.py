#!/usr/bin/env python3
"""Analyze PDF page geometry, typography, drawings, and raster asset regions.

The output is an intermediate representation for an agent that will reconstruct an
editable LaTeX template. This script intentionally does not generate per-line
absolutely positioned LaTeX.
"""

from __future__ import annotations

import argparse
import hashlib
import json
import re
import sys
from collections import Counter, defaultdict
from pathlib import Path

try:
    import fitz  # PyMuPDF
except ImportError:
    sys.exit("PyMuPDF is required: python3 -m pip install pymupdf")


ARXIV_RE = re.compile(
    r"(?:arXiv:\s*\d{4}\.\d{4,5}(?:v\d+)?|"
    r"https?://arxiv\.org/(?:abs|pdf)/\S+)",
    re.IGNORECASE,
)


def parse_pages(spec: str | None, page_count: int) -> list[int]:
    """Parse one-based page specifications such as '1', '1-3', or '1,3-5'."""
    if not spec:
        return [1]

    pages: set[int] = set()
    for part in spec.split(","):
        part = part.strip()
        if not part:
            continue
        if "-" in part:
            start_text, end_text = part.split("-", 1)
            start, end = int(start_text), int(end_text)
            if start > end:
                raise ValueError(f"invalid page range: {part}")
            pages.update(range(start, end + 1))
        else:
            pages.add(int(part))

    invalid = sorted(page for page in pages if page < 1 or page > page_count)
    if invalid:
        raise ValueError(
            f"page(s) outside document range 1-{page_count}: "
            + ", ".join(map(str, invalid))
        )
    return sorted(pages)


def round_bbox(bbox) -> list[float]:
    return [round(float(value), 2) for value in bbox]


def rgb_hex(value) -> str | None:
    """Convert PyMuPDF integer or tuple colors to #RRGGBB."""
    if value is None:
        return None
    if isinstance(value, int):
        return f"#{value & 0xFFFFFF:06X}"
    if isinstance(value, (list, tuple)) and len(value) >= 3:
        channels = []
        for channel in value[:3]:
            number = float(channel)
            if number <= 1:
                number *= 255
            channels.append(max(0, min(255, round(number))))
        return "#" + "".join(f"{channel:02X}" for channel in channels)
    return None


def style_from_flags(flags: int) -> dict[str, bool]:
    return {
        "superscript": bool(flags & 1),
        "italic": bool(flags & 2),
        "serif": bool(flags & 4),
        "monospace": bool(flags & 8),
        "bold": bool(flags & 16),
    }


def safe_stem(value: str) -> str:
    value = re.sub(r"^[A-Z]{6}\+", "", value or "font")
    value = re.sub(r"[^A-Za-z0-9._-]+", "-", value).strip("-.")
    return value or "font"


def render_clip(page, rect: fitz.Rect, dpi: int) -> bytes:
    matrix = fitz.Matrix(dpi / 72.0, dpi / 72.0)
    pix = page.get_pixmap(matrix=matrix, clip=rect, alpha=False, annots=False)
    return pix.tobytes("png")


def save_unique_png(
    data: bytes,
    path: Path,
    seen: dict[str, str],
    relative_to: Path,
) -> str:
    digest = hashlib.sha256(data).hexdigest()
    if digest in seen:
        return seen[digest]
    path.write_bytes(data)
    relative = path.relative_to(relative_to).as_posix()
    seen[digest] = relative
    return relative


def extract_font_file(doc, xref: int, font_name: str, fonts_dir: Path) -> str | None:
    if xref <= 0:
        return None
    try:
        base_name, extension, _font_type, content = doc.extract_font(xref)
    except Exception:
        return None
    if not content or not extension:
        return None
    name = safe_stem(base_name or font_name)
    path = fonts_dir / f"{name}-{xref}.{extension}"
    path.write_bytes(content)
    return path.name


def analyze_page(
    doc,
    page_number: int,
    out: Path,
    dpi: int,
    asset_dpi: int,
    strip_arxiv: bool,
    seen_assets: dict[str, str],
    font_usage,
) -> dict:
    page = doc[page_number - 1]
    page_rect = page.rect
    page_path = out / f"page-{page_number:03d}.png"
    page_path.write_bytes(render_clip(page, page_rect, dpi))

    result = {
        "page": page_number,
        "width_pt": round(page_rect.width, 2),
        "height_pt": round(page_rect.height, 2),
        "render": page_path.name,
        "text_blocks": [],
        "image_regions": [],
        "drawings": [],
    }

    text_dict = page.get_text("dict", sort=True)
    for block_index, block in enumerate(text_dict.get("blocks", [])):
        if block.get("type") != 0:
            continue
        block_item = {
            "block": block_index,
            "bbox": round_bbox(block["bbox"]),
            "lines": [],
        }
        for line_index, line in enumerate(block.get("lines", [])):
            spans = []
            visible_text = "".join(span.get("text", "") for span in line.get("spans", []))
            if strip_arxiv and ARXIV_RE.search(visible_text):
                continue
            for span_index, span in enumerate(line.get("spans", [])):
                text = span.get("text", "")
                if not text:
                    continue
                font_name = span.get("font", "Unknown")
                size = round(float(span.get("size", 0)), 2)
                flags = int(span.get("flags", 0))
                color = rgb_hex(span.get("color"))
                spans.append(
                    {
                        "span": span_index,
                        "text": text,
                        "bbox": round_bbox(span["bbox"]),
                        "origin": round_bbox(
                            [span.get("origin", (0, 0))[0], span.get("origin", (0, 0))[1]]
                        ),
                        "font": font_name,
                        "size_pt": size,
                        "color": color,
                        **style_from_flags(flags),
                    }
                )
                key = (font_name, color, tuple(sorted(style_from_flags(flags).items())))
                font_usage[key]["characters"] += len(text)
                font_usage[key]["spans"] += 1
                font_usage[key]["sizes"][size] += 1
                font_usage[key]["pages"].add(page_number)

            if spans:
                block_item["lines"].append(
                    {
                        "line": line_index,
                        "bbox": round_bbox(line["bbox"]),
                        "direction": [round(float(v), 4) for v in line.get("dir", (1, 0))],
                        "text": "".join(span["text"] for span in spans),
                        "spans": spans,
                    }
                )
        if block_item["lines"]:
            result["text_blocks"].append(block_item)

    assets_dir = out / "assets"
    assets_dir.mkdir(exist_ok=True)
    image_infos = page.get_image_info(hashes=True, xrefs=True)
    for image_index, info in enumerate(image_infos, start=1):
        rect = fitz.Rect(info["bbox"]) & page_rect
        if rect.is_empty or rect.width < 1 or rect.height < 1:
            continue
        asset_name = f"page-{page_number:03d}-image-{image_index:03d}.png"
        asset_path = assets_dir / asset_name
        png = render_clip(page, rect, asset_dpi)
        relative_asset = save_unique_png(png, asset_path, seen_assets, out)
        result["image_regions"].append(
            {
                "image": image_index,
                "bbox": round_bbox(rect),
                "asset": relative_asset,
                "xref": int(info.get("xref", 0) or 0),
                "source_width_px": int(info.get("width", 0) or 0),
                "source_height_px": int(info.get("height", 0) or 0),
                "colorspace": info.get("cs-name"),
                "has_mask": bool(info.get("smask", 0)),
            }
        )

    for drawing_index, drawing in enumerate(page.get_drawings(), start=1):
        rect = fitz.Rect(drawing["rect"]) & page_rect
        if rect.is_empty:
            continue
        result["drawings"].append(
            {
                "drawing": drawing_index,
                "bbox": round_bbox(rect),
                "stroke": rgb_hex(drawing.get("color")),
                "fill": rgb_hex(drawing.get("fill")),
                "stroke_width_pt": round(float(drawing.get("width", 0) or 0), 3),
                "opacity": round(float(drawing.get("opacity", 1) or 1), 3),
                "fill_opacity": round(float(drawing.get("fill_opacity", 1) or 1), 3),
                "path_items": len(drawing.get("items", [])),
            }
        )

    return result


def collect_pdf_fonts(doc, selected_pages: list[int], extract_fonts: bool, out: Path) -> list[dict]:
    fonts = {}
    fonts_dir = out / "fonts"
    if extract_fonts:
        fonts_dir.mkdir(exist_ok=True)

    for page_number in selected_pages:
        page = doc[page_number - 1]
        for raw in page.get_fonts(full=True):
            xref = int(raw[0])
            extension = raw[1] if len(raw) > 1 else ""
            font_type = raw[2] if len(raw) > 2 else ""
            base_font = raw[3] if len(raw) > 3 else ""
            resource_name = raw[4] if len(raw) > 4 else ""
            encoding = raw[5] if len(raw) > 5 else ""
            key = (xref, base_font, resource_name)
            entry = fonts.setdefault(
                key,
                {
                    "xref": xref,
                    "base_font": base_font,
                    "resource_name": resource_name,
                    "type": font_type,
                    "extension": extension,
                    "encoding": encoding,
                    "pages": set(),
                    "extracted_file": None,
                },
            )
            entry["pages"].add(page_number)

    output = []
    for entry in fonts.values():
        entry["pages"] = sorted(entry["pages"])
        if extract_fonts:
            entry["extracted_file"] = extract_font_file(
                doc, entry["xref"], entry["base_font"], fonts_dir
            )
        output.append(entry)
    output.sort(key=lambda item: (item["base_font"], item["xref"]))
    return output


def summarize_font_usage(font_usage) -> list[dict]:
    summary = []
    for (font_name, color, styles), values in font_usage.items():
        summary.append(
            {
                "font": font_name,
                "color": color,
                "styles": dict(styles),
                "characters": values["characters"],
                "spans": values["spans"],
                "sizes_pt": [
                    {"size": size, "spans": count}
                    for size, count in sorted(values["sizes"].items())
                ],
                "pages": sorted(values["pages"]),
            }
        )
    summary.sort(key=lambda item: (-item["characters"], item["font"]))
    return summary


def main() -> int:
    parser = argparse.ArgumentParser(
        description="Analyze a PDF for semantic, editable LaTeX reconstruction"
    )
    parser.add_argument("pdf", help="input PDF")
    parser.add_argument("--out", default="work/reference", help="analysis output directory")
    parser.add_argument("--pages", default="1", help="one-based pages: 1, 1-3, or 1,3-5")
    parser.add_argument("--dpi", type=int, default=180, help="full-page render DPI")
    parser.add_argument("--asset-dpi", type=int, default=300, help="image-region crop DPI")
    parser.add_argument(
        "--keep-arxiv", action="store_true", help="keep arXiv identifier text in layout data"
    )
    parser.add_argument(
        "--extract-fonts",
        action="store_true",
        help="extract embedded fonts for private analysis; verify licensing before delivery",
    )
    parser.add_argument(
        "--include-source-path",
        action="store_true",
        help="store the absolute source path in layout.json (off by default for privacy)",
    )
    args = parser.parse_args()

    pdf = Path(args.pdf).expanduser().resolve()
    if not pdf.is_file():
        parser.error(f"PDF not found: {pdf}")
    if args.dpi < 72 or args.asset_dpi < 72:
        parser.error("DPI values must be at least 72")

    out = Path(args.out).expanduser().resolve()
    out.mkdir(parents=True, exist_ok=True)

    doc = fitz.open(pdf)
    document_pages = doc.page_count
    try:
        selected_pages = parse_pages(args.pages, doc.page_count)
        font_usage = defaultdict(
            lambda: {"characters": 0, "spans": 0, "sizes": Counter(), "pages": set()}
        )
        seen_assets: dict[str, str] = {}
        pages = [
            analyze_page(
                doc,
                page_number,
                out,
                args.dpi,
                args.asset_dpi,
                strip_arxiv=not args.keep_arxiv,
                seen_assets=seen_assets,
                font_usage=font_usage,
            )
            for page_number in selected_pages
        ]
        fonts = collect_pdf_fonts(doc, selected_pages, args.extract_fonts, out)
    finally:
        doc.close()

    layout = {
        "source_pdf": str(pdf) if args.include_source_path else pdf.name,
        "document_pages": document_pages,
        "selected_pages": selected_pages,
        "coordinate_system": "PDF points from top-left; 72 points = 1 inch",
        "pages": pages,
    }
    (out / "layout.json").write_text(
        json.dumps(layout, ensure_ascii=False, indent=2), encoding="utf-8"
    )
    font_report = {
        "embedded_fonts": fonts,
        "usage": summarize_font_usage(font_usage),
        "licensing_note": (
            "Embedded font names are reported for matching. Do not redistribute extracted "
            "font files unless the user has the necessary rights."
        ),
    }
    (out / "fonts.json").write_text(
        json.dumps(font_report, ensure_ascii=False, indent=2), encoding="utf-8"
    )

    text_lines = sum(
        len(block["lines"]) for page in pages for block in page["text_blocks"]
    )
    image_regions = sum(len(page["image_regions"]) for page in pages)
    drawings = sum(len(page["drawings"]) for page in pages)
    print(
        f"Analyzed pages={selected_pages} text_lines={text_lines} "
        f"image_regions={image_regions} drawings={drawings}"
    )
    print(f"Layout: {out / 'layout.json'}")
    print(f"Fonts:  {out / 'fonts.json'}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
