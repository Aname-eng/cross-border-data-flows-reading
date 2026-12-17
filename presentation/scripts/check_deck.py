"""Acceptance checks for both Quarto explorable decks (main + extensions),
their static 16:9 PDFs, and their standalone HTML speaker-notes manuals."""
from __future__ import annotations

import json
import re
import shutil
import subprocess
from pathlib import Path

from bs4 import BeautifulSoup
from pypdf import PdfReader

ROOT = Path(__file__).resolve().parents[2]
PRESENTATION = ROOT / "presentation"
SLIDES_DIR = ROOT / "docs" / "slides"
CHECK_JSON = ROOT / "research" / "finite-optimum-check.json"

# Deck 1: Main CCWZ presentation
HTML = SLIDES_DIR / "index.html"
HANDOUT = SLIDES_DIR / "演讲稿与改错详解.html"
PDF = ROOT / "deliverables" / "CCWZ-explorable-deck.pdf"

EXPECTED_MAIN_COUNT = 38
EXPECTED_APPENDIX_COUNT = 5
EXPECTED_TOTAL_SLIDES = EXPECTED_MAIN_COUNT + EXPECTED_APPENDIX_COUNT

EXPECTED_SLIDE_IDS = [
    "cover",
    "toc",
    "intro-motivation",
    "intro-findings",
    "sec-02",
    "three-objects",
    "model-stage",
    "household-foc",
    "ces-layers",
    "firm-euler",
    "intermediary",
    "regimes",
    "sec-03",
    "calibration",
    "welfare-curves",
    "headline-result",
    "asymmetric-mismatch",
    "policy-games",
    "sec-04",
    "irf-productivity",
    "irf-privacy-cost",
    "irf-asymmetric",
    "irf-depreciation",
    "sec-05",
    "flaw1-exponent",
    "theta-explorer-slide",
    "flaw1-profit-coasting",
    "flaw2-ces-markup",
    "flaw3-4-wedges-risk",
    "sec-06",
    "fix1-bounded",
    "fix1-alternatives",
    "fix2-3-ces-wedges",
    "fix4-minor-roadmap",
    "lit-predecessors",
    "lit-followups",
    "future-extensions",
    "closing",
    "a1-notation",
    "a2-table2",
    "a3-proof",
    "a4-empirical",
    "a5-references",
]

# Deck 2: Corrections, extensions & frontier paradigms presentation
EXT_HTML = SLIDES_DIR / "extensions.html"
EXT_HANDOUT = SLIDES_DIR / "扩展与改错演讲稿.html"
EXT_PDF = ROOT / "deliverables" / "CCWZ-extensions-corrections-deck.pdf"

EXPECTED_EXT_MAIN_COUNT = 29
EXPECTED_EXT_APPENDIX_COUNT = 3
EXPECTED_EXT_TOTAL_SLIDES = EXPECTED_EXT_MAIN_COUNT + EXPECTED_EXT_APPENDIX_COUNT

EXPECTED_EXT_SLIDE_IDS = [
    "ext-cover",
    "ext-toc",
    "ext-sec-01",
    "ext-flaw1-recap",
    "ext-flaw234-recap",
    "ext-sec-02",
    "ext-fix1-bounded",
    "ext-fix1-crs-contract",
    "ext-fix2-3-equations",
    "ext-fix4-local-recompute",
    "ext-sec-03",
    "ext-lit-chinese-ge",
    "ext-lit-io-geo",
    "ext-lit-micro-id",
    "ext-lit-gap",
    "ext-sec-04",
    "ext-paradigm-map",
    "ext-paradigm-info-compute",
    "ext-paradigm-growth-platform",
    "ext-paradigm-governance",
    "ext-sec-05",
    "ext-routes-overview",
    "ext-routeA-setup",
    "ext-routeA-solution",
    "ext-routeB-derivation",
    "ext-routeC-setup",
    "ext-routeC-euler",
    "ext-roadmap",
    "ext-closing",
    "ext-a1-paradigm-table",
    "ext-a2-check-summary",
    "ext-a3-references",
]

