"""Build source-grounded visual assets for the Nankai Yunying Quarto presentation."""
from __future__ import annotations

from pathlib import Path

import fitz
import matplotlib.pyplot as plt
from matplotlib import font_manager
from matplotlib.gridspec import GridSpec
import numpy as np
from PIL import Image, ImageChops

ROOT = Path(__file__).resolve().parents[2]
OUT = ROOT / "presentation" / "assets"
SOURCE = OUT / "source"
OUT.mkdir(parents=True, exist_ok=True)
SOURCE.mkdir(parents=True, exist_ok=True)

# Nankai University · Yunying Reading Group academic palette (pure white canvas)
BG = "#FFFFFF"
INK = "#1F2937"
MUTED = "#5B6472"
GRID = "#E5E9F0"
NANKAI = "#6E1B57"
NANKAI_SOFT = "#F7F2F6"
BLUE = "#1E4E8C"
BLUE_SOFT = "#EEF3FA"
TEAL = "#0F766E"
RED = "#B42318"
RED_SOFT = "#FDF2F2"
GREEN = "#1B6B46"
AMBER = "#B4690E"

font_candidates = [
    Path("C:/Windows/Fonts/msyh.ttc"),
    Path("C:/Windows/Fonts/NotoSansSC-VF.ttf"),
    Path("C:/Windows/Fonts/simhei.ttf"),
]
for font_path in font_candidates:
    if font_path.exists():
        font_manager.fontManager.addfont(font_path)
        plt.rcParams["font.family"] = font_manager.FontProperties(fname=font_path).get_name()
        break
plt.rcParams["axes.unicode_minus"] = False
plt.rcParams["svg.fonttype"] = "none"
plt.rcParams["svg.hashsalt"] = "ccwz-nankai-deck"
plt.rcParams["mathtext.fontset"] = "dejavusans"


def save_svg(fig: plt.Figure, name: str) -> None:
    path = OUT / name
    fig.savefig(
        path,
        format="svg",
        facecolor=BG,
        transparent=False,
        bbox_inches="tight",
        pad_inches=0.08,
        metadata={"Date": None},
    )
    plt.close(fig)
    path.write_text(
        "\n".join(line.rstrip() for line in path.read_text(encoding="utf-8").splitlines()) + "\n",
        encoding="utf-8",
    )


def trim_white(img: Image.Image, pad: int = 12, max_width: int = 2000) -> Image.Image:
    """Trim outer near-white border cleanly and add uniform white padding."""
    rgb = img.convert("RGB")
    bg = Image.new("RGB", rgb.size, (255, 255, 255))
    diff = ImageChops.difference(rgb, bg)
    # Ignore very faint anti-aliasing noise (< 8)
    mask = diff.convert("L").point(lambda p: 255 if p > 8 else 0)
    bbox = mask.getbbox()
    if bbox:
        rgb = rgb.crop(bbox)
    w, h = rgb.size
    canvas = Image.new("RGB", (w + 2 * pad, h + 2 * pad), (255, 255, 255))
    canvas.paste(rgb, (pad, pad))
    if canvas.width > max_width:
        scale = max_width / canvas.width
        canvas = canvas.resize(
            (max_width, int(round(canvas.height * scale))),
            Image.Resampling.LANCZOS,
        )
    return canvas


def extract_nankai_logo() -> None:
    """Extract a crisp transparent Nankai University emblem PNG from classmate PDFs."""
    from io import BytesIO

    target = OUT / "nankai-logo.png"
    zlz_pdf = Path(
        r"E:\cloud-eagle\同学解析ppt\第三组曾琳智、李佳和-Export Versus FDI with Heterogeneous Firms .pdf"
    )
    zjy_pdf = Path(
        r"E:\cloud-eagle\同学解析ppt\第四组 张佳怡、李思贤--电商对于区域福利不平等的影响.pdf"
    )

    if zlz_pdf.exists():
        with fitz.open(zlz_pdf) as doc:
            for im in doc[0].get_images(full=True):
                xref, smask = im[0], im[1]
                if xref == 25 and smask:
                    rgb = Image.open(BytesIO(doc.extract_image(xref)["image"])).convert("RGB")
                    mask = Image.open(BytesIO(doc.extract_image(smask)["image"])).convert("L")
                    if mask.size != rgb.size:
                        mask = mask.resize(rgb.size, Image.Resampling.LANCZOS)
                    img = rgb.convert("RGBA")
                    img.putalpha(mask)
                    bbox = img.getbbox()
                    if bbox:
                        img = img.crop(bbox)
                    pad = 8
                    canvas = Image.new("RGBA", (img.width + 2 * pad, img.height + 2 * pad), (0, 0, 0, 0))
                    canvas.paste(img, (pad, pad), img)
                    canvas.save(target, format="PNG", optimize=True)
                    print(f"extracted transparent Nankai emblem -> {target.name} ({canvas.size})")
                    return

    if zjy_pdf.exists():
        with fitz.open(zjy_pdf) as doc:
            imgs = doc[0].get_images(full=True)
            if imgs:
                base = doc.extract_image(imgs[0][0])
                rgb = Image.open(BytesIO(base["image"])).convert("RGBA")
                data = np.array(rgb)
                white = (data[:, :, 0] > 246) & (data[:, :, 1] > 246) & (data[:, :, 2] > 246)
                data[white, 3] = 0
                img = Image.fromarray(data)
                bbox = img.getbbox()
                if bbox:
                    img = img.crop(bbox)
                img.save(target, format="PNG", optimize=True)
                print(f"extracted fallback Nankai emblem -> {target.name} ({img.size})")
                return

    if not target.exists():
        print("warning: classmate PDFs unavailable and nankai-logo.png missing")


