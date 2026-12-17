"""Comprehensive numerical simulation of CCWZ (NBER WP 31416, 2025 revision)
after applying all Chapter 15 equation-level repairs, side-by-side against the
original CCWZ baseline.

Implements all 4 recomputation steps from tutorial/part4_dyn_audit_fixes.tex
(Table tab:recompute-checklist):
  Step 1: Closed-economy steady state & firm dynamic optimality (Original IRS vs
          Repair 1A bounded g(Phi) vs Repair 1B CRS production).
  Step 2: Asymmetric open-economy steady states, Table 2 feasible intervals
          (xi* in {0.5, 1.0, 1.5}), WP Figs 1-4 welfare & gaps, consumption-
          equivalent welfare g, and 1-fix-at-a-time ablation at xi* = 1.0.
  Step 3: Symmetric optimal goods & data barrier policy game (WP Figs 5-6) under
          Original (unrebated), Repaired Rebate (exporter collects d_D; plus
          importer-collects-d_D sensitivity), and Repaired Iceberg.
  Step 4: Exact numerical log-linearization + Klein (2000) QZ rational-
          expectations solver for WP Figs 7-11 (productivity, privacy, import
          data cost shocks; asymmetric divide; data depreciation comparison),
          verifying Blanchard-Kahn determinacy, matrix residuals, and IRF
          trajectory residuals.

Outputs:
  - research/ch15_repair_simulation_results.json
  - deliverables/ch15_figs/*.png
"""
from __future__ import annotations

import json
import math
from pathlib import Path
from typing import Any

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
from matplotlib import font_manager
import numpy as np
from scipy.linalg import ordqz
from scipy.optimize import least_squares, minimize

ROOT = Path(__file__).resolve().parents[1]
RESULT_PATH = ROOT / "research" / "ch15_repair_simulation_results.json"
FIG_DIR = ROOT / "deliverables" / "ch15_figs"
FIG_DIR.mkdir(parents=True, exist_ok=True)


# ---------------------------------------------------------------------------
# Baseline parameters (CCWZ 2025 revision, Table 1, p. 15)
# ---------------------------------------------------------------------------
BASE_PARAMS: dict[str, float] = {
    "beta": 0.99,
    "sigma": 2.0,
    "eta": 1.3,
    "alpha": 1.0 / 3.0,
    "delta_K": 0.025,
    "delta_Phi": 0.025,
    "Omega": 1.315,
    "rho": 21.0,
    "m": 5.0,
    "rho_A": 0.95,
    "rho_pi": 0.95,
    "rho_f": 0.95,
    "chi": 0.5,
    "B": 1.0,
    "gamma": 0.5,
    "b": 1.0,
    "Pi": 1.0,
    "A": 1.0,
    "pi_s": 1.0,
    "f_s": 1.0,
    "omega": 5.0,
}


def setup_chinese_font() -> None:
    candidates = [
        "Microsoft YaHei",
        "SimHei",
        "Noto Sans CJK SC",
        "PingFang SC",
        "DejaVu Sans",
    ]
    available = {f.name for f in font_manager.fontManager.ttflist}
    for name in candidates:
        if name in available:
            plt.rcParams["font.sans-serif"] = [name, "DejaVu Sans"]
            break
    plt.rcParams["axes.unicode_minus"] = False
    plt.rcParams["figure.dpi"] = 180


def crs_shares(xi: float, alpha: float = BASE_PARAMS["alpha"]) -> tuple[float, float, float]:
    """Repair 1B CRS factor shares matching CCWZ p. 15 data income share alpha*xi/(1+alpha*xi)."""
    denom = 1.0 + alpha * xi
    alpha_D = (alpha * xi) / denom
    alpha_K = alpha / denom
    alpha_N = (1.0 - alpha) / denom
    return alpha_D, alpha_K, alpha_N


def consumption_equivalent(C_a: float, N_a: float, D_a: float, I_a: float, u_b: float, p: dict[str, float] = BASE_PARAMS) -> float:
    """Exact consumption-equivalent variation g (Ch. 14 Eq. W4) holding (N_a, D_a) fixed."""
    sigma = p["sigma"]
    L_a = p["Omega"] * (N_a ** (1.0 + p["eta"])) / (1.0 + p["eta"]) + p["Pi"] * (1.0 + p["b"] * I_a) * p["pi_s"] * (D_a ** 2)
    if abs(sigma - 1.0) < 1e-10:
        return math.exp(u_b + L_a - math.log(C_a)) - 1.0
    bracket = (1.0 - sigma) * (u_b + L_a) / (C_a ** (1.0 - sigma))
    if bracket <= 0.0:
        return float("nan")
    return bracket ** (1.0 / (1.0 - sigma)) - 1.0


# ===========================================================================
# STEP 1: Closed-Economy Steady State & Firm Optimality
# ===========================================================================
def solve_closed_ss(
    xi: float,
    prod_mode: str = "irs",
    kappa_g: float = 8.0,
    data_scale: float = 1.0,
    p: dict[str, float] = BASE_PARAMS,
) -> dict[str, Any]:
    """Closed-economy steady state under 'irs' (Original), 'bounded_g' (Repair 1A), or 'crs' (Repair 1B)."""
    beta, sigma, eta, Omega = p["beta"], p["sigma"], p["eta"], p["Omega"]
    alpha, delta_K, delta_Phi = p["alpha"], p["delta_K"], p["delta_Phi"]
    rho, gamma, A, Pi, pi_s = p["rho"], p["gamma"], p["A"], p["Pi"], p["pi_s"]
    B_eff = p["B"] * data_scale

    r = 1.0 / beta - 1.0 + delta_K
    u_Phi = 1.0 / beta - 1.0 + delta_Phi
    z = (rho - 1.0) / rho  # MC in closed economy

    if xi <= 1e-12:
        alpha_K = alpha
        alpha_N = 1.0 - alpha
        alpha_D = 0.0
        a_K = alpha_K * z / r
        c = 1.0 - delta_K * a_K
        a_N = z * alpha_N / (Omega * (c ** sigma))
        E = 1.0 - alpha_K - (1.0 - sigma) * alpha_N / (1.0 + eta)
        A_cal = A * (a_K ** alpha_K) * (a_N ** (alpha_N / (1.0 + eta)))
        Y = A_cal ** (1.0 / E)
        C = c * Y
        K = a_K * Y
        I = delta_K * K
        N = (a_N ** (1.0 / (1.0 + eta))) * (Y ** ((1.0 - sigma) / (1.0 + eta)))
        n, l, D, phi, Phi, q, PD = N, 0.0, 0.0, 0.0, 0.0, 0.0, 0.0
        w = Omega * (C ** sigma) * (N ** eta)
        F = (1.0 - z) * Y
        theta = 0.0
        pi_op_share = 1.0 - z
    elif prod_mode in ("irs", "bounded_g"):
        # At g(Phi_bar) = 1 and eps_g(Phi_bar) = xi, steady-state equations coincide with IRS!
        a_K = alpha * z / r
        c = 1.0 - delta_K * a_K
        s_phi = alpha * xi * delta_Phi / u_Phi
        nu_l = (1.0 - gamma) * s_phi / ((1.0 - alpha) + (1.0 - gamma) * s_phi)
        a_N = z * ((1.0 - alpha) + (1.0 - gamma) * s_phi) / (Omega * (c ** sigma))
        a_D = gamma * s_phi * z / (2.0 * Pi * pi_s * (c ** sigma))
        h_exp = 1.0 - alpha + (1.0 - gamma) * alpha * xi
        E = 1.0 - alpha - (1.0 - sigma) * (gamma * alpha * xi / 2.0 + h_exp / (1.0 + eta))
        A_cal = (
            A
            * (a_K ** alpha)
            * ((B_eff / delta_Phi) ** (alpha * xi))
            * (nu_l ** ((1.0 - gamma) * alpha * xi))
            * ((1.0 - nu_l) ** (1.0 - alpha))
            * (a_D ** (gamma * alpha * xi / 2.0))
            * (a_N ** (h_exp / (1.0 + eta)))
        )
        Y = A_cal ** (1.0 / E)
        C = c * Y
        K = a_K * Y
        I = delta_K * K
        N = (a_N ** (1.0 / (1.0 + eta))) * (Y ** ((1.0 - sigma) / (1.0 + eta)))
        l = nu_l * N
        n = (1.0 - nu_l) * N
        D = (a_D ** 0.5) * (Y ** ((1.0 - sigma) / 2.0))
        phi = B_eff * (D ** gamma) * (l ** (1.0 - gamma))
        Phi = phi / delta_Phi
        w = Omega * (C ** sigma) * (N ** eta)
        q = s_phi * z * Y / phi
        PD = gamma * q * phi / D
        F = (1.0 - z) * Y - q * phi
        theta = alpha * xi * (rho - 1.0)
        pi_op_share = 1.0 / rho
    elif prod_mode == "crs":
        alpha_D, alpha_K, alpha_N = crs_shares(xi, alpha)
        a_K = alpha_K * z / r
        c = 1.0 - delta_K * a_K
        s_phi = alpha_D * delta_Phi / u_Phi
        nu_l = (1.0 - gamma) * s_phi / (alpha_N + (1.0 - gamma) * s_phi)
        a_N = z * (alpha_N + (1.0 - gamma) * s_phi) / (Omega * (c ** sigma))
        a_D = gamma * s_phi * z / (2.0 * Pi * pi_s * (c ** sigma))
        h_exp = alpha_N + (1.0 - gamma) * alpha_D
        E = 1.0 - alpha_K - (1.0 - sigma) * (gamma * alpha_D / 2.0 + h_exp / (1.0 + eta))
        A_cal = (
            A
            * (a_K ** alpha_K)
            * ((B_eff / delta_Phi) ** alpha_D)
            * (nu_l ** ((1.0 - gamma) * alpha_D))
            * ((1.0 - nu_l) ** alpha_N)
            * (a_D ** (gamma * alpha_D / 2.0))
            * (a_N ** (h_exp / (1.0 + eta)))
        )
        Y = A_cal ** (1.0 / E)
        C = c * Y
        K = a_K * Y
        I = delta_K * K
        N = (a_N ** (1.0 / (1.0 + eta))) * (Y ** ((1.0 - sigma) / (1.0 + eta)))
        l = nu_l * N
        n = (1.0 - nu_l) * N
        D = (a_D ** 0.5) * (Y ** ((1.0 - sigma) / 2.0))
        phi = B_eff * (D ** gamma) * (l ** (1.0 - gamma))
        Phi = phi / delta_Phi
        w = Omega * (C ** sigma) * (N ** eta)
        q = s_phi * z * Y / phi
        PD = gamma * q * phi / D
        F = Y - r * K - w * n - q * phi
        theta = alpha_D * (rho - 1.0) / (1.0 + alpha_D * (rho - 1.0))
        pi_op_share = 1.0 / rho + alpha_D * (rho - 1.0) / rho
    else:
        raise ValueError(f"Unknown prod_mode={prod_mode}")

    # Residual check on production, factor FOCs, data Euler, broker FOCs, HH budget
    if xi <= 1e-12:
        max_res = max(
            abs(Y - A * (K ** alpha) * (n ** (1.0 - alpha))),
            abs(r * K - alpha * z * Y),
            abs(w * n - (1.0 - alpha) * z * Y),
            abs(C + I - (w * N + r * K + F)),
        )
    elif prod_mode in ("irs", "bounded_g"):
        max_res = max(
            abs(Y - A * (Phi ** (alpha * xi)) * (K ** alpha) * (n ** (1.0 - alpha))),
            abs(r * K - alpha * z * Y),
            abs(w * n - (1.0 - alpha) * z * Y),
            abs(q - beta * (alpha * xi * z * Y / Phi + (1.0 - delta_Phi) * q)),
            abs(PD - 2.0 * Pi * pi_s * D * (C ** sigma)),
            abs(PD - B_eff * gamma * q * (D ** (gamma - 1.0)) * (l ** (1.0 - gamma))),
            abs(w - B_eff * (1.0 - gamma) * q * (D ** gamma) * (l ** (-gamma))),
            abs(C + I - (w * N + r * K + PD * D + F)),
        )
    else:
        max_res = max(
            abs(Y - A * (Phi ** alpha_D) * (K ** alpha_K) * (n ** alpha_N)),
            abs(r * K - alpha_K * z * Y),
            abs(w * n - alpha_N * z * Y),
            abs(q - beta * (alpha_D * z * Y / Phi + (1.0 - delta_Phi) * q)),
            abs(PD - 2.0 * Pi * pi_s * D * (C ** sigma)),
            abs(PD - B_eff * gamma * q * (D ** (gamma - 1.0)) * (l ** (1.0 - gamma))),
            abs(w - B_eff * (1.0 - gamma) * q * (D ** gamma) * (l ** (-gamma))),
            abs(C + I - (w * N + r * K + PD * D + F)),
        )

    # Normalized PV (Rev = 1, Phi_bar = 1): V_SS vs V_coast and global max check
    v_ss = (F / Y) / (1.0 - beta)
    is_global_max = False
    if xi <= 1e-12:
        v_coast = v_ss
        is_global_max = True
    elif prod_mode == "bounded_g":
        t_idx = np.arange(3000, dtype=float)
        phi_ratio = (1.0 - delta_Phi) ** t_idx
        exps = np.maximum((xi / kappa_g) * (1.0 - phi_ratio ** (-kappa_g)), -700.0)
        g_vals = np.exp(exps)
        pi_vals = (1.0 / rho) * (g_vals ** (alpha * (rho - 1.0)))
        v_coast = float(np.sum((beta ** t_idx) * pi_vals))
        # Check global maximum of per-period net benefit h_{1A}(x) over x = Phi/Phi_bar in [1e-3, 10]
        x_grid = np.geomspace(1e-3, 10.0, 2000)
        g_grid = np.exp(np.maximum((xi / kappa_g) * (1.0 - x_grid ** (-kappa_g)), -700.0))
        u_cost_norm = alpha * xi * z
        h_grid = (1.0 / rho) * (g_grid ** (alpha * (rho - 1.0))) - u_cost_norm * x_grid
        h_at_1 = (1.0 / rho) - u_cost_norm
        is_global_max = bool(np.max(h_grid) <= h_at_1 + 1e-9)
    else:
        v_coast = pi_op_share / (1.0 - beta * ((1.0 - delta_Phi) ** theta))
        if prod_mode == "crs":
            is_global_max = bool(theta < 1.0)

    u = (C ** (1.0 - sigma)) / (1.0 - sigma) - Omega * (N ** (1.0 + eta)) / (1.0 + eta) - Pi * pi_s * (D ** 2)
    U = u / (1.0 - beta)
    return {
        "xi": xi,
        "prod_mode": prod_mode,
        "data_scale": data_scale,
        "Y": Y, "C": C, "K": K, "I": I, "N": N, "n": n, "l": l,
        "D": D, "phi": phi, "Phi": Phi, "q": q, "PD": PD, "w": w, "r": r,
        "MC": z, "F": F, "F_over_Y": F / Y, "pi_op_share": pi_op_share,
        "data_spend_share": (q * phi / Y) if xi > 0 else 0.0,
        "theta": theta, "v_ss": v_ss, "v_coast": v_coast,
        "firm_ss_beats_coast": bool(v_ss >= v_coast - 1e-12),
        "locally_concave": bool(theta < 1.0) if prod_mode != "bounded_g" else bool(kappa_g > theta - 1.0),
        "is_global_max": is_global_max,
        "u": u, "U": U, "max_res": max_res,
    }