FORBIDDEN_PATTERNS = [
    (r"Lean\s*4", "residual Lean 4 slide or mention"),
    (r"open_profit_unbounded", "residual Lean theorem mention"),
    (r"25\s*份\s*PDF", "residual 25-PDF corpus audit mention"),
    (r"1012\s*页", "residual 1012-page corpus audit mention"),
    (r"聚焦全文", "residual focused full-text audit label"),
    (r"本项目未独立复现", "defensive disclaimer phrase"),
    (r"不能说明什么，也不能说明什么", "defensive disclaimer phrase"),
    (r"不宣称", "defensive disclaimer phrase"),
    (r"不是[^。\n]{0,28}而是", "filler '不是...而是...' turn"),
    (r"极其|非常|彻底|致命|巨额", "exaggerated modifier"),
    (r"上一版本|本地文件", "engineering-style context wording"),
    (r"四大原因|五大关键", "formulaic listicle phrasing"),
]


def require(condition: bool, message: str) -> None:
    if not condition:
        raise AssertionError(message)


def normalize_math_text(text: str) -> str:
    return text.replace("−", "-").replace("–", "-").replace("\\%", "%")


def check_no_forbidden(text: str, label: str) -> None:
    for pat, desc in FORBIDDEN_PATTERNS:
        match = re.search(pat, text)
        require(
            match is None,
            f"forbidden pattern ({desc}) found in {label}: {match.group(0) if match else ''}",
        )


def check_menu_js(files_dir_name: str) -> None:
    node_bin = shutil.which("node")
    menu_js = SLIDES_DIR / files_dir_name / "libs" / "revealjs" / "plugin" / "reveal-menu" / "menu.js"
    if node_bin and menu_js.exists():
        js_check = subprocess.run([node_bin, "--check", str(menu_js)], capture_output=True, text=True)
        require(js_check.returncode == 0, f"corrupted published {menu_js}: {js_check.stderr.strip()}")


def check_pdf_file(pdf_path: Path, expected_pages: int, label: str) -> None:
    require(pdf_path.exists(), f"missing static deck PDF ({label}): {pdf_path}")
    reader = PdfReader(pdf_path)
    require(
        len(reader.pages) == expected_pages,
        f"{label}: expected {expected_pages} PDF pages, found {len(reader.pages)}",
    )
    page = reader.pages[0]
    width = float(page.mediabox.width)
    height = float(page.mediabox.height)
    require(
        abs(width / height - 16 / 9) < 0.02,
        f"{label}: PDF is not 16:9: {width} x {height}",
    )
    pdf_text = "\n".join((p.extract_text() or "") for p in reader.pages)
    for error in ["Misplaced", "Undefined control sequence", "MathJax error", "\\begin{", "\\end{"]:
        require(
            error.lower() not in pdf_text.lower(),
            f"{label}: PDF contains a math-rendering error: {error}",
        )


def check_handout_common(
    handout_path: Path,
    expected_ids: list[str],
    appendix_selector: str,
    expected_appendix_count: int,
    expected_appendix_range: str,
    required_phrases: list[str],
    label: str,
) -> None:
    require(handout_path.exists(), f"missing standalone HTML handout ({label}): {handout_path}")
    raw = handout_path.read_text(encoding="utf-8")
    soup = BeautifulSoup(raw, "html.parser")
    text = normalize_math_text(soup.get_text(" ", strip=True))

    require("mathjax" in raw.lower(), f"{label}: handout must load MathJax")
    for sid in expected_ids:
        require(soup.select_one(f"#slide-{sid}") is not None, f"{label}: missing #slide-{sid}")

    app_block = soup.select_one(appendix_selector)
    require(
        app_block is not None and len(app_block.select("article.slide-card")) == expected_appendix_count,
        f"{label}: appendix group must contain {expected_appendix_count} slides",
    )
    require(
        expected_appendix_range in raw,
        f"{label}: sidebar appendix page range must include {expected_appendix_range}",
    )

    ids = {el.get("id") for el in soup.find_all(id=True)}
    for link in soup.select('a[href^="#"]'):
        target = link.get("href", "")[1:]
        if target:
            require(target in ids, f"{label}: broken internal anchor #{target}")

    for math_match in re.finditer(r"\$\$[\s\S]*?\$\$|(?<!\$)\$(?!\$)[^\n$]+?(?<!\$)\$(?!\$)", raw):
        span = math_match.group(0)
        require(
            re.search(r"(?<!\\)%", span) is None,
            f"{label}: unescaped % inside TeX math: {span[:80]}",
        )
        require(
            re.search(r"<[A-Za-z/!]", span) is None,
            f"{label}: unescaped '<' tag-like sequence inside TeX math: {span[:80]}",
        )

    # Guard against raw Markdown *italic* leaking outside math mode in visible text
    no_math_text = re.sub(r"\$\$[\s\S]*?\$\$|(?<!\$)\$(?!\$)[^\n$]+?(?<!\$)\$(?!\$)", " ", text)
    raw_italic = re.search(r"\*[A-Za-z][A-Za-z0-9\s\-]{1,24}\*", no_math_text)
    require(
        raw_italic is None,
        f"{label}: raw Markdown asterisk emphasis leaked in HTML: {raw_italic.group(0) if raw_italic else ''}",
    )

    for local_path in ("scripts/check_finite_optimum.py", "research/finite-optimum-check.json"):
        require(local_path not in text, f"{label}: engineering path exposed in handout: {local_path}")

    for phrase in required_phrases:
        require(phrase in text, f"{label}: missing acceptance-critical content: {phrase}")

    check_no_forbidden(text, label)