def build_table2_intervals() -> None:
    """SVG 1: CCWZ Table 2 feasible openness intervals at xi* = 1."""
    fig, ax = plt.subplots(figsize=(10.6, 3.6))
    fig.patch.set_facecolor(BG)
    ax.set_facecolor(BG)
    rows = [
        ("仅商品贸易", 0.75, 1.22, BLUE),
        ("双向数据流（$d_D^*=1$）", 0.48, 1.61, TEAL),
    ]
    for y, (label, lo, hi, color) in enumerate(reversed(rows)):
        ax.plot([lo, hi], [y, y], color=color, lw=18, solid_capstyle="round", alpha=0.92, zorder=3)
        ax.scatter([lo, hi], [y, y], s=96, color=BG, edgecolor=color, linewidth=3.0, zorder=4)
        ax.text(-0.03, y, label, ha="right", va="center", color=INK, fontsize=14.5, fontweight="bold")
        ax.text(lo, y + 0.27, f"{lo:.2f}", ha="center", va="bottom", color=color, fontsize=13.5, fontweight="bold")
        ax.text(hi, y + 0.27, f"{hi:.2f}", ha="center", va="bottom", color=color, fontsize=13.5, fontweight="bold")
        ax.text(
            (lo + hi) / 2,
            y - 0.30,
            f"可行区间宽度 = {hi - lo:.2f}",
            ha="center",
            va="top",
            color=MUTED,
            fontsize=11.5,
        )
    ax.plot([1.0, 1.0], [-0.55, 1.62], color=NANKAI, lw=2.0, linestyle=(0, (4, 4)), zorder=1)
    ax.text(
        1.0,
        1.66,
        r"对称基准：$\xi = \xi^* = 1$",
        ha="center",
        va="bottom",
        color=NANKAI,
        fontsize=12.0,
        fontweight="bold",
        zorder=6,
        bbox=dict(boxstyle="round,pad=0.26", facecolor=NANKAI_SOFT, edgecolor=NANKAI, lw=1.0),
    )
    ax.set_xlim(0.0, 1.78)
    ax.set_ylim(-0.62, 2.08)
    ax.set_yticks([])
    ax.set_xticks(np.arange(0.0, 1.76, 0.25))
    ax.set_xlabel(r"本国数据重要性参数 $\xi$（固定外国 $\xi^*=1$）", color=MUTED, fontsize=12.5, labelpad=8)
    ax.tick_params(axis="x", colors=MUTED, labelsize=11, length=0)
    for spine in ax.spines.values():
        spine.set_visible(False)
    ax.grid(axis="x", color=GRID, lw=1.0, zorder=0)
    fig.tight_layout(pad=0.8)
    save_svg(fig, "table2-intervals.svg")


def build_bounded_service() -> None:
    """SVG 2: Bounded usable-data service repair vs original power function."""
    phi = np.linspace(0.22, 5.0, 500)
    g_bounded = np.exp(1.0 - 1.0 / phi)
    g_power = phi
    fig, ax = plt.subplots(figsize=(9.8, 4.3))
    fig.patch.set_facecolor(BG)
    ax.set_facecolor(BG)
    ax.plot(phi, g_power, color=RED, lw=2.6, linestyle="--", label=r"原幂函数  $g(\Phi)=\Phi$（无上界）")
    ax.plot(phi, g_bounded, color=GREEN, lw=3.6, label=r"有界有效数据服务  $g(\Phi)=\exp(1-1/\Phi)$")
    ax.axhline(np.e, color=GREEN, alpha=0.65, lw=1.6, linestyle=":")
    ax.text(
        4.95,
        np.e + 0.12,
        r"渐近上界 $e \approx 2.718$",
        ha="right",
        va="bottom",
        color=GREEN,
        fontsize=12,
        fontweight="bold",
    )
    ax.scatter([1.0], [1.0], s=110, color=NANKAI, edgecolor=BG, linewidth=2.2, zorder=5)
    ax.annotate(
        r"基准点 $\Phi/\Phi_{\mathrm{SS}}=1$：水平与局部弹性 $\xi$ 完全一致",
        xy=(1.0, 1.0),
        xytext=(1.55, 0.45),
        color=INK,
        fontsize=11.5,
        fontweight="bold",
        arrowprops=dict(arrowstyle="->", color=NANKAI, lw=1.8),
        bbox=dict(boxstyle="round,pad=0.3", facecolor=NANKAI_SOFT, edgecolor=NANKAI, lw=0.8),
    )
    ax.set_xlim(0.2, 5.05)
    ax.set_ylim(0.0, 5.15)
    ax.set_xlabel(r"归一化企业数据存量 $\Phi / \Phi_{\mathrm{SS}}$", color=MUTED, fontsize=12.5)
    ax.set_ylabel("有效数据服务（归一化）", color=MUTED, fontsize=12.5)
    ax.tick_params(colors=MUTED, labelsize=11, length=3)
    for side in ("top", "right"):
        ax.spines[side].set_visible(False)
    for side in ("left", "bottom"):
        ax.spines[side].set_color("#CBD5E1")
    ax.grid(color=GRID, lw=0.9)
    ax.legend(frameon=True, facecolor=BG, edgecolor=GRID, loc="upper left", fontsize=11.5)
    fig.tight_layout(pad=0.8)
    save_svg(fig, "bounded-service.svg")


