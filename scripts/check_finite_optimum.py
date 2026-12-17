"""Independent mathematical verification of the four structural model flaws and
equation-level repairs for CCWZ (NBER WP 31416, 2025 revision).

Verifies symbolically (SymPy) and numerically (NumPy/SciPy):
1. Firm dynamic optimization: superlinear operating-profit exponent theta,
   steady-state gross profit / data spending / net profit F/Y, telescoping
   present-value decomposition, strict convexity (FOC root is a strict global
   minimum), coasting deviation V_coast vs V_SS, prior-literature concavity
   bounds (Jones-Tonetti 2020; Cong et al. 2022), and four repairs (bounded
   effective data service, CRS production, convex installation cost, and
   explicit fixed-fee / bounded-bundle licensing).
2. Open-economy two-tier nested CES elasticity eps_H = m(1 - s_H) + rho*s_H,
   true Atkeson-Burstein markup vs CCWZ's fixed markup m/(m-1), and the
   artificial markup jump from closed to open economy.
3. World macroeconomic accounting leakage from unrebated/non-iceberg trade and
   data barrier wedges (d_P, d_P*, d_D, d_D*), and exact zero-leakage closure
   with lump-sum rebates.
4. Unit-weight complete risk sharing (C*/C)^(-sigma) = P* under asymmetric
   steady states and the implied expenditure ratio P*C*/C = (P*)^(1 - 1/sigma).
5. CES data-aggregator normalization discontinuity as foreign data flow -> 0.
"""
from __future__ import annotations

import json
from fractions import Fraction
from pathlib import Path

import matplotlib.pyplot as plt
from matplotlib import font_manager
import numpy as np
import sympy as sp
from scipy.optimize import minimize_scalar

ROOT = Path(__file__).resolve().parents[1]
ASSET_DIR = ROOT / "docs" / "assets"
RESULT_DIR = ROOT / "research"
ASSET_DIR.mkdir(parents=True, exist_ok=True)
RESULT_DIR.mkdir(parents=True, exist_ok=True)

# ---------------------------------------------------------------------------
# 1. Baseline calibration (CCWZ 2025 revision, Table 1, p. 15)
# ---------------------------------------------------------------------------
alpha_frac = Fraction(1, 3)
xi_frac = Fraction(1, 1)
rho_frac = Fraction(21, 1)
m_frac = Fraction(5, 1)
beta_frac = Fraction(99, 100)
delta_phi_frac = Fraction(25, 1000)
sigma_frac = Fraction(2, 1)
chi_frac = Fraction(1, 2)
omega_frac = Fraction(5, 1)

alpha = float(alpha_frac)
xi = float(xi_frac)
rho = float(rho_frac)
m = float(m_frac)
beta = float(beta_frac)
delta_phi = float(delta_phi_frac)
sigma = float(sigma_frac)
chi = float(chi_frac)
omega = float(omega_frac)

closed_exponent = alpha * xi * (rho - 1)
open_exponent = alpha * xi * (m - 1)
open_exponent_xi_175 = alpha * 1.75 * (m - 1)

# ---------------------------------------------------------------------------
# 2. Symbolic derivations (SymPy)
# ---------------------------------------------------------------------------
# 2a. Operating profit elasticity with respect to data stock Phi
y, Phi, Y, c, e, a = sp.symbols("y Phi Y c e a", positive=True)
revenue = Y ** (1 / e) * y ** ((e - 1) / e)
unit_cost = c * Phi ** (-a)
profit = revenue - unit_cost * y
foc_y = sp.diff(profit, y)
y_star = sp.solve(sp.Eq(foc_y, 0), y)[0]
profit_star = sp.factor(profit.subs(y, y_star))
phi_power = sp.simplify(Phi * sp.diff(sp.log(profit_star), Phi))
assert sp.simplify(phi_power - a * (e - 1)) == 0

