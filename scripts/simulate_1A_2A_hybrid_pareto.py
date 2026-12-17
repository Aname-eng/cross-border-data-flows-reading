"""Full 4-fix simulation combining:
  1. Repair 1A: Bounded effective data service g(Phi) with fixed exogenous scale
     (Phi_ref = 0.20, g_bar = 1.0, kappa = 1.5).
  2. Repair 2A: Standard Gali-Monacelli nesting (outer m=5, share=0.5, inner rho=21,
     unified markup 1.05, ban scale factor chi^(1/(omega-1))).
  3. Repair 3: Two hybrid closures:
     - Hybrid A: Goods tariff rebate + Importer compliance labor
     - Hybrid B: Goods tariff rebate + Exporter security-audit compliance labor
  4. Repair 4: Balanced-trade steady state (B=0) + endogenous Pareto weight
     theta_F / theta_H in stochastic dynamics.
  5. Privacy-protection extension: b(d_D) = b_0 * exp(-s * (d_D - 1)) to test
     whether Hybrid A/B + bond/trade balance + privacy reduction reproduces
     CCWZ Figure 5 endogenous data barriers.

Outputs:
  - research/sim_1A_2A_hybrid_pareto_results.json
  - deliverables/sim_1A_figs/*.png
"""
from __future__ import annotations

import json
import math
import sys
from pathlib import Path
from typing import Any

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np
from scipy.optimize import least_squares, minimize

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))

from simulate_ch15_repairs import (
    BASE_PARAMS,
    consumption_equivalent,
    extract_irf_dict,
    setup_chinese_font,
    solve_klein_qz,
)

RESULT_PATH = ROOT / "research" / "sim_1A_2A_hybrid_pareto_results.json"
FIG_DIR = ROOT / "deliverables" / "sim_1A_figs"
FIG_DIR.mkdir(parents=True, exist_ok=True)

PHI_REF = 0.20
G_BAR = 1.0
KAPPA_G = 1.8


def g_and_eps(Phi: float, xi: float) -> tuple[float, float]:
    """Bounded effective data service g(Phi) and state-dependent elasticity eps_g(Phi)."""
    if xi <= 1e-12:
        return G_BAR, 0.0
    ratio = Phi / PHI_REF
    expo = max(min((xi / KAPPA_G) * (1.0 - ratio ** (-KAPPA_G)), 50.0), -50.0)
    return G_BAR * math.exp(expo), xi * (ratio ** (-KAPPA_G))


def check_1A_global_opt(
    eps_loc: float,
    F_share: float,
    e: float,
    alpha: float,
    beta: float,
    delta_Phi: float,
) -> tuple[bool, float, float, bool, bool]:
    """Check local concavity, coasting PV vs SS PV, and global max of h(Phi)."""
    v_ss = F_share / (1.0 - beta)
    if eps_loc <= 1e-12:
        return True, v_ss, v_ss, True, True
    theta_loc = alpha * eps_loc * (e - 1.0)
    locally_concave = bool(KAPPA_G > theta_loc - 1.0)
    t_idx = np.arange(3000, dtype=float)
    phi_ratio = (1.0 - delta_Phi) ** t_idx
    exps = np.maximum((eps_loc / KAPPA_G) * (1.0 - phi_ratio ** (-KAPPA_G)), -700.0)
    g_vals = np.exp(exps)
    v_coast = float(np.sum((beta ** t_idx) * (1.0 / e) * (g_vals ** (alpha * (e - 1.0)))))

    x_grid = np.geomspace(1e-4, 20.0, 2000)
    g_grid = np.exp(np.maximum((eps_loc / KAPPA_G) * (1.0 - x_grid ** (-KAPPA_G)), -700.0))
    u_cost_norm = alpha * eps_loc * ((e - 1.0) / e)
    h_grid = (1.0 / e) * (g_grid ** (alpha * (e - 1.0))) - u_cost_norm * x_grid
    h_at_1 = (1.0 / e) - u_cost_norm
    is_global_max = bool(np.max(h_grid) <= h_at_1 + 1e-8)
    return locally_concave, v_ss, v_coast, bool(v_ss >= v_coast - 1e-10), is_global_max


def solve_1A_closed(
    xi: float,
    delta_Phi: float | None = None,
    p: dict[str, float] = BASE_PARAMS,
) -> dict[str, Any]:
    """Closed-economy steady state under Repair 1A."""
    beta, sigma, eta, Omega = p["beta"], p["sigma"], p["eta"], p["Omega"]
    alpha, delta_K = p["alpha"], p["delta_K"]
    dPhi = p["delta_Phi"] if delta_Phi is None else delta_Phi
    rho, gamma, A, Pi, pi_s, B = p["rho"], p["gamma"], p["A"], p["Pi"], p["pi_s"], p["B"]
    r = 1.0 / beta - 1.0 + delta_K
    u_Phi = 1.0 / beta - 1.0 + dPhi
    z = (rho - 1.0) / rho

    if xi <= 1e-12:
        a_K = alpha * z / r
        c = 1.0 - delta_K * a_K
        a_N = z * (1.0 - alpha) / (Omega * (c ** sigma))
        E = 1.0 - alpha - (1.0 - sigma) * (1.0 - alpha) / (1.0 + eta)
        A_cal = A * (G_BAR ** alpha) * (a_K ** alpha) * (a_N ** ((1.0 - alpha) / (1.0 + eta)))
        Y = A_cal ** (1.0 / E)
        C, K, I = c * Y, a_K * Y, delta_K * a_K * Y
        N = (a_N ** (1.0 / (1.0 + eta))) * (Y ** ((1.0 - sigma) / (1.0 + eta)))
        n, l, D, phi, Phi, q, PD = N, 0.0, 0.0, 0.0, 1.0, 0.0, 0.0
        w = Omega * (C ** sigma) * (N ** eta)
        F = (1.0 - z) * Y
        gH, epsH = G_BAR, 0.0
        max_res = max(abs(Y - C - I), abs(Y - A * ((gH * K) ** alpha) * (n ** (1.0 - alpha))))
    else:
        def eval_c(u: np.ndarray) -> tuple[np.ndarray, dict[str, Any]]:
            Y, C, N, D, q = [math.exp(v) for v in u]
            K = alpha * z * Y / r
            w = Omega * (C ** sigma) * (N ** eta)
            n = (1.0 - alpha) * z * Y / w
            PD = 2.0 * Pi * pi_s * D * (C ** sigma)
            l = ((B * (1.0 - gamma) * q / w) ** (1.0 / gamma)) * D
            phi = B * (D ** gamma) * (l ** (1.0 - gamma))
            Phi = phi / dPhi
            gH, epsH = g_and_eps(Phi, xi)
            eqs = np.array([
                math.log(Y) - math.log(C + delta_K * K),
                math.log(N) - math.log(n + l),
                math.log(Y) - math.log(A * ((gH * K) ** alpha) * (n ** (1.0 - alpha))),
                math.log(PD * D) - math.log(gamma * q * phi),
                math.log(u_Phi * q * Phi) - math.log(alpha * epsH * z * Y),
            ])
            F = (1.0 - z) * Y - q * phi
            return eqs, dict(Y=Y, C=C, K=K, I=delta_K * K, N=N, n=n, l=l, D=D, phi=phi, Phi=Phi, q=q, PD=PD, w=w, F=F, gH=gH, epsH=epsH)

        x0 = np.array([math.log(2.5), math.log(2.0), math.log(0.6), math.log(0.08), math.log(5.0)])
        sol = least_squares(lambda v: eval_c(v)[0], x0, bounds=(-25.0, 25.0), ftol=1e-13, xtol=1e-13, gtol=1e-13, max_nfev=4000)
        res_v, st = eval_c(sol.x)
        max_res = float(np.max(np.abs(res_v)))
        assert max_res < 1e-9, f"Closed 1A failed at xi={xi}: res={max_res}"
        Y, C, K, I, N, n, l, D, phi, Phi, q, PD, w, F, gH, epsH = (
            st["Y"], st["C"], st["K"], st["I"], st["N"], st["n"], st["l"],
            st["D"], st["phi"], st["Phi"], st["q"], st["PD"], st["w"], st["F"], st["gH"], st["epsH"]
        )

    loc_conc, v_ss, v_coast, beats_coast, glob_max = check_1A_global_opt(epsH, F / Y, rho, alpha, beta, dPhi)
    u = (C ** (1.0 - sigma)) / (1.0 - sigma) - Omega * (N ** (1.0 + eta)) / (1.0 + eta) - Pi * pi_s * (D ** 2)
    return {
        "xi": xi, "Y": Y, "C": C, "K": K, "I": I, "N": N, "n": n, "l": l,
        "D": D, "phi": phi, "Phi": Phi, "q": q, "PD": PD, "w": w, "r": r, "MC": z,
        "F": F, "F_over_Y": F / Y, "gH": gH, "epsH": epsH,
        "theta_loc": alpha * epsH * (rho - 1.0),
        "locally_concave": loc_conc, "v_ss": v_ss, "v_coast": v_coast,
        "firm_ss_beats_coast": beats_coast, "is_global_max": glob_max,
        "u": u, "U": u / (1.0 - beta), "max_res": max_res,
    }


