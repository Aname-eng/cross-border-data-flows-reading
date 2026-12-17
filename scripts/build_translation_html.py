#!/usr/bin/env python3
"""Compile translated Chinese Markdown chunks into standalone KaTeX-enabled HTML and build index.html."""
from __future__ import annotations

import argparse
import html as html_lib
import json
import re
import shutil
import sys
from pathlib import Path
from typing import Any

import fitz  # PyMuPDF
from markdown_it import MarkdownIt

SCRIPTS_DIR = Path(__file__).resolve().parent
PROJECT_ROOT = SCRIPTS_DIR.parent
MANIFEST_PATH = SCRIPTS_DIR / "translation_manifest.json"
ZH_MANIFEST_PATH = SCRIPTS_DIR / "chinese_papers_manifest.json"
TRANSLATIONS_SRC_ROOT = PROJECT_ROOT / "build" / "translations_src"
MINERU_MD_ROOT = PROJECT_ROOT / "build" / "mineru_md"
OUTPUT_ROOT = Path(r"e:\cloud-eagle\中文精读译文")
ASSETS_DIR = OUTPUT_ROOT / "assets"
IMAGES_OUT_ROOT = ASSETS_DIR / "images"
ZH_PAPERS_OUT_ROOT = OUTPUT_ROOT / "zh_papers"

GROUP_ORDER = ["核心必读", "路线A", "路线B", "路线C", "前沿与平行范式"]
GROUP_DESCRIPTIONS = {
    "核心必读": "CCWZ 原工作论文与 AFA 2026 作者汇报幻灯片，全书/读书会核心基准模型。",
    "路线A": "数据隐私、数据外部性与跨境数据监管政策文献（OECD/WTO、Ichihashi、Acemoglu 等）。",
    "路线B": "宏观数据经济、信息生产函数与 GDPR/AI 数字贸易实证文献（Farboodi & Veldkamp、Demirer 等）。",
    "路线C": "数据要素、知识积累、人力资本与内生经济增长理论文献（Cong 等、Chang-Wu-Zhang、Lee）。",
    "前沿与平行范式": "数据非竞争性、跨境数据贸易监管、市场扩张与福利扭曲、结构引力估计、消费到生产广义增长、日本企业实证、数字平台竞争及 DTID 全球政策趋势。",
}


def load_manifest() -> list[dict[str, Any]]:
    data = json.loads(MANIFEST_PATH.read_text(encoding="utf-8"))
    return data["documents"] if isinstance(data, dict) and "documents" in data else data


def load_zh_manifest() -> list[dict[str, Any]]:
    if not ZH_MANIFEST_PATH.is_file():
        return []
    data = json.loads(ZH_MANIFEST_PATH.read_text(encoding="utf-8"))
    return data["documents"] if isinstance(data, dict) and "documents" in data else data


def sync_chinese_papers(zh_papers: list[dict[str, Any]]) -> int:
    """Copy Chinese reference PDFs (and appendices) into OUTPUT_ROOT/zh_papers/ without modifying sources."""
    if not zh_papers:
        return 0
    ZH_PAPERS_OUT_ROOT.mkdir(parents=True, exist_ok=True)
    copied = 0
    for item in zh_papers:
        pairs = [(item.get("source_pdf"), item.get("target_pdf"))]
        if item.get("appendix_source_pdf") and item.get("appendix_target_pdf"):
            pairs.append((item.get("appendix_source_pdf"), item.get("appendix_target_pdf")))
        for src_raw, rel_dst in pairs:
            if not src_raw or not rel_dst:
                continue
            src_path = Path(src_raw)
            dst_path = OUTPUT_ROOT / rel_dst
            dst_path.parent.mkdir(parents=True, exist_ok=True)
            if not src_path.is_file():
                print(f"[warn] Chinese PDF source missing: {src_path}", file=sys.stderr)
                continue
            need_copy = (
                not dst_path.is_file()
                or dst_path.stat().st_size != src_path.stat().st_size
            )
            if need_copy and src_path.resolve() != dst_path.resolve():
                shutil.copy2(src_path, dst_path)
                copied += 1
    return copied


def natural_chunk_sort_key(path: Path) -> tuple[int, str]:
    m = re.search(r"(\d+)", path.stem)
    return (int(m.group(1)) if m else 999999, path.name)


def is_likely_inline_math(inner: str, after_char: str) -> bool:
    """Distinguish LaTeX inline `$ ... $` from currency amounts like `$50 million ... $100`."""
    if not inner or "\n\n" in inner:
        return False
    s = inner.strip()
    if not s:
        return False
    has_math_syntax = bool(re.search(r"[\\\_\^\{\}=<>+\*/|~]", s))
    if has_math_syntax:
        return True
    # Currency guard: starts with digit and has spaces/letters (e.g. "$50 million to $") or ends right before digit
    if re.match(r"^\d", s) and (re.search(r"\s+[A-Za-z]{2,}", s) or after_char.isdigit()):
        return False
    # Long plain prose between two dollar signs is almost certainly two currency mentions
    if len(s) > 100 and " " in s:
        return False
    return True


