"""Build and inspect the CCWZ step-by-step LaTeX tutorial PDF offline.

Usage:
    python tutorial/build_tutorial.py              # Full build + log audit + deploy
    python tutorial/build_tutorial.py --smoke      # Smoke test template with synthetic parts
    python tutorial/build_tutorial.py --no-deploy  # Full build without copying deliverables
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
BUILD_DIR = REPO_ROOT / "build" / "tutorial-pdf"
SMOKE_DIR = REPO_ROOT / "build" / "tutorial-smoke"

PARTS = [
    "part1_afa.tex",
    "part2_wp_closed.tex",
    "part3_wp_open.tex",
    "part4_dyn_audit_fixes.tex",
]

DELIVERABLES = [
    REPO_ROOT / "deliverables" / "CCWZ-手把手推模型教程.pdf",
    WORKSPACE
    / "2026云鹰读书会"
    / "14.Chang, Cong, Wang and Zhang(2023) Production, Trade, and Cross-Border Data Flows"
    / "手把手推模型教程.pdf",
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
        res = subprocess.run(args, cwd=cwd, env=env, stdout=fh, stderr=subprocess.STDOUT, timeout=300)
    return res.returncode


def parse_tex_log(log_text: str) -> dict[str, object]:
    """Parse XeLaTeX log for errors, undefined refs/macros, missing chars, and Overfull hboxes."""
    errors = re.findall(r"^! .*$", log_text, flags=re.MULTILINE)
    undef_ctrl = re.findall(r"Undefined control sequence[^\n]*", log_text)
    undef_ref = re.findall(
        r"(?:LaTeX Warning: Reference `[^']+' on page \S+ undefined|There were undefined references\.)",
        log_text,
    )
    missing_char = re.findall(r"Missing character:[^\n]*", log_text)
    rerun_needed = bool(re.search(r"Rerun to get (?:cross-references|outline|bookmarks) right", log_text))

    # Track active input file stack roughly so overfull hboxes map back to part*.tex
    overfull_hboxes: list[dict[str, object]] = []
    # Match lines like: Overfull \hbox (18.4231pt too wide) in paragraph at lines 123--129
    # or: Overfull \hbox (22.1pt too wide) detected at line 456
    current_file = "main.tex"
    file_marker_re = re.compile(r"\(\./(part[1-4]_[a-z_]+\.tex|main\.tex)")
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


def write_smoke_parts(work_dir: Path) -> None:
    """Create temporary synthetic parts inside build/tutorial-smoke/ (never touching tutorial/)."""
    (work_dir / "part1_afa.tex").write_text(
        r"""\section{冒烟测试：上篇教学框、数学宏与长表格}\label{sec:smoke-afa}
本节用于离线检验南开紫、学术蓝、砖红与深绿四类教学框、统一数学宏与表格列宽设定。

\begin{stepbox}{第 1 步：两阶段成本最小化与数据资产 Euler 方程}
考虑中间品企业生产函数 $T_{i,t} = A_t \Phi_{i,t}^{\alpha\xi} k_{i,t}^\alpha n_{i,t}^{1-\alpha}$，记边际成本为 $\MC_t$，期望算子为 $\E_t$，隐私指示量为 $\Ind$，微分记号为 $\dd$：
\begin{align}
  \MC_t &= \frac{1}{A_t \Phi_{i,t}^{\alpha\xi}} \left(\frac{r_t}{\alpha}\right)^\alpha \left(\frac{w_t}{1-\alpha}\right)^{1-\alpha}, \label{eq:smoke-mc} \\
  P_{\varphi,t} &= \E_t \left[ M_{t,t+1} \left( \alpha\xi\,\MC_{t+1}\frac{T_{i,t+1}}{\Phi_{i,t+1}} + (1-\delta_\Phi)P_{\varphi,t+1} \right) \right].
\end{align}
\stepnote{利用包络定理对状态变量 $\Phi_{i,t+1}$ 求导 $\pdv{V_{t+1}}{\Phi_{i,t+1}}$，并代回一阶条件即得资产定价式。}
\sourceref{14 号 AFA 演讲稿 p.15--16 式 (2)--(4)；NBER WP 31416 附录 A.1。}
\end{stepbox}

