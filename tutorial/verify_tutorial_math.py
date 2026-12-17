"""Independent symbolic (SymPy) and numerical (NumPy) verification suite for
《生产、贸易与跨境数据流动：手把手数理模型推导教程》.

Covers all four tutorial parts:
  A. General CES cost minimization, 3 market specializations, and data CES limits
  B. Household, intermediate firm, data intermediary Euler/FOCs, and closed NIPA
  C. Closed-economy 4-step analytical steady-state reduction & Table 1 residuals
  D. Open-economy two-tier nested CES (Atkeson-Burstein) elasticity & markup jump
  E. Steady-state welfare, consumption-equivalent g (incl. sigma->1), and full
     log-linearization system (including forward-looking data Euler)
  F. Four structural model flaws and all equation-level repair formulas
"""
from __future__ import annotations

from fractions import Fraction
import math
import sys
from typing import Callable

import numpy as np
import sympy as sp

RESULTS: list[tuple[str, bool, str]] = []


def check(name: str, fn: Callable[[], str]) -> None:
    try:
        detail = fn()
        RESULTS.append((name, True, detail))
        print(f"  [PASS] {name}: {detail}")
    except Exception as exc:
        RESULTS.append((name, False, f"{type(exc).__name__}: {exc}"))
        print(f"  [FAIL] {name}: {type(exc).__name__}: {exc}")


# ==============================================================================
# Group A: General CES & Data CES Limits
# ==============================================================================
def test_a1_general_ces() -> str:
    a1, a2, p1, p2, x1, x2, Qbar, eps = sp.symbols(
        "a1 a2 p1 p2 x1 x2 Qbar eps", positive=True
    )
    s = (eps - 1) / eps
    Q = (a1 ** (1 / eps) * x1**s + a2 ** (1 / eps) * x2**s) ** (1 / s)
    # Verify marginal products: dQ/dx_j = a_j^(1/eps) * Q^(1/eps) * x_j^(-1/eps)
    dQ_dx1 = sp.simplify(sp.powdenest(sp.diff(Q, x1) / (a1 ** (1 / eps) * Q ** (1 / eps) * x1 ** (-1 / eps)), force=True))
    dQ_dx2 = sp.simplify(sp.powdenest(sp.diff(Q, x2) / (a2 ** (1 / eps) * Q ** (1 / eps) * x2 ** (-1 / eps)), force=True))
    assert dQ_dx1 == 1 and dQ_dx2 == 1

    # Conditional demands x_j = a_j (p_j/P)^(-eps) Qbar and price index P = S_p^(1/(1-eps))
    S_p = sp.symbols("S_p", positive=True)
    S_p_def = a1 * p1 ** (1 - eps) + a2 * p2 ** (1 - eps)
    P_idx = S_p ** (1 / (1 - eps))
    x1_sol = a1 * p1 ** (-eps) * P_idx**eps * Qbar
    x2_sol = a2 * p2 ** (-eps) * P_idx**eps * Qbar
    # Minimum cost equals P_idx * Qbar: p1*x1 + p2*x2 = Qbar * P_idx^eps * S_p_def
    cost_inner = sp.expand((p1 * x1_sol + p2 * x2_sol) / (Qbar * P_idx**eps))
    assert sp.simplify(cost_inner - S_p_def) == 0
    cost_sub = Qbar * P_idx**eps * S_p
    assert sp.simplify(sp.expand_log(sp.log(cost_sub) - sp.log(P_idx * Qbar), force=True)) == 0
    # Verify conditional demands plugged back into Q equal Qbar:
    # sum a_j^(1/eps) * (a_j * p_j^(-eps) * P^eps * Qbar)^s = Qbar^s * P^(eps*s) * sum a_j * p_j^(1-eps)
    sum_terms = a1 ** sp.simplify(1 / eps + s) * p1 ** sp.simplify(-eps * s) + a2 ** sp.simplify(1 / eps + s) * p2 ** sp.simplify(-eps * s)
    assert sp.simplify(sum_terms - S_p_def) == 0
    Q_back = (Qbar**s * P_idx ** (eps * s) * S_p) ** (1 / s)
    assert sp.simplify(sp.expand_log(sp.log(Q_back) - sp.log(Qbar), force=True)) == 0
    # Relative demand ratio
    assert sp.simplify(sp.expand_log(sp.log(x2_sol / x1_sol) - sp.log((a2 / a1) * (p2 / p1) ** (-eps)), force=True)) == 0
    return "dQ/dx_j, P_idx, Q(x*)=Qbar, min_cost=P*Q, and relative demand verified symbolically"


