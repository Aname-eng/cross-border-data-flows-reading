"""Build and inspect the standalone CCWZ Repaired Open Simulation Figures Supplement PDF offline.

Usage:
    python tutorial/build_repair_figs.py              # Full build + log & rule audit + deploy
    python tutorial/build_repair_figs.py --no-deploy  # Full build without copying deliverables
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
BUILD_DIR = REPO_ROOT / "build" / "repair-figs-pdf"

PARTS = [
    "repair_part1_ss.tex",
    "repair_part2_policy_irf.tex",
]

DELIVERABLES = [
    WORKSPACE / "PPT制作" / "修正后开放模拟附图精读补充.pdf",
    WORKSPACE
    / "2026云鹰读书会"
    / "14.Chang, Cong, Wang and Zhang(2023) Production, Trade, and Cross-Border Data Flows"
    / "修正后开放模拟附图精读补充.pdf",
    REPO_ROOT / "deliverables" / "CCWZ-修正后开放模拟附图精读补充.pdf",
]

FORBIDDEN_PATTERNS = [
    ("禁止夸张词(极为/极具/极其/非常/最)", re.compile(r"极为|极具|极其|非常|最")),
    ("禁止无意义转折(不是/并非…而是…)", re.compile(r"(?:并非|并不是|不是)[^。；\n]{0,35}而是")),
    ("禁止硬凑口号(X大…)", re.compile(r"[两二三四五六七八九十]大[\u4e00-\u9fff]{2,4}")),
    ("禁止工程表述", re.compile(r"上一版本|本地文件|本地 Python|本地求解器|本地 ch15")),
]


def check_tex_rules(files: list[Path]) -> list[str]:
    hits: list[str] = []
    for p in files:
        text = p.read_text(encoding="utf-8")
        for lineno, line in enumerate(text.splitlines(), 1):
            if line.lstrip().startswith("%"):
                continue
            for label, pat in FORBIDDEN_PATTERNS:
                for m in pat.finditer(line):
                    s = max(0, m.start() - 12)
                    e = min(len(line), m.end() + 14)
                    hits.append(f"{p.name}:{lineno} [{label}] ...{line[s:e]}...")
    return hits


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
    current_file = "main_repair_figs.tex"
    file_marker_re = re.compile(r"\(\./(repair_part[12]_[a-z_]+\.tex|main_repair_figs\.tex)")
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


def build(no_deploy: bool) -> int:
    tex_files = [TUTORIAL_DIR / "main_repair_figs.tex"] + [TUTORIAL_DIR / p for p in PARTS]
    rule_hits = check_tex_rules(tex_files)
    print(f"=== <RULE[user_global]> TeX Source Check: {len(rule_hits)} hits ===")
    for h in rule_hits[:20]:
        print(" ", h)
    if rule_hits:
        return 1

    engine, xdvipdfmx, env = setup_tex_env()
    work_dir = BUILD_DIR
    if work_dir.exists():
        shutil.rmtree(work_dir)
    work_dir.mkdir(parents=True, exist_ok=True)

    shutil.copyfile(TUTORIAL_DIR / "main_repair_figs.tex", work_dir / "main_repair_figs.tex")
    fig_src = TUTORIAL_DIR / "figures"
    if not fig_src.exists():
        print(f"[ERROR] Missing figures directory: {fig_src}", file=sys.stderr)
        return 2
    shutil.copytree(fig_src, work_dir / "figures")

    missing = [p for p in PARTS if not (TUTORIAL_DIR / p).exists() or (TUTORIAL_DIR / p).stat().st_size < 50]
    if missing:
        print(f"[ERROR] Missing or empty repair chapters: {missing}", file=sys.stderr)
        return 2
    for p in PARTS:
        shutil.copyfile(TUTORIAL_DIR / p, work_dir / p)

    max_passes = 3
    final_report: dict[str, object] = {}
    for pass_num in range(1, max_passes + 1):
        print(f"[XeLaTeX] Pass {pass_num}/{max_passes} started...", flush=True)
        rc = run_cmd(
            [str(engine), "--fmt=xelatex", "--no-pdf", "--interaction=nonstopmode", "--halt-on-error", "main_repair_figs.tex"],
            cwd=work_dir,
            env=env,
            log_path=work_dir / f"xelatex-pass-{pass_num}.log",
        )
        main_log = (
            (work_dir / "main_repair_figs.log").read_text(encoding="utf-8", errors="replace")
            if (work_dir / "main_repair_figs.log").exists()
            else ""
        )
        if rc != 0:
            print(f"[FAIL] XeLaTeX pass {pass_num} exited with code {rc}")
            console_log = (work_dir / f"xelatex-pass-{pass_num}.log").read_text(encoding="utf-8", errors="replace")
            print(console_log[-6000:])
            return rc
        print(f"[XeLaTeX] Pass {pass_num} finished.", flush=True)
        final_report = parse_tex_log(main_log)
        if pass_num >= 2 and not final_report["rerun_needed"]:
            break

    print("[xdvipdfmx] Generating PDF...", flush=True)
    rc_pdf = run_cmd(
        [str(xdvipdfmx), "-o", "main_repair_figs.pdf", "main_repair_figs.xdv"],
        cwd=work_dir,
        env=env,
        log_path=work_dir / "xdvipdfmx.log",
    )
    if rc_pdf != 0:
        print(f"[FAIL] xdvipdfmx exited with code {rc_pdf}")
        print((work_dir / "xdvipdfmx.log").read_text(encoding="utf-8", errors="replace")[-4000:])
        return rc_pdf

    pdf_path = work_dir / "main_repair_figs.pdf"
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
    print(f"REPAIR FIGS BUILD SUMMARY: {pdf_path}")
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

    if not no_deploy and not has_blocking:
        for dest in DELIVERABLES:
            dest.parent.mkdir(parents=True, exist_ok=True)
            shutil.copyfile(pdf_path, dest)
            print(f"[DEPLOYED] {dest}")
    elif not no_deploy and has_blocking:
        print("[HOLD] Not copying to deliverables because blocking log issues remain.")

    return 1 if has_blocking else 0


def main() -> int:
    parser = argparse.ArgumentParser(description="Build CCWZ Repaired Open Simulation Figures Supplement PDF.")
    parser.add_argument("--no-deploy", action="store_true", help="Skip copying PDF to deliverable paths.")
    args = parser.parse_args()
    return build(no_deploy=args.no_deploy)


if __name__ == "__main__":
    raise SystemExit(main())