def protect_code_and_math(md_text: str) -> tuple[str, dict[str, str]]:
    """Protect fenced/inline code and all math blocks before Markdown parsing."""
    code_map: dict[str, str] = {}
    math_map: dict[str, str] = {}
    code_counter = 0
    math_counter = 0

    def next_code_key() -> str:
        nonlocal code_counter
        code_counter += 1
        return f"ZZCODEPLACEHOLDER{code_counter:06d}ZZ"

    def next_math_key() -> str:
        nonlocal math_counter
        math_counter += 1
        return f"ZZMATHPLACEHOLDER{math_counter:06d}ZZ"

    def _store_code(m: re.Match[str]) -> str:
        k = next_code_key()
        code_map[k] = m.group(0)
        return k

    def _store_math(m: re.Match[str]) -> str:
        k = next_math_key()
        math_map[k] = m.group(0)
        return k

    # Strip raw MinerU decorative <!-- image--> comments before parsing
    text = re.sub(r"<!--\s*image\s*-->", "", md_text, flags=re.IGNORECASE)

    # 1. Protect fenced code blocks ```...``` or ~~~...~~~
    text = re.sub(
        r"(?ms)^([ \t]*)(`{3,}|~{3,})([^\n]*)\n(.*?)\n\1\2[ \t]*$",
        _store_code,
        text,
    )

    # 2. Protect inline code `...`
    text = re.sub(
        r"(`+)([^`\n]+?)\1",
        _store_code,
        text,
    )

    # 3. Protect display math $$...$$ (no length limit; allows trailing \\ before $$)
    text = re.sub(
        r"(?<![\\$])\$\$(.+?)\$\$",
        _store_math,
        text,
        flags=re.DOTALL,
    )

    # 4. Protect display math \[...\]
    text = re.sub(
        r"(?<!\\)\\\[(.+?)\\\]",
        _store_math,
        text,
        flags=re.DOTALL,
    )

    # 5. Protect inline math \(...\)
    text = re.sub(
        r"(?<!\\)\\\((.+?)\\\)",
        _store_math,
        text,
        flags=re.DOTALL,
    )

    # 6. Scan inline math $...$ safely (handling escaped \$ and currency)
    out: list[str] = []
    i = 0
    n = len(text)
    while i < n:
        if text[i] == "$" and (i == 0 or text[i - 1] != "\\") and not (i + 1 < n and text[i + 1] == "$"):
            # Search for matching closing unescaped single $
            j = i + 1
            found_j = -1
            while j < n and (j - i) <= 600:
                if text[j] == "\n" and j + 1 < n and text[j + 1] == "\n":
                    break
                if text[j] == "$" and text[j - 1] != "\\" and not (j + 1 < n and text[j + 1] == "$"):
                    found_j = j
                    break
                j += 1
            if found_j != -1:
                inner = text[i + 1 : found_j]
                after_char = text[found_j + 1] if found_j + 1 < n else ""
                if is_likely_inline_math(inner, after_char):
                    key = next_math_key()
                    math_map[key] = text[i : found_j + 1]
                    out.append(key)
                    i = found_j + 1
                    continue
        out.append(text[i])
        i += 1

    protected = "".join(out)

    # Restore code blocks BEFORE MarkdownIt so MarkdownIt renders <pre><code> naturally
    for k, v in code_map.items():
        protected = protected.replace(k, v)

    return protected, math_map


def escape_math_angles(math_src: str) -> str:
    """Escape bare < and > inside math blocks so browser HTML parser won't break tags before KaTeX."""
    return math_src.replace("<", "&lt;").replace(">", "&gt;")


def restore_math(html_text: str, math_map: dict[str, str]) -> str:
    for k, v in math_map.items():
        html_text = html_text.replace(k, escape_math_angles(v))
    return html_text


def wrap_tables(html_text: str) -> str:
    """Wrap every <table>...</table> in <div class='table-wrap'> if not already wrapped."""
    def _wrap(m: re.Match[str]) -> str:
        tbl = m.group(0)
        return f'<div class="table-wrap">{tbl}</div>'

    # Avoid double-wrapping if already wrapped
    sentinel_pairs: list[tuple[str, str]] = []
    def _stash_wrapped(m: re.Match[str]) -> str:
        key = f"ZZWRAPPEDTBL{len(sentinel_pairs):05d}ZZ"
        sentinel_pairs.append((key, m.group(0)))
        return key

    tmp = re.sub(
        r'<div\b[^>]*class=["\'][^"\']*\btable-wrap\b[^"\']*["\'][^>]*>\s*<table\b.*?</table>\s*</div>',
        _stash_wrapped,
        html_text,
        flags=re.IGNORECASE | re.DOTALL,
    )
    tmp = re.sub(r"<table\b.*?</table>", _wrap, tmp, flags=re.IGNORECASE | re.DOTALL)
    for k, orig in sentinel_pairs:
        tmp = tmp.replace(k, orig)
    return tmp


def resolve_local_image(raw_src: str, doc_id: str, src_dir: Path) -> Path | None:
    """Find a referenced local image across likely candidate directories."""
    clean = raw_src.split("?")[0].split("#")[0].strip()
    if not clean or re.match(r"^(?:https?:|data:|mailto:)", clean, re.IGNORECASE):
        return None
    p = Path(clean)
    if p.is_absolute() and p.is_file():
        return p

    fname = p.name
    candidates = [
        src_dir / clean,
        src_dir / "images" / fname,
        MINERU_MD_ROOT / doc_id / clean,
        MINERU_MD_ROOT / doc_id / "images" / fname,
        PROJECT_ROOT / "tutorial" / "figures" / fname,
        OUTPUT_ROOT / clean,
        IMAGES_OUT_ROOT / doc_id / fname,
    ]
    for cand in candidates:
        if cand.is_file():
            return cand
    return None