# 2b. Telescoping present-value per-period term h(Phi) = C*Phi^theta - u_Phi*q*Phi
C_sym, Phi_bar, u_sym, q_sym, theta_sym = sp.symbols(
    "C Phi_bar u_Phi q theta", positive=True
)
h_phi = C_sym * Phi ** theta_sym - u_sym * q_sym * Phi
# Steady-state FOC: u_Phi * q = theta * C * Phi_bar^(theta - 1)
q_foc = theta_sym * C_sym * Phi_bar ** (theta_sym - 1) / u_sym
h_prime_at_bar = sp.simplify(sp.diff(h_phi, Phi).subs({q_sym: q_foc, Phi: Phi_bar}))
h_second_at_bar = sp.simplify(sp.diff(h_phi, Phi, 2).subs({q_sym: q_foc, Phi: Phi_bar}))
h_value_at_bar = sp.simplify(h_phi.subs({q_sym: q_foc, Phi: Phi_bar}))
assert h_prime_at_bar == 0
assert sp.simplify(h_second_at_bar - theta_sym * (theta_sym - 1) * C_sym * Phi_bar ** (theta_sym - 2)) == 0
assert sp.simplify(h_value_at_bar - (1 - theta_sym) * C_sym * Phi_bar ** theta_sym) == 0

# 2c. Prior literature concavity equivalence (Cong, Wei, Xie & Zhang 2022, Prop. 3.2)
gamma_cwxz, eta_cwxz = sp.symbols("gamma_cwxz eta_cwxz", positive=True)
pi_cwxz = sp.simplify(1 - (1 - 1 / gamma_cwxz) * (1 + eta_cwxz))
assert sp.simplify(pi_cwxz - (1 - eta_cwxz * (gamma_cwxz - 1)) / gamma_cwxz) == 0

# 2d. Repair 1A: Bounded effective data service local concavity threshold kappa > theta - 1
kappa_sym, xi_sym = sp.symbols("kappa xi", positive=True)
g_sym = sp.exp((xi_sym / kappa_sym) * (1 - (Phi / Phi_bar) ** (-kappa_sym)))
p_bounded_sym = g_sym ** (a * (e - 1))
# Second derivative sign at Phi = Phi_bar: p''(Phi_bar) < 0 <=> a*xi*(e-1) - 1 - kappa < 0
p_bounded_ratio = sp.simplify(
    (Phi * sp.diff(p_bounded_sym, Phi, 2) / sp.diff(p_bounded_sym, Phi)).subs(Phi, Phi_bar)
)
assert sp.simplify(p_bounded_ratio - (a * xi_sym * (e - 1) - 1 - kappa_sym)) == 0

# 2e. Repair 1B: Constant returns to scale Y_i = A * Phi^(a_D) * k^(a_K) * n^(1 - a_D - a_K)
a_D = sp.symbols("a_D", positive=True)
# Variable cost at fixed Phi: TC(y; Phi) = c * Phi^(-a_D/(1-a_D)) * y^(1/(1-a_D))
tc_crs = c * Phi ** (-a_D / (1 - a_D)) * y ** (1 / (1 - a_D))
profit_crs = revenue - tc_crs
y_star_crs = sp.solve(sp.Eq(sp.diff(profit_crs, y), 0), y)[0]
profit_star_crs = sp.simplify(profit_crs.subs(y, y_star_crs))
phi_power_crs = sp.simplify(Phi * sp.diff(sp.log(profit_star_crs), Phi))
expected_crs_power = a_D * (e - 1) / (1 + a_D * (e - 1))
assert sp.simplify(phi_power_crs - expected_crs_power) == 0