\begin{pitfallbox}{符号与读图提醒：星号与下标口径}
正文约定下标 $H/F$ 表示生成地、上标星号 $*$ 表示使用地，即 $\varphi_F^*$ 为外国生成并在外国使用的数据，而 $\varphi_F$ 为外国生成并出口至本国使用的数据。注意核对偏导 $\pdv{Y}{K}$、全导 $\dv{g}{\Phi}$ 与对数弹性 $\elas{P_i}{P_{H,i}}$ 的写法。
\end{pitfallbox}

\begin{intuitionbox}{经济直觉与数值核验}
在开放稳态基准下，现金利润率写作 $\frac{F}{\Rev}$，经营利润写作 $\pi^{\op}(\Phi_i)$，永久停购现值 $V_{\coast}$ 与稳态现值 $V_{\SSval}$ 对比可见 $\theta>1$ 时的非凹结构；固定许可费记为 $F_{\lic,t}$，对数偏离记为 $\lhat{C}_t$。
\end{intuitionbox}

\begin{eqcard}{核心方程卡：嵌套 CES 需求弹性}
\begin{equation}
  \varepsilon_H = m(1-s_H) + \rho s_H, \qquad \frac{P_{H,i}}{\MC} = \frac{\varepsilon_H}{\varepsilon_H - 1}.
\end{equation}
\end{eqcard}

\begin{table}[H]
\centering
\caption{表格列宽与表头底色冒烟检验}
\begin{tabularx}{\textwidth}{@{}P{2.8cm} L P{3.6cm}@{}}
\toprule
\theadrow \textbf{模块} & \textbf{核心推导内容与汉字字库检验（楔、禀、赋、嵌、凹、凸、贴、账、厘）} & \textbf{参考式号} \\
\midrule
家庭跨期问题 & 消去投资 $I_t$，求 $C_t, N_t, D_t, K_{t+1}$ 一阶条件 & 式 (1)--(2) \\
企业与数据商 & 验证 $\MC_t$、跨期 Euler 与零利润恒等式 & 式 (3)--(5) \\
\bottomrule
\end{tabularx}
\end{table}
""",
        encoding="utf-8",
    )
    (work_dir / "part2_wp_closed.tex").write_text(
        r"""\section{冒烟测试：下篇封闭经济与交叉引用}\label{sec:smoke-closed}
交叉引用检验：上篇边际成本公式见式~\eqref{eq:smoke-mc}，上篇章节见第~\ref{sec:smoke-afa}~章。
""",
        encoding="utf-8",
    )
    (work_dir / "part3_wp_open.tex").write_text(
        r"""\section{冒烟测试：下篇开放经济与长表}\label{sec:smoke-open}
\begin{longtable}{@{}P{3.0cm} P{6.0cm} P{6.2cm}@{}}
\caption{五种开放制度切换长表冒烟检验}\\
\toprule
\theadrow \textbf{制度} & \textbf{商品与数据流动状态} & \textbf{隐私指示与数据合成} \\
\midrule
\endfirsthead
\toprule
\theadrow \textbf{制度（续）} & \textbf{商品与数据流动状态} & \textbf{隐私指示与数据合成} \\
\midrule
\endhead
\bottomrule
\endfoot
封闭经济 & 无跨境商品与数据贸易 & $\Ind_H=0,\;\varphi=\varphi_H$ \\
完全开放 & 双向商品与双向数据流动 & $\Ind_H=\Ind_F=1$，CES 合成 \\
\end{longtable}
""",
        encoding="utf-8",
    )
    (work_dir / "part4_dyn_audit_fixes.tex").write_text(
        r"""\section{冒烟测试：动态线性化与 TikZ 示意图}\label{sec:smoke-dyn}
