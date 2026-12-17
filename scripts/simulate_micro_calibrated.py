"""Residual reality-gap diagnostics of the 4-fix baseline and full simulation of the
two reality-calibrated micro-modifications:
  Micro-mod 1: Endogenous cross-border privacy loss attenuation via exporter security-audit labor:
      tau_audit,t = l_comp,t / phi*_{H,t} = (d_D * f*_t - 1) * P_{phi,H,t}^* / w_t
      b(tau_audit,t) = b_0 / (1 + psi * tau_audit,t),   psi >= 0
  Micro-mod 2: Isomorphic non-normalized Home-Bias CES for both outer goods and working data:
      Y_t   = (Y_{H,t}^{(m-1)/m} + omega_F^{1/m} Y_{F,t}^{(m-1)/m})^{m/(m-1)}
      phi_t = (phi_{H,t}^{(omega-1)/omega} + omega_DF^{1/omega} phi_{F,t}^{(omega-1)/omega})^{omega/(omega-1)}
      (zero discontinuity when imports fall to zero: ban_scale == 1.0)

Calibration (all original Table 1 params & Repair 1A g(Phi) params kept unchanged):
  OMEGA_F   = 0.18  -> symmetric free-trade imports/GDP = 15.25% (matches WDI US 14.0%, CN 17.2%)
  OMEGA_DF  = 0.40  -> foreign working data relative adaptability weight
  PSI_AUDIT = 8.0   -> endogenous NE positive data barrier d_D^NE = 1.210 (matches Demirer et al. GDPR +21.1% wedge)

Outputs:
  - research/sim_micro_calibrated_results.json
"""
from __future__ import annotations

import json
import math
import sys
import time
from pathlib import Path
from typing import Any

import numpy as np
from scipy.optimize import least_squares, minimize

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))

from simulate_ch15_repairs import BASE_PARAMS, extract_irf_dict, solve_klein_qz
from simulate_1A_2A_hybrid_pareto import (
    G_BAR,
    KAPPA_G,
    PHI_REF,
    check_1A_global_opt,
    g_and_eps,
    solve_1A_closed,
    solve_1A_open as solve_4fix_open,
    solve_game_for_s as solve_4fix_game,
)

RESULT_PATH = ROOT / "research" / "sim_micro_calibrated_results.json"
FOUR_FIX_JSON = ROOT / "research" / "sim_1A_2A_hybrid_pareto_results.json"

OMEGA_F = 0.18
OMEGA_DF = 0.40
PSI_AUDIT = 8.0


def ce_exact(C_base: float, u_base: float, u_target: float, sigma: float = BASE_PARAMS["sigma"]) -> float:
    """Exact consumption-equivalent welfare change lambda_CE from (C_base, u_base) to u_target."""
    if abs(sigma - 1.0) < 1e-10:
        return math.exp(u_target - u_base) - 1.0
    bracket = 1.0 + (1.0 - sigma) * (u_target - u_base) / (C_base ** (1.0 - sigma))
    if bracket <= 0.0:
        return float("nan")
    return bracket ** (1.0 / (1.0 - sigma)) - 1.0