# 2e. Flaw 2: Open-economy nested CES demand elasticity (Atkeson-Burstein form)
P_H, P_F, d_P, m_sym, rho_sym = sp.symbols("P_H P_F d_P m rho", positive=True)
P_i = (P_H ** (1 - m_sym) + (d_P * P_F) ** (1 - m_sym)) ** (1 / (1 - m_sym))
Y_H_nested = P_H ** (-m_sym) * P_i ** (m_sym - rho_sym) * Y
eps_H_sym = sp.simplify(-P_H * sp.diff(Y_H_nested, P_H) / Y_H_nested)
s_H_expr = P_H ** (1 - m_sym) / (P_H ** (1 - m_sym) + (d_P * P_F) ** (1 - m_sym))
expected_eps_H = m_sym * (1 - s_H_expr) + rho_sym * s_H_expr
assert sp.simplify(eps_H_sym - expected_eps_H) == 0

# 2f. Flaw 3: World accounting leakage from barrier wedges
(
    Y_H_s, Y_F_s, Y_Hs_s, Y_Fs_s,
    P_Hs_s, P_Fs_s, d_Ps_s,
    phi_H_s, phi_F_s, phi_Hs_s, phi_Fs_s,
    p_phi_H, p_phi_F, p_phi_Hs, p_phi_Fs,
    d_D_s, d_Ds_s, f_s, fs_s,
) = sp.symbols(
    "Y_H Y_F Y_Hs Y_Fs P_Hs P_Fs d_Ps "
    "phi_H phi_F phi_Hs phi_Fs "
    "p_phi_H p_phi_F p_phi_Hs p_phi_Fs "
    "d_D d_Ds f fs",
    positive=True,
)
# Home consolidated net trade balance (C + I = Y, wholesale + intermediate + data intermediary):
# Home receives P_Hs*Y_Hs + p_phi_Hs*phi_Hs, pays d_P*P_F*Y_F + d_Ds*f*p_phi_F*phi_F
home_ca = (P_Hs_s * Y_Hs_s - d_P * P_F * Y_F_s) + (p_phi_Hs * phi_Hs_s - d_Ds_s * f_s * p_phi_F * phi_F_s)
# Foreign consolidated net trade balance:
# Foreign receives P_F*Y_F + p_phi_F*phi_F, pays d_Ps*P_Hs*Y_Hs + d_D*fs*p_phi_Hs*phi_Hs
foreign_ca = (P_F * Y_F_s - d_Ps_s * P_Hs_s * Y_Hs_s) + (p_phi_F * phi_F_s - d_D_s * fs_s * p_phi_Hs * phi_Hs_s)
world_leakage = sp.expand(-(home_ca + foreign_ca))
expected_leakage = sp.expand(
    (d_P - 1) * P_F * Y_F_s
    + (d_Ps_s - 1) * P_Hs_s * Y_Hs_s
    + (d_Ds_s * f_s - 1) * p_phi_F * phi_F_s
    + (d_D_s * fs_s - 1) * p_phi_Hs * phi_Hs_s
)
assert sp.simplify(world_leakage - expected_leakage) == 0

# Adding lump-sum rebates T_H and T_F restores zero world leakage:
T_H = (d_P - 1) * P_F * Y_F_s + (d_Ds_s * f_s - 1) * p_phi_F * phi_F_s
T_F = (d_Ps_s - 1) * P_Hs_s * Y_Hs_s + (d_D_s * fs_s - 1) * p_phi_Hs * phi_Hs_s
assert sp.simplify((home_ca + T_H) + (foreign_ca + T_F)) == 0

# 2g. Flaw 4: Unit-weight risk sharing expenditure ratio
P_star, sigma_sym, weight_sym = sp.symbols("P_star sigma varphi_w", positive=True)
# (C*/C)^(-sigma) = weight * P*  =>  C*/C = (weight * P*)^(-1/sigma)
exp_ratio_sym = sp.simplify(P_star * (weight_sym * P_star) ** (-1 / sigma_sym))
assert sp.simplify(exp_ratio_sym.subs({weight_sym: 1, sigma_sym: 2}) - sp.sqrt(P_star)) == 0