\begin{center}
\begin{tikzpicture}[>=Stealth, box/.style={draw=acadblue, fill=acadblueBg, rounded corners=2pt, minimum width=2.8cm, minimum height=0.95cm, align=center, font=\small}]
  \node[box] (d) at (0,0) {$D_t$ 原始数据};
  \node[box] (phi) at (4.1,0) {$\varphi_t$ 工作数据};
  \node[box] (Phi) at (8.2,0) {$\Phi_{t+1}$ 数据存量};
  \node[box, draw=nkpurple, fill=nkpurpleBg] (y) at (12.3,0) {$T_{t+1}$ 商品产出};
  \draw[->, thick, acadblue] (d) -- node[above, font=\footnotesize]{加工} (phi);
  \draw[->, thick, acadblue] (phi) -- node[above, font=\footnotesize]{积累} (Phi);
  \draw[->, thick, nkpurple] (Phi) -- node[above, font=\footnotesize]{生产} (y);
\end{tikzpicture}
\end{center}
""",
        encoding="utf-8",
    )


def build(smoke: bool, no_deploy: bool) -> int:
    engine, xdvipdfmx, env = setup_tex_env()
    work_dir = SMOKE_DIR if smoke else BUILD_DIR
    if work_dir.exists():
        shutil.rmtree(work_dir)
    work_dir.mkdir(parents=True, exist_ok=True)

    # Copy main.tex and parts into ASCII build dir (safe for XeTeX/xdvipdfmx paths)
    shutil.copyfile(TUTORIAL_DIR / "main.tex", work_dir / "main.tex")
    if smoke:
        write_smoke_parts(work_dir)
    else:
        missing = [p for p in PARTS if not (TUTORIAL_DIR / p).exists() or (TUTORIAL_DIR / p).stat().st_size < 50]
        if missing:
            print(f"[ERROR] Missing or empty part files: {missing}", file=sys.stderr)
            return 2
        for p in PARTS:
            shutil.copyfile(TUTORIAL_DIR / p, work_dir / p)

    # Pass 1 & 2 (plus pass 3 if LaTeX still requests rerun for TOC/refs)
    max_passes = 3
    final_report: dict[str, object] = {}
    for pass_num in range(1, max_passes + 1):
        rc = run_cmd(
            [str(engine), "--fmt=xelatex", "--no-pdf", "--interaction=nonstopmode", "--halt-on-error", "main.tex"],
            cwd=work_dir,
            env=env,
            log_path=work_dir / f"xelatex-pass-{pass_num}.log",
        )
        main_log = (work_dir / "main.log").read_text(encoding="utf-8", errors="replace") if (work_dir / "main.log").exists() else ""
        if rc != 0:
            print(f"[FAIL] XeLaTeX pass {pass_num} exited with code {rc}")
            console_log = (work_dir / f"xelatex-pass-{pass_num}.log").read_text(encoding="utf-8", errors="replace")
            print(console_log[-6000:])
            return rc
        final_report = parse_tex_log(main_log)
        if pass_num >= 2 and not final_report["rerun_needed"]:
            break

    # Convert XDV to PDF
    rc_pdf = run_cmd(
        [str(xdvipdfmx), "-o", "main.pdf", "main.xdv"],
        cwd=work_dir,
        env=env,
        log_path=work_dir / "xdvipdfmx.log",
    )
    if rc_pdf != 0:
        print(f"[FAIL] xdvipdfmx exited with code {rc_pdf}")
        print((work_dir / "xdvipdfmx.log").read_text(encoding="utf-8", errors="replace")[-4000:])
        return rc_pdf

    pdf_path = work_dir / "main.pdf"
    page_count = -1
    try:
        import fitz

        doc = fitz.open(pdf_path)
        page_count = doc.page_count
        toc_entries = len(doc.get_toc())
        doc.close()
    except Exception as exc:
        toc_entries = -1
        print(f"[WARN] Could not inspect PDF with fitz: {exc}")

    print("=" * 72)
    print(f"BUILD SUMMARY ({'SMOKE' if smoke else 'FULL'}): {pdf_path}")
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
    parser = argparse.ArgumentParser(description="Build CCWZ LaTeX tutorial PDF.")
    parser.add_argument("--smoke", action="store_true", help="Run smoke test with synthetic chapters.")
    parser.add_argument("--no-deploy", action="store_true", help="Skip copying PDF to deliverable paths.")
    args = parser.parse_args()
    return build(smoke=args.smoke, no_deploy=args.no_deploy)


if __name__ == "__main__":
    raise SystemExit(main())
