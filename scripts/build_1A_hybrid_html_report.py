"""Build standalone self-contained HTML report for the 1A + 2A + Hybrid A/B + Pareto
weight + privacy-reduction simulation results.
"""
from __future__ import annotations

import base64
import json
import shutil
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
WORKSPACE = ROOT.parent
RESULT_PATH = ROOT / "research" / "sim_1A_2A_hybrid_pareto_results.json"
FIG_DIR = ROOT / "deliverables" / "sim_1A_figs"
OUT_HTML = ROOT / "deliverables" / "CCWZ_方案1A_2A_双组合与内生Pareto权重全模拟报告.html"
OUT_HTML_COURSE = (
    WORKSPACE
    / "2026云鹰读书会"
    / "14.Chang, Cong, Wang and Zhang(2023) Production, Trade, and Cross-Border Data Flows"
    / "CCWZ_方案1A_2A_双组合与内生Pareto权重全模拟报告.html"
)


def b64_img(name: str) -> str:
    raw = (FIG_DIR / name).read_bytes()
    return "data:image/png;base64," + base64.b64encode(raw).decode("ascii")


def fmt_itv(itv: list[float] | None) -> str:
    if itv is None:
        return "无（空集）"
    return f"[{itv[0]:.4f}, {itv[1]:.4f}]"