def solve_micro_open(
    xi_H: float,
    xi_F: float = 1.0,
    regime: str = "open",          # 'goods' | 'F_imp' | 'H_imp' | 'open'
    comp_side: str = "exporter",   # 'exporter' | 'importer'
    d_P: float = 1.0,
    d_Ps: float = 1.0,
    d_D: float = 1.0,
    d_Ds: float = 1.0,
    omega_F: float = OMEGA_F,
    omega_DF: float = OMEGA_DF,
    psi: float = PSI_AUDIT,
    x0: np.ndarray | None = None,
    p: dict[str, float] = BASE_PARAMS,
) -> dict[str, Any]:
    """Solve 2-country steady state with 4 fixes + Micro-mods 1 & 2."""
    beta, sigma, eta, Omega = p["beta"], p["sigma"], p["eta"], p["Omega"]
    alpha, delta_K, dPhi = p["alpha"], p["delta_K"], p["delta_Phi"]
    rho, m, gamma, B, A = p["rho"], p["m"], p["gamma"], p["B"], p["A"]
    Pi, b0, pi_s, f_s = p["Pi"], p["b"], p["pi_s"], p["f_s"]
    om = p["omega"]

    r = 1.0 / beta - 1.0 + delta_K
    u_Phi = 1.0 / beta - 1.0 + dPhi

    has_H_prod = xi_H > 1e-12
    has_F_prod = xi_F > 1e-12
    active_pHs = (regime in ("open", "F_imp")) and has_F_prod
    active_pF = (regime in ("open", "H_imp")) and has_H_prod
    has_H_imp = active_pF
    has_F_imp = active_pHs
    has_H_broker = has_H_prod or active_pHs
    has_F_broker = has_F_prod or active_pF

    I_H = 1.0 if regime in ("open", "F_imp") else 0.0
    I_F = 1.0 if regime in ("open", "H_imp") else 0.0

    names = ["C", "Ps", "N", "Ns", "Y", "Ys", "MC", "MCs", "Cs"]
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
    idx = {nm: i for i, nm in enumerate(names)}
    mu = rho / (rho - 1.0)

    def eval_sys(u: np.ndarray) -> tuple[np.ndarray, dict[str, Any]]:
        C = math.exp(u[idx["C"]])
        Ps = math.exp(u[idx["Ps"]])
        N = math.exp(u[idx["N"]])
        Ns = math.exp(u[idx["Ns"]])
        Y = math.exp(u[idx["Y"]])
        Ys = math.exp(u[idx["Ys"]])
        MC = math.exp(u[idx["MC"]])
        MCs = math.exp(u[idx["MCs"]])
        Cs = math.exp(u[idx["Cs"]])

        D = math.exp(u[idx["D"]]) if has_H_broker else 0.0
        pH = math.exp(u[idx["pH"]]) if has_H_prod else 0.0
        Ds = math.exp(u[idx["Ds"]]) if has_F_broker else 0.0
        pFs = math.exp(u[idx["pFs"]]) if has_F_prod else 0.0
        pHs = math.exp(u[idx["pHs"]]) if active_pHs else 0.0
        pF = math.exp(u[idx["pF"]]) if active_pF else 0.0

        rs = Ps * r
        w = Omega * (C ** sigma) * (N ** eta)
        ws = Omega * Ps * (Cs ** sigma) * (Ns ** eta)

        P_H = P_Hs = mu * MC
        P_Fs = P_F = mu * MCs
        P_idx_H = ((P_H ** (1.0 - m)) + omega_F * ((d_P * P_F) ** (1.0 - m))) ** (1.0 / (1.0 - m))
        P_idx_F = ((P_Fs ** (1.0 - m)) + omega_F * ((d_Ps * P_Hs) ** (1.0 - m))) ** (1.0 / (1.0 - m))
        Y_H = (P_H ** (-m)) * Y
        Y_F = omega_F * ((d_P * P_F) ** (-m)) * Y
        Y_Fs = ((P_Fs / Ps) ** (-m)) * Ys
        Y_Hs = omega_F * ((d_Ps * P_Hs / Ps) ** (-m)) * Ys
        T_H = Y_H + Y_Hs
        T_F = Y_Fs + Y_F

        K = alpha * MC * T_H / r
        Ks = alpha * MCs * T_F / rs
        n = (1.0 - alpha) * MC * T_H / w
        ns = (1.0 - alpha) * MCs * T_F / ws

        if comp_side == "exporter":
            tau_H = ((d_D * f_s - 1.0) * pHs / w) if active_pHs else 0.0
            tau_F = ((d_Ds * f_s - 1.0) * pF / ws) if active_pF else 0.0
            b_H = b0 / (1.0 + psi * max(tau_H, 0.0))
            b_F = b0 / (1.0 + psi * max(tau_F, 0.0))
        elif comp_side == "importer":
            tau_H = ((d_Ds * f_s - 1.0) * pF / w) if active_pF else 0.0
            tau_F = ((d_D * f_s - 1.0) * pHs / ws) if active_pHs else 0.0
            b_H = b0
            b_F = b0
        else:
            raise ValueError(f"Unknown comp_side={comp_side}")

        PD = (2.0 * Pi * (1.0 + b_H * I_H) * pi_s * D * (C ** sigma)) if has_H_broker else 0.0
        if has_H_prod:
            lH = ((B * (1.0 - gamma) * pH / w) ** (1.0 / gamma)) * D
            phiH = B * (D ** gamma) * (lH ** (1.0 - gamma))
        else:
            lH, phiH = 0.0, 0.0
        if active_pHs:
            lHs = ((B * (1.0 - gamma) * pHs / w) ** (1.0 / gamma)) * D
            phiHs = B * (D ** gamma) * (lHs ** (1.0 - gamma))
        else:
            lHs, phiHs = 0.0, 0.0

        PDs = (2.0 * Pi * (1.0 + b_F * I_F) * pi_s * Ps * Ds * (Cs ** sigma)) if has_F_broker else 0.0
        if has_F_prod:
            lFs = ((B * (1.0 - gamma) * pFs / ws) ** (1.0 / gamma)) * Ds
            phiFs = B * (Ds ** gamma) * (lFs ** (1.0 - gamma))
        else:
            lFs, phiFs = 0.0, 0.0
        if active_pF:
            lF = ((B * (1.0 - gamma) * pF / ws) ** (1.0 / gamma)) * Ds
            phiF = B * (Ds ** gamma) * (lF ** (1.0 - gamma))
        else:
            lF, phiF = 0.0, 0.0

        if has_H_prod:
            if has_H_imp:
                pF_eff = d_Ds * f_s * pF
                qH = ((pH ** (1.0 - om)) + omega_DF * (pF_eff ** (1.0 - om))) ** (1.0 / (1.0 - om))
                phi_tot = ((phiH ** ((om - 1.0) / om)) + (omega_DF ** (1.0 / om)) * (phiF ** ((om - 1.0) / om))) ** (om / (om - 1.0))
            else:
                qH = pH
                phi_tot = phiH
            Phi = phi_tot / dPhi
        else:
            qH, phi_tot, Phi = 0.0, 0.0, 1.0

        if has_F_prod:
            if has_F_imp:
                pHs_eff = d_D * f_s * pHs
                qF = ((pFs ** (1.0 - om)) + omega_DF * (pHs_eff ** (1.0 - om))) ** (1.0 / (1.0 - om))
                phis_tot = ((phiFs ** ((om - 1.0) / om)) + (omega_DF ** (1.0 / om)) * (phiHs ** ((om - 1.0) / om))) ** (om / (om - 1.0))
            else:
                qF = pFs
                phis_tot = phiFs
            Phis = phis_tot / dPhi
        else:
            qF, phis_tot, Phis = 0.0, 0.0, 1.0

        gH, epsH = g_and_eps(Phi, xi_H)
        gF, epsF = g_and_eps(Phis, xi_F)

        if comp_side == "exporter":
            l_comp_H = ((d_D * f_s - 1.0) * pHs * phiHs / w) if active_pHs else 0.0
            l_comp_F = ((d_Ds * f_s - 1.0) * pF * phiF / ws) if active_pF else 0.0
            exp_H = P_Hs * Y_Hs + (d_D * f_s * pHs * phiHs if active_pHs else 0.0)
            imp_H = P_F * Y_F + (d_Ds * f_s * pF * phiF if active_pF else 0.0)
        else:
            l_comp_H = ((d_Ds * f_s - 1.0) * pF * phiF / w) if active_pF else 0.0
            l_comp_F = ((d_D * f_s - 1.0) * pHs * phiHs / ws) if active_pHs else 0.0
            exp_H = P_Hs * Y_Hs + (pHs * phiHs if active_pHs else 0.0)
            imp_H = P_F * Y_F + (pF * phiF if active_pF else 0.0)

        eqs = [
            math.log(P_idx_H),
            math.log(P_idx_F) - math.log(Ps),
            math.log(Y) - math.log(C + delta_K * K),
            math.log(Ys) - math.log(Cs + delta_K * Ks),
            math.log(N) - math.log(n + lH + lHs + l_comp_H),
            math.log(Ns) - math.log(ns + lFs + lF + l_comp_F),
            math.log(T_H) - math.log(A * ((gH * K) ** alpha) * (n ** (1.0 - alpha))),
            math.log(T_F) - math.log(A * ((gF * Ks) ** alpha) * (ns ** (1.0 - alpha))),
            math.log(exp_H) - math.log(imp_H),
        ]
        if has_H_broker:
            eqs.append(math.log(PD * D) - math.log(gamma * (pH * phiH + pHs * phiHs)))
        if has_H_prod:
            eqs.append(math.log(u_Phi * qH * Phi) - math.log(alpha * epsH * MC * T_H))
        if has_F_broker:
            eqs.append(math.log(PDs * Ds) - math.log(gamma * (pFs * phiFs + pF * phiF)))
        if has_F_prod:
            eqs.append(math.log(u_Phi * qF * Phis) - math.log(alpha * epsF * MCs * T_F))
        if active_pHs:
            eqs.append(math.log(phiHs / phiFs) - math.log(omega_DF * ((d_D * f_s * pHs / pFs) ** (-om))))
        if active_pF:
            eqs.append(math.log(phiF / phiH) - math.log(omega_DF * ((d_Ds * f_s * pF / pH) ** (-om))))

        T_reb_H = (d_P - 1.0) * P_F * Y_F
        T_reb_F = (d_Ps - 1.0) * P_Hs * Y_Hs
        F_H = (P_H * Y_H + P_Hs * Y_Hs) - r * K - w * n - (pH * phiH + (d_Ds * f_s * pF * phiF if has_H_imp else 0.0))
        F_F = (P_Fs * Y_Fs + P_F * Y_F) - rs * Ks - ws * ns - (pFs * phiFs + (d_D * f_s * pHs * phiHs if has_F_imp else 0.0))
        hh_gap_H = (C + delta_K * K) - (w * N + r * K + PD * D + F_H + T_reb_H)
        hh_gap_F = Ps * (Cs + delta_K * Ks) - (ws * Ns + rs * Ks + PDs * Ds + F_F + T_reb_F)
        Rev_H = P_H * Y_H + P_Hs * Y_Hs
        u_H = (C ** (1.0 - sigma)) / (1.0 - sigma) - Omega * (N ** (1.0 + eta)) / (1.0 + eta) - Pi * (1.0 + b_H * I_H) * pi_s * (D ** 2)
        u_F = (Cs ** (1.0 - sigma)) / (1.0 - sigma) - Omega * (Ns ** (1.0 + eta)) / (1.0 + eta) - Pi * (1.0 + b_F * I_F) * pi_s * (Ds ** 2)
        theta_Pareto = ((Cs / C) ** (-sigma)) / Ps

        imp_goods_share_pct = 100.0 * (P_F * Y_F) / Y
        imp_data_share_pct = (100.0 * (d_Ds * f_s * pF * phiF) / (qH * phi_tot)) if has_H_imp else 0.0

        state = {
            "C": C, "Cs": Cs, "Ps": Ps, "N": N, "Ns": Ns, "n": n, "ns": ns,
            "Y": Y, "Ys": Ys, "T_H": T_H, "T_F": T_F, "K": K, "Ks": Ks,
            "I": delta_K * K, "Is": delta_K * Ks, "MC": MC, "MCs": MCs,
            "P_H": P_H, "P_Hs": P_Hs, "P_Fs": P_Fs, "P_F": P_F,
            "Y_H": Y_H, "Y_Hs": Y_Hs, "Y_Fs": Y_Fs, "Y_F": Y_F,
            "w": w, "ws": ws, "r": r, "rs": rs,
            "D": D, "Ds": Ds, "PD": PD, "PDs": PDs,
            "lH": lH, "lHs": lHs, "lFs": lFs, "lF": lF,
            "l_comp_H": l_comp_H, "l_comp_F": l_comp_F,
            "tau_H": tau_H, "tau_F": tau_F,
            "phiH": phiH, "phiHs": phiHs, "phiFs": phiFs, "phiF": phiF,
            "phi_tot": phi_tot, "phis_tot": phis_tot, "Phi": Phi, "Phis": Phis,
            "qH": qH, "qF": qF, "pH": pH, "pHs": pHs, "pFs": pFs, "pF": pF,
            "gH": gH, "epsH": epsH, "gF": gF, "epsF": epsF,
            "F_H": F_H, "F_F": F_F, "Rev_H": Rev_H, "F_over_Rev_H": F_H / Rev_H,
            "imp_goods_share_pct": imp_goods_share_pct,
            "imp_data_share_pct": imp_data_share_pct,
            "leakage": 0.0, "hh_gap_H": hh_gap_H, "hh_gap_F": hh_gap_F,
            "theta_Pareto": theta_Pareto, "I_H": I_H, "I_F": I_F,
            "b_H": b_H, "b_F": b_F,
            "u_H": u_H, "u_F": u_F, "U_H": u_H / (1.0 - beta), "U_F": u_F / (1.0 - beta),
        }
        return np.array(eqs, dtype=float), state

    if x0 is None or len(x0) != len(names):
        guess_map = {
            "C": math.log(2.0), "Ps": 0.0, "N": math.log(0.6), "Ns": math.log(0.6),
            "Y": math.log(2.5), "Ys": math.log(2.5), "MC": math.log(0.95), "MCs": math.log(0.95),
            "Cs": math.log(2.0), "D": math.log(0.08), "pH": math.log(5.0),
            "Ds": math.log(0.08), "pFs": math.log(5.0), "pHs": math.log(5.0), "pF": math.log(5.0),
        }
        x0 = np.array([guess_map[nm] for nm in names], dtype=float)

    sol = least_squares(lambda v: eval_sys(v)[0], x0, bounds=(-25.0, 25.0), ftol=1e-13, xtol=1e-13, gtol=1e-13, max_nfev=6000)
    res_vec, state = eval_sys(sol.x)
    max_res = float(np.max(np.abs(res_vec)))
    assert max_res < 1e-8, f"Micro Open failed: xi_H={xi_H}, regime={regime}, res={max_res}"
    assert abs(state["hh_gap_H"]) < 1e-10 and abs(state["hh_gap_F"]) < 1e-10, f"Budget gap: {state['hh_gap_H']}, {state['hh_gap_F']}"
    loc_conc, v_ss, v_coast, beats_coast, glob_max = check_1A_global_opt(
        state["epsH"], state["F_over_Rev_H"], rho, alpha, beta, dPhi
    )
    state.update({
        "locally_concave": loc_conc,
        "v_ss": v_ss,
        "v_coast": v_coast,
        "firm_ss_beats_coast": beats_coast,
        "is_global_max": glob_max,
        "max_res": max_res,
        "x_sol": sol.x,
    })
    return state


