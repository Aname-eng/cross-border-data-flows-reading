#!/usr/bin/env python3
"""Automated quality verification for Chinese translated academic papers and HTML outputs."""
from __future__ import annotations

import argparse
import json
import re
import sys
from pathlib import Path
from typing import Any

from bs4 import BeautifulSoup

SCRIPTS_DIR = Path(__file__).resolve().parent
PROJECT_ROOT = SCRIPTS_DIR.parent
MANIFEST_PATH = SCRIPTS_DIR / "translation_manifest.json"
ZH_MANIFEST_PATH = SCRIPTS_DIR / "chinese_papers_manifest.json"
MINERU_MD_ROOT = PROJECT_ROOT / "build" / "mineru_md"
TRANSLATIONS_SRC_ROOT = PROJECT_ROOT / "build" / "translations_src"
OUTPUT_ROOT = Path(r"e:\cloud-eagle\中文精读译文")

FORBIDDEN_PHRASES = (
    "此处略",
    "详见原文",
    "推导略",
    "证明略",
    "以下省略",
    "余下省略",
    "其余省略",
    "略去不译",
)

PLACEHOLDER_LEAKS = (
    "ZZCODEPLACEHOLDER",
    "ZZMATHPLACEHOLDER",
    "ZZWRAPPEDTBL",
    "<!-- image",
)

INSTITUTION_HINT_RE = re.compile(
    r"\b(?:University|Department|School|Institute|Faculty|College|NBER|Working Paper|"
    r"Federal Reserve|JEL|Keywords|Correspondence|Email|DOI|Published by|Acknowledgements|"
    r"Acknowledgments|Copyright|Elsevier|Informs|Oxford University Press|Cambridge)\b",
    re.IGNORECASE,
)


def load_manifest() -> dict[str, dict[str, Any]]:
    data = json.loads(MANIFEST_PATH.read_text(encoding="utf-8"))
    items = data["documents"] if isinstance(data, dict) and "documents" in data else data
    return {str(item["doc_id"]): item for item in items}


def load_zh_manifest() -> list[dict[str, Any]]:
    if not ZH_MANIFEST_PATH.is_file():
        return []
    data = json.loads(ZH_MANIFEST_PATH.read_text(encoding="utf-8"))
    return data["documents"] if isinstance(data, dict) and "documents" in data else data


def natural_sort_key(path: Path) -> tuple[int, str]:
    m = re.search(r"(\d+)", path.stem)
    return (int(m.group(1)) if m else 999999, path.name)


def strip_non_prose_for_counts(text: str) -> str:
    """Remove code blocks, math, URLs, HTML tags, and comments to count prose words/chars fairly."""
    s = re.sub(r"<!--.*?-->", " ", text, flags=re.DOTALL)
    s = re.sub(r"(?ms)^[ \t]*(`{3,}|~{3,}).*?\1[ \t]*$", " ", s)
    s = re.sub(r"`[^`\n]+`", " ", s)
    s = re.sub(r"(?<!\\)\$\$.*?(?<!\\)\$\$", " ", s, flags=re.DOTALL)
    s = re.sub(r"(?<!\\)\\\[.*?(?<!\\)\\\]", " ", s, flags=re.DOTALL)
    s = re.sub(r"(?<!\\)\\\(.*?(?<!\\)\\\)", " ", s, flags=re.DOTALL)
    # Remove single-$ math spans on same paragraph
    s = re.sub(r"(?<!\\)\$(?!\$)[^\n$]{1,400}?(?<!\\)\$", " ", s)
    s = re.sub(r"https?://\S+", " ", s)
    s = re.sub(r"!\[[^\]]*\]\([^)]+\)", " ", s)
    s = re.sub(r"<[^>]+>", " ", s)
    return s


def count_cjk_chars(text: str) -> int:
    cleaned = strip_non_prose_for_counts(text)
    return len(re.findall(r"[\u4e00-\u9fff]", cleaned))


def count_en_prose_words(text: str) -> int:
    cleaned = strip_non_prose_for_counts(text)
    return len(re.findall(r"\b[A-Za-z]+(?:['\-][A-Za-z]+)*\b", cleaned))