def build_theta_regimes() -> None:
    """SVG 3: Normalized one-shot deviation tail curves -L + L^theta."""
    L = np.linspace(0.02, 2.15, 500)
    fig, ax = plt.subplots(figsize=(9.8, 4.3))
    fig.patch.set_facecolor(BG)
    ax.set_facecolor(BG)
    curves = [
        (0.7, GREEN, "-", r"$\theta=0.7 < 1$：线性成本压制尾部"),
        (1.0, AMBER, "--", r"$\theta=1$：取决于收益与成本系数"),
        (4 / 3, BLUE, "-", r"开放基准 $\theta=4/3 > 1$（正根为谷底）"),
        (20 / 3, RED, "-", r"封闭基准 $\theta=20/3 > 1$（尾部迅速发散）"),
    ]
    for theta, color, ls, label in curves:
        raw = -L + L**theta
        val = np.where(raw <= 7.0, raw, np.nan)
        ax.plot(L, val, color=color, lw=3.0 if theta != 1.0 else 2.2, linestyle=ls, label=label)
        if theta > 1.0:
            x_star = (1.0 / theta) ** (1.0 / (theta - 1.0))
            y_star = -x_star + x_star**theta
            ax.scatter([x_star], [y_star], s=78, color=BG, edgecolor=color, linewidth=2.6, zorder=6)

    ax.annotate(
        "FOC 正根为严格极小值（谷底）",
        xy=((3 / 20) ** (3 / 17), -(3 / 20) ** (3 / 17) + ((3 / 20) ** (3 / 17)) ** (20 / 3)),
        xytext=(0.95, -0.95),
        color=RED,
        fontsize=11.2,
        fontweight="bold",
        arrowprops=dict(arrowstyle="->", color=RED, lw=1.6),
        bbox=dict(boxstyle="round,pad=0.25", facecolor=RED_SOFT, edgecolor=RED, lw=0.8),
    )
    ax.axhline(0, color=INK, lw=1.1, alpha=0.75)
    ax.axvline(1, color="#CBD5E1", lw=1.1, linestyle=":")
    ax.set_xlim(0.0, 2.15)
    ax.set_ylim(-1.25, 6.8)
    ax.set_xlabel(r"一次性工作数据采购 $L$（归一化）", color=MUTED, fontsize=12.5)
    ax.set_ylabel(r"贴现净收益主导项 $-L + L^\theta$", color=MUTED, fontsize=12.5)
    ax.tick_params(colors=MUTED, labelsize=11, length=3)
    for side in ("top", "right"):
        ax.spines[side].set_visible(False)
    for side in ("left", "bottom"):
        ax.spines[side].set_color("#CBD5E1")
    ax.grid(color=GRID, lw=0.9)
    ax.legend(frameon=True, facecolor=BG, edgecolor=GRID, loc="upper left", fontsize=10.5, ncols=1)
    fig.tight_layout(pad=0.8)
    save_svg(fig, "theta-regimes.svg")