def test_a2_data_ces_weights_and_limits() -> str:
    chi, phiH, phiF, pH, pF, r = sp.symbols("chi phiH phiF pH pF r", positive=True)
    # r = (omega - 1)/omega, rewrite phi = [chi*(phiH/chi)^r + (1-chi)*(phiF/(1-chi))^r]^(1/r)
    u = phiH / chi
    v = phiF / (1 - chi)
    ln_phi = sp.log(chi * u**r + (1 - chi) * v**r) / r
    # Limit as omega -> 1 (r -> 0) via SymPy limit (L'Hopital)
    lim_cd = sp.simplify(sp.limit(ln_phi, r, 0))
    expected_cd = chi * sp.log(u) + (1 - chi) * sp.log(v)
    assert sp.simplify(lim_cd - expected_cd) == 0

    # Price index limit as omega -> 1 (1 - omega = t -> 0)
    t = sp.symbols("t", real=True)
    ln_q = sp.log(chi * pH**t + (1 - chi) * pF**t) / t
    lim_q = sp.simplify(sp.limit(ln_q, t, 0))
    assert sp.simplify(lim_q - (chi * sp.log(pH) + (1 - chi) * sp.log(pF))) == 0

    # Numerical check of Leontief (omega -> 0+) and Linear (omega -> inf)
    c_val, h_val, f_val = 0.5, 1.2, 0.7
    r_leo = (1e-4 - 1.0) / 1e-4
    # Use log-sum-exp style for extreme r
    u_v, v_v = h_val / c_val, f_val / (1 - c_val)
    m0 = min(u_v, v_v)
    phi_leo = m0 * (c_val * (u_v / m0) ** r_leo + (1 - c_val) * (v_v / m0) ** r_leo) ** (1.0 / r_leo)
    assert abs(phi_leo - m0) < 1e-3

    omega_big = 1e5
    r_lin = (omega_big - 1.0) / omega_big
    phi_lin = (c_val * u_v**r_lin + (1 - c_val) * v_v**r_lin) ** (1.0 / r_lin)
    assert abs(phi_lin - (h_val + f_val)) < 1e-3

    # Discontinuity factor chi^(1/(omega-1)) at chi=0.5, omega=5
    ban_factor = 0.5 ** (1.0 / (5.0 - 1.0))
    assert abs(ban_factor - 0.8408964152537145) < 1e-12
    return f"CD/Leontief/Linear limits exact; ban factor = {ban_factor:.6f} (-{(1-ban_factor)*100:.2f}%)"


# ==============================================================================
# Group B: Household, Firm, Data Broker & Closed Accounting
# ==============================================================================
def test_b1_household_focs() -> str:
    C, N, D, sigma, Omega, eta, kappa, pi_s, w, P_D, lam = sp.symbols(
        "C N D sigma Omega eta kappa pi_s w P_D lam", positive=True
    )
    u = C ** (1 - sigma) / (1 - sigma) - Omega * N ** (1 + eta) / (1 + eta) - kappa * pi_s * D**2
    L = u + lam * (w * N + P_D * D - C)
    lam_sol = sp.solve(sp.Eq(sp.diff(L, C), 0), lam)[0]
    w_sol = sp.simplify(sp.solve(sp.Eq(sp.diff(L, N), 0), w)[0].subs(lam, lam_sol))
    PD_sol = sp.simplify(sp.solve(sp.Eq(sp.diff(L, D), 0), P_D)[0].subs(lam, lam_sol))
    assert sp.simplify(lam_sol - C ** (-sigma)) == 0
    assert sp.simplify(w_sol - Omega * C**sigma * N**eta) == 0
    assert sp.simplify(PD_sol - 2 * kappa * pi_s * D * C**sigma) == 0
    return "lambda=C^(-sigma), w=Omega*C^sigma*N^eta, P_D=2*kappa*pi*D*C^sigma verified"


def test_b2_firm_cost_min_and_markup() -> str:
    A, Phi, k, n, alpha, xi, r, w, T, MC, rho, p, Y = sp.symbols(
        "A Phi k n alpha xi r w T MC rho p Y", positive=True
    )
    prod = A * Phi ** (alpha * xi) * k**alpha * n ** (1 - alpha)
    # Marginal products
    assert sp.simplify(sp.diff(prod, k) - alpha * prod / k) == 0
    assert sp.simplify(sp.diff(prod, n) - (1 - alpha) * prod / n) == 0
    assert sp.simplify(sp.diff(prod, Phi) - alpha * xi * prod / Phi) == 0

    # Factor demands k = alpha*MC*T/r, n = (1-alpha)*MC*T/w substituted back into prod = T
    k_d = alpha * MC * T / r
    n_d = (1 - alpha) * MC * T / w
    MC_expected = (1 / (A * Phi ** (alpha * xi))) * (r / alpha) ** alpha * (w / (1 - alpha)) ** (1 - alpha)
    log_check = sp.simplify(
        sp.expand_log(sp.log(prod.subs({k: k_d, n: n_d}).subs(MC, MC_expected)) - sp.log(T), force=True)
    )
    assert log_check == 0
    assert sp.simplify(r * k_d + w * n_d - MC * T) == 0

    # Closed markup
    profit_p = (p - MC) * p ** (-rho) * Y
    p_star = sp.solve(sp.Eq(sp.diff(profit_p, p), 0), p)[0]
    assert sp.simplify(p_star - (rho / (rho - 1)) * MC) == 0
    return "MPK/MPL/MPPhi, MC formula, TC=MC*T, and closed markup rho/(rho-1) verified"