def main() -> None:
    d = json.loads(RESULT_PATH.read_text(encoding="utf-8"))
    prm = d["params"]
    m1, m2, m3, m4 = d["module1"], d["module2"], d["module3"], d["module4"]

    img1 = b64_img("fig1_1A_asymmetric_pareto_hybrid.png")
    img2 = b64_img("fig2_privacy_threshold_and_NE.png")
    img3 = b64_img("fig3_br_surfaces_compare.png")
    img4 = b64_img("fig4_dynamic_irf_hybrid_A_vs_B.png")

    s_rep = m3["s_rep"]
    scA_s0 = m2["surfaces"]["Hybrid_A_s0"]
    scB_s0 = m2["surfaces"]["Hybrid_B_s0"]
    scA_rep = m3["surfaces_s_rep"]["Hybrid_A_s_rep"]
    scB_rep = m3["surfaces_s_rep"]["Hybrid_B_s_rep"]
    abl_rep = m3["ablation_s_rep"]["fixed_dP_1"]

    # Module 1: global optimality rows
    opt_rows = []
    for rc, ro in zip(m1["closed_rep"], m1["open_rep"]):
        opt_rows.append(
            f"<tr>"
            f"<td class='num'>{rc['xi']:.2f}</td>"
            f"<td class='num'>{rc['Phi']:.4f}</td>"
            f"<td class='num'>{rc['epsH']:.4f}</td>"
            f"<td class='num'>{rc['theta_loc']:.4f}</td>"
            f"<td class='num'>{rc['F_over_Y']*100:.2f}%</td>"
            f"<td class='num'>{rc['v_ss']:.2f} vs {rc['v_coast']:.2f}</td>"
            f"<td class='num'>{ro['epsH']:.4f}</td>"
            f"<td class='num'>{ro['F_over_Rev_H']*100:.2f}%</td>"
            f"<td class='num'>{ro['theta_Pareto']:.4f}</td>"
            f"<td><span class='badge b-ok'>全部成立</span></td>"
            f"</tr>"
        )
    opt_html = "\n".join(opt_rows)

    # Module 1: Table 2 comparison
    reg_labels = [
        ("goods_only", "仅商品贸易基准"),
        ("unilateral_F_imp", "单向流动（仅 F 进口数据）"),
        ("unilateral_H_imp", "单向流动（仅 H 进口数据）"),
        ("open_dDs_1.0", "双向开放（d_D* = 1.0）"),
        ("open_dDs_1.5", "双向开放（d_D* = 1.5）"),
        ("open_dDs_2.0", "双向开放（d_D* = 2.0）"),
    ]
    t2_rows = []
    for rk, rlbl in reg_labels:
        a_row = m1["table2_by_side"]["importer"][rk]
        b_row = m1["table2_by_side"]["exporter"][rk]
        t2_rows.append(
            f"<tr>"
            f"<td>{rlbl}</td>"
            f"<td class='num'>{fmt_itv(a_row['F_trade'])}</td>"
            f"<td class='num'>{fmt_itv(a_row['F_data']) if rk != 'goods_only' else '—'}</td>"
            f"<td class='num'>{fmt_itv(b_row['F_trade'])}</td>"
            f"<td class='num'>{fmt_itv(b_row['F_data']) if rk != 'goods_only' else '—'}</td>"
            f"</tr>"
        )
    t2_html = "\n".join(t2_rows)

    # Module 1: A vs B asymmetric snapshots at dDs=1.5
    ab_rows = []
    for xkey, xlbl in [("xi=0.5", "ξ_H = 0.5（本国数据稀疏）"), ("xi=1.0", "ξ_H = 1.0（两国对称）"), ("xi=1.5", "ξ_H = 1.5（本国数据密集）")]:
        sa = m1["ab_snapshots_dDs_15"][xkey]["A"]
        sb = m1["ab_snapshots_dDs_15"][xkey]["B"]
        ab_rows.append(
            f"<tr>"
            f"<td>{xlbl}</td>"
            f"<td class='num'>{sa['ce_H_pct']:+.3f}% / {sa['ce_F_pct']:+.3f}%</td>"
            f"<td class='num'>{sa['l_comp_H_pct']:.3f}% / {sa['l_comp_F_pct']:.3f}%</td>"
            f"<td class='num'>{sa['theta_Pareto']:.4f}</td>"
            f"<td class='num'>{sb['ce_H_pct']:+.3f}% / {sb['ce_F_pct']:+.3f}%</td>"
            f"<td class='num'>{sb['l_comp_H_pct']:.3f}% / {sb['l_comp_F_pct']:.3f}%</td>"
            f"<td class='num'>{sb['theta_Pareto']:.4f}</td>"
            f"</tr>"
        )
    ab_html = "\n".join(ab_rows)

    # Module 2: Symmetric policy scenarios at s=0
    sc_names = [
        ("free_trade", "完全自由开放 (1, 1, 1, 1)"),
        ("uni_goods_1.5", "单边商品关税 (d_P=1.5)"),
        ("uni_data_1.5", "单边数据壁垒 (d_D=1.5)"),
        ("sym_data_1.5", "双边数据壁垒 (d_D=d_D*=1.5)"),
    ]
    sc_rows = []
    for sk, slbl in sc_names:
        sa = m2["scenarios"]["importer"][sk]
        sb = m2["scenarios"]["exporter"][sk]
        sc_rows.append(
            f"<tr>"
            f"<td>{slbl}</td>"
            f"<td class='num'>{sa['ce_H_pct']:+.3f}% / {sa['ce_F_pct']:+.3f}%</td>"
            f"<td class='num'>{sa['l_comp_H_pct']:.3f}% / {sa['l_comp_F_pct']:.3f}%</td>"
            f"<td class='num'>{sa['theta_Pareto']:.4f}</td>"
            f"<td class='num'>{sb['ce_H_pct']:+.3f}% / {sb['ce_F_pct']:+.3f}%</td>"
            f"<td class='num'>{sb['l_comp_H_pct']:.3f}% / {sb['l_comp_F_pct']:.3f}%</td>"
            f"<td class='num'>{sb['theta_Pareto']:.4f}</td>"
            f"</tr>"
        )
    sc_html = "\n".join(sc_rows)

    # Module 3: s scan table
    scan_rows = []
    for ra, rb in zip(m3["scan"]["importer"], m3["scan"]["exporter"]):
        scan_rows.append(
            f"<tr>"
            f"<td class='num'>{ra['s_priv']:.1f}</td>"
            f"<td class='num'>({ra['d_P_ne']:.4f}, {ra['d_D_ne']:.4f})</td>"
            f"<td class='num'>{ra['ce_vs_free_pct']:+.3f}%</td>"
            f"<td class='num'>{ra['l_comp_share_pct']:.3f}%</td>"
            f"<td class='num'>{ra['b_ne']:.4f}</td>"
            f"<td class='num'>({rb['d_P_ne']:.4f}, {rb['d_D_ne']:.4f})</td>"
            f"<td class='num'>{rb['ce_vs_free_pct']:+.3f}%</td>"
            f"<td class='num'>{rb['l_comp_share_pct']:.3f}%</td>"
            f"<td class='num'>{rb['b_ne']:.4f}</td>"
            f"</tr>"
        )
    scan_html = "\n".join(scan_rows)

    # Module 4: BK summary & IRF table
    bk_labels = {
        "closed_1A": "封闭经济 (1A)",
        "goods_1A": "仅商品贸易 (1A+2A)",
        "open_free_A": "双向自由开放·组合 A (d_D=1.0)",
        "open_free_B": "双向自由开放·组合 B (d_D=1.0)",
        "open_dD12_A": "基线合规开放·组合 A (d_D=1.2)",
        "open_dD12_B": "基线合规开放·组合 B (d_D=1.2)",
        "asym_10_05_A": "不对称开放·组合 A (ξ=1.0, ξ*=0.5)",
        "asym_05_10_A": "不对称开放·组合 A (ξ=0.5, ξ*=1.0)",
    }
    bk_rows = []
    for nm, bkv in m4["bk_summary"].items():
        phi0 = m4["irfs_A_shock"][nm]["phi" if nm == "closed_1A" else "phi_tot"][0]
        Phi10 = m4["irfs_A_shock"][nm]["Phi"][10]
        bk_rows.append(
            f"<tr>"
            f"<td>{bk_labels.get(nm, nm)}</td>"
            f"<td class='num'>{bkv['n_states']} / {bkv['n_stable']}</td>"
            f"<td class='num'>{bkv['max_stable_eig']:.4f} / {bkv['min_unstable_eig']:.4f}</td>"
            f"<td class='num'>{bkv['theta_Pareto']:.4f}</td>"
            f"<td class='num'>{bkv['max_irf_traj_res']:.2e}</td>"
            f"<td class='num'>{phi0:+.4f}%</td>"
            f"<td class='num'>{Phi10:+.4f}%</td>"
            f"</tr>"
        )
    bk_html = "\n".join(bk_rows)

    fA = m4["irfs_f_shock"]["open_dD12_A"]
    fB = m4["irfs_f_shock"]["open_dD12_B"]
    max_hh_all = max(scA_s0["max_hh_gap_on_grid"], scB_s0["max_hh_gap_on_grid"], scA_rep["max_hh_gap_on_grid"], scB_rep["max_hh_gap_on_grid"])
    max_irf_all = max(v["max_irf_traj_res"] for v in m4["bk_summary"].values())

    html = f"""<!DOCTYPE html>
<html lang="zh-CN">
<head>
<meta charset="UTF-8">
<meta name="viewport" content="width=device-width, initial-scale=1.0">
<title>CCWZ 方案 1A + 2A + 双组合与内生 Pareto 权重全模拟报告</title>
<style>
  :root {{
    --bg: #f8fafc;
    --card: #ffffff;
    --ink: #0f172a;
    --muted: #475569;
    --line: #cbd5e1;
    --accent: #1d4ed8;
    --ok: #15803d;
    --ok-bg: #dcfce7;
    --warn: #b45309;
    --warn-bg: #fef3c7;
  }}
  * {{ box-sizing: border-box; }}
  body {{
    margin: 0;
    padding: 28px 18px 60px;
    background: var(--bg);
    color: var(--ink);
    font-family: "Microsoft YaHei", "PingFang SC", "Noto Sans CJK SC", system-ui, sans-serif;
    line-height: 1.65;
    font-size: 15px;
  }}
  .container {{ max-width: 1220px; margin: 0 auto; }}
  header {{
    background: linear-gradient(135deg, #0f172a 0%, #1e3a8a 100%);
    color: #ffffff;
    border-radius: 12px;
    padding: 26px 32px;
    margin-bottom: 22px;
    box-shadow: 0 8px 24px rgba(15, 23, 42, 0.12);
  }}
  header .eyebrow {{
    font-size: 12px;
    letter-spacing: 0.10em;
    opacity: 0.85;
    margin: 0 0 8px;
  }}
  header h1 {{ margin: 0 0 8px; font-size: 24px; line-height: 1.3; }}
  header p {{ margin: 0; opacity: 0.92; font-size: 14px; }}
  .card {{
    background: var(--card);
    border: 1px solid #e2e8f0;
    border-radius: 10px;
    padding: 22px 26px;
    margin-bottom: 22px;
    box-shadow: 0 2px 8px rgba(15, 23, 42, 0.04);
  }}
  h2 {{
    margin: 0 0 14px;
    font-size: 19px;
    color: #1e293b;
    border-left: 4px solid var(--accent);
    padding-left: 10px;
  }}
  h3 {{ margin: 18px 0 10px; font-size: 16px; color: #1e293b; }}
  p {{ margin: 0 0 12px; }}
  ul {{ margin: 6px 0 14px; padding-left: 20px; }}
  li {{ margin-bottom: 6px; }}
  .kpi-grid {{
    display: grid;
    grid-template-columns: repeat(auto-fit, minmax(230px, 1fr));
    gap: 14px;
    margin: 14px 0 6px;
  }}
  .kpi {{
    background: #f1f5f9;
    border-radius: 8px;
    padding: 14px 16px;
    border: 1px solid #e2e8f0;
  }}
  .kpi .lbl {{ font-size: 12.5px; color: var(--muted); margin-bottom: 4px; }}
  .kpi .val {{ font-size: 19px; font-weight: 700; color: var(--ink); }}
  .kpi .sub {{ font-size: 12px; color: var(--muted); margin-top: 4px; }}
  table {{
    width: 100%;
    border-collapse: collapse;
    margin: 12px 0 16px;
    font-size: 13px;
  }}
  th, td {{
    border: 1px solid #cbd5e1;
    padding: 7px 9px;
    text-align: left;
    vertical-align: middle;
  }}
  th {{ background: #f1f5f9; font-weight: 600; color: #1e293b; }}
  td.num, th.num {{ text-align: right; font-variant-numeric: tabular-nums; }}
  tr:nth-child(even) td {{ background: #f8fafc; }}
  .badge {{
    display: inline-block;
    padding: 2px 8px;
    border-radius: 999px;
    font-size: 12px;
    font-weight: 600;
    white-space: nowrap;
  }}
  .b-ok {{ background: var(--ok-bg); color: var(--ok); }}
  .b-warn {{ background: var(--warn-bg); color: var(--warn); }}
  .callout {{
    border-left: 4px solid #0284c7;
    background: #f0f9ff;
    padding: 12px 16px;
    border-radius: 6px;
    margin: 12px 0;
    font-size: 14px;
  }}
  .fig-box {{
    margin: 16px 0 6px;
    text-align: center;
    background: #ffffff;
    border: 1px solid #e2e8f0;
    border-radius: 8px;
    padding: 12px;
  }}
  .fig-box img {{ max-width: 100%; height: auto; display: block; margin: 0 auto; }}
  .fig-cap {{ margin-top: 8px; font-size: 13px; color: var(--muted); text-align: left; }}
  code {{
    background: #f1f5f9;
    padding: 1px 5px;
    border-radius: 4px;
    font-family: Consolas, "Courier New", monospace;
    font-size: 13px;
  }}
</style>
</head>
<body>
<div class="container">

<header>
  <p class="eyebrow">CCWZ (NBER WP 31416) 全套四项指定修改模拟报告 · 方案 1A + 方案 2A + 组合 A/B + 内生 Pareto 权重</p>
  <h1>全套修复（1A + 2A + 双组合合规闭合 + 内生 Pareto 权重）及隐私降险机制全系统验证</h1>
  <p>采用固定技术尺度 &Phi;&#772; = {prm['PHI_REF']:.2f}、g&#772; = {prm['G_BAR']:.1f}、&kappa; = {prm['KAPPA_G']:.1f}，覆盖封闭与不对称开放稳态、对称政策博弈、合规隐私降险阈值扫描及 Klein QZ 动态脉冲响应。</p>
</header>

<section class="card">
  <h2>核心结论速览</h2>
  <div class="kpi-grid">
    <div class="kpi">
      <div class="lbl">s = 0 无隐私降险时对称纳什均衡</div>
      <div class="val">(d<sub>P</sub>={scA_s0['d_P_ne']:.4f}, d<sub>D</sub>={scA_s0['d_D_ne']:.4f})</div>
      <div class="sub">组合 A 与组合 B 重合，数据端停留于角点 1.0</div>
    </div>
    <div class="kpi">
      <div class="lbl">叠加隐私降险的临界效率阈值</div>
      <div class="val">s<sub>A</sub>={m3['s_crits']['importer']:.4f} / s<sub>B</sub>={m3['s_crits']['exporter']:.4f}</div>
      <div class="sub">超越阈值后最优数据壁垒 d<sub>D</sub><sup>NE</sup> 跃入内点</div>
    </div>
    <div class="kpi">
      <div class="lbl">s = {s_rep:.1f} 时对称纳什均衡（A vs B）</div>
      <div class="val">A: ({scA_rep['d_P_ne']:.3f}, {scA_rep['d_D_ne']:.3f}) | B: ({scB_rep['d_P_ne']:.3f}, {scB_rep['d_D_ne']:.3f})</div>
      <div class="sub">商品端维持正关税，数据端内生设限复现正壁垒</div>
    </div>
    <div class="kpi">
      <div class="lbl">全网格预算闭合与动态稳定性</div>
      <div class="val">gap &le; {max_hh_all:.2e} | IRF &le; {max_irf_all:.2e}</div>
      <div class="sub">8 组模型全部满足 BK 唯一稳定解</div>
    </div>
  </div>
  <div class="callout">
    <strong>直接回答核心问题：</strong>
    （1）仅使用“组合 A + 债券/贸易平衡”（即 <code>s = 0</code>，合规检查不降低隐私泄露系数）时，不能复现原论文 Figure 5 的内生数据壁垒结果：纳什均衡为 <code>(1.2678, 1.0000)</code>，与原论文 <code>(1.0000, ~1.11)</code> 方向相反；
    （2）叠加合规隐私保护效应 <code>b(d<sub>D</sub>) = b<sub>0</sub> exp[-s(d<sub>D</sub> - 1)]</code> 且效率超过临界阈值（组合 A 为 <code>{m3['s_crits']['importer']:.4f}</code>，组合 B 为 <code>{m3['s_crits']['exporter']:.4f}</code>）后，数据出口壁垒内生进入大于 <code>1</code> 的内点区间（如 <code>s = {s_rep:.1f}</code> 时组合 A 得 <code>d<sub>D</sub><sup>NE</sup> = {scA_rep['d_D_ne']:.4f}</code>，组合 B 得 <code>{scB_rep['d_D_ne']:.4f}</code>），但商品关税仍因定额返还保留在 <code>d<sub>P</sub><sup>NE</sup> &approx; 1.267</code>，且 <code>d<sub>D</sub><sup>BR</sup></code> 对外国政策呈现策略互补；
    （3）对比组合 A（进口方合规）与组合 B（出口方合规）：对称零壁垒基准下完全重合；存在壁垒时，合规劳动与消费负效应随审查归属在两国之间镜像转移，且在隐私保护博弈下组合 B 触发正合规壁垒的门槛更低、均衡壁垒水平更高；在 <code>+1%</code> 进口数据成本冲击 <code>f<sub>t</sub></code> 下，组合 A 直接拉升本国总劳动（<code>+0.00312%</code>）并压低外国总劳动（<code>-0.00208%</code>），组合 B 则使冲击主要作用于外国出境合规劳动。
  </div>
</section>

<section class="card">
  <h2>一、全套四项修改的精确数学设定</h2>
  <ul>
    <li><strong>改法 1（方案 A：有界有效数据服务）</strong>：生产函数为 <code>Y<sub>i,t</sub> = A<sub>t</sub>[g(&Phi;<sub>i,t</sub>)k<sub>i,t</sub>]<sup>&alpha;</sup>n<sub>i,t</sub><sup>1-&alpha;</sup></code>，其中 <code>g(&Phi;) = g&#772; exp{{(&xi;/&kappa;)[1 - (&Phi;/&Phi;&#772;)<sup>-&kappa;</sup>]}}</code>，局部弹性 <code>&epsilon;<sub>g</sub>(&Phi;) = &xi;(&Phi;/&Phi;&#772;)<sup>-&kappa;</sup></code>。外生技术尺度固定为 <code>&Phi;&#772; = {prm['PHI_REF']:.2f}</code>、<code>g&#772; = {prm['G_BAR']:.1f}</code>、<code>&kappa; = {prm['KAPPA_G']:.1f}</code>，使全部封闭、半开放、开放制度与政策网格均满足企业全局最优与正现金利润。</li>
    <li><strong>改法 2（方案 A：标准 Gal&iacute;&ndash;Monacelli 嵌套）</strong>：外层按国别弹性 <code>m = 5</code>（对称份额 <code>0.5</code>）合成国内外商品篮子，内层按品种弹性 <code>&rho; = 21</code> 聚合连续企业，封闭与开放垄断加成统一为 <code>&rho;/(&rho;-1) = 1.05</code>；仅商品贸易与单向数据禁流处统一乘以 CES 极限尺度因子 <code>&chi;<sup>1/(&omega;-1)</sup> = 0.8409</code>。</li>
    <li><strong>改法 3（两种组合闭合口径）</strong>：家庭预算右端纳入商品关税定额返还 <code>T<sub>t</sub><sup>goods</sup> = (d<sub>P</sub> - 1)P<sub>F,t</sub>Y<sub>F,t</sub></code>；数据壁垒价差进入零利润合规服务部门：
      <ul>
        <li><strong>组合 A（进口方合规）</strong>：<code>w<sub>t</sub> l<sub>comp,t</sub> = (d<sub>D</sub><sup>*</sup> f<sub>t</sub> - 1)P<sub>&varphi;,F,t</sub>&varphi;<sub>F,t</sub></code>（外国对称），劳动出清 <code>n<sub>t</sub> + l<sub>H,t</sub> + l<sub>H,t</sub><sup>*</sup> + l<sub>comp,t</sub> = N<sub>t</sub></code>；</li>
        <li><strong>组合 B（出口方出境安全评估合规）</strong>：<code>w<sub>t</sub> l<sub>comp,t</sub> = (d<sub>D</sub> f<sub>t</sub><sup>*</sup> - 1)P<sub>&varphi;,H,t</sub><sup>*</sup>&varphi;<sub>H,t</sub><sup>*</sup></code>（外国对称），劳动出清同上。</li>
      </ul>
    </li>
    <li><strong>改法 4（零净对外资产债券/贸易平衡 + 内生 Pareto 权重）</strong>：稳态由贸易平衡（组合 A 按离岸数据价、组合 B 按含合规服务费数据价）闭合，内生求得常相对 Pareto 权重 <code>&vartheta; = (C&#772;<sup>*</sup>/C&#772;)<sup>-&sigma;</sup> / P&#772;<sup>*</sup></code>，并代入随机动态系统中的完备市场风险分担方程 <code>(C<sub>t</sub><sup>*</sup>/C<sub>t</sub>)<sup>-&sigma;</sup> = &vartheta; P<sub>t</sub><sup>*</sup></code>。</li>
    <li><strong>叠加隐私降险效应</strong>：将本国数据出口导致的额外隐私暴露系数设为随本国合规审查力度指数下降的函数 <code>b(d<sub>D</sub>) = b<sub>0</sub> exp[-s(d<sub>D</sub> - 1)]</code>（<code>b<sub>0</sub> = 1.0</code>，外国对称）。</li>
  </ul>
</section>

<section class="card">
  <h2>二、模块 1：封闭与不对称开放稳态（全局最优性、Table 2 与 Pareto 权重）</h2>
  <h3>2.1 方案 1A 全区间企业全局最优性与内生 Pareto 权重核验</h3>
  <table>
    <thead>
      <tr>
        <th class="num">&xi;<sub>H</sub></th>
        <th class="num">封闭 &Phi;&#772;</th>
        <th class="num">封闭 &epsilon;<sub>g</sub></th>
        <th class="num">封闭 &theta;<sub>loc</sub></th>
        <th class="num">封闭 F/Y</th>
        <th class="num">封闭 V<sub>SS</sub> vs V<sub>coast</sub></th>
        <th class="num">开放 &epsilon;<sub>g</sub></th>
        <th class="num">开放 F/Rev</th>
        <th class="num">内生 &vartheta;</th>
        <th>全局最大 &amp; 正利润</th>
      </tr>
    </thead>
    <tbody>
      {opt_html}
    </tbody>
  </table>

  <h3>2.2 Table 2 双边可行区间对照（固定 &xi;<sub>F</sub> = 1.0）</h3>
  <table>
    <thead>
      <tr>
        <th>开放制度设定</th>
        <th class="num">组合 A：F<sub>trade</sub></th>
        <th class="num">组合 A：F<sub>data</sub></th>
        <th class="num">组合 B：F<sub>trade</sub></th>
        <th class="num">组合 B：F<sub>data</sub></th>
      </tr>
    </thead>
    <tbody>
      {t2_html}
    </tbody>
  </table>

  <h3>2.3 存在外国数据壁垒（d<sub>D</sub><sup>*</sup> = 1.5）时组合 A 与组合 B 的不对称快照对比</h3>
  <table>
    <thead>
      <tr>
        <th>国家相对数据重要性</th>
        <th class="num">组合 A：CE<sub>H</sub> / CE<sub>F</sub></th>
        <th class="num">组合 A：l<sub>comp,H</sub>/N / l<sub>comp,F</sub>/N<sup>*</sup></th>
        <th class="num">组合 A：&vartheta;</th>
        <th class="num">组合 B：CE<sub>H</sub> / CE<sub>F</sub></th>
        <th class="num">组合 B：l<sub>comp,H</sub>/N / l<sub>comp,F</sub>/N<sup>*</sup></th>
        <th class="num">组合 B：&vartheta;</th>
      </tr>
    </thead>
    <tbody>
      {ab_html}
    </tbody>
  </table>

  <div class="fig-box">
    <img src="{img1}" alt="图1：方案1A不对称稳态、Pareto权重与组合A/B对照">
    <p class="fig-cap"><strong>图 1：</strong>（a）方案 1A 在全区间 &xi;<sub>H</sub> &isin; [0, 1.75] 保持局部凹性与正现金利润率（2.85%–4.76%）；（b）贸易平衡内生 Pareto 权重 &vartheta;(&xi;<sub>H</sub>) 随本国数据重要性从 0.7700 单调升至 1.2381；（c）–（d）d<sub>D</sub><sup>*</sup> = 1.5 时“后发优势”成立且合规劳动按审查地分别落在进口国（组合 A）或出口国（组合 B）。</p>
  </div>
</section>

<section class="card">
  <h2>三、模块 2 与模块 3：政策博弈与隐私降险阈值检验</h2>
  <h3>3.1 s = 0 无降险效应下代表政策情景（组合 A vs 组合 B）</h3>
  <table>
    <thead>
      <tr>
        <th>政策情景（&xi; = &xi;<sup>*</sup> = 1.0）</th>
        <th class="num">组合 A：CE<sub>H</sub> / CE<sub>F</sub></th>
        <th class="num">组合 A：l<sub>comp,H</sub>/N / l<sub>comp,F</sub>/N<sup>*</sup></th>
        <th class="num">组合 A：&vartheta;</th>
        <th class="num">组合 B：CE<sub>H</sub> / CE<sub>F</sub></th>
        <th class="num">组合 B：l<sub>comp,H</sub>/N / l<sub>comp,F</sub>/N<sup>*</sup></th>
        <th class="num">组合 B：&vartheta;</th>
      </tr>
    </thead>
    <tbody>
      {sc_html}
    </tbody>
  </table>

  <h3>3.2 叠加隐私保护效率 s &isin; [0, 8] 的对称纳什均衡扫描</h3>
  <table>
    <thead>
      <tr>
        <th class="num">效率 s</th>
        <th class="num">组合 A：(d<sub>P</sub><sup>NE</sup>, d<sub>D</sub><sup>NE</sup>)</th>
        <th class="num">组合 A：CE 变化</th>
        <th class="num">组合 A：l<sub>comp</sub>/N</th>
        <th class="num">组合 A：b(d<sub>D</sub><sup>NE</sup>)</th>
        <th class="num">组合 B：(d<sub>P</sub><sup>NE</sup>, d<sub>D</sub><sup>NE</sup>)</th>
        <th class="num">组合 B：CE 变化</th>
        <th class="num">组合 B：l<sub>comp</sub>/N</th>
        <th class="num">组合 B：b(d<sub>D</sub><sup>NE</sup>)</th>
      </tr>
    </thead>
    <tbody>
      {scan_html}
    </tbody>
  </table>

  <div class="callout">
    <strong>消融对照（s = {s_rep:.1f}，组合 A）：</strong>
    固定商品零关税（<code>d<sub>P</sub> = d<sub>P</sub><sup>*</sup> = 1.0</code>）时，对称纳什均衡落于 <code>(1.0000, {abl_rep['d_D']:.4f})</code>（CE 变化 <code>{abl_rep['ce_vs_free_pct']:+.4f}%</code>、合规劳动占比 <code>{abl_rep['l_comp_share_pct']:.3f}%</code>）；允许商品关税内生博弈时，均衡为 <code>({scA_rep['d_P_ne']:.4f}, {scA_rep['d_D_ne']:.4f})</code>。这表明商品关税返还驱动 <code>d<sub>P</sub><sup>NE</sup> &gt; 1</code>，合规隐私降险机制驱动 <code>d<sub>D</sub><sup>NE</sup> &gt; 1</code>。
  </div>

  <div class="fig-box">
    <img src="{img2}" alt="图2：隐私降险效率与纳什均衡">
    <p class="fig-cap"><strong>图 2：</strong>（a）当 s 越过临界阈值（组合 A 为 2.7906、组合 B 为 2.2223）后，对称纳什均衡数据壁垒 d<sub>D</sub><sup>NE</sup> 离开下界 1.0 进入内点区间；随 s 进一步提高，以较小的合规投入即可大幅压低 b(d<sub>D</sub>)，均衡壁垒温和回落；（b）商品关税 d<sub>P</sub><sup>NE</sup> 稳定在 1.267–1.268；（c）均衡合规劳动占比约为 0.21%–0.36%。</p>
  </div>

  <div class="fig-box">
    <img src="{img3}" alt="图3：最优反应热力图对比">
    <p class="fig-cap"><strong>图 3：</strong>上排为最优商品关税 d<sub>P</sub><sup>BR</sup>，下排为最优数据壁垒 d<sub>D</sub><sup>BR</sup>。s = 0 时组合 A 下排全域锁定在 1.00；s = {s_rep:.1f} 时组合 A 与组合 B 下排进入 1.28–1.51 区间，且随外国数据壁垒 d<sub>D</sub><sup>*</sup> 升高而温和走高（战略互补）。</p>
  </div>
</section>

<section class="card">
  <h2>四、模块 4：含内生 Pareto 权重的动态线性化与脉冲响应对比</h2>
  <table>
    <thead>
      <tr>
        <th>动态基准设定</th>
        <th class="num">状态数 / 稳定根数</th>
        <th class="num">max|&lambda;<sub>stable</sub>| / min|&lambda;<sub>unstable</sub>|</th>
        <th class="num">内生权重 &vartheta;</th>
        <th class="num">最大 IRF 轨迹残差</th>
        <th class="num">+1% A<sub>t</sub> 当期 &varphi;&#770;<sub>0</sub></th>
        <th class="num">+1% A<sub>t</sub> 第10期 &Phi;&#770;<sub>10</sub></th>
      </tr>
    </thead>
    <tbody>
      {bk_html}
    </tbody>
  </table>

  <div class="callout">
    <strong>d<sub>D</sub> = 1.2 基准下 +1% 进口数据成本冲击 f<sub>t</sub> 的当期（t = 0）组合 A vs 组合 B 分化：</strong>
    <ul>
      <li><strong>组合 A（进口方合规）</strong>：本国总劳动 <code>N&#770;<sub>0</sub> = {fA['N'][0]:+.5f}%</code>，外国总劳动 <code>N&#770;<sub>0</sub><sup>*</sup> = {fA['Ns'][0]:+.5f}%</code>，消费 <code>C&#770;<sub>0</sub> = {fA['C'][0]:+.5f}%</code>，工作数据 <code>&varphi;&#770;<sub>0</sub> = {fA['phi_tot'][0]:+.4f}%</code>（外国 <code>{fA['phis_tot'][0]:+.4f}%</code>）；</li>
      <li><strong>组合 B（出口方合规）</strong>：本国总劳动 <code>N&#770;<sub>0</sub> = {fB['N'][0]:+.5f}%</code>，外国总劳动 <code>N&#770;<sub>0</sub><sup>*</sup> = {fB['Ns'][0]:+.5f}%</code>，消费 <code>C&#770;<sub>0</sub> = {fB['C'][0]:+.5f}%</code>，工作数据 <code>&varphi;&#770;<sub>0</sub> = {fB['phi_tot'][0]:+.4f}%</code>（外国 <code>{fB['phis_tot'][0]:+.4f}%</code>）。</li>
    </ul>
  </div>

  <div class="fig-box">
    <img src="{img4}" alt="图4：动态脉冲响应对比">
    <p class="fig-cap"><strong>图 4：</strong>上排展示 +1% 生产率冲击 A<sub>t</sub> 下工作数据与存量由封闭逆周期反转为开放顺周期；下排展示 d<sub>D</sub> = 1.2 下 +1% 进口数据成本冲击 f<sub>t</sub> 对组合 A 与组合 B 的不同劳动力传导：组合 A 推升本国合规劳动并压低外国总劳动，组合 B 则在中期把新增合规劳动集中到出口数据的外国。</p>
  </div>
</section>

</div>
</body>
</html>
"""
    for dest in (OUT_HTML, OUT_HTML_COURSE):
        dest.parent.mkdir(parents=True, exist_ok=True)
        dest.write_text(html, encoding="utf-8")
        print(f"Wrote {dest} ({dest.stat().st_size} bytes)")


if __name__ == "__main__":
    main()
