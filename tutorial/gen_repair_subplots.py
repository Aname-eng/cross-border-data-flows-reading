"""Generate 5 overview figures, 2 shock Sankeys, and 16 magnified individual subplots (300 DPI)
for the CCWZ repaired & micro-calibrated open-economy supplement PDF."""
from __future__ import annotations

import json
import shutil
from pathlib import Path
import numpy as np
import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt
from matplotlib.colors import LinearSegmentedColormap
from scipy.interpolate import RectBivariateSpline

TUTORIAL_DIR = Path(__file__).resolve().parent
REPO_ROOT = TUTORIAL_DIR.parent
CALIB_JSON = REPO_ROOT / "research" / "sim_micro_calibrated_results.json"

SRC_PPT_FIGS = Path(
    r"C:\Users\david\.gemini\antigravity\brain\71c4c6e5-5527-4a3c-8c09-3f52f7a22b50\scratch\fig_assets"
)
SRC_SANKEY_FIGS = Path(
    r"C:\Users\david\.gemini\antigravity\brain\71c4c6e5-5527-4a3c-8c09-3f52f7a22b50\scratch\sankey_assets"
)
OUT_REPAIR = TUTORIAL_DIR / "figures" / "repair"
OUT_SUB = OUT_REPAIR / "subplots"
OUT_REPAIR.mkdir(parents=True, exist_ok=True)
OUT_SUB.mkdir(parents=True, exist_ok=True)


def _parula_cmap():
    colors = [
        "#352a87",
        "#1f52d3",
        "#0683e0",
        "#08a8c7",
        "#25be97",
        "#78cb68",
        "#c9c538",
        "#f9fb0e",
    ]
    return LinearSegmentedColormap.from_list("parula_ccwz", colors, N=256)


def copy_overview_figures() -> None:
    mapping_figs = {
        "diag_4fix_macro_gap.png": "rdiag1_full.png",
        "diag_4fix_flat_dD.png": "rdiag2_full.png",
        "cal_fig1_welfare_division.png": "rcal1_full.png",
        "cal_fig2_policy_surfaces.png": "rcal2_full.png",
        "cal_fig3_dynamic_irf.png": "rcal3_full.png",
    }
    for src_name, dst_name in mapping_figs.items():
        shutil.copyfile(SRC_PPT_FIGS / src_name, OUT_REPAIR / dst_name)
        print(f"Copied overview: {dst_name}")

    for s_name in ("sankey_repaired_shock_A.png", "sankey_repaired_shock_f.png"):
        shutil.copyfile(SRC_SANKEY_FIGS / s_name, OUT_REPAIR / s_name)
        print(f"Copied sankey: {s_name}")


