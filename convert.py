"""
HEIC → JPG Converter
====================
Drop HEIC files into ./input/ and run this script.

Usage:
    py convert.py                     # defaults: quality=65, max_width=1600
    py convert.py -q 80              # higher quality
    py convert.py -w 1200            # max width 1200px (good for text docs)
    py convert.py --text-mode        # optimized for documents with text (sharpen + q70 + 1400px)
    py convert.py --watch            # watch mode: auto-convert new files
    py convert.py --dry-run          # preview what would be converted
"""

import argparse
import logging
import sys
import time
from pathlib import Path

from pillow_heif import register_heif_opener
from PIL import Image, ImageFilter

register_heif_opener()

# ── Config ──────────────────────────────────────────────────────────────────

INPUT_DIR = Path(__file__).parent / "input"
OUTPUT_DIR = Path(__file__).parent / "output"

DEFAULTS = {
    "quality": 65,
    "max_width": 1600,
}

TEXT_MODE = {
    "quality": 70,
    "max_width": 1400,
    "sharpen": True,
}

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s │ %(levelname)-7s │ %(message)s",
    datefmt="%H:%M:%S",
)
log = logging.getLogger("heic-converter")


# ── Core ────────────────────────────────────────────────────────────────────

def convert_single(
    src: Path,
    dest: Path,
    quality: int,
    max_width: int,
    sharpen: bool = False,
) -> dict:
    """Convert one HEIC file to JPG. Returns stats dict."""
    img = Image.open(src)
    original_size = src.stat().st_size
    original_dims = (img.width, img.height)

    # Resize if needed (preserve aspect ratio)
    if img.width > max_width:
        ratio = max_width / img.width
        new_size = (max_width, int(img.height * ratio))
        img = img.resize(new_size, Image.LANCZOS)
        log.debug(f"  Resized {original_dims} → {new_size}")

    # Sharpen for text readability
    if sharpen:
        img = img.filter(ImageFilter.SHARPEN)

    # Convert to RGB (HEIC may have alpha channel)
    if img.mode in ("RGBA", "P"):
        img = img.convert("RGB")

    img.save(dest, "JPEG", quality=quality, optimize=True)

    output_size = dest.stat().st_size
    ratio = output_size / original_size if original_size > 0 else 0

    return {
        "src": src.name,
        "original_kb": original_size / 1024,
        "output_kb": output_size / 1024,
        "ratio": ratio,
        "dims": (img.width, img.height),
    }


def find_heic_files(input_dir: Path) -> list[Path]:
    """Find all HEIC/heic files in input directory."""
    extensions = {".heic", ".HEIC", ".heif", ".HEIF"}
    return sorted(
        f for f in input_dir.iterdir()
        if f.is_file() and f.suffix in extensions
    )


def get_already_converted(output_dir: Path) -> set[str]:
    """Get stems of already converted files to support incremental runs."""
    if not output_dir.exists():
        return set()
    return {f.stem for f in output_dir.glob("*.jpg")}


def run_conversion(
    quality: int,
    max_width: int,
    sharpen: bool = False,
    dry_run: bool = False,
    force: bool = False,
) -> None:
    """Main conversion loop."""
    INPUT_DIR.mkdir(exist_ok=True)
    OUTPUT_DIR.mkdir(exist_ok=True)

    files = find_heic_files(INPUT_DIR)
    if not files:
        log.warning(f"No HEIC files found in {INPUT_DIR.resolve()}")
        log.info("Drop your .heic files into the input/ folder and re-run.")
        return

    already_done = set() if force else get_already_converted(OUTPUT_DIR)
    to_convert = [f for f in files if f.stem not in already_done]

    if not to_convert:
        log.info("All files already converted. Use --force to reconvert.")
        return

    log.info(f"Found {len(to_convert)} file(s) to convert (q={quality}, max_w={max_width}, sharpen={sharpen})")

    if dry_run:
        for f in to_convert:
            size_kb = f.stat().st_size / 1024
            log.info(f"  [DRY RUN] {f.name} ({size_kb:.0f} KB)")
        return

    stats = []
    for i, src in enumerate(to_convert, 1):
        dest = OUTPUT_DIR / f"{src.stem}.jpg"
        try:
            result = convert_single(src, dest, quality, max_width, sharpen)
            stats.append(result)
            log.info(
                f"  [{i}/{len(to_convert)}] {result['src']}: "
                f"{result['original_kb']:.0f}KB → {result['output_kb']:.0f}KB "
                f"({result['ratio']:.0%}) "
                f"[{result['dims'][0]}x{result['dims'][1]}]"
            )
        except Exception as e:
            log.error(f"  [{i}/{len(to_convert)}] FAILED {src.name}: {e}")

    # Summary
    if stats:
        total_in = sum(s["original_kb"] for s in stats)
        total_out = sum(s["output_kb"] for s in stats)
        log.info("─" * 60)
        log.info(
            f"Done! {len(stats)} files: "
            f"{total_in:.0f}KB → {total_out:.0f}KB "
            f"(saved {total_in - total_out:.0f}KB / {1 - total_out/total_in:.0%})"
        )


