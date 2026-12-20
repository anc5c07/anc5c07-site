#!/usr/bin/env python3
"""Generate WebP derivatives for inventory photos using Pillow."""

import argparse
from pathlib import Path
from typing import Optional

from PIL import Image, ImageOps


ROOT = Path(__file__).resolve().parents[1]
IMAGE_ROOT = (ROOT / "assets" / "images").resolve()
OUTPUT_ROOT = IMAGE_ROOT / "inventory-optimized"


def optimize(
    source_path: str,
    max_width: int,
    quality: int,
    output_path: Optional[str] = None,
) -> tuple[Path, int, int]:
    source = Path(source_path).expanduser()
    if not source.is_absolute():
        source = (Path.cwd() / source).resolve()
    else:
        source = source.resolve()

    if not source.is_file():
        raise FileNotFoundError(f"image not found: {source}")

    try:
        relative_source = source.relative_to(IMAGE_ROOT)
    except ValueError as exc:
        raise ValueError(f"source must be inside {IMAGE_ROOT}: {source}") from exc

    if relative_source.parts[0] == "inventory-optimized":
        raise ValueError(f"source is already an inventory derivative: {source}")

    if output_path is None:
        destination = (OUTPUT_ROOT / relative_source).with_suffix(".webp")
    else:
        destination = Path(output_path).expanduser()
        if not destination.is_absolute():
            destination = ROOT / destination
        destination = destination.resolve()
        try:
            destination.relative_to(OUTPUT_ROOT.resolve())
        except ValueError as exc:
            raise ValueError(
                f"output must be inside {OUTPUT_ROOT}: {destination}"
            ) from exc
        if destination.suffix.lower() != ".webp":
            raise ValueError(f"output must use the .webp extension: {destination}")

    destination.parent.mkdir(parents=True, exist_ok=True)

    with Image.open(source) as original:
        image = ImageOps.exif_transpose(original)
        has_alpha = "A" in image.getbands() or "transparency" in image.info
        image = image.convert("RGBA" if has_alpha else "RGB")

        if image.width > max_width:
            height = max(1, round(image.height * max_width / image.width))
            image = image.resize((max_width, height), Image.Resampling.LANCZOS)

        image.save(destination, "WEBP", quality=quality, method=6)

    return destination, image.width, image.height


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--max-width",
        type=int,
        default=1200,
        help="maximum output width in pixels (default: 1200)",
    )
    parser.add_argument(
        "--quality",
        type=int,
        default=82,
        help="WebP quality from 1 to 100 (default: 82)",
    )
    parser.add_argument(
        "--output",
        help="optional WebP destination under assets/images/inventory-optimized/",
    )
    parser.add_argument("sources", nargs="+", help="source images under assets/images/")
    args = parser.parse_args()

    if args.max_width < 1:
        parser.error("--max-width must be positive")
    if not 1 <= args.quality <= 100:
        parser.error("--quality must be between 1 and 100")
    if args.output and len(args.sources) != 1:
        parser.error("--output can only be used with one source image")

    for source in args.sources:
        try:
            destination, width, height = optimize(
                source, args.max_width, args.quality, args.output
            )
        except (OSError, ValueError) as exc:
            parser.error(str(exc))
        print(f"{destination.relative_to(ROOT)} ({width}x{height})")


if __name__ == "__main__":
    main()