def count_display_math(text: str) -> int:
    n1 = len(re.findall(r"(?<!\\)\$\$.*?(?<!\\)\$\$", text, flags=re.DOTALL))
    n2 = len(re.findall(r"(?<!\\)\\\[.*?(?<!\\)\\\]", text, flags=re.DOTALL))
    return n1 + n2


def count_tables_md(text: str) -> int:
    html_tbls = len(re.findall(r"<table\b", text, flags=re.IGNORECASE))
    md_tbls = len(re.findall(r"(?m)^\|[^\n]+\|\s*\n\|[\s:\-\|]+\|", text))
    return html_tbls + md_tbls


def find_untranslated_runs(zh_text: str, max_words: int = 45) -> list[dict[str, Any]]:
    """Detect contiguous runs of > max_words untranslated English prose words in zh_XX.md."""
    cleaned = strip_non_prose_for_counts(zh_text)
    findings: list[dict[str, Any]] = []
    paragraphs = re.split(r"\n\s*\n+", cleaned)

    for p_idx, para in enumerate(paragraphs, 1):
        # Split paragraph by CJK characters; inspect pure non-CJK segments
        segments = re.split(r"[\u4e00-\u9fff\u3000-\u303f\uff00-\uffef]+", para)
        for seg in segments:
            words = re.findall(r"\b[A-Za-z]{2,}(?:['\-][A-Za-z]+)*\b", seg)
            if len(words) > max_words:
                # Allow institutional/affiliation header block on first chunk if clearly affiliation/metadata
                if p_idx <= 3 and len(words) <= 85 and INSTITUTION_HINT_RE.search(seg):
                    continue
                # Allow explicit reference omission statement if <= 70 words
                if "references" in seg.lower() and len(words) <= 70:
                    continue
                findings.append(
                    {
                        "word_count": len(words),
                        "excerpt": " ".join(words[:20]) + " ...",
                    }
                )
    return findings


def check_unclosed_math_delimiters(md_text: str) -> list[str]:
    issues: list[str] = []
    no_code = re.sub(r"(?ms)^[ \t]*(`{3,}|~{3,}).*?\1[ \t]*$", "", md_text)
    no_code = re.sub(r"`[^`\n]+`", "", no_code)
    dd_count = len(re.findall(r"(?<!\\)\$\$", no_code))
    if dd_count % 2 != 0:
        issues.append(f"奇数个 $$ 定界符 ({dd_count} 个)，可能存在未闭合公式")
    return issues


