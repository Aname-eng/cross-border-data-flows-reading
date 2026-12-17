"""Build and inspect the CCWZ Figure-Reading Textbook PDF offline.

Usage:
    python tutorial/build_figbook.py              # Full build + log audit + deploy
    python tutorial/build_figbook.py --smoke      # Smoke test with synthetic ch09-12
    python tutorial/build_figbook.py --no-deploy  # Full build without copying deliverables
"""
from __future__ import annotations

import argparse
import os
import re
import shutil
import subprocess
import sys
from pathlib import Path

TUTORIAL_DIR = Path(__file__).resolve().parent
REPO_ROOT = TUTORIAL_DIR.parent
WORKSPACE = REPO_ROOT.parent
BUILD_DIR = REPO_ROOT / "build" / "figbook-pdf"
SMOKE_DIR = REPO_ROOT / "build" / "figbook-smoke"

FIXED_PARTS = [
    "part1_afa.tex",
    "part2_wp_closed.tex",
    "part4_figbook_tail.tex",
]

FIG_PARTS = [
    "fig_ch09_welfare_gap.tex",
    "fig_ch10_mechanism_elasticity.tex",
    "fig_ch11_policy_barriers.tex",
    "fig_ch12_intro_f7.tex",
    "fig_ch12_f8_f9.tex",
    "fig_ch13_f10_f11.tex",
]

ALL_PARTS = FIXED_PARTS + FIG_PARTS

DELIVERABLES = [
    REPO_ROOT / "deliverables" / "CCWZ-精读教材-组会读图版.pdf",
    WORKSPACE
    / "2026云鹰读书会"
    / "14.Chang, Cong, Wang and Zhang(2023) Production, Trade, and Cross-Border Data Flows"
    / "精读教材-组会读图版.pdf",
]


def setup_tex_env() -> tuple[Path, Path, dict[str, str]]:
    texroot = Path(os.environ.get("TEXLIVE_ROOT", "C:/texlive/2026"))
    cache = WORKSPACE / ".build-ccwz"
    normal_engine = shutil.which("xelatex")

    if normal_engine:
        engine = Path(normal_engine)
        xebin = engine.parent
    else:
        engine = cache / "xetex-runtime" / "bin" / "windows" / "xelatex.exe"
        xebin = engine.parent

    if not engine.exists():
        raise SystemExit(f"XeLaTeX executable not found: {engine}")

    xdvipdfmx = texroot / "bin" / "windows" / "xdvipdfmx.exe"
    if not xdvipdfmx.exists():
        raise SystemExit(f"xdvipdfmx not found: {xdvipdfmx}")

    env = os.environ.copy()
    env["PATH"] = str(xebin) + os.pathsep + str(texroot / "bin/windows") + os.pathsep + env["PATH"]
    if cache.exists() and not normal_engine:
        env["TEXMFROOT"] = texroot.as_posix()
        env["TEXMFCNF"] = (texroot / "texmf-dist/web2c").as_posix()
        env["TEXMF"] = "{" + (cache / "texmf").as_posix() + "," + (texroot / "texmf-dist").as_posix() + "}"
        env["TEXMFVAR"] = cache.as_posix()
        env["TEXMFSYSVAR"] = cache.as_posix()
        env["TEXFORMATS"] = cache.as_posix() + os.pathsep
        env["FONTCONFIG_FILE"] = (cache / "fonts.conf").as_posix()

    return engine, xdvipdfmx, env


def run_cmd(args: list[str], cwd: Path, env: dict[str, str], log_path: Path) -> int:
    with log_path.open("wb") as fh:
        res = subprocess.run(args, cwd=cwd, env=env, stdout=fh, stderr=subprocess.STDOUT, timeout=900)
    return res.returncode


def parse_tex_log(log_text: str) -> dict[str, object]:
    errors = re.findall(r"^! .*$", log_text, flags=re.MULTILINE)
    undef_ctrl = re.findall(r"Undefined control sequence[^\n]*", log_text)
    undef_ref = re.findall(
        r"(?:LaTeX Warning: Reference `[^']+' on page \S+ undefined|There were undefined references\.)",
        log_text,
    )
    missing_char = re.findall(r"Missing character:[^\n]*", log_text)
    rerun_needed = bool(re.search(r"Rerun to get (?:cross-references|outline|bookmarks) right", log_text))

    overfull_hboxes: list[dict[str, object]] = []
    current_file = "main_figbook.tex"
    file_marker_re = re.compile(r"\(\./((?:part[1-4]|fig_ch\d+)[a-z0-9_]*\.tex|main_figbook\.tex)")
    overfull_re = re.compile(
        r"Overfull \\hbox \(([0-9.]+)pt too wide\) (?:in paragraph at lines (\d+--\d+)|detected at line (\d+)|has occurred while \\output is active)"
    )
    for line in log_text.splitlines():
        fm = file_marker_re.search(line)
        if fm:
            current_file = fm.group(1)
        om = overfull_re.search(line)
        if om:
            pts = float(om.group(1))
            loc = om.group(2) or om.group(3) or "output"
            overfull_hboxes.append({"file": current_file, "pt": pts, "lines": loc, "raw": line.strip()})

    severe_overfull = [h for h in overfull_hboxes if h["pt"] > 15.0]
    mild_overfull = [h for h in overfull_hboxes if 5.0 < h["pt"] <= 15.0]

    return {
        "errors": errors,
        "undef_ctrl": undef_ctrl,
        "undef_ref": undef_ref,
        "missing_char": missing_char,
        "rerun_needed": rerun_needed,
        "overfull_all": overfull_hboxes,
        "overfull_severe": severe_overfull,
        "overfull_mild": mild_overfull,
    }