# ===========================================================================
# Part A: Four-Fix Residual Empirical Gap Diagnostics & Falsification Scans
# ===========================================================================
def run_four_fix_diagnostics() -> dict[str, Any]:
    sc1 = solve_1A_closed(1.0)
    g1 = solve_4fix_open(1.0, 1.0, "goods", "exporter")
    o1 = solve_4fix_open(1.0, 1.0, "open", "exporter")
    f1 = solve_4fix_open(1.0, 1.0, "F_imp", "exporter")

    imp_share_sym = 100.0 * (g1["P_F"] * g1["Y_F"]) / g1["Y"]
    ce_goods_sym = 100.0 * ce_exact(sc1["C"], sc1["u"], g1["u_H"])
    ce_open_sym = 100.0 * ce_exact(sc1["C"], sc1["u"], o1["u_H"])
    ce_fimp_vs_goods_sym = 100.0 * ce_exact(g1["C"], g1["u_H"], f1["u_H"])

    # Prohibitive tariff scan under 4-fix (residual -0.522% ban gap)
    dP_grid = [1.0, 1.5, 2.0, 3.0, 5.0, 10.0, 20.0, 40.0, 60.0]
    prohib_ce = []
    prohib_imp_share = []
    xw = g1["x_sol"]
    for dpv in dP_grid:
        st = solve_4fix_open(1.0, 1.0, "goods", "exporter", d_P=dpv, d_Ps=dpv, x0=xw)
        xw = st["x_sol"]
        prohib_ce.append(100.0 * ce_exact(sc1["C"], sc1["u"], st["u_H"]))
        prohib_imp_share.append(100.0 * (st["P_F"] * st["Y_F"]) / st["Y"])

    # Unilateral outflow (F_imp) vs Goods across xi in [0, 1.75]
    xis = np.round(np.linspace(0.0, 1.75, 36), 4)
    fimp_vs_goods_H = []
    fimp_vs_goods_F = []
    for x in xis:
        xg = solve_4fix_open(float(x), 1.0, "goods", "exporter")
        xf = solve_4fix_open(float(x), 1.0, "F_imp", "exporter")
        fimp_vs_goods_H.append(100.0 * ce_exact(xg["C"], xg["u_H"], xf["u_H"]))
        fimp_vs_goods_F.append(100.0 * ce_exact(xg["Cs"], xg["u_F"], xf["u_F"]))

    # Welfare slope wrt d_D under constant b in {1, 2, 4, 8, 12} (falsification!)
    dD_grid = np.round(np.linspace(1.0, 2.4, 29), 4)
    b_falsification_rows = []
    dD_curves_by_b: dict[str, list[float]] = {}
    for b_val in (1.0, 2.0, 4.0, 8.0, 12.0):
        p_b = dict(BASE_PARAMS)
        p_b["b"] = float(b_val)
        free_b = solve_4fix_open(1.0, 1.0, "open", "exporter", d_P=1.0, d_Ps=1.0, d_D=1.0, d_Ds=1.0, s_priv=0.0, p=p_b)
        st_eps = solve_4fix_open(1.0, 1.0, "open", "exporter", d_P=1.0, d_Ps=1.0, d_D=1.01, d_Ds=1.0, s_priv=0.0, p=p_b, x0=free_b["x_sol"])
        slope_at_1 = (st_eps["U_H"] - free_b["U_H"]) / 0.01
        b_falsification_rows.append({
            "b": b_val,
            "d_D_ne": 1.000,
            "slope_dUH_ddD_at_1": float(slope_at_1),
            "imp_share_pct": 100.0 * (free_b["P_F"] * free_b["Y_F"]) / free_b["Y"],
        })
        if b_val in (1.0, 4.0, 12.0):
            curve = []
            xw_c = free_b["x_sol"]
            for dd_v in dD_grid:
                stc = solve_4fix_open(1.0, 1.0, "open", "exporter", d_P=1.0, d_Ps=1.0, d_D=float(dd_v), d_Ds=1.0, s_priv=0.0, p=p_b, x0=xw_c)
                xw_c = stc["x_sol"]
                curve.append(100.0 * ce_exact(free_b["C"], free_b["u_H"], stc["u_H"]))
            dD_curves_by_b[f"b={int(b_val)}"] = curve

    # Pure m scan: import share remains 50.0%
    m_scan_rows = []
    for m_val in (3.0, 5.0, 8.0):
        p_m = dict(BASE_PARAMS)
        p_m["m"] = float(m_val)
        stm = solve_4fix_open(1.0, 1.0, "open", "exporter", p=p_m)
        cem = 100.0 * ce_exact(sc1["C"], sc1["u"], stm["u_H"])
        m_scan_rows.append({
            "m": m_val,
            "imp_share_pct": 100.0 * (stm["P_F"] * stm["Y_F"]) / stm["Y"],
            "ce_open_vs_closed_pct": float(cem),
        })

    # Load 4-fix NE from existing JSON if present, else compute
    if FOUR_FIX_JSON.exists():
        j4 = json.loads(FOUR_FIX_JSON.read_text(encoding="utf-8"))
        ne4_exp = j4["module2"]["surfaces"]["Hybrid_B_s0"]
        dP_ne4, dD_ne4 = float(ne4_exp["d_P_ne"]), float(ne4_exp["d_D_ne"])
    else:
        ne4_exp = solve_4fix_game("exporter", 0.0, compute_surface=False)
        dP_ne4, dD_ne4 = float(ne4_exp["d_P_ne"]), float(ne4_exp["d_D_ne"])

    return {
        "sym_summary": {
            "imp_goods_share_pct": float(imp_share_sym),
            "ce_goods_vs_closed_pct": float(ce_goods_sym),
            "ce_open_vs_closed_pct": float(ce_open_sym),
            "ce_fimp_vs_goods_pct": float(ce_fimp_vs_goods_sym),
            "prohib_dP60_ce_vs_closed_pct": float(prohib_ce[-1]),
            "d_P_ne": dP_ne4,
            "d_D_ne": dD_ne4,
        },
        "prohib_tariff_scan": {"dP_grid": dP_grid, "ce_vs_closed_pct": prohib_ce, "imp_share_pct": prohib_imp_share},
        "fimp_vs_goods_curve": {"xis": xis.tolist(), "ce_H_pct": fimp_vs_goods_H, "ce_F_pct": fimp_vs_goods_F},
        "dD_grid": dD_grid.tolist(),
        "dD_curves_by_b": dD_curves_by_b,
        "b_falsification_rows": b_falsification_rows,
        "m_scan_rows": m_scan_rows,
    }