def copy_and_rewrite_images(html_text: str, doc_id: str, src_dir: Path) -> str:
    """Copy referenced images to assets/images/<doc_id>/ and rewrite <img src>."""
    dst_dir = IMAGES_OUT_ROOT / doc_id
    dst_dir.mkdir(parents=True, exist_ok=True)

    def _rewrite(m: re.Match[str]) -> str:
        prefix, raw_src, suffix = m.group(1), m.group(2), m.group(3)
        if re.match(r"^(?:https?:|data:)", raw_src.strip(), re.IGNORECASE):
            return m.group(0)
        resolved = resolve_local_image(raw_src, doc_id, src_dir)
        if resolved is None:
            return m.group(0)
        dst_file = dst_dir / resolved.name
        if resolved.resolve() != dst_file.resolve():
            shutil.copy2(resolved, dst_file)
        rel_src = f"assets/images/{doc_id}/{resolved.name}"
        return f"{prefix}{rel_src}{suffix}"

    return re.sub(r'(<img\b[^>]*\bsrc=["\'])([^"\']+)(["\'])', _rewrite, html_text, flags=re.IGNORECASE)


def ensure_slide_pngs(doc_id: str, source_pdf: str, total_pages: int = 33) -> list[str]:
    """Ensure slide-01.png..slide-NN.png exist under assets/images/<doc_id>/ for PPT layout."""
    dst_dir = IMAGES_OUT_ROOT / doc_id
    dst_dir.mkdir(parents=True, exist_ok=True)
    pdf_path = Path(source_pdf) if source_pdf else None
    missing = [i for i in range(1, total_pages + 1) if not (dst_dir / f"slide-{i:02d}.png").is_file()]
    if missing and pdf_path and pdf_path.is_file():
        with fitz.open(pdf_path) as doc:
            for i in missing:
                if 1 <= i <= len(doc):
                    pix = doc[i - 1].get_pixmap(dpi=160, alpha=False)
                    pix.save(str(dst_dir / f"slide-{i:02d}.png"))
    return [f"assets/images/{doc_id}/slide-{i:02d}.png" for i in range(1, total_pages + 1)]


def format_slides_layout(body_html: str, doc_id: str, source_pdf: str, total_pages: int) -> str:
    """Wrap PPT slide sections into side-by-side .slide-card layout for doc 01."""
    slide_imgs = ensure_slide_pngs(doc_id, source_pdf, total_pages or 33)

    # Split at <h2> or <h3> headings that indicate a slide/page number
    heading_pat = re.compile(
        r'(<h[23]\b[^>]*>.*?(?:Slide|幻灯片|第)\s*(\d{1,2})\s*(?:页|张)?.*?</h[23]>)',
        re.IGNORECASE | re.DOTALL,
    )
    matches = list(heading_pat.finditer(body_html))
    if not matches:
        return body_html

    intro = body_html[: matches[0].start()].strip()
    cards: list[str] = []

    for idx, m in enumerate(matches):
        start = m.start()
        end = matches[idx + 1].start() if idx + 1 < len(matches) else len(body_html)
        section_html = body_html[start:end].strip()
        slide_num = int(m.group(2))
        if not (1 <= slide_num <= len(slide_imgs)):
            slide_num = min(idx + 1, len(slide_imgs))
        img_rel = slide_imgs[slide_num - 1]

        # Remove duplicate embedded slide-XX.png inside .slide-text if already present
        section_clean = re.sub(
            rf'<p>\s*<img\b[^>]*slide-0?{slide_num}\.png[^>]*>\s*</p>|<img\b[^>]*slide-0?{slide_num}\.png[^>]*>',
            "",
            section_html,
            flags=re.IGNORECASE,
        )

        cards.append(
            f'<section class="slide-card" id="slide-{slide_num:02d}">\n'
            f'  <div class="slide-card-head"><span>第 {slide_num} 页 / 共 {len(slide_imgs)} 页</span><span>Slide {slide_num:02d}</span></div>\n'
            f'  <div class="slide-card-body">\n'
            f'    <div class="slide-visual">\n'
            f'      <img src="{html_lib.escape(img_rel)}" alt="Slide {slide_num:02d}" loading="lazy">\n'
            f'      <div class="slide-visual-hint">点击幻灯片原图可放大查看</div>\n'
            f'    </div>\n'
            f'    <div class="slide-text">\n{section_clean}\n    </div>\n'
            f'  </div>\n'
            f'</section>'
        )

    parts = []
    if intro:
        parts.append(intro)
    parts.append('<div class="slides-container">\n' + "\n".join(cards) + "\n</div>")
    return "\n".join(parts)


def render_markdown_to_html(md_text: str, doc_id: str, src_dir: Path) -> str:
    protected_md, math_map = protect_code_and_math(md_text)
    md_parser = MarkdownIt("commonmark", {"html": True, "typographer": False}).enable("table").enable("strikethrough")
    raw_html = md_parser.render(protected_md)
    raw_html = wrap_tables(raw_html)
    raw_html = copy_and_rewrite_images(raw_html, doc_id, src_dir)
    final_html = restore_math(raw_html, math_map)
    return final_html