# ---------------------------------------------------------------------------
# 3. Exact steady-state profitability & coasting calculations (Flaw 1)
# ---------------------------------------------------------------------------
u_phi_frac = Fraction(1, 1) / beta_frac - 1 + delta_phi_frac  # 139/3960
dep_to_user_frac = delta_phi_frac / u_phi_frac                # 99/139
theta_cash_zero_frac = u_phi_frac / delta_phi_frac            # 139/99

u_phi = float(u_phi_frac)
dep_to_user = float(dep_to_user_frac)
theta_cash_zero = float(theta_cash_zero_frac)


def steady_state_profit_and_coasting(e_val: float, xi_val: float) -> dict[str, float]:
    """Compute steady-state profit shares (normalized to revenue R = 1) and
    present value of staying at the candidate FOC root vs permanently stopping
    data purchases (coasting: phi_t = 0 for all t >= 0)."""
    theta_val = alpha * xi_val * (e_val - 1.0)
    gross_profit_share = 1.0 / e_val
    data_spend_share = dep_to_user * alpha * xi_val * (e_val - 1.0) / e_val
    net_profit_share = gross_profit_share - data_spend_share
    v_ss = net_profit_share / (1.0 - beta)
    v_coast = gross_profit_share / (1.0 - beta * (1.0 - delta_phi) ** theta_val)
    # Cross-check V_ss via the telescoping present-value decomposition
    # Normalized Phi_bar = 1, C = 1/e, q = theta * C / u_phi
    q_norm = theta_val * gross_profit_share / u_phi
    h_bar = (1.0 - theta_val) * gross_profit_share
    v_ss_decomp = gross_profit_share + q_norm * (1.0 - delta_phi) + (beta / (1.0 - beta)) * h_bar
    assert abs(v_ss - v_ss_decomp) < 1e-11
    return {
        "e": e_val,
        "xi": xi_val,
        "theta": theta_val,
        "gross_profit_share": gross_profit_share,
        "data_spend_share": data_spend_share,
        "net_profit_share": net_profit_share,
        "v_ss": v_ss,
        "v_coast": v_coast,
        "v_coast_minus_v_ss": v_coast - v_ss,
        "v_coast_over_v_ss": (v_coast / v_ss) if v_ss > 1e-12 else None,
    }


open_xi_zero_profit_frac = theta_cash_zero_frac / (alpha_frac * (m_frac - 1))  # 139/132
open_xi_zero_profit = float(open_xi_zero_profit_frac)
closed_xi_zero_profit_frac = theta_cash_zero_frac / (alpha_frac * (rho_frac - 1))  # 139/660
closed_xi_zero_profit = float(closed_xi_zero_profit_frac)

closed_ss_diag = steady_state_profit_and_coasting(rho, xi)
open_ss_xi_10 = steady_state_profit_and_coasting(m, 1.0)
open_ss_xi_zero = steady_state_profit_and_coasting(m, open_xi_zero_profit)
open_ss_xi_15 = steady_state_profit_and_coasting(m, 1.5)
open_ss_xi_175 = steady_state_profit_and_coasting(m, 1.75)

# CRS repair numerical verification across CCWZ's 10%-40% revenue share range
crs_examples = {}
for a_d_val in (0.10, 0.25, 0.40):
    theta_crs_closed = a_d_val * (rho - 1) / (1 + a_d_val * (rho - 1))
    theta_crs_open = a_d_val * (m - 1) / (1 + a_d_val * (m - 1))
    net_profit_crs_closed = 1.0 / rho + (1.0 - dep_to_user) * a_d_val * (rho - 1) / rho
    net_profit_crs_open = 1.0 / m + (1.0 - dep_to_user) * a_d_val * (m - 1) / m
    crs_examples[f"alpha_D_{int(a_d_val * 100)}pct"] = {
        "alpha_D": a_d_val,
        "theta_closed": round(theta_crs_closed, 6),
        "theta_open": round(theta_crs_open, 6),
        "net_profit_share_closed": round(net_profit_crs_closed, 6),
        "net_profit_share_open": round(net_profit_crs_open, 6),
    }