def test_b3_data_broker_and_closed_nipa() -> str:
    B, D, lH, lHs, gamma, pH, pHs, PD, w = sp.symbols(
        "B D lH lHs gamma pH pHs PD w", positive=True
    )
    phiH = B * D**gamma * lH ** (1 - gamma)
    phiHs = B * D**gamma * lHs ** (1 - gamma)
    prof = pH * phiH + pHs * phiHs - PD * D - w * (lH + lHs)

    PD_sol = sp.solve(sp.Eq(sp.diff(prof, D), 0), PD)[0]
    w_H = sp.solve(sp.Eq(sp.diff(prof, lH), 0), w)[0]
    w_Hs = sp.solve(sp.Eq(sp.diff(prof, lHs), 0), w)[0]

    assert sp.simplify(PD_sol * D - gamma * (pH * phiH + pHs * phiHs)) == 0
    assert sp.simplify(w_H * lH - (1 - gamma) * pH * phiH) == 0
    assert sp.simplify(w_Hs * lHs - (1 - gamma) * pHs * phiHs) == 0
    # Zero profit via Euler's theorem
    zero_prof = sp.simplify(pH * phiH + pHs * phiHs - (PD_sol * D + w_H * lH + w_Hs * lHs))
    assert zero_prof == 0
    # Labor ratio (lH*/lH)^gamma = pH*/pH
    ratio_eq = sp.simplify((w_Hs / w_H) / ((pHs / pH) * (lHs / lH) ** (-gamma)))
    assert ratio_eq == 1

    # Closed-economy NIPA identity: household budget + firm profit + broker zero profit => Y = C + I
    Y, C, I, r, K, n, l, q, phi = sp.symbols("Y C I r K n l q phi", positive=True)
    F = Y - r * K - w * n - q * phi
    PD_D = q * phi - w * l  # from broker zero profit
    hh_rhs = w * (n + l) + r * K + PD_D + F
    assert sp.simplify(hh_rhs - Y) == 0
    return "Broker FOCs, (lH*/lH)=(pH*/pH)^(1/gamma), zero profit, and closed NIPA Y=C+I verified"


# ==============================================================================
# Group C: Closed-Economy Analytical Steady State & Table 1 Verification
# ==============================================================================
def test_c1_closed_steady_state() -> str:
    beta = 0.99
    sigma = 2.0
    eta = 1.3
    Omega = 1.315
    alpha = 1.0 / 3.0
    delta_K = 0.025
    delta_Phi = 0.025
    rho = 21.0
    gamma = 0.5
    B = 1.0
    A = 1.0
    xi = 1.0
    Pi = 1.0
    pi_s = 1.0
    kappa = Pi  # closed economy I = 0

    # Step 1: Ratios
    r = 1.0 / beta - 1.0 + delta_K
    z = (rho - 1.0) / rho  # MC
    a_K = alpha * z / r
    c = 1.0 - delta_K * a_K
    u_Phi = 1.0 / beta - 1.0 + delta_Phi
    s_phi = alpha * xi * delta_Phi / u_Phi

    # Step 2: Labor split & N(Y)
    nu_l = (1.0 - gamma) * s_phi / ((1.0 - alpha) + (1.0 - gamma) * s_phi)
    a_N = z * ((1.0 - alpha) + (1.0 - gamma) * s_phi) / (Omega * (c**sigma))

    # Step 3: D(Y)
    a_D = gamma * s_phi * z / (2.0 * kappa * pi_s * (c**sigma))

    # Step 4: Collapse into Y^E = A_cal
    h = 1.0 - alpha + (1.0 - gamma) * alpha * xi
    E = 1.0 - alpha - (1.0 - sigma) * (gamma * alpha * xi / 2.0 + h / (1.0 + eta))
    assert E > 1.0 - alpha > 0.0
    A_cal = (
        A
        * (a_K**alpha)
        * ((B / delta_Phi) ** (alpha * xi))
        * (nu_l ** ((1.0 - gamma) * alpha * xi))
        * ((1.0 - nu_l) ** (1.0 - alpha))
        * (a_D ** (gamma * alpha * xi / 2.0))
        * (a_N ** (h / (1.0 + eta)))
    )
    Y = A_cal ** (1.0 / E)
    C = c * Y
    K = a_K * Y
    I = delta_K * K
    N = (a_N ** (1.0 / (1.0 + eta))) * (Y ** ((1.0 - sigma) / (1.0 + eta)))
    l = nu_l * N
    n = (1.0 - nu_l) * N
    D = (a_D**0.5) * (Y ** ((1.0 - sigma) / 2.0))
    phi = B * (D**gamma) * (l ** (1.0 - gamma))
    Phi = phi / delta_Phi
    w = Omega * (C**sigma) * (N**eta)
    q = s_phi * z * Y / phi
    P_D = gamma * q * phi / D
    F = (1.0 - z) * Y - q * phi

    # Check exact benchmark figures quoted in tutorial
    expected = {
        "Y": 3.288417,
        "C": 2.544890,
        "K": 29.741082,
        "N": 0.582750,
        "n": 0.494670,
        "l": 0.088080,
        "D": 0.169414,
        "phi": 0.122155,
        "Phi": 4.886216,
        "q": 6.086730,
    }
    computed = {"Y": Y, "C": C, "K": K, "N": N, "n": n, "l": l, "D": D, "phi": phi, "Phi": Phi, "q": q}
    for k_name, exp_v in expected.items():
        assert abs(computed[k_name] - exp_v) < 1e-6, f"{k_name}: {computed[k_name]} != {exp_v}"

    # Verify all 10 nonlinear equilibrium equations directly (residual < 1e-12)
    residuals = [
        Y - A * (Phi ** (alpha * xi)) * (K**alpha) * (n ** (1.0 - alpha)),
        r * K - alpha * z * Y,
        w * n - (1.0 - alpha) * z * Y,
        z - (1.0 / (A * Phi ** (alpha * xi))) * ((r / alpha) ** alpha) * ((w / (1.0 - alpha)) ** (1.0 - alpha)),
        q - beta * (alpha * xi * z * Y / Phi + (1.0 - delta_Phi) * q),
        w - Omega * (C**sigma) * (N**eta),
        P_D - 2.0 * kappa * pi_s * D * (C**sigma),
        P_D - B * gamma * q * (D ** (gamma - 1.0)) * (l ** (1.0 - gamma)),
        w - B * (1.0 - gamma) * q * (D**gamma) * (l ** (-gamma)),
        (C + I) - (w * N + r * K + P_D * D + F),
    ]
    max_res = max(abs(x) for x in residuals)
    assert max_res < 1e-12, f"Max steady-state residual = {max_res}"
    # Check F/Y = -17.8486%
    assert abs(F / Y - (-521.0 / 2919.0)) < 1e-12
    return f"10 vars match to 6dp (Y={Y:.6f}, q={q:.6f}); max eq residual={max_res:.2e}; F/Y={F/Y*100:.2f}%"