def watch_mode(quality: int, max_width: int, sharpen: bool) -> None:
    """Poll input/ for new files and auto-convert."""
    log.info(f"Watching {INPUT_DIR.resolve()} for new HEIC files... (Ctrl+C to stop)")
    INPUT_DIR.mkdir(exist_ok=True)
    OUTPUT_DIR.mkdir(exist_ok=True)

    seen: set[str] = get_already_converted(OUTPUT_DIR)
    try:
        while True:
            files = find_heic_files(INPUT_DIR)
            new_files = [f for f in files if f.stem not in seen]
            for src in new_files:
                dest = OUTPUT_DIR / f"{src.stem}.jpg"
                try:
                    result = convert_single(src, dest, quality, max_width, sharpen)
                    seen.add(src.stem)
                    log.info(
                        f"  Converted {result['src']}: "
                        f"{result['original_kb']:.0f}KB → {result['output_kb']:.0f}KB"
                    )
                except Exception as e:
                    log.error(f"  FAILED {src.name}: {e}")
                    seen.add(src.stem)  # don't retry broken files
            time.sleep(2)
    except KeyboardInterrupt:
        log.info("\nStopped watching.")


# ── CLI ─────────────────────────────────────────────────────────────────────

def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(
        description="Convert HEIC images to compressed JPG files.",
        formatter_class=argparse.RawDescriptionHelpFormatter,
        epilog="""
Examples:
  py convert.py                  Convert all files with defaults
  py convert.py --text-mode      Optimized for documents/screenshots with text
  py convert.py -q 80 -w 2000   Custom quality and max width
  py convert.py --watch          Auto-convert new files dropped into input/
  py convert.py --dry-run        Preview without converting
  py convert.py --force          Re-convert already processed files
        """,
    )
    parser.add_argument("-q", "--quality", type=int, default=DEFAULTS["quality"],
                        help=f"JPEG quality 1-100 (default: {DEFAULTS['quality']})")
    parser.add_argument("-w", "--max-width", type=int, default=DEFAULTS["max_width"],
                        help=f"Max width in px, preserves aspect ratio (default: {DEFAULTS['max_width']})")
    parser.add_argument("--sharpen", action="store_true",
                        help="Apply sharpening filter (helps text readability)")
    parser.add_argument("--text-mode", action="store_true",
                        help="Preset for text-heavy images (q=70, w=1400, sharpen)")
    parser.add_argument("--watch", action="store_true",
                        help="Watch input/ folder and auto-convert new files")
    parser.add_argument("--dry-run", action="store_true",
                        help="Show what would be converted without doing it")
    parser.add_argument("--force", action="store_true",
                        help="Re-convert files even if output already exists")
    parser.add_argument("-v", "--verbose", action="store_true",
                        help="Debug-level logging")
    return parser.parse_args()


def main() -> None:
    args = parse_args()

    if args.verbose:
        log.setLevel(logging.DEBUG)

    # Text mode overrides
    if args.text_mode:
        quality = TEXT_MODE["quality"]
        max_width = TEXT_MODE["max_width"]
        sharpen = True
        log.info("Text mode enabled (q=70, w=1400, sharpen=on)")
    else:
        quality = args.quality
        max_width = args.max_width
        sharpen = args.sharpen

    if args.watch:
        watch_mode(quality, max_width, sharpen)
    else:
        run_conversion(quality, max_width, sharpen, args.dry_run, args.force)


if __name__ == "__main__":
    main()