def render_doc_page(
    doc_id: str,
    meta: dict[str, Any],
    body_html: str,
    refs_note: str,
) -> str:
    title_zh = meta.get("title_zh") or meta.get("title_en") or f"文献 {doc_id}"
    title_en = meta.get("title_en") or ""
    authors_year = meta.get("authors_year") or ""
    group = meta.get("group") or ""
    pages = meta.get("pages") or ""
    source_pdf = meta.get("source_pdf") or ""

    refs_html = ""
    if refs_note and refs_note.strip() and refs_note.strip() not in body_html:
        refs_html = f'<aside class="refs-note"><strong>参考文献说明：</strong>{html_lib.escape(refs_note.strip())}</aside>'

    source_name = Path(source_pdf).name if source_pdf else ""
    pages_badge = f'<span class="meta-pill">共 {html_lib.escape(str(pages))} 页</span>' if pages else ""
    source_badge = f'<span class="meta-pill">原文件：{html_lib.escape(source_name)}</span>' if source_name else ""

    return f"""<!DOCTYPE html>
<html lang="zh-CN" data-theme="light">
<head>
  <meta charset="utf-8">
  <meta name="viewport" content="width=device-width, initial-scale=1">
  <title>{html_lib.escape(doc_id)} · {html_lib.escape(title_zh)}</title>
  <link rel="stylesheet" href="assets/reader.css">
  <link rel="stylesheet" href="https://cdn.jsdelivr.net/npm/katex@0.16.11/dist/katex.min.css"
        onerror="this.onerror=null;this.href='https://cdnjs.cloudflare.com/ajax/libs/KaTeX/0.16.11/katex.min.css';">
</head>
<body>
  <div class="progress-bar" aria-hidden="true"><div class="progress-bar-fill" id="progress-fill"></div></div>

  <header class="topbar">
    <div class="topbar-left">
      <button type="button" class="icon-btn" id="sidebar-toggle" title="折叠/展开目录">☰ 目录</button>
      <a class="back-btn" href="index.html">← 总索引</a>
      <span class="doc-badge">{html_lib.escape(group)} · {html_lib.escape(doc_id)}</span>
      <span class="topbar-title" title="{html_lib.escape(title_zh)}">{html_lib.escape(title_zh)}</span>
    </div>
    <div class="topbar-controls">
      <div class="search-box" role="search">
        <input type="search" id="page-search" placeholder="页内搜索..." aria-label="页内搜索">
        <span class="search-count" id="search-count">0/0</span>
        <button type="button" class="search-nav-btn" id="search-prev" title="上一个">▲</button>
        <button type="button" class="search-nav-btn" id="search-next" title="下一个">▼</button>
      </div>
      <div class="ctrl-group" aria-label="字号">
        <button type="button" class="ctrl-btn" data-font-val="15px">小</button>
        <button type="button" class="ctrl-btn" data-font-val="16.5px">中</button>
        <button type="button" class="ctrl-btn" data-font-val="18.5px">大</button>
      </div>
      <div class="ctrl-group" aria-label="行距">
        <button type="button" class="ctrl-btn" data-lh-val="1.6">紧</button>
        <button type="button" class="ctrl-btn" data-lh-val="1.8">适</button>
        <button type="button" class="ctrl-btn" data-lh-val="2.05">松</button>
      </div>
      <div class="ctrl-group" aria-label="主题">
        <button type="button" class="ctrl-btn" data-theme-val="light">亮</button>
        <button type="button" class="ctrl-btn" data-theme-val="warm">暖</button>
        <button type="button" class="ctrl-btn" data-theme-val="dark">暗</button>
      </div>
    </div>
  </header>

  <div class="layout">
    <aside class="sidebar" id="sidebar" aria-label="文档目录">
      <div class="sidebar-header"><span>章节目录</span></div>
      <nav id="toc-tree"></nav>
    </aside>

    <main class="main-wrap">
      <article class="doc-card">
        <header class="doc-header">
          <div class="doc-meta-tags">
            <span class="meta-pill">{html_lib.escape(group)}</span>
            <span class="meta-pill">编号 {html_lib.escape(doc_id)}</span>
            {pages_badge}
            {source_badge}
          </div>
          <h1 class="doc-title-zh">{html_lib.escape(title_zh)}</h1>
          <p class="doc-title-en">{html_lib.escape(title_en)}</p>
          <p class="doc-authors">{html_lib.escape(authors_year)}</p>
        </header>

        <div class="prose" id="doc-content">
{body_html}
{refs_html}
        </div>
      </article>
    </main>
  </div>

  <div class="lightbox" id="lightbox" aria-hidden="true">
    <button type="button" class="lightbox-close" id="lightbox-close" aria-label="关闭大图">×</button>
    <img id="lightbox-img" src="" alt="">
  </div>

  <script src="assets/reader.js"></script>
  <script>
    (function () {{
      function loadScript(src, fallback, onload) {{
        var s = document.createElement("script");
        s.src = src;
        s.onload = onload;
        s.onerror = function () {{
          if (!fallback) return;
          var f = document.createElement("script");
          f.src = fallback;
          f.onload = onload;
          document.head.appendChild(f);
        }};
        document.head.appendChild(s);
      }}
      function renderMath() {{
        var el = document.getElementById("doc-content");
        if (el && typeof renderMathInElement === "function") {{
          renderMathInElement(el, {{
            delimiters: [
              {{ left: "$$", right: "$$", display: true }},
              {{ left: "\\\\[", right: "\\\\]", display: true }},
              {{ left: "$", right: "$", display: false }},
              {{ left: "\\\\(", right: "\\\\)", display: false }}
            ],
            throwOnError: false
          }});
        }}
      }}
      loadScript(
        "https://cdn.jsdelivr.net/npm/katex@0.16.11/dist/katex.min.js",
        "https://cdnjs.cloudflare.com/ajax/libs/KaTeX/0.16.11/katex.min.js",
        function () {{
          loadScript(
            "https://cdn.jsdelivr.net/npm/katex@0.16.11/dist/contrib/auto-render.min.js",
            "https://cdnjs.cloudflare.com/ajax/libs/KaTeX/0.16.11/contrib/auto-render.min.js",
            renderMath
          );
        }}
      );
    }})();
  </script>
</body>
</html>
"""