def solve_1A_open(
    xi_H: float,
    xi_F: float = 1.0,
    regime: str = "open",          # 'goods' | 'F_imp' | 'H_imp' | 'open'
    comp_side: str = "importer",   # 'importer' | 'exporter'
    d_P: float = 1.0,
    d_Ps: float = 1.0,
    d_D: float = 1.0,
    d_Ds: float = 1.0,
    s_priv: float = 0.0,
    omega: float | None = None,
    delta_Phi: float | None = None,
    x0: np.ndarray | None = None,
    p: dict[str, float] = BASE_PARAMS,
) -> dict[str, Any]:
    """Solve 2-country steady state under 1A + 2A + Hybrid A/B + Balanced Trade."""
    beta, sigma, eta, Omega = p["beta"], p["sigma"], p["eta"], p["Omega"]
    alpha, delta_K = p["alpha"], p["delta_K"]
    dPhi = p["delta_Phi"] if delta_Phi is None else delta_Phi
    rho, m, gamma, B, A = p["rho"], p["m"], p["gamma"], p["B"], p["A"]
    Pi, b0, pi_s, f_s, chi = p["Pi"], p["b"], p["pi_s"], p["f_s"], p["chi"]
    om = p["omega"] if omega is None else omega

    r = 1.0 / beta - 1.0 + delta_K
    u_Phi = 1.0 / beta - 1.0 + dPhi
    b_H = b0 * math.exp(-s_priv * (d_D - 1.0))
    b_F = b0 * math.exp(-s_priv * (d_Ds - 1.0))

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
    ban_scale = (chi ** (1.0 / (om - 1.0))) if abs(om - 1.0) > 1e-8 else 1.0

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
        P_idx_H = ((P_H ** (1.0 - m)) + ((d_P * P_F) ** (1.0 - m))) ** (1.0 / (1.0 - m))
        P_idx_F = ((P_Fs ** (1.0 - m)) + ((d_Ps * P_Hs) ** (1.0 - m))) ** (1.0 / (1.0 - m))
        Y_H = (P_H ** (-m)) * Y
        Y_F = ((d_P * P_F) ** (-m)) * Y
        Y_Fs = ((P_Fs / Ps) ** (-m)) * Ys
        Y_Hs = ((d_Ps * P_Hs / Ps) ** (-m)) * Ys
        T_H = Y_H + Y_Hs
        T_F = Y_Fs + Y_F

        K = alpha * MC * T_H / r
        Ks = alpha * MCs * T_F / rs
        n = (1.0 - alpha) * MC * T_H / w
        ns = (1.0 - alpha) * MCs * T_F / ws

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

        gH, epsH = g_and_eps(Phi, xi_H)
        gF, epsF = g_and_eps(Phis, xi_F)

        if comp_side == "importer":
            l_comp_H = ((d_Ds * f_s - 1.0) * pF * phiF / w) if active_pF else 0.0
            l_comp_F = ((d_D * f_s - 1.0) * pHs * phiHs / ws) if active_pHs else 0.0
            exp_H = P_Hs * Y_Hs + (pHs * phiHs if active_pHs else 0.0)
            imp_H = P_F * Y_F + (pF * phiF if active_pF else 0.0)
        elif comp_side == "exporter":
            l_comp_H = ((d_D * f_s - 1.0) * pHs * phiHs / w) if active_pHs else 0.0
            l_comp_F = ((d_Ds * f_s - 1.0) * pF * phiF / ws) if active_pF else 0.0
            exp_H = P_Hs * Y_Hs + (d_D * f_s * pHs * phiHs if active_pHs else 0.0)
            imp_H = P_F * Y_F + (d_Ds * f_s * pF * phiF if active_pF else 0.0)
        else:
            raise ValueError(f"Unknown comp_side={comp_side}")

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
            eqs.append(math.log(phiHs / phiFs) - math.log(((1.0 - chi) / chi) * ((d_D * f_s * pHs / pFs) ** (-om))))
        if active_pF:
            eqs.append(math.log(phiF / phiH) - math.log(((1.0 - chi) / chi) * ((d_Ds * f_s * pF / pH) ** (-om))))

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
            "phiH": phiH, "phiHs": phiHs, "phiFs": phiFs, "phiF": phiF,
            "phi_tot": phi_tot, "phis_tot": phis_tot, "Phi": Phi, "Phis": Phis,
            "qH": qH, "qF": qF, "pH": pH, "pHs": pHs, "pFs": pFs, "pF": pF,
            "gH": gH, "epsH": epsH, "gF": gF, "epsF": epsF,
            "F_H": F_H, "F_F": F_F, "Rev_H": Rev_H, "F_over_Rev_H": F_H / Rev_H,
            "leakage": 0.0, "hh_gap_H": hh_gap_H, "hh_gap_F": hh_gap_F,
            "theta_Pareto": theta_Pareto, "I_H": I_H, "I_F": I_F,
            "b_H": b_H, "b_F": b_F,
            "u_H": u_H, "u_F": u_F, "U_H": u_H / (1.0 - beta), "U_F": u_F / (1.0 - beta),
        }
        return np.array(eqs, dtype=float), state

    if x0 is None or len(x0) != len(names):
        guess_map = {
            "C": math.log(2.0), "Ps": 0.0, "N": math.log(0.6), "Ns": math.log(0.6),
            "Y": math.log(3.0), "Ys": math.log(3.0), "MC": math.log(0.95), "MCs": math.log(0.95),
            "Cs": math.log(2.0), "D": math.log(0.08), "pH": math.log(5.0),
            "Ds": math.log(0.08), "pFs": math.log(5.0), "pHs": math.log(5.0), "pF": math.log(5.0),
        }
        x0 = np.array([guess_map[nm] for nm in names], dtype=float)

    sol = least_squares(lambda v: eval_sys(v)[0], x0, bounds=(-25.0, 25.0), ftol=1e-13, xtol=1e-13, gtol=1e-13, max_nfev=6000)
    res_vec, state = eval_sys(sol.x)
    max_res = float(np.max(np.abs(res_vec)))
    assert max_res < 1e-8, f"1A Open failed: xi_H={xi_H}, xi_F={xi_F}, regime={regime}, comp={comp_side}, res={max_res}"
    assert abs(state["hh_gap_H"]) < 1e-10 and abs(state["hh_gap_F"]) < 1e-10, f"Budget gap: {state['hh_gap_H']}, {state['hh_gap_F']}"
    loc_conc, v_ss, v_coast, beats_coast, glob_max = check_1A_global_opt(
        state["epsH"], state["F_over_Rev_H"], rho, alpha, beta, dPhi
    )
    state["locally_concave"] = loc_conc
    state["v_ss"] = v_ss
    state["v_coast"] = v_coast
    state["firm_ss_beats_coast"] = beats_coast
    state["is_global_max"] = glob_max
    state["max_res"] = max_res
    state["x_sol"] = sol.x
    return state