def build_firm_profit_coasting() -> None:
    """SVG 4 (NEW): Steady-state firm net profit deficit & permanent coasting dominance."""
    beta = 0.99
    alpha = 1.0 / 3.0
    delta = 0.025
    lam = (delta * beta) / (1.0 - beta * (1.0 - delta))

    xi_grid = np.linspace(0.0, 1.75, 400)
    # Steady-state net profit share F/Y = 1/e - lam * alpha * xi * (e-1)/e
    net_closed = (1.0 / 21.0 - lam * alpha * xi_grid * (20.0 / 21.0)) * 100.0
    net_open = (1.0 / 5.0 - lam * alpha * xi_grid * (4.0 / 5.0)) * 100.0

    # Key calibration checkpoints (verified directly from Euler identity)
    xi_zero_open = (1.0 / 5.0) / (lam * alpha * 4.0 / 5.0)  # 1.0530
    closed_net_1 = (1.0 / 21.0 - lam * alpha * 1.0 * (20.0 / 21.0)) * 100.0  # -17.85%
    open_net_1 = (1.0 / 5.0 - lam * alpha * 1.0 * (4.0 / 5.0)) * 100.0  # +1.01%
    open_net_15 = (1.0 / 5.0 - lam * alpha * 1.5 * (4.0 / 5.0)) * 100.0  # -8.49%

    v_ss_open = (open_net_1 / 100.0) / (1.0 - beta)  # 1.007
    v_coast_open = (1.0 / 5.0) / (1.0 - beta * (1.0 - delta) ** (4.0 / 3.0))  # 4.666
    v_ss_closed = (closed_net_1 / 100.0) / (1.0 - beta)  # -17.849
    v_coast_closed = (1.0 / 21.0) / (1.0 - beta * (1.0 - delta) ** (20.0 / 3.0))  # +0.291

    fig = plt.figure(figsize=(12.8, 4.8))
    fig.patch.set_facecolor(BG)
    gs = GridSpec(2, 2, figure=fig, width_ratios=[1.25, 1.0], height_ratios=[1.0, 1.0], wspace=0.44, hspace=0.52)

    # --- Left Panel: Steady-state F/Y across xi ---
    axL = fig.add_subplot(gs[:, 0])
    axL.set_facecolor(BG)
    axL.axhspan(-39.0, 0.0, color=RED_SOFT, alpha=0.80, zorder=0)
    axL.axhline(0.0, color=INK, lw=1.2, zorder=2)

    axL.plot(xi_grid, net_open, color=BLUE, lw=3.2, label=r"开放经济（$m=5$，毛利 $20.00\%$）", zorder=3)
    axL.plot(xi_grid, net_closed, color=RED, lw=3.2, label=r"封闭经济（$\rho=21$，毛利 $4.76\%$）", zorder=3)

    # Key points
    axL.scatter([xi_zero_open], [0.0], s=78, color=BG, edgecolor=BLUE, lw=2.5, zorder=5)
    axL.plot([xi_zero_open, xi_zero_open], [-39.0, 0.0], color=BLUE, lw=1.2, ls=":", zorder=2)
    axL.annotate(
        f"开放转负临界\nξ = {xi_zero_open:.3f}",
        xy=(xi_zero_open, 0.0),
        xytext=(1.18, 4.2),
        color=BLUE,
        fontsize=10.4,
        fontweight="bold",
        arrowprops=dict(arrowstyle="->", color=BLUE, lw=1.5),
        bbox=dict(boxstyle="round,pad=0.26", facecolor=BLUE_SOFT, edgecolor=BLUE, lw=0.9),
    )

    axL.scatter([1.5], [open_net_15], s=72, color=BLUE, edgecolor=BG, lw=1.6, zorder=5)
    axL.annotate(
        f"开放 ξ=1.5：{open_net_15:.2f}%",
        xy=(1.5, open_net_15),
        xytext=(1.08, -16.8),
        color=BLUE,
        fontsize=10.2,
        fontweight="bold",
        arrowprops=dict(arrowstyle="->", color=BLUE, lw=1.4),
    )

    axL.scatter([1.0], [closed_net_1], s=84, color=RED, edgecolor=BG, lw=1.8, zorder=5)
    axL.annotate(
        f"封闭基准 ξ=1.0：{closed_net_1:.2f}%\n（毛利 4.76% − 数据支出 22.61%）",
        xy=(1.0, closed_net_1),
        xytext=(0.06, -34.2),
        color=RED,
        fontsize=10.2,
        fontweight="bold",
        arrowprops=dict(arrowstyle="->", color=RED, lw=1.6),
        bbox=dict(boxstyle="round,pad=0.28", facecolor=BG, edgecolor=RED, lw=0.9),
    )

    axL.text(0.05, -13.5, "稳态现金净亏损区\n（F < 0）", color=RED, fontsize=10.0, fontweight="bold", alpha=0.82)
    axL.set_xlim(0.0, 1.78)
    axL.set_ylim(-39.0, 24.5)
    axL.set_xlabel(r"数据重要性参数 $\xi$（Table 2 扫描区间）", color=MUTED, fontsize=11.5)
    axL.set_ylabel(r"稳态企业净利润率 $F / Y$（%）", color=MUTED, fontsize=11.5)
    axL.set_title("A. 稳态毛利 vs 数据采购支出（基准 $\\alpha=1/3, \\beta=0.99, \\delta_\\Phi=0.025$）", loc="left", color=NANKAI, fontsize=11.6, fontweight="bold", pad=10)
    axL.tick_params(colors=MUTED, labelsize=10.5)
    for side in ("top", "right"):
        axL.spines[side].set_visible(False)
    for side in ("left", "bottom"):
        axL.spines[side].set_color("#CBD5E1")
    axL.grid(color=GRID, lw=0.85)
    axL.legend(frameon=True, facecolor=BG, edgecolor=GRID, loc="upper right", fontsize=9.8)

    # --- Right Top Panel: Open xi=1 Present Value Comparison ---
    axRT = fig.add_subplot(gs[0, 1])
    axRT.set_facecolor(BG)
    labels_open = ["稳态路径 $V_{\\mathrm{SS}}$\n（按原 FOC 续购）", "永久停购 $V_{\\mathrm{coast}}$\n（$\\varphi_t\\equiv 0$ 吃老本）"]
    vals_open = [v_ss_open, v_coast_open]
    colors_open = [BLUE, RED]
    axRT.barh([1, 0], vals_open, height=0.52, color=colors_open, alpha=0.92, edgecolor="none")
    axRT.set_yticks([1, 0])
    axRT.set_yticklabels(labels_open, color=INK, fontsize=10.2, fontweight="bold")
    axRT.set_xlim(0, 6.6)
    axRT.text(v_ss_open + 0.14, 1, f"{v_ss_open:.3f}", va="center", ha="left", color=BLUE, fontsize=11.8, fontweight="bold")
    axRT.text(
        v_coast_open + 0.14,
        0,
        f"{v_coast_open:.3f}（{v_coast_open / v_ss_open:.2f}×）",
        va="center",
        ha="left",
        color=RED,
        fontsize=11.8,
        fontweight="bold",
    )
    axRT.set_title("B. 开放基准（$m=5, \\xi=1$）企业现值（$Y_{\\mathrm{SS}}=1$）", loc="left", color=NANKAI, fontsize=11.3, fontweight="bold", pad=8)
    axRT.tick_params(axis="x", colors=MUTED, labelsize=10)
    axRT.tick_params(axis="y", length=0, pad=6)
    for side in ("top", "right"):
        axRT.spines[side].set_visible(False)
    for side in ("left", "bottom"):
        axRT.spines[side].set_color("#CBD5E1")
    axRT.grid(axis="x", color=GRID, lw=0.85)

    # --- Right Bottom Panel: Closed xi=1 Present Value Comparison ---
    axRB = fig.add_subplot(gs[1, 1])
    axRB.set_facecolor(BG)
    labels_closed = ["稳态路径 $V_{\\mathrm{SS}}$\n（持续负现金流）", "永久停购 $V_{\\mathrm{coast}}$\n（立即止损转正）"]
    vals_closed = [v_ss_closed, v_coast_closed]
    colors_closed = [RED, GREEN]
    axRB.barh([1, 0], vals_closed, height=0.52, color=colors_closed, alpha=0.92)
    axRB.axvline(0.0, color=INK, lw=1.2)
    axRB.set_yticks([1, 0])
    axRB.set_yticklabels(labels_closed, color=INK, fontsize=10.2, fontweight="bold")
    axRB.set_xlim(-24.0, 9.0)
    axRB.text(v_ss_closed - 0.5, 1, f"{v_ss_closed:.2f}", va="center", ha="right", color=RED, fontsize=11.5, fontweight="bold")
    axRB.text(v_coast_closed + 0.5, 0, f"+{v_coast_closed:.3f}", va="center", ha="left", color=GREEN, fontsize=11.5, fontweight="bold")
    axRB.set_title("C. 封闭基准（$\\rho=21, \\xi=1$）企业现值（$Y_{\\mathrm{SS}}=1$）", loc="left", color=NANKAI, fontsize=11.3, fontweight="bold", pad=8)
    axRB.set_xlabel(r"即使施加采购上限 $\varphi_t \leq \varphi_{\max}$，企业仍严格偏好向下偏离至停购", color=MUTED, fontsize=10.0, labelpad=6)
    axRB.tick_params(axis="x", colors=MUTED, labelsize=10)
    axRB.tick_params(axis="y", length=0, pad=6)
    for side in ("top", "right"):
        axRB.spines[side].set_visible(False)
    for side in ("left", "bottom"):
        axRB.spines[side].set_color("#CBD5E1")
    axRB.grid(axis="x", color=GRID, lw=0.85)

    save_svg(fig, "firm-profit-coasting.svg")