# ===========================================================================
# Part B: Calibrated Micro-Modified Steady States & Comparison
# ===========================================================================
def run_calibrated_steady_states() -> dict[str, Any]:
    sc1 = solve_1A_closed(1.0)
    g1 = solve_micro_open(1.0, 1.0, "goods", "exporter")
    f1 = solve_micro_open(1.0, 1.0, "F_imp", "exporter")
    o1 = solve_micro_open(1.0, 1.0, "open", "exporter")
    p60 = solve_micro_open(1.0, 1.0, "goods", "exporter", d_P=60.0, d_Ps=60.0)

    # Full xi scan [0, 1.75]
    xis = np.round(np.linspace(0.0, 1.75, 36), 4)
    closed_rows = [solve_1A_closed(float(x)) for x in xis]

    def scan_regime(reg: str, dDs_v: float = 1.0, dD_v: float = 1.0) -> list[dict[str, Any]]:
        rows = []
        xw = None
        for x in xis:
            st = solve_micro_open(float(x), 1.0, reg, "exporter", d_D=dD_v, d_Ds=dDs_v, x0=xw)
            assert st["is_global_max"] and st["firm_ss_beats_coast"] and st["F_over_Rev_H"] > 0.0
            xw = st["x_sol"]
            rows.append(st)
        return rows

    goods_rows = scan_regime("goods")
    fimp_rows = scan_regime("F_imp")
    himp_rows = scan_regime("H_imp")
    open_10_rows = scan_regime("open", 1.0, 1.0)
    open_15_rows = scan_regime("open", 1.5, 1.0)
    open_20_rows = scan_regime("open", 2.0, 1.0)

    def pack_curves(rows: list[dict[str, Any]]) -> dict[str, Any]:
        return {
            "ce_H_vs_closed_pct": [100.0 * ce_exact(closed_rows[i]["C"], closed_rows[i]["u"], rows[i]["u_H"]) for i in range(len(xis))],
            "ce_F_vs_closed_pct": [100.0 * ce_exact(closed_rows[20]["C"], closed_rows[20]["u"], rows[i]["u_F"]) for i in range(len(xis))],
            "ce_H_vs_goods_pct": [100.0 * ce_exact(goods_rows[i]["C"], goods_rows[i]["u_H"], rows[i]["u_H"]) for i in range(len(xis))],
            "ce_F_vs_goods_pct": [100.0 * ce_exact(goods_rows[i]["Cs"], goods_rows[i]["u_F"], rows[i]["u_F"]) for i in range(len(xis))],
            "theta_Pareto": [r["theta_Pareto"] for r in rows],
            "epsH": [r["epsH"] for r in rows],
            "F_over_Rev_H_pct": [100.0 * r["F_over_Rev_H"] for r in rows],
            "l_comp_H_pct": [100.0 * r["l_comp_H"] / r["N"] for r in rows],
            "l_comp_F_pct": [100.0 * r["l_comp_F"] / r["Ns"] for r in rows],
            "b_H": [r["b_H"] for r in rows],
            "b_F": [r["b_F"] for r in rows],
        }

    # Prohibitive tariff scan under calibrated micro-mod 2
    dP_grid = [1.0, 1.5, 2.0, 3.0, 5.0, 10.0, 20.0, 40.0, 60.0]
    prohib_ce = []
    xw = g1["x_sol"]
    for dpv in dP_grid:
        st = solve_micro_open(1.0, 1.0, "goods", "exporter", d_P=dpv, d_Ps=dpv, x0=xw)
        xw = st["x_sol"]
        prohib_ce.append(100.0 * ce_exact(sc1["C"], sc1["u"], st["u_H"]))

    return {
        "sym_summary": {
            "Y_closed": float(sc1["Y"]),
            "Y_goods": float(g1["Y"]),
            "Y_open": float(o1["Y"]),
            "Y_dP60": float(p60["Y"]),
            "Y_dP60_diff_pct": float(100.0 * (p60["Y"] - sc1["Y"]) / sc1["Y"]),
            "ce_dP60_vs_closed_pct": float(100.0 * ce_exact(sc1["C"], sc1["u"], p60["u_H"])),
            "imp_goods_share_pct": float(g1["imp_goods_share_pct"]),
            "imp_open_goods_share_pct": float(o1["imp_goods_share_pct"]),
            "imp_open_data_share_pct": float(o1["imp_data_share_pct"]),
            "ce_goods_vs_closed_pct": float(100.0 * ce_exact(sc1["C"], sc1["u"], g1["u_H"])),
            "ce_open_vs_closed_pct": float(100.0 * ce_exact(sc1["C"], sc1["u"], o1["u_H"])),
            "ce_open_vs_goods_pct": float(100.0 * ce_exact(g1["C"], g1["u_H"], o1["u_H"])),
            "ce_fimp_vs_goods_pct": float(100.0 * ce_exact(g1["C"], g1["u_H"], f1["u_H"])),
            "F_over_Rev_open_pct": float(100.0 * o1["F_over_Rev_H"]),
        },
        "prohib_tariff_scan": {"dP_grid": dP_grid, "ce_vs_closed_pct": prohib_ce},
        "xis": xis.tolist(),
        "curves": {
            "goods_only": pack_curves(goods_rows),
            "unilateral_F_imp": pack_curves(fimp_rows),
            "unilateral_H_imp": pack_curves(himp_rows),
            "open_dDs_1.0": pack_curves(open_10_rows),
            "open_dDs_1.5": pack_curves(open_15_rows),
            "open_dDs_2.0": pack_curves(open_20_rows),
        },
    }