def generate_all_subplots() -> None:
    data = json.loads(CALIB_JSON.read_text(encoding="utf-8"))
    d4 = data["four_fix_diagnostics"]
    cs = data["calibrated_steady_state"]
    pg = data["calibrated_policy_game"]
    dyn = data["calibrated_dynamics"]

    plt.rcParams["font.sans-serif"] = ["Microsoft YaHei", "SimHei"]
    plt.rcParams["axes.unicode_minus"] = False

    # =========================================================================
    # Group 1 (3 subplots): Residual gaps after 4 fixes & parameter falsification
    # =========================================================================
    # rsub1_01: Prohibitive tariff limit failure (-0.522%) & +28.17% vs calibrated (+6.08% -> 0.0000%)
    fig, ax = plt.subplots(figsize=(6.4, 4.7), dpi=300)
    fig.patch.set_facecolor("white")
    dP_g = np.array(d4["prohib_tariff_scan"]["dP_grid"], dtype=float)
    ce_4fix = np.array(d4["prohib_tariff_scan"]["ce_vs_closed_pct"], dtype=float)
    ce_cal = np.array(cs["prohib_tariff_scan"]["ce_vs_closed_pct"], dtype=float)
    ax.axhspan(1.8, 8.3, color="#ecfdf5", alpha=0.85, label="大国贸易增益经验区间（1.8%–8.3%, ACR/CRC）")
    ax.axhline(0.0, color="#475569", linestyle="--", linewidth=1.2, label="封闭稳态基线 0.00%")
    ax.plot(dP_g, ce_4fix, "o-", color="#b91c1c", linewidth=2.4, markersize=5.0, label="仅四项修正：+28.17% → 断层 −0.522%")
    ax.plot(dP_g, ce_cal, "s--", color="#0f766e", linewidth=2.3, markersize=4.8, label="微调二校准：+6.08% → 零误差归零")
    ax.scatter([1.0], [ce_4fix[0]], s=72, color="#6E1B57", zorder=6)
    ax.annotate(
        "仅四修零关税起点 +28.17%\n（进口比 50.0% vs 中美 14%–17%）",
        xy=(1.0, ce_4fix[0]), xytext=(6.0, 15.8),
        fontsize=8.6, fontweight="bold", color="#6E1B57",
        arrowprops=dict(arrowstyle="->", color="#6E1B57", lw=1.3),
        bbox=dict(boxstyle="round,pad=0.3", fc="#f7eef5", ec="#6E1B57", lw=0.9),
    )
    ax.annotate(
        "仅四修极限 ($d_P=60$) 停在 −0.522%\n微调二同构权重归零 (0.0000%)",
        xy=(60.0, ce_4fix[-1]), xytext=(21.5, -7.8),
        fontsize=8.8, fontweight="bold", color="#b91c1c",
        arrowprops=dict(arrowstyle="->", color="#b91c1c", lw=1.3),
        bbox=dict(boxstyle="round,pad=0.3", fc="#fef2f2", ec="#b91c1c", lw=0.9),
    )
    ax.set_xlabel("双边商品进口关税水平 $d_P = d_P^*$", fontsize=10.6, fontweight="bold")
    ax.set_ylabel("相对封闭稳态的消费等价福利（%）", fontsize=10.6, fontweight="bold")
    ax.set_title("(a) 50% 进口占比、+28.17% 增益与 −0.52% 禁流断层", fontsize=11.4, fontweight="bold", color="#6E1B57", pad=8)
    ax.set_ylim(-10.0, 31.5)
    ax.set_xlim(0.0, 62.0)
    ax.grid(True, linestyle="--", alpha=0.35)
    ax.spines["top"].set_visible(False)
    ax.spines["right"].set_visible(False)
    ax.legend(loc="upper right", fontsize=8.1, frameon=True, facecolor="white", edgecolor="#d9b8cf")
    plt.tight_layout(pad=1.0)
    fig.savefig(OUT_SUB / "rsub1_01.png", dpi=300, facecolor="white")
    plt.close(fig)

    # rsub1_02: Unilateral data outflow anomaly (+0.162% on [0, 1.44])
    fig, ax = plt.subplots(figsize=(6.4, 4.7), dpi=300)
    fig.patch.set_facecolor("white")
    xis_d = np.array(d4["fimp_vs_goods_curve"]["xis"], dtype=float)
    fh = np.array(d4["fimp_vs_goods_curve"]["ce_H_pct"], dtype=float)
    ff = np.array(d4["fimp_vs_goods_curve"]["ce_F_pct"], dtype=float)
    ax.axhline(0.0, color="#475569", linestyle="--", linewidth=1.2, label="仅商品贸易基准 0.00%")
    ax.axvspan(0.0, 1.44, color="#fef2f2", alpha=0.65, label="单向送出反常净赚区间 $\\xi \\in [0, 1.44]$")
    ax.plot(xis_d, fh, color="#b91c1c", linewidth=2.5, label="本国 H（仅单向输出原始数据）")
    ax.plot(xis_d, ff, color="#0f766e", linestyle="-.", linewidth=2.4, label="外国 F（单向吸收工作数据）")
    ax.scatter([1.0], [fh[20]], s=68, color="#b91c1c", zorder=6)
    ax.annotate(
        "对称点 $\\xi=1$: +0.162%\n（50%进口放大海外降价）",
        xy=(1.0, fh[20]), xytext=(0.14, 0.56),
        fontsize=8.8, fontweight="bold", color="#b91c1c",
        arrowprops=dict(arrowstyle="->", color="#b91c1c", lw=1.3),
        bbox=dict(boxstyle="round,pad=0.3", fc="white", ec="#b91c1c", lw=0.9),
    )
    ax.set_xlabel("本国数据重要度 $\\xi$（固定 $\\xi^* = 1.0$）", fontsize=10.6, fontweight="bold")
    ax.set_ylabel("相对“仅商品贸易”的福利净变化（%）", fontsize=10.6, fontweight="bold")
    ax.set_title("(b) 单向数据外流（不进口外国数据）下的净福利偏差", fontsize=11.4, fontweight="bold", color="#6E1B57", pad=8)
    ax.set_xlim(0.0, 1.75)
    ax.set_ylim(-0.22, 1.15)
    ax.grid(True, linestyle="--", alpha=0.35)
    ax.spines["top"].set_visible(False)
    ax.spines["right"].set_visible(False)
    ax.legend(loc="upper right", fontsize=8.1, frameon=True, facecolor="white", edgecolor="#d9b8cf")
    plt.tight_layout(pad=1.0)
    fig.savefig(OUT_SUB / "rsub1_02.png", dpi=300, facecolor="white")
    plt.close(fig)

    # rsub1_03: Monotonically declining welfare wrt d_D across constant b in {1, 4, 12}
    fig, ax = plt.subplots(figsize=(6.4, 4.7), dpi=300)
    fig.patch.set_facecolor("white")
    dd_grid = np.array(d4["dD_grid"], dtype=float)
    for bk, (col, ls) in {"b=1": ("#6E1B57", "-"), "b=4": ("#0f766e", "--"), "b=12": ("#b91c1c", "-.")}.items():
        ax.plot(dd_grid, d4["dD_curves_by_b"][bk], color=col, linestyle=ls, linewidth=2.5, label=f"外生常数隐私参数 ${bk}$")
    ax.axhline(0.0, color="#64748b", linestyle=":", linewidth=1.1)
    ax.scatter([1.0], [0.0], s=100, color="#b91c1c", zorder=6)
    ax.annotate(
        "角点锁死在 $d_D^{\\mathrm{NE}} = 1.000$\n调高常数 $b$ 反而令下滑更陡",
        xy=(1.02, -0.02), xytext=(1.40, -0.11),
        fontsize=9.0, fontweight="bold", color="#b91c1c",
        arrowprops=dict(arrowstyle="->", color="#b91c1c", lw=1.3),
        bbox=dict(boxstyle="round,pad=0.32", fc="#fef2f2", ec="#b91c1c", lw=0.9),
    )
    ax.set_xlabel("本国数据出境壁垒 $d_D$（给定 $d_P=1, d_D^*=1$）", fontsize=10.6, fontweight="bold")
    ax.set_ylabel("相对自由流动（$d_D=1$）的消费等价变化（%）", fontsize=10.2, fontweight="bold")
    ax.set_title("(c) 外生常数 $b$ 下福利单调下降（合意壁垒锁死 1.00）", fontsize=11.2, fontweight="bold", color="#6E1B57", pad=8)
    ax.set_xlim(0.98, 2.40)
    ax.grid(True, linestyle="--", alpha=0.35)
    ax.spines["top"].set_visible(False)
    ax.spines["right"].set_visible(False)
    ax.legend(loc="lower left", fontsize=8.8, frameon=True, facecolor="white", edgecolor="#d9b8cf")
    plt.tight_layout(pad=1.0)
    fig.savefig(OUT_SUB / "rsub1_03.png", dpi=300, facecolor="white")
    plt.close(fig)

    # =========================================================================
    # Group 2 (4 subplots): Calibrated welfare, unilateral loss vs bilateral gain, profit & weight
    # =========================================================================
    xis_c = np.array(cs["xis"], dtype=float)
    cc = cs["curves"]

    # rsub2_01: Total welfare vs Closed (+6.08% goods, +6.76% open free) inside empirical band
    fig, ax = plt.subplots(figsize=(6.4, 4.7), dpi=300)
    fig.patch.set_facecolor("white")
    ax.axhspan(1.8, 8.3, color="#ecfdf5", alpha=0.75, label="大国贸易增益经验带（1.8%–8.3%）")
    ax.plot(xis_c, cc["goods_only"]["ce_H_vs_closed_pct"], color="#64748b", linestyle=":", linewidth=2.2, label="仅商品贸易（本国 H，对称 +6.08%）")
    ax.plot(xis_c, cc["goods_only"]["ce_F_vs_closed_pct"], color="#94a3b8", linestyle="-.", linewidth=2.0, label="仅商品贸易（外国 F）")
    ax.plot(xis_c, cc["open_dDs_1.0"]["ce_H_vs_closed_pct"], color="#6E1B57", linewidth=2.6, label="双向自由开放（本国 H，对称 +6.76%）")
    ax.plot(xis_c, cc["open_dDs_1.0"]["ce_F_vs_closed_pct"], color="#0f766e", linewidth=2.5, label="双向自由开放（外国 F）")
    ax.plot(xis_c, cc["open_dDs_1.5"]["ce_H_vs_closed_pct"], color="#c026d3", linestyle="--", linewidth=1.9, label="壁垒 $d_D^*=1.5$（本国 H）")
    ax.set_xlabel("本国数据重要度 $\\xi$（固定 $\\xi^* = 1.0$）", fontsize=10.6, fontweight="bold")
    ax.set_ylabel("相对封闭稳态的消费等价福利（%）", fontsize=10.6, fontweight="bold")
    ax.set_title("(a) 贸易总福利回归现实区间且全区双赢", fontsize=11.6, fontweight="bold", color="#6E1B57", pad=8)
    ax.set_xlim(0.0, 1.75)
    ax.set_ylim(0.5, 11.2)
    ax.grid(True, linestyle="--", alpha=0.35)
    ax.spines["top"].set_visible(False)
    ax.spines["right"].set_visible(False)
    ax.legend(loc="upper left", ncol=2, fontsize=7.3, frameon=True, facecolor="white", edgecolor="#d9b8cf")
    plt.tight_layout(pad=1.0)
    fig.savefig(OUT_SUB / "rsub2_01.png", dpi=300, facecolor="white")
    plt.close(fig)

    # rsub2_02: Unilateral outflow (-0.084%) vs Bilateral open (+0.635%) relative to goods-only
    fig, ax = plt.subplots(figsize=(6.4, 4.7), dpi=300)
    fig.patch.set_facecolor("white")
    ax.axhline(0.0, color="#475569", linestyle="--", linewidth=1.2)
    ax.plot(xis_c, cc["unilateral_F_imp"]["ce_H_vs_goods_pct"], color="#b91c1c", linestyle="-.", linewidth=2.4, label="单向输出数据（本国 H，对称 −0.084%）")
    ax.plot(xis_c, cc["open_dDs_1.0"]["ce_H_vs_goods_pct"], color="#6E1B57", linewidth=2.6, label="双向开放自由流动（本国 H，+0.635%）")
    ax.plot(xis_c, cc["open_dDs_1.5"]["ce_H_vs_goods_pct"], color="#0f766e", linestyle="--", linewidth=2.2, label="双向开放 $d_D^*=1.5$（本国 H）")
    ax.plot(xis_c, cc["open_dDs_2.0"]["ce_H_vs_goods_pct"], color="#ea580c", linestyle=":", linewidth=2.2, label="双向开放 $d_D^*=2.0$（本国 H）")
    ax.scatter([1.0], [cc["unilateral_F_imp"]["ce_H_vs_goods_pct"][20]], s=55, color="#b91c1c", zorder=6)
    ax.scatter([1.0], [cc["open_dDs_1.0"]["ce_H_vs_goods_pct"][20]], s=55, color="#6E1B57", zorder=6)
    ax.set_xlabel("本国数据重要度 $\\xi$（固定 $\\xi^* = 1.0$）", fontsize=10.6, fontweight="bold")
    ax.set_ylabel("相对“仅商品贸易”的福利净变化（%）", fontsize=10.6, fontweight="bold")
    ax.set_title("(b) 单向外流翻转为净损，双向互惠显著增效", fontsize=11.4, fontweight="bold", color="#6E1B57", pad=8)
    ax.set_xlim(0.0, 1.75)
    ax.grid(True, linestyle="--", alpha=0.35)
    ax.spines["top"].set_visible(False)
    ax.spines["right"].set_visible(False)
    ax.legend(loc="upper left", fontsize=8.0, frameon=True, facecolor="white", edgecolor="#d9b8cf")
    plt.tight_layout(pad=1.0)
    fig.savefig(OUT_SUB / "rsub2_02.png", dpi=300, facecolor="white")
    plt.close(fig)

    # rsub2_03: Positive firm profit ratio F/Rev & local elasticity eps_g
    fig, ax = plt.subplots(figsize=(6.4, 4.7), dpi=300)
    fig.patch.set_facecolor("white")
    ax_r = ax.twinx()
    l1 = ax.plot(xis_c, cc["open_dDs_1.0"]["epsH"], color="#6E1B57", linewidth=2.6, label="局部数据弹性 $\\varepsilon_g(\\bar{\\Phi})$")
    l2 = ax_r.plot(xis_c, cc["open_dDs_1.0"]["F_over_Rev_H_pct"], color="#0f766e", linestyle="--", linewidth=2.5, label="企业现金净利润占比 $F/\\mathrm{Rev}$（%）")
    ax.set_xlabel("本国数据重要度 $\\xi$（固定 $\\xi^* = 1.0$）", fontsize=10.6, fontweight="bold")
    ax.set_ylabel("状态依赖局部数据弹性 $\\varepsilon_g(\\bar{\\Phi})$", fontsize=10.4, fontweight="bold", color="#6E1B57")
    ax_r.set_ylabel("企业稳态现金净利润占比（%）", fontsize=10.4, fontweight="bold", color="#0f766e")
    ax.set_title("(c) 全区间稳态正利润与有界数据下凹性维持", fontsize=11.4, fontweight="bold", color="#6E1B57", pad=8)
    ax.grid(True, linestyle="--", alpha=0.35)
    ax.spines["top"].set_visible(False)
    ax_r.spines["top"].set_visible(False)
    lns = l1 + l2
    ax.legend(lns, [ln.get_label() for ln in lns], loc="center right", fontsize=8.5, frameon=True, facecolor="white", edgecolor="#d9b8cf")
    plt.tight_layout(pad=1.0)
    fig.savefig(OUT_SUB / "rsub2_03.png", dpi=300, facecolor="white")
    plt.close(fig)

    # rsub2_04: Endogenous Pareto weight & compliance labor share
    fig, ax = plt.subplots(figsize=(6.4, 4.7), dpi=300)
    fig.patch.set_facecolor("white")
    ax_r = ax.twinx()
    l1 = ax.plot(xis_c, cc["open_dDs_1.5"]["theta_Pareto"], color="#6E1B57", linewidth=2.5, label="内生权重 $\\theta_F/\\theta_H$（$d_D^*=1.5$）")
    l2 = ax_r.plot(xis_c, cc["open_dDs_1.5"]["l_comp_F_pct"], color="#ea580c", linestyle="--", linewidth=2.4, label="外国出境评估用工占比 $l_{\\mathrm{comp}}^*/N^*$（%）")
    ax.axhline(1.0, color="#94a3b8", linestyle=":", linewidth=1.2)
    ax.set_xlabel("本国数据重要度 $\\xi$（固定 $\\xi^* = 1.0$）", fontsize=10.6, fontweight="bold")
    ax.set_ylabel("贸易平衡内生相对权重 $\\theta_F / \\theta_H$", fontsize=10.4, fontweight="bold", color="#6E1B57")
    ax_r.set_ylabel("出口安全评估用工占总劳动比（%）", fontsize=10.2, fontweight="bold", color="#ea580c")
    ax.set_title("(d) 内生相对权重与出境安全评估合规用工比重", fontsize=11.2, fontweight="bold", color="#6E1B57", pad=8)
    ax.grid(True, linestyle="--", alpha=0.35)
    ax.spines["top"].set_visible(False)
    ax_r.spines["top"].set_visible(False)
    lns = l1 + l2
    ax.legend(lns, [ln.get_label() for ln in lns], loc="upper left", fontsize=8.1, frameon=True, facecolor="white", edgecolor="#d9b8cf")
    plt.tight_layout(pad=1.0)
    fig.savefig(OUT_SUB / "rsub2_04.png", dpi=300, facecolor="white")
    plt.close(fig)

    # =========================================================================
    # Group 3 (3 subplots): Inverted-U welfare curve & 2D policy best-response surfaces
    # =========================================================================
    ne_m = pg["ne_main"]
    dd_g = np.array(pg["dD_grid"], dtype=float)
    iu_ne = pg["inverted_u_given_ne"]
    g_raw = np.array(ne_m["grid_opp"], dtype=float)
    z_dD = np.array(ne_m["br_dD"], dtype=float)
    z_dP = np.array(ne_m["br_dP"], dtype=float)
    g_fine = np.linspace(1.0, 3.0, 240)
    sp_dD = RectBivariateSpline(g_raw, g_raw, z_dD, kx=3, ky=3)(g_fine, g_fine)
    sp_dP = RectBivariateSpline(g_raw, g_raw, z_dP, kx=3, ky=3)(g_fine, g_fine)
    parula = _parula_cmap()

    # rsub3_01: Inverted-U welfare & b(tau)
    from scipy.interpolate import CubicSpline
    fig, ax = plt.subplots(figsize=(6.4, 4.7), dpi=300)
    fig.patch.set_facecolor("white")
    ax_r = ax.twinx()
    dd_fine = np.linspace(1.0, 2.4, 281)
    cs_ce = CubicSpline(dd_g, iu_ne["ce_pct_vs_dD1"])
    cs_bH = CubicSpline(dd_g, iu_ne["b_H"])
    l1 = ax.plot(dd_fine, cs_ce(dd_fine), color="#6E1B57", linewidth=2.6, label="本国消费等价福利（相对 $d_D=1$）")
    l2 = ax_r.plot(dd_fine, cs_bH(dd_fine), color="#0f766e", linestyle="--", linewidth=2.3, label="内生有效隐私风险 $b(\\tau_{\\mathrm{audit}})$")
    dD_pk = float(ne_m["d_D_ne"])
    ce_pk = float(cs_ce(dD_pk))
    ax.axvline(dD_pk, color="#b91c1c", linestyle=":", linewidth=1.4)
    ax.scatter([dD_pk], [ce_pk], s=75, color="#b91c1c", zorder=6)
    ax.annotate(
        f"内点峰值 $d_D^{{\\mathrm{{NE}}}}={ne_m['d_D_ne']:.3f}$\n有效 $b={ne_m['b_ne']:.3f}$",
        xy=(dD_pk, ce_pk), xytext=(1.42, 0.025),
        fontsize=9.0, fontweight="bold", color="#b91c1c",
        arrowprops=dict(arrowstyle="->", color="#b91c1c", lw=1.3),
        bbox=dict(boxstyle="round,pad=0.3", fc="#fef2f2", ec="#b91c1c", lw=0.9),
    )
    ax.axhline(0.0, color="#94a3b8", linewidth=0.9)
    ax.set_xlabel("本国数据出境壁垒 $d_D$", fontsize=10.6, fontweight="bold")
    ax.set_ylabel("相对 $d_D=1$ 的消费等价变化（%）", fontsize=10.2, fontweight="bold", color="#6E1B57")
    ax_r.set_ylabel("内生有效隐私损失系数 $b(\\tau)$", fontsize=10.2, fontweight="bold", color="#0f766e")
    ax.set_title("(a) 监管强度的倒 U 型福利响应与降险", fontsize=11.4, fontweight="bold", color="#6E1B57", pad=8)
    ax.grid(True, linestyle="--", alpha=0.35)
    ax.spines["top"].set_visible(False)
    ax_r.spines["top"].set_visible(False)
    lns = l1 + l2
    ax.legend(lns, [ln.get_label() for ln in lns], loc="lower left", fontsize=8.0, frameon=True, facecolor="white", edgecolor="#d9b8cf")
    plt.tight_layout(pad=1.0)
    fig.savefig(OUT_SUB / "rsub3_01.png", dpi=300, facecolor="white")
    plt.close(fig)

    # rsub3_02: 2D Best-Response d_D
    fig, ax = plt.subplots(figsize=(6.0, 4.8), dpi=300)
    fig.patch.set_facecolor("white")
    im1 = ax.imshow(
        sp_dD, origin="lower", extent=[1.0, 3.0, 1.0, 3.0], cmap=parula,
        vmin=float(np.min(sp_dD)) - 0.01, vmax=float(np.max(sp_dD)) + 0.01,
        aspect="equal", interpolation="bicubic",
    )
    cs1 = ax.contour(g_fine, g_fine, sp_dD, levels=5, colors="white", linewidths=0.9, alpha=0.78)
    ax.clabel(cs1, inline=True, fontsize=8.2, fmt="%.3f")
    ax.scatter([ne_m["d_D_ne"]], [ne_m["d_P_ne"]], s=140, marker="*", color="#dc2626", edgecolors="white", linewidths=1.0, zorder=5,
               label=f"对称均衡: $d_D={ne_m['d_D_ne']:.2f}$")
    ax.set_title("(b) 本国合意数据壁垒反应曲面 $d_D$", fontsize=11.6, fontweight="bold", color="#6E1B57", pad=8)
    ax.set_xlabel("外国数据出境壁垒 $d_D^*$", fontsize=10.6, fontweight="bold")
    ax.set_ylabel("外国商品进口关税 $d_P^*$", fontsize=10.6, fontweight="bold")
    ax.set_xticks([1.0, 1.5, 2.0, 2.5, 3.0])
    ax.set_yticks([1.0, 1.5, 2.0, 2.5, 3.0])
    ax.legend(loc="upper right", fontsize=8.8, frameon=True, facecolor="white", edgecolor="#cbd5e1")
    fig.colorbar(im1, ax=ax, fraction=0.046, pad=0.04)
    plt.tight_layout(pad=1.0)
    fig.savefig(OUT_SUB / "rsub3_02.png", dpi=300, facecolor="white")
    plt.close(fig)

    # rsub3_03: 2D Best-Response d_P
    fig, ax = plt.subplots(figsize=(6.0, 4.8), dpi=300)
    fig.patch.set_facecolor("white")
    im2 = ax.imshow(
        sp_dP, origin="lower", extent=[1.0, 3.0, 1.0, 3.0], cmap=parula,
        vmin=float(np.min(sp_dP)) - 0.005, vmax=float(np.max(sp_dP)) + 0.005,
        aspect="equal", interpolation="bicubic",
    )
    cs2 = ax.contour(g_fine, g_fine, sp_dP, levels=5, colors="white", linewidths=0.9, alpha=0.78)
    ax.clabel(cs2, inline=True, fontsize=8.2, fmt="%.3f")
    ax.scatter([ne_m["d_D_ne"]], [ne_m["d_P_ne"]], s=140, marker="*", color="#dc2626", edgecolors="white", linewidths=1.0, zorder=5,
               label=f"对称均衡: $d_P={ne_m['d_P_ne']:.2f}$")
    ax.set_title("(c) 本国合意商品关税反应曲面 $d_P$", fontsize=11.6, fontweight="bold", color="#6E1B57", pad=8)
    ax.set_xlabel("外国数据出境壁垒 $d_D^*$", fontsize=10.6, fontweight="bold")
    ax.set_ylabel("外国商品进口关税 $d_P^*$", fontsize=10.6, fontweight="bold")
    ax.set_xticks([1.0, 1.5, 2.0, 2.5, 3.0])
    ax.set_yticks([1.0, 1.5, 2.0, 2.5, 3.0])
    ax.legend(loc="upper right", fontsize=8.8, frameon=True, facecolor="white", edgecolor="#cbd5e1")
    fig.colorbar(im2, ax=ax, fraction=0.046, pad=0.04)
    plt.tight_layout(pad=1.0)
    fig.savefig(OUT_SUB / "rsub3_03.png", dpi=300, facecolor="white")
    plt.close(fig)

    # =========================================================================
    # Group 4 (6 subplots): Dynamic IRFs under +1% A_t and +1% f_t
    # =========================================================================
    irfA = dyn["irfs_A_shock"]
    irff = dyn["irfs_f_shock"]
    Tq = np.arange(len(irfA["closed"]["C"]))

    # rsub4_01: +1% A_t working data flow & import buffering
    fig, ax = plt.subplots(figsize=(6.4, 4.7), dpi=300)
    fig.patch.set_facecolor("white")
    ax.axhline(0.0, color="#94a3b8", linewidth=0.9)
    ax.plot(Tq, irfA["closed"]["phi"], color="#0f172a", linewidth=2.3, label="封闭经济 $\\hat{\\varphi}_t$")
    ax.plot(Tq, irfA["goods"]["phi_tot"], color="#64748b", linestyle="--", linewidth=2.1, label="仅商品贸易 $\\hat{\\varphi}_t$")
    ax.plot(Tq, irfA["open_free"]["phi_tot"], color="#6E1B57", linewidth=2.5, label="双向开放合用数 $\\hat{\\varphi}_t$")
    ax.plot(Tq, irfA["open_free"]["phiF"], color="#0f766e", linestyle="-.", linewidth=2.3, label="双向开放进口数 $\\hat{\\varphi}_{F,t}$")
    ax.set_title("+1% $A_t$：工作数据流量与进口缓冲 (%)", fontsize=11.4, fontweight="bold", color="#6E1B57", pad=8)
    ax.set_xlabel("冲击后季度 $t$", fontsize=10.6, fontweight="bold")
    ax.set_ylabel("相对稳态偏离（%）", fontsize=10.6, fontweight="bold")
    ax.grid(True, linestyle="--", alpha=0.35); ax.spines["top"].set_visible(False); ax.spines["right"].set_visible(False)
    ax.legend(loc="lower right", fontsize=8.4, frameon=True, facecolor="white", edgecolor="#d9b8cf")
    plt.tight_layout(pad=1.0)
    fig.savefig(OUT_SUB / "rsub4_01.png", dpi=300, facecolor="white")
    plt.close(fig)

    # rsub4_02: +1% A_t Home consumption C_t
    fig, ax = plt.subplots(figsize=(6.4, 4.7), dpi=300)
    fig.patch.set_facecolor("white")
    ax.axhline(0.0, color="#94a3b8", linewidth=0.9)
    ax.plot(Tq, irfA["closed"]["C"], color="#0f172a", linewidth=2.3, label="封闭经济")
    ax.plot(Tq, irfA["goods"]["C"], color="#64748b", linestyle="--", linewidth=2.1, label="仅商品贸易")
    ax.plot(Tq, irfA["open_free"]["C"], color="#6E1B57", linewidth=2.5, label="双向开放")
    ax.set_title("+1% $A_t$：本国居民消费 $\\hat{C}_t$ (%)", fontsize=11.4, fontweight="bold", color="#6E1B57", pad=8)
    ax.set_xlabel("冲击后季度 $t$", fontsize=10.6, fontweight="bold")
    ax.set_ylabel("相对稳态偏离（%）", fontsize=10.6, fontweight="bold")
    ax.grid(True, linestyle="--", alpha=0.35); ax.spines["top"].set_visible(False); ax.spines["right"].set_visible(False)
    ax.legend(loc="upper right", fontsize=8.8, frameon=True, facecolor="white", edgecolor="#d9b8cf")
    plt.tight_layout(pad=1.0)
    fig.savefig(OUT_SUB / "rsub4_02.png", dpi=300, facecolor="white")
    plt.close(fig)

    # rsub4_03: +1% A_t Home output T_{H,t}
    fig, ax = plt.subplots(figsize=(6.4, 4.7), dpi=300)
    fig.patch.set_facecolor("white")
    ax.axhline(0.0, color="#94a3b8", linewidth=0.9)
    ax.plot(Tq, irfA["closed"]["Y"], color="#0f172a", linewidth=2.3, label="封闭产出 $\\hat{Y}_t$")
    ax.plot(Tq, irfA["goods"]["T_H"], color="#64748b", linestyle="--", linewidth=2.1, label="仅商品产出 $\\hat{T}_{H,t}$")
    ax.plot(Tq, irfA["open_free"]["T_H"], color="#6E1B57", linewidth=2.5, label="双向开放产出 $\\hat{T}_{H,t}$")
    ax.set_title("+1% $A_t$：本国总产出 $\\hat{T}_{H,t}$ (%)", fontsize=11.4, fontweight="bold", color="#6E1B57", pad=8)
    ax.set_xlabel("冲击后季度 $t$", fontsize=10.6, fontweight="bold")
    ax.set_ylabel("相对稳态偏离（%）", fontsize=10.6, fontweight="bold")
    ax.grid(True, linestyle="--", alpha=0.35); ax.spines["top"].set_visible(False); ax.spines["right"].set_visible(False)
    ax.legend(loc="upper right", fontsize=8.6, frameon=True, facecolor="white", edgecolor="#d9b8cf")
    plt.tight_layout(pad=1.0)
    fig.savefig(OUT_SUB / "rsub4_03.png", dpi=300, facecolor="white")
    plt.close(fig)

    # rsub4_04: Policy NE +1% f_t audit expansion & privacy risk reduction
    fig, ax = plt.subplots(figsize=(6.4, 4.7), dpi=300)
    fig.patch.set_facecolor("white")
    ax.axhline(0.0, color="#94a3b8", linewidth=0.9)
    ax.plot(Tq, irff["open_ne"]["l_comp_F"], color="#0f766e", linewidth=2.5, label="外国出境评估用工 $\\hat{l}_{\\mathrm{comp},t}^*$")
    ax.plot(Tq, irff["open_ne"]["b_F"], color="#6E1B57", linestyle="--", linewidth=2.4, label="外国隐私风险系数 $\\hat{b}_F$")
    ax.plot(Tq, irff["open_ne"]["Ds"], color="#ea580c", linestyle="-.", linewidth=2.2, label="外国原数供给 $\\hat{D}_t^*$")
    ax.set_title("政策均衡 $+1\\%\\ f_t$：审查扩招与隐私降险 (%)", fontsize=11.0, fontweight="bold", color="#6E1B57", pad=8)
    ax.set_xlabel("冲击后季度 $t$", fontsize=10.6, fontweight="bold")
    ax.set_ylabel("相对稳态偏离（%）", fontsize=10.6, fontweight="bold")
    ax.grid(True, linestyle="--", alpha=0.35); ax.spines["top"].set_visible(False); ax.spines["right"].set_visible(False)
    ax.legend(loc="upper right", fontsize=8.5, frameon=True, facecolor="white", edgecolor="#d9b8cf")
    plt.tight_layout(pad=1.0)
    fig.savefig(OUT_SUB / "rsub4_04.png", dpi=300, facecolor="white")
    plt.close(fig)

    # rsub4_05: Policy NE +1% f_t working data buffering (psi=8 vs psi=0)
    fig, ax = plt.subplots(figsize=(6.4, 4.7), dpi=300)
    fig.patch.set_facecolor("white")
    ax.axhline(0.0, color="#94a3b8", linewidth=0.9)
    ax.plot(Tq, irff["open_ne"]["phiF"], color="#6E1B57", linewidth=2.5, label="有降险 ($\\psi=8$) 进口数据 $\\hat{\\varphi}_{F,t}$")
    ax.plot(Tq, irff["open_ne_no_psi"]["phiF"], color="#b91c1c", linestyle=":", linewidth=2.2, label="无降险 ($\\psi=0$) 进口数据 $\\hat{\\varphi}_{F,t}$")
    ax.plot(Tq, irff["open_ne"]["phi_tot"], color="#0f766e", linestyle="--", linewidth=2.3, label="有降险 ($\\psi=8$) 合用数 $\\hat{\\varphi}_t$")
    ax.plot(Tq, irff["open_ne_no_psi"]["phi_tot"], color="#64748b", linestyle="-.", linewidth=2.0, label="无降险 ($\\psi=0$) 合用数 $\\hat{\\varphi}_t$")
    ax.set_title("政策均衡 $+1\\%\\ f_t$：工作数据跌幅对冲对比 (%)", fontsize=11.0, fontweight="bold", color="#6E1B57", pad=8)
    ax.set_xlabel("冲击后季度 $t$", fontsize=10.6, fontweight="bold")
    ax.set_ylabel("相对稳态偏离（%）", fontsize=10.6, fontweight="bold")
    ax.grid(True, linestyle="--", alpha=0.35); ax.spines["top"].set_visible(False); ax.spines["right"].set_visible(False)
    ax.legend(loc="lower right", fontsize=8.2, frameon=True, facecolor="white", edgecolor="#d9b8cf")
    plt.tight_layout(pad=1.0)
    fig.savefig(OUT_SUB / "rsub4_05.png", dpi=300, facecolor="white")
    plt.close(fig)

    # rsub4_06: Policy NE +1% f_t cleaning labor reallocation
    fig, ax = plt.subplots(figsize=(6.4, 4.7), dpi=300)
    fig.patch.set_facecolor("white")
    ax.axhline(0.0, color="#94a3b8", linewidth=0.9)
    ax.plot(Tq, irff["open_ne"]["lH"], color="#6E1B57", linewidth=2.3, label="本国自用清洗 $\\hat{l}_{H,t}$")
    ax.plot(Tq, irff["open_ne"]["lF"], color="#0f766e", linestyle="--", linewidth=2.3, label="外国出口清洗 $\\hat{l}_{F,t}$")
    ax.plot(Tq, irff["open_ne"]["Ns"], color="#ea580c", linestyle="-.", linewidth=2.2, label="外国总劳动 $\\hat{N}_t^*$")
    ax.set_title("政策均衡 $+1\\%\\ f_t$：清洗劳动结构再配置 (%)", fontsize=11.0, fontweight="bold", color="#6E1B57", pad=8)
    ax.set_xlabel("冲击后季度 $t$", fontsize=10.6, fontweight="bold")
    ax.set_ylabel("相对稳态偏离（%）", fontsize=10.6, fontweight="bold")
    ax.grid(True, linestyle="--", alpha=0.35); ax.spines["top"].set_visible(False); ax.spines["right"].set_visible(False)
    ax.legend(loc="lower right", fontsize=8.6, frameon=True, facecolor="white", edgecolor="#d9b8cf")
    plt.tight_layout(pad=1.0)
    fig.savefig(OUT_SUB / "rsub4_06.png", dpi=300, facecolor="white")
    plt.close(fig)

    print("Generated all 16 individual calibrated repair subplots cleanly.")


if __name__ == "__main__":
    copy_overview_figures()
    generate_all_subplots()