def run_step1() -> dict[str, Any]:
    orig_1 = solve_closed_ss(1.0, "irs")
    b1a_k8 = solve_closed_ss(1.0, "bounded_g", kappa_g=8.0)

    def gap_1a(x: float) -> float:
        res = solve_closed_ss(x, "bounded_g", kappa_g=8.0)
        return res["v_ss"] - res["v_coast"]

    lo, hi = 0.02, 0.25
    for _ in range(50):
        mid = 0.5 * (lo + hi)
        if gap_1a(mid) >= 0:
            lo = mid
        else:
            hi = mid
    b1a_max_xi = lo
    b1a_at_feasible = solve_closed_ss(0.15, "bounded_g", kappa_g=8.0)

    crs_list = [solve_closed_ss(x, "crs") for x in (0.5, 1.0, 1.5, 1.75)]
    for item in [orig_1, b1a_k8, b1a_at_feasible, *crs_list]:
        assert item["max_res"] < 1e-11, f"Step 1 residual too large: {item}"
    for item in crs_list:
        assert item["locally_concave"] and item["is_global_max"] and item["firm_ss_beats_coast"]
        assert item["F_over_Y"] > 0.0
    return {
        "orig_xi_1": orig_1,
        "repair_1a_xi_1_kappa_8": b1a_k8,
        "repair_1a_max_xi_for_participation_kappa_8": b1a_max_xi,
        "repair_1a_xi_015_kappa_8": b1a_at_feasible,
        "repair_1b_crs": crs_list,
    }


# ===========================================================================
# STEP 2 & 3: General Two-Country Steady-State Solver
# ===========================================================================
def solve_two_country_ss(
    xi_H: float,
    xi_F: float = 1.0,
    regime: str = "open",
    *,
    prod_mode: str = "crs",               # 'irs' | 'crs'
    markup_mode: str = "gm_rho",          # 'ccwz_m' | 'gm_rho' | 'ab_var'
    goods_ces_mode: str = "unweighted",   # 'unweighted' | 'share_05'
    risk_sharing_mode: str = "balanced_trade",  # 'unit_rs' | 'balanced_trade'
    wedge_mode: str = "rebate_exporter_dD",     # 'unrebated' | 'rebate_exporter_dD' | 'rebate_importer_dD' | 'iceberg' | 'tariff_goods_compliance_data_importer' | 'tariff_goods_compliance_data_exporter'
    scale_ban_data_ces: bool = True,      # True => chi^(1/(omega-1)) when foreign data flow shut off
    d_P: float = 1.0,
    d_Ps: float = 1.0,
    d_D: float = 1.0,
    d_Ds: float = 1.0,
    omega: float | None = None,
    delta_Phi: float | None = None,
    x0: np.ndarray | None = None,
    p: dict[str, float] = BASE_PARAMS,
) -> dict[str, Any]:
    """Solve general two-country steady state in log-variables with strict residual & NIPA assertions."""
    beta, sigma, eta, Omega = p["beta"], p["sigma"], p["eta"], p["Omega"]
    alpha, delta_K = p["alpha"], p["delta_K"]
    dPhi = p["delta_Phi"] if delta_Phi is None else delta_Phi
    rho, m, gamma, B, A = p["rho"], p["m"], p["gamma"], p["B"], p["A"]
    Pi, b, pi_s, f_s, chi = p["Pi"], p["b"], p["pi_s"], p["f_s"], p["chi"]
    om = p["omega"] if omega is None else omega

    r = 1.0 / beta - 1.0 + delta_K
    u_Phi = 1.0 / beta - 1.0 + dPhi

    if prod_mode == "irs":
        aD_H, aK_H, aN_H = alpha * xi_H, alpha, 1.0 - alpha
        aD_F, aK_F, aN_F = alpha * xi_F, alpha, 1.0 - alpha
    elif prod_mode == "crs":
        aD_H, aK_H, aN_H = crs_shares(xi_H, alpha)
        aD_F, aK_F, aN_F = crs_shares(xi_F, alpha)
    else:
        raise ValueError(prod_mode)

    # Separate domestic production data usage from cross-border data export!
    has_H_prod = xi_H > 1e-12
    has_F_prod = xi_F > 1e-12
    # Export line active whenever the destination country uses data in production and permits imports
    active_pHs = (regime in ("open", "F_imp")) and has_F_prod
    active_pF = (regime in ("open", "H_imp")) and has_H_prod
    has_H_imp = active_pF
    has_F_imp = active_pHs
    # Data broker operates whenever it sells domestically OR exports
    has_H_broker = has_H_prod or active_pHs
    has_F_broker = has_F_prod or active_pF

    # Privacy indicator follows regime definition continuously (including xi_H -> 0+)
    I_H = 1.0 if regime in ("open", "F_imp") else 0.0
    I_F = 1.0 if regime in ("open", "H_imp") else 0.0

    ban_scale = (chi ** (1.0 / (om - 1.0))) if (scale_ban_data_ces and abs(om - 1.0) > 1e-8) else 1.0

    names = ["C", "Ps", "N", "Ns", "Y", "Ys", "MC", "MCs"]
    if has_H_broker:
        names += ["D"]
    if has_H_prod:
        names += ["pH"]
    if has_F_broker:
        names += ["Ds"]
    if has_F_prod:
        names += ["pFs"]
    if active_pHs:
        names += ["pHs"]
    if active_pF:
        names += ["pF"]
    if risk_sharing_mode == "balanced_trade":
        names += ["Cs"]

    idx = {name: i for i, name in enumerate(names)}

    def compute_markups(MC: float, MCs: float) -> tuple[float, float, float, float, float, float]:
        if markup_mode == "ccwz_m":
            mu = m / (m - 1.0)
            return mu * MC, mu * MC, mu * MCs, mu * MCs, m, m
        if markup_mode == "gm_rho":
            mu = rho / (rho - 1.0)
            return mu * MC, mu * MC, mu * MCs, mu * MCs, rho, rho
        if markup_mode == "ab_var":
            w_share = 0.5 if goods_ces_mode == "share_05" else 1.0
            P_H, P_Hs = (rho / (rho - 1.0)) * MC, (rho / (rho - 1.0)) * MC
            P_F, P_Fs = (rho / (rho - 1.0)) * MCs, (rho / (rho - 1.0)) * MCs
            for _ in range(30):
                sH = (w_share * (P_H ** (1.0 - m))) / (w_share * (P_H ** (1.0 - m)) + w_share * ((d_P * P_F) ** (1.0 - m)))
                sHs = (w_share * ((d_Ps * P_Hs) ** (1.0 - m))) / (w_share * (P_Fs ** (1.0 - m)) + w_share * ((d_Ps * P_Hs) ** (1.0 - m)))
                eH = m * (1.0 - sH) + rho * sH
                eHs = m * (1.0 - sHs) + rho * sHs
                eFs = m * sHs + rho * (1.0 - sHs)
                eF = m * sH + rho * (1.0 - sH)
                P_H = (eH / (eH - 1.0)) * MC
                P_Hs = (eHs / (eHs - 1.0)) * MC
                P_Fs = (eFs / (eFs - 1.0)) * MCs
                P_F = (eF / (eF - 1.0)) * MCs
            return P_H, P_Hs, P_Fs, P_F, eH, eHs
        raise ValueError(markup_mode)

    def eval_system(u: np.ndarray) -> tuple[np.ndarray, dict[str, Any]]:
        C = math.exp(u[idx["C"]])
        Ps = math.exp(u[idx["Ps"]])
        N = math.exp(u[idx["N"]])
        Ns = math.exp(u[idx["Ns"]])
        Y = math.exp(u[idx["Y"]])
        Ys = math.exp(u[idx["Ys"]])
        MC = math.exp(u[idx["MC"]])
        MCs = math.exp(u[idx["MCs"]])
        Cs = math.exp(u[idx["Cs"]]) if risk_sharing_mode == "balanced_trade" else C * (Ps ** (-1.0 / sigma))

        D = math.exp(u[idx["D"]]) if has_H_broker else 0.0
        pH = math.exp(u[idx["pH"]]) if has_H_prod else 0.0
        Ds = math.exp(u[idx["Ds"]]) if has_F_broker else 0.0
        pFs = math.exp(u[idx["pFs"]]) if has_F_prod else 0.0
        pHs = math.exp(u[idx["pHs"]]) if active_pHs else 0.0
        pF = math.exp(u[idx["pF"]]) if active_pF else 0.0

        rs = Ps * r
        w = Omega * (C ** sigma) * (N ** eta)
        ws = Omega * Ps * (Cs ** sigma) * (Ns ** eta)

        P_H, P_Hs, P_Fs, P_F, _, _ = compute_markups(MC, MCs)

        if goods_ces_mode == "share_05":
            P_idx_H = (0.5 * (P_H ** (1.0 - m)) + 0.5 * ((d_P * P_F) ** (1.0 - m))) ** (1.0 / (1.0 - m))
            P_idx_F = (0.5 * (P_Fs ** (1.0 - m)) + 0.5 * ((d_Ps * P_Hs) ** (1.0 - m))) ** (1.0 / (1.0 - m))
            Y_H = 0.5 * (P_H ** (-m)) * Y
            Y_F = 0.5 * ((d_P * P_F) ** (-m)) * Y
            Y_Fs = 0.5 * ((P_Fs / Ps) ** (-m)) * Ys
            Y_Hs = 0.5 * ((d_Ps * P_Hs / Ps) ** (-m)) * Ys
        else:
            P_idx_H = (P_H ** (1.0 - m) + (d_P * P_F) ** (1.0 - m)) ** (1.0 / (1.0 - m))
            P_idx_F = (P_Fs ** (1.0 - m) + (d_Ps * P_Hs) ** (1.0 - m)) ** (1.0 / (1.0 - m))
            Y_H = (P_H ** (-m)) * Y
            Y_F = ((d_P * P_F) ** (-m)) * Y
            Y_Fs = ((P_Fs / Ps) ** (-m)) * Ys
            Y_Hs = ((d_Ps * P_Hs / Ps) ** (-m)) * Ys

        if wedge_mode == "iceberg":
            T_H = Y_H + d_Ps * Y_Hs
            T_F = Y_Fs + d_P * Y_F
        else:
            T_H = Y_H + Y_Hs
            T_F = Y_Fs + Y_F

        K = aK_H * MC * T_H / r
        Ks = aK_F * MCs * T_F / rs
        n = aN_H * MC * T_H / w
        ns = aN_F * MCs * T_F / ws

        # Data sector (Home)
        PD = (2.0 * Pi * (1.0 + b * I_H) * pi_s * D * (C ** sigma)) if has_H_broker else 0.0
        if has_H_prod:
            lH = ((B * (1.0 - gamma) * pH / w) ** (1.0 / gamma)) * D
            phiH = B * (D ** gamma) * (lH ** (1.0 - gamma))
        else:
            lH, phiH = 0.0, 0.0
        if active_pHs:
            lHs = ((B * (1.0 - gamma) * pHs / w) ** (1.0 / gamma)) * D
            phiHs_gross = B * (D ** gamma) * (lHs ** (1.0 - gamma))
            phiHs = (phiHs_gross / (d_D * f_s)) if wedge_mode == "iceberg" else phiHs_gross
        else:
            lHs, phiHs_gross, phiHs = 0.0, 0.0, 0.0

        # Data sector (Foreign)
        PDs = (2.0 * Pi * (1.0 + b * I_F) * pi_s * Ps * Ds * (Cs ** sigma)) if has_F_broker else 0.0
        if has_F_prod:
            lFs = ((B * (1.0 - gamma) * pFs / ws) ** (1.0 / gamma)) * Ds
            phiFs = B * (Ds ** gamma) * (lFs ** (1.0 - gamma))
        else:
            lFs, phiFs = 0.0, 0.0
        if active_pF:
            lF = ((B * (1.0 - gamma) * pF / ws) ** (1.0 / gamma)) * Ds
            phiF_gross = B * (Ds ** gamma) * (lF ** (1.0 - gamma))
            phiF = (phiF_gross / (d_Ds * f_s)) if wedge_mode == "iceberg" else phiF_gross
        else:
            lF, phiF_gross, phiF = 0.0, 0.0, 0.0

        # Data composite & prices
        if has_H_prod:
            if has_H_imp:
                pF_eff = d_Ds * f_s * pF
                qH = (chi * (pH ** (1.0 - om)) + (1.0 - chi) * (pF_eff ** (1.0 - om))) ** (1.0 / (1.0 - om))
                phi_tot = ((chi ** (1.0 / om)) * (phiH ** ((om - 1.0) / om)) + ((1.0 - chi) ** (1.0 / om)) * (phiF ** ((om - 1.0) / om))) ** (om / (om - 1.0))
            else:
                qH = pH / ban_scale
                phi_tot = ban_scale * phiH
            Phi = phi_tot / dPhi
        else:
            qH, phi_tot, Phi = 0.0, 0.0, 1.0

        if has_F_prod:
            if has_F_imp:
                pHs_eff = d_D * f_s * pHs
                qF = (chi * (pFs ** (1.0 - om)) + (1.0 - chi) * (pHs_eff ** (1.0 - om))) ** (1.0 / (1.0 - om))
                phis_tot = ((chi ** (1.0 / om)) * (phiFs ** ((om - 1.0) / om)) + ((1.0 - chi) ** (1.0 / om)) * (phiHs ** ((om - 1.0) / om))) ** (om / (om - 1.0))
            else:
                qF = pFs / ban_scale
                phis_tot = ban_scale * phiFs
            Phis = phis_tot / dPhi
        else:
            qF, phis_tot, Phis = 0.0, 0.0, 1.0

        if wedge_mode == "tariff_goods_compliance_data_importer":
            l_comp_H = ((d_Ds * f_s - 1.0) * pF * phiF / w) if active_pF else 0.0
            l_comp_F = ((d_D * f_s - 1.0) * pHs * phiHs / ws) if active_pHs else 0.0
        elif wedge_mode == "tariff_goods_compliance_data_exporter":
            l_comp_H = ((d_D * f_s - 1.0) * pHs * phiHs / w) if active_pHs else 0.0
            l_comp_F = ((d_Ds * f_s - 1.0) * pF * phiF / ws) if active_pF else 0.0
        else:
            l_comp_H, l_comp_F = 0.0, 0.0

        eqs = [
            math.log(P_idx_H),
            math.log(P_idx_F) - math.log(Ps),
            math.log(Y) - math.log(C + delta_K * K),
            math.log(Ys) - math.log(Cs + delta_K * Ks),
            math.log(N) - math.log(n + lH + lHs + l_comp_H),
            math.log(Ns) - math.log(ns + lFs + lF + l_comp_F),
            math.log(T_H) - math.log(A * (Phi ** aD_H) * (K ** aK_H) * (n ** aN_H)),
            math.log(T_F) - math.log(A * (Phis ** aD_F) * (Ks ** aK_F) * (ns ** aN_F)),
        ]
        if has_H_broker:
            eqs.append(math.log(PD * D) - math.log(gamma * (pH * phiH + pHs * phiHs_gross)))
        if has_H_prod:
            eqs.append(math.log(u_Phi * qH * Phi) - math.log(aD_H * MC * T_H))
        if has_F_broker:
            eqs.append(math.log(PDs * Ds) - math.log(gamma * (pFs * phiFs + pF * phiF_gross)))
        if has_F_prod:
            eqs.append(math.log(u_Phi * qF * Phis) - math.log(aD_F * MCs * T_F))
        if active_pHs:
            eqs.append(math.log(phiHs / phiFs) - math.log(((1.0 - chi) / chi) * ((d_D * f_s * pHs / pFs) ** (-om))))
        if active_pF:
            eqs.append(math.log(phiF / phiH) - math.log(((1.0 - chi) / chi) * ((d_Ds * f_s * pF / pH) ** (-om))))

        # Accounting, rebates, trade balance, and leakage
        if wedge_mode == "iceberg":
            exp_H = d_Ps * P_Hs * Y_Hs + pHs * phiHs_gross
            imp_H = d_P * P_F * Y_F + pF * phiF_gross
            T_reb_H, T_reb_F = 0.0, 0.0
            leakage = 0.0
            F_H = (P_H * Y_H + d_Ps * P_Hs * Y_Hs) - r * K - w * n - (pH * phiH + (d_Ds * f_s * pF * phiF if has_H_imp else 0.0))
            F_F = (P_Fs * Y_Fs + d_P * P_F * Y_F) - rs * Ks - ws * ns - (pFs * phiFs + (d_D * f_s * pHs * phiHs if has_F_imp else 0.0))
        elif wedge_mode == "rebate_exporter_dD":
            # Importer keeps goods tariff (d_P - 1); exporter keeps data export barrier (d_D*f_s - 1)
            exp_H = P_Hs * Y_Hs + (d_D * f_s * pHs * phiHs if active_pHs else 0.0)
            imp_H = P_F * Y_F + (d_Ds * f_s * pF * phiF if active_pF else 0.0)
            T_reb_H = (d_P - 1.0) * P_F * Y_F + ((d_D * f_s - 1.0) * pHs * phiHs if active_pHs else 0.0)
            T_reb_F = (d_Ps - 1.0) * P_Hs * Y_Hs + ((d_Ds * f_s - 1.0) * pF * phiF if active_pF else 0.0)
            leakage = 0.0
            F_H = (P_H * Y_H + P_Hs * Y_Hs) - r * K - w * n - (pH * phiH + (d_Ds * f_s * pF * phiF if has_H_imp else 0.0))
            F_F = (P_Fs * Y_Fs + P_F * Y_F) - rs * Ks - ws * ns - (pFs * phiFs + (d_D * f_s * pHs * phiHs if has_F_imp else 0.0))
        elif wedge_mode == "rebate_importer_dD":
            exp_H = P_Hs * Y_Hs + (pHs * phiHs if active_pHs else 0.0)
            imp_H = P_F * Y_F + (pF * phiF if active_pF else 0.0)
            T_reb_H = (d_P - 1.0) * P_F * Y_F + ((d_Ds * f_s - 1.0) * pF * phiF if active_pF else 0.0)
            T_reb_F = (d_Ps - 1.0) * P_Hs * Y_Hs + ((d_D * f_s - 1.0) * pHs * phiHs if active_pHs else 0.0)
            leakage = 0.0
            F_H = (P_H * Y_H + P_Hs * Y_Hs) - r * K - w * n - (pH * phiH + (d_Ds * f_s * pF * phiF if has_H_imp else 0.0))
            F_F = (P_Fs * Y_Fs + P_F * Y_F) - rs * Ks - ws * ns - (pFs * phiFs + (d_D * f_s * pHs * phiHs if has_F_imp else 0.0))
        elif wedge_mode == "tariff_goods_compliance_data_importer":
            exp_H = P_Hs * Y_Hs + (pHs * phiHs if active_pHs else 0.0)
            imp_H = P_F * Y_F + (pF * phiF if active_pF else 0.0)
            T_reb_H = (d_P - 1.0) * P_F * Y_F
            T_reb_F = (d_Ps - 1.0) * P_Hs * Y_Hs
            leakage = 0.0
            F_H = (P_H * Y_H + P_Hs * Y_Hs) - r * K - w * n - (pH * phiH + (d_Ds * f_s * pF * phiF if has_H_imp else 0.0))
            F_F = (P_Fs * Y_Fs + P_F * Y_F) - rs * Ks - ws * ns - (pFs * phiFs + (d_D * f_s * pHs * phiHs if has_F_imp else 0.0))
        elif wedge_mode == "tariff_goods_compliance_data_exporter":
            exp_H = P_Hs * Y_Hs + (d_D * f_s * pHs * phiHs if active_pHs else 0.0)
            imp_H = P_F * Y_F + (d_Ds * f_s * pF * phiF if active_pF else 0.0)
            T_reb_H = (d_P - 1.0) * P_F * Y_F
            T_reb_F = (d_Ps - 1.0) * P_Hs * Y_Hs
            leakage = 0.0
            F_H = (P_H * Y_H + P_Hs * Y_Hs) - r * K - w * n - (pH * phiH + (d_Ds * f_s * pF * phiF if has_H_imp else 0.0))
            F_F = (P_Fs * Y_Fs + P_F * Y_F) - rs * Ks - ws * ns - (pFs * phiFs + (d_D * f_s * pHs * phiHs if has_F_imp else 0.0))
        elif wedge_mode == "unrebated":
            exp_H = P_Hs * Y_Hs + (pHs * phiHs if active_pHs else 0.0)
            imp_H = P_F * Y_F + (pF * phiF if active_pF else 0.0)
            T_reb_H, T_reb_F = 0.0, 0.0
            leakage = (
                (d_P - 1.0) * P_F * Y_F
                + (d_Ps - 1.0) * P_Hs * Y_Hs
                + ((d_Ds * f_s - 1.0) * pF * phiF if active_pF else 0.0)
                + ((d_D * f_s - 1.0) * pHs * phiHs if active_pHs else 0.0)
            )
            F_H = (P_H * Y_H + P_Hs * Y_Hs) - r * K - w * n - (pH * phiH + (d_Ds * f_s * pF * phiF if has_H_imp else 0.0))
            F_F = (P_Fs * Y_Fs + P_F * Y_F) - rs * Ks - ws * ns - (pFs * phiFs + (d_D * f_s * pHs * phiHs if has_F_imp else 0.0))
        else:
            raise ValueError(f"Unknown wedge_mode={wedge_mode}")

        if risk_sharing_mode == "balanced_trade":
            eqs.append(math.log(exp_H) - math.log(imp_H))

        hh_gap_H = (C + delta_K * K) - (w * N + r * K + PD * D + F_H + T_reb_H)
        hh_gap_F = Ps * (Cs + delta_K * Ks) - (ws * Ns + rs * Ks + PDs * Ds + F_F + T_reb_F)
        # hh_gap = Expenditure - Income = -CA, so hh_gap_H + hh_gap_F == -(CA_H + CA_F) == +leakage
        nipa_sum_err = abs((hh_gap_H + hh_gap_F) - leakage)

        theta_Pareto = ((Cs / C) ** (-sigma)) / Ps
        u_H = (C ** (1.0 - sigma)) / (1.0 - sigma) - Omega * (N ** (1.0 + eta)) / (1.0 + eta) - Pi * (1.0 + b * I_H) * pi_s * (D ** 2)
        u_F = (Cs ** (1.0 - sigma)) / (1.0 - sigma) - Omega * (Ns ** (1.0 + eta)) / (1.0 + eta) - Pi * (1.0 + b * I_F) * pi_s * (Ds ** 2)
        state = {
            "C": C, "Cs": Cs, "Ps": Ps, "N": N, "Ns": Ns, "n": n, "ns": ns,
            "Y": Y, "Ys": Ys, "T_H": T_H, "T_F": T_F, "K": K, "Ks": Ks,
            "I": delta_K * K, "Is": delta_K * Ks, "MC": MC, "MCs": MCs,
            "P_H": P_H, "P_Hs": P_Hs, "P_Fs": P_Fs, "P_F": P_F,
            "Y_H": Y_H, "Y_Hs": Y_Hs, "Y_Fs": Y_Fs, "Y_F": Y_F,
            "w": w, "ws": ws, "r": r, "rs": rs,
            "D": D, "Ds": Ds, "PD": PD, "PDs": PDs,
            "lH": lH, "lHs": lHs, "lFs": lFs, "lF": lF, "l_comp_H": l_comp_H, "l_comp_F": l_comp_F,
            "phiH": phiH, "phiHs": phiHs, "phiFs": phiFs, "phiF": phiF,
            "phi_tot": phi_tot, "phis_tot": phis_tot, "Phi": Phi, "Phis": Phis,
            "qH": qH, "qF": qF, "pH": pH, "pHs": pHs, "pFs": pFs, "pF": pF,
            "F_H": F_H, "F_F": F_F, "leakage": leakage, "nipa_sum_err": nipa_sum_err,
            "hh_gap_H": hh_gap_H, "hh_gap_F": hh_gap_F,
            "theta_Pareto": theta_Pareto, "I_H": I_H, "I_F": I_F,
            "u_H": u_H, "u_F": u_F, "U_H": u_H / (1.0 - beta), "U_F": u_F / (1.0 - beta),
            "aD_H": aD_H, "aK_H": aK_H, "aN_H": aN_H, "aD_F": aD_F, "aK_F": aK_F, "aN_F": aN_F,
        }
        return np.array(eqs, dtype=float), state

    if x0 is None:
        guess_map = {
            "C": math.log(2.5), "Ps": 0.0, "N": math.log(0.6), "Ns": math.log(0.6),
            "Y": math.log(3.5), "Ys": math.log(3.5), "MC": math.log(0.8), "MCs": math.log(0.8),
            "D": math.log(0.12), "pH": math.log(5.0), "Ds": math.log(0.12), "pFs": math.log(5.0),
            "pHs": math.log(5.0), "pF": math.log(5.0), "Cs": math.log(2.5),
        }
        x0 = np.array([guess_map[nm] for nm in names], dtype=float)

    sol = least_squares(lambda v: eval_system(v)[0], x0, bounds=(-25.0, 25.0), ftol=1e-13, xtol=1e-13, gtol=1e-13, max_nfev=4000)
    res_vec, state = eval_system(sol.x)
    max_res = float(np.max(np.abs(res_vec)))
    assert max_res < 1e-9, f"Open SS failed: xi_H={xi_H}, xi_F={xi_F}, regime={regime}, max_res={max_res}"
    assert state["nipa_sum_err"] < 1e-10, f"NIPA sum err={state['nipa_sum_err']}"
    if risk_sharing_mode == "balanced_trade" and wedge_mode != "unrebated":
        assert abs(state["hh_gap_H"]) < 1e-10 and abs(state["hh_gap_F"]) < 1e-10, (
            f"Balanced budget failed: hh_gap_H={state['hh_gap_H']}, hh_gap_F={state['hh_gap_F']}"
        )
    state["max_res"] = max_res
    state["x_sol"] = sol.x
    state["var_names"] = names
    return state