# ---------------------------------------------------------------------------
# 1. Math verification JSON passes
# ---------------------------------------------------------------------------
require(CHECK_JSON.exists(), f"missing verification JSON: {CHECK_JSON}")
check_data = json.loads(CHECK_JSON.read_text(encoding="utf-8"))
require(
    all(check_data["checks"].values()),
    f"finite-optimum-check.json has failing checks: {check_data['checks']}",
)

# ---------------------------------------------------------------------------
# 2. Deck 1: Main CCWZ presentation (43 slides)
# ---------------------------------------------------------------------------
require(HTML.exists(), f"missing rendered deck: {HTML}")
html_text = HTML.read_text(encoding="utf-8")
soup = BeautifulSoup(html_text, "html.parser")
slides = soup.select(".reveal .slides > section")
slide_ids = [slide.get("id") for slide in slides]
unique_ids = set(slide_ids)

require(len(slides) == EXPECTED_TOTAL_SLIDES, f"main deck: expected {EXPECTED_TOTAL_SLIDES} slides, found {len(slides)}")
require(len(unique_ids) == EXPECTED_TOTAL_SLIDES and None not in unique_ids, "main deck: every slide must have a unique id")
require(slide_ids == EXPECTED_SLIDE_IDS, f"main deck: slide IDs/order mismatch: got {slide_ids}")
require(
    sum(bool(slide.select_one("aside.notes") and slide.select_one("aside.notes").get_text(strip=True)) for slide in slides)
    == EXPECTED_TOTAL_SLIDES,
    f"main deck: every slide ({EXPECTED_TOTAL_SLIDES}) must have non-empty speaker notes",
)
require(
    sum(bool(slide.select_one(".slide-source")) for slide in slides[1:]) == EXPECTED_TOTAL_SLIDES - 1,
    f"main deck: every non-cover slide ({EXPECTED_TOTAL_SLIDES - 1}) must have a visible source line",
)
require(
    len(soup.select("section.appendix")) == EXPECTED_APPENDIX_COUNT,
    f"main deck: expected {EXPECTED_APPENDIX_COUNT} appendix slides, found {len(soup.select('section.appendix'))}",
)
require("<pre><code>&lt;" not in html_text, "main deck: raw HTML rendered as code block")
require("::: {" not in soup.get_text(" ", strip=True), "main deck: unrendered Quarto fence found")

stage = soup.select_one("#model-stage")
require(stage is not None, "main deck: missing #model-stage")
require(len(stage.select("[data-stage-show]")) == 4, "main deck: model slide must expose 4 stage controls")
require(
    {node.get("data-stage-min") for node in stage.select("[data-stage-min]")} == {"1", "2", "3", "4"},
    "main deck: model stage groups 1..4 incomplete",
)
require(len(soup.select("[data-theta-explorer] [data-economy]")) == 2, "main deck: theta explorer needs closed/open controls")

for link in soup.select('a[href^="#/"]'):
    target = link.get("href", "")[2:]
    require(target in unique_ids, f"main deck: broken reveal link {link.get('href')}")

img_srcs = [img.get("src", "").strip() for img in soup.select(".reveal .slides img")]
require(len(img_srcs) >= 14, f"main deck: expected >=14 images, found {len(img_srcs)}")
for src in img_srcs:
    if not src or src.startswith(("http://", "https://", "data:")):
        continue
    require((SLIDES_DIR / src).resolve().exists(), f"main deck: missing published image {src}")