def build_single_doc(
    doc_id: str,
    manifest_by_id: dict[str, dict[str, Any]],
    src_dir_override: Path | None = None,
    out_html_override: Path | None = None,
) -> Path:
    src_dir = src_dir_override or (TRANSLATIONS_SRC_ROOT / doc_id)
    meta_path = src_dir / "meta.json"
    if not meta_path.is_file():
        raise FileNotFoundError(f"meta.json not found: {meta_path}")

    meta_raw = json.loads(meta_path.read_text(encoding="utf-8"))
    base_meta = manifest_by_id.get(doc_id, {})
    merged_meta = {**base_meta, **meta_raw}
    merged_meta.setdefault("doc_id", doc_id)

    # Resolve ordered zh_*.md chunk list
    chunk_entries = merged_meta.get("chunks")
    chunk_files: list[Path] = []
    if isinstance(chunk_entries, list) and chunk_entries:
        for entry in chunk_entries:
            fname = entry if isinstance(entry, str) else (entry.get("filename") or entry.get("file") or "")
            if fname:
                p = src_dir / fname
                if p.is_file():
                    chunk_files.append(p)
    if not chunk_files:
        chunk_files = sorted(src_dir.glob("zh_*.md"), key=natural_chunk_sort_key)
    if not chunk_files:
        raise FileNotFoundError(f"No zh_*.md chunks found in {src_dir}")

    md_combined = "\n\n".join(p.read_text(encoding="utf-8", errors="replace").strip() for p in chunk_files)
    body_html = render_markdown_to_html(md_combined, doc_id, src_dir)

    if doc_id == "01" or merged_meta.get("layout") == "slides":
        body_html = format_slides_layout(
            body_html,
            doc_id=doc_id,
            source_pdf=str(merged_meta.get("source_pdf", "")),
            total_pages=int(merged_meta.get("pages") or 33),
        )

    refs_note = str(merged_meta.get("refs_note") or "")
    if not refs_note:
        extract_meta_path = MINERU_MD_ROOT / doc_id / "chunks" / "meta_extract.json"
        if extract_meta_path.is_file():
            em = json.loads(extract_meta_path.read_text(encoding="utf-8"))
            if em.get("references_count"):
                refs_note = f"原文参考文献共约 {em['references_count']} 条，按精读译文规范略去逐条翻译，请参阅原 PDF 文献列表。"

    out_html_path = out_html_override or (OUTPUT_ROOT / merged_meta["output_html"])
    out_html_path.parent.mkdir(parents=True, exist_ok=True)
    full_html = render_doc_page(doc_id, merged_meta, body_html, refs_note)
    out_html_path.write_text(full_html, encoding="utf-8")
    print(f"[built] {doc_id} -> {out_html_path} ({len(chunk_files)} chunks)")
    return out_html_path