# ==============================================================================
# Group D: Open-Economy Nested CES Elasticity & Markup Jump
# ==============================================================================
def test_d1_nested_ces_atkeson_burstein() -> str:
    P_H, P_F, d_P, m, rho, Y = sp.symbols("P_H P_F d_P m rho Y", positive=True)
    P_i = (P_H ** (1 - m) + (d_P * P_F) ** (1 - m)) ** (1 / (1 - m))
    s_H = P_H ** (1 - m) / (P_H ** (1 - m) + (d_P * P_F) ** (1 - m))

    # d ln P_i / d ln P_H = s_H
    dlnPi = sp.simplify(P_H * sp.diff(P_i, P_H) / P_i)
    assert sp.simplify(dlnPi - s_H) == 0

    # Nested demand Y_H = P_H^(-m) * P_i^(m - rho) * Y
    Y_H = P_H ** (-m) * P_i ** (m - rho) * Y
    eps_H = sp.simplify(-P_H * sp.diff(Y_H, P_H) / Y_H)
    assert sp.simplify(eps_H - (m * (1 - s_H) + rho * s_H)) == 0

    # Numerical benchmark: rho=21, m=5, s_H=0.5
    eps_sym = 5.0 * 0.5 + 21.0 * 0.5
    mu_closed = 21.0 / 20.0
    mu_open_ccwz = 5.0 / 4.0
    mu_open_ab = eps_sym / (eps_sym - 1.0)
    assert abs(eps_sym - 13.0) < 1e-12
    assert abs(mu_closed - 1.05) < 1e-12
    assert abs(mu_open_ccwz - 1.25) < 1e-12
    assert abs(mu_open_ab - 13.0 / 12.0) < 1e-12
    net_jump_ratio = (mu_open_ccwz - 1.0) / (mu_closed - 1.0)
    assert abs(net_jump_ratio - 5.0) < 1e-12
    return f"eps_H=m(1-s_H)+rho*s_H=13, mu_AB={mu_open_ab:.4f}, CCWZ net markup jump={net_jump_ratio:.1f}x"