def feasible_interval(xis: np.ndarray, dUH: np.ndarray, dUF: np.ndarray) -> list[float] | None:
    ok = (dUH > 0.0) & (dUF > 0.0)
    if not np.any(ok):
        return None
    idx = np.where(ok)[0]
    lo = float(xis[idx[0]])
    hi = float(xis[idx[-1]])
    if idx[0] > 0:
        i0, i1 = idx[0] - 1, idx[0]
        cand = []
        for arr in (dUH, dUF):
            if arr[i0] <= 0.0 < arr[i1]:
                cand.append(float(xis[i0] - arr[i0] * (xis[i1] - xis[i0]) / (arr[i1] - arr[i0])))
        if cand:
            lo = max(cand)
    if idx[-1] < len(xis) - 1:
        i0, i1 = idx[-1], idx[-1] + 1
        cand = []
        for arr in (dUH, dUF):
            if arr[i0] > 0.0 >= arr[i1]:
                cand.append(float(xis[i0] - arr[i0] * (xis[i1] - xis[i0]) / (arr[i1] - arr[i0])))
        if cand:
            hi = min(cand)
    return [round(lo, 4), round(hi, 4)]


# ===========================================================================
# Module 1: Closed & Asymmetric Open Steady States
# ===========================================================================
def run_module1() -> dict[str, Any]:
    rep_xis = [0.0, 0.1, 0.5, 1.0, 1.5, 1.75]
    closed_rep = []
    open_rep = []
    for xh in rep_xis:
        sc = solve_1A_closed(xh)
        assert sc["is_global_max"] and sc["firm_ss_beats_coast"] and sc["F_over_Y"] > 0.0
        closed_rep.append({k: sc[k] for k in ("xi", "Y", "C", "Phi", "epsH", "theta_loc", "F_over_Y", "v_ss", "v_coast", "is_global_max", "u", "U")})
        so = solve_1A_open(xh, 1.0, "open", "importer")
        assert so["is_global_max"] and so["firm_ss_beats_coast"] and so["F_over_Rev_H"] > 0.0
        open_rep.append({
            "xi_H": xh, "C": so["C"], "Cs": so["Cs"], "Ps": so["Ps"],
            "Phi": so["Phi"], "epsH": so["epsH"], "theta_loc": alpha_theta(so["epsH"]),
            "F_over_Rev_H": so["F_over_Rev_H"], "v_ss": so["v_ss"], "v_coast": so["v_coast"],
            "is_global_max": so["is_global_max"], "theta_Pareto": so["theta_Pareto"],
        })

    xis = np.round(np.linspace(0.0, 1.75, 36), 4)
    closed_U = np.array([solve_1A_closed(float(x))["U"] for x in xis])
    closed_rows = [solve_1A_closed(float(x)) for x in xis]
    goods_rows = [solve_1A_open(float(x), 1.0, "goods", "importer") for x in xis]
    goods_UH = np.array([r["U_H"] for r in goods_rows])
    goods_UF = np.array([r["U_F"] for r in goods_rows])
    F_ref_closed_U = solve_1A_closed(1.0)["U"]

    reg_specs = [
        ("goods_only", "goods", 1.0),
        ("unilateral_F_imp", "F_imp", 1.0),
        ("unilateral_H_imp", "H_imp", 1.0),
        ("open_dDs_1.0", "open", 1.0),
        ("open_dDs_1.5", "open", 1.5),
        ("open_dDs_2.0", "open", 2.0),
    ]

    table2_by_side: dict[str, Any] = {}
    curves_by_side: dict[str, Any] = {}
    for side in ("importer", "exporter"):
        t2_side: dict[str, Any] = {}
        c_side: dict[str, Any] = {"xis": xis.tolist()}
        for rname, reg, dDs_val in reg_specs:
            rows = []
            x_prev = None
            for x in xis:
                st = solve_1A_open(float(x), 1.0, reg, side, d_Ds=dDs_val, x0=x_prev)
                assert st["is_global_max"] and st["F_over_Rev_H"] > 0.0 and st["firm_ss_beats_coast"]
                x_prev = st["x_sol"]
                rows.append(st)
            uH = np.array([r["U_H"] for r in rows])
            uF = np.array([r["U_F"] for r in rows])
            t2_side[rname] = {
                "F_trade": feasible_interval(xis, uH - closed_U, uF - F_ref_closed_U),
                "F_data": feasible_interval(xis, uH - goods_UH, uF - goods_UF) if reg != "goods" else None,
            }
            if rname in ("goods_only", "open_dDs_1.0", "open_dDs_1.5", "open_dDs_2.0"):
                c_side[rname] = {
                    "ce_H_vs_closed_pct": [100.0 * consumption_equivalent(closed_rows[i]["C"], closed_rows[i]["N"], closed_rows[i]["D"], 0.0, rows[i]["u_H"]) for i in range(len(xis))],
                    "ce_F_vs_closed_pct": [100.0 * consumption_equivalent(closed_rows[20]["C"], closed_rows[20]["N"], closed_rows[20]["D"], 0.0, rows[i]["u_F"]) for i in range(len(xis))],  # xi=1.0 is index 20
                    "ce_H_vs_goods_pct": [100.0 * consumption_equivalent(goods_rows[i]["C"], goods_rows[i]["N"], goods_rows[i]["D"], 0.0, rows[i]["u_H"]) for i in range(len(xis))],
                    "ce_F_vs_goods_pct": [100.0 * consumption_equivalent(goods_rows[i]["Cs"], goods_rows[i]["Ns"], goods_rows[i]["Ds"], 0.0, rows[i]["u_F"]) for i in range(len(xis))],
                    "theta_Pareto": [r["theta_Pareto"] for r in rows],
                    "Ps": [r["Ps"] for r in rows],
                    "epsH": [r["epsH"] for r in rows],
                    "F_over_Rev_H_pct": [100.0 * r["F_over_Rev_H"] for r in rows],
                    "l_comp_H_pct": [100.0 * r["l_comp_H"] / r["N"] for r in rows],
                    "l_comp_F_pct": [100.0 * r["l_comp_F"] / r["Ns"] for r in rows],
                }
        table2_by_side[side] = t2_side
        curves_by_side[side] = c_side

    # Direct A vs B snapshot at open_dDs=1.5 for xi_H in (0.5, 1.0, 1.5)
    ab_snapshots = {}
    for xh in (0.5, 1.0, 1.5):
        i_x = int(round(xh / 0.05))
        sc_h = closed_rows[i_x]
        sc_f = closed_rows[20]
        sa = solve_1A_open(xh, 1.0, "open", "importer", d_Ds=1.5)
        sb = solve_1A_open(xh, 1.0, "open", "exporter", d_Ds=1.5)
        ab_snapshots[f"xi={xh:.1f}"] = {
            "A": {
                "ce_H_pct": 100.0 * consumption_equivalent(sc_h["C"], sc_h["N"], sc_h["D"], 0.0, sa["u_H"]),
                "ce_F_pct": 100.0 * consumption_equivalent(sc_f["C"], sc_f["N"], sc_f["D"], 0.0, sa["u_F"]),
                "Ps": sa["Ps"], "theta_Pareto": sa["theta_Pareto"],
                "l_comp_H_pct": 100.0 * sa["l_comp_H"] / sa["N"],
                "l_comp_F_pct": 100.0 * sa["l_comp_F"] / sa["Ns"],
            },
            "B": {
                "ce_H_pct": 100.0 * consumption_equivalent(sc_h["C"], sc_h["N"], sc_h["D"], 0.0, sb["u_H"]),
                "ce_F_pct": 100.0 * consumption_equivalent(sc_f["C"], sc_f["N"], sc_f["D"], 0.0, sb["u_F"]),
                "Ps": sb["Ps"], "theta_Pareto": sb["theta_Pareto"],
                "l_comp_H_pct": 100.0 * sb["l_comp_H"] / sb["N"],
                "l_comp_F_pct": 100.0 * sb["l_comp_F"] / sb["Ns"],
            },
        }
    return {
        "closed_rep": closed_rep,
        "open_rep": open_rep,
        "table2_by_side": table2_by_side,
        "curves_by_side": curves_by_side,
        "ab_snapshots_dDs_15": ab_snapshots,
    }