def write_smoke_fig_parts(work_dir: Path) -> None:
    """Create temporary synthetic ch09-12 in build/figbook-smoke/ (never touching tutorial/)."""
    (work_dir / "fig_ch09_welfare_gap.tex").write_text(
        r"""\section{冒烟：稳态福利与数据鸿沟精读（Figure 1--2 与 Table 2）}\label{sec:wp-open}\label{sec:wp-welfare}\label{sec:fig-welfare}
\paperfig[0.90\textwidth]{wp_fig01.png}{冒烟测试：原论文 Figure 1 高清裁剪嵌入检验}{fig:smoke-wp01}
""",
        encoding="utf-8",
    )
    (work_dir / "fig_ch10_mechanism_elasticity.tex").write_text(
        r"""\section{冒烟：福利拆解与要素错位分工精读（Figure 3--4）}\label{sec:fig-mechanism}
\paperfig[0.90\textwidth]{wp_fig03.png}{冒烟测试：原论文 Figure 3 高清裁剪嵌入检验}{fig:smoke-wp03}
""",
        encoding="utf-8",
    )
    (work_dir / "fig_ch11_policy_barriers.tex").write_text(
        r"""\section{冒烟：贸易与数据壁垒政策博弈精读（Figure 5--6）}\label{sec:wp-regimes}\label{sec:fig-policy}
\paperfig[0.90\textwidth]{wp_fig05.png}{冒烟测试：原论文 Figure 5 高清裁剪嵌入检验}{fig:smoke-wp05}
""",
        encoding="utf-8",
    )
    (work_dir / "fig_ch12_intro_f7.tex").write_text(
        r"""\section{冒烟：对称国家动态冲击精读（Figure 7–9）}\label{sec:fig-irf}\label{sec:wp-loglin}
\paperfig[0.94\textwidth]{wp_fig07.png}{冒烟测试：原论文 Figure 7 高清裁剪嵌入检验}{fig:smoke-wp07}
\legendstrip{subplots/fig07_legend.png}{Figure 7 公共图例条冒烟检验：黑圆封闭、蓝圆仅商品贸易、四条开放替代弹性曲线}
\subplotcard{subplots/fig07_01.png}{子图 01｜Wholesale goods, $Y$（批发总产出）}{冒烟检验左图右文单子图卡片宏，验证放大单子图清晰度、文字换行与零 Overfull hbox。}
""",
        encoding="utf-8",
    )
    (work_dir / "fig_ch12_f8_f9.tex").write_text(
        r"""\subsection{冒烟：Figure 8 与 Figure 9}
\subplotcard{subplots/fig08_05.png}{子图 05｜Total labor, $N$（含 $\times 10^{-3}$ 纵轴缩尺）}{冒烟检验纵轴数量级标记完整保留与卡片垂直对齐。}
""",
        encoding="utf-8",
    )
    (work_dir / "fig_ch13_f10_f11.tex").write_text(
        r"""\section{冒烟：不对称国家与数据折旧动态精读（Figure 10–11）}\label{sec:fig-irf-asym}
\subplotcard{subplots/fig10_03.png}{子图 03｜Home country data flows, $\varphi_H$}{冒烟检验单子图防断页与零越界。}
""",
        encoding="utf-8",
    )