def scan_xi_grid(
    xis: np.ndarray,
    xi_F: float,
    regime: str,
    **kwargs: Any,
) -> list[dict[str, Any]]:
    """Solve along xi_H grid via continuation from xi_H = xi_F (or nearest positive)."""
    n = len(xis)
    out: list[dict[str, Any]] = [{} for _ in range(n)]
    pos_idx = [i for i, x in enumerate(xis) if x > 1e-12]
    anchor = min(pos_idx, key=lambda i: abs(xis[i] - xi_F))
    out[anchor] = solve_two_country_ss(float(xis[anchor]), xi_F, regime, **kwargs)
    x_cur = out[anchor]["x_sol"].copy()
    for i in range(anchor + 1, n):
        out[i] = solve_two_country_ss(float(xis[i]), xi_F, regime, x0=x_cur, **kwargs)
        x_cur = out[i]["x_sol"].copy()
    x_cur = out[anchor]["x_sol"].copy()
    for i in range(anchor - 1, -1, -1):
        if xis[i] <= 1e-12:
            # Extract shared variables from i+1 solution for clean warm-start at xi_H=0
            prev = out[i + 1]
            prev_map = {nm: prev["x_sol"][k] for k, nm in enumerate(prev["var_names"])}
            # Determine names needed at xi_H = 0
            temp_kw = dict(kwargs)
            x0_zero = None
            out[i] = solve_two_country_ss(0.0, xi_F, regime, x0=x0_zero, **temp_kw)
        else:
            out[i] = solve_two_country_ss(float(xis[i]), xi_F, regime, x0=x_cur, **kwargs)
            x_cur = out[i]["x_sol"].copy()
    return out


def extract_interval(xis: np.ndarray, cond: np.ndarray) -> list[float] | None:
    hits = xis[cond]
    if len(hits) == 0:
        return None
    return [round(float(hits[0]), 2), round(float(hits[-1]), 2)]