def verify_document(
    doc_id: str,
    manifest_by_id: dict[str, dict[str, Any]],
    en_dir_override: Path | None = None,
    zh_dir_override: Path | None = None,
    out_html_override: Path | None = None,
    strict_counts: bool = False,
) -> tuple[bool, dict[str, Any]]:
    errors: list[str] = []
    warnings: list[str] = []

    item = manifest_by_id.get(doc_id, {})
    en_dir = en_dir_override or (MINERU_MD_ROOT / doc_id / "chunks")
    zh_dir = zh_dir_override or (TRANSLATIONS_SRC_ROOT / doc_id)
    out_html = out_html_override or (OUTPUT_ROOT / item.get("output_html", f"{doc_id}.html"))

    # (a) Check en_XX.md and zh_XX.md 1-to-1 correspondence & non-empty
    en_files = sorted(en_dir.glob("en_*.md"), key=natural_sort_key) if en_dir.is_dir() else []
    zh_files = sorted(zh_dir.glob("zh_*.md"), key=natural_sort_key) if zh_dir.is_dir() else []

    if not en_files:
        errors.append(f"(a) 缺少英文分块目录或 en_*.md 文件: {en_dir}")
    if not zh_files:
        errors.append(f"(a) 缺少中文分块目录或 zh_*.md 文件: {zh_dir}")
    if not (zh_dir / "meta.json").is_file():
        errors.append(f"(a) 缺少 meta.json: {zh_dir / 'meta.json'}")

    en_ids = [re.sub(r"^en_", "", p.stem) for p in en_files]
    zh_ids = [re.sub(r"^zh_", "", p.stem) for p in zh_files]
    if en_files and zh_files and en_ids != zh_ids:
        errors.append(f"(a) en_*.md 与 zh_*.md 编号不一一对应: en={en_ids}, zh={zh_ids}")

    for p in en_files + zh_files:
        if not p.read_text(encoding="utf-8", errors="replace").strip():
            errors.append(f"(a) 分块文件为空: {p}")

    # (b) & (c) Word ratio >= 1.15 and untranslated long English paragraphs
    total_en_words = 0
    total_zh_chars = 0
    total_en_display_math = 0
    total_zh_display_math = 0
    total_en_tables = 0
    total_zh_tables = 0
    chunk_ratios: list[dict[str, Any]] = []

    en_by_id = {re.sub(r"^en_", "", p.stem): p for p in en_files}
    zh_by_id = {re.sub(r"^zh_", "", p.stem): p for p in zh_files}

    for cid in zh_ids:
        zh_p = zh_by_id[cid]
        zh_txt = zh_p.read_text(encoding="utf-8", errors="replace")
        zh_c = count_cjk_chars(zh_txt)
        total_zh_chars += zh_c
        total_zh_display_math += count_display_math(zh_txt)
        total_zh_tables += count_tables_md(zh_txt)

        if cid in en_by_id:
            en_txt = en_by_id[cid].read_text(encoding="utf-8", errors="replace")
            en_w = count_en_prose_words(en_txt)
            total_en_words += en_w
            total_en_display_math += count_display_math(en_txt)
            total_en_tables += count_tables_md(en_txt)

            ratio = (zh_c / en_w) if en_w > 0 else 99.0
            chunk_ratios.append({"chunk": cid, "zh_chars": zh_c, "en_words": en_w, "ratio": round(ratio, 3)})
            if en_w >= 40 and ratio < 1.15:
                errors.append(
                    f"(b) 分块 zh_{cid}.md 字数比过低: {zh_c}/{en_w} = {ratio:.2f} < 1.15"
                )

        # (c) Untranslated runs > 45 words
        runs = find_untranslated_runs(zh_txt, max_words=45)
        for r in runs:
            errors.append(
                f"(c) zh_{cid}.md 存在连续 {r['word_count']} 个英文单词未译段落: \"{r['excerpt']}\""
            )

        # Check unclosed $$ in markdown
        for m_issue in check_unclosed_math_delimiters(zh_txt):
            errors.append(f"(e) zh_{cid}.md {m_issue}")

        # Forbidden phrases in zh markdown (ignoring explicit reference note line)
        for ln in zh_txt.splitlines():
            if "参考文献" in ln and "略去逐条" in ln:
                continue
            for phrase in FORBIDDEN_PHRASES:
                if phrase in ln:
                    errors.append(f"(e) zh_{cid}.md 含有禁用偷懒词 \"{phrase}\": {ln.strip()[:80]}")

    overall_ratio = (total_zh_chars / total_en_words) if total_en_words > 0 else 0.0
    if total_en_words > 0 and overall_ratio < 1.15:
        errors.append(
            f"(b) 全篇中文字数/英文词数比过低: {total_zh_chars}/{total_en_words} = {overall_ratio:.2f} < 1.15"
        )

    # (d) Formula and table count deviation <= 15%
    if total_en_display_math > 0:
        math_dev = abs(total_zh_display_math - total_en_display_math) / total_en_display_math
        if math_dev > 0.15:
            msg = (
                f"(d) 展示公式数偏差超出 15%: 原文 {total_en_display_math} vs 译文 {total_zh_display_math} "
                f"(偏差 {math_dev * 100:.1f}%)，请人工复核"
            )
            (errors if strict_counts else warnings).append(msg)

    if total_en_tables > 0:
        tbl_dev = abs(total_zh_tables - total_en_tables) / total_en_tables
        if tbl_dev > 0.15:
            msg = (
                f"(d) 表格数偏差超出 15%: 原文 {total_en_tables} vs 译文 {total_zh_tables} "
                f"(偏差 {tbl_dev * 100:.1f}%)，请人工复核"
            )
            (errors if strict_counts else warnings).append(msg)

    # (e) Check compiled HTML
    html_tables_count = 0
    img_count = 0
    if not out_html.is_file():
        errors.append(f"(e) 尚未生成输出 HTML: {out_html}")
    else:
        html_text = out_html.read_text(encoding="utf-8", errors="replace")
        for leak in PLACEHOLDER_LEAKS:
            if leak in html_text:
                errors.append(f"(e) 输出 HTML 存在未替换/泄露占位符: {leak}")

        soup = BeautifulSoup(html_text, "html.parser")
        doc_content = soup.find(id="doc-content")
        if doc_content is None:
            errors.append("(e) 输出 HTML 缺少 #doc-content 正文容器")
        else:
            html_tables_count = len(doc_content.find_all("table"))
            # Check broken images
            base_dir = out_html.parent
            for img in doc_content.find_all("img"):
                img_count += 1
                src = (img.get("src") or "").strip()
                if not src:
                    errors.append("(e) HTML 中存在空 src 的 <img> 标签")
                    continue
                if re.match(r"^(?:https?:|data:)", src, re.IGNORECASE):
                    continue
                resolved = (base_dir / src).resolve()
                if not resolved.is_file() or resolved.stat().st_size == 0:
                    errors.append(f"(e) HTML 存在断链或空图片: src={src}")

            # Check leaked HTML tags or &amp; inside math delimiters in raw HTML (avoiding BeautifulSoup str() escaping & -> &amp;)
            m_dc_raw = re.search(
                r'<div\b[^>]*\bid=["\']doc-content["\'][^>]*>(.*?)</div>\s*</article>',
                html_text,
                flags=re.IGNORECASE | re.DOTALL,
            )
            dc_html = m_dc_raw.group(1) if m_dc_raw else html_text
            for pat_name, pat in (
                ("$$...$$", r"\$\$(.+?)\$\$"),
                (r"\[...\]", r"\\\[(.+?)\\\]"),
                (r"\(...\)", r"\\\((.+?)\\\)"),
            ):
                for m_math in re.finditer(pat, dc_html, flags=re.DOTALL):
                    inner_m = m_math.group(1)
                    if re.search(r"</?(?:em|strong|p|br|a|ul|li|code)\b", inner_m, re.IGNORECASE) or "&amp;" in inner_m:
                        errors.append(
                            f"(e) HTML 数学块 {pat_name} 内含未保护 HTML 标签或 &amp;: {inner_m.strip()[:60]}"
                        )

            # Check unresolved [^N] footnotes or broken %-encoded footnote hrefs
            fn_raw = re.findall(r"\[\^[A-Za-z0-9_\-]+\]", doc_content.get_text())
            if fn_raw:
                errors.append(f"(e) HTML 正文存在未解析 Markdown 脚注标记: {fn_raw[:5]} (共 {len(fn_raw)} 处)")
            pct_hrefs = [a.get("href") for a in doc_content.find_all("a") if (a.get("href") or "").startswith("%")]
            if pct_hrefs:
                errors.append(f"(e) HTML 存在异常 %-编码链接（疑似未解析脚注）: {pct_hrefs[:3]}")

            # Check forbidden phrases in HTML body (excluding .refs-note)
            for aside in doc_content.find_all(class_="refs-note"):
                aside.decompose()
            body_text = doc_content.get_text("\n")
            for phrase in FORBIDDEN_PHRASES:
                if phrase in body_text:
                    errors.append(f"(e) HTML 正文含有禁用偷懒词 \"{phrase}\"")

            # Special check for doc 01: all 33 slide PNGs present
            if doc_id == "01":
                missing_slides = [
                    f"slide-{i:02d}.png"
                    for i in range(1, 34)
                    if f"slide-{i:02d}.png" not in html_text
                    or not (OUTPUT_ROOT / "assets" / "images" / "01" / f"slide-{i:02d}.png").is_file()
                ]
                if missing_slides:
                    errors.append(f"(e) PPT 01 缺少幻灯片图像或未在 HTML 嵌入: {missing_slides[:8]} (共 {len(missing_slides)} 页)")

        # Check meta_extract figure_pages warning if images=0 while figure_pages>0
        meta_ext_path = en_dir / "meta_extract.json"
        if meta_ext_path.is_file():
            try:
                em = json.loads(meta_ext_path.read_text(encoding="utf-8"))
                fig_pages = em.get("figure_pages_count", 0)
                if fig_pages > 0 and img_count == 0:
                    warnings.append(
                        f"(e) 原文检测到 {fig_pages} 个含图页面，但生成 HTML 中未嵌入任何 <img>，请复核是否遗漏配图"
                    )
            except Exception:
                pass

    passed = len(errors) == 0
    report = {
        "doc_id": doc_id,
        "passed": passed,
        "output_html": str(out_html),
        "chunks_en": len(en_files),
        "chunks_zh": len(zh_files),
        "total_en_words": total_en_words,
        "total_zh_chars": total_zh_chars,
        "overall_ratio": round(overall_ratio, 3),
        "display_math_en": total_en_display_math,
        "display_math_zh": total_zh_display_math,
        "tables_en": total_en_tables,
        "tables_zh": total_zh_tables,
        "tables_html": html_tables_count,
        "images_html": img_count,
        "errors": errors,
        "warnings": warnings,
    }
    return passed, report