# ==============================================================================
# Group E: Welfare, Consumption Equivalent & Log-Linearization
# ==============================================================================
def test_e1_welfare_and_ce() -> str:
    # For general CRRA sigma != 1, define Z = (1-sigma)*(u_b + L_a) > 0 (holds whenever interior consumption exists)
    C_a, Z, L_a, sigma = sp.symbols("C_a Z L_a sigma", positive=True)
    g_formula = (Z / (C_a ** (1 - sigma))) ** (1 / (1 - sigma)) - 1
    assert sp.simplify(sp.expand_log(sp.log(((1 + g_formula) * C_a) ** (1 - sigma)) - sp.log(Z), force=True)) == 0

    # Limit as sigma -> 1 for normalized CRRA: ([(1+g)C_a]^(1-sigma) - 1)/(1-sigma) - (C_a^(1-sigma) - 1)/(1-sigma) = du
    du = sp.symbols("du", real=True)
    g_norm = (1 + (1 - sigma) * du / (C_a ** (1 - sigma))) ** (1 / (1 - sigma)) - 1
    lim_g = sp.simplify(sp.limit(g_norm, sigma, 1))
    assert sp.simplify(lim_g - (sp.exp(du) - 1)) == 0
    # Numerical cross-check at sigma=2 (Table 1 baseline)
    c_a_v, l_a_v, u_b_v = 2.544890, 0.15, -0.50
    g_v = (((1 - 2.0) * (u_b_v + l_a_v)) / (c_a_v ** (1 - 2.0))) ** (1 / (1 - 2.0)) - 1.0
    assert abs((((1 + g_v) * c_a_v) ** (1 - 2.0)) / (1 - 2.0) - l_a_v - u_b_v) < 1e-12
    return "CE formula g, sigma=2 numerical check, and sigma->1 log-utility limit verified"


def test_e2_log_linearization_system() -> str:
    eps = sp.symbols("eps", real=True)
    alpha, xi, delta_Phi, gamma, sigma, eta, beta, omega = sp.symbols(
        "alpha xi delta_Phi gamma sigma eta beta omega", positive=True
    )

    def first_order_coeff(expr: sp.Expr) -> sp.Expr:
        return sp.simplify(sp.diff(expr, eps).subs(eps, 0))

    # 1. Production function: T = A * Phi^(alpha*xi) * K^alpha * n^(1-alpha)
    A_h, Phi_h, K_h, n_h = sp.symbols("A_h Phi_h K_h n_h", real=True)
    T_lin = first_order_coeff(
        sp.log(sp.exp(eps * A_h) * sp.exp(eps * Phi_h) ** (alpha * xi) * sp.exp(eps * K_h) ** alpha * sp.exp(eps * n_h) ** (1 - alpha))
    )
    assert sp.simplify(T_lin - (A_h + alpha * K_h + (1 - alpha) * n_h + alpha * xi * Phi_h)) == 0

    # 2. Data stock accumulation: Phi_{t+1} = (1-delta_Phi)*Phi_t + phi_t, with bar_phi = delta_Phi * bar_Phi
    phi_h = sp.symbols("phi_h", real=True)
    Phi_next_lin = first_order_coeff(
        sp.log((1 - delta_Phi) * sp.exp(eps * Phi_h) + delta_Phi * sp.exp(eps * phi_h))
    )
    assert sp.simplify(Phi_next_lin - ((1 - delta_Phi) * Phi_h + delta_Phi * phi_h)) == 0

    # 3. Household labor & raw data supply, broker processing
    C_h, N_h, pi_h, D_h, lH_h = sp.symbols("C_h N_h pi_h D_h lH_h", real=True)
    w_lin = first_order_coeff(sp.log(sp.exp(eps * C_h) ** sigma * sp.exp(eps * N_h) ** eta))
    PD_lin = first_order_coeff(sp.log(sp.exp(eps * pi_h) * sp.exp(eps * D_h) * sp.exp(eps * C_h) ** sigma))
    phiH_lin = first_order_coeff(sp.log(sp.exp(eps * D_h) ** gamma * sp.exp(eps * lH_h) ** (1 - gamma)))
    assert sp.simplify(w_lin - (sigma * C_h + eta * N_h)) == 0
    assert sp.simplify(PD_lin - (pi_h + D_h + sigma * C_h)) == 0
    assert sp.simplify(phiH_lin - (gamma * D_h + (1 - gamma) * lH_h)) == 0

    # 4. Data CES price index & aggregator first-order approximation with expenditure shares s_H, s_F
    chi, pH_b, pF_b, pH_h, pF_h = sp.symbols("chi pH_b pF_b pH_h pF_h", positive=True)
    q_expr = (chi * (pH_b * sp.exp(eps * pH_h)) ** (1 - omega) + (1 - chi) * (pF_b * sp.exp(eps * pF_h)) ** (1 - omega)) ** (
        1 / (1 - omega)
    )
    q_lin = first_order_coeff(sp.log(q_expr))
    s_H = chi * pH_b ** (1 - omega) / (chi * pH_b ** (1 - omega) + (1 - chi) * pF_b ** (1 - omega))
    s_F = 1 - s_H
    assert sp.simplify(q_lin - (s_H * pH_h + s_F * pF_h)) == 0

    # 5. Forward-looking data Euler: q_t = M_{t,t+1} * (R_{Phi,t+1} + (1-delta_Phi)*q_{t+1})
    # Steady state: bar_R_Phi = u_Phi * bar_q, with u_Phi = 1/beta - 1 + delta_Phi
    u_Phi = 1 / beta - 1 + delta_Phi
    assert sp.simplify(beta * u_Phi + beta * (1 - delta_Phi) - 1) == 0

    C_next_h, MC_next_h, T_next_h, Phi_next_h, q_next_h = sp.symbols(
        "C_next_h MC_next_h T_next_h Phi_next_h q_next_h", real=True
    )
    M_expr = beta * sp.exp(eps * (-sigma * (C_next_h - C_h)))
    R_next_expr = u_Phi * sp.exp(eps * (MC_next_h + T_next_h - Phi_next_h))
    q_next_expr = sp.exp(eps * q_next_h)
    rhs_euler = M_expr * (R_next_expr + (1 - delta_Phi) * q_next_expr)
    q_t_lin = first_order_coeff(sp.log(rhs_euler))
    expected_euler = (
        -sigma * (C_next_h - C_h)
        + beta * u_Phi * (MC_next_h + T_next_h - Phi_next_h)
        + beta * (1 - delta_Phi) * q_next_h
    )
    assert sp.simplify(q_t_lin - expected_euler) == 0
    return "All 6 log-linearized equations & data Euler weights (beta*u_Phi + beta*(1-delta_Phi) = 1) verified"