def extract_paper_figures() -> None:
    """Crop high-resolution tables and figures from CCWZ NBER WP 31416 (2025 rev.)."""
    candidates = [
        Path(
            r"E:\cloud-eagle\2026云鹰读书会\14.Chang, Cong, Wang and Zhang(2023) Production, Trade, and Cross-Border Data Flows\research\NBER-w31416-当前版.pdf"
        ),
        ROOT / "build" / "papers" / "core" / "CCWZ-2025-NBER-w31416.pdf",
    ]
    pdf_path = next((p for p in candidates if p.exists()), None)
    if pdf_path is None:
        print("warning: source NBER PDF not found; keeping existing cropped PNGs if present")
        return

    # 1-based page numbers for embedded figures in NBER-w31416-当前版.pdf (50 pages)
    figure_pages = [
        (18, "ccwz-fig1-welfare-levels.png"),
        (19, "ccwz-fig2-welfare-gains.png"),
        (21, "ccwz-fig3-welfare-decomp.png"),
        (24, "ccwz-fig4-asymmetric-gaps.png"),
        (25, "ccwz-fig5-optimal-policy.png"),
        (26, "ccwz-fig6-policy-welfare.png"),
        (28, "ccwz-fig7-irf-productivity.png"),
        (30, "ccwz-fig8-irf-privacy.png"),
        (31, "ccwz-fig9-irf-datacost.png"),
        (32, "ccwz-fig10-irf-asymmetric.png"),
        (34, "ccwz-fig11-irf-depreciation.png"),
    ]

    with fitz.open(pdf_path) as doc:
        # Table 1 (PDF page 17; printed p. 15) — clean table crop (and backward-compat alias)
        p17 = doc[16]
        t1_rect = fitz.Rect(58, 60, 554, 368)
        pix = p17.get_pixmap(matrix=fitz.Matrix(3.0, 3.0), clip=t1_rect, alpha=False)
        img_t1 = trim_white(Image.frombytes("RGB", [pix.width, pix.height], pix.samples), pad=14)
        img_t1.save(SOURCE / "ccwz-table1-calibration.png", format="PNG", optimize=True)
        img_t1.save(SOURCE / "ccwz-calibration-table.png", format="PNG", optimize=True)

        # Table 2 (PDF page 23; printed p. 21) — clean table crop
        p23 = doc[22]
        t2_rect = fitz.Rect(58, 60, 554, 370)
        pix = p23.get_pixmap(matrix=fitz.Matrix(3.0, 3.0), clip=t2_rect, alpha=False)
        img_t2 = trim_white(Image.frombytes("RGB", [pix.width, pix.height], pix.samples), pad=14)
        img_t2.save(SOURCE / "ccwz-table2-intervals.png", format="PNG", optimize=True)

        # Figures 1–11: render exact image bounding box at high resolution and trim outer white margin
        for pno, filename in figure_pages:
            page = doc[pno - 1]
            infos = page.get_image_info(xrefs=True)
            if not infos:
                print(f"warning: no embedded image found on page {pno} for {filename}")
                continue
            # Pick the largest embedded figure on the page
            best = max(infos, key=lambda info: (info["bbox"][2] - info["bbox"][0]) * (info["bbox"][3] - info["bbox"][1]))
            x0, y0, x1, y1 = best["bbox"]
            clip = fitz.Rect(max(0, x0 - 2), max(0, y0 - 2), min(page.rect.width, x1 + 2), min(page.rect.height, y1 + 2))
            pix = page.get_pixmap(matrix=fitz.Matrix(3.2, 3.2), clip=clip, alpha=False)
            img = trim_white(Image.frombytes("RGB", [pix.width, pix.height], pix.samples), pad=12, max_width=2000)
            img.save(SOURCE / filename, format="PNG", optimize=True)
            print(f"cropped p.{pno} -> {filename} ({img.size[0]}x{img.size[1]})")