required_assets = [
    PRESENTATION / "assets" / "nankai-logo.png",
    PRESENTATION / "assets" / "table2-intervals.svg",
    PRESENTATION / "assets" / "bounded-service.svg",
    PRESENTATION / "assets" / "theta-regimes.svg",
    PRESENTATION / "assets" / "firm-profit-coasting.svg",
    PRESENTATION / "assets" / "paradigm-matrix.svg",
    PRESENTATION / "assets" / "extension-routes.svg",
    PRESENTATION / "assets" / "source" / "ccwz-table1-calibration.png",
    PRESENTATION / "assets" / "source" / "ccwz-fig1-welfare-levels.png",
    PRESENTATION / "assets" / "source" / "ccwz-fig2-welfare-gains.png",
    PRESENTATION / "assets" / "source" / "ccwz-fig4-asymmetric-gaps.png",
    PRESENTATION / "assets" / "source" / "ccwz-fig5-optimal-policy.png",
    PRESENTATION / "assets" / "source" / "ccwz-fig6-policy-welfare.png",
    PRESENTATION / "assets" / "source" / "ccwz-fig7-irf-productivity.png",
    PRESENTATION / "assets" / "source" / "ccwz-fig8-irf-privacy.png",
    PRESENTATION / "assets" / "source" / "ccwz-fig9-irf-datacost.png",
    PRESENTATION / "assets" / "source" / "ccwz-fig10-irf-asymmetric.png",
    PRESENTATION / "assets" / "source" / "ccwz-fig11-irf-depreciation.png",
    SLIDES_DIR / "stage.js",
]
for asset in required_assets:
    require(asset.exists(), f"missing required asset: {asset}")

deck_text = normalize_math_text(soup.select_one(".reveal .slides").get_text(" ", strip=True))
for phrase in [
    "[0.75, 1.22]",
    "[0.48, 1.61]",
    "20/3",
    "4/3",
    "7/3",
    "-17.85%",
    "1.053",
    "-8.49%",
    "4.666",
    "1.007",
    "4.63",
    "Jones & Tonetti",
    "Cong, Wei, Xie & Zhang",
    "1.083",
    "1.25",
    "1.05",
    "Galí-Monacelli",
    "Atkeson-Burstein",
]:
    require(phrase in deck_text, f"main deck: missing acceptance-critical text: {phrase}")

check_no_forbidden(deck_text, "main deck")
check_menu_js("index_files")

# Print CSS contract
css = (PRESENTATION / "theme.scss").read_text(encoding="utf-8")
require("@media print" in css and ".model-stage [data-stage-min]" in css, "print view must reveal staged model")
require(".stage-controls" in css and ".theta-control" in css and ".stage-hint" in css, "print view must hide live controls")

# Main handout & PDF
check_handout_common(
    HANDOUT,
    EXPECTED_SLIDE_IDS,
    "#sec-group-A",
    EXPECTED_APPENDIX_COUNT,
    "P39–P43",
    [
        "原论文四项模型硬伤与逐项改错详解",
        "-17.85%",
        "4.666",
        "1.007",
        "1.053",
        "-8.49%",
        "1.083",
        "1.25",
        "Jones & Tonetti",
        "Cong, Wei, Xie & Zhang",
        "Galí-Monacelli",
        "Atkeson-Burstein",
    ],
    "main handout",
)
main_handout_soup = BeautifulSoup(HANDOUT.read_text(encoding="utf-8"), "html.parser")
require(
    main_handout_soup.select_one("#sec-group-03 #slide-asymmetric-mismatch") is not None,
    "main handout: #asymmetric-mismatch must be grouped under section 03",
)
require("P17–P43" not in HANDOUT.read_text(encoding="utf-8"), "main handout: stale P17–P43 range found")
check_pdf_file(PDF, EXPECTED_TOTAL_SLIDES, "main PDF")

# ---------------------------------------------------------------------------
# 3. Deck 2: Extensions, corrections & frontier literature presentation (32 slides)
# ---------------------------------------------------------------------------
require(EXT_HTML.exists(), f"missing rendered extensions deck: {EXT_HTML}")
ext_html_text = EXT_HTML.read_text(encoding="utf-8")
ext_soup = BeautifulSoup(ext_html_text, "html.parser")
ext_slides = ext_soup.select(".reveal .slides > section")
ext_ids = [slide.get("id") for slide in ext_slides]
ext_unique_ids = set(ext_ids)