def run_step2() -> dict[str, Any]:
    xis = np.round(np.linspace(0.0, 1.75, 176), 4)
    ban_scale_val = BASE_PARAMS["chi"] ** (1.0 / (BASE_PARAMS["omega"] - 1.0))

    specs = {
        "original_ccwz": {
            "prod_mode": "irs", "markup_mode": "ccwz_m", "goods_ces_mode": "unweighted",
            "risk_sharing_mode": "unit_rs", "wedge_mode": "unrebated", "scale_ban_data_ces": False,
        },
        "repaired_A_love_variety": {
            "prod_mode": "crs", "markup_mode": "gm_rho", "goods_ces_mode": "unweighted",
            "risk_sharing_mode": "balanced_trade", "wedge_mode": "rebate_exporter_dD", "scale_ban_data_ces": True,
        },
        "repaired_B_gm_normalized": {
            "prod_mode": "crs", "markup_mode": "gm_rho", "goods_ces_mode": "share_05",
            "risk_sharing_mode": "balanced_trade", "wedge_mode": "rebate_exporter_dD", "scale_ban_data_ces": True,
        },
    }

    table2_summary: dict[str, Any] = {}
    curves_xi1: dict[str, Any] = {}

    for spec_name, kw in specs.items():
        closed_mode = "irs" if kw["prod_mode"] == "irs" else "crs"
        c_scale = ban_scale_val if kw["scale_ban_data_ces"] else 1.0
        closed_arr = [solve_closed_ss(float(x), closed_mode, data_scale=c_scale) for x in xis]
        UC = np.array([c["U"] for c in closed_arr])
        table2_summary[spec_name] = {}

        for xi_F in (0.5, 1.0, 1.5):
            U_Fc = solve_closed_ss(xi_F, closed_mode, data_scale=c_scale)["U"]
            goods_arr = scan_xi_grid(xis, xi_F, "goods", **kw)
            UH_g = np.array([s["U_H"] for s in goods_arr])
            UF_g = np.array([s["U_F"] for s in goods_arr])

            if spec_name == "repaired_B_gm_normalized" and xi_F == 1.0:
                idx1 = int(np.argmin(np.abs(xis - 1.0)))
                assert abs(UH_g[idx1] - UC[idx1]) < 1e-9, f"Repaired B Closed-Goods mismatch H: {UH_g[idx1]} vs {UC[idx1]}"
                assert abs(UF_g[idx1] - U_Fc) < 1e-9, f"Repaired B Closed-Goods mismatch F: {UF_g[idx1]} vs {U_Fc}"

            cases = [
                ("goods_only", "goods", 1.0),
                ("unilateral_F_imp", "F_imp", 1.0),
                ("unilateral_H_imp", "H_imp", 1.0),
                ("open_dDs_1.0", "open", 1.0),
                ("open_dDs_1.5", "open", 1.5),
                ("open_dDs_2.0", "open", 2.0),
            ]
            row_dict: dict[str, Any] = {}
            for cname, reg, dDs in cases:
                arr = goods_arr if cname == "goods_only" else scan_xi_grid(xis, xi_F, reg, d_Ds=dDs, **kw)
                UH = np.array([s["U_H"] for s in arr])
                UF = np.array([s["U_F"] for s in arr])

                # Continuity check across xi_H = 0.00 -> 0.01 for Foreign welfare in open/F_imp
                if reg in ("open", "F_imp"):
                    assert abs(UF[0] - UF[1]) < 0.5, f"xi_H=0 discontinuity in {spec_name}/{reg}: {UF[0]} vs {UF[1]}"

                trade_ok = (UH > UC + 1e-12) & (UF > U_Fc + 1e-12)
                data_only_ok = ((UH > UH_g + 1e-12) & (UF > UF_g + 1e-12)) if cname != "goods_only" else None
                # CCWZ Table 2 defines F_data as intersection of trade feasibility and positive data flow gain
                data_table2_ok = (trade_ok & data_only_ok) if data_only_ok is not None else None
                row_dict[cname] = {
                    "F_trade": extract_interval(xis, trade_ok),
                    "F_data": extract_interval(xis, data_table2_ok) if data_table2_ok is not None else None,
                    "F_data_unrestricted": extract_interval(xis, data_only_ok) if data_only_ok is not None else None,
                }
                if xi_F == 1.0 and spec_name not in curves_xi1:
                    curves_xi1[spec_name] = {"xis": xis.tolist(), "closed": closed_arr}
                if xi_F == 1.0 and cname in ("goods_only", "unilateral_F_imp", "unilateral_H_imp", "open_dDs_1.0"):
                    ce_H_vs_c = [
                        100.0 * consumption_equivalent(c["C"], c["N"], c["D"], 0.0, s["u_H"])
                        for c, s in zip(closed_arr, arr)
                    ]
                    c_F_ref = solve_closed_ss(1.0, closed_mode, data_scale=c_scale)
                    ce_F_vs_c = [
                        100.0 * consumption_equivalent(c_F_ref["C"], c_F_ref["N"], c_F_ref["D"], 0.0, s["u_F"])
                        for s in arr
                    ]
                    ce_H_vs_g = [
                        100.0 * consumption_equivalent(g["C"], g["N"], g["D"], g["I_H"], s["u_H"])
                        for g, s in zip(goods_arr, arr)
                    ]
                    ce_F_vs_g = [
                        100.0 * consumption_equivalent(g["Cs"], g["Ns"], g["Ds"], g["I_F"], s["u_F"])
                        for g, s in zip(goods_arr, arr)
                    ]
                    curves_xi1[spec_name][cname] = {
                        "U_H": UH.tolist(),
                        "U_F": UF.tolist(),
                        "ce_H_vs_closed_pct": ce_H_vs_c,
                        "ce_F_vs_closed_pct": ce_F_vs_c,
                        "ce_H_vs_goods_pct": ce_H_vs_g,
                        "ce_F_vs_goods_pct": ce_F_vs_g,
                        "D_H": [s["D"] for s in arr],
                        "D_F": [s["Ds"] for s in arr],
                        "Phi_H": [s["Phi"] for s in arr],
                        "Phi_F": [s["Phis"] for s in arr],
                        "T_H": [s["T_H"] for s in arr],
                        "T_F": [s["T_F"] for s in arr],
                        "Ps": [s["Ps"] for s in arr],
                        "max_nipa_err": max(s["nipa_sum_err"] for s in arr),
                        "max_hh_gap": max(max(abs(s["hh_gap_H"]), abs(s["hh_gap_F"])) for s in arr) if kw["risk_sharing_mode"] == "balanced_trade" else None,
                    }
            if xi_F == 1.0:
                curves_xi1[spec_name]["U_closed_H"] = UC.tolist()
                curves_xi1[spec_name]["U_closed_F"] = float(U_Fc)
            table2_summary[spec_name][f"xi_F={xi_F}"] = row_dict

    # Assert exact reproduction of CCWZ Table 2 at xi* = 1.0
    orig_t2_1 = table2_summary["original_ccwz"]["xi_F=1.0"]
    assert orig_t2_1["goods_only"]["F_trade"] == [0.75, 1.22], orig_t2_1
    assert orig_t2_1["open_dDs_1.0"]["F_trade"] == [0.48, 1.61], orig_t2_1
    assert orig_t2_1["open_dDs_1.0"]["F_data"] == [0.48, 1.61], orig_t2_1
    assert orig_t2_1["unilateral_F_imp"]["F_data"] == [0.47, 1.19], orig_t2_1
    assert orig_t2_1["unilateral_H_imp"]["F_data"] == [0.78, 1.75], orig_t2_1

    # 1-fix-at-a-time ablation at xi* = 1.0
    ablation_configs = [
        ("0_Original_CCWZ", dict(prod_mode="irs", markup_mode="ccwz_m", goods_ces_mode="unweighted", risk_sharing_mode="unit_rs", wedge_mode="unrebated", scale_ban_data_ces=False)),
        ("1_Fix_CRS_only", dict(prod_mode="crs", markup_mode="ccwz_m", goods_ces_mode="unweighted", risk_sharing_mode="unit_rs", wedge_mode="unrebated", scale_ban_data_ces=False)),
        ("2_Fix_Markup_1.05_only", dict(prod_mode="irs", markup_mode="gm_rho", goods_ces_mode="unweighted", risk_sharing_mode="unit_rs", wedge_mode="unrebated", scale_ban_data_ces=False)),
        ("3_Fix_BalancedTrade_only", dict(prod_mode="irs", markup_mode="ccwz_m", goods_ces_mode="unweighted", risk_sharing_mode="balanced_trade", wedge_mode="unrebated", scale_ban_data_ces=False)),
        ("4_Fix_BanScale_only", dict(prod_mode="irs", markup_mode="ccwz_m", goods_ces_mode="unweighted", risk_sharing_mode="unit_rs", wedge_mode="unrebated", scale_ban_data_ces=True)),
        ("5_Fix_GoodsCES_share05_only", dict(prod_mode="irs", markup_mode="ccwz_m", goods_ces_mode="share_05", risk_sharing_mode="unit_rs", wedge_mode="unrebated", scale_ban_data_ces=False)),
        ("6_All_4_Fixes_LoveVariety", specs["repaired_A_love_variety"]),
        ("7_All_4_Fixes_GM_Normalized", specs["repaired_B_gm_normalized"]),
    ]
    ablation_res: list[dict[str, Any]] = []
    for label, kw in ablation_configs:
        cm = "irs" if kw["prod_mode"] == "irs" else "crs"
        cs = ban_scale_val if kw["scale_ban_data_ces"] else 1.0
        uc = np.array([solve_closed_ss(float(x), cm, data_scale=cs)["U"] for x in xis])
        ufc = solve_closed_ss(1.0, cm, data_scale=cs)["U"]
        g_arr = scan_xi_grid(xis, 1.0, "goods", **kw)
        o_arr = scan_xi_grid(xis, 1.0, "open", **kw)
        uh_g = np.array([s["U_H"] for s in g_arr]); uf_g = np.array([s["U_F"] for s in g_arr])
        uh_o = np.array([s["U_H"] for s in o_arr]); uf_o = np.array([s["U_F"] for s in o_arr])
        ablation_res.append({
            "step": label,
            "goods_F_trade": extract_interval(xis, (uh_g > uc + 1e-12) & (uf_g > ufc + 1e-12)),
            "open_F_trade": extract_interval(xis, (uh_o > uc + 1e-12) & (uf_o > ufc + 1e-12)),
            "open_F_data": extract_interval(xis, (uh_o > uc + 1e-12) & (uf_o > ufc + 1e-12) & (uh_o > uh_g + 1e-12) & (uf_o > uf_g + 1e-12)),
            "open_F_data_unrestricted": extract_interval(xis, (uh_o > uh_g + 1e-12) & (uf_o > uf_g + 1e-12)),
        })

    curves_clean: dict[str, Any] = {}
    for sn, d in curves_xi1.items():
        curves_clean[sn] = {k: v for k, v in d.items() if k != "closed"}
        curves_clean[sn]["closed_Y"] = [c["Y"] for c in d["closed"]]
        curves_clean[sn]["closed_C"] = [c["C"] for c in d["closed"]]
        curves_clean[sn]["closed_D"] = [c["D"] for c in d["closed"]]
        curves_clean[sn]["closed_Phi"] = [c["Phi"] for c in d["closed"]]

    return {
        "table2": table2_summary,
        "ablation_xiF_1": ablation_res,
        "curves_xiF_1": curves_clean,
    }