def build_paradigm_matrix() -> None:
    """SVG 5: Cross-border data economics modeling paradigm map (well-posed vs unbounded)."""
    svg = """<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 1000 435" width="1000" height="435">
  <defs>
    <style>
      .t { font-family: "Microsoft YaHei", "Noto Sans SC", "PingFang SC", sans-serif; }
      .axis { font-size: 13px; font-weight: 700; fill: #4B5563; }
      .zone { font-size: 13px; font-weight: 800; letter-spacing: 0.02em; }
      .card-t { font-size: 13.5px; font-weight: 800; fill: #1F2937; }
      .card-s { font-size: 11px; font-weight: 500; fill: #4B5563; }
      .sub { font-size: 11.5px; font-weight: 600; fill: #6B7280; }
    </style>
    <marker id="arr-axis" markerUnits="userSpaceOnUse" markerWidth="10" markerHeight="10" refX="8" refY="5" orient="auto">
      <path d="M0,1 L9,5 L0,9 Z" fill="#64748B"/>
    </marker>
    <marker id="arr-green" markerUnits="userSpaceOnUse" markerWidth="12" markerHeight="12" refX="10" refY="6" orient="auto">
      <path d="M0,1 L11,6 L0,11 Z" fill="#1B6B46"/>
    </marker>
  </defs>

  <rect x="0" y="0" width="1000" height="435" fill="#FFFFFF"/>

  <!-- Background Regions -->
  <!-- Well-posed upper zone -->
  <rect x="74" y="20" width="896" height="252" rx="12" fill="#F5FBF7" stroke="#B7DEC9" stroke-width="1.3"/>
  <text x="92" y="42" class="t zone" fill="#1B6B46">良定有限最优区（满足二阶条件：参数凹性 / 信息预测饱和 / 外部规模 / 自由进入）</text>

  <!-- Unbounded lower danger zone -->
  <rect x="74" y="286" width="896" height="104" rx="12" fill="#FDF2F2" stroke="#F2C4C0" stroke-width="1.3"/>
  <text x="92" y="324" class="t zone" fill="#B42318">超线性无界区（θ = α·ξ·(e−1) &gt; 1）</text>
  <text x="92" y="348" class="t card-s" fill="#991B1B">原 FOC 正根为严格极小点，停购严格占优</text>
  <text x="92" y="368" class="t card-s" fill="#991B1B">线性价格无法压制尾部，稳态现值深度失真</text>

  <!-- Threshold dashed divider -->
  <line x1="74" y1="279" x2="970" y2="279" stroke="#B42318" stroke-width="1.5" stroke-dasharray="6 5"/>
  <rect x="786" y="268" width="170" height="22" rx="11" fill="#FFFFFF" stroke="#B42318" stroke-width="1"/>
  <text x="871" y="283" text-anchor="middle" class="t" font-size="11" font-weight="800" fill="#B42318">凹性临界线 θ = 1</text>

  <!-- Vertical subtle column split: Closed/Single vs Two/Multi-country -->
  <line x1="398" y1="52" x2="398" y2="386" stroke="#CBD5E1" stroke-width="1.2" stroke-dasharray="4 4"/>
  <text x="236" y="64" text-anchor="middle" class="t sub">封闭经济 / 单国增长与信息模型</text>
  <text x="684" y="64" text-anchor="middle" class="t sub">两国 / 多国跨境数据贸易与政策博弈模型</text>

  <!-- Axes -->
  <line x1="60" y1="398" x2="60" y2="26" stroke="#64748B" stroke-width="2" marker-end="url(#arr-axis)"/>
  <line x1="60" y1="398" x2="964" y2="398" stroke="#64748B" stroke-width="2" marker-end="url(#arr-axis)"/>
  <text x="28" y="212" text-anchor="middle" class="t axis" transform="rotate(-90 28 212)">企业最优化良定性</text>
  <text x="515" y="424" text-anchor="middle" class="t axis">模型空间维度：封闭单国  →  两国一般均衡  →  多国量化与政策协调</text>

  <!-- Left Upper: Closed / Single-country Well-Posed Papers -->
  <g transform="translate(92, 82)">
    <rect width="286" height="52" rx="9" fill="#FFFFFF" stroke="#1E4E8C" stroke-width="1.5"/>
    <rect width="5" height="52" rx="2.5" fill="#1E4E8C"/>
    <text x="16" y="22" class="t card-t" fill="#1E4E8C">Jones &amp; Tonetti (2020, AER)</text>
    <text x="16" y="40" class="t card-s">明确施加 η &lt; 1/σ（Fn. 2）保证企业有限最优</text>
  </g>

  <g transform="translate(92, 146)">
    <rect width="286" height="52" rx="9" fill="#FFFFFF" stroke="#1E4E8C" stroke-width="1.5"/>
    <rect width="5" height="52" rx="2.5" fill="#1E4E8C"/>
    <text x="16" y="22" class="t card-t" fill="#1E4E8C">Cong et al. (2022, JEDC)</text>
    <text x="16" y="40" class="t card-s">Prop. 3.2 显式约束 η(γ−1) &lt; 1 防止利润发散</text>
  </g>

  <g transform="translate(92, 210)">
    <rect width="286" height="52" rx="9" fill="#FFFFFF" stroke="#0F766E" stroke-width="1.5"/>
    <rect width="5" height="52" rx="2.5" fill="#0F766E"/>
    <text x="16" y="22" class="t card-t" fill="#0F766E">Farboodi &amp; Veldkamp (2026, ReStud)</text>
    <text x="16" y="40" class="t card-s">Kalman 预测误差下界令信息收益天然饱和</text>
  </g>

  <!-- Center-Right Upper: Repaired CCWZ + Open/Multi-country Literature -->
  <!-- Repaired CCWZ (target of green arrow) -->
  <g transform="translate(418, 178)">
    <rect width="248" height="80" rx="10" fill="#EEF7F2" stroke="#1B6B46" stroke-width="2.2"/>
    <text x="14" y="24" class="t card-t" fill="#1B6B46">修复后 CCWZ 基准（本文方案）</text>
    <text x="14" y="44" class="t card-s">① 有界服务 g(Φ) / CRS 份额 / 许可合同</text>
    <text x="14" y="62" class="t card-s">② 标准 GM 嵌套 + 壁垒入账 + B=0 闭合</text>
  </g>

  <!-- CCWZ Original in Red Danger Zone -->
  <g transform="translate(418, 318)">
    <rect width="248" height="60" rx="10" fill="#FFFFFF" stroke="#B42318" stroke-width="2.2"/>
    <text x="14" y="24" class="t card-t" fill="#B42318">CCWZ (2023 / 2025 原版)</text>
    <text x="14" y="44" class="t card-s">封闭 θ=20/3（净利 −17.85%）；开放 θ=4/3</text>
  </g>

  <!-- Green repair arrow from original CCWZ up to Repaired CCWZ -->
  <line x1="542" y1="316" x2="542" y2="262" stroke="#1B6B46" stroke-width="3.6" marker-end="url(#arr-green)"/>
  <rect x="551" y="280" width="90" height="22" rx="11" fill="#1B6B46"/>
  <text x="596" y="295" text-anchor="middle" class="t" font-size="11" font-weight="800" fill="#FFFFFF">逐项修复</text>

  <!-- Top-Middle: Dubus et al. -->
  <g transform="translate(418, 82)">
    <rect width="248" height="76" rx="9" fill="#FFFFFF" stroke="#6E1B57" stroke-width="1.6"/>
    <rect width="5" height="76" rx="2.5" fill="#6E1B57"/>
    <text x="16" y="23" class="t card-t" fill="#6E1B57">Dubus et al. (2026, WP)</text>
    <text x="16" y="42" class="t card-s">连续开放度 + 需求侧网络效应</text>
    <text x="16" y="59" class="t card-s">自由进入闭合与战略协调博弈</text>
  </g>

  <!-- Far Right: Multi-country Quantitative & Growth Papers -->
  <g transform="translate(686, 82)">
    <rect width="268" height="52" rx="9" fill="#FFFFFF" stroke="#6E1B57" stroke-width="1.6"/>
    <rect width="5" height="52" rx="2.5" fill="#6E1B57"/>
    <text x="16" y="22" class="t card-t" fill="#6E1B57">王永进等 (2025,《金融研究》)</text>
    <text x="16" y="40" class="t card-s">38 国 Caliendo–Parro 量化；行业外部规模</text>
  </g>

  <g transform="translate(686, 146)">
    <rect width="268" height="52" rx="9" fill="#FFFFFF" stroke="#0F766E" stroke-width="1.6"/>
    <rect width="5" height="52" rx="2.5" fill="#0F766E"/>
    <text x="16" y="22" class="t card-t" fill="#0F766E">Lee (2025, KIEP WP)</text>
    <text x="16" y="40" class="t card-s">多国数据进入研发部门内生增长（独立相邻）</text>
  </g>

  <g transform="translate(686, 210)">
    <rect width="268" height="52" rx="9" fill="#FFFFFF" stroke="#1E4E8C" stroke-width="1.6"/>
    <rect width="5" height="52" rx="2.5" fill="#1E4E8C"/>
    <text x="16" y="22" class="t card-t" fill="#1E4E8C">王立勇、常清等 (2026,《经济研究》)</text>
    <text x="16" y="40" class="t card-s">CCWZ 团队延续：双重非竞争多国增长与实证</text>
  </g>
</svg>
"""
    (OUT / "paradigm-matrix.svg").write_text(svg.strip() + "\n", encoding="utf-8")