# ==============================================================================
# Group F: Four Model Flaws & Equation-Level Repairs
# ==============================================================================
def test_f1_flaw1_superlinear_profit_and_coasting() -> str:
    # Symbolic theta = alpha * xi * (e - 1)
    y, Phi, Y, c0, e, a = sp.symbols("y Phi Y c0 e a", positive=True)
    prof_y = Y ** (1 / e) * y ** ((e - 1) / e) - c0 * Phi ** (-a) * y
    y_star = sp.solve(sp.Eq(sp.diff(prof_y, y), 0), y)[0]
    pi_op = sp.factor(prof_y.subs(y, y_star))
    theta_sym = sp.simplify(Phi * sp.diff(sp.log(pi_op), Phi))
    assert sp.simplify(theta_sym - a * (e - 1)) == 0

    # Prior literature: Cong, Wei, Xie & Zhang (2022) Prop 3.2
    g_c, eta_c = sp.symbols("g_c eta_c", positive=True)
    assert sp.simplify((1 - (1 - 1 / g_c) * (1 + eta_c)) - (1 - eta_c * (g_c - 1)) / g_c) == 0

    # Abel summation present-value decomposition & strict convexity
    C_s, Phi_b, u_s, q_s, th = sp.symbols("C_s Phi_b u_s q_s th", positive=True)
    h = C_s * Phi**th - u_s * q_s * Phi
    q_ss = th * C_s * Phi_b ** (th - 1) / u_s
    assert sp.simplify(sp.diff(h, Phi).subs({q_s: q_ss, Phi: Phi_b})) == 0
    h2 = sp.simplify(sp.diff(h, Phi, 2).subs({q_s: q_ss, Phi: Phi_b}))
    assert sp.simplify(h2 - th * (th - 1) * C_s * Phi_b ** (th - 2)) == 0

    # Exact fractions under Table 1 calibration
    alpha_f = Fraction(1, 3)
    beta_f = Fraction(99, 100)
    dphi_f = Fraction(25, 1000)
    u_f = Fraction(1, 1) / beta_f - 1 + dphi_f
    assert u_f == Fraction(139, 3960)
    assert dphi_f / u_f == Fraction(99, 139)

    # Closed (e=21, xi=1)
    theta_cl = alpha_f * 1 * 20
    assert theta_cl == Fraction(20, 3)
    gross_cl = Fraction(1, 21)
    spend_cl = (dphi_f / u_f) * theta_cl * gross_cl
    net_cl = gross_cl - spend_cl
    assert net_cl == Fraction(-521, 2919)
    v_ss_cl = float(net_cl) / (1.0 - 0.99)
    v_coast_cl = float(gross_cl) / (1.0 - 0.99 * (0.975 ** float(theta_cl)))
    assert abs(round(v_ss_cl, 2) - (-17.85)) < 1e-9
    assert abs(round(v_coast_cl, 3) - 0.291) < 1e-9

    # Open (e=5): zero-profit xi = 139/132, xi=1.0 coasting ratio = 4.63x, xi=1.5 net = -8.49%
    xi_zero_op = (u_f / dphi_f) / (alpha_f * 4)
    assert xi_zero_op == Fraction(139, 132)
    net_op_1 = Fraction(1, 5) * (1 - (dphi_f / u_f) * Fraction(4, 3))
    v_ss_op1 = float(net_op_1) / (1.0 - 0.99)
    v_coast_op1 = 0.2 / (1.0 - 0.99 * (0.975 ** (4.0 / 3.0)))
    assert abs(round(v_ss_op1, 3) - 1.007) < 1e-9
    assert abs(round(v_coast_op1, 3) - 4.666) < 1e-9
    assert abs(round(v_coast_op1 / v_ss_op1, 2) - 4.63) < 1e-9

    net_op_15 = Fraction(1, 5) * (1 - (dphi_f / u_f) * 2)
    assert net_op_15 == Fraction(-59, 695)
    assert abs(round(float(net_op_15) * 100, 2) - (-8.49)) < 1e-9
    return (
        f"Closed F/Y={float(net_cl)*100:.2f}% (V_coast={v_coast_cl:.3f} vs {v_ss_cl:.2f}); "
        f"Open xi=1 V_coast/V_SS={v_coast_op1/v_ss_op1:.2f}x; xi_zero={float(xi_zero_op):.4f}"
    )