# ===========================================================================
# Part C: Calibrated Policy Game, Inverted-U & Reaction Surfaces
# ===========================================================================
def solve_micro_game(psi: float = PSI_AUDIT, compute_surface: bool = False) -> dict[str, Any]:
    free_ss = solve_micro_open(1.0, 1.0, "open", "exporter", d_P=1.0, d_Ps=1.0, d_D=1.0, d_Ds=1.0, psi=psi)
    x_base = free_ss["x_sol"]

    def best_resp(dPs: float, dDs: float, init_pair: tuple[float, float] = (1.20, 1.20)) -> tuple[float, float]:
        gP = [1.0, 1.20, 1.45]
        gD = [1.0, 1.15, 1.35, 1.70]
        best_u = -1e18
        best_z = init_pair
        xw = x_base
        for gp in gP:
            for gd in gD:
                st = solve_micro_open(1.0, 1.0, "open", "exporter", d_P=gp, d_Ps=dPs, d_D=gd, d_Ds=dDs, psi=psi, x0=xw)
                xw = st["x_sol"]
                if st["U_H"] > best_u:
                    best_u = st["U_H"]
                    best_z = (gp, gd)
        opt = minimize(
            lambda z: -solve_micro_open(1.0, 1.0, "open", "exporter", d_P=float(z[0]), d_Ps=dPs, d_D=float(z[1]), d_Ds=dDs, psi=psi, x0=x_base)["U_H"],
            x0=np.array(best_z, dtype=float),
            method="L-BFGS-B",
            bounds=[(1.0, 4.0), (1.0, 4.0)],
            options={"ftol": 1e-11, "eps": 1e-4},
        )
        return float(opt.x[0]), float(opt.x[1])

    dP_ne, dD_ne = best_resp(1.0, 1.0)
    converged = False
    for _ in range(25):
        ndP, ndD = best_resp(dP_ne, dD_ne, (dP_ne, dD_ne))
        if abs(ndP - dP_ne) < 1e-4 and abs(ndD - dD_ne) < 1e-4:
            dP_ne, dD_ne = ndP, ndD
            converged = True
            break
        dP_ne, dD_ne = ndP, ndD
    assert converged and dP_ne < 3.99 and dD_ne < 3.99, f"Micro NE failed for psi={psi}: {dP_ne}, {dD_ne}"
    ne_ss = solve_micro_open(1.0, 1.0, "open", "exporter", d_P=dP_ne, d_Ps=dP_ne, d_D=dD_ne, d_Ds=dD_ne, psi=psi, x0=x_base)
    sc1 = solve_1A_closed(1.0)
    ce_vs_free = 100.0 * ce_exact(free_ss["C"], free_ss["u_H"], ne_ss["u_H"])
    ce_vs_closed = 100.0 * ce_exact(sc1["C"], sc1["u"], ne_ss["u_H"])

    out: dict[str, Any] = {
        "psi": psi,
        "d_P_ne": dP_ne,
        "d_D_ne": dD_ne,
        "ce_vs_free_pct": float(ce_vs_free),
        "ce_vs_closed_pct": float(ce_vs_closed),
        "l_comp_share_pct": float(100.0 * ne_ss["l_comp_H"] / ne_ss["N"]),
        "b_ne": float(ne_ss["b_H"]),
        "tau_ne": float(ne_ss["tau_H"]),
        "imp_goods_share_pct": float(ne_ss["imp_goods_share_pct"]),
        "max_hh_gap": float(max(abs(ne_ss["hh_gap_H"]), abs(ne_ss["hh_gap_F"]))),
    }

    if compute_surface:
        grid_opp = np.array([1.0, 1.5, 2.0, 2.5, 3.0])
        br_dP = np.zeros((len(grid_opp), len(grid_opp)))
        br_dD = np.zeros((len(grid_opp), len(grid_opp)))
        max_hh = 0.0
        for j, dPs_v in enumerate(grid_opp):
            for i, dDs_v in enumerate(grid_opp):
                bp, bd = best_resp(float(dPs_v), float(dDs_v), (dP_ne, dD_ne))
                br_dP[j, i] = bp
                br_dD[j, i] = bd
                st = solve_micro_open(1.0, 1.0, "open", "exporter", d_P=bp, d_Ps=float(dPs_v), d_D=bd, d_Ds=float(dDs_v), psi=psi, x0=x_base)
                max_hh = max(max_hh, abs(st["hh_gap_H"]), abs(st["hh_gap_F"]))
        out["grid_opp"] = grid_opp.tolist()
        out["br_dP"] = br_dP.tolist()
        out["br_dD"] = br_dD.tolist()
        out["max_hh_gap_on_grid"] = float(max_hh)
    return out