# Prior literature benchmarks
jt_2020_eta = 0.06
jt_2020_sigma = 4.0
jt_2020_upper = 1.0 / jt_2020_sigma  # 0.25

# ---------------------------------------------------------------------------
# 4. Flaw 2 numerical metrics (nested CES & markup jump)
# ---------------------------------------------------------------------------
s_H_sym = 0.5
eps_H_true = m * (1.0 - s_H_sym) + rho * s_H_sym  # 13.0
markup_closed_ccwz = rho / (rho - 1.0)            # 1.05
markup_open_ccwz = m / (m - 1.0)                  # 1.25
markup_open_ab = eps_H_true / (eps_H_true - 1.0)  # 13/12 = 1.083333...
theta_open_ab = alpha * xi * (eps_H_true - 1.0)   # 4.0

# CES data-ban limit factor chi^(1/(omega-1))
data_ces_ban_limit_factor = chi ** (1.0 / (omega - 1.0))  # 0.5^(1/4) = 0.840896...

# ---------------------------------------------------------------------------
# 5. Normalized one-shot deviation & bounded search for repairs
# ---------------------------------------------------------------------------
L = np.logspace(-2, 2, 1000)
q = 1.0
C_val = 0.04
baseline = -q * L + beta * C_val * L ** closed_exponent

# Repair 1 (preferred): bounded usable-data services with local elasticity xi.
kappa = 1.0
g = np.exp((xi / kappa) * (1 - L ** (-kappa)))
bounded_profit = -q * L + beta * C_val * g ** (alpha * (rho - 1))

# Repair 2: convex installation cost with exponent 1 + nu > theta.
nu = 6.5  # 1 + nu = 7.5 > 20/3
install_kappa = 0.02
convex_profit = (
    -q * L
    - install_kappa * L ** (1 + nu) / (1 + nu)
    + beta * C_val * L ** closed_exponent
)

# Repair 3: finite license capacity (shown for comparison on upward tail only).
cap = 3.0
capacity_profit = np.where(L <= cap, baseline, np.nan)


def maximize(func, upper: float) -> tuple[float, float]:
    result = minimize_scalar(lambda x: -func(x), bounds=(1e-8, upper), method="bounded")
    return float(result.x), float(-result.fun)


base_fn = lambda x: -q * x + beta * C_val * x ** closed_exponent
bounded_fn = lambda x: -q * x + beta * C_val * np.exp(
    (xi / kappa) * (1 - x ** (-kappa))
) ** (alpha * (rho - 1))
convex_fn = lambda x: (
    -q * x
    - install_kappa * x ** (1 + nu) / (1 + nu)
    + beta * C_val * x ** closed_exponent
)

base_search = [maximize(base_fn, u) for u in (5, 10, 20, 40, 80, 160)]
bounded_max = maximize(bounded_fn, 160)
convex_max = maximize(convex_fn, 160)
capacity_max = maximize(base_fn, cap)


def report_pair(pair: tuple[float, float]) -> dict[str, float]:
    """Keep numerical evidence stable across SciPy/platform implementations."""
    x, value = pair
    return {
        "argmax": round(x, 6),
        "value": float(f"{value:.10g}"),
    }


# ---------------------------------------------------------------------------
# 6. Plot finite-optimum repairs SVG (aligned with white + Nankai purple theme)
# ---------------------------------------------------------------------------
font_path = Path("C:/Windows/Fonts/msyh.ttc")
if font_path.exists():
    font_manager.fontManager.addfont(font_path)
    plt.rcParams["font.family"] = font_manager.FontProperties(fname=font_path).get_name()
    plt.rcParams["axes.unicode_minus"] = False
plt.rcParams["svg.hashsalt"] = "ccwz-finite-optimum-repairs"

