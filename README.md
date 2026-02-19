# HEIC → JPG Converter

Batch-convert HEIC images to compressed JPG with text-readability options.

## Setup

```powershell
cd C:\Users\Admin\Projects\heic-converter
py -m venv .venv
.venv\Scripts\activate
pip install -r requirements.txt
```

## Usage

1. Drop `.heic` files into the `input/` folder
2. Run:

```powershell
# Default conversion (q=65, max 1600px wide)
py convert.py

# For documents, screenshots, anything with text
py convert.py --text-mode

# Custom quality and width
py convert.py -q 80 -w 2000

# Preview what would happen
py convert.py --dry-run

# Watch mode — auto-converts as you drop files in
py convert.py --watch

# Re-convert everything (skip detection ignores existing outputs)
py convert.py --force
```

3. Converted files appear in `output/`

## Options

| Flag | Description |
|------|-------------|
| `-q`, `--quality` | JPEG quality 1-100 (default: 65) |
| `-w`, `--max-width` | Max width in px (default: 1600) |
| `--text-mode` | Preset for text-heavy images (q=70, w=1400, sharpen) |
| `--sharpen` | Apply sharpening (improves text readability) |
| `--watch` | Watch input/ and auto-convert new files |
| `--dry-run` | Preview without converting |
| `--force` | Re-convert even if output exists |
| `-v`, `--verbose` | Debug logging |

## Quality Guide

- **q=40-50** — Smallest files, but text may blur. Fine for photos.
- **q=60-70** — Sweet spot for text documents. ~3-5x smaller than HEIC.
- **q=80+** — Diminishing returns on size. Use for archival.

## Folder Structure

```
heic-converter/
├── input/          ← drop HEIC files here (git-ignored)
├── output/         ← converted JPGs appear here (git-ignored)
├── convert.py
├── requirements.txt
└── .gitignore
```