def alpha_theta(epsH: float) -> float:
    return BASE_PARAMS["alpha"] * epsH * (BASE_PARAMS["rho"] - 1.0)


# ===========================================================================
# Module 2 & Module 3: Policy Game (s=0 & Privacy Protection s >= 0)
# ===========================================================================
def solve_game_for_s(comp_side: str, s_priv: float, compute_surface: bool = False) -> dict[str, Any]:
    free_ss = solve_1A_open(1.0, 1.0, "open", comp_side, d_P=1.0, d_Ps=1.0, d_D=1.0, d_Ds=1.0, s_priv=s_priv)
    x_base = free_ss["x_sol"]

    def best_resp(dPs: float, dDs: float, init_pair: tuple[float, float] = (1.26, 1.15)) -> tuple[float, float]:
        # Coarse grid + L-BFGS-B to avoid local flats
        gP = [1.0, 1.25, 1.5]
        gD = [1.0, 1.25, 1.6, 2.0]
        best_u = -1e18
        best_z = init_pair
        xw = x_base
        for gp in gP:
            for gd in gD:
                st = solve_1A_open(1.0, 1.0, "open", comp_side, d_P=gp, d_Ps=dPs, d_D=gd, d_Ds=dDs, s_priv=s_priv, x0=xw)
                xw = st["x_sol"]
                if st["U_H"] > best_u:
                    best_u = st["U_H"]
                    best_z = (gp, gd)
        opt = minimize(
            lambda z: -solve_1A_open(1.0, 1.0, "open", comp_side, d_P=float(z[0]), d_Ps=dPs, d_D=float(z[1]), d_Ds=dDs, s_priv=s_priv, x0=x_base)["U_H"],
            x0=np.array(best_z, dtype=float),
            method="L-BFGS-B",
            bounds=[(1.0, 4.0), (1.0, 4.0)],
            options={"ftol": 1e-11, "eps": 1e-4},
        )
        return float(opt.x[0]), float(opt.x[1])

    dP_ne, dD_ne = best_resp(1.0, 1.0)
    converged = False
    for _ in range(20):
        ndP, ndD = best_resp(dP_ne, dD_ne, (dP_ne, dD_ne))
        if abs(ndP - dP_ne) < 1e-4 and abs(ndD - dD_ne) < 1e-4:
            dP_ne, dD_ne = ndP, ndD
            converged = True
            break
        dP_ne, dD_ne = ndP, ndD
    assert converged and dP_ne < 3.99 and dD_ne < 3.99, f"NE failed for {comp_side}, s={s_priv}: {dP_ne}, {dD_ne}"
    ne_ss = solve_1A_open(1.0, 1.0, "open", comp_side, d_P=dP_ne, d_Ps=dP_ne, d_D=dD_ne, d_Ds=dD_ne, s_priv=s_priv, x0=x_base)
    ce_ne = 100.0 * consumption_equivalent(free_ss["C"], free_ss["N"], free_ss["D"], free_ss["I_H"], ne_ss["u_H"])

    out: dict[str, Any] = {
        "comp_side": comp_side,
        "s_priv": s_priv,
        "d_P_ne": dP_ne,
        "d_D_ne": dD_ne,
        "ce_vs_free_pct": ce_ne,
        "l_comp_share_pct": 100.0 * ne_ss["l_comp_H"] / ne_ss["N"],
        "b_ne": ne_ss["b_H"],
        "D_ne": ne_ss["D"],
        "C_ne": ne_ss["C"],
        "N_ne": ne_ss["N"],
        "max_hh_gap": max(abs(ne_ss["hh_gap_H"]), abs(ne_ss["hh_gap_F"])),
    }

    if compute_surface:
        grid_opp = np.array([1.0, 1.5, 2.0, 2.5, 3.0])
        br_dP = np.zeros((len(grid_opp), len(grid_opp)))
        br_dD = np.zeros((len(grid_opp), len(grid_opp)))
        max_hh = 0.0
        for j, dPs_v in enumerate(grid_opp):
            for i, dDs_v in enumerate(grid_opp):
                bp, bd = best_resp(float(dPs_v), float(dDs_v))
                br_dP[j, i] = bp
                br_dD[j, i] = bd
                st = solve_1A_open(1.0, 1.0, "open", comp_side, d_P=bp, d_Ps=float(dPs_v), d_D=bd, d_Ds=float(dDs_v), s_priv=s_priv, x0=x_base)
                max_hh = max(max_hh, abs(st["hh_gap_H"]), abs(st["hh_gap_F"]))
        out["grid_opp"] = grid_opp.tolist()
        out["br_dP"] = br_dP.tolist()
        out["br_dD"] = br_dD.tolist()
        out["max_hh_gap_on_grid"] = max_hh
    return out