# ===========================================================================
# STEP 3: Symmetric Policy Game (WP Figs 5 & 6)
# ===========================================================================
def run_step3() -> dict[str, Any]:
    """Best-response surfaces, Nash equilibrium, and welfare contours under 4 policy closures."""
    models = {
        "original_unrebated": dict(
            prod_mode="irs", markup_mode="ccwz_m", goods_ces_mode="unweighted",
            risk_sharing_mode="unit_rs", wedge_mode="unrebated", scale_ban_data_ces=False,
        ),
        "repaired_rebate_exporter_dD": dict(
            prod_mode="crs", markup_mode="gm_rho", goods_ces_mode="share_05",
            risk_sharing_mode="balanced_trade", wedge_mode="rebate_exporter_dD", scale_ban_data_ces=True,
        ),
        "repaired_rebate_importer_dD": dict(
            prod_mode="crs", markup_mode="gm_rho", goods_ces_mode="share_05",
            risk_sharing_mode="balanced_trade", wedge_mode="rebate_importer_dD", scale_ban_data_ces=True,
        ),
        "repaired_iceberg": dict(
            prod_mode="crs", markup_mode="gm_rho", goods_ces_mode="share_05",
            risk_sharing_mode="balanced_trade", wedge_mode="iceberg", scale_ban_data_ces=True,
        ),
        "repaired_hybrid_compliance_importer": dict(
            prod_mode="crs", markup_mode="gm_rho", goods_ces_mode="share_05",
            risk_sharing_mode="balanced_trade", wedge_mode="tariff_goods_compliance_data_importer", scale_ban_data_ces=True,
        ),
        "repaired_hybrid_compliance_exporter": dict(
            prod_mode="crs", markup_mode="gm_rho", goods_ces_mode="share_05",
            risk_sharing_mode="balanced_trade", wedge_mode="tariff_goods_compliance_data_exporter", scale_ban_data_ces=True,
        ),
    }

    grid_opp = np.array([1.0, 1.5, 2.0, 2.5, 3.0])
    grid_own_P = np.linspace(1.0, 3.0, 9)
    grid_own_D = np.linspace(1.0, 3.0, 9)

    results: dict[str, Any] = {}
    for mname, kw in models.items():
        free_ss = solve_two_country_ss(1.0, 1.0, "open", d_P=1.0, d_Ps=1.0, d_D=1.0, d_Ds=1.0, **kw)
        x_base = free_ss["x_sol"]

        def eval_UH(dP: float, dD: float, dPs: float, dDs: float, x_init: np.ndarray = x_base) -> tuple[float, dict[str, Any]]:
            st = solve_two_country_ss(1.0, 1.0, "open", d_P=dP, d_Ps=dPs, d_D=dD, d_Ds=dDs, x0=x_init, **kw)
            return st["U_H"], st

        br_dP = np.zeros((len(grid_opp), len(grid_opp)))
        br_dD = np.zeros((len(grid_opp), len(grid_opp)))
        max_leak = 0.0
        max_hh_gap = 0.0

        for j, dPs_v in enumerate(grid_opp):
            for i, dDs_v in enumerate(grid_opp):
                best_u = -1e18
                best_pair = (1.0, 1.0)
                x_warm = x_base
                for dP_v in grid_own_P:
                    for dD_v in grid_own_D:
                        u_val, st = eval_UH(float(dP_v), float(dD_v), float(dPs_v), float(dDs_v), x_warm)
                        x_warm = st["x_sol"]
                        max_leak = max(max_leak, abs(st["leakage"]))
                        if kw["risk_sharing_mode"] == "balanced_trade":
                            max_hh_gap = max(max_hh_gap, abs(st["hh_gap_H"]), abs(st["hh_gap_F"]))
                        if u_val > best_u:
                            best_u = u_val
                            best_pair = (float(dP_v), float(dD_v))
                opt = minimize(
                    lambda z: -eval_UH(float(z[0]), float(z[1]), float(dPs_v), float(dDs_v))[0],
                    x0=np.array(best_pair),
                    method="L-BFGS-B",
                    bounds=[(1.0, 3.0), (1.0, 3.0)],
                    options={"ftol": 1e-10, "eps": 1e-4},
                )
                br_dP[j, i] = float(opt.x[0])
                br_dD[j, i] = float(opt.x[1])

        # Symmetric Nash equilibrium via best-response fixed-point iteration
        dP_ne, dD_ne = float(br_dP[0, 0]), float(br_dD[0, 0])
        converged = False
        for _ in range(20):
            opt_ne = minimize(
                lambda z: -eval_UH(float(z[0]), float(z[1]), dP_ne, dD_ne)[0],
                x0=np.array([dP_ne, dD_ne]),
                method="L-BFGS-B",
                bounds=[(1.0, 4.0), (1.0, 4.0)],
                options={"ftol": 1e-10, "eps": 1e-4},
            )
            new_dP, new_dD = float(opt_ne.x[0]), float(opt_ne.x[1])
            if abs(new_dP - dP_ne) < 1e-4 and abs(new_dD - dD_ne) < 1e-4:
                dP_ne, dD_ne = new_dP, new_dD
                converged = True
                break
            dP_ne, dD_ne = new_dP, new_dD
        assert converged, f"Step 3 NE did not converge for {mname}"
        assert dP_ne < 3.99 and dD_ne < 3.99, f"Step 3 NE hit upper bound for {mname}"
        ne_ss = solve_two_country_ss(1.0, 1.0, "open", d_P=dP_ne, d_Ps=dP_ne, d_D=dD_ne, d_Ds=dD_ne, **kw)
        sym15_ss = solve_two_country_ss(1.0, 1.0, "open", d_P=1.0, d_Ps=1.0, d_D=1.5, d_Ds=1.5, x0=x_base, **kw)
        uni15_ss = solve_two_country_ss(1.0, 1.0, "open", d_P=1.0, d_Ps=1.0, d_D=1.5, d_Ds=1.0, x0=x_base, **kw)

        # Fig 6(a)-(b) and (c)-(d)
        g6_axis = np.linspace(1.0, 5.0, 9)
        fig6_H_ab = np.zeros((len(g6_axis), len(g6_axis)))
        fig6_F_ab = np.zeros((len(g6_axis), len(g6_axis)))
        fig6_H_cd = np.zeros((len(g6_axis), len(g6_axis)))
        fig6_F_cd = np.zeros((len(g6_axis), len(g6_axis)))
        x_w = x_base
        for j, dP_v in enumerate(g6_axis):
            for i, dD_v in enumerate(g6_axis):
                st = solve_two_country_ss(1.0, 1.0, "open", d_P=float(dP_v), d_Ps=1.0, d_D=float(dD_v), d_Ds=1.0, x0=x_w, **kw)
                x_w = st["x_sol"]
                fig6_H_ab[j, i] = 100.0 * consumption_equivalent(free_ss["C"], free_ss["N"], free_ss["D"], free_ss["I_H"], st["u_H"])
                fig6_F_ab[j, i] = 100.0 * consumption_equivalent(free_ss["Cs"], free_ss["Ns"], free_ss["Ds"], free_ss["I_F"], st["u_F"])
        x_w = x_base
        for j, dDs_v in enumerate(g6_axis):
            for i, dD_v in enumerate(g6_axis):
                st = solve_two_country_ss(1.0, 1.0, "open", d_P=1.0, d_Ps=1.0, d_D=float(dD_v), d_Ds=float(dDs_v), x0=x_w, **kw)
                x_w = st["x_sol"]
                fig6_H_cd[j, i] = 100.0 * consumption_equivalent(free_ss["C"], free_ss["N"], free_ss["D"], free_ss["I_H"], st["u_H"])
                fig6_F_cd[j, i] = 100.0 * consumption_equivalent(free_ss["Cs"], free_ss["Ns"], free_ss["Ds"], free_ss["I_F"], st["u_F"])

        results[mname] = {
            "grid_opp": grid_opp.tolist(),
            "br_dP": br_dP.tolist(),
            "br_dD": br_dD.tolist(),
            "br_dP_min": float(np.min(br_dP)),
            "br_dP_max": float(np.max(br_dP)),
            "br_dD_min": float(np.min(br_dD)),
            "br_dD_max": float(np.max(br_dD)),
            "nash_eq": {
                "d_P": dP_ne,
                "d_D": dD_ne,
                "ce_vs_free_pct": 100.0 * consumption_equivalent(free_ss["C"], free_ss["N"], free_ss["D"], free_ss["I_H"], ne_ss["u_H"]),
                "l_comp_share_pct": 100.0 * ne_ss["l_comp_H"] / ne_ss["N"],
                "leakage": float(ne_ss["leakage"]),
                "nipa_sum_err": float(ne_ss["nipa_sum_err"]),
            },
            "benchmark_dD_15": {
                "sym_dD_15": {
                    "ce_H_pct": 100.0 * consumption_equivalent(free_ss["C"], free_ss["N"], free_ss["D"], free_ss["I_H"], sym15_ss["u_H"]),
                    "ce_F_pct": 100.0 * consumption_equivalent(free_ss["Cs"], free_ss["Ns"], free_ss["Ds"], free_ss["I_F"], sym15_ss["u_F"]),
                    "l_comp_share_H_pct": 100.0 * sym15_ss["l_comp_H"] / sym15_ss["N"],
                    "l_comp_share_F_pct": 100.0 * sym15_ss["l_comp_F"] / sym15_ss["Ns"],
                },
                "uni_dD_15": {
                    "ce_H_pct": 100.0 * consumption_equivalent(free_ss["C"], free_ss["N"], free_ss["D"], free_ss["I_H"], uni15_ss["u_H"]),
                    "ce_F_pct": 100.0 * consumption_equivalent(free_ss["Cs"], free_ss["Ns"], free_ss["Ds"], free_ss["I_F"], uni15_ss["u_F"]),
                    "l_comp_share_H_pct": 100.0 * uni15_ss["l_comp_H"] / uni15_ss["N"],
                    "l_comp_share_F_pct": 100.0 * uni15_ss["l_comp_F"] / uni15_ss["Ns"],
                },
            },
            "max_leakage_on_grid": max_leak,
            "max_hh_gap_on_grid": max_hh_gap if kw["risk_sharing_mode"] == "balanced_trade" else None,
            "fig6_axis": g6_axis.tolist(),
            "fig6_H_ab_ce_pct": fig6_H_ab.tolist(),
            "fig6_F_ab_ce_pct": fig6_F_ab.tolist(),
            "fig6_H_cd_ce_pct": fig6_H_cd.tolist(),
            "fig6_F_cd_ce_pct": fig6_F_cd.tolist(),
        }
    return results


# ===========================================================================
# STEP 4: Exact Numerical Log-Linearization + Klein (2000) QZ Solver
# ===========================================================================
def solve_klein_qz(A_mat: np.ndarray, B_mat: np.ndarray, C_mat: np.ndarray, rho_Z: np.ndarray, n_states: int) -> dict[str, Any]:
    """Solve A * E_t[X_{t+1}] + B * X_t + C * Z_t = 0 with X_t = [S_t; J_t]."""
    n_tot = A_mat.shape[0]
    S, T, alpha, beta, Q_schur, Z_schur = ordqz(
        A_mat, -B_mat, sort=lambda al, be: np.abs(be) < np.abs(al) * (1.0 - 1e-8)
    )
    abs_lam = np.where(np.abs(alpha) > 1e-12, np.abs(beta) / np.maximum(np.abs(alpha), 1e-12), np.inf)
    n_stable = int(np.sum(abs_lam < 1.0 - 1e-8))
    if n_stable != n_states:
        raise RuntimeError(f"Blanchard-Kahn violation: n_stable={n_stable} != n_states={n_states}; eigs={np.sort(abs_lam)}")

    Z11 = Z_schur[:n_states, :n_states]
    Z21 = Z_schur[n_states:, :n_states]
    S11 = S[:n_states, :n_states]
    T11 = T[:n_states, :n_states]
    S12 = S[:n_states, n_states:]
    T12 = T[:n_states, n_states:]
    S22 = S[n_states:, n_states:]
    T22 = T[n_states:, n_states:]

    F = Z21 @ np.linalg.inv(Z11)
    P_s = Z11 @ np.linalg.solve(S11, T11) @ np.linalg.inv(Z11)

    QtC = Q_schur.T @ C_mat
    C1 = QtC[:n_states, :]
    C2 = QtC[n_states:, :]

    n_u = n_tot - n_states
    n_z = rho_Z.shape[0]
    K_sys = np.kron(rho_Z.T, S22) - np.kron(np.eye(n_z), T22)
    M = np.linalg.solve(K_sys, -C2.reshape(-1, order="F")).reshape((n_u, n_z), order="F")

    Z12 = Z_schur[:n_states, n_states:]
    Z22 = Z_schur[n_states:, n_states:]
    R_j = (Z22 - F @ Z12) @ M
    R_s = Z12 @ M @ rho_Z + Z11 @ np.linalg.solve(S11, (T12 - T11 @ np.linalg.solve(Z11, Z12)) @ M - S12 @ M @ rho_Z - C1)

    H_S = np.vstack([np.eye(n_states), F])
    H_Z = np.vstack([np.zeros((n_states, n_z)), R_j])
    P_next = H_S @ P_s
    Q_next = H_S @ R_s + H_Z @ rho_Z

    res_state = float(np.max(np.abs(A_mat @ P_next + B_mat @ H_S)))
    res_shock = float(np.max(np.abs(A_mat @ Q_next + B_mat @ H_Z + C_mat)))
    assert res_state < 1e-8, f"Klein state residual too high: {res_state}"
    assert res_shock < 1e-8, f"Klein shock residual too high: {res_shock}"

    return {
        "n_states": n_states,
        "n_stable": n_stable,
        "max_stable_eig": float(np.max(abs_lam[abs_lam < 1.0 - 1e-8])),
        "min_unstable_eig": float(np.min(abs_lam[abs_lam >= 1.0 - 1e-8])),
        "res_state": res_state,
        "res_shock": res_shock,
        "A_mat": A_mat,
        "B_mat": B_mat,
        "C_mat": C_mat,
        "P_s": P_s,
        "R_s": R_s,
        "F": F,
        "R_j": R_j,
    }


def simulate_irf(sol: dict[str, Any], rho_Z: np.ndarray, shock_idx: int, shock_size: float = 0.01, horizon: int = 40) -> tuple[dict[str, np.ndarray], float]:
    n_s = sol["n_states"]
    n_z = rho_Z.shape[0]
    S_hist = np.zeros((horizon, n_s))
    J_hist = np.zeros((horizon, sol["F"].shape[0]))
    Z_hist = np.zeros((horizon, n_z))
    Z_cur = np.zeros(n_z)
    Z_cur[shock_idx] = shock_size
    S_cur = np.zeros(n_s)
    for t in range(horizon):
        Z_hist[t] = Z_cur
        S_hist[t] = S_cur
        J_hist[t] = sol["F"] @ S_cur + sol["R_j"] @ Z_cur
        S_cur = sol["P_s"] @ S_cur + sol["R_s"] @ Z_cur
        Z_cur = rho_Z @ Z_cur
    # Verify exact linearized system residual along the full expected IRF path
    X_hist = np.hstack([S_hist, J_hist])
    max_traj_res = 0.0
    for t in range(horizon - 1):
        res_t = sol["A_mat"] @ X_hist[t + 1] + sol["B_mat"] @ X_hist[t] + sol["C_mat"] @ Z_hist[t]
        max_traj_res = max(max_traj_res, float(np.max(np.abs(res_t))))
    assert max_traj_res < 1e-10, f"IRF trajectory residual too high: {max_traj_res}"
    return {"S": S_hist, "J": J_hist, "Z": Z_hist}, max_traj_res


def linearize_and_solve_closed(
    prod_mode: str = "crs",
    delta_Phi: float = 0.025,
    p: dict[str, float] = BASE_PARAMS,
) -> dict[str, Any]:
    """Solve dynamic closed economy via numerical log-linearization + Klein QZ."""
    p_local = dict(p)
    p_local["delta_Phi"] = delta_Phi
    ss = solve_closed_ss(1.0, prod_mode, p=p_local)

    beta, sigma, eta, Omega = p_local["beta"], p_local["sigma"], p_local["eta"], p_local["Omega"]
    alpha, delta_K, dPhi = p_local["alpha"], p_local["delta_K"], p_local["delta_Phi"]
    rho, gamma, B, A, Pi, pi_s = p_local["rho"], p_local["gamma"], p_local["B"], p_local["A"], p_local["Pi"], p_local["pi_s"]
    z_mc = (rho - 1.0) / rho
    aD, aK, aN = crs_shares(1.0, alpha) if prod_mode == "crs" else (alpha, alpha, 1.0 - alpha)

    s_names = ["K", "Phi"]
    j_names = ["C", "q", "N", "n", "l", "D", "phi", "Y", "I", "w", "r", "PD", "MC"]
    z_names = ["A", "pi"]
    ss_s = np.array([ss[k] for k in s_names])
    ss_j = np.array([ss[k] for k in j_names])
    ss_z = np.array([A, pi_s])

    def dyn_eqs(s_next: np.ndarray, j_next: np.ndarray, s_cur: np.ndarray, j_cur: np.ndarray, z_cur: np.ndarray) -> np.ndarray:
        K_n, Phi_n = ss_s * np.exp(s_next)
        C_n, q_n, _, _, _, _, _, Y_n, _, _, r_n, _, MC_n = ss_j * np.exp(j_next)
        K_c, Phi_c = ss_s * np.exp(s_cur)
        C_c, q_c, N_c, n_c, l_c, D_c, phi_c, Y_c, I_c, w_c, r_c, PD_c, MC_c = ss_j * np.exp(j_cur)
        A_c, pi_c = ss_z * np.exp(z_cur)

        M_n = beta * ((C_n / C_c) ** (-sigma))
        return np.array([
            K_n - (1.0 - delta_K) * K_c - I_c,
            Phi_n - (1.0 - dPhi) * Phi_c - phi_c,
            1.0 - M_n * (r_n + 1.0 - delta_K),
            q_c - M_n * (aD * MC_n * Y_n / Phi_n + (1.0 - dPhi) * q_n),
            Y_c - C_c - I_c,
            N_c - n_c - l_c,
            Y_c - A_c * (Phi_c ** aD) * (K_c ** aK) * (n_c ** aN),
            r_c * K_c - aK * MC_c * Y_c,
            w_c * n_c - aN * MC_c * Y_c,
            MC_c - z_mc,
            w_c - Omega * (C_c ** sigma) * (N_c ** eta),
            PD_c - 2.0 * Pi * pi_c * D_c * (C_c ** sigma),
            phi_c - B * (D_c ** gamma) * (l_c ** (1.0 - gamma)),
            PD_c * D_c - gamma * q_c * phi_c,
            w_c * l_c - (1.0 - gamma) * q_c * phi_c,
        ])

    n_s, n_j, n_z = len(s_names), len(j_names), len(z_names)
    n_tot = n_s + n_j
    eps = 1e-6
    A_mat = np.zeros((n_tot, n_tot))
    B_mat = np.zeros((n_tot, n_tot))
    C_mat = np.zeros((n_tot, n_z))
    z0 = np.zeros(n_z)
    s0 = np.zeros(n_s)
    j0 = np.zeros(n_j)

    for k in range(n_s):
        e = np.zeros(n_s); e[k] = eps
        A_mat[:, k] = (dyn_eqs(e, j0, s0, j0, z0) - dyn_eqs(-e, j0, s0, j0, z0)) / (2 * eps)
        B_mat[:, k] = (dyn_eqs(s0, j0, e, j0, z0) - dyn_eqs(s0, j0, -e, j0, z0)) / (2 * eps)
    for k in range(n_j):
        e = np.zeros(n_j); e[k] = eps
        A_mat[:, n_s + k] = (dyn_eqs(s0, e, s0, j0, z0) - dyn_eqs(s0, -e, s0, j0, z0)) / (2 * eps)
        B_mat[:, n_s + k] = (dyn_eqs(s0, j0, s0, e, z0) - dyn_eqs(s0, j0, s0, -e, z0)) / (2 * eps)
    for k in range(n_z):
        e = np.zeros(n_z); e[k] = eps
        C_mat[:, k] = (dyn_eqs(s0, j0, s0, j0, e) - dyn_eqs(s0, j0, s0, j0, -e)) / (2 * eps)

    rho_Z = np.diag([p_local["rho_A"], p_local["rho_pi"]])
    klein = solve_klein_qz(A_mat, B_mat, C_mat, rho_Z, n_s)
    return {"ss": ss, "s_names": s_names, "j_names": j_names, "z_names": z_names, "rho_Z": rho_Z, "klein": klein}