def build_index_page(manifest: list[dict[str, Any]]) -> Path:
    OUTPUT_ROOT.mkdir(parents=True, exist_ok=True)
    zh_papers = load_zh_manifest()
    synced_count = sync_chinese_papers(zh_papers)
    if synced_count:
        print(f"[sync] Copied {synced_count} Chinese PDF file(s) to {ZH_PAPERS_OUT_ROOT}")

    en_pages = sum(int(item.get("pages", 0)) for item in manifest)
    zh_pages = sum(int(item.get("pages", 0)) + int(item.get("appendix_pages", 0)) for item in zh_papers)
    total_pages = en_pages + zh_pages
    total_docs = len(manifest) + len(zh_papers)
    ready_count = 0

    grouped: dict[str, list[dict[str, Any]]] = {g: [] for g in GROUP_ORDER}
    for item in manifest:
        doc_id = item["doc_id"]
        out_html = OUTPUT_ROOT / item["output_html"]
        src_meta_path = TRANSLATIONS_SRC_ROOT / doc_id / "meta.json"
        title_zh = ""
        if src_meta_path.is_file():
            try:
                m = json.loads(src_meta_path.read_text(encoding="utf-8"))
                title_zh = m.get("title_zh") or ""
            except Exception:
                title_zh = ""

        has_html = out_html.is_file()
        has_src = (TRANSLATIONS_SRC_ROOT / doc_id).is_dir() and any((TRANSLATIONS_SRC_ROOT / doc_id).glob("zh_*.md"))
        if has_html:
            ready_count += 1
            status_label = "已生成 · 可阅读"
            status_cls = "status-ready"
        elif has_src:
            status_label = "译稿编译中"
            status_cls = "status-wip"
        else:
            status_label = "翻译中 · 待生成"
            status_cls = "status-pending"

        enriched = {
            **item,
            "title_zh": title_zh or item["title_en"],
            "has_html": has_html,
            "status_label": status_label,
            "status_cls": status_cls,
        }
        grouped.setdefault(item["group"], []).append(enriched)

    sections_html: list[str] = []
    nav_pills: list[str] = []
    for g in GROUP_ORDER:
        items = grouped.get(g, [])
        if not items:
            continue
        nav_pills.append(
            f'<a class="idx-nav-pill" href="#group-{html_lib.escape(g)}">{html_lib.escape(g)} <span>({len(items)})</span></a>'
        )
        rows_html: list[str] = []
        for it in items:
            link_html = (
                f'<a class="idx-read-btn" href="{html_lib.escape(it["output_html"])}">阅读中文译文 →</a>'
                if it["has_html"]
                else f'<span class="idx-wait-btn">尚未生成 HTML</span>'
            )
            title_main = (
                f'<a class="idx-title-link" href="{html_lib.escape(it["output_html"])}">{html_lib.escape(it["title_zh"])}</a>'
                if it["has_html"]
                else html_lib.escape(it["title_zh"])
            )
            search_blob = " ".join(
                [
                    str(it["doc_id"]),
                    str(it["group"]),
                    str(it["title_zh"]),
                    str(it["title_en"]),
                    str(it["authors_year"]),
                ]
            ).lower()
            rows_html.append(
                f'<article class="idx-card" data-search="{html_lib.escape(search_blob)}">\n'
                f'  <div class="idx-card-top">\n'
                f'    <span class="doc-badge">{html_lib.escape(it["doc_id"])}</span>\n'
                f'    <span class="meta-pill">{html_lib.escape(str(it["pages"]))} 页</span>\n'
                f'    <span class="status-pill {it["status_cls"]}">{html_lib.escape(it["status_label"])}</span>\n'
                f'  </div>\n'
                f'  <h3 class="idx-title-zh">{title_main}</h3>\n'
                f'  <p class="idx-title-en">{html_lib.escape(it["title_en"])}</p>\n'
                f'  <div class="idx-card-foot">\n'
                f'    <span class="idx-authors">{html_lib.escape(it["authors_year"])}</span>\n'
                f'    {link_html}\n'
                f'  </div>\n'
                f'</article>'
            )

        sections_html.append(
            f'<section class="idx-group" id="group-{html_lib.escape(g)}">\n'
            f'  <div class="idx-group-head">\n'
            f'    <h2>{html_lib.escape(g)} <small>（{len(items)} 篇）</small></h2>\n'
            f'    <p>{html_lib.escape(GROUP_DESCRIPTIONS.get(g, ""))}</p>\n'
            f'  </div>\n'
            f'  <div class="idx-grid">\n' + "\n".join(rows_html) + "\n  </div>\n"
            f'</section>'
        )

    zh_ready_count = 0
    zh_cards_html: list[str] = []
    if zh_papers:
        zh_group_name = "中文原版拓展文献"
        nav_pills.append(
            f'<a class="idx-nav-pill idx-nav-pill-zh" href="#group-{html_lib.escape(zh_group_name)}">{html_lib.escape(zh_group_name)} <span>({len(zh_papers)})</span></a>'
        )
        for zp in zh_papers:
            rel_pdf = zp.get("target_pdf", "")
            pdf_file = OUTPUT_ROOT / rel_pdf if rel_pdf else None
            has_pdf = bool(pdf_file and pdf_file.is_file() and pdf_file.stat().st_size > 0)

            app_rel = zp.get("appendix_target_pdf", "")
            app_file = OUTPUT_ROOT / app_rel if app_rel else None
            has_app = bool(app_file and app_file.is_file() and app_file.stat().st_size > 0)

            if has_pdf and (not app_rel or has_app):
                zh_ready_count += 1
                z_status_label = "中文原版 · 可直读"
                z_status_cls = "status-ready"
            else:
                z_status_label = "待同步"
                z_status_cls = "status-pending"

            pages_str = (
                f'{zp["pages"]} 页 + {zp["appendix_pages"]} 页附录'
                if zp.get("appendix_pages")
                else f'{zp.get("pages", "")} 页'
            )
            title_node = (
                f'<a class="idx-title-link" href="{html_lib.escape(rel_pdf)}" target="_blank" rel="noopener">{html_lib.escape(zp["title_zh"])}</a>'
                if has_pdf
                else html_lib.escape(zp["title_zh"])
            )
            actions: list[str] = []
            if has_pdf:
                actions.append(
                    f'<a class="idx-read-btn" href="{html_lib.escape(rel_pdf)}" target="_blank" rel="noopener">打开中文原版 PDF →</a>'
                )
            else:
                actions.append('<span class="idx-wait-btn">PDF 待同步</span>')
            if has_app:
                actions.append(
                    f'<a class="idx-read-btn idx-appendix-btn" href="{html_lib.escape(app_rel)}" target="_blank" rel="noopener">查看公式附录 PDF →</a>'
                )

            search_blob = " ".join(
                [
                    str(zp.get("doc_id", "")),
                    zh_group_name,
                    str(zp.get("tag", "")),
                    str(zp.get("venue", "")),
                    str(zp.get("title_zh", "")),
                    str(zp.get("authors", "")),
                ]
            ).lower()

            zh_cards_html.append(
                f'<article class="idx-card idx-card-zh" data-search="{html_lib.escape(search_blob)}">\n'
                f'  <div class="idx-card-top">\n'
                f'    <span class="doc-badge">{html_lib.escape(zp["doc_id"])}</span>\n'
                f'    <span class="meta-pill tag-pill">{html_lib.escape(zp.get("tag", ""))}</span>\n'
                f'    <span class="meta-pill">{html_lib.escape(pages_str)}</span>\n'
                f'    <span class="status-pill {z_status_cls}">{html_lib.escape(z_status_label)}</span>\n'
                f'  </div>\n'
                f'  <h3 class="idx-title-zh">{title_node}</h3>\n'
                f'  <p class="idx-title-en">{html_lib.escape(zp.get("venue", ""))}</p>\n'
                f'  <div class="idx-card-foot">\n'
                f'    <span class="idx-authors">{html_lib.escape(zp.get("authors", ""))}</span>\n'
                f'    <div class="idx-actions">{"".join(actions)}</div>\n'
                f'  </div>\n'
                f'</article>'
            )

        sections_html.append(
            f'<section class="idx-group" id="group-{html_lib.escape(zh_group_name)}">\n'
            f'  <div class="idx-group-head">\n'
            f'    <h2>{html_lib.escape(zh_group_name)} <small>（{len(zh_papers)} 篇 · 共 {zh_pages} 页）</small></h2>\n'
            f'    <p>国内学者围绕数据跨境流动、多国福利协调、供应链转移、数字贸易规则与制度型开放的中文原版拓展文献（点击直接打开本地 PDF 阅读）。</p>\n'
            f'  </div>\n'
            f'  <div class="idx-grid">\n' + "\n".join(zh_cards_html) + "\n  </div>\n"
            f'</section>'
        )

    index_html = f"""<!DOCTYPE html>
<html lang="zh-CN" data-theme="light">
<head>
  <meta charset="utf-8">
  <meta name="viewport" content="width=device-width, initial-scale=1">
  <title>跨境数据流动精读文献 · 全文中文译文与拓展文献总索引</title>
  <link rel="stylesheet" href="assets/reader.css">
  <style>
    .idx-main {{ max-width: 1120px; margin: 0 auto; padding: 28px 20px 64px; }}
    .idx-hero {{
      background: var(--surface); border: 1px solid var(--border); border-radius: 14px;
      padding: 28px 32px; box-shadow: var(--shadow); margin-bottom: 22px;
    }}
    .idx-hero h1 {{ margin: 0 0 10px; font-size: 1.8rem; }}
    .idx-hero p {{ margin: 0 0 16px; color: var(--text-muted); }}
    .idx-stats {{ display: flex; flex-wrap: wrap; gap: 10px; }}
    .idx-toolbar {{
      position: sticky; top: calc(var(--topbar-height) + 8px); z-index: 90;
      background: var(--surface); border: 1px solid var(--border); border-radius: 12px;
      padding: 12px 16px; box-shadow: var(--shadow); margin-bottom: 24px;
      display: flex; flex-wrap: wrap; align-items: center; justify-content: space-between; gap: 12px;
    }}
    .idx-nav-pills {{ display: flex; flex-wrap: wrap; gap: 8px; align-items: center; }}
    .idx-nav-pill {{
      display: inline-flex; align-items: center; gap: 4px;
      padding: 5px 11px; border-radius: 999px; font-size: 13px; font-weight: 500;
      background: var(--surface-alt); border: 1px solid var(--border); color: var(--text);
      text-decoration: none; transition: border-color 0.15s, color 0.15s, background 0.15s;
    }}
    .idx-nav-pill span {{ color: var(--text-muted); font-size: 12px; }}
    .idx-nav-pill:hover {{ border-color: var(--accent); color: var(--accent); }}
    .idx-filter-wrap {{ display: flex; align-items: center; gap: 8px; flex: 1 1 260px; max-width: 360px; margin-left: auto; }}
    .idx-filter-input {{
      width: 100%; padding: 7px 12px; border-radius: 8px;
      border: 1px solid var(--border); background: var(--surface-alt); color: var(--text);
      font-size: 13.5px; outline: none;
    }}
    .idx-filter-input:focus {{ border-color: var(--accent); background: var(--surface); }}
    .idx-filter-count {{ font-size: 12px; color: var(--text-muted); white-space: nowrap; }}
    .idx-empty {{
      display: none; text-align: center; padding: 36px 20px; margin-top: 20px;
      background: var(--surface); border: 1px dashed var(--border); border-radius: 12px;
      color: var(--text-muted);
    }}
    .idx-group {{ margin-top: 30px; scroll-margin-top: calc(var(--topbar-height) + 84px); }}
    .idx-group-head h2 {{ margin: 0 0 4px; font-size: 1.32rem; }}
    .idx-group-head h2 small {{ font-weight: 400; color: var(--text-muted); font-size: 0.9rem; }}
    .idx-group-head p {{ margin: 0 0 14px; color: var(--text-muted); font-size: 0.94rem; }}
    .idx-grid {{ display: grid; grid-template-columns: repeat(auto-fill, minmax(330px, 1fr)); gap: 16px; }}
    .idx-card {{
      background: var(--surface); border: 1px solid var(--border); border-radius: 10px;
      padding: 18px 20px; display: flex; flex-direction: column; gap: 8px; box-shadow: var(--shadow);
    }}
    .idx-card-top {{ display: flex; align-items: center; gap: 8px; flex-wrap: wrap; }}
    .tag-pill {{ background: var(--accent-soft); color: var(--accent); border-color: transparent; font-weight: 500; }}
    .status-pill {{ font-size: 12px; padding: 2px 9px; border-radius: 999px; margin-left: auto; font-weight: 600; }}
    .status-ready {{ background: rgba(22, 163, 74, 0.14); color: #15803d; }}
    .status-wip {{ background: rgba(217, 119, 6, 0.14); color: #b45309; }}
    .status-pending {{ background: var(--surface-alt); color: var(--text-muted); }}
    .idx-title-zh {{ margin: 4px 0 0; font-size: 1.06rem; line-height: 1.4; }}
    .idx-title-link {{ color: var(--text); text-decoration: none; }}
    .idx-title-link:hover {{ color: var(--accent); }}
    .idx-title-en {{ margin: 0; font-size: 0.88rem; color: var(--text-muted); }}
    .idx-card-foot {{
      margin-top: auto; padding-top: 10px; border-top: 1px dashed var(--border);
      display: flex; align-items: center; justify-content: space-between; gap: 10px; flex-wrap: wrap;
    }}
    .idx-authors {{ font-size: 0.82rem; color: var(--text-muted); }}
    .idx-actions {{ display: flex; flex-wrap: wrap; gap: 10px; align-items: center; margin-left: auto; }}
    .idx-read-btn {{
      font-size: 13px; font-weight: 600; color: var(--accent); text-decoration: none; white-space: nowrap;
    }}
    .idx-read-btn:hover {{ text-decoration: underline; }}
    .idx-appendix-btn {{ font-size: 12.5px; opacity: 0.92; }}
    .idx-wait-btn {{ font-size: 12px; color: var(--text-muted); white-space: nowrap; }}
  </style>
</head>
<body>
  <header class="topbar">
    <div class="topbar-left">
      <span class="doc-badge">云鹰读书会 · 精读译文库</span>
      <span class="topbar-title">跨境数据流动 {len(manifest)} 份英文全译与 {len(zh_papers)} 份中文原版拓展文献总库</span>
    </div>
    <div class="topbar-controls">
      <div class="ctrl-group" aria-label="主题">
        <button type="button" class="ctrl-btn" data-theme-val="light">亮</button>
        <button type="button" class="ctrl-btn" data-theme-val="warm">暖</button>
        <button type="button" class="ctrl-btn" data-theme-val="dark">暗</button>
      </div>
    </div>
  </header>

  <main class="idx-main">
    <section class="idx-hero">
      <h1>跨境数据流动文献精读中文译文总索引</h1>
      <p>逐段完整直译 {len(manifest)} 份核心与前沿英文文献（含正文、定理证明、实证表格、图注与数学附录），内置 KaTeX 公式渲染、多级目录导航、主题切换与页内搜索；并收录 {len(zh_papers)} 份中文原版拓展文献 PDF 供对照直读。</p>
      <div class="idx-stats">
        <span class="meta-pill">文献总数：{total_docs} 份</span>
        <span class="meta-pill">总页数：{total_pages} 页</span>
        <span class="meta-pill">英文全译 HTML：{ready_count} / {len(manifest)} 份</span>
        <span class="meta-pill">中文原版 PDF：{zh_ready_count} / {len(zh_papers)} 份</span>
      </div>
    </section>

    <nav class="idx-toolbar" aria-label="分组导航与文献检索">
      <div class="idx-nav-pills">
        {"".join(nav_pills)}
      </div>
      <div class="idx-filter-wrap">
        <input type="search" class="idx-filter-input" id="idx-filter" placeholder="按编号、作者、标题、标签实时过滤..." aria-label="实时关键字过滤">
        <span class="idx-filter-count" id="idx-filter-count">{total_docs}/{total_docs}</span>
      </div>
    </nav>

{chr(10).join(sections_html)}
    <div class="idx-empty" id="idx-empty">未找到匹配当前关键字的文献，请清空或更换关键词。</div>
  </main>
  <script src="assets/reader.js"></script>
  <script>
    (function () {{
      var input = document.getElementById("idx-filter");
      var countEl = document.getElementById("idx-filter-count");
      var emptyEl = document.getElementById("idx-empty");
      var cards = Array.prototype.slice.call(document.querySelectorAll(".idx-card"));
      var groups = Array.prototype.slice.call(document.querySelectorAll(".idx-group"));
      var total = cards.length;
      if (!input) return;

      function applyFilter() {{
        var q = (input.value || "").trim().toLowerCase();
        var terms = q ? q.split(/\\s+/) : [];
        var visible = 0;

        cards.forEach(function (card) {{
          var hay = (card.getAttribute("data-search") || card.textContent || "").toLowerCase();
          var matched = terms.every(function (t) {{ return hay.indexOf(t) !== -1; }});
          card.style.display = matched ? "" : "none";
          if (matched) visible += 1;
        }});

        groups.forEach(function (grp) {{
          var anyShown = Array.prototype.some.call(
            grp.querySelectorAll(".idx-card"),
            function (c) {{ return c.style.display !== "none"; }}
          );
          grp.style.display = anyShown ? "" : "none";
        }});

        if (countEl) countEl.textContent = visible + "/" + total;
        if (emptyEl) emptyEl.style.display = visible === 0 ? "block" : "none";
      }}

      input.addEventListener("input", applyFilter);
      input.addEventListener("keydown", function (e) {{
        if (e.key === "Escape") {{
          input.value = "";
          applyFilter();
        }}
      }});
    }})();
  </script>
</body>
</html>
"""
    index_path = OUTPUT_ROOT / "index.html"
    index_path.write_text(index_html, encoding="utf-8")
    print(
        f"[index] Built {index_path} "
        f"(en_html={ready_count}/{len(manifest)}, zh_pdf={zh_ready_count}/{len(zh_papers)}, total={total_docs}, pages={total_pages})"
    )
    return index_path