def build(smoke: bool, no_deploy: bool) -> int:
    engine, xdvipdfmx, env = setup_tex_env()
    work_dir = SMOKE_DIR if smoke else BUILD_DIR
    if work_dir.exists():
        shutil.rmtree(work_dir)
    work_dir.mkdir(parents=True, exist_ok=True)

    # Copy main_figbook.tex, figures/, and parts into ASCII build dir
    shutil.copyfile(TUTORIAL_DIR / "main_figbook.tex", work_dir / "main_figbook.tex")
    fig_src = TUTORIAL_DIR / "figures"
    if not fig_src.exists():
        print(f"[ERROR] Missing figures directory: {fig_src}", file=sys.stderr)
        return 2
    shutil.copytree(fig_src, work_dir / "figures")

    for p in FIXED_PARTS:
        src = TUTORIAL_DIR / p
        if not src.exists() or src.stat().st_size < 50:
            print(f"[ERROR] Missing fixed part: {src}", file=sys.stderr)
            return 2
        shutil.copyfile(src, work_dir / p)

    if smoke:
        write_smoke_fig_parts(work_dir)
    else:
        missing = [p for p in FIG_PARTS if not (TUTORIAL_DIR / p).exists() or (TUTORIAL_DIR / p).stat().st_size < 50]
        if missing:
            print(f"[ERROR] Missing or empty figure chapters: {missing}", file=sys.stderr)
            return 2
        for p in FIG_PARTS:
            shutil.copyfile(TUTORIAL_DIR / p, work_dir / p)

    max_passes = 3
    final_report: dict[str, object] = {}
    for pass_num in range(1, max_passes + 1):
        rc = run_cmd(
            [str(engine), "--fmt=xelatex", "--no-pdf", "--interaction=nonstopmode", "--halt-on-error", "main_figbook.tex"],
            cwd=work_dir,
            env=env,
            log_path=work_dir / f"xelatex-pass-{pass_num}.log",
        )
        main_log = (work_dir / "main_figbook.log").read_text(encoding="utf-8", errors="replace") if (work_dir / "main_figbook.log").exists() else ""
        if rc != 0:
            print(f"[FAIL] XeLaTeX pass {pass_num} exited with code {rc}")
            console_log = (work_dir / f"xelatex-pass-{pass_num}.log").read_text(encoding="utf-8", errors="replace")
            print(console_log[-6000:])
            return rc
        final_report = parse_tex_log(main_log)
        if pass_num >= 2 and not final_report["rerun_needed"]:
            break

    rc_pdf = run_cmd(
        [str(xdvipdfmx), "-o", "main_figbook.pdf", "main_figbook.xdv"],
        cwd=work_dir,
        env=env,
        log_path=work_dir / "xdvipdfmx.log",
    )
    if rc_pdf != 0:
        print(f"[FAIL] xdvipdfmx exited with code {rc_pdf}")
        print((work_dir / "xdvipdfmx.log").read_text(encoding="utf-8", errors="replace")[-4000:])
        return rc_pdf

    pdf_path = work_dir / "main_figbook.pdf"
    page_count = -1
    toc_entries = -1
    try:
        import fitz

        doc = fitz.open(pdf_path)
        page_count = doc.page_count
        toc_entries = len(doc.get_toc())
        doc.close()
    except Exception as exc:
        print(f"[WARN] Could not inspect PDF with fitz: {exc}")

    print("=" * 72)
    print(f"FIGBOOK BUILD SUMMARY ({'SMOKE' if smoke else 'FULL'}): {pdf_path}")
    print(f"  Pages               : {page_count}")
    print(f"  PDF Bookmarks (TOC) : {toc_entries}")
    print(f"  LaTeX Errors        : {len(final_report['errors'])}")
    print(f"  Undefined Ctrls     : {len(final_report['undef_ctrl'])}")
    print(f"  Undefined Refs      : {len(final_report['undef_ref'])}")
    print(f"  Missing Characters  : {len(final_report['missing_char'])}")
    print(f"  Overfull hbox >15pt : {len(final_report['overfull_severe'])}")
    print(f"  Overfull hbox 5-15pt: {len(final_report['overfull_mild'])}")
    print("=" * 72)

    for key in ("errors", "undef_ctrl", "undef_ref", "missing_char"):
        if final_report[key]:
            print(f"[{key.upper()}]")
            for item in final_report[key][:20]:
                print("  ", item)

    if final_report["overfull_severe"]:
        print("[SEVERE OVERFULL HBOX (>15pt)]")
        for h in final_report["overfull_severe"]:
            print(f"  {h['file']} lines {h['lines']}: +{h['pt']:.1f}pt")

    if final_report["overfull_mild"]:
        print("[MILD OVERFULL HBOX (5-15pt)]")
        for h in final_report["overfull_mild"][:20]:
            print(f"  {h['file']} lines {h['lines']}: +{h['pt']:.1f}pt")

    has_blocking = any(
        [
            final_report["errors"],
            final_report["undef_ctrl"],
            final_report["undef_ref"],
            final_report["missing_char"],
            final_report["overfull_severe"],
        ]
    )

    if not smoke and not no_deploy and not has_blocking:
        for dest in DELIVERABLES:
            dest.parent.mkdir(parents=True, exist_ok=True)
            shutil.copyfile(pdf_path, dest)
            print(f"[DEPLOYED] {dest}")
    elif not smoke and not no_deploy and has_blocking:
        print("[HOLD] Not copying to deliverables because blocking log issues remain.")

    return 1 if has_blocking else 0


def main() -> int:
    parser = argparse.ArgumentParser(description="Build CCWZ Figure-Reading Textbook PDF.")
    parser.add_argument("--smoke", action="store_true", help="Run smoke test with synthetic ch09-12.")
    parser.add_argument("--no-deploy", action="store_true", help="Skip copying PDF to deliverable paths.")
    args = parser.parse_args()
    return build(smoke=args.smoke, no_deploy=args.no_deploy)


if __name__ == "__main__":
    raise SystemExit(main())