def test_f2_flaw3_and_flaw4() -> str:
    # Flaw 3: barrier wedges accounting leakage & zero leakage with lump-sum rebates
    Y_F, Y_Hs, P_F, P_Hs, d_P, d_Ps = sp.symbols("Y_F Y_Hs P_F P_Hs d_P d_Ps", positive=True)
    phi_F, phi_Hs, pF, pHs, d_D, d_Ds, f, fs = sp.symbols(
        "phi_F phi_Hs pF pHs d_D d_Ds f fs", positive=True
    )
    home_ca = (P_Hs * Y_Hs - d_P * P_F * Y_F) + (pHs * phi_Hs - d_Ds * f * pF * phi_F)
    foreign_ca = (P_F * Y_F - d_Ps * P_Hs * Y_Hs) + (pF * phi_F - d_D * fs * pHs * phi_Hs)
    leak = sp.expand(-(home_ca + foreign_ca))
    T_H = (d_P - 1) * P_F * Y_F + (d_Ds * f - 1) * pF * phi_F
    T_F = (d_Ps - 1) * P_Hs * Y_Hs + (d_D * fs - 1) * pHs * phi_Hs
    assert sp.simplify(leak - (T_H + T_F)) == 0
    assert sp.simplify((home_ca + T_H) + (foreign_ca + T_F)) == 0

    # Hybrid closure A: goods tariff rebate + importer compliance labor
    T_H_goods = (d_P - 1) * P_F * Y_F
    T_F_goods = (d_Ps - 1) * P_Hs * Y_Hs
    comp_H_imp = (d_Ds * f - 1) * pF * phi_F
    comp_F_imp = (d_D * fs - 1) * pHs * phi_Hs
    assert sp.simplify((home_ca + T_H_goods + comp_H_imp) + (foreign_ca + T_F_goods + comp_F_imp)) == 0

    # Hybrid closure B: goods tariff rebate + exporter security-audit compliance labor
    comp_H_exp = (d_D * fs - 1) * pHs * phi_Hs
    comp_F_exp = (d_Ds * f - 1) * pF * phi_F
    assert sp.simplify((home_ca + T_H_goods + comp_H_exp) + (foreign_ca + T_F_goods + comp_F_exp)) == 0

    # Flaw 4: unit-weight risk sharing (C*/C)^(-sigma) = P* => P*C*/C = (P*)^(1-1/sigma)
    P_s, sig, vartheta = sp.symbols("P_s sig vartheta", positive=True)
    ratio = sp.simplify(P_s * (vartheta * P_s) ** (-1 / sig))
    assert sp.simplify(ratio.subs({vartheta: 1, sig: 2}) - sp.sqrt(P_s)) == 0
    return "World barrier leakage = T_H + T_F (rebate closes to 0); risk-sharing ratio = sqrt(P*)"