def run_calibrated_policy_game() -> dict[str, Any]:
    ne_main = solve_micro_game(PSI_AUDIT, compute_surface=True)
    dP_ne, dD_ne = ne_main["d_P_ne"], ne_main["d_D_ne"]

    # Inverted-U welfare curve wrt home data barrier d_D in [1.0, 2.4]
    dD_grid = np.round(np.linspace(1.0, 2.4, 29), 4)
    st_ref_ne = solve_micro_open(1.0, 1.0, "open", "exporter", d_P=dP_ne, d_Ps=dP_ne, d_D=1.0, d_Ds=dD_ne)
    st_ref_free = solve_micro_open(1.0, 1.0, "open", "exporter", d_P=1.0, d_Ps=1.0, d_D=1.0, d_Ds=1.0)
    ce_vs_1_given_ne = []
    b_curve_given_ne = []
    lcomp_curve_given_ne = []
    ce_vs_1_given_free = []

    xw1, xw2 = st_ref_ne["x_sol"], st_ref_free["x_sol"]
    for dd in dD_grid:
        s1 = solve_micro_open(1.0, 1.0, "open", "exporter", d_P=dP_ne, d_Ps=dP_ne, d_D=float(dd), d_Ds=dD_ne, x0=xw1)
        xw1 = s1["x_sol"]
        ce_vs_1_given_ne.append(100.0 * ce_exact(st_ref_ne["C"], st_ref_ne["u_H"], s1["u_H"]))
        b_curve_given_ne.append(float(s1["b_H"]))
        lcomp_curve_given_ne.append(100.0 * float(s1["l_comp_H"] / s1["N"]))

        s2 = solve_micro_open(1.0, 1.0, "open", "exporter", d_P=1.0, d_Ps=1.0, d_D=float(dd), d_Ds=1.0, x0=xw2)
        xw2 = s2["x_sol"]
        ce_vs_1_given_free.append(100.0 * ce_exact(st_ref_free["C"], st_ref_free["u_H"], s2["u_H"]))

    # Psi sensitivity scan
    psi_grid = [0.0, 1.0, 2.0, 4.0, 6.0, 8.0, 10.0, 12.0]
    psi_scan = [solve_micro_game(pv, compute_surface=False) for pv in psi_grid]

    return {
        "ne_main": ne_main,
        "dD_grid": dD_grid.tolist(),
        "inverted_u_given_ne": {
            "ce_pct_vs_dD1": ce_vs_1_given_ne,
            "b_H": b_curve_given_ne,
            "l_comp_H_pct": lcomp_curve_given_ne,
        },
        "inverted_u_given_free": {
            "ce_pct_vs_dD1": ce_vs_1_given_free,
        },
        "psi_scan": psi_scan,
    }