def print_report(rep: dict[str, Any]) -> None:
    status = "PASS" if rep["passed"] else "FAIL"
    print(
        f"[{status}] {rep['doc_id']} | chunks={rep['chunks_zh']}/{rep['chunks_en']} | "
        f"ratio={rep['overall_ratio']:.2f} ({rep['total_zh_chars']}zh/{rep['total_en_words']}en) | "
        f"math={rep['display_math_zh']}/{rep['display_math_en']} | "
        f"tables={rep['tables_zh']}/{rep['tables_en']}(html:{rep['tables_html']}) | "
        f"imgs={rep['images_html']}"
    )
    for w in rep["warnings"]:
        print(f"  [WARN] {w}")
    for e in rep["errors"]:
        print(f"  [ERR]  {e}")


def check_index_page(manifest_by_id: dict[str, dict[str, Any]]) -> bool:
    """Verify index.html links to all manifest HTMLs and Chinese PDFs (with Z03 appendix) and has no placeholders."""
    errors: list[str] = []
    index_path = OUTPUT_ROOT / "index.html"
    if not index_path.is_file() or index_path.stat().st_size == 0:
        print(f"[FAIL] index.html | 缺失或为空: {index_path}")
        return False

    html_text = index_path.read_text(encoding="utf-8", errors="replace")
    soup = BeautifulSoup(html_text, "html.parser")

    for asset in ("assets/reader.css", "assets/reader.js"):
        ap = OUTPUT_ROOT / asset
        if not ap.is_file() or ap.stat().st_size == 0:
            errors.append(f"缺少或空静态资源: {asset}")

    hrefs = {
        (a.get("href") or "").strip()
        for a in soup.find_all("a")
        if (a.get("href") or "").strip()
    }

    en_checked = 0
    for did, item in manifest_by_id.items():
        rel_html = str(item.get("output_html") or "")
        if not rel_html:
            errors.append(f"{did}: manifest 缺少 output_html")
            continue
        if rel_html not in hrefs:
            errors.append(f"index.html 缺少 {did} 链接: {rel_html}")
        target = OUTPUT_ROOT / rel_html
        if not target.is_file() or target.stat().st_size == 0:
            errors.append(f"index.html 所指 HTML 文件不存在或为空: {rel_html}")
        en_checked += 1

    zh_papers = load_zh_manifest()
    if not zh_papers:
        errors.append(f"缺少中文拓展文献清单或为空: {ZH_MANIFEST_PATH}")
    zh_pdf_checked = 0
    for zp in zh_papers:
        zid = zp.get("doc_id", "?")
        rel_pdf = str(zp.get("target_pdf") or "")
        if not rel_pdf:
            errors.append(f"{zid}: 缺少 target_pdf")
        else:
            zh_pdf_checked += 1
            if rel_pdf not in hrefs:
                errors.append(f"index.html 缺少 {zid} PDF 链接: {rel_pdf}")
            p = OUTPUT_ROOT / rel_pdf
            if not p.is_file() or p.stat().st_size == 0:
                errors.append(f"index.html 所指中文 PDF 不存在或为空: {rel_pdf}")

        app_pdf = str(zp.get("appendix_target_pdf") or "")
        if app_pdf:
            zh_pdf_checked += 1
            if app_pdf not in hrefs:
                errors.append(f"index.html 缺少 {zid} 附录 PDF 链接: {app_pdf}")
            ap = OUTPUT_ROOT / app_pdf
            if not ap.is_file() or ap.stat().st_size == 0:
                errors.append(f"index.html 所指附录 PDF 不存在或为空: {app_pdf}")

    for href in sorted(hrefs):
        if href.startswith("#") or re.match(r"^(?:https?:|mailto:|javascript:)", href, re.IGNORECASE):
            continue
        clean_href = href.split("#", 1)[0].split("?", 1)[0]
        if clean_href.lower().endswith((".html", ".pdf")):
            target = (OUTPUT_ROOT / clean_href).resolve()
            if not target.is_file() or target.stat().st_size == 0:
                errors.append(f"index.html 本地链接断链或文件为空: {href}")

    for cls_name in ("idx-wait-btn", "status-pending", "status-wip"):
        found = soup.find_all(class_=cls_name)
        if found:
            errors.append(f"index.html 仍含未生成占位状态元素 .{cls_name} ({len(found)} 处)")

    for ph_txt in ("尚未生成 HTML", "翻译中 · 待生成", "译稿编译中", "PDF 待同步", "待同步"):
        if ph_txt in html_text:
            errors.append(f"index.html 仍含未生成占位文案: {ph_txt}")

    passed = len(errors) == 0
    status = "PASS" if passed else "FAIL"
    print(
        f"[{status}] index.html | en_html_links={en_checked} | zh_pdf_links={zh_pdf_checked} | "
        f"errors={len(errors)}"
    )
    for e in errors:
        print(f"  [ERR]  {e}")
    return passed