def linearize_and_solve_open(
    xi_H: float = 1.0,
    xi_F: float = 1.0,
    regime: str = "open",
    omega: float = 5.0,
    delta_Phi: float = 0.025,
    prod_mode: str = "crs",
    markup_mode: str = "gm_rho",
    goods_ces_mode: str = "share_05",
    risk_sharing_mode: str = "balanced_trade",
    wedge_mode: str = "rebate_exporter_dD",
    scale_ban_data_ces: bool = True,
    p: dict[str, float] = BASE_PARAMS,
) -> dict[str, Any]:
    """Solve dynamic two-country system (Goods-Only or Bilateral Open) around steady state with Klein QZ."""
    p_local = dict(p)
    p_local["omega"] = omega
    p_local["delta_Phi"] = delta_Phi
    ss = solve_two_country_ss(
        xi_H, xi_F, regime,
        prod_mode=prod_mode, markup_mode=markup_mode,
        goods_ces_mode=goods_ces_mode, risk_sharing_mode=risk_sharing_mode,
        wedge_mode=wedge_mode, scale_ban_data_ces=scale_ban_data_ces,
        omega=omega, delta_Phi=delta_Phi, p=p_local,
    )

    beta, sigma, eta, Omega = p_local["beta"], p_local["sigma"], p_local["eta"], p_local["Omega"]
    alpha, delta_K, dPhi = p_local["alpha"], p_local["delta_K"], p_local["delta_Phi"]
    rho, m, gamma, B, A = p_local["rho"], p_local["m"], p_local["gamma"], p_local["B"], p_local["A"]
    Pi, b, pi_s, f_s, chi = p_local["Pi"], p_local["b"], p_local["pi_s"], p_local["f_s"], p_local["chi"]
    mu = (m / (m - 1.0)) if markup_mode == "ccwz_m" else (rho / (rho - 1.0))
    aD_H, aK_H, aN_H = ss["aD_H"], ss["aK_H"], ss["aN_H"]
    aD_F, aK_F, aN_F = ss["aD_F"], ss["aK_F"], ss["aN_F"]
    I_H, I_F = ss["I_H"], ss["I_F"]
    vartheta = ss["theta_Pareto"]
    ban_scale = (chi ** (1.0 / (omega - 1.0))) if (regime == "goods" and scale_ban_data_ces and abs(omega - 1.0) > 1e-8) else 1.0
    g_w = 0.5 if goods_ces_mode == "share_05" else 1.0

    s_names = ["K", "Ks", "Phi", "Phis"]
    j_names = [
        "C", "Cs", "Ps", "qH", "qF", "N", "Ns", "n", "ns",
        "Y", "Ys", "T_H", "T_F", "I", "Is", "MC", "MCs",
        "w", "ws", "r", "rs", "D", "Ds", "PD", "PDs",
        "lH", "lFs", "phiH", "phiFs", "pH", "pFs", "phi_tot", "phis_tot",
    ]
    if regime == "open":
        j_names += ["lHs", "lF", "phiHs", "phiF", "pHs", "pF"]
    z_names = ["A", "pi", "f"]

    ss_s = np.array([ss[k] for k in s_names])
    ss_j = np.array([ss[k] for k in j_names])
    ss_z = np.array([A, pi_s, f_s])
    j_idx = {k: i for i, k in enumerate(j_names)}

    def dyn_eqs(s_next: np.ndarray, j_next: np.ndarray, s_cur: np.ndarray, j_cur: np.ndarray, z_cur: np.ndarray) -> np.ndarray:
        K_n, Ks_n, Phi_n, Phis_n = ss_s * np.exp(s_next)
        K_c, Ks_c, Phi_c, Phis_c = ss_s * np.exp(s_cur)
        J_n = ss_j * np.exp(j_next)
        J_c = ss_j * np.exp(j_cur)
        A_c, pi_c, f_c = ss_z * np.exp(z_cur)

        C_n, Cs_n, Ps_n = J_n[j_idx["C"]], J_n[j_idx["Cs"]], J_n[j_idx["Ps"]]
        qH_n, qF_n = J_n[j_idx["qH"]], J_n[j_idx["qF"]]
        T_H_n, T_F_n = J_n[j_idx["T_H"]], J_n[j_idx["T_F"]]
        MC_n, MCs_n = J_n[j_idx["MC"]], J_n[j_idx["MCs"]]
        r_n, rs_n = J_n[j_idx["r"]], J_n[j_idx["rs"]]

        C_c, Cs_c, Ps_c = J_c[j_idx["C"]], J_c[j_idx["Cs"]], J_c[j_idx["Ps"]]
        qH_c, qF_c = J_c[j_idx["qH"]], J_c[j_idx["qF"]]
        N_c, Ns_c, n_c, ns_c = J_c[j_idx["N"]], J_c[j_idx["Ns"]], J_c[j_idx["n"]], J_c[j_idx["ns"]]
        Y_c, Ys_c, T_H_c, T_F_c = J_c[j_idx["Y"]], J_c[j_idx["Ys"]], J_c[j_idx["T_H"]], J_c[j_idx["T_F"]]
        I_c, Is_c, MC_c, MCs_c = J_c[j_idx["I"]], J_c[j_idx["Is"]], J_c[j_idx["MC"]], J_c[j_idx["MCs"]]
        w_c, ws_c, r_c, rs_c = J_c[j_idx["w"]], J_c[j_idx["ws"]], J_c[j_idx["r"]], J_c[j_idx["rs"]]
        D_c, Ds_c, PD_c, PDs_c = J_c[j_idx["D"]], J_c[j_idx["Ds"]], J_c[j_idx["PD"]], J_c[j_idx["PDs"]]
        lH_c, lFs_c = J_c[j_idx["lH"]], J_c[j_idx["lFs"]]
        phiH_c, phiFs_c = J_c[j_idx["phiH"]], J_c[j_idx["phiFs"]]
        pH_c, pFs_c = J_c[j_idx["pH"]], J_c[j_idx["pFs"]]
        phi_tot_c, phis_tot_c = J_c[j_idx["phi_tot"]], J_c[j_idx["phis_tot"]]

        M_n = beta * ((C_n / C_c) ** (-sigma))
        Ms_n = beta * ((Cs_n / Cs_c) ** (-sigma)) * (Ps_c / Ps_n)

        P_H_c, P_Hs_c = mu * MC_c, mu * MC_c
        P_Fs_c, P_F_c = mu * MCs_c, mu * MCs_c
        Y_H_c = g_w * (P_H_c ** (-m)) * Y_c
        Y_F_c = g_w * (P_F_c ** (-m)) * Y_c
        Y_Fs_c = g_w * ((P_Fs_c / Ps_c) ** (-m)) * Ys_c
        Y_Hs_c = g_w * ((P_Hs_c / Ps_c) ** (-m)) * Ys_c

        if regime == "open":
            lHs_c, lF_c = J_c[j_idx["lHs"]], J_c[j_idx["lF"]]
            phiHs_c, phiF_c = J_c[j_idx["phiHs"]], J_c[j_idx["phiF"]]
            pHs_c, pF_c = J_c[j_idx["pHs"]], J_c[j_idx["pF"]]
        else:
            lHs_c, lF_c, phiHs_c, phiF_c, pHs_c, pF_c = 0.0, 0.0, 0.0, 0.0, 0.0, 0.0

        eqs = [
            K_n - (1.0 - delta_K) * K_c - I_c,
            Ks_n - (1.0 - delta_K) * Ks_c - Is_c,
            Phi_n - (1.0 - dPhi) * Phi_c - phi_tot_c,
            Phis_n - (1.0 - dPhi) * Phis_c - phis_tot_c,
            1.0 - M_n * (r_n + 1.0 - delta_K),
            Ps_c - Ms_n * (rs_n + (1.0 - delta_K) * Ps_n),
            qH_c - M_n * (aD_H * MC_n * T_H_n / Phi_n + (1.0 - dPhi) * qH_n),
            qF_c - Ms_n * (aD_F * MCs_n * T_F_n / Phis_n + (1.0 - dPhi) * qF_n),
            g_w * (P_H_c ** (1.0 - m)) + g_w * (P_F_c ** (1.0 - m)) - 1.0,
            g_w * (P_Fs_c ** (1.0 - m)) + g_w * (P_Hs_c ** (1.0 - m)) - (Ps_c ** (1.0 - m)),
            ((Cs_c / C_c) ** (-sigma)) - vartheta * Ps_c,
            Y_c - C_c - I_c,
            Ys_c - Cs_c - Is_c,
            T_H_c - Y_H_c - Y_Hs_c,
            T_F_c - Y_Fs_c - Y_F_c,
            N_c - n_c - lH_c - lHs_c,
            Ns_c - ns_c - lFs_c - lF_c,
            T_H_c - A_c * (Phi_c ** aD_H) * (K_c ** aK_H) * (n_c ** aN_H),
            T_F_c - A * (Phis_c ** aD_F) * (Ks_c ** aK_F) * (ns_c ** aN_F),
            r_c * K_c - aK_H * MC_c * T_H_c,
            rs_c * Ks_c - aK_F * MCs_c * T_F_c,
            w_c * n_c - aN_H * MC_c * T_H_c,
            ws_c * ns_c - aN_F * MCs_c * T_F_c,
            w_c - Omega * (C_c ** sigma) * (N_c ** eta),
            ws_c - Omega * Ps_c * (Cs_c ** sigma) * (Ns_c ** eta),
            PD_c - 2.0 * Pi * (1.0 + b * I_H) * pi_c * D_c * (C_c ** sigma),
            PDs_c - 2.0 * Pi * (1.0 + b * I_F) * pi_s * Ps_c * Ds_c * (Cs_c ** sigma),
            phiH_c - B * (D_c ** gamma) * (lH_c ** (1.0 - gamma)),
            phiFs_c - B * (Ds_c ** gamma) * (lFs_c ** (1.0 - gamma)),
            PD_c * D_c - gamma * (pH_c * phiH_c + pHs_c * phiHs_c),
            PDs_c * Ds_c - gamma * (pFs_c * phiFs_c + pF_c * phiF_c),
            w_c * lH_c - (1.0 - gamma) * pH_c * phiH_c,
            ws_c * lFs_c - (1.0 - gamma) * pFs_c * phiFs_c,
        ]
        if regime == "open":
            eqs += [
                phiHs_c - B * (D_c ** gamma) * (lHs_c ** (1.0 - gamma)),
                phiF_c - B * (Ds_c ** gamma) * (lF_c ** (1.0 - gamma)),
                w_c * lHs_c - (1.0 - gamma) * pHs_c * phiHs_c,
                ws_c * lF_c - (1.0 - gamma) * pF_c * phiF_c,
                phi_tot_c - ((chi ** (1.0 / omega)) * (phiH_c ** ((omega - 1.0) / omega)) + ((1.0 - chi) ** (1.0 / omega)) * (phiF_c ** ((omega - 1.0) / omega))) ** (omega / (omega - 1.0)),
                phis_tot_c - ((chi ** (1.0 / omega)) * (phiFs_c ** ((omega - 1.0) / omega)) + ((1.0 - chi) ** (1.0 / omega)) * (phiHs_c ** ((omega - 1.0) / omega))) ** (omega / (omega - 1.0)),
                phiH_c - chi * ((pH_c / qH_c) ** (-omega)) * phi_tot_c,
                phiF_c - (1.0 - chi) * ((f_c * pF_c / qH_c) ** (-omega)) * phi_tot_c,
                phiFs_c - chi * ((pFs_c / qF_c) ** (-omega)) * phis_tot_c,
                phiHs_c - (1.0 - chi) * ((pHs_c / qF_c) ** (-omega)) * phis_tot_c,
            ]
        else:
            eqs += [
                phi_tot_c - ban_scale * phiH_c,
                phis_tot_c - ban_scale * phiFs_c,
                qH_c - pH_c / ban_scale,
                qF_c - pFs_c / ban_scale,
            ]
        return np.array(eqs, dtype=float)

    n_s, n_j, n_z = len(s_names), len(j_names), len(z_names)
    n_tot = n_s + n_j
    assert len(dyn_eqs(np.zeros(n_s), np.zeros(n_j), np.zeros(n_s), np.zeros(n_j), np.zeros(n_z))) == n_tot
    ss_dyn_res = float(np.max(np.abs(dyn_eqs(np.zeros(n_s), np.zeros(n_j), np.zeros(n_s), np.zeros(n_j), np.zeros(n_z)))))
    assert ss_dyn_res < 1e-9, f"Open dynamic SS residual {ss_dyn_res}"

    eps = 1e-6
    A_mat = np.zeros((n_tot, n_tot))
    B_mat = np.zeros((n_tot, n_tot))
    C_mat = np.zeros((n_tot, n_z))
    z0 = np.zeros(n_z); s0 = np.zeros(n_s); j0 = np.zeros(n_j)

    for k in range(n_s):
        e = np.zeros(n_s); e[k] = eps
        A_mat[:, k] = (dyn_eqs(e, j0, s0, j0, z0) - dyn_eqs(-e, j0, s0, j0, z0)) / (2 * eps)
        B_mat[:, k] = (dyn_eqs(s0, j0, e, j0, z0) - dyn_eqs(s0, j0, -e, j0, z0)) / (2 * eps)
    for k in range(n_j):
        e = np.zeros(n_j); e[k] = eps
        A_mat[:, n_s + k] = (dyn_eqs(s0, e, s0, j0, z0) - dyn_eqs(s0, -e, s0, j0, z0)) / (2 * eps)
        B_mat[:, n_s + k] = (dyn_eqs(s0, j0, s0, e, z0) - dyn_eqs(s0, j0, s0, -e, z0)) / (2 * eps)
    for k in range(n_z):
        e = np.zeros(n_z); e[k] = eps
        C_mat[:, k] = (dyn_eqs(s0, j0, s0, j0, e) - dyn_eqs(s0, j0, s0, j0, -e)) / (2 * eps)

    rho_Z = np.diag([p_local["rho_A"], p_local["rho_pi"], p_local["rho_f"]])
    klein = solve_klein_qz(A_mat, B_mat, C_mat, rho_Z, n_s)
    return {
        "ss": ss, "s_names": s_names, "j_names": j_names, "z_names": z_names,
        "rho_Z": rho_Z, "klein": klein, "ss_dyn_res": ss_dyn_res,
    }