# ===========================================================================
# Part D: Dynamic Log-Linearization + Klein QZ under Micro-mods 1 & 2
# ===========================================================================
def linearize_and_solve_closed(p: dict[str, float] = BASE_PARAMS) -> dict[str, Any]:
    ss = solve_1A_closed(1.0, p=p)
    beta, sigma, eta, Omega = p["beta"], p["sigma"], p["eta"], p["Omega"]
    alpha, delta_K, dPhi = p["alpha"], p["delta_K"], p["delta_Phi"]
    rho, gamma, B, A, Pi, pi_s = p["rho"], p["gamma"], p["B"], p["A"], p["Pi"], p["pi_s"]
    z_mc = (rho - 1.0) / rho

    s_names = ["K", "Phi"]
    j_names = ["C", "q", "N", "n", "l", "D", "phi", "Y", "I", "w", "r", "PD", "MC"]
    z_names = ["A", "pi"]
    ss_s = np.array([ss[k] for k in s_names])
    ss_j = np.array([ss[k] for k in j_names])
    ss_z = np.array([A, pi_s])

    def dyn_eqs(s_next, j_next, s_cur, j_cur, z_cur):
        K_n, Phi_n = ss_s * np.exp(s_next)
        C_n, q_n, _, _, _, _, _, Y_n, _, _, r_n, _, MC_n = ss_j * np.exp(j_next)
        K_c, Phi_c = ss_s * np.exp(s_cur)
        C_c, q_c, N_c, n_c, l_c, D_c, phi_c, Y_c, I_c, w_c, r_c, PD_c, MC_c = ss_j * np.exp(j_cur)
        A_c, pi_c = ss_z * np.exp(z_cur)

        M_n = beta * ((C_n / C_c) ** (-sigma))
        g_c, _ = g_and_eps(Phi_c, 1.0)
        _, eps_n = g_and_eps(Phi_n, 1.0)
        return np.array([
            K_n - (1.0 - delta_K) * K_c - I_c,
            Phi_n - (1.0 - dPhi) * Phi_c - phi_c,
            1.0 - M_n * (r_n + 1.0 - delta_K),
            q_c - M_n * (alpha * eps_n * MC_n * Y_n / Phi_n + (1.0 - dPhi) * q_n),
            Y_c - C_c - I_c,
            N_c - n_c - l_c,
            Y_c - A_c * ((g_c * K_c) ** alpha) * (n_c ** (1.0 - alpha)),
            r_c * K_c - alpha * MC_c * Y_c,
            w_c * n_c - (1.0 - alpha) * MC_c * Y_c,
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
    z0, s0, j0 = np.zeros(n_z), np.zeros(n_s), np.zeros(n_j)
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

    rho_Z = np.diag([p["rho_A"], p["rho_pi"]])
    klein = solve_klein_qz(A_mat, B_mat, C_mat, rho_Z, n_s)
    return {"ss": ss, "s_names": s_names, "j_names": j_names, "z_names": z_names, "rho_Z": rho_Z, "klein": klein}


def linearize_and_solve_micro_open(
    xi_H: float = 1.0,
    xi_F: float = 1.0,
    regime: str = "open",
    d_P: float = 1.0,
    d_Ps: float = 1.0,
    d_D: float = 1.0,
    d_Ds: float = 1.0,
    omega_F: float = OMEGA_F,
    omega_DF: float = OMEGA_DF,
    psi: float = PSI_AUDIT,
    p: dict[str, float] = BASE_PARAMS,
) -> dict[str, Any]:
    ss = solve_micro_open(
        xi_H, xi_F, regime, "exporter",
        d_P=d_P, d_Ps=d_Ps, d_D=d_D, d_Ds=d_Ds,
        omega_F=omega_F, omega_DF=omega_DF, psi=psi, p=p,
    )
    beta, sigma, eta, Omega = p["beta"], p["sigma"], p["eta"], p["Omega"]
    alpha, delta_K, dPhi = p["alpha"], p["delta_K"], p["delta_Phi"]
    rho, m, gamma, B, A = p["rho"], p["m"], p["gamma"], p["B"], p["A"]
    Pi, b0, pi_s, f_s, om = p["Pi"], p["b"], p["pi_s"], p["f_s"], p["omega"]
    mu = rho / (rho - 1.0)
    I_H, I_F = ss["I_H"], ss["I_F"]
    vartheta = ss["theta_Pareto"]

    has_barrier_comp = (regime == "open") and ((d_D * f_s > 1.0 + 1e-10) or (d_Ds * f_s > 1.0 + 1e-10))

    s_names = ["K", "Ks", "Phi", "Phis"]
    j_names = [
        "C", "Cs", "Ps", "qH", "qF", "N", "Ns", "n", "ns",
        "Y", "Ys", "T_H", "T_F", "I", "Is", "MC", "MCs",
        "w", "ws", "r", "rs", "D", "Ds", "PD", "PDs",
        "lH", "lFs", "phiH", "phiFs", "pH", "pFs", "phi_tot", "phis_tot",
        "b_H", "b_F",
    ]
    if regime == "open":
        j_names += ["lHs", "lF", "phiHs", "phiF", "pHs", "pF"]
    if has_barrier_comp:
        j_names += ["l_comp_H", "l_comp_F"]
    z_names = ["A", "pi", "f"]

    ss_s = np.array([ss[k] for k in s_names])
    ss_j = np.array([ss[k] for k in j_names])
    ss_z = np.array([A, pi_s, f_s])
    j_idx = {k: i for i, k in enumerate(j_names)}

    def dyn_eqs(s_next, j_next, s_cur, j_cur, z_cur):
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
        b_H_c, b_F_c = J_c[j_idx["b_H"]], J_c[j_idx["b_F"]]

        M_n = beta * ((C_n / C_c) ** (-sigma))
        Ms_n = beta * ((Cs_n / Cs_c) ** (-sigma)) * (Ps_c / Ps_n)

        gH_c, _ = g_and_eps(Phi_c, xi_H)
        gF_c, _ = g_and_eps(Phis_c, xi_F)
        _, epsH_n = g_and_eps(Phi_n, xi_H)
        _, epsF_n = g_and_eps(Phis_n, xi_F)

        P_H_c = P_Hs_c = mu * MC_c
        P_Fs_c = P_F_c = mu * MCs_c
        Y_H_c = (P_H_c ** (-m)) * Y_c
        Y_F_c = omega_F * ((d_P * P_F_c) ** (-m)) * Y_c
        Y_Fs_c = ((P_Fs_c / Ps_c) ** (-m)) * Ys_c
        Y_Hs_c = omega_F * ((d_Ps * P_Hs_c / Ps_c) ** (-m)) * Ys_c

        if regime == "open":
            lHs_c, lF_c = J_c[j_idx["lHs"]], J_c[j_idx["lF"]]
            phiHs_c, phiF_c = J_c[j_idx["phiHs"]], J_c[j_idx["phiF"]]
            pHs_c, pF_c = J_c[j_idx["pHs"]], J_c[j_idx["pF"]]
        else:
            lHs_c = lF_c = phiHs_c = phiF_c = pHs_c = pF_c = 0.0

        if has_barrier_comp:
            l_comp_H_c = J_c[j_idx["l_comp_H"]]
            l_comp_F_c = J_c[j_idx["l_comp_F"]]
            tau_H_c = (d_D * f_s - 1.0) * pHs_c / w_c
            tau_F_c = (d_Ds * f_c - 1.0) * pF_c / ws_c
        else:
            l_comp_H_c = (d_D * f_s - 1.0) * pHs_c * phiHs_c / w_c if regime == "open" else 0.0
            l_comp_F_c = (d_Ds * f_c - 1.0) * pF_c * phiF_c / ws_c if regime == "open" else 0.0
            tau_H_c = (d_D * f_s - 1.0) * pHs_c / w_c if regime == "open" else 0.0
            tau_F_c = (d_Ds * f_c - 1.0) * pF_c / ws_c if regime == "open" else 0.0

        eqs = [
            K_n - (1.0 - delta_K) * K_c - I_c,
            Ks_n - (1.0 - delta_K) * Ks_c - Is_c,
            Phi_n - (1.0 - dPhi) * Phi_c - phi_tot_c,
            Phis_n - (1.0 - dPhi) * Phis_c - phis_tot_c,
            1.0 - M_n * (r_n + 1.0 - delta_K),
            Ps_c - Ms_n * (rs_n + (1.0 - delta_K) * Ps_n),
            qH_c - M_n * (alpha * epsH_n * MC_n * T_H_n / Phi_n + (1.0 - dPhi) * qH_n),
            qF_c - Ms_n * (alpha * epsF_n * MCs_n * T_F_n / Phis_n + (1.0 - dPhi) * qF_n),
            (P_H_c ** (1.0 - m)) + omega_F * ((d_P * P_F_c) ** (1.0 - m)) - 1.0,
            (P_Fs_c ** (1.0 - m)) + omega_F * ((d_Ps * P_Hs_c) ** (1.0 - m)) - (Ps_c ** (1.0 - m)),
            ((Cs_c / C_c) ** (-sigma)) - vartheta * Ps_c,
            Y_c - C_c - I_c,
            Ys_c - Cs_c - Is_c,
            T_H_c - Y_H_c - Y_Hs_c,
            T_F_c - Y_Fs_c - Y_F_c,
            N_c - n_c - lH_c - lHs_c - l_comp_H_c,
            Ns_c - ns_c - lFs_c - lF_c - l_comp_F_c,
            T_H_c - A_c * ((gH_c * K_c) ** alpha) * (n_c ** (1.0 - alpha)),
            T_F_c - A * ((gF_c * Ks_c) ** alpha) * (ns_c ** (1.0 - alpha)),
            r_c * K_c - alpha * MC_c * T_H_c,
            rs_c * Ks_c - alpha * MCs_c * T_F_c,
            w_c * n_c - (1.0 - alpha) * MC_c * T_H_c,
            ws_c * ns_c - (1.0 - alpha) * MCs_c * T_F_c,
            w_c - Omega * (C_c ** sigma) * (N_c ** eta),
            ws_c - Omega * Ps_c * (Cs_c ** sigma) * (Ns_c ** eta),
            PD_c - 2.0 * Pi * (1.0 + b_H_c * I_H) * pi_c * D_c * (C_c ** sigma),
            PDs_c - 2.0 * Pi * (1.0 + b_F_c * I_F) * pi_s * Ps_c * Ds_c * (Cs_c ** sigma),
            b_H_c - b0 / (1.0 + psi * max(tau_H_c, 0.0)),
            b_F_c - b0 / (1.0 + psi * max(tau_F_c, 0.0)),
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
                phi_tot_c - ((phiH_c ** ((om - 1.0) / om)) + (omega_DF ** (1.0 / om)) * (phiF_c ** ((om - 1.0) / om))) ** (om / (om - 1.0)),
                phis_tot_c - ((phiFs_c ** ((om - 1.0) / om)) + (omega_DF ** (1.0 / om)) * (phiHs_c ** ((om - 1.0) / om))) ** (om / (om - 1.0)),
                phiH_c - ((pH_c / qH_c) ** (-om)) * phi_tot_c,
                phiF_c - omega_DF * ((d_Ds * f_c * pF_c / qH_c) ** (-om)) * phi_tot_c,
                phiFs_c - ((pFs_c / qF_c) ** (-om)) * phis_tot_c,
                phiHs_c - omega_DF * ((d_D * f_s * pHs_c / qF_c) ** (-om)) * phis_tot_c,
            ]
        else:
            eqs += [
                phi_tot_c - phiH_c,
                phis_tot_c - phiFs_c,
                qH_c - pH_c,
                qF_c - pFs_c,
            ]
        if has_barrier_comp:
            eqs += [
                w_c * l_comp_H_c - (d_D * f_s - 1.0) * pHs_c * phiHs_c,
                ws_c * l_comp_F_c - (d_Ds * f_c - 1.0) * pF_c * phiF_c,
            ]
        return np.array(eqs, dtype=float)

    n_s, n_j, n_z = len(s_names), len(j_names), len(z_names)
    n_tot = n_s + n_j
    ss_dyn_res = float(np.max(np.abs(dyn_eqs(np.zeros(n_s), np.zeros(n_j), np.zeros(n_s), np.zeros(n_j), np.zeros(n_z)))))
    assert ss_dyn_res < 1e-9, f"Micro dynamic SS residual {ss_dyn_res}"

    eps = 1e-6
    A_mat = np.zeros((n_tot, n_tot))
    B_mat = np.zeros((n_tot, n_tot))
    C_mat = np.zeros((n_tot, n_z))
    z0, s0, j0 = np.zeros(n_z), np.zeros(n_s), np.zeros(n_j)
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

    rho_Z = np.diag([p["rho_A"], p["rho_pi"], p["rho_f"]])
    klein = solve_klein_qz(A_mat, B_mat, C_mat, rho_Z, n_s)
    return {
        "ss": ss, "s_names": s_names, "j_names": j_names, "z_names": z_names,
        "rho_Z": rho_Z, "klein": klein, "ss_dyn_res": ss_dyn_res,
    }


def run_calibrated_dynamics(d_P_ne: float, d_D_ne: float) -> dict[str, Any]:
    specs = {
        "closed": linearize_and_solve_closed(),
        "goods": linearize_and_solve_micro_open(1.0, 1.0, "goods", 1.0, 1.0, 1.0, 1.0),
        "open_free": linearize_and_solve_micro_open(1.0, 1.0, "open", 1.0, 1.0, 1.0, 1.0),
        "open_ne": linearize_and_solve_micro_open(1.0, 1.0, "open", d_P_ne, d_P_ne, d_D_ne, d_D_ne),
        "open_ne_no_psi": linearize_and_solve_micro_open(1.0, 1.0, "open", d_P_ne, d_P_ne, d_D_ne, d_D_ne, psi=0.0),
    }

    bk_summary = {}
    irfs_A = {}
    irfs_pi = {}
    irfs_f = {}

    for nm, mdl in specs.items():
        kl = mdl["klein"]
        assert kl["n_stable"] == kl["n_states"], f"BK failed for {nm}: {kl['n_stable']} != {kl['n_states']}"
        irfA, rA = extract_irf_dict(mdl, 0, 40)
        irfs_A[nm] = irfA
        max_r = rA
        if nm != "closed":
            irfP, rP = extract_irf_dict(mdl, 1, 40)
            irfF, rF = extract_irf_dict(mdl, 2, 40)
            irfs_pi[nm] = irfP
            irfs_f[nm] = irfF
            max_r = max(max_r, rP, rF)
        assert max_r < 1e-10, f"IRF trajectory residual too large for {nm}: {max_r}"
        bk_summary[nm] = {
            "n_states": kl["n_states"],
            "n_stable": kl["n_stable"],
            "max_stable_eig": kl["max_stable_eig"],
            "min_unstable_eig": kl["min_unstable_eig"],
            "theta_Pareto": mdl["ss"].get("theta_Pareto", 1.0),
            "b_ss": mdl["ss"].get("b_H", 1.0),
            "max_irf_traj_res": float(max_r),
        }

    return {
        "bk_summary": bk_summary,
        "irfs_A_shock": irfs_A,
        "irfs_pi_shock": irfs_pi,
        "irfs_f_shock": irfs_f,
    }


def main() -> None:
    t0 = time.time()
    print("[1/4] Running 4-fix residual empirical gap diagnostics & parameter falsification...")
    d4 = run_four_fix_diagnostics()
    print("  4-fix sym summary:", json.dumps(d4["sym_summary"], ensure_ascii=False))

    print("[2/4] Running Micro-mods 1 & 2 calibrated steady states...")
    cal_ss = run_calibrated_steady_states()
    print("  Calibrated sym summary:", json.dumps(cal_ss["sym_summary"], ensure_ascii=False))

    print("[3/4] Running Micro-mods 1 & 2 2D Policy Game & Inverted-U...")
    cal_pg = run_calibrated_policy_game()
    ne = cal_pg["ne_main"]
    print(f"  Calibrated NE: d_P={ne['d_P_ne']:.4f}, d_D={ne['d_D_ne']:.4f}, l_comp={ne['l_comp_share_pct']:.4f}%, b_ne={ne['b_ne']:.4f}")

    print("[4/4] Running Dynamic Log-Linearization + Klein QZ...")
    cal_dyn = run_calibrated_dynamics(ne["d_P_ne"], ne["d_D_ne"])
    print("  BK checks:", len(cal_dyn["bk_summary"]), "all n_stable==n_states; max IRF res:", max(v["max_irf_traj_res"] for v in cal_dyn["bk_summary"].values()))

    full = {
        "params": {
            "PHI_REF": PHI_REF,
            "G_BAR": G_BAR,
            "KAPPA_G": KAPPA_G,
            "OMEGA_F": OMEGA_F,
            "OMEGA_DF": OMEGA_DF,
            "PSI_AUDIT": PSI_AUDIT,
        },
        "four_fix_diagnostics": d4,
        "calibrated_steady_state": cal_ss,
        "calibrated_policy_game": cal_pg,
        "calibrated_dynamics": cal_dyn,
    }
    RESULT_PATH.write_text(json.dumps(full, indent=2, ensure_ascii=False), encoding="utf-8")
    print(f"Done in {time.time() - t0:.1f}s -> {RESULT_PATH}")


if __name__ == "__main__":
    main()
