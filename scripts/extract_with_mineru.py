#!/usr/bin/env python3
"""MinerU PDF extraction, physical slicing, figure-page rendering, reference stripping, and chunking.

Primary mode (per coordinator decision #13):
- Uses token-free `mineru-open-api flash-extract` with local `fitz` (PyMuPDF) physical PDF slicing
  into `build/mineru_md/<doc_id>/_pdf_parts/part_XX.pdf` (<= 15 pages and <= 8.5 MB per part;
  automatically halves page count if a slice exceeds 8.5 MB).
- Exponential backoff retries (up to 5 attempts) on HTTP 429 / network errors.
- Writes clean Markdown (via `-o` file output, never capturing stderr `Thinking...`).
- Renders PDF pages containing numbered figures (`Figure N` / `Fig. N`) or large embedded figures
  to `build/mineru_md/<doc_id>/images/fig_pXXX.png` (160 DPI) and builds `images/figures_index.json`,
  replacing nearby `<!-- image-->` placeholders with `![Figure N](images/fig_pXXX.png)` and
  removing decorative `<!-- image-->` tags (journal logos, etc.).
- Also supports `--use-extract` for `mineru-open-api extract --model pipeline` (with 40-page
  `--pages` segmentation & safe image merging on timeout, and automatic fallback to `flash-extract`
  on HTTP 401 / A0211).
- In-place References/Bibliography stripping (preserving subsequent Appendices!) and heading-aware
  chunking (~3,500-4,500 English words per chunk) into `chunks/en_01.md`... + `chunks/meta_extract.json`.
"""
from __future__ import annotations

import argparse
import json
import re
import shutil
import subprocess
import sys
import time
from pathlib import Path
from typing import Any

import fitz  # PyMuPDF

SCRIPTS_DIR = Path(__file__).resolve().parent
PROJECT_ROOT = SCRIPTS_DIR.parent
MANIFEST_PATH = SCRIPTS_DIR / "translation_manifest.json"
DEFAULT_MINERU_ROOT = PROJECT_ROOT / "build" / "mineru_md"

RETRY_PATTERNS = (
    "429",
    "too many requests",
    "rate limit",
    "ratelimit",
    "econnreset",
    "etimedout",
    "econnrefused",
    "connection reset",
    "connection refused",
    "connection aborted",
    "network",
    "socket",
    "502",
    "503",
    "504",
    "bad gateway",
    "service unavailable",
    "gateway timeout",
    "eof",
    "temporary failure",
    "timeout",
    "timed out",
)

AUTH_ERROR_PATTERNS = (
    "401",
    "a0211",
    "token expired",
    "user token",
    "unauthorized",
    "invalid token",
)

TIMEOUT_PATTERNS = (
    "timeout",
    "timed out",
    "deadline exceeded",
)

REF_HEADING_RE = re.compile(
    r"^\s*(?:#{1,4}\s*|\*{2})?(?:[IVX\d]+(?:\.\d+)*\.?\s+)?"
    r"(References|Bibliography|Works\s+Cited|Literature\s+Cited)"
    r"\s*(?:\*{2})?\s*:?\s*$",
    re.IGNORECASE,
)

POST_REF_SECTION_RE = re.compile(
    r"^\s*(?:#{1,4}\s*|\*{2})?(?:"
    r"(?:(?:[A-Z]|\d+)\.?\s+)?(?:Online|Internet|Supplemental|Supplementary|Technical|Mathematical|Data|Empirical|Web)?\s*Appendix(?:\s+[A-Z0-9]+|\b)|"
    r"(?:(?:[A-Z]|\d+)\.?\s+)?Appendices\b|"
    r"(?:Tables|Figures)\s+and\s+(?:Figures|Tables)\b|"
    r"List\s+of\s+(?:Figures|Tables)\b|"
    r"Proofs\s+of\b|"
    r"Endnotes\b"
    r")",
    re.IGNORECASE,
)

FIG_CAPTION_RE = re.compile(
    r"(?im)^\s*(?:\*{1,2}|#{1,4}\s*)?(?:Figure|Fig\.?)\s+([A-Z]?\d+(?:\.\d+)?[a-z]?)\b(?:\s*[:.\-\u2014]|\s+[A-Z])"
)


def resolve_mineru_bin() -> str:
    found = shutil.which("mineru-open-api")
    if found:
        return found
    return "mineru-open-api"


def load_manifest() -> dict[str, dict[str, Any]]:
    if not MANIFEST_PATH.exists():
        return {}
    data = json.loads(MANIFEST_PATH.read_text(encoding="utf-8"))
    items = data["documents"] if isinstance(data, dict) and "documents" in data else data
    return {str(item["doc_id"]): item for item in items}