def run_module2_and_3() -> tuple[dict[str, Any], dict[str, Any]]:
    # Module 2: Baseline s_priv = 0.0
    m2_surfaces = {
        "Hybrid_A_s0": solve_game_for_s("importer", 0.0, compute_surface=True),
        "Hybrid_B_s0": solve_game_for_s("exporter", 0.0, compute_surface=True),
    }
    scenarios = {}
    for side in ("importer", "exporter"):
        free = solve_1A_open(1.0, 1.0, "open", side, 1.0, 1.0, 1.0, 1.0, 0.0)
        sc_rows = {}
        for sname, (dp, dps, dd, dds) in [
            ("free_trade", (1.0, 1.0, 1.0, 1.0)),
            ("uni_goods_1.5", (1.5, 1.0, 1.0, 1.0)),
            ("uni_data_1.5", (1.0, 1.0, 1.5, 1.0)),
            ("sym_data_1.5", (1.0, 1.0, 1.5, 1.5)),
        ]:
            st = solve_1A_open(1.0, 1.0, "open", side, dp, dps, dd, dds, 0.0, x0=free["x_sol"])
            sc_rows[sname] = {
                "ce_H_pct": 100.0 * consumption_equivalent(free["C"], free["N"], free["D"], 1.0, st["u_H"]),
                "ce_F_pct": 100.0 * consumption_equivalent(free["Cs"], free["Ns"], free["Ds"], 1.0, st["u_F"]),
                "l_comp_H_pct": 100.0 * st["l_comp_H"] / st["N"],
                "l_comp_F_pct": 100.0 * st["l_comp_F"] / st["Ns"],
                "Ps": st["Ps"],
                "theta_Pareto": st["theta_Pareto"],
            }
        scenarios[side] = sc_rows
    m2 = {"surfaces": m2_surfaces, "scenarios": scenarios}

    # Module 3: Privacy threshold search + scan + s_rep surface + d_P=1 ablation
    s_crits = {}
    for side in ("importer", "exporter"):
        lo, hi = 0.5, 10.0
        for _ in range(20):
            mid = 0.5 * (lo + hi)
            g = solve_game_for_s(side, mid, compute_surface=False)
            if g["d_D_ne"] > 1.001:
                hi = mid
            else:
                lo = mid
        s_crits[side] = round(0.5 * (lo + hi), 4)

    s_rep = 4.5 if max(s_crits.values()) < 3.8 else float(math.ceil(max(s_crits.values()) + 1.5))
    s_grid = [0.0, 1.0, 2.0, 3.0, 4.0, 5.0, 6.0, 7.0, 8.0]
    if s_rep not in s_grid:
        s_grid = sorted(set(s_grid + [s_rep]))
    scan = {side: [solve_game_for_s(side, s_val, compute_surface=False) for s_val in s_grid] for side in ("importer", "exporter")}

    m3_surfaces = {
        "Hybrid_A_s_rep": solve_game_for_s("importer", s_rep, compute_surface=True),
        "Hybrid_B_s_rep": solve_game_for_s("exporter", s_rep, compute_surface=True),
    }

    # Pure ablation at s_rep under Hybrid A: fixing goods tariff d_P=d_Ps=1 vs endogenous d_P
    free_arep = solve_1A_open(1.0, 1.0, "open", "importer", 1.0, 1.0, 1.0, 1.0, s_priv=s_rep)
    def br_dD_only(dDs: float) -> float:
        opt = minimize(
            lambda z: -solve_1A_open(1.0, 1.0, "open", "importer", 1.0, 1.0, float(z[0]), dDs, s_priv=s_rep, x0=free_arep["x_sol"])["U_H"],
            x0=np.array([1.4]),
            method="L-BFGS-B",
            bounds=[(1.0, 4.0)],
            options={"ftol": 1e-11, "eps": 1e-4},
        )
        return float(opt.x[0])

    dD_only = 1.4
    for _ in range(15):
        nd = br_dD_only(dD_only)
        if abs(nd - dD_only) < 1e-4:
            dD_only = nd
            break
        dD_only = nd
    st_only = solve_1A_open(1.0, 1.0, "open", "importer", 1.0, 1.0, dD_only, dD_only, s_priv=s_rep, x0=free_arep["x_sol"])
    ablation_s_rep = {
        "fixed_dP_1": {
            "d_P": 1.0,
            "d_D": dD_only,
            "ce_vs_free_pct": 100.0 * consumption_equivalent(free_arep["C"], free_arep["N"], free_arep["D"], 1.0, st_only["u_H"]),
            "l_comp_share_pct": 100.0 * st_only["l_comp_H"] / st_only["N"],
            "b_ne": st_only["b_H"],
        },
        "endogenous_dP": m3_surfaces["Hybrid_A_s_rep"],
    }

    m3 = {
        "s_crits": s_crits,
        "s_rep": s_rep,
        "s_grid": s_grid,
        "scan": scan,
        "surfaces_s_rep": m3_surfaces,
        "ablation_s_rep": ablation_s_rep,
    }
    return m2, m3


# ===========================================================================
# Module 4: Dynamic Linearization + Klein QZ with Endogenous Pareto Weight
# ===========================================================================
def linearize_and_solve_1A_closed(p: dict[str, float] = BASE_PARAMS) -> dict[str, Any]:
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