def extract_irf_dict(model: dict[str, Any], shock_idx: int, horizon: int = 40) -> tuple[dict[str, list[float]], float]:
    irf, max_traj_res = simulate_irf(model["klein"], model["rho_Z"], shock_idx, 0.01, horizon)
    out: dict[str, list[float]] = {}
    for i, nm in enumerate(model["s_names"]):
        out[nm] = (100.0 * irf["S"][:, i]).tolist()
    for i, nm in enumerate(model["j_names"]):
        out[nm] = (100.0 * irf["J"][:, i]).tolist()
    return out, max_traj_res


def run_step4() -> dict[str, Any]:
    H = 40
    rep_closed = linearize_and_solve_closed("crs", 0.025)
    orig_closed = linearize_and_solve_closed("irs", 0.025)
    rep_goods = linearize_and_solve_open(1.0, 1.0, "goods", omega=5.0, delta_Phi=0.025)
    orig_goods = linearize_and_solve_open(
        1.0, 1.0, "goods", omega=5.0, delta_Phi=0.025,
        prod_mode="irs", markup_mode="ccwz_m", goods_ces_mode="unweighted",
        risk_sharing_mode="unit_rs", wedge_mode="unrebated", scale_ban_data_ces=False,
    )

    omegas = [0.01, 0.5, 2.0, 10.0]
    rep_open = {f"omega={om}": linearize_and_solve_open(1.0, 1.0, "open", omega=om, delta_Phi=0.025) for om in omegas}
    orig_open_om5 = linearize_and_solve_open(
        1.0, 1.0, "open", omega=5.0, delta_Phi=0.025,
        prod_mode="irs", markup_mode="ccwz_m", goods_ces_mode="unweighted",
        risk_sharing_mode="unit_rs", wedge_mode="unrebated", scale_ban_data_ces=False,
    )
    # Cross-check: symmetric open IRFs are invariant to goods_ces_mode ('share_05' vs 'unweighted')
    rep_open_unw = linearize_and_solve_open(1.0, 1.0, "open", omega=5.0, delta_Phi=0.025, goods_ces_mode="unweighted")

    asym_models = {
        "xi_1.0_0.5": linearize_and_solve_open(1.0, 0.5, "open", omega=5.0),
        "xi_0.5_1.0": linearize_and_solve_open(0.5, 1.0, "open", omega=5.0),
        "xi_0.51_0.50": linearize_and_solve_open(0.51, 0.50, "open", omega=5.0),
    }

    rep_closed_d1 = linearize_and_solve_closed("crs", 1.0)
    rep_goods_d1 = linearize_and_solve_open(1.0, 1.0, "goods", omega=5.0, delta_Phi=1.0)
    rep_open_d1 = linearize_and_solve_open(1.0, 1.0, "open", omega=5.0, delta_Phi=1.0)
    rep_open_d025 = linearize_and_solve_open(1.0, 1.0, "open", omega=5.0, delta_Phi=0.025)

    # Verify symmetric IRF invariance across goods_ces_mode
    irf_s05, _ = extract_irf_dict(rep_open_d025, 0, H)
    irf_unw, _ = extract_irf_dict(rep_open_unw, 0, H)
    sym_diff = max(np.max(np.abs(np.array(irf_s05[k]) - np.array(irf_unw[k]))) for k in irf_s05)
    assert sym_diff < 1e-8, f"Symmetric IRF differed by goods_ces_mode: {sym_diff}"

    all_models = {
        "rep_closed": rep_closed, "orig_closed": orig_closed,
        "rep_goods": rep_goods, "orig_goods": orig_goods,
        **{f"rep_open_{k}": v for k, v in rep_open.items()},
        "orig_open_om5": orig_open_om5,
        **{f"asym_{k}": v for k, v in asym_models.items()},
        "rep_closed_d1": rep_closed_d1, "rep_goods_d1": rep_goods_d1,
        "rep_open_d1": rep_open_d1, "rep_open_d025": rep_open_d025,
    }
    max_traj_by_model: dict[str, float] = {k: 0.0 for k in all_models}

    def run_irf(m_key: str, m_obj: dict[str, Any], s_idx: int) -> dict[str, list[float]]:
        out, tr = extract_irf_dict(m_obj, s_idx, H)
        max_traj_by_model[m_key] = max(max_traj_by_model[m_key], tr)
        return out

    fig7_irfs = {
        "closed_rep": run_irf("rep_closed", rep_closed, 0),
        "closed_orig": run_irf("orig_closed", orig_closed, 0),
        "goods_rep": run_irf("rep_goods", rep_goods, 0),
        "goods_orig": run_irf("orig_goods", orig_goods, 0),
        "open_orig_om5": run_irf("orig_open_om5", orig_open_om5, 0),
        **{k: run_irf(f"rep_open_{k}", v, 0) for k, v in rep_open.items()},
    }
    fig8_irfs = {
        "closed_rep": run_irf("rep_closed", rep_closed, 1),
        "goods_rep": run_irf("rep_goods", rep_goods, 1),
        **{k: run_irf(f"rep_open_{k}", v, 1) for k, v in rep_open.items()},
    }
    fig9_irfs = {k: run_irf(f"rep_open_{k}", v, 2) for k, v in rep_open.items()}
    fig10_irfs = {k: run_irf(f"asym_{k}", v, 0) for k, v in asym_models.items()}
    fig11_irfs = {
        "closed_d025": run_irf("rep_closed", rep_closed, 0),
        "closed_d1": run_irf("rep_closed_d1", rep_closed_d1, 0),
        "goods_d025": run_irf("rep_goods", rep_goods, 0),
        "goods_d1": run_irf("rep_goods_d1", rep_goods_d1, 0),
        "open_d025": run_irf("rep_open_d025", rep_open_d025, 0),
        "open_d1": run_irf("rep_open_d1", rep_open_d1, 0),
    }

    bk_table = {
        name: {
            "n_states": m["klein"]["n_states"],
            "n_stable": m["klein"]["n_stable"],
            "max_stable_eig": m["klein"]["max_stable_eig"],
            "min_unstable_eig": m["klein"]["min_unstable_eig"],
            "res_state": m["klein"]["res_state"],
            "res_shock": m["klein"]["res_shock"],
            "max_irf_traj_res": max_traj_by_model[name],
        }
        for name, m in all_models.items()
    }

    return {
        "bk_determinacy": bk_table,
        "sym_goods_ces_irf_max_diff": float(sym_diff),
        "fig7_prod_irfs": fig7_irfs,
        "fig8_privacy_irfs": fig8_irfs,
        "fig9_import_cost_irfs": fig9_irfs,
        "fig10_asym_irfs": fig10_irfs,
        "fig11_depr_irfs": fig11_irfs,
    }