def count_pdf_pages(pdf_path: Path) -> int:
    with fitz.open(pdf_path) as doc:
        return len(doc)


def is_retryable(text: str) -> bool:
    low = text.lower()
    return any(p in low for p in RETRY_PATTERNS)


def is_auth_error(text: str) -> bool:
    low = text.lower()
    return any(p in low for p in AUTH_ERROR_PATTERNS)


def is_timeout_error(text: str) -> bool:
    low = text.lower()
    return any(p in low for p in TIMEOUT_PATTERNS)


def run_cli_with_retry(
    cmd: list[str],
    proc_timeout: int,
    max_retries: int = 5,
    base_delay: int = 10,
) -> tuple[int, str]:
    """Run mineru-open-api command with exponential backoff on 429/network errors."""
    resolved_cmd = [resolve_mineru_bin(), *cmd[1:]] if cmd and cmd[0] == "mineru-open-api" else cmd
    last_output = ""
    for attempt in range(1, max_retries + 1):
        try:
            proc = subprocess.run(
                resolved_cmd,
                capture_output=True,
                text=True,
                encoding="utf-8",
                errors="replace",
                timeout=proc_timeout,
            )
            combined = f"{proc.stdout or ''}\n{proc.stderr or ''}".strip()
            last_output = combined
            if proc.returncode == 0:
                return 0, combined
            if is_auth_error(combined):
                return proc.returncode, combined
            if is_retryable(combined) and attempt < max_retries:
                wait_s = base_delay * (2 ** (attempt - 1))
                print(
                    f"[retry {attempt}/{max_retries - 1}] Transient/429 error; sleeping {wait_s}s...",
                    file=sys.stderr,
                )
                time.sleep(wait_s)
                continue
            return proc.returncode, combined
        except subprocess.TimeoutExpired as exc:
            out_s = (exc.stdout or b"").decode("utf-8", errors="replace") if isinstance(exc.stdout, bytes) else (exc.stdout or "")
            err_s = (exc.stderr or b"").decode("utf-8", errors="replace") if isinstance(exc.stderr, bytes) else (exc.stderr or "")
            last_output = f"TIMEOUT after {proc_timeout}s\n{out_s}\n{err_s}".strip()
            if attempt < max_retries:
                wait_s = base_delay * (2 ** (attempt - 1))
                print(
                    f"[retry {attempt}/{max_retries - 1}] Subprocess timeout; sleeping {wait_s}s...",
                    file=sys.stderr,
                )
                time.sleep(wait_s)
                continue
            return 124, last_output
        except OSError as exc:
            last_output = f"OS error: {exc}"
            if attempt < max_retries:
                wait_s = base_delay * (2 ** (attempt - 1))
                print(
                    f"[retry {attempt}/{max_retries - 1}] OS error ({exc}); sleeping {wait_s}s...",
                    file=sys.stderr,
                )
                time.sleep(wait_s)
                continue
            return 1, last_output
    return 1, last_output


def locate_md_and_images(search_root: Path, exclude_dirs: set[str] | None = None) -> tuple[Path | None, Path | None]:
    """Recursively locate the primary extracted .md and adjacent images/ directory."""
    exclude_dirs = exclude_dirs if exclude_dirs is not None else {"_segments", "_pdf_parts", "_raw_extract", "chunks"}
    candidates: list[Path] = []
    for md in search_root.rglob("*.md"):
        rel_parts = md.relative_to(search_root).parts
        if any(part in exclude_dirs for part in rel_parts[:-1]):
            continue
        if md.name == "full.md" and md.parent == search_root:
            continue
        candidates.append(md)
    if not candidates:
        full_md = search_root / "full.md"
        if full_md.exists():
            img_dir = search_root / "images"
            return full_md, (img_dir if img_dir.is_dir() else None)
        return None, None
    md_path = max(candidates, key=lambda p: p.stat().st_size)
    adj_images = md_path.parent / "images"
    if not adj_images.is_dir():
        adj_images = None
        for d in search_root.rglob("images"):
            if d.is_dir():
                rel_parts = d.relative_to(search_root).parts
                if not any(part in exclude_dirs for part in rel_parts):
                    adj_images = d
                    break
    return md_path, adj_images