def linearize_and_solve_1A_open(
    xi_H: float = 1.0,
    xi_F: float = 1.0,
    regime: str = "open",
    comp_side: str = "importer",
    d_D: float = 1.0,
    d_Ds: float = 1.0,
    p: dict[str, float] = BASE_PARAMS,
) -> dict[str, Any]:
    ss = solve_1A_open(xi_H, xi_F, regime, comp_side, d_P=1.0, d_Ps=1.0, d_D=d_D, d_Ds=d_Ds, s_priv=0.0, p=p)
    beta, sigma, eta, Omega = p["beta"], p["sigma"], p["eta"], p["Omega"]
    alpha, delta_K, dPhi = p["alpha"], p["delta_K"], p["delta_Phi"]
    rho, m, gamma, B, A = p["rho"], p["m"], p["gamma"], p["B"], p["A"]
    Pi, b0, pi_s, f_s, chi, om = p["Pi"], p["b"], p["pi_s"], p["f_s"], p["chi"], p["omega"]
    mu = rho / (rho - 1.0)
    I_H, I_F = ss["I_H"], ss["I_F"]
    vartheta = ss["theta_Pareto"]
    ban_scale = (chi ** (1.0 / (om - 1.0))) if (regime == "goods" and abs(om - 1.0) > 1e-8) else 1.0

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

        M_n = beta * ((C_n / C_c) ** (-sigma))
        Ms_n = beta * ((Cs_n / Cs_c) ** (-sigma)) * (Ps_c / Ps_n)

        gH_c, _ = g_and_eps(Phi_c, xi_H)
        gF_c, _ = g_and_eps(Phis_c, xi_F)
        _, epsH_n = g_and_eps(Phi_n, xi_H)
        _, epsF_n = g_and_eps(Phis_n, xi_F)

        P_H_c = P_Hs_c = mu * MC_c
        P_Fs_c = P_F_c = mu * MCs_c
        Y_H_c = (P_H_c ** (-m)) * Y_c
        Y_F_c = (P_F_c ** (-m)) * Y_c
        Y_Fs_c = ((P_Fs_c / Ps_c) ** (-m)) * Ys_c
        Y_Hs_c = ((P_Hs_c / Ps_c) ** (-m)) * Ys_c

        if regime == "open":
            lHs_c, lF_c = J_c[j_idx["lHs"]], J_c[j_idx["lF"]]
            phiHs_c, phiF_c = J_c[j_idx["phiHs"]], J_c[j_idx["phiF"]]
            pHs_c, pF_c = J_c[j_idx["pHs"]], J_c[j_idx["pF"]]
            if comp_side == "importer":
                l_comp_H_c = (d_Ds * f_c - 1.0) * pF_c * phiF_c / w_c
                l_comp_F_c = (d_D * f_s - 1.0) * pHs_c * phiHs_c / ws_c
            else:
                l_comp_H_c = (d_D * f_s - 1.0) * pHs_c * phiHs_c / w_c
                l_comp_F_c = (d_Ds * f_c - 1.0) * pF_c * phiF_c / ws_c
        else:
            lHs_c = lF_c = phiHs_c = phiF_c = pHs_c = pF_c = 0.0
            l_comp_H_c = l_comp_F_c = 0.0

        eqs = [
            K_n - (1.0 - delta_K) * K_c - I_c,
            Ks_n - (1.0 - delta_K) * Ks_c - Is_c,
            Phi_n - (1.0 - dPhi) * Phi_c - phi_tot_c,
            Phis_n - (1.0 - dPhi) * Phis_c - phis_tot_c,
            1.0 - M_n * (r_n + 1.0 - delta_K),
            Ps_c - Ms_n * (rs_n + (1.0 - delta_K) * Ps_n),
            qH_c - M_n * (alpha * epsH_n * MC_n * T_H_n / Phi_n + (1.0 - dPhi) * qH_n),
            qF_c - Ms_n * (alpha * epsF_n * MCs_n * T_F_n / Phis_n + (1.0 - dPhi) * qF_n),
            (P_H_c ** (1.0 - m)) + (P_F_c ** (1.0 - m)) - 1.0,
            (P_Fs_c ** (1.0 - m)) + (P_Hs_c ** (1.0 - m)) - (Ps_c ** (1.0 - m)),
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
            PD_c - 2.0 * Pi * (1.0 + b0 * I_H) * pi_c * D_c * (C_c ** sigma),
            PDs_c - 2.0 * Pi * (1.0 + b0 * I_F) * pi_s * Ps_c * Ds_c * (Cs_c ** sigma),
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
                phi_tot_c - ((chi ** (1.0 / om)) * (phiH_c ** ((om - 1.0) / om)) + ((1.0 - chi) ** (1.0 / om)) * (phiF_c ** ((om - 1.0) / om))) ** (om / (om - 1.0)),
                phis_tot_c - ((chi ** (1.0 / om)) * (phiFs_c ** ((om - 1.0) / om)) + ((1.0 - chi) ** (1.0 / om)) * (phiHs_c ** ((om - 1.0) / om))) ** (om / (om - 1.0)),
                phiH_c - chi * ((pH_c / qH_c) ** (-om)) * phi_tot_c,
                phiF_c - (1.0 - chi) * ((d_Ds * f_c * pF_c / qH_c) ** (-om)) * phi_tot_c,
                phiFs_c - chi * ((pFs_c / qF_c) ** (-om)) * phis_tot_c,
                phiHs_c - (1.0 - chi) * ((d_D * f_s * pHs_c / qF_c) ** (-om)) * phis_tot_c,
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
    ss_dyn_res = float(np.max(np.abs(dyn_eqs(np.zeros(n_s), np.zeros(n_j), np.zeros(n_s), np.zeros(n_j), np.zeros(n_z)))))
    assert ss_dyn_res < 1e-9, f"1A Open dynamic SS residual {ss_dyn_res}"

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


def run_module4() -> dict[str, Any]:
    specs = {
        "closed_1A": linearize_and_solve_1A_closed(),
        "goods_1A": linearize_and_solve_1A_open(1.0, 1.0, "goods", "importer", 1.0, 1.0),
        "open_free_A": linearize_and_solve_1A_open(1.0, 1.0, "open", "importer", 1.0, 1.0),
        "open_free_B": linearize_and_solve_1A_open(1.0, 1.0, "open", "exporter", 1.0, 1.0),
        "open_dD12_A": linearize_and_solve_1A_open(1.0, 1.0, "open", "importer", 1.2, 1.2),
        "open_dD12_B": linearize_and_solve_1A_open(1.0, 1.0, "open", "exporter", 1.2, 1.2),
        "asym_10_05_A": linearize_and_solve_1A_open(1.0, 0.5, "open", "importer", 1.0, 1.0),
        "asym_05_10_A": linearize_and_solve_1A_open(0.5, 1.0, "open", "importer", 1.0, 1.0),
    }

    bk_summary = {}
    irfs_A_shock = {}
    irfs_f_shock = {}
    irfs_pi_shock = {}

    for nm, mdl in specs.items():
        kl = mdl["klein"]
        assert kl["n_stable"] == kl["n_states"], f"BK failed for {nm}: {kl['n_stable']} != {kl['n_states']}"
        irf_A, rA = extract_irf_dict(mdl, 0, 40)
        irfs_A_shock[nm] = irf_A
        max_r = rA
        if nm != "closed_1A":
            irf_pi, rP = extract_irf_dict(mdl, 1, 40)
            irf_f, rF = extract_irf_dict(mdl, 2, 40)
            irfs_pi_shock[nm] = irf_pi
            irfs_f_shock[nm] = irf_f
            max_r = max(max_r, rP, rF)
        bk_summary[nm] = {
            "n_states": kl["n_states"],
            "n_stable": kl["n_stable"],
            "max_stable_eig": kl["max_stable_eig"],
            "min_unstable_eig": kl["min_unstable_eig"],
            "theta_Pareto": mdl["ss"].get("theta_Pareto", 1.0),
            "max_irf_traj_res": max_r,
        }

    return {
        "bk_summary": bk_summary,
        "irfs_A_shock": irfs_A_shock,
        "irfs_pi_shock": irfs_pi_shock,
        "irfs_f_shock": irfs_f_shock,
    }


# ===========================================================================
# Figures
# ===========================================================================
def generate_figures(res: dict[str, Any]) -> list[str]:
    setup_chinese_font()
    saved: list[str] = []

    # Fig 1: Asymmetric steady state, Pareto weight, and Hybrid A vs B at dD*=1.5
    m1 = res["module1"]
    xis = np.array(m1["curves_by_side"]["importer"]["xis"])
    cA = m1["curves_by_side"]["importer"]["open_dDs_1.5"]
    cB = m1["curves_by_side"]["exporter"]["open_dDs_1.5"]
    cFree = m1["curves_by_side"]["importer"]["open_dDs_1.0"]

    fig, axes = plt.subplots(2, 2, figsize=(13.2, 9.2))
    axes[0, 0].plot(xis, cFree["epsH"], lw=2.1, color="#2563eb", label=r"局部弹性 $\varepsilon_g(\bar{\Phi})$")
    ax0_r = axes[0, 0].twinx()
    ax0_r.plot(xis, cFree["F_over_Rev_H_pct"], lw=2.0, ls="--", color="#16a34a", label=r"稳态净利润率 $F/\mathrm{Rev}$ (%)")
    axes[0, 0].set_title(r"(a) 方案 1A 全区间凹性与正利润（$\bar{\Phi}=0.20,\ \kappa=1.8$）", fontsize=10.5)
    axes[0, 0].set_xlabel(r"本国数据重要性 $\xi_H$（$\xi_F=1.0$）")
    axes[0, 0].set_ylabel(r"状态依赖弹性 $\varepsilon_g(\bar{\Phi})$", color="#2563eb")
    ax0_r.set_ylabel(r"现金净利润率 $F/\mathrm{Rev}$ (%)", color="#16a34a")
    axes[0, 0].grid(alpha=0.25)

    axes[0, 1].plot(xis, cFree["theta_Pareto"], lw=2.2, color="#7c3aed", label=r"无壁垒开放内生 $\vartheta(\xi_H)$")
    axes[0, 1].plot(xis, cA["theta_Pareto"], lw=1.8, ls="--", color="#2563eb", label=r"组合 A（$d_D^*=1.5$）")
    axes[0, 1].plot(xis, cB["theta_Pareto"], lw=1.8, ls=":", color="#dc2626", label=r"组合 B（$d_D^*=1.5$）")
    axes[0, 1].axhline(1.0, color="#64748b", ls="-.", lw=1.2, label=r"原论文固定 $\vartheta=1$")
    axes[0, 1].set_title(r"(b) 贸易平衡内生 Pareto 权重 $\vartheta = \theta_F/\theta_H$", fontsize=10.5)
    axes[0, 1].set_xlabel(r"本国数据重要性 $\xi_H$")
    axes[0, 1].set_ylabel(r"内生权重 $\vartheta = (\bar{C}^*/\bar{C})^{-\sigma}/\bar{P}^*$")
    axes[0, 1].legend(fontsize=8.2)
    axes[0, 1].grid(alpha=0.25)

    axes[1, 0].plot(xis, cA["ce_H_vs_closed_pct"], lw=2.1, color="#2563eb", label="组合 A：本国 H（承接合规）")
    axes[1, 0].plot(xis, cB["ce_H_vs_closed_pct"], lw=2.1, ls="--", color="#dc2626", label="组合 B：本国 H（不承接合规）")
    axes[1, 0].plot(xis, cA["ce_F_vs_closed_pct"], lw=1.8, ls="-.", color="#0d9488", label="组合 A：外国 F")
    axes[1, 0].plot(xis, cB["ce_F_vs_closed_pct"], lw=1.8, ls=":", color="#d97706", label="组合 B：外国 F（承接合规）")
    axes[1, 0].axhline(0.0, color="#94a3b8", lw=0.9)
    axes[1, 0].set_title(r"(c) $d_D^*=1.5$ 下相对封闭经济消费等价福利变化 (%)", fontsize=10.5)
    axes[1, 0].set_xlabel(r"本国数据重要性 $\xi_H$")
    axes[1, 0].set_ylabel("CE 福利变化 (%)")
    axes[1, 0].legend(fontsize=8.0)
    axes[1, 0].grid(alpha=0.25)

    axes[1, 1].plot(xis, cA["l_comp_H_pct"], lw=2.1, color="#2563eb", label=r"组合 A：本国合规劳动 $l_{\mathrm{comp},H}/N$")
    axes[1, 1].plot(xis, cB["l_comp_F_pct"], lw=2.1, ls="--", color="#dc2626", label=r"组合 B：外国合规劳动 $l_{\mathrm{comp},F}/N^*$")
    axes[1, 1].set_title(r"(d) $d_D^*=1.5$ 下两国合规劳动占总劳动比 (%)", fontsize=10.5)
    axes[1, 1].set_xlabel(r"本国数据重要性 $\xi_H$")
    axes[1, 1].set_ylabel("合规劳动占比 (%)")
    axes[1, 1].legend(fontsize=8.5)
    axes[1, 1].grid(alpha=0.25)

    fig.tight_layout()
    p1 = FIG_DIR / "fig1_1A_asymmetric_pareto_hybrid.png"
    fig.savefig(p1)
    plt.close(fig)
    saved.append(str(p1))

    # Fig 2: Privacy protection efficiency s vs Nash Equilibrium
    m3 = res["module3"]
    s_grid = m3["s_grid"]
    scA = m3["scan"]["importer"]
    scB = m3["scan"]["exporter"]

    fig, axes = plt.subplots(1, 3, figsize=(15.0, 4.5))
    axes[0].plot(s_grid, [r["d_D_ne"] for r in scA], "o-", lw=2.1, color="#2563eb", label=f"组合 A（临界 $s={m3['s_crits']['importer']:.2f}$）")
    axes[0].plot(s_grid, [r["d_D_ne"] for r in scB], "s--", lw=2.1, color="#dc2626", label=f"组合 B（临界 $s={m3['s_crits']['exporter']:.2f}$）")
    axes[0].axhline(1.0, color="#64748b", ls=":", lw=1.1)
    axes[0].set_title(r"(a) 对称纳什均衡数据壁垒 $d_D^{\mathrm{NE}}$", fontsize=10.5)
    axes[0].set_xlabel(r"合规隐私降险效率 $s$")
    axes[0].set_ylabel(r"$d_D^{\mathrm{NE}}$")
    axes[0].legend(fontsize=8.5)
    axes[0].grid(alpha=0.25)

    axes[1].plot(s_grid, [r["d_P_ne"] for r in scA], "o-", lw=2.1, color="#2563eb", label="组合 A")
    axes[1].plot(s_grid, [r["d_P_ne"] for r in scB], "s--", lw=2.1, color="#dc2626", label="组合 B")
    axes[1].axhline(1.0, color="#64748b", ls=":", lw=1.1, label="原论文 Fig.5(b): $d_P=1$")
    axes[1].set_title(r"(b) 对称纳什均衡商品关税 $d_P^{\mathrm{NE}}$", fontsize=10.5)
    axes[1].set_xlabel(r"合规隐私降险效率 $s$")
    axes[1].set_ylabel(r"$d_P^{\mathrm{NE}}$")
    axes[1].set_ylim(0.95, 1.35)
    axes[1].legend(fontsize=8.5)
    axes[1].grid(alpha=0.25)

    axes[2].plot(s_grid, [r["l_comp_share_pct"] for r in scA], "o-", lw=2.0, color="#2563eb", label="组合 A 合规劳动占比 (%)")
    axes[2].plot(s_grid, [r["l_comp_share_pct"] for r in scB], "s--", lw=2.0, color="#dc2626", label="组合 B 合规劳动占比 (%)")
    ax2r = axes[2].twinx()
    ax2r.plot(s_grid, [r["ce_vs_free_pct"] for r in scA], "^:", lw=1.7, color="#0d9488", label="组合 A CE 福利 (%)")
    axes[2].set_title(r"(c) 均衡合规劳动占比与福利变化", fontsize=10.5)
    axes[2].set_xlabel(r"合规隐私降险效率 $s$")
    axes[2].set_ylabel("合规劳动占比 (%)")
    ax2r.set_ylabel("CE 福利变化 (%)", color="#0d9488")
    axes[2].legend(loc="upper left", fontsize=8.0)
    axes[2].grid(alpha=0.25)

    fig.tight_layout()
    p2 = FIG_DIR / "fig2_privacy_threshold_and_NE.png"
    fig.savefig(p2)
    plt.close(fig)
    saved.append(str(p2))

    # Fig 3: Best-response heatmaps comparing Hybrid A (s=0), Hybrid A (s=s_rep), Hybrid B (s=s_rep)
    s_rep_val = m3["s_rep"]
    surf_list = [
        (res["module2"]["surfaces"]["Hybrid_A_s0"], "组合 A（$s=0$，无降险效应）"),
        (res["module3"]["surfaces_s_rep"]["Hybrid_A_s_rep"], f"组合 A（$s={s_rep_val:.1f}$，进口方合规降险）"),
        (res["module3"]["surfaces_s_rep"]["Hybrid_B_s_rep"], f"组合 B（$s={s_rep_val:.1f}$，出口方合规降险）"),
    ]
    fig, axes = plt.subplots(2, 3, figsize=(15.0, 8.8))
    for c_i, (d, ttl) in enumerate(surf_list):
        im0 = axes[0, c_i].imshow(d["br_dP"], origin="lower", extent=[1, 3, 1, 3], vmin=1.0, vmax=1.5, cmap="viridis", aspect="auto")
        axes[0, c_i].scatter([d["d_D_ne"]], [d["d_P_ne"]], color="#ef4444", marker="*", s=130, zorder=5, label=f"NE: ({d['d_P_ne']:.2f}, {d['d_D_ne']:.2f})")
        axes[0, c_i].set_title(f"{ttl}\n最优商品关税 $d_P^{{\\mathrm{{BR}}}}$", fontsize=9.5)
        axes[0, c_i].set_xlabel(r"外国数据壁垒 $d_D^*$")
        if c_i == 0:
            axes[0, c_i].set_ylabel(r"外国商品关税 $d_P^*$")
        axes[0, c_i].legend(loc="upper right", fontsize=8)
        fig.colorbar(im0, ax=axes[0, c_i], fraction=0.046, pad=0.04)

        im1 = axes[1, c_i].imshow(d["br_dD"], origin="lower", extent=[1, 3, 1, 3], vmin=1.0, vmax=2.0, cmap="plasma", aspect="auto")
        axes[1, c_i].scatter([d["d_D_ne"]], [d["d_P_ne"]], color="#22d3ee", marker="*", s=130, zorder=5, label=f"NE: ({d['d_P_ne']:.2f}, {d['d_D_ne']:.2f})")
        axes[1, c_i].set_title(r"最优数据壁垒 $d_D^{\mathrm{BR}}$", fontsize=9.5)
        axes[1, c_i].set_xlabel(r"外国数据壁垒 $d_D^*$")
        if c_i == 0:
            axes[1, c_i].set_ylabel(r"外国商品关税 $d_P^*$")
        axes[1, c_i].legend(loc="upper right", fontsize=8)
        fig.colorbar(im1, ax=axes[1, c_i], fraction=0.046, pad=0.04)

    fig.tight_layout()
    p3 = FIG_DIR / "fig3_br_surfaces_compare.png"
    fig.savefig(p3)
    plt.close(fig)
    saved.append(str(p3))

    # Fig 4: Dynamic IRFs (1A+2A+Pareto): A_t cyclicity reversal + f_t Hybrid A vs B divergence
    m4 = res["module4"]
    t_q = np.arange(40)
    fig, axes = plt.subplots(2, 3, figsize=(14.5, 8.2))

    top_vars = [("Y", "最终产出 $\\hat{Y}$"), ("phi", "工作数据流量 $\\hat{\\varphi}$"), ("Phi", "数据存量 $\\hat{\\Phi}$")]
    for c_i, (var, vlbl) in enumerate(top_vars):
        v_open = "phi_tot" if var == "phi" else var
        axes[0, c_i].plot(t_q, m4["irfs_A_shock"]["closed_1A"][var], color="#111827", ls="-", lw=2.0, label="封闭经济 (1A)")
        axes[0, c_i].plot(t_q, m4["irfs_A_shock"]["goods_1A"][v_open], color="#64748b", ls="--", lw=1.8, label="仅商品贸易 (1A+2A)")
        axes[0, c_i].plot(t_q, m4["irfs_A_shock"]["open_free_A"][v_open], color="#2563eb", ls="-", lw=2.0, label="双向开放 (1A+2A+4)")
        axes[0, c_i].axhline(0.0, color="#94a3b8", lw=0.8)
        axes[0, c_i].set_title(f"+1% 生产率冲击 $\\hat{{A}}_t$: {vlbl} (%)", fontsize=9.8)
        axes[0, c_i].grid(alpha=0.25)
    axes[0, 0].legend(fontsize=8.2)

    bot_specs = [
        ("N", "Ns", "总劳动 $\\hat{N}, \\hat{N}^*$"),
        ("C", "Cs", "消费 $\\hat{C}, \\hat{C}^*$"),
        ("phi_tot", "phis_tot", "工作数据流量 $\\hat{\\varphi}, \\hat{\\varphi}^*$"),
    ]
    for c_i, (vh, vf, vlbl) in enumerate(bot_specs):
        axes[1, c_i].plot(t_q, m4["irfs_f_shock"]["open_dD12_A"][vh], color="#2563eb", ls="-", lw=2.0, label="组合 A：本国 H")
        axes[1, c_i].plot(t_q, m4["irfs_f_shock"]["open_dD12_A"][vf], color="#2563eb", ls=":", lw=2.0, label="组合 A：外国 F")
        axes[1, c_i].plot(t_q, m4["irfs_f_shock"]["open_dD12_B"][vh], color="#dc2626", ls="--", lw=1.9, label="组合 B：本国 H")
        axes[1, c_i].plot(t_q, m4["irfs_f_shock"]["open_dD12_B"][vf], color="#dc2626", ls="-.", lw=1.9, label="组合 B：外国 F")
        axes[1, c_i].axhline(0.0, color="#94a3b8", lw=0.8)
        axes[1, c_i].set_title(f"$d_D=1.2$ 下 +1% 进口成本冲击 $\\hat{{f}}_t$: {vlbl} (%)", fontsize=9.5)
        axes[1, c_i].set_xlabel("季度 $t$")
        axes[1, c_i].grid(alpha=0.25)
    axes[1, 0].legend(fontsize=7.8)

    fig.tight_layout()
    p4 = FIG_DIR / "fig4_dynamic_irf_hybrid_A_vs_B.png"
    fig.savefig(p4)
    plt.close(fig)
    saved.append(str(p4))
    return saved


def main() -> None:
    print("Running Module 1: Closed & Asymmetric Open Steady States (1A+2A+Hybrid A/B+Pareto)...")
    m1 = run_module1()
    print("  Table 2 (Hybrid A):", {k: v["F_trade"] for k, v in m1["table2_by_side"]["importer"].items()})
    print("  Table 2 (Hybrid B):", {k: v["F_trade"] for k, v in m1["table2_by_side"]["exporter"].items()})

    print("Running Module 2 & 3: Policy Game (s=0 & privacy protection scan)...")
    m2, m3 = run_module2_and_3()
    print("  s=0 NE (Hybrid A):", m2["surfaces"]["Hybrid_A_s0"]["d_P_ne"], m2["surfaces"]["Hybrid_A_s0"]["d_D_ne"])
    print("  s=0 NE (Hybrid B):", m2["surfaces"]["Hybrid_B_s0"]["d_P_ne"], m2["surfaces"]["Hybrid_B_s0"]["d_D_ne"])
    print("  Privacy critical thresholds:", m3["s_crits"])
    print(f"  s={m3['s_rep']} NE (Hybrid A):", m3["surfaces_s_rep"]["Hybrid_A_s_rep"]["d_P_ne"], m3["surfaces_s_rep"]["Hybrid_A_s_rep"]["d_D_ne"])
    print(f"  s={m3['s_rep']} NE (Hybrid B):", m3["surfaces_s_rep"]["Hybrid_B_s_rep"]["d_P_ne"], m3["surfaces_s_rep"]["Hybrid_B_s_rep"]["d_D_ne"])

    print("Running Module 4: Dynamic Linearization + Klein QZ...")
    m4 = run_module4()
    print("  BK checks:", len(m4["bk_summary"]), "all n_stable==n_states; max IRF res:", max(v["max_irf_traj_res"] for v in m4["bk_summary"].values()))

    full = {
        "params": {"PHI_REF": PHI_REF, "G_BAR": G_BAR, "KAPPA_G": KAPPA_G},
        "module1": m1,
        "module2": m2,
        "module3": m3,
        "module4": m4,
    }
    RESULT_PATH.write_text(json.dumps(full, indent=2, ensure_ascii=False), encoding="utf-8")
    figs = generate_figures(full)
    print(f"Saved JSON to {RESULT_PATH} and {len(figs)} figures to {FIG_DIR}")


if __name__ == "__main__":
    main()