def main() -> int:
    parser = argparse.ArgumentParser(description="Verify translated Chinese chunks and generated HTML.")
    parser.add_argument("doc_id", nargs="?", help="Document ID to verify (e.g., 00, 01, A1..C4, E1..E8)")
    parser.add_argument("--all", action="store_true", help="Verify all documents in manifest")
    parser.add_argument("--check-index", action="store_true", help="Verify index.html links, PDFs, and no placeholders")
    parser.add_argument("--strict-counts", action="store_true", help="Treat >15%% math/table count deviation as error")
    parser.add_argument("--en-dir", help="Override English chunks dir (for isolated smoke testing)")
    parser.add_argument("--zh-dir", help="Override Chinese source dir (for isolated smoke testing)")
    parser.add_argument("--out-html", help="Override output HTML path (for isolated smoke testing)")
    args = parser.parse_args()

    manifest = load_manifest()
    if args.all or args.check_index:
        all_ok = True
        if args.all:
            for did in manifest:
                ok, rep = verify_document(did, manifest, strict_counts=args.strict_counts)
                print_report(rep)
                if not ok:
                    all_ok = False
        if args.check_index:
            if not check_index_page(manifest):
                all_ok = False
        return 0 if all_ok else 1

    if not args.doc_id:
        parser.print_help()
        return 1

    ok, rep = verify_document(
        args.doc_id,
        manifest,
        en_dir_override=Path(args.en_dir) if args.en_dir else None,
        zh_dir_override=Path(args.zh_dir) if args.zh_dir else None,
        out_html_override=Path(args.out_html) if args.out_html else None,
        strict_counts=args.strict_counts,
    )
    print_report(rep)
    return 0 if ok else 1


if __name__ == "__main__":
    raise SystemExit(main())