def build_extension_routes() -> None:
    """SVG 6: Repaired CCWZ core branching into three modular extension routes."""
    svg = """<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 1080 415" width="1080" height="415">
  <defs>
    <style>
      .t { font-family: "Microsoft YaHei", "Noto Sans SC", "PingFang SC", sans-serif; }
      .hd { font-size: 14.5px; font-weight: 800; fill: #FFFFFF; }
      .b-t { font-size: 13px; font-weight: 800; fill: #1F2937; }
      .b-s { font-size: 11.6px; font-weight: 500; fill: #374151; }
      .eq { font-size: 11.8px; font-weight: 700; }
      .tag { font-size: 11.2px; font-weight: 700; }
    </style>
    <marker id="ar-blue" markerUnits="userSpaceOnUse" markerWidth="11" markerHeight="10" refX="9" refY="5" orient="auto">
      <path d="M0,1 L10,5 L0,9 Z" fill="#1E4E8C"/>
    </marker>
    <marker id="ar-teal" markerUnits="userSpaceOnUse" markerWidth="11" markerHeight="10" refX="9" refY="5" orient="auto">
      <path d="M0,1 L10,5 L0,9 Z" fill="#0F766E"/>
    </marker>
    <marker id="ar-nankai" markerUnits="userSpaceOnUse" markerWidth="11" markerHeight="10" refX="9" refY="5" orient="auto">
      <path d="M0,1 L10,5 L0,9 Z" fill="#6E1B57"/>
    </marker>
  </defs>

  <rect x="0" y="0" width="1080" height="415" fill="#FFFFFF"/>

  <!-- Left Core Pillar: Repaired CCWZ Foundation -->
  <g transform="translate(18, 22)">
    <rect width="318" height="370" rx="14" fill="#F5FBF7" stroke="#1B6B46" stroke-width="2.2"/>
    <path d="M0,14 Q0,0 14,0 L304,0 Q318,0 318,14 L318,46 L0,46 Z" fill="#1B6B46"/>
    <text x="159" y="29" text-anchor="middle" class="t hd">修复后 CCWZ 良定基准底座</text>

    <g transform="translate(16, 62)">
      <rect width="286" height="64" rx="8" fill="#FFFFFF" stroke="#B7DEC9" stroke-width="1.2"/>
      <text x="12" y="22" class="t b-t" fill="#1B6B46">① 企业动态有限最优闭合</text>
      <text x="12" y="41" class="t b-s">有界服务 g(Φ) / CRS 份额 / 许可合同</text>
      <text x="12" y="56" class="t b-s">消除尾部发散与停购占优（V_coast &gt; V_SS）</text>
    </g>

    <g transform="translate(16, 136)">
      <rect width="286" height="64" rx="8" fill="#FFFFFF" stroke="#B7DEC9" stroke-width="1.2"/>
      <text x="12" y="22" class="t b-t" fill="#1B6B46">② 统一贸易弹性与加成</text>
      <text x="12" y="41" class="t b-s">恢复标准 Galí–Monacelli 嵌套结构</text>
      <text x="12" y="56" class="t b-s">或采用严格 Atkeson–Burstein 可变加成</text>
    </g>

    <g transform="translate(16, 210)">
      <rect width="286" height="64" rx="8" fill="#FFFFFF" stroke="#B7DEC9" stroke-width="1.2"/>
      <text x="12" y="22" class="t b-t" fill="#1B6B46">③ 补齐壁垒楔子宏观入账</text>
      <text x="12" y="41" class="t b-s">关税返还 T_t / 真实冰山 / 合规资源投入</text>
      <text x="12" y="56" class="t b-s">重算商品壁垒与数据壁垒最优政策组合</text>
    </g>

    <g transform="translate(16, 284)">
      <rect width="286" height="68" rx="8" fill="#FFFFFF" stroke="#B7DEC9" stroke-width="1.2"/>
      <text x="12" y="22" class="t b-t" fill="#1B6B46">④ 不对称风险分担与局部修正</text>
      <text x="12" y="41" class="t b-s">贸易平衡 B=0 或内生 Pareto 权重闭合</text>
      <text x="12" y="57" class="t b-s">随机 Euler 联合期望 + 禁流 CES 归一化</text>
    </g>
  </g>

  <!-- Smooth Curved Branching Arrows -->
  <path d="M336,155 C382,155 376,74 426,74" fill="none" stroke="#1E4E8C" stroke-width="3.2" marker-end="url(#ar-blue)"/>
  <path d="M336,207 L426,207" fill="none" stroke="#0F766E" stroke-width="3.2" marker-end="url(#ar-teal)"/>
  <path d="M336,260 C382,260 376,340 426,340" fill="none" stroke="#6E1B57" stroke-width="3.2" marker-end="url(#ar-nankai)"/>

  <!-- Route A Card -->
  <g transform="translate(432, 18)">
    <rect width="630" height="114" rx="12" fill="#F3F6FA" stroke="#1E4E8C" stroke-width="1.8"/>
    <path d="M0,12 Q0,0 12,0 L618,0 Q630,0 630,12 L630,34 L0,34 Z" fill="#1E4E8C"/>
    <text x="16" y="22" class="t hd">路线 A · 安全保护、连续出口许可与固定合规成本（治理与制度边际）</text>
    <text x="16" y="56" class="t eq" fill="#1E4E8C">新增机制：出口比例 x ∈ [0,1] · 安全投入 e（Lambert W 闭式解）· 固定合规成本 F·1{x&gt;0}</text>
    <text x="16" y="77" class="t b-s">隐私损失由二元开关改为连续项 ΠπD²[1 + b·x²·e^(−se)]，并由政府总额税与资源约束闭合。</text>
    <text x="16" y="99" class="t tag" fill="#1E4E8C">可检验预测：降 F 拉动开通广延边际，降单位摩擦拉动集约边际；有效安全技术可同步降风险、增流动。</text>
  </g>

  <!-- Route B Card -->
  <g transform="translate(432, 150)">
    <rect width="630" height="114" rx="12" fill="#EEF8F6" stroke="#0F766E" stroke-width="1.8"/>
    <path d="M0,12 Q0,0 12,0 L618,0 Q630,0 630,12 L630,34 L0,34 Z" fill="#0F766E"/>
    <text x="16" y="22" class="t hd">路线 B · 有效数据质量、收益饱和与算力互补（信息生产与技术边际）</text>
    <text x="16" y="56" class="t eq" fill="#0F766E">新增机制：质量折算 z_F = υ_F·φ_F · 有界乘数 exp[ζ·Φ/(k₀+Φ)·M/(m₀+M)] &lt; e^ζ</text>
    <text x="16" y="77" class="t b-s">区分物理字节与有效信息（ω&lt;1 时提质可减物理流量）；数据与算力对数互补（∂²ln T / ∂Φ∂M &gt; 0）。</text>
    <text x="16" y="99" class="t tag" fill="#0F766E">可检验预测：算力薄弱经济体获低价跨境数据仍难释放全额收益；数据开放效应随初始算力与适配度分化。</text>
  </g>

  <!-- Route C Card -->
  <g transform="translate(432, 282)">
    <rect width="630" height="114" rx="12" fill="#F7F2F6" stroke="#6E1B57" stroke-width="1.8"/>
    <path d="M0,12 Q0,0 12,0 L618,0 Q630,0 630,12 L630,34 L0,34 Z" fill="#6E1B57"/>
    <text x="16" y="22" class="t hd">路线 C · 训练研发与内生利用能力积累（长期吸收与追赶边际）</text>
    <text x="16" y="56" class="t eq" fill="#6E1B57">新增机制：研发投入 R_t · 能力状态 H_{t+1} = (1−δ_H)H_t + ζ_H·R_t^a·Φ_t^(1−a) · 双 Euler 方程</text>
    <text x="16" y="77" class="t b-s">数据同步服务生产与能力训练（数据 Euler 增训练回报项）；结合有界服务或凹性条件 (αξ+ν)(ρ−1)&lt;1。</text>
    <text x="16" y="99" class="t tag" fill="#6E1B57">可检验预测：稳态能力比 H/Φ 由训练效率 ζ_H 与折旧 δ_H 决定，数据开放与算法研发呈现动态互补。</text>
  </g>
</svg>
"""
    (OUT / "extension-routes.svg").write_text(svg.strip() + "\n", encoding="utf-8")


def main() -> None:
    extract_nankai_logo()
    build_table2_intervals()
    build_bounded_service()
    build_theta_regimes()
    build_firm_profit_coasting()
    build_paradigm_matrix()
    build_extension_routes()
    extract_paper_figures()
    print(f"built all presentation assets in {OUT}")


if __name__ == "__main__":
    main()