# ===========================================================================
# PLOTTING
# ===========================================================================
def generate_figures(res: dict[str, Any]) -> list[str]:
    setup_chinese_font()
    saved: list[str] = []

    # ---- Figure 1: Step 1 Firm Optimality ----
    fig, axes = plt.subplots(1, 3, figsize=(14.5, 4.3))
    phi_grid = np.linspace(0.05, 2.5, 200)
    o1 = res["step1"]["orig_xi_1"]
    c1 = [x for x in res["step1"]["repair_1b_crs"] if abs(x["xi"] - 1.0) < 1e-6][0]
    h_orig = o1["pi_op_share"] * (phi_grid ** o1["theta"]) - o1["theta"] * o1["pi_op_share"] * phi_grid
    u_phi_cost_crs = c1["theta"] * c1["pi_op_share"]
    h_crs = c1["pi_op_share"] * (phi_grid ** c1["theta"]) - u_phi_cost_crs * phi_grid
    axes[0].plot(phi_grid, h_orig, color="#b91c1c", lw=2.2, label=f"原模型 IRS ($\\theta={o1['theta']:.2f}>1$, 严格凸)")
    axes[0].plot(phi_grid, h_crs, color="#15803d", lw=2.2, label=f"修复 1B CRS ($\\theta={c1['theta']:.2f}<1$, 严格凹)")
    axes[0].scatter([1.0], [o1["pi_op_share"] * (1.0 - o1["theta"])], color="#b91c1c", s=45, zorder=5)
    axes[0].scatter([1.0], [c1["pi_op_share"] * (1.0 - c1["theta"])], color="#15803d", s=45, zorder=5)
    axes[0].axhline(0.0, color="#64748b", ls="--", lw=1)
    axes[0].set_ylim(-0.6, 0.6)
    axes[0].set_title("(a) 每期净收益函数 $h(\\Phi)$ 凹凸性对比")
    axes[0].set_xlabel("归一化数据存量 $\\Phi / \\bar{\\Phi}$")
    axes[0].set_ylabel("归一化 $h(\\Phi) / \\mathrm{Rev}$")
    axes[0].legend(fontsize=8.5, loc="upper left")
    axes[0].grid(alpha=0.25)

    crs_items = res["step1"]["repair_1b_crs"]
    xis_s1 = [x["xi"] for x in crs_items]
    fy_crs = [100.0 * x["F_over_Y"] for x in crs_items]
    fy_orig = [100.0 * solve_closed_ss(x, "irs")["F_over_Y"] for x in xis_s1]
    axes[1].plot(xis_s1, fy_orig, "o-", color="#b91c1c", lw=2, label="原模型 IRS $F/Y$ (%)")
    axes[1].plot(xis_s1, fy_crs, "s-", color="#15803d", lw=2, label="修复 1B CRS $F/Y$ (%)")
    axes[1].axhline(0.0, color="#64748b", ls="--", lw=1)
    axes[1].set_title("(b) 封闭稳态净现金利润率 $F/Y$")
    axes[1].set_xlabel("数据重要性 $\\xi$")
    axes[1].set_ylabel("现金利润率 (%)")
    axes[1].legend(fontsize=8.5)
    axes[1].grid(alpha=0.25)

    labels_pv = ["原模型\n(IRS, $\\xi=1$)", "修复 1A\n($g(\\Phi), \\xi=1$)", "修复 1A\n($g(\\Phi), \\xi=0.15$)", "修复 1B\n(CRS, $\\xi=1$)"]
    items_pv = [o1, res["step1"]["repair_1a_xi_1_kappa_8"], res["step1"]["repair_1a_xi_015_kappa_8"], c1]
    x_pos = np.arange(len(labels_pv))
    w_bar = 0.35
    axes[2].bar(x_pos - w_bar / 2, [it["v_ss"] for it in items_pv], width=w_bar, color="#2563eb", label="稳态现值 $V_{\\mathrm{SS}}$")
    axes[2].bar(x_pos + w_bar / 2, [it["v_coast"] for it in items_pv], width=w_bar, color="#f59e0b", label="永久停购现值 $V_{\\mathrm{coast}}$")
    axes[2].axhline(0.0, color="#64748b", ls="--", lw=1)
    axes[2].set_xticks(x_pos)
    axes[2].set_xticklabels(labels_pv, fontsize=8.5)
    axes[2].set_title("(c) 稳态现值 vs 永久停购偏离")
    axes[2].set_ylabel("归一化贴现现值")
    axes[2].legend(fontsize=8.5)
    axes[2].grid(alpha=0.25, axis="y")

    fig.tight_layout()
    p1 = FIG_DIR / "fig1_step1_firm_optimality.png"
    fig.savefig(p1)
    plt.close(fig)
    saved.append(str(p1))

    # ---- Figure 2: Step 2 Welfare Curves & Table 2 Intervals ----
    fig, axes = plt.subplots(2, 2, figsize=(13.5, 9.2))
    c_orig = res["step2"]["curves_xiF_1"]["original_ccwz"]
    c_repB = res["step2"]["curves_xiF_1"]["repaired_B_gm_normalized"]
    xis = np.array(c_orig["xis"])

    axes[0, 0].plot(xis, c_orig["open_dDs_1.0"]["ce_H_vs_closed_pct"], color="#1d4ed8", lw=2.2, label="本国 H: 双向开放")
    axes[0, 0].plot(xis, c_orig["goods_only"]["ce_H_vs_closed_pct"], color="#1d4ed8", ls="--", lw=1.8, label="本国 H: 仅商品贸易")
    axes[0, 0].plot(xis, c_orig["open_dDs_1.0"]["ce_F_vs_closed_pct"], color="#dc2626", lw=2.2, label="外国 F: 双向开放")
    axes[0, 0].plot(xis, c_orig["goods_only"]["ce_F_vs_closed_pct"], color="#dc2626", ls="--", lw=1.8, label="外国 F: 仅商品贸易")
    axes[0, 0].axhline(0.0, color="#64748b", ls=":", lw=1.1)
    axes[0, 0].set_title("(a) 原模型 CCWZ：相对封闭的消费等价收益 $g$ (%)")
    axes[0, 0].set_xlabel("本国 $\\xi$（固定 $\\xi^*=1.0$）")
    axes[0, 0].set_ylabel("消费等价福利变化 (%)")
    axes[0, 0].legend(fontsize=8)
    axes[0, 0].grid(alpha=0.25)

    axes[0, 1].plot(xis, c_repB["open_dDs_1.0"]["ce_H_vs_closed_pct"], color="#1d4ed8", lw=2.2, label="本国 H: 双向开放")
    axes[0, 1].plot(xis, c_repB["goods_only"]["ce_H_vs_closed_pct"], color="#1d4ed8", ls="--", lw=1.8, label="本国 H: 仅商品贸易")
    axes[0, 1].plot(xis, c_repB["open_dDs_1.0"]["ce_F_vs_closed_pct"], color="#dc2626", lw=2.2, label="外国 F: 双向开放")
    axes[0, 1].plot(xis, c_repB["goods_only"]["ce_F_vs_closed_pct"], color="#dc2626", ls="--", lw=1.8, label="外国 F: 仅商品贸易")
    axes[0, 1].axhline(0.0, color="#64748b", ls=":", lw=1.1)
    axes[0, 1].set_title("(b) 全修复基准 B（CRS + 统一加成 1.05 + 贸易平衡 + 统一尺度）")
    axes[0, 1].set_xlabel("本国 $\\xi$（固定 $\\xi^*=1.0$）")
    axes[0, 1].set_ylabel("消费等价福利变化 (%)")
    axes[0, 1].legend(fontsize=8)
    axes[0, 1].grid(alpha=0.25)

    axes[1, 0].plot(xis, c_orig["open_dDs_1.0"]["ce_H_vs_goods_pct"], color="#9333ea", ls=":", lw=2, label="原模型: 本国 H 数据净收益")
    axes[1, 0].plot(xis, c_orig["open_dDs_1.0"]["ce_F_vs_goods_pct"], color="#ea580c", ls=":", lw=2, label="原模型: 外国 F 数据净收益")
    axes[1, 0].plot(xis, c_repB["open_dDs_1.0"]["ce_H_vs_goods_pct"], color="#15803d", lw=2.2, label="修复基准 B: 本国 H 数据净收益")
    axes[1, 0].plot(xis, c_repB["open_dDs_1.0"]["ce_F_vs_goods_pct"], color="#0284c7", lw=2.2, label="修复基准 B: 外国 F 数据净收益")
    axes[1, 0].axhline(0.0, color="#64748b", ls="--", lw=1)
    axes[1, 0].set_title("(c) 跨境数据流动增量收益（双向开放 vs 仅商品贸易）")
    axes[1, 0].set_xlabel("本国 $\\xi$（固定 $\\xi^*=1.0$）")
    axes[1, 0].set_ylabel("消费等价增量 (%)")
    axes[1, 0].legend(fontsize=8)
    axes[1, 0].grid(alpha=0.25)

    reg_keys = ["goods_only", "unilateral_F_imp", "unilateral_H_imp", "open_dDs_1.0", "open_dDs_1.5", "open_dDs_2.0"]
    reg_lbls = ["仅商品贸易", "仅F进口数据", "仅H进口数据", "双向开放($d_D^*=1$)", "双向开放($d_D^*=1.5$)", "双向开放($d_D^*=2$)"]
    y_pos = np.arange(len(reg_keys))
    for offset, (sk, col, s_lbl) in enumerate([
        ("original_ccwz", "#b91c1c", "原模型 CCWZ"),
        ("repaired_A_love_variety", "#2563eb", "修复 A (保留种类扩张)"),
        ("repaired_B_gm_normalized", "#15803d", "修复 B (标准份额归一化)"),
    ]):
        labeled = False
        for idx_r, rk in enumerate(reg_keys):
            itv = res["step2"]["table2"][sk]["xi_F=1.0"][rk]["F_trade"]
            if itv is not None:
                y_v = idx_r + (1 - offset) * 0.22
                axes[1, 1].plot([itv[0], itv[1]], [y_v, y_v], "o-", color=col, lw=3.0, markersize=4.5, label=s_lbl if not labeled else None)
                labeled = True
    axes[1, 1].axvline(1.0, color="#64748b", ls=":", lw=1)
    axes[1, 1].set_yticks(y_pos)
    axes[1, 1].set_yticklabels(reg_lbls, fontsize=8.5)
    axes[1, 1].set_xlim(-0.05, 1.82)
    axes[1, 1].set_title("(d) Table 2 双边可行贸易区间对比（$\\xi^*=1.0$）")
    axes[1, 1].set_xlabel("本国可行区间 $\\mathcal{F}_{\\mathrm{trade}}$")
    axes[1, 1].legend(fontsize=8, loc="lower left")
    axes[1, 1].grid(alpha=0.25, axis="x")

    fig.tight_layout()
    p2 = FIG_DIR / "fig2_step2_welfare_and_intervals.png"
    fig.savefig(p2)
    plt.close(fig)
    saved.append(str(p2))

    # ---- Figure 3: Step 3 Policy Game ----
    fig, axes = plt.subplots(2, 3, figsize=(15.0, 8.8))
    for col_i, (mk, title_m) in enumerate([
        ("original_unrebated", "原模型（楔子漏出，无返还）"),
        ("repaired_rebate_exporter_dD", "修复口径（1）：关税与出口收费返还"),
        ("repaired_iceberg", "修复口径（2）：真实冰山损耗"),
    ]):
        d = res["step3"][mk]
        im0 = axes[0, col_i].imshow(d["br_dP"], origin="lower", extent=[1, 3, 1, 3], vmin=1.0, vmax=2.2, cmap="viridis", aspect="auto")
        axes[0, col_i].scatter([d["nash_eq"]["d_D"]], [d["nash_eq"]["d_P"]], color="#ef4444", marker="*", s=120, zorder=5, label=f"NE: ({d['nash_eq']['d_P']:.2f}, {d['nash_eq']['d_D']:.2f})")
        axes[0, col_i].set_title(f"{title_m}\n最优商品壁垒 $d_P^{{\\mathrm{{BR}}}}$", fontsize=9.5)
        axes[0, col_i].set_xlabel("外国数据壁垒 $d_D^*$")
        axes[0, col_i].set_ylabel("外国商品壁垒 $d_P^*$")
        axes[0, col_i].legend(fontsize=8, loc="upper right")
        fig.colorbar(im0, ax=axes[0, col_i], fraction=0.046)

        im1 = axes[1, col_i].imshow(d["br_dD"], origin="lower", extent=[1, 3, 1, 3], vmin=1.0, vmax=3.0, cmap="plasma", aspect="auto")
        axes[1, col_i].scatter([d["nash_eq"]["d_D"]], [d["nash_eq"]["d_P"]], color="#22d3ee", marker="*", s=120, zorder=5)
        axes[1, col_i].set_title(f"最优数据壁垒 $d_D^{{\\mathrm{{BR}}}}$\n(网格最大漏出 $\\max|\\Delta_{{\\mathrm{{leak}}}}|={d['max_leakage_on_grid']:.3f}$)", fontsize=9.5)
        axes[1, col_i].set_xlabel("外国数据壁垒 $d_D^*$")
        axes[1, col_i].set_ylabel("外国商品壁垒 $d_P^*$")
        fig.colorbar(im1, ax=axes[1, col_i], fraction=0.046)

    fig.tight_layout()
    p3 = FIG_DIR / "fig3_step3_policy_game.png"
    fig.savefig(p3)
    plt.close(fig)
    saved.append(str(p3))

    # ---- Figure 4: Step 4 Symmetric IRFs ----
    fig, axes = plt.subplots(3, 4, figsize=(15.5, 10.5))
    t_q = np.arange(40)
    styles = [
        ("closed_rep", "封闭 (修复)", "#111827", "-"),
        ("goods_rep", "仅商品 (修复)", "#6b7280", "--"),
        ("omega=0.01", "开放 $\\omega=0.01$", "#ef4444", ":"),
        ("omega=0.5", "开放 $\\omega=0.5$", "#f59e0b", "-."),
        ("omega=2.0", "开放 $\\omega=2$", "#2563eb", "-"),
        ("omega=10.0", "开放 $\\omega=10$", "#15803d", "-"),
    ]
    for c_i, (var, v_lbl) in enumerate([("Y", "产出 $\\hat{Y}$"), ("C", "消费 $\\hat{C}$"), ("phi_tot", "工作数据 $\\hat{\\varphi}$"), ("Phi", "数据存量 $\\hat{\\Phi}$")]):
        for sk, lbl, col, ls in styles:
            arr = res["step4"]["fig7_prod_irfs"][sk].get(var if var != "phi_tot" or sk != "closed_rep" else "phi")
            if arr is not None:
                axes[0, c_i].plot(t_q, arr, color=col, ls=ls, lw=1.7, label=lbl)
        axes[0, c_i].axhline(0.0, color="#94a3b8", lw=0.8)
        axes[0, c_i].set_title(f"Fig 7 (+1% $A_t$): {v_lbl}", fontsize=9.5)
        axes[0, c_i].grid(alpha=0.22)
    axes[0, 0].legend(fontsize=7.2, loc="upper right")

    for c_i, (var, v_lbl) in enumerate([("D", "原始数据 $\\hat{D}$"), ("phiH", "本国加工 $\\hat{\\varphi}_H$"), ("phiF", "进口数据 $\\hat{\\varphi}_F$"), ("phi_tot", "总工作数据 $\\hat{\\varphi}$")]):
        for sk, lbl, col, ls in styles:
            if sk in ("closed_rep", "goods_rep") and var in ("phiH", "phiF"):
                v_use = "phi" if (sk == "closed_rep" and var == "phiH") else ("phiH" if (sk == "goods_rep" and var == "phiH") else None)
                if v_use is None:
                    continue
            else:
                v_use = "phi" if (sk == "closed_rep" and var == "phi_tot") else var
            axes[1, c_i].plot(t_q, res["step4"]["fig8_privacy_irfs"][sk][v_use], color=col, ls=ls, lw=1.7, label=lbl)
        axes[1, c_i].axhline(0.0, color="#94a3b8", lw=0.8)
        axes[1, c_i].set_title(f"Fig 8 (+1% $\\pi_t$): {v_lbl}", fontsize=9.5)
        axes[1, c_i].grid(alpha=0.22)

    for c_i, (var, v_lbl) in enumerate([("phiF", "进口数据 $\\hat{\\varphi}_F$"), ("phiH", "本国自用 $\\hat{\\varphi}_H$"), ("phiHs", "出口数据 $\\hat{\\varphi}_H^*$"), ("phi_tot", "总工作数据 $\\hat{\\varphi}$")]):
        for sk, lbl, col, ls in styles[2:]:
            axes[2, c_i].plot(t_q, res["step4"]["fig9_import_cost_irfs"][sk][var], color=col, ls=ls, lw=1.8, label=lbl)
        axes[2, c_i].axhline(0.0, color="#94a3b8", lw=0.8)
        axes[2, c_i].set_title(f"Fig 9 (+1% $f_t$): {v_lbl}", fontsize=9.5)
        axes[2, c_i].set_xlabel("季度 $t$")
        axes[2, c_i].grid(alpha=0.22)
    axes[2, 0].legend(fontsize=7.5, loc="lower right")

    fig.tight_layout()
    p4 = FIG_DIR / "fig4_step4_irfs_sym.png"
    fig.savefig(p4)
    plt.close(fig)
    saved.append(str(p4))

    # ---- Figure 5: Step 4 Asymmetric Divide & Depreciation ----
    fig, axes = plt.subplots(2, 3, figsize=(14.5, 8.2))
    asym_styles = [
        ("xi_1.0_0.5", "高$\\xi$国冲击 ($\\xi=1.0, \\xi^*=0.5$)", "#15803d", "-"),
        ("xi_0.5_1.0", "低$\\xi$国冲击 ($\\xi=0.5, \\xi^*=1.0$)", "#dc2626", "--"),
        ("xi_0.51_0.50", "相近国家 ($\\xi=0.51, \\xi^*=0.50$)", "#2563eb", "-."),
    ]
    for c_i, (var, v_lbl) in enumerate([("phi_tot", "本国工作数据 $\\hat{\\varphi}$"), ("Phi", "本国存量 $\\hat{\\Phi}$"), ("phis_tot", "外国工作数据 $\\hat{\\varphi}^*$")]):
        for ak, lbl, col, ls in asym_styles:
            axes[0, c_i].plot(t_q, res["step4"]["fig10_asym_irfs"][ak][var], color=col, ls=ls, lw=2.0, label=lbl)
        axes[0, c_i].axhline(0.0, color="#94a3b8", lw=0.8)
        axes[0, c_i].set_title(f"Fig 10 (不对称 +1% $A_t$): {v_lbl}", fontsize=9.5)
        axes[0, c_i].grid(alpha=0.25)
    axes[0, 0].legend(fontsize=8)

    dep_styles = [
        ("closed_d025", "封闭 $\\delta_\\Phi=0.025$", "#111827", "-"),
        ("closed_d1", "封闭 $\\delta_\\Phi=1.0$", "#111827", ":"),
        ("open_d025", "开放 $\\delta_\\Phi=0.025$", "#2563eb", "-"),
        ("open_d1", "开放 $\\delta_\\Phi=1.0$", "#dc2626", "--"),
    ]
    for c_i, (var, v_lbl) in enumerate([("phi_tot", "工作数据 $\\hat{\\varphi}$"), ("Phi", "数据存量 $\\hat{\\Phi}$"), ("qH", "数据价格 $\\hat{q}$")]):
        for dk, lbl, col, ls in dep_styles:
            v_use = "phi" if ("closed" in dk and var == "phi_tot") else ("q" if ("closed" in dk and var == "qH") else var)
            axes[1, c_i].plot(t_q, res["step4"]["fig11_depr_irfs"][dk][v_use], color=col, ls=ls, lw=1.9, label=lbl)
        axes[1, c_i].axhline(0.0, color="#94a3b8", lw=0.8)
        axes[1, c_i].set_title(f"Fig 11 (折旧对比 +1% $A_t$): {v_lbl}", fontsize=9.5)
        axes[1, c_i].set_xlabel("季度 $t$")
        axes[1, c_i].grid(alpha=0.25)
    axes[1, 0].legend(fontsize=8)

    fig.tight_layout()
    p5 = FIG_DIR / "fig5_step4_irfs_asym_depr.png"
    fig.savefig(p5)
    plt.close(fig)
    saved.append(str(p5))

    return saved


def main() -> None:
    print("Running Step 1: Closed-economy steady state & firm optimality...")
    s1 = run_step1()
    print("  Orig xi=1 F/Y:", round(100 * s1["orig_xi_1"]["F_over_Y"], 2), "%, CRS xi=1 F/Y:", round(100 * s1["repair_1b_crs"][1]["F_over_Y"], 2), "%")

    print("Running Step 2: Asymmetric open steady states, Table 2 & ablation...")
    s2 = run_step2()
    print("  Original Table 2 (xi*=1):", {k: v["F_trade"] for k, v in s2["table2"]["original_ccwz"]["xi_F=1.0"].items()})
    print("  Repaired B Table 2 (xi*=1):", {k: v["F_trade"] for k, v in s2["table2"]["repaired_B_gm_normalized"]["xi_F=1.0"].items()})

    print("Running Step 3: Policy game & welfare surfaces...")
    s3 = run_step3()
    for mk, mv in s3.items():
        print(f"  {mk}: NE=(dP={mv['nash_eq']['d_P']:.4f}, dD={mv['nash_eq']['d_D']:.4f}), max_leak={mv['max_leakage_on_grid']:.2e}")

    print("Running Step 4: Log-linearization + Klein QZ dynamic IRFs...")
    s4 = run_step4()
    print("  BK models checked:", len(s4["bk_determinacy"]), "| max IRF traj res:", max(v["max_irf_traj_res"] for v in s4["bk_determinacy"].values()))

    full = {"step1": s1, "step2": s2, "step3": s3, "step4": s4}
    RESULT_PATH.write_text(json.dumps(full, indent=2, ensure_ascii=False), encoding="utf-8")
    figs = generate_figures(full)
    print(f"Saved JSON to {RESULT_PATH} and {len(figs)} figures to {FIG_DIR}")


if __name__ == "__main__":
    main()