def main() -> int:
    parser = argparse.ArgumentParser(description="Build Chinese translation HTML files and index.html.")
    parser.add_argument("doc_id", nargs="?", help="Document ID to build (e.g., 00, 01, A1..C4)")
    parser.add_argument("--all", action="store_true", help="Build all documents present in build/translations_src/")
    parser.add_argument("--build-index", action="store_true", help="Generate/refresh index.html")
    parser.add_argument("--src-dir", help="Override source directory (for isolated smoke testing)")
    parser.add_argument("--out-html", help="Override output HTML path (for isolated smoke testing)")
    args = parser.parse_args()

    manifest = load_manifest()
    manifest_by_id = {item["doc_id"]: item for item in manifest}

    if args.all:
        for item in manifest:
            did = item["doc_id"]
            if (TRANSLATIONS_SRC_ROOT / did / "meta.json").is_file():
                build_single_doc(did, manifest_by_id)
    elif args.doc_id:
        build_single_doc(
            args.doc_id,
            manifest_by_id,
            src_dir_override=Path(args.src_dir) if args.src_dir else None,
            out_html_override=Path(args.out_html) if args.out_html else None,
        )

    if args.build_index:
        build_index_page(manifest)

    if not (args.all or args.doc_id or args.build_index):
        parser.print_help()
        return 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