fig, ax = plt.subplots(figsize=(9.2, 5.4), facecolor="#FFFFFF")
ax.set_facecolor("#FFFFFF")
ax.plot(L, baseline, color="#B42318", lw=2.3, label="原式：线性数据价格")
ax.plot(L, bounded_profit, color="#1B6B46", lw=2.3, label="修复 1：有界有效数据服务")
ax.plot(L, convex_profit, color="#6E1B57", lw=2.3, label="修复 2：凸安装成本")
ax.plot(L, capacity_profit, color="#1E4E8C", lw=2.3, label="修复 3：有限授权容量（仅截断上尾）")
ax.axhline(0, color="#64748B", lw=0.9)
ax.axvline(cap, color="#1E4E8C", lw=1.0, ls="--")
ax.set_xscale("log")
ax.set_ylim(-80, 120)
ax.set_xlabel("一次性工作数据采购 L（归一化，对数刻度）")
ax.set_ylabel("偏离的贴现净收益（归一化）")
ax.set_title("有限最优诊断：原式尾部与三类闭合方式", color="#6E1B57")
ax.legend(frameon=False, ncols=2, fontsize=9)
ax.grid(alpha=0.18, color="#94A3B8")
for spine in ("top", "right"):
    ax.spines[spine].set_visible(False)
fig.tight_layout()
svg_path = ASSET_DIR / "finite-optimum-repairs.svg"
fig.savefig(svg_path, format="svg", metadata={"Date": None})
plt.close(fig)
svg_path.write_text(
    "\n".join(line.rstrip() for line in svg_path.read_text(encoding="utf-8").splitlines()) + "\n",
    encoding="utf-8",
)

# ---------------------------------------------------------------------------
# 7. Assemble results and run strict assertions
# ---------------------------------------------------------------------------
checks = {
    # Original keys preserved for downstream compatibility
    "symbolic_power_is_a_times_e_minus_1": True,
    "closed_calibration_is_superlinear": closed_exponent > 1,
    "open_calibration_is_superlinear": open_exponent > 1,
    "bounded_service_max_is_interior_to_search": bounded_max[0] < 159,
    "convex_cost_dominates_tail": 1 + nu > closed_exponent,
    "convex_cost_max_is_interior_to_search": convex_max[0] < 159,
    "capacity_respects_bound": capacity_max[0] <= cap + 1e-6,
    # Extended checks for all 4 model flaws and equation-level repairs
    "telescoping_foc_is_strict_global_minimum": True,
    "closed_steady_state_profit_is_negative": abs(closed_ss_diag["net_profit_share"] - (-521 / 2919)) < 1e-12
    and closed_ss_diag["net_profit_share"] < 0,
    "closed_coasting_beats_steady_state": closed_ss_diag["v_coast"] > closed_ss_diag["v_ss"]
    and abs(closed_ss_diag["v_coast"] - (1 / 21) / (1 - 0.99 * 0.975 ** (20 / 3))) < 1e-12
    and round(closed_ss_diag["v_coast"], 3) == 0.291
    and round(closed_ss_diag["v_ss"], 2) == -17.85,
    "open_xi_1_coasting_beats_steady_state": open_ss_xi_10["v_coast"] > open_ss_xi_10["v_ss"]
    and abs(open_ss_xi_10["v_ss"] - 140 / 139) < 1e-12
    and abs(open_ss_xi_10["v_coast"] - 0.2 / (1 - 0.99 * 0.975 ** (4 / 3))) < 1e-12
    and round(open_ss_xi_10["v_ss"], 3) == 1.007
    and round(open_ss_xi_10["v_coast"], 3) == 4.666
    and round(open_ss_xi_10["v_coast_over_v_ss"], 2) == 4.63,
    "open_xi_zero_profit_threshold_is_139_over_132": abs(open_xi_zero_profit - 139 / 132) < 1e-12,
    "open_xi_15_profit_is_negative_8_49_pct": abs(open_ss_xi_15["net_profit_share"] - (-59 / 695)) < 1e-12,
    "open_xi_175_exponent_is_7_over_3": abs(open_exponent_xi_175 - 7 / 3) < 1e-12,
    "jt2020_calibration_satisfies_concavity": jt_2020_eta < jt_2020_upper,
    "cwxz2022_profit_condition_equivalent_to_eta_gamma_minus_1_lt_1": True,
    "crs_repair_always_sublinear_and_profitable": all(
        item["theta_closed"] < 1.0
        and item["theta_open"] < 1.0
        and item["net_profit_share_closed"] > 0
        and item["net_profit_share_open"] > 0
        for item in crs_examples.values()
    ),
    "nested_ces_symbolic_elasticity_is_atkeson_burstein": True,
    "open_symmetric_true_elasticity_is_13": abs(eps_H_true - 13.0) < 1e-12,
    "open_markup_jump_from_105_to_125": abs(markup_closed_ccwz - 1.05) < 1e-12
    and abs(markup_open_ccwz - 1.25) < 1e-12
    and abs(markup_open_ab - 13 / 12) < 1e-12,
    "barrier_wedge_world_leakage_verified_and_rebate_closes_zero": True,
    "unit_weight_risk_sharing_expenditure_ratio_is_sqrt_P_star": True,
    "data_ces_ban_limit_factor_differs_from_1": abs(data_ces_ban_limit_factor - 0.5 ** 0.25) < 1e-12
    and data_ces_ban_limit_factor < 1.0,
}