def rewrite_and_copy_images(
    md_text: str,
    src_images_dir: Path | None,
    dst_images_dir: Path,
    prefix: str = "",
) -> str:
    """Copy images from src_images_dir into dst_images_dir with optional prefix and rewrite links."""
    if src_images_dir is None or not src_images_dir.is_dir():
        return md_text
    dst_images_dir.mkdir(parents=True, exist_ok=True)
    rename_map: dict[str, str] = {}
    for img_file in sorted(src_images_dir.iterdir()):
        if not img_file.is_file() or img_file.suffix.lower() not in {".png", ".jpg", ".jpeg", ".webp", ".gif", ".svg"}:
            continue
        new_name = f"{prefix}{img_file.name}" if prefix else img_file.name
        target = dst_images_dir / new_name
        counter = 1
        while target.exists() and prefix:
            stem, suf = Path(new_name).stem, Path(new_name).suffix
            new_name = f"{stem}_{counter}{suf}"
            target = dst_images_dir / new_name
            counter += 1
        if img_file.resolve() != target.resolve():
            shutil.copy2(img_file, target)
        rename_map[img_file.name] = new_name

    def _replace_md_img(match: re.Match[str]) -> str:
        alt = match.group(1)
        raw_path = match.group(2).strip()
        fname = Path(raw_path.split("?")[0]).name
        if fname in rename_map:
            return f"![{alt}](images/{rename_map[fname]})"
        return match.group(0)

    def _replace_html_img(match: re.Match[str]) -> str:
        before, raw_path, after = match.group(1), match.group(2), match.group(3)
        fname = Path(raw_path.split("?")[0]).name
        if fname in rename_map:
            return f"{before}images/{rename_map[fname]}{after}"
        return match.group(0)

    md_text = re.sub(r"!\[([^\]]*)\]\(([^)]+)\)", _replace_md_img, md_text)
    md_text = re.sub(r'(<img\b[^>]*\bsrc=["\'])([^"\']+)(["\'])', _replace_html_img, md_text, flags=re.IGNORECASE)
    return md_text