def test_f3_all_repairs() -> str:
    # Repair 1A: Bounded effective data service g(Phi)
    Phi, Phi_b, g_b, xi, kappa, a, e = sp.symbols("Phi Phi_b g_b xi kappa a e", positive=True)
    g = g_b * sp.exp((xi / kappa) * (1 - (Phi / Phi_b) ** (-kappa)))
    assert sp.simplify(g.subs(Phi, Phi_b) - g_b) == 0
    eps_g = sp.simplify(Phi * sp.diff(sp.log(g), Phi))
    assert sp.simplify(eps_g - xi * (Phi / Phi_b) ** (-kappa)) == 0
    lim_g = sp.limit(g, Phi, sp.oo)
    assert sp.simplify(lim_g - g_b * sp.exp(xi / kappa)) == 0
    # Local concavity of g(Phi)^(a*(e-1)) at Phi=Phi_b: kappa > a*xi*(e-1) - 1
    p_b = g ** (a * (e - 1))
    ratio_2nd = sp.simplify((Phi * sp.diff(p_b, Phi, 2) / sp.diff(p_b, Phi)).subs(Phi, Phi_b))
    assert sp.simplify(ratio_2nd - (a * xi * (e - 1) - 1 - kappa)) == 0

    # Repair 1B: CRS production Y = A * Phi^(a_D) * k^(a_K) * n^(1-a_D-a_K)
    y, Y, c, a_D, beta, dphi = sp.symbols("y Y c a_D beta dphi", positive=True)
    tc_crs = c * Phi ** (-a_D / (1 - a_D)) * y ** (1 / (1 - a_D))
    prof_crs = Y ** (1 / e) * y ** ((e - 1) / e) - tc_crs
    y_crs = sp.solve(sp.Eq(sp.diff(prof_crs, y), 0), y)[0]
    pi_crs = sp.simplify(prof_crs.subs(y, y_crs))
    th_crs = sp.simplify(Phi * sp.diff(sp.log(pi_crs), Phi))
    assert sp.simplify(th_crs - a_D * (e - 1) / (1 + a_D * (e - 1))) == 0
    # Verify exact equivalence of the two profit-share forms:
    # 1/e + (1 - dphi/u_Phi)*a_D*(e-1)/e == 1/e + a_D*(1-beta)/(beta*u_Phi)*(e-1)/e
    u_Phi = 1 / beta - 1 + dphi
    f_crs_1 = 1 / e + (1 - dphi / u_Phi) * a_D * (e - 1) / e
    f_crs_2 = 1 / e + (a_D * (1 - beta) / (beta * u_Phi)) * (e - 1) / e
    assert sp.simplify(f_crs_1 - f_crs_2) == 0

    # Repair 1C: Convex installation cost Gamma(phi) = (kappa_c/(1+nu))*phi^(1+nu), 1+nu > theta
    nu = 6.5  # 1+nu = 7.5 > 20/3
    L_grid = np.logspace(-1, 2, 2000)
    vals = -1.0 * L_grid - 0.02 * (L_grid ** (1 + nu)) / (1 + nu) + 0.99 * 0.04 * (L_grid ** (20.0 / 3.0))
    idx_max = int(np.argmax(vals))
    assert 0 < idx_max < len(L_grid) - 1

    # Repair 2A: Gali-Monacelli standard nesting (outer m, inner rho) => firm markup = rho/(rho-1)
    P_i_gm, P_H_gm, Y_H_gm, rho_gm = sp.symbols("P_i_gm P_H_gm Y_H_gm rho_gm", positive=True)
    y_i_gm = (P_i_gm / P_H_gm) ** (-rho_gm) * Y_H_gm
    eps_gm = sp.simplify(-P_i_gm * sp.diff(y_i_gm, P_i_gm) / y_i_gm)
    assert eps_gm == rho_gm
    # Verify CRS numerical benchmarks across alpha_D in {0.10, 0.25, 0.40}
    u_num = 1.0 / 0.99 - 1.0 + 0.025
    dep_ratio = 0.025 / u_num
    for a_d_v, exp_th_cl, exp_f_cl in [(0.10, 2 / 3, 0.075026), (0.25, 5 / 6, 0.116136), (0.40, 8 / 9, 0.157246)]:
        th_cl = a_d_v * 20.0 / (1.0 + a_d_v * 20.0)
        f_cl = 1.0 / 21.0 + (1.0 - dep_ratio) * a_d_v * (20.0 / 21.0)
        assert abs(th_cl - exp_th_cl) < 1e-12
        assert abs(f_cl - exp_f_cl) < 1e-6
    return "Repairs 1A (bounded g), 1B (CRS theta<1 & profit>0), 1C (convex), 2A (Gali-Monacelli) all verified"


def main() -> int:
    print("=" * 72)
    print("CCWZ Tutorial Independent Symbolic & Numerical Verification")
    print("=" * 72)
    tests = [
        ("A1. 通用 CES 成本最小化与价格指数", test_a1_general_ces),
        ("A2. 数据来源 CES 权重合并、三类极限与禁流缩放因子", test_a2_data_ces_weights_and_limits),
        ("B1. 家庭跨期拉格朗日与三项当期一阶条件", test_b1_household_focs),
        ("B2. 中间品边际产出、成本最小化 MC 与封闭加成", test_b2_firm_cost_min_and_markup),
        ("B3. 跨国数据商联合一阶条件、零利润与封闭国民收入恒等式", test_b3_data_broker_and_closed_nipa),
        ("C1. 封闭稳态 4 步解析消元与 Table 1 全部 10 方程残差检验", test_c1_closed_steady_state),
        ("D1. 开放两层嵌套 CES 严格 Atkeson-Burstein 弹性与加成跳变", test_d1_nested_ces_atkeson_burstein),
        ("E1. 稳态福利消费等价反解与对数效用极限", test_e1_welfare_and_ce),
        ("E2. 全套对数线性化与前瞻数据 Euler 权重和检验", test_e2_log_linearization_system),
        ("F1. 硬伤一：超线性利润指数、稳态负利润、Abel 分部求和与停购现值", test_f1_flaw1_superlinear_profit_and_coasting),
        ("F2. 硬伤三（壁垒世界漏出与返还闭合）与硬伤四（单位权重风险分担）", test_f2_flaw3_and_flaw4),
        ("F3. 四项硬伤修复方程（有界 g、CRS 恒凹正利、凸安装成本、标准嵌套）", test_f3_all_repairs),
    ]
    for name, fn in tests:
        check(name, fn)

    passed = sum(1 for _, ok, _ in RESULTS if ok)
    total = len(RESULTS)
    print("=" * 72)
    print(f"VERIFICATION RESULT: {passed}/{total} PASSED")
    print("=" * 72)
    return 0 if passed == total else 1


if __name__ == "__main__":
    raise SystemExit(main())