require(
    len(ext_slides) == EXPECTED_EXT_TOTAL_SLIDES,
    f"extensions deck: expected {EXPECTED_EXT_TOTAL_SLIDES} slides, found {len(ext_slides)}",
)
require(
    len(ext_unique_ids) == EXPECTED_EXT_TOTAL_SLIDES and None not in ext_unique_ids,
    "extensions deck: every slide must have a unique id",
)
require(ext_ids == EXPECTED_EXT_SLIDE_IDS, f"extensions deck: slide IDs/order mismatch: got {ext_ids}")
require(
    sum(bool(slide.select_one("aside.notes") and slide.select_one("aside.notes").get_text(strip=True)) for slide in ext_slides)
    == EXPECTED_EXT_TOTAL_SLIDES,
    f"extensions deck: every slide ({EXPECTED_EXT_TOTAL_SLIDES}) must have non-empty speaker notes",
)
require(
    sum(bool(slide.select_one(".slide-source")) for slide in ext_slides[1:]) == EXPECTED_EXT_TOTAL_SLIDES - 1,
    f"extensions deck: every non-cover slide ({EXPECTED_EXT_TOTAL_SLIDES - 1}) must have a visible source line",
)
require(
    len(ext_soup.select("section.appendix")) == EXPECTED_EXT_APPENDIX_COUNT,
    f"extensions deck: expected {EXPECTED_EXT_APPENDIX_COUNT} appendix slides, found {len(ext_soup.select('section.appendix'))}",
)
require("<pre><code>&lt;" not in ext_html_text, "extensions deck: raw HTML rendered as code block")
require("::: {" not in ext_soup.get_text(" ", strip=True), "extensions deck: unrendered Quarto fence found")

for link in ext_soup.select('a[href^="#/"]'):
    target = link.get("href", "")[2:]
    require(target in ext_unique_ids, f"extensions deck: broken reveal link {link.get('href')}")

ext_imgs = [img.get("src", "").strip() for img in ext_soup.select(".reveal .slides img")]
require(len(ext_imgs) >= 5, f"extensions deck: expected >=5 images, found {len(ext_imgs)}")
for src in ext_imgs:
    if not src or src.startswith(("http://", "https://", "data:")):
        continue
    require((SLIDES_DIR / src).resolve().exists(), f"extensions deck: missing published image {src}")

ext_text = normalize_math_text(ext_soup.select_one(".reveal .slides").get_text(" ", strip=True))
for phrase in [
    "-17.85%",
    "4.666",
    "1.007",
    "1.053",
    "13",
    "1.083",
    "1.25",
    "0.8409",
    "Lambert",
    "Galí-Monacelli",
    "Atkeson-Burstein",
    "王立勇",
    "王永进",
    "Dubus",
    "Kässi",
    "Farboodi",
    "Demirer",
    "Sun",
    "Lee",
    "Bergemann",
    "Ferracane",
    "Ito",
]:
    require(phrase in ext_text, f"extensions deck: missing acceptance-critical text: {phrase}")

check_no_forbidden(ext_text, "extensions deck")
check_menu_js("extensions_files")

check_handout_common(
    EXT_HANDOUT,
    EXPECTED_EXT_SLIDE_IDS,
    "#sec-group-A",
    EXPECTED_EXT_APPENDIX_COUNT,
    "P30–P32",
    [
        "三条扩展模型推导总览与六类范式闭合机制速查",
        "-17.85%",
        "4.666",
        "1.007",
        "1.053",
        "1.083",
        "1.25",
        "Lambert",
        "Galí-Monacelli",
        "Atkeson-Burstein",
        "王立勇",
        "王永进",
        "Farboodi",
        "Demirer",
    ],
    "extensions handout",
)
check_pdf_file(EXT_PDF, EXPECTED_EXT_TOTAL_SLIDES, "extensions PDF")

print(
    f"deck checks passed: "
    f"main={len(slides)} slides ({EXPECTED_MAIN_COUNT}+{EXPECTED_APPENDIX_COUNT}) + 43p PDF + handout; "
    f"extensions={len(ext_slides)} slides ({EXPECTED_EXT_MAIN_COUNT}+{EXPECTED_EXT_APPENDIX_COUNT}) + 32p PDF + handout"
)