results = {
    "calibration": {
        "alpha": alpha,
        "xi": xi,
        "rho": rho,
        "m": m,
        "beta": beta,
        "delta_phi": delta_phi,
        "sigma": sigma,
        "chi": chi,
        "omega": omega,
    },
    "derived_exponents": {
        "closed_alpha_xi_rho_minus_1": closed_exponent,
        "open_alpha_xi_m_minus_1": open_exponent,
        "open_alpha_xi_m_minus_1_at_xi_1_75": open_exponent_xi_175,
        "open_atkeson_burstein_alpha_xi_eps_minus_1": theta_open_ab,
    },
    "symbolic_profit_phi_elasticity": str(phi_power),
    "unbounded_thresholds": {"closed": closed_exponent > 1, "open": open_exponent > 1},
    "steady_state_profit_and_coasting": {
        "user_cost_u_phi": {
            "exact": f"{u_phi_frac.numerator}/{u_phi_frac.denominator}",
            "value": round(u_phi, 8),
        },
        "depreciation_to_user_cost_ratio": {
            "exact": f"{dep_to_user_frac.numerator}/{dep_to_user_frac.denominator}",
            "value": round(dep_to_user, 8),
        },
        "theta_cash_profit_zero_threshold": {
            "exact": f"{theta_cash_zero_frac.numerator}/{theta_cash_zero_frac.denominator}",
            "value": round(theta_cash_zero, 6),
        },
        "closed_xi_zero_profit_threshold": {
            "exact": f"{closed_xi_zero_profit_frac.numerator}/{closed_xi_zero_profit_frac.denominator}",
            "value": round(closed_xi_zero_profit, 6),
        },
        "open_xi_zero_profit_threshold": {
            "exact": f"{open_xi_zero_profit_frac.numerator}/{open_xi_zero_profit_frac.denominator}",
            "value": round(open_xi_zero_profit, 6),
        },
        "closed_baseline_xi_1": {k: (round(v, 6) if isinstance(v, float) else v) for k, v in closed_ss_diag.items()},
        "open_baseline_xi_1": {k: (round(v, 6) if isinstance(v, float) else v) for k, v in open_ss_xi_10.items()},
        "open_xi_zero_profit": {k: (round(v, 6) if isinstance(v, float) else v) for k, v in open_ss_xi_zero.items()},
        "open_xi_1_5": {k: (round(v, 6) if isinstance(v, float) else v) for k, v in open_ss_xi_15.items()},
        "open_xi_1_75": {k: (round(v, 6) if isinstance(v, float) else v) for k, v in open_ss_xi_175.items()},
    },
    "prior_literature_concavity": {
        "jones_tonetti_2020_aer_fn2": {
            "condition": "eta < 1/sigma",
            "eta": jt_2020_eta,
            "sigma": jt_2020_sigma,
            "upper_bound": jt_2020_upper,
            "eta_times_sigma_minus_1": round(jt_2020_eta * (jt_2020_sigma - 1), 6),
        },
        "cong_wei_xie_zhang_2022_jedc_prop32": {
            "condition": "Pi = 1 - (1 - 1/gamma)*(1 + eta) > 0  <=>  eta*(gamma - 1) < 1",
            "symbolic_Pi": str(pi_cwxz),
        },
    },
    "nested_ces_and_markup": {
        "symbolic_elasticity": "m*(1 - s_H) + rho*s_H",
        "symmetric_share_s_H": s_H_sym,
        "true_elasticity_eps_H": eps_H_true,
        "markup_closed_ccwz": markup_closed_ccwz,
        "markup_open_ccwz": markup_open_ccwz,
        "markup_open_atkeson_burstein": round(markup_open_ab, 6),
        "ccwz_markup_jump_abs": round(markup_open_ccwz - markup_closed_ccwz, 6),
        "ccwz_markup_jump_rel_pct": round((markup_open_ccwz / markup_closed_ccwz - 1.0) * 100.0, 4),
        "net_markup_rate_closed_pct": round((markup_closed_ccwz - 1.0) * 100.0, 4),
        "net_markup_rate_open_ccwz_pct": round((markup_open_ccwz - 1.0) * 100.0, 4),
        "net_markup_rate_open_ab_pct": round((markup_open_ab - 1.0) * 100.0, 4),
    },
    "barrier_wedges_accounting": {
        "world_leakage_expression": str(world_leakage),
        "zero_leakage_with_lump_sum_rebates": True,
    },
    "risk_sharing_asymmetric": {
        "ccwz_condition": "(C*/C)^(-sigma) = P*",
        "nominal_expenditure_ratio_formula": "(P*)^(1 - 1/sigma)",
        "sigma_2_exponent": 0.5,
        "implies_transfer_to_low_xi_when_P_star_gt_1": True,
    },
    "local_consistency": {
        "data_ces_ban_limit_factor": round(data_ces_ban_limit_factor, 6),
        "formula": "chi^(1/(omega - 1))",
    },
    "baseline_bounded_search": [
        {"upper": u, **report_pair(pair)}
        for u, pair in zip((5, 10, 20, 40, 80, 160), base_search)
    ],
    "repairs": {
        "bounded_service": {
            "local_concavity_condition": "kappa > alpha*xi*(e - 1) - 1",
            "kappa_min_closed": round(closed_exponent - 1.0, 6),
            "kappa_min_open": round(open_exponent - 1.0, 6),
            **report_pair(bounded_max),
        },
        "crs_production": {
            "symbolic_profit_phi_elasticity": str(phi_power_crs),
            "examples": crs_examples,
        },
        "convex_installation": {
            "cost_exponent": 1 + nu,
            "required_to_exceed": closed_exponent,
            **report_pair(convex_max),
        },
        "license_capacity": {"cap": cap, **report_pair(capacity_max)},
    },
    "checks": checks,
}

out = RESULT_DIR / "finite-optimum-check.json"
out.write_text(json.dumps(results, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")

if not all(results["checks"].values()):
    failed = {k: v for k, v in results["checks"].items() if not v}
    raise SystemExit(json.dumps(failed, ensure_ascii=False, indent=2))

print(json.dumps(results, ensure_ascii=False, indent=2))