def build_flash_slices(
    pdf_path: Path,
    parts_dir: Path,
    max_pages: int = 15,
    max_mb: float = 8.5,
) -> list[tuple[int, int, Path]]:
    """Split PDF locally into <= max_pages and <= max_mb parts in `_pdf_parts/part_XX.pdf`."""
    parts_dir.mkdir(parents=True, exist_ok=True)
    max_bytes = int(max_mb * 1024 * 1024)
    slices: list[tuple[int, int, Path]] = []
    with fitz.open(pdf_path) as doc:
        n_pages = len(doc)
        idx = 0
        slice_num = 1
        while idx < n_pages:
            step = min(max_pages, n_pages - idx)
            while True:
                sub = fitz.open()
                sub.insert_pdf(doc, from_page=idx, to_page=idx + step - 1)
                out_pdf = parts_dir / f"part_{slice_num:02d}_p{idx + 1}-{idx + step}.pdf"
                sub.save(out_pdf, garbage=3, deflate=True)
                sub.close()
                if out_pdf.stat().st_size <= max_bytes or step == 1:
                    break
                out_pdf.unlink(missing_ok=True)
                step = max(1, step // 2)
            slices.append((idx + 1, idx + step, out_pdf))
            idx += step
            slice_num += 1
    return slices


def run_segmented_flash_extract(
    pdf_path: Path,
    out_dir: Path,
    max_pages: int = 15,
    force: bool = False,
) -> tuple[bool, str]:
    """Extract PDF using `mineru-open-api flash-extract` on local PyMuPDF physical slices."""
    parts_dir = out_dir / "_pdf_parts"
    seg_root = out_dir / "_segments"
    if force and parts_dir.exists():
        shutil.rmtree(parts_dir, ignore_errors=True)
    if force and seg_root.exists():
        shutil.rmtree(seg_root, ignore_errors=True)

    slices = build_flash_slices(pdf_path, parts_dir, max_pages=min(max_pages, 20), max_mb=8.5)
    merged_parts: list[str] = []

    for idx, (p_start, p_end, slice_pdf) in enumerate(slices, 1):
        seg_out = seg_root / f"flash_{idx:02d}_p{p_start:03d}-{p_end:03d}"
        seg_out.mkdir(parents=True, exist_ok=True)
        existing_md, _ = locate_md_and_images(seg_out, exclude_dirs=set())
        if existing_md is None:
            cmd = [
                "mineru-open-api",
                "flash-extract",
                str(slice_pdf),
                "-o",
                str(seg_out),
                "--language",
                "en",
                "--formula",
                "--table",
                "--timeout",
                "300",
            ]
            print(
                f"[flash-extract {idx}/{len(slices)}] pages {p_start}-{p_end} "
                f"({slice_pdf.stat().st_size / 1048576:.2f} MB)..."
            )
            rc, out = run_cli_with_retry(cmd, proc_timeout=360, max_retries=5, base_delay=10)
            if rc != 0:
                return False, out
            existing_md, _ = locate_md_and_images(seg_out, exclude_dirs=set())
            if existing_md is None:
                return False, f"flash-extract produced no .md for pages {p_start}-{p_end}"
        seg_text = existing_md.read_text(encoding="utf-8", errors="replace").strip()
        if seg_text:
            merged_parts.append(seg_text)

    (out_dir / "full.md").write_text("\n\n".join(merged_parts) + "\n", encoding="utf-8")
    return True, "ok"


def run_segmented_extract(
    pdf_path: Path,
    out_dir: Path,
    total_pages: int,
    segment_pages: int = 40,
) -> tuple[bool, str]:
    """Run `mineru-open-api extract` in `--pages` segments and merge md + images safely."""
    seg_root = out_dir / "_segments"
    seg_root.mkdir(parents=True, exist_ok=True)
    merged_parts: list[str] = []
    dst_images = out_dir / "images"

    ranges: list[tuple[int, int]] = []
    start = 1
    while start <= total_pages:
        end = min(start + segment_pages - 1, total_pages)
        ranges.append((start, end))
        start = end + 1

    for idx, (p_start, p_end) in enumerate(ranges, 1):
        seg_dir = seg_root / f"seg_{idx:02d}_{p_start:03d}_{p_end:03d}"
        seg_dir.mkdir(parents=True, exist_ok=True)
        existing_md, existing_img = locate_md_and_images(seg_dir, exclude_dirs=set())
        if existing_md is None:
            cmd = [
                "mineru-open-api",
                "extract",
                str(pdf_path),
                "-o",
                str(seg_dir),
                "-f",
                "md",
                "--model",
                "pipeline",
                "--formula",
                "--table",
                "--language",
                "en",
                "--pages",
                f"{p_start}-{p_end}",
                "--timeout",
                "900",
            ]
            print(f"[extract segment {idx}/{len(ranges)}] pages {p_start}-{p_end} ...")
            rc, out = run_cli_with_retry(cmd, proc_timeout=960, max_retries=4, base_delay=15)
            if rc != 0:
                return False, out
            existing_md, existing_img = locate_md_and_images(seg_dir, exclude_dirs=set())
            if existing_md is None:
                return False, f"No markdown produced for segment {p_start}-{p_end}"
        seg_text = existing_md.read_text(encoding="utf-8", errors="replace")
        seg_text = rewrite_and_copy_images(
            seg_text,
            existing_img,
            dst_images,
            prefix=f"seg{idx:02d}_",
        )
        merged_parts.append(seg_text.strip())

    (out_dir / "full.md").write_text("\n\n".join(merged_parts) + "\n", encoding="utf-8")
    return True, "ok"


def render_pdf_figure_pages(pdf_path: Path, images_dir: Path, dpi: int = 160) -> list[dict[str, Any]]:
    """Detect pages with Figure captions or large embedded images and render PNGs to images_dir."""
    images_dir.mkdir(parents=True, exist_ok=True)
    figure_pages: list[dict[str, Any]] = []
    seen_fig_nums: dict[str, str] = {}

    with fitz.open(pdf_path) as doc:
        for p_idx, page in enumerate(doc, 1):
            text = page.get_text("text") or ""
            fig_matches = FIG_CAPTION_RE.findall(text)
            # Check embedded raster images (ignore tiny logos/icons < 150x100)
            large_imgs = 0
            for info in page.get_image_info(xrefs=False):
                w = info.get("width", 0)
                h = info.get("height", 0)
                if w >= 150 and h >= 100:
                    large_imgs += 1

            # Also check inline lines matching "Figure N" / "Fig. N" more loosely if large_imgs > 0
            if not fig_matches and large_imgs == 0:
                continue

            # Skip cover/first page if it only has a publisher logo (no figure caption)
            if p_idx == 1 and not fig_matches:
                continue

            fname = f"fig_p{p_idx:03d}.png"
            out_png = images_dir / fname
            if not out_png.exists():
                pix = page.get_pixmap(dpi=dpi, alpha=False)
                pix.save(str(out_png))

            captions: list[str] = []
            for ln in text.splitlines():
                s = ln.strip()
                if FIG_CAPTION_RE.match(s):
                    captions.append(s[:160])

            fig_nums = []
            for num in fig_matches:
                norm = num.strip()
                if norm not in fig_nums:
                    fig_nums.append(norm)
                if norm not in seen_fig_nums:
                    seen_fig_nums[norm] = f"images/{fname}"

            figure_pages.append(
                {
                    "page": p_idx,
                    "file": f"images/{fname}",
                    "figure_numbers": fig_nums,
                    "large_embedded_images": large_imgs,
                    "captions": captions,
                }
            )

    index_path = images_dir / "figures_index.json"
    index_path.write_text(
        json.dumps(
            {
                "figure_pages": figure_pages,
                "by_figure_number": seen_fig_nums,
            },
            ensure_ascii=False,
            indent=2,
        )
        + "\n",
        encoding="utf-8",
    )
    return figure_pages


def resolve_image_placeholders(md_text: str, figure_pages: list[dict[str, Any]]) -> str:
    """Replace `<!-- image-->` near numbered figure captions with rendered page PNGs; drop logos."""
    if "<!-- image-->" not in md_text and "<!-- image -->" not in md_text:
        return md_text

    by_fig_num: dict[str, str] = {}
    for fp in figure_pages:
        for num in fp.get("figure_numbers", []):
            by_fig_num.setdefault(num.upper(), fp["file"])

    lines = md_text.splitlines()
    out_lines: list[str] = []
    n = len(lines)

    for i, line in enumerate(lines):
        if re.fullmatch(r"\s*<!--\s*image\s*-->\s*", line, flags=re.IGNORECASE):
            # Look within +/- 5 non-empty lines for a Figure N / Fig. N caption
            matched_num: str | None = None
            for offset in range(1, 7):
                for idx in (i + offset, i - offset):
                    if 0 <= idx < n:
                        m = re.match(
                            r"^\s*(?:\*{1,2}|#{1,4}\s*)?(?:Figure|Fig\.?)\s+([A-Z]?\d+(?:\.\d+)?[a-z]?)\b",
                            lines[idx],
                            flags=re.IGNORECASE,
                        )
                        if m:
                            cand = m.group(1).upper()
                            if cand in by_fig_num:
                                matched_num = cand
                                break
                if matched_num:
                    break
            if matched_num:
                img_md = f"![Figure {matched_num}]({by_fig_num[matched_num]})"
                if not out_lines or out_lines[-1] != img_md:
                    out_lines.append(img_md)
            # Otherwise drop decorative <!-- image--> placeholder (logos, headers, etc.)
            continue
        out_lines.append(line)

    return "\n".join(out_lines) + ("\n" if md_text.endswith("\n") else "")


def estimate_reference_entries(block_lines: list[str]) -> int:
    """Estimate number of bibliography entries inside a stripped References block."""
    body_lines = [ln.strip() for ln in block_lines[1:] if ln.strip()]
    if not body_lines:
        return 0
    numbered = sum(1 for ln in body_lines if re.match(r"^(?:\[\d+\]|\d{1,3}\.)\s+[A-Z]", ln))
    if numbered >= 3:
        return numbered
    raw_block = "\n".join(block_lines[1:]).strip()
    paras = [p.strip() for p in re.split(r"\n\s*\n+", raw_block) if p.strip()]
    entries = [p for p in paras if len(p) > 20 and not re.fullmatch(r"\d{1,3}", p)]
    if len(entries) >= 3:
        return len(entries)
    author_lines = sum(1 for ln in body_lines if re.match(r"^[A-Z][a-zA-Z\-'`]+,\s+", ln))
    return max(author_lines, len(entries), 1)


def strip_references_sections(md_text: str) -> tuple[str, list[dict[str, Any]], int]:
    """Strip References/Bibliography sections in-place while preserving subsequent Appendices."""
    lines = md_text.splitlines()
    out_lines: list[str] = []
    blocks: list[dict[str, Any]] = []
    total_refs = 0

    i = 0
    in_fence = False
    while i < len(lines):
        line = lines[i]
        if line.strip().startswith("```"):
            in_fence = not in_fence
            out_lines.append(line)
            i += 1
            continue

        if not in_fence and REF_HEADING_RE.match(line):
            start_idx = i
            j = i + 1
            fence_inner = False
            while j < len(lines):
                cand = lines[j]
                if cand.strip().startswith("```"):
                    fence_inner = not fence_inner
                if not fence_inner and POST_REF_SECTION_RE.match(cand):
                    break
                j += 1

            block_slice = lines[start_idx:j]
            non_empty = [ln for ln in block_slice[1:] if ln.strip()]
            if len(non_empty) >= 4 or j == len(lines):
                est = estimate_reference_entries(block_slice)
                total_refs += est
                blocks.append(
                    {
                        "heading": line.strip(),
                        "start_line": start_idx + 1,
                        "end_line": j,
                        "entries": est,
                    }
                )
                out_lines.append(f"<!-- REFERENCES_STRIPPED: {est} entries ({line.strip()}) -->")
                out_lines.append("")
                i = j
                continue

        out_lines.append(line)
        i += 1

    return "\n".join(out_lines).rstrip() + "\n", blocks, total_refs


def count_english_words(text: str) -> int:
    cleaned = re.sub(r"<!--.*?-->", " ", text, flags=re.DOTALL)
    cleaned = re.sub(r"<[^>]+>", " ", cleaned)
    return len(re.findall(r"\b[A-Za-z0-9]+(?:['\-][A-Za-z0-9]+)*\b", cleaned))


def count_display_math(text: str) -> int:
    n_dollar = len(re.findall(r"\$\$.*?\$\$", text, flags=re.DOTALL))
    n_bracket = len(re.findall(r"\\\[.*?\\\]", text, flags=re.DOTALL))
    return n_dollar + n_bracket


def count_tables(text: str) -> int:
    html_tbls = len(re.findall(r"<table\b", text, flags=re.IGNORECASE))
    md_tbls = len(re.findall(r"(?m)^\|[^\n]+\|\s*\n\|[\s:\-\|]+\|", text))
    return html_tbls + md_tbls


def split_atomic_blocks(md_text: str) -> list[dict[str, Any]]:
    """Split markdown into atomic blocks so tables, display math, and code fences are never cut."""
    lines = md_text.splitlines()
    blocks: list[dict[str, Any]] = []
    buf: list[str] = []
    i = 0

    def flush_buf() -> None:
        nonlocal buf
        txt = "\n".join(buf).strip()
        if txt:
            is_major_h = bool(re.match(r"^#{1,2}\s+\S", txt)) and "\n" not in txt
            blocks.append({"text": txt, "is_major_heading": is_major_h})
        buf = []

    while i < len(lines):
        line = lines[i]
        stripped = line.strip()

        if stripped.startswith("```"):
            flush_buf()
            fence_lines = [line]
            i += 1
            while i < len(lines):
                fence_lines.append(lines[i])
                if lines[i].strip().startswith("```"):
                    i += 1
                    break
                i += 1
            blocks.append({"text": "\n".join(fence_lines), "is_major_heading": False})
            continue

        if stripped.startswith("$$"):
            flush_buf()
            if stripped.endswith("$$") and len(stripped) > 4:
                blocks.append({"text": line, "is_major_heading": False})
                i += 1
                continue
            math_lines = [line]
            i += 1
            while i < len(lines):
                math_lines.append(lines[i])
                if lines[i].strip().endswith("$$"):
                    i += 1
                    break
                i += 1
            blocks.append({"text": "\n".join(math_lines), "is_major_heading": False})
            continue

        if re.search(r"<table\b", line, re.IGNORECASE):
            flush_buf()
            tbl_lines = [line]
            if not re.search(r"</table>", line, re.IGNORECASE):
                i += 1
                while i < len(lines):
                    tbl_lines.append(lines[i])
                    if re.search(r"</table>", lines[i], re.IGNORECASE):
                        i += 1
                        break
                    i += 1
            else:
                i += 1
            blocks.append({"text": "\n".join(tbl_lines), "is_major_heading": False})
            continue

        if re.match(r"^#{1,4}\s+\S", stripped):
            flush_buf()
            blocks.append(
                {
                    "text": line,
                    "is_major_heading": bool(re.match(r"^#{1,2}\s+\S", stripped)),
                }
            )
            i += 1
            continue

        if not stripped:
            flush_buf()
            i += 1
            continue

        buf.append(line)
        i += 1

    flush_buf()
    return blocks


def chunk_markdown(
    body_md: str,
    min_words: int = 3500,
    max_words: int = 4500,
) -> list[str]:
    """Chunk markdown by headings and ~3,500-4,500 English words."""
    blocks = split_atomic_blocks(body_md)
    if not blocks:
        return []

    chunks: list[list[str]] = []
    cur_blocks: list[str] = []
    cur_words = 0
    heading_break_floor = max(1, int(min_words * 0.85))

    for blk in blocks:
        txt = blk["text"]
        w = count_english_words(txt)
        is_major = blk["is_major_heading"]

        if cur_blocks:
            if is_major and cur_words >= heading_break_floor:
                chunks.append(cur_blocks)
                cur_blocks = []
                cur_words = 0
            elif cur_words + w > max_words and cur_words >= max(400, int(min_words * 0.4)):
                chunks.append(cur_blocks)
                cur_blocks = []
                cur_words = 0

        cur_blocks.append(txt)
        cur_words += w

    if cur_blocks:
        chunks.append(cur_blocks)

    if len(chunks) >= 2:
        last_words = sum(count_english_words(t) for t in chunks[-1])
        prev_words = sum(count_english_words(t) for t in chunks[-2])
        if last_words < max(300, int(min_words * 0.35)) and (prev_words + last_words) <= int(max_words * 1.15):
            chunks[-2].extend(chunks[-1])
            chunks.pop()

    return ["\n\n".join(c).strip() + "\n" for c in chunks]


def extract_document(
    pdf_path: Path,
    out_dir: Path,
    doc_id: str | None = None,
    use_extract: bool = False,
    chunk_only: bool = False,
    force: bool = False,
    segment_pages: int = 40,
    flash_pages: int = 15,
    min_words: int = 3500,
    max_words: int = 4500,
    keep_refs: bool = False,
    render_figures: bool = True,
) -> Path:
    if not pdf_path.exists():
        raise FileNotFoundError(f"PDF not found: {pdf_path}")

    out_dir.mkdir(parents=True, exist_ok=True)
    total_pages = count_pdf_pages(pdf_path)
    canonical_md = out_dir / "full.md"
    backend_used = "existing"

    if not chunk_only:
        existing_md, existing_img = locate_md_and_images(out_dir)
        if existing_md is not None and not force:
            print(f"[skip extract] Found existing markdown: {existing_md}")
            if existing_md.resolve() != canonical_md.resolve():
                txt = existing_md.read_text(encoding="utf-8", errors="replace")
                txt = rewrite_and_copy_images(txt, existing_img, out_dir / "images", prefix="")
                canonical_md.write_text(txt, encoding="utf-8")
        elif not use_extract:
            backend_used = "flash-extract"
            ok, msg = run_segmented_flash_extract(pdf_path, out_dir, max_pages=flash_pages, force=force)
            if not ok:
                raise RuntimeError(f"flash-extract failed: {msg}")
        else:
            raw_out = out_dir / "_raw_extract"
            if force and raw_out.exists():
                shutil.rmtree(raw_out, ignore_errors=True)
            cmd = [
                "mineru-open-api",
                "extract",
                str(pdf_path),
                "-o",
                str(raw_out),
                "-f",
                "md",
                "--model",
                "pipeline",
                "--formula",
                "--table",
                "--language",
                "en",
                "--timeout",
                "900",
            ]
            print(f"[extract] Running MinerU extract on {pdf_path.name} ({total_pages}p)...")
            rc, out = run_cli_with_retry(cmd, proc_timeout=960, max_retries=4, base_delay=15)
            if rc == 0:
                backend_used = "extract"
                found_md, found_img = locate_md_and_images(raw_out, exclude_dirs=set())
                if found_md is None:
                    raise RuntimeError(f"mineru extract succeeded but produced no .md in {raw_out}")
                txt = found_md.read_text(encoding="utf-8", errors="replace")
                txt = rewrite_and_copy_images(txt, found_img, out_dir / "images", prefix="")
                canonical_md.write_text(txt, encoding="utf-8")
            elif is_auth_error(out):
                print(
                    "[fallback] `mineru-open-api extract` auth failed (HTTP 401 / expired token); "
                    "falling back to segmented `flash-extract`...",
                    file=sys.stderr,
                )
                backend_used = "flash-extract"
                ok, msg = run_segmented_flash_extract(pdf_path, out_dir, max_pages=flash_pages, force=force)
                if not ok:
                    raise RuntimeError(f"flash-extract fallback failed: {msg}")
            elif (rc == 124 or is_timeout_error(out)) and total_pages > segment_pages:
                print(
                    f"[fallback] `extract` timed out on {total_pages}p; retrying in {segment_pages}-page segments...",
                    file=sys.stderr,
                )
                backend_used = "extract-segmented"
                ok, msg = run_segmented_extract(pdf_path, out_dir, total_pages, segment_pages=segment_pages)
                if not ok:
                    if is_auth_error(msg):
                        backend_used = "flash-extract"
                        ok2, msg2 = run_segmented_flash_extract(pdf_path, out_dir, max_pages=flash_pages, force=force)
                        if not ok2:
                            raise RuntimeError(f"flash-extract fallback failed: {msg2}")
                    else:
                        raise RuntimeError(f"segmented extract failed: {msg}")
            else:
                raise RuntimeError(f"mineru extract failed (rc={rc}): {out}")

    md_to_chunk = canonical_md if canonical_md.exists() else locate_md_and_images(out_dir)[0]
    if md_to_chunk is None:
        raise FileNotFoundError(f"No markdown found in {out_dir}")

    images_dir = out_dir / "images"
    figure_pages: list[dict[str, Any]] = []
    if render_figures and doc_id != "01":
        figure_pages = render_pdf_figure_pages(pdf_path, images_dir, dpi=160)

    raw_text = md_to_chunk.read_text(encoding="utf-8", errors="replace")
    if figure_pages or "<!-- image" in raw_text:
        raw_text = resolve_image_placeholders(raw_text, figure_pages)
        canonical_md.write_text(raw_text, encoding="utf-8")

    raw_words = count_english_words(raw_text)

    if keep_refs:
        body_text = raw_text
        ref_blocks: list[dict[str, Any]] = []
        ref_count = 0
    else:
        body_text, ref_blocks, ref_count = strip_references_sections(raw_text)

    body_words = count_english_words(body_text)
    chunks = chunk_markdown(body_text, min_words=min_words, max_words=max_words)

    chunks_dir = out_dir / "chunks"
    chunks_dir.mkdir(parents=True, exist_ok=True)
    for old_chunk in chunks_dir.glob("en_*.md"):
        old_chunk.unlink()

    chunk_meta: list[dict[str, Any]] = []
    for idx, ch_text in enumerate(chunks, 1):
        fname = f"en_{idx:02d}.md"
        (chunks_dir / fname).write_text(ch_text, encoding="utf-8")
        first_heading = ""
        for ln in ch_text.splitlines():
            if ln.strip().startswith("#"):
                first_heading = ln.strip()
                break
        chunk_meta.append(
            {
                "filename": fname,
                "word_count": count_english_words(ch_text),
                "heading_preview": first_heading,
                "display_math_count": count_display_math(ch_text),
                "table_count": count_tables(ch_text),
            }
        )

    meta_extract = {
        "doc_id": doc_id,
        "source_pdf": str(pdf_path),
        "source_md": str(canonical_md if canonical_md.exists() else md_to_chunk),
        "images_dir": str(images_dir) if images_dir.is_dir() else None,
        "backend": backend_used,
        "total_pages": total_pages,
        "references_stripped": bool(ref_blocks),
        "references_count": ref_count,
        "references_blocks": ref_blocks,
        "figure_pages_count": len(figure_pages),
        "figure_pages": figure_pages,
        "raw_word_count": raw_words,
        "body_word_count": body_words,
        "display_math_count": count_display_math(body_text),
        "table_count": count_tables(body_text),
        "chunk_count": len(chunks),
        "chunks": chunk_meta,
    }
    meta_path = chunks_dir / "meta_extract.json"
    meta_path.write_text(json.dumps(meta_extract, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print(
        f"[done] doc={doc_id or pdf_path.stem} | pages={total_pages} | backend={backend_used} | "
        f"body_words={body_words} | refs_stripped={ref_count} | fig_pages={len(figure_pages)} | "
        f"chunks={len(chunks)} -> {chunks_dir}"
    )
    return meta_path


def main() -> int:
    parser = argparse.ArgumentParser(description="Extract PDF via MinerU, render figures, strip references, and chunk.")
    parser.add_argument("target", help="doc_id from translation_manifest.json (e.g. 00, A1) or path to a PDF file")
    parser.add_argument("-o", "--out-dir", help="Output directory (defaults to build/mineru_md/<doc_id>)")
    parser.add_argument("--use-extract", action="store_true", help="Try `mineru-open-api extract` first (requires valid token)")
    parser.add_argument("--chunk-only", action="store_true", help="Skip MinerU call and process existing .md in out-dir")
    parser.add_argument("--force", action="store_true", help="Force re-extraction even if .md already exists")
    parser.add_argument("--segment-pages", type=int, default=40, help="Page range size for extract fallback (default 40)")
    parser.add_argument("--flash-pages", type=int, default=15, help="Max pages per flash-extract slice (default 15)")
    parser.add_argument("--min-words", type=int, default=3500, help="Target min words per chunk (default 3500)")
    parser.add_argument("--max-words", type=int, default=4500, help="Target max words per chunk (default 4500)")
    parser.add_argument("--keep-refs", action="store_true", help="Do not strip References/Bibliography section")
    parser.add_argument("--no-render-figures", action="store_true", help="Disable PyMuPDF figure-page PNG rendering")
    args = parser.parse_args()

    manifest = load_manifest()
    if args.target in manifest:
        item = manifest[args.target]
        doc_id = item["doc_id"]
        pdf_path = Path(item["source_pdf"])
        out_dir = Path(args.out_dir) if args.out_dir else (DEFAULT_MINERU_ROOT / doc_id)
    else:
        pdf_path = Path(args.target)
        doc_id = None
        out_dir = Path(args.out_dir) if args.out_dir else (DEFAULT_MINERU_ROOT / pdf_path.stem)

    extract_document(
        pdf_path=pdf_path,
        out_dir=out_dir,
        doc_id=doc_id,
        use_extract=args.use_extract,
        chunk_only=args.chunk_only,
        force=args.force,
        segment_pages=args.segment_pages,
        flash_pages=args.flash_pages,
        min_words=args.min_words,
        max_words=args.max_words,
        keep_refs=args.keep_refs,
        render_figures=not args.no_render_figures,
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
