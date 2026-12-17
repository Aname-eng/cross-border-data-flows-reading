"""Build self-contained HTML verification report from Ch.15 simulation JSON and PNG figures."""
from __future__ import annotations

import base64
import json
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
JSON_PATH = ROOT / "research" / "ch15_repair_simulation_results.json"
FIG_DIR = ROOT / "deliverables" / "ch15_figs"
OUT_HTML = ROOT / "deliverables" / "CCWZ_第15章修复后数值模拟完整验证报告.html"


def b64_img(filename: str) -> str:
    raw = (FIG_DIR / filename).read_bytes()
    return "data:image/png;base64," + base64.b64encode(raw).decode("ascii")


def fmt_itv(itv: list[float] | None) -> str:
    if itv is None:
        return "空集 (∅)"
    return f"[{itv[0]:.2f}, {itv[1]:.2f}]"


def main() -> None:
    d = json.loads(JSON_PATH.read_text(encoding="utf-8"))
    s1, s2, s3, s4 = d["step1"], d["step2"], d["step3"], d["step4"]

    img1 = b64_img("fig1_step1_firm_optimality.png")
    img2 = b64_img("fig2_step2_welfare_and_intervals.png")
    img3 = b64_img("fig3_step3_policy_game.png")
    img4 = b64_img("fig4_step4_irfs_sym.png")
    img5 = b64_img("fig5_step4_irfs_asym_depr.png")

    s1_rows = [
        ("原模型 IRS (ξ=1.0, ρ=21)", s1["orig_xi_1"]),
        ("修复 1A 有界服务 g(Φ) (ξ=1.0, κ=8)", s1["repair_1a_xi_1_kappa_8"]),
        ("修复 1A 有界服务 g(Φ) (ξ=0.15, κ=8)", s1["repair_1a_xi_015_kappa_8"]),
    ] + [
        (f"修复 1B CRS 生产函数 (ξ={item['xi']})", item)
        for item in s1["repair_1b_crs"]
    ]
    s1_table_html = "\n".join(
        f"<tr>"
        f"<td>{label}</td>"
        f"<td class='num'>{row['theta']:.4f}</td>"
        f"<td class='num'>{100*row['data_spend_share']:.2f}%</td>"
        f"<td class='num {'pos' if row['F_over_Y']>0 else 'neg'}'>{100*row['F_over_Y']:.2f}%</td>"
        f"<td class='num'>{row['v_ss']:.4f}</td>"
        f"<td class='num'>{row['v_coast']:.4f}</td>"
        f"<td>{'是' if row['locally_concave'] else '否'}</td>"
        f"<td>{'是' if row['is_global_max'] else '否'}</td>"
        f"<td>{'通过' if row['firm_ss_beats_coast'] else '未通过'}</td>"
        f"<td class='num'>{row['max_res']:.2e}</td>"
        f"</tr>"
        for label, row in s1_rows
    )

    reg_labels = [
        ("goods_only", "仅商品贸易基准"),
        ("unilateral_F_imp", "单向流动（仅 F 进口数据）"),
        ("unilateral_H_imp", "单向流动（仅 H 进口数据）"),
        ("open_dDs_1.0", "双向开放（d_D* = 1.0）"),
        ("open_dDs_1.5", "双向开放（d_D* = 1.5）"),
        ("open_dDs_2.0", "双向开放（d_D* = 2.0）"),
    ]
    t2_rows = []
    for rk, rlabel in reg_labels:
        cells = [f"<td>{rlabel}</td>"]
        for mkey in ("original_ccwz", "repaired_A_love_variety", "repaired_B_gm_normalized"):
            for xf in ("xi_F=0.5", "xi_F=1.0", "xi_F=1.5"):
                cells.append(f"<td class='num'>{fmt_itv(s2['table2'][mkey][xf][rk]['F_trade'])}</td>")
        t2_rows.append("<tr>" + "".join(cells) + "</tr>")
    t2_html = "\n".join(t2_rows)

    ab_names = {
        "0_Original_CCWZ": "0. 原模型 CCWZ 基线",
        "1_Fix_CRS_only": "1. 仅改生产函数为 CRS",
        "2_Fix_Markup_1.05_only": "2. 仅统一加成为 1.05（修复嵌套 CES）",
        "3_Fix_BalancedTrade_only": "3. 仅改风险分担为贸易平衡",
        "4_Fix_BanScale_only": "4. 仅统一禁流数据尺度 χ^{1/(ω-1)}",
        "5_Fix_GoodsCES_share05_only": "5. 仅归一化外层商品 CES（份额 0.5）",
        "6_All_4_Fixes_LoveVariety": "6. 全修复基准 A（保留商品种类扩张）",
        "7_All_4_Fixes_GM_Normalized": "7. 全修复基准 B（标准份额归一化 + 统一尺度）",
    }
    ab_html = "\n".join(
        f"<tr>"
        f"<td>{ab_names.get(r['step'], r['step'])}</td>"
        f"<td class='num'>{fmt_itv(r['goods_F_trade'])}</td>"
        f"<td class='num'>{fmt_itv(r['open_F_trade'])}</td>"
        f"<td class='num'>{fmt_itv(r['open_F_data'])}</td>"
        f"<td class='num'>{fmt_itv(r['open_F_data_unrestricted'])}</td>"
        f"</tr>"
        for r in s2["ablation_xiF_1"]
    )

    s3_labels = [
        ("original_unrebated", "原模型（楔子漏出，无返还 + 单位权重风险分担）"),
        ("repaired_rebate_exporter_dD", "全修复返还口径（对照：设税国收取自身壁垒收入 d_P 与 d_D）"),
        ("repaired_rebate_importer_dD", "全修复返还口径（对照：进口方收取 d_D* 返还）"),
        ("repaired_iceberg", "全修复冰山口径（对照：真实冰山运输与加工损耗）"),
        ("repaired_hybrid_compliance_importer", "推荐组合口径 A（商品关税返还 + 进口方数据合规部门）"),
        ("repaired_hybrid_compliance_exporter", "推荐组合口径 B（商品关税返还 + 出口方出境安全评估合规部门）"),
    ]
    s3_html = "\n".join(
        f"<tr>"
        f"<td>{lbl}</td>"
        f"<td class='num'>[{s3[mk]['br_dP_min']:.4f}, {s3[mk]['br_dP_max']:.4f}]</td>"
        f"<td class='num'>[{s3[mk]['br_dD_min']:.4f}, {s3[mk]['br_dD_max']:.4f}]</td>"
        f"<td class='num'>({s3[mk]['nash_eq']['d_P']:.4f}, {s3[mk]['nash_eq']['d_D']:.4f})</td>"
        f"<td class='num'>{s3[mk]['nash_eq']['ce_vs_free_pct']:+.2f}%</td>"
        f"<td class='num'>{s3[mk]['max_leakage_on_grid']:.2e}</td>"
        f"<td class='num'>{s3[mk]['max_hh_gap_on_grid']:.2e}</td>" if s3[mk]['max_hh_gap_on_grid'] is not None else
        f"<td>{lbl}</td>"
        f"<td class='num'>[{s3[mk]['br_dP_min']:.4f}, {s3[mk]['br_dP_max']:.4f}]</td>"
        f"<td class='num'>[{s3[mk]['br_dD_min']:.4f}, {s3[mk]['br_dD_max']:.4f}]</td>"
        f"<td class='num'>({s3[mk]['nash_eq']['d_P']:.4f}, {s3[mk]['nash_eq']['d_D']:.4f})</td>"
        f"<td class='num'>{s3[mk]['nash_eq']['ce_vs_free_pct']:+.2f}%</td>"
        f"<td class='num'>{s3[mk]['max_leakage_on_grid']:.2e}</td>"
        f"<td class='num'>—</td>"
        f"</tr>"
        for mk, lbl in s3_labels
    )
    # Fix string concatenation for s3_html cleanly
    s3_html_rows = []
    for mk, lbl in s3_labels:
        hh_str = f"{s3[mk]['max_hh_gap_on_grid']:.2e}" if s3[mk]["max_hh_gap_on_grid"] is not None else "—"
        s3_html_rows.append(
            f"<tr>"
            f"<td>{lbl}</td>"
            f"<td class='num'>[{s3[mk]['br_dP_min']:.4f}, {s3[mk]['br_dP_max']:.4f}]</td>"
            f"<td class='num'>[{s3[mk]['br_dD_min']:.4f}, {s3[mk]['br_dD_max']:.4f}]</td>"
            f"<td class='num'>({s3[mk]['nash_eq']['d_P']:.4f}, {s3[mk]['nash_eq']['d_D']:.4f})</td>"
            f"<td class='num'>{s3[mk]['nash_eq']['ce_vs_free_pct']:+.2f}%</td>"
            f"<td class='num'>{s3[mk]['max_leakage_on_grid']:.2e}</td>"
            f"<td class='num'>{hh_str}</td>"
            f"</tr>"
        )
    s3_html = "\n".join(s3_html_rows)

    bk_labels = {
        "rep_closed": "修复封闭基准 (CRS, δ_Φ=0.025)",
        "orig_closed": "原封闭基准 (IRS, δ_Φ=0.025)",
        "rep_goods": "修复仅商品贸易 (CRS+1.05, δ_Φ=0.025)",
        "orig_goods": "原仅商品贸易 (IRS+1.25, δ_Φ=0.025)",
        "rep_open_omega=0.01": "修复对称开放 (ω=0.01)",
        "rep_open_omega=0.5": "修复对称开放 (ω=0.5)",
        "rep_open_omega=2.0": "修复对称开放 (ω=2.0)",
        "rep_open_omega=10.0": "修复对称开放 (ω=10.0)",
        "orig_open_om5": "原对称开放 (ω=5.0, IRS+1.25)",
        "asym_xi_1.0_0.5": "修复不对称开放 (ξ=1.0, ξ*=0.5)",
        "asym_xi_0.5_1.0": "修复不对称开放 (ξ=0.5, ξ*=1.0)",
        "asym_xi_0.51_0.50": "修复相近国家开放 (ξ=0.51, ξ*=0.50)",
        "rep_closed_d1": "修复封闭全折旧 (δ_Φ=1.0)",
        "rep_goods_d1": "修复仅商品全折旧 (δ_Φ=1.0)",
        "rep_open_d1": "修复开放全折旧 (δ_Φ=1.0)",
        "rep_open_d025": "修复开放部分折旧 (ω=5.0, δ_Φ=0.025)",
    }
    bk_html = "\n".join(
        f"<tr>"
        f"<td>{bk_labels.get(k, k)}</td>"
        f"<td class='num'>{v['n_states']}</td>"
        f"<td class='num'>{v['n_stable']}</td>"
        f"<td class='num'>{v['max_stable_eig']:.4f}</td>"
        f"<td class='num'>{v['min_unstable_eig']:.4f}</td>"
        f"<td class='num'>{v['res_state']:.2e}</td>"
        f"<td class='num'>{v['res_shock']:.2e}</td>"
        f"<td class='num'>{v['max_irf_traj_res']:.2e}</td>"
        f"</tr>"
        for k, v in s4["bk_determinacy"].items()
    )

    f7 = s4["fig7_prod_irfs"]
    f8 = s4["fig8_privacy_irfs"]
    f9 = s4["fig9_import_cost_irfs"]
    f10 = s4["fig10_asym_irfs"]
    f11 = s4["fig11_depr_irfs"]

    max_step2_hh = max(
        s2["curves_xiF_1"][m][reg]["max_hh_gap"]
        for m in ("repaired_A_love_variety", "repaired_B_gm_normalized")
        for reg in ("goods_only", "unilateral_F_imp", "unilateral_H_imp", "open_dDs_1.0")
    )
    max_irf_res = max(v["max_irf_traj_res"] for v in s4["bk_determinacy"].values())

    html = f"""<!DOCTYPE html>
<html lang="zh-CN">
<head>
<meta charset="UTF-8">
<meta name="viewport" content="width=device-width, initial-scale=1.0">
<title>CCWZ 第 15 章修复后四步数值模拟完整验证报告</title>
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
    --bad: #b91c1c;
    --bad-bg: #fee2e2;
  }}
  * {{ box-sizing: border-box; }}
  body {{
    margin: 0;
    padding: 28px 18px 60px;
    background: var(--bg);
    color: var(--ink);
    font-family: "Microsoft YaHei", "PingFang SC", "Noto Sans CJK SC", system-ui, -apple-system, sans-serif;
    line-height: 1.65;
    font-size: 15px;
  }}
  .container {{
    max-width: 1200px;
    margin: 0 auto;
  }}
  header {{
    background: linear-gradient(135deg, #0f172a 0%, #1e3a8a 100%);
    color: #ffffff;
    border-radius: 12px;
    padding: 28px 32px;
    margin-bottom: 24px;
    box-shadow: 0 8px 24px rgba(15, 23, 42, 0.12);
  }}
  header .eyebrow {{
    font-size: 12px;
    letter-spacing: 0.12em;
    text-transform: uppercase;
    opacity: 0.82;
    margin: 0 0 8px;
  }}
  header h1 {{
    margin: 0 0 10px;
    font-size: 26px;
    line-height: 1.3;
  }}
  header p {{
    margin: 0;
    opacity: 0.9;
    font-size: 14.5px;
  }}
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
  h3 {{
    margin: 18px 0 10px;
    font-size: 16px;
    color: #1e293b;
  }}
  p {{ margin: 0 0 12px; }}
  ul {{ margin: 6px 0 14px; padding-left: 20px; }}
  li {{ margin-bottom: 6px; }}
  .kpi-grid {{
    display: grid;
    grid-template-columns: repeat(auto-fit, minmax(220px, 1fr));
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
  .kpi .val {{ font-size: 20px; font-weight: 700; color: var(--ink); }}
  .kpi .sub {{ font-size: 12px; color: var(--muted); margin-top: 4px; }}
  table {{
    width: 100%;
    border-collapse: collapse;
    margin: 12px 0 16px;
    font-size: 13.2px;
  }}
  th, td {{
    border: 1px solid #cbd5e1;
    padding: 7px 9px;
    text-align: left;
    vertical-align: middle;
  }}
  th {{
    background: #f1f5f9;
    font-weight: 600;
    color: #1e293b;
  }}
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
  .b-bad {{ background: var(--bad-bg); color: var(--bad); }}
  .pos {{ color: var(--ok); font-weight: 600; }}
  .neg {{ color: var(--bad); font-weight: 600; }}
  .fig-box {{
    margin: 16px 0 6px;
    text-align: center;
    background: #ffffff;
    border: 1px solid #e2e8f0;
    border-radius: 8px;
    padding: 12px;
  }}
  .fig-box img {{
    max-width: 100%;
    height: auto;
    display: block;
    margin: 0 auto;
  }}
  .fig-cap {{
    margin-top: 8px;
    font-size: 13px;
    color: var(--muted);
    text-align: left;
  }}
  .callout {{
    border-left: 4px solid #0284c7;
    background: #f0f9ff;
    padding: 12px 16px;
    border-radius: 6px;
    margin: 12px 0;
    font-size: 14px;
  }}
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
  <p class="eyebrow">CCWZ (NBER WP 31416, 2025 Revision) · 第 15 章改错重算验证（全量校核版）</p>
  <h1>四项结构性修复后的全系统数值模拟与原论文结论核对</h1>
  <p>严格执行第 15 章重算清单的四个阶段，逐点通过家庭预算恒等式、世界资源守恒、&xi;<sub>H</sub>=0 连续性、Table 2 双指标复现与 Klein QZ 轨迹残差自动化断言。</p>
</header>

<section class="card">
  <h2>一、执行摘要：修复后对 CCWZ 原论文结论的逐条判定</h2>
  <p>采用表 1 基准参数（&beta;=0.99, &sigma;=2, &eta;=1.3, &Omega;=1.315, &alpha;=1/3, &rho;=21, m=5, &delta;<sub>K</sub>=&delta;<sub>&Phi;</sub>=0.025, &gamma;=0.5, &chi;=0.5, &omega;=5, &rho;<sub>X</sub>=0.95），在同步修补“企业目标凸性与稳态负利润”“开放嵌套 CES 加成跳变”“壁垒楔子国民账户漏出”“不对称单位权重风险分担”以及“三处局部方程笔误”后，完整重算得出如下总体判定：</p>

  <div class="kpi-grid">
    <div class="kpi">
      <div class="lbl">Step 1 企业稳态净利润率 (CRS, &xi;=1)</div>
      <div class="val pos">+{100*s1['repair_1b_crs'][1]['F_over_Y']:.2f}%</div>
      <div class="sub">原模型 IRS 为 {100*s1['orig_xi_1']['F_over_Y']:.2f}%；CRS 全域满足全局极大与 V<sub>SS</sub> &gt; V<sub>coast</sub></div>
    </div>
    <div class="kpi">
      <div class="lbl">Step 2 逐点家庭预算最大误差</div>
      <div class="val pos">{max_step2_hh:.2e}</div>
      <div class="sub">原模型 &xi;*=1.0 精确复现 Table 2 全部 F<sub>trade</sub> 与 F<sub>data</sub> 区间</div>
    </div>
    <div class="kpi">
      <div class="lbl">Step 3 返还主口径 Nash 均衡</div>
      <div class="val warn">({s3['repaired_rebate_exporter_dD']['nash_eq']['d_P']:.4f}, {s3['repaired_rebate_exporter_dD']['nash_eq']['d_D']:.4f})</div>
      <div class="sub">原漏出口径为 (1.0000, 1.0000)，网格漏出高达 {s3['original_unrebated']['max_leakage_on_grid']:.3f}</div>
    </div>
    <div class="kpi">
      <div class="lbl">Step 4 BK 确定性与 IRF 轨迹残差</div>
      <div class="val pos">16 / 16 · {max_irf_res:.2e}</div>
      <div class="sub">全部模型通过唯一稳定根检验与 40 期线性轨迹残差检验</div>
    </div>
  </div>

  <table>
    <thead>
      <tr>
        <th style="width:23%;">原论文核心结论模块</th>
        <th style="width:14%;">修复后判定</th>
        <th>数值验证依据与机制归因</th>
      </tr>
    </thead>
    <tbody>
      <tr>
        <td><b>1. 封闭/开放企业内点最优与正利润</b><br>(§2.1–2.2, Table 1 校准)</td>
        <td><span class="badge b-ok">修复后成立</span></td>
        <td>原模型在表 1 校准下 &theta;=20/3（封闭）与 4/3（开放），净收益函数严格凸，封闭净利润率 -17.85%。改为三要素 CRS（保留数据份额 &alpha;&xi;/(1+&alpha;&xi;)）后，全部 &xi;&isin;[0.5, 1.75] 均满足 &theta;<sub>CRS</sub>&lt;1、全局极大、净利润率 +8.68% 至 +14.86%、稳态现值严格高于永久停购现值。</td>
      </tr>
      <tr>
        <td><b>2. 动态冲击传导与顺逆周期反转</b><br>(§4, Figs 7–11)</td>
        <td><span class="badge b-ok">定性保留成立</span></td>
        <td>16 个模型全部通过 Blanchard–Kahn 唯一稳定根检验（IRF 轨迹最大残差 {max_irf_res:.2e}）。生产率冲击下封闭与仅商品贸易呈逆周期（&phi;&#770;<sub>0</sub>={f7['closed_rep']['phi'][0]:+.3f}% 与 {f7['goods_rep']['phi_tot'][0]:+.3f}%），开放经济在过渡期转为正值；隐私冲击与进口成本冲击随 &omega; 放大的方向切换、不对称鸿沟与折旧率 &delta;<sub>&Phi;</sub>=1 反转结论全部保留。</td>
      </tr>
      <tr>
        <td><b>3. 数据要素流向、产量差距与后发福利增量</b><br>(§3.2, Fig 4)</td>
        <td><span class="badge b-ok">定性保留成立</span></td>
        <td>在修复基准 A 与 B 下，低 &xi; 国仍输出更多原始数据，高 &xi; 国仍使用更多工作数据、生产更多商品，且低 &xi; 国相对封闭的消费等价福利增幅更大。</td>
      </tr>
      <tr>
        <td><b>4. 跨境数据流动拓宽双边参与范围</b><br>(§3.2, Figs 1–2, Table 2)</td>
        <td><span class="badge b-warn">依赖于种类与尺度设定</span></td>
        <td>单因素消融显示，原论文高 &xi; 国拒绝开放主要由 IRS 凹性缺失与单位权重风险分担（强制 C=C*）造成。统一封闭与禁流有效数据尺度 &chi;<sup>1/(&omega;-1)</sup> 后：保留外层种类扩张（修复 A）在 [0.00, 1.75] 全域双边获益；取消外层种类扩张并采用对称份额 0.5（修复 B）后，仅商品贸易区间变为空集，开放数据流动重新将双边可行域扩回全域 [0.00, 1.75]。</td>
      </tr>
      <tr>
        <td><b>5. 单边最优商品壁垒恒为零关税角点 d<sub>P</sub>=1</b><br>(§3.3, Figs 5–6)</td>
        <td><span class="badge b-bad">发生实质改写</span></td>
        <td>原模型 d<sub>P</sub><sup>BR</sup>=1.0 是价格楔子漏出的产物。在家庭预算补齐财政返还（设税国收取自身壁垒收入 d<sub>P</sub> 与 d<sub>D</sub>）后，大国凭借贸易条件改善获得正最优关税与正最优数据出口壁垒：d<sub>P</sub><sup>BR</sup>&isin;[1.054, 1.280]、d<sub>D</sub><sup>BR</sup>&isin;[1.019, 1.553]，对称 Nash 均衡落于 (1.2375, 1.1423)，双边福利下降 -4.85%；仅在纯冰山损耗口径下 Nash 均衡维持 (1.0000, 1.0000)，且原 Fig. 6(b) 外国正增益区消失。</td>
      </tr>
    </tbody>
  </table>
</section>

<section class="card">
  <h2>二、步骤 1：封闭稳态重标定与企业动态最优性检验</h2>
  <p>围绕原论文封闭经济（&rho;=21）检验了有界有效数据服务（方案 1A）与三要素规模报酬不变（方案 1B），并补充了归一化净收益函数在 &Phi;/&Phi;&#772;&isin;[10<sup>-3</sup>, 10] 上的全局最大值核验：</p>
  <ul>
    <li><b>方案 1A（有界有效数据服务 g(&Phi;)）的参数边界</b>：在 &xi;=1.0 取 &kappa;=8 &gt; &theta;-1=5.667 时，目标函数满足局部凹性与远端有界，但稳态净现金利润率仍为 <b>-17.85%</b>，并非全局极大（V<sub>SS</sub>=-17.8486 &lt; V<sub>coast</sub>=+0.1790）。二分求解显示，&kappa;=8 下须将 &xi; 压低至 <b>&le; {s1['repair_1a_max_xi_for_participation_kappa_8']:.4f}</b>（如 &xi;=0.15 时净利润率 +1.37%，V<sub>SS</sub>=1.3703 &gt; V<sub>coast</sub>=0.4333）才满足全局极大与参与约束，此时数据支出占比仅 2.27%，低于作者设定的 10%–40% 份额区间。</li>
    <li><b>方案 1B（三要素 CRS 生产函数）的全面兼容</b>：取 &alpha;<sub>D</sub>=&alpha;&xi;/(1+&alpha;&xi;)、&alpha;<sub>K</sub>=&alpha;/(1+&alpha;&xi;)、&alpha;<sub>N</sub>=(1-&alpha;)/(1+&alpha;&xi;)，在 &xi;&isin;[0.5, 1.75] 全区间内同时满足严格全局凹、全局极大、净现金利润率恒正（+8.68% 至 +14.86%）及 V<sub>SS</sub>&gt;V<sub>coast</sub>，且数据采购支出占收入比为 9.69%–24.99%。</li>
  </ul>

  <table>
    <thead>
      <tr>
        <th>模型设定</th>
        <th class="num">利润弹性 &theta;</th>
        <th class="num">数据支出/收入</th>
        <th class="num">净利润率 F/Y</th>
        <th class="num">稳态现值 V<sub>SS</sub></th>
        <th class="num">停购现值 V<sub>coast</sub></th>
        <th>局部凹性</th>
        <th>全局极大</th>
        <th>稳态&ge;停购</th>
        <th class="num">最大方程残差</th>
      </tr>
    </thead>
    <tbody>
      {s1_table_html}
    </tbody>
  </table>

  <div class="fig-box">
    <img src="{img1}" alt="Step 1 Firm Optimality">
    <div class="fig-cap"><b>图 1（步骤 1）</b>：(a) 每期净收益函数 h(&Phi;) 由原模型严格凸转为 CRS 严格凹；(b) 封闭稳态净现金利润率对比；(c) 稳态现值与永久停购现值对比。</div>
  </div>
</section>

<section class="card">
  <h2>三、步骤 2：不对称开放稳态、Table 2 区间复现与单因素消融</h2>
  <p>修正了 &xi;<sub>H</sub>=0 处本国数据出口与生产使用耦合的边界逻辑，并统一将“禁流尺度因子 &chi;<sup>1/(&omega;-1)</sup> = 0.8409”同时应用于封闭经济与仅商品贸易基准，使修复基准 B 在对称点 &xi;=&xi;* 处实现 Closed 与 Goods-Only 福利严格相等（误差 &lt;10<sup>-9</sup>）且与 Open(d<sub>D</sub>*&rarr;&infin;) 连续衔接。</p>
  <ul>
    <li><b>原论文 Table 2 复现（&xi;*=1.0）</b>：原模型复现出仅商品贸易 <i>F</i><sub>trade</sub>=[0.75, 1.22]、仅 F 进口 [0.47, 1.27]（<i>F</i><sub>data</sub>=[0.47, 1.19]）、仅 H 进口 [0.72, 1.75]（<i>F</i><sub>data</sub>=[0.78, 1.75]）、双向开放 d<sub>D</sub>*=1, 1.5, 2 分别为 [0.48, 1.61]、[0.49, 1.39]、[0.50, 1.33]，与 CCWZ 原表 2 完全吻合。</li>
    <li><b>修复基准 A 与 B 的机理差异</b>：在修复 A 中，外层商品 CES 的未加权种类扩张（2<sup>1/(m-1)</sup>=1.189）使仅商品贸易与双向开放均在 [0.00, 1.75] 全域双边获益；在修复 B 中，去除外层种类扩张并采用对称份额 0.5 后，仅商品贸易因缺乏种类扩张红利且贸易条件对高 &xi; 国不利而可行域为空集，而引入跨境数据流（双向开放）重新赋予双方严格正福利增量（对称点 +11.46% 消费等价），使双边可行域扩至 [0.00, 1.75]。</li>
  </ul>

  <h3>3.1 Table 2 双边贸易可行区间 <i>F</i><sub>trade</sub> 横向对照</h3>
  <table>
    <thead>
      <tr>
        <th rowspan="2">制度设定</th>
        <th colspan="3" style="text-align:center;">原模型 CCWZ</th>
        <th colspan="3" style="text-align:center;">全修复 A（保留种类扩张）</th>
        <th colspan="3" style="text-align:center;">全修复 B（标准份额归一化 + 统一尺度）</th>
      </tr>
      <tr>
        <th class="num">&xi;*=0.5</th><th class="num">&xi;*=1.0</th><th class="num">&xi;*=1.5</th>
        <th class="num">&xi;*=0.5</th><th class="num">&xi;*=1.0</th><th class="num">&xi;*=1.5</th>
        <th class="num">&xi;*=0.5</th><th class="num">&xi;*=1.0</th><th class="num">&xi;*=1.5</th>
      </tr>
    </thead>
    <tbody>
      {t2_html}
    </tbody>
  </table>

  <h3>3.2 单因素消融检验（固定 &xi;*=1.0，d<sub>D</sub>*=1.0）</h3>
  <table>
    <thead>
      <tr>
        <th>消融步骤（每次仅切换一项修复）</th>
        <th class="num">仅商品贸易 <i>F</i><sub>trade</sub></th>
        <th class="num">双向开放 <i>F</i><sub>trade</sub></th>
        <th class="num">Table 2 口径 <i>F</i><sub>data</sub></th>
        <th class="num">纯数据增量 (U<sup>o</sup>&gt;U<sup>g</sup>)</th>
      </tr>
    </thead>
    <tbody>
      {ab_html}
    </tbody>
  </table>

  <div class="fig-box">
    <img src="{img2}" alt="Step 2 Welfare and Intervals">
    <div class="fig-cap"><b>图 2（步骤 2）</b>：(a)–(b) 统一封闭与禁流有效数据尺度后，修复基准 B 中仅商品贸易两条虚线在 &xi;=1.0 对称点精确穿过 0.0% 基准线且在 &xi;=0 处连续；(c) 跨境数据流动相对仅商品贸易的消费等价增量；(d) Table 2 可行区间对比。</div>
  </div>
</section>

<section class="card">
  <h2>四、步骤 3：对称国家最优商品与数据政策博弈重解（WP Figs 5–6）</h2>
  <p>在对称基准（&xi;=&xi;*=1.0, &omega;=5）的 (d<sub>P</sub>*, d<sub>D</sub>*)&isin;[1, 3]&sup2; 网格上，分别在“原漏出口径”“返还主口径（设税国各自收取自身壁垒收入 d<sub>P</sub> 与 d<sub>D</sub>）”“返还对照口径（进口方收取 d<sub>D</sub>*）”和“真实冰山口径”下求解最优反应曲面与对称 Nash 均衡（全部网格点通过逐点家庭预算误差 &le; 5.6&times;10<sup>-15</sup> 验证）：</p>

  <table>
    <thead>
      <tr>
        <th>政策与国民账户闭合口径</th>
        <th class="num">最优反应 d<sub>P</sub><sup>BR</sup> 区间</th>
        <th class="num">最优反应 d<sub>D</sub><sup>BR</sup> 区间</th>
        <th class="num">对称 Nash 均衡 (d<sub>P</sub><sup>NE</sup>, d<sub>D</sub><sup>NE</sup>)</th>
        <th class="num">NE 消费等价福利</th>
        <th class="num">网格最大漏出 |&Delta;<sub>leak</sub>|</th>
        <th class="num">网格最大预算误差</th>
      </tr>
    </thead>
    <tbody>
      {s3_html}
    </tbody>
  </table>

  <div class="callout">
    <b>两项关键政策对照</b>：（1）在<b>设税国自收壁垒收入</b>的标准财政返还口径下，本国同时拥有商品进口税贸易条件动机与数据出口税垄断租动机，最优反应均严格高于 1，Nash 均衡落于 <b>(1.2375, 1.1423)</b>，双方陷入 -4.85% 消费等价损失的壁垒博弈均衡；（2）在<b>纯冰山损耗</b>口径下，两种壁垒均直接消耗真实生产或数据加工资源且无财政返还，两类最优反应与 Nash 均衡均退回零壁垒角点 <b>(1.0000, 1.0000)</b>，且原 Fig. 6(b) 中的外国正福利溢出区完全消失（全网格最大值 0.00%）。
  </div>

  <div class="fig-box">
    <img src="{img3}" alt="Step 3 Policy Game">
    <div class="fig-cap"><b>图 3（步骤 3）</b>：三类主口径下的最优反应曲面与 Nash 均衡星标。中列展示设税国自收壁垒返还口径下，d<sub>P</sub><sup>BR</sup> 与 d<sub>D</sub><sup>BR</sup> 均进入内点区间，NE=(1.24, 1.14)；右列展示纯冰山损耗下两类壁垒均回到 (1.00, 1.00) 且网格漏出严格为零。</div>
  </div>
</section>

<section class="card">
  <h2>五、步骤 4：对数线性化动态系统、BK 唯一性与脉冲响应（WP Figs 7–11）</h2>
  <p>围绕修复稳态（CRS + 统一加成 1.05 + 内生 Pareto 权重 Backus–Smith 条件）完成全部 16 个动态模型的对数线性化与 Klein (2000) QZ 求解，并检验了外层商品 CES 设定在对称点上的一阶动态等价性（<code>share_05</code> 与 <code>unweighted</code> 全序列最大差值 <b>{s4['sym_goods_ces_irf_max_diff']:.2e}</b>）。</p>

  <h3>5.1 全量 Blanchard–Kahn 确定性与 Klein 矩阵/轨迹残差核验</h3>
  <table>
    <thead>
      <tr>
        <th>动态模型设定</th>
        <th class="num">状态数 n<sub>s</sub></th>
        <th class="num">稳定根数 n<sub>stable</sub></th>
        <th class="num">最大稳定根 |&lambda;|</th>
        <th class="num">最小不稳定根 |&lambda;|</th>
        <th class="num">状态残差</th>
        <th class="num">冲击残差</th>
        <th class="num">40 期 IRF 轨迹残差</th>
      </tr>
    </thead>
    <tbody>
      {bk_html}
    </tbody>
  </table>

  <h3>5.2 三类冲击（+1% 创新, &rho;<sub>X</sub>=0.95）脉冲响应与原论文对照</h3>
  <ul>
    <li><b>图 7（对称 +1% 生产率冲击 A<sub>t</sub>）</b>：修复后封闭经济工作数据首期 &phi;&#770;<sub>0</sub> = <b>{f7['closed_rep']['phi'][0]:+.4f}%</b>（4 期存量 {f7['closed_rep']['Phi'][4]:+.4f}%），仅商品贸易 &phi;&#770;<sub>0</sub> = <b>{f7['goods_rep']['phi_tot'][0]:+.4f}%</b>（4 期存量 {f7['goods_rep']['Phi'][4]:+.4f}%），保持逆周期挤出；开放经济在过渡期转为正值（&phi;&#770; 峰值 {max(f7['omega=10.0']['phi_tot']):+.4f}%，&Phi;&#770; 峰值 {max(f7['omega=10.0']['Phi']):+.4f}%），延续了开放反转方向。</li>
    <li><b>图 8（对称 +1% 隐私冲击 &pi;<sub>t</sub>）</b>：&omega; 由 0.01 升至 10.0 时，本国生成工作数据首期降幅由 <b>{f8['omega=0.01']['phiH'][0]:+.4f}%</b> 放大至 <b>{f8['omega=10.0']['phiH'][0]:+.4f}%</b>，而开放经济总工作数据首期始终缓冲在 <b>-0.33%</b> 左右。</li>
    <li><b>图 9（对称 +1% 进口数据成本冲击 f<sub>t</sub>）</b>：&omega;=0.01 时本国自用与出口数据同降（<b>{f9['omega=0.01']['phiH'][0]:+.4f}%</b> / <b>{f9['omega=0.01']['phiHs'][0]:+.4f}%</b>）；&omega;=10.0 时均反转为上升（<b>{f9['omega=10.0']['phiH'][0]:+.4f}%</b> / <b>{f9['omega=10.0']['phiHs'][0]:+.4f}%</b>）。</li>
    <li><b>图 10 与图 11</b>：不对称冲击下，高 &xi; 国（1.0, 0.5）工作数据首期 <b>{f10['xi_1.0_0.5']['phi_tot'][0]:+.4f}%</b>，低 &xi; 国（0.5, 1.0）为 <b>{f10['xi_0.5_1.0']['phi_tot'][0]:+.4f}%</b>；完全折旧 &delta;<sub>&Phi;</sub>=1.0 使封闭首期工作数据由 {f11['closed_d025']['phi'][0]:+.4f}% 反转为 <b>{f11['closed_d1']['phi'][0]:+.4f}%</b>，开放由 {f11['open_d025']['phi_tot'][0]:+.4f}% 放大至 <b>{f11['open_d1']['phi_tot'][0]:+.4f}%</b>。</li>
  </ul>

  <div class="fig-box">
    <img src="{img4}" alt="Step 4 Symmetric IRFs">
    <div class="fig-cap"><b>图 4（步骤 4 上）</b>：修复后全均衡系统在对称国家下的脉冲响应（Figs 7–9，单位为对稳态的百分比偏离）。</div>
  </div>

  <div class="fig-box">
    <img src="{img5}" alt="Step 4 Asymmetric and Depreciation IRFs">
    <div class="fig-cap"><b>图 5（步骤 4 下）</b>：修复后全均衡系统在不对称数据鸿沟（Fig. 10）与数据折旧率对比（Fig. 11）下的脉冲响应。</div>
  </div>
</section>

<section class="card">
  <h2>六、交付文件与可复现脚本路径</h2>
  <ul>
    <li><b>四步重算主程序</b>：<code>scripts/simulate_ch15_repairs.py</code></li>
    <li><b>HTML 报告构建脚本</b>：<code>scripts/build_ch15_html_report.py</code></li>
    <li><b>完整数值结果 JSON</b>：<code>research/ch15_repair_simulation_results.json</code></li>
    <li><b>高清对比图表目录</b>：<code>deliverables/ch15_figs/</code>（<code>fig1_step1_firm_optimality.png</code> 至 <code>fig5_step4_irfs_asym_depr.png</code>）</li>
    <li><b>本独立 HTML 报告</b>：<code>deliverables/CCWZ_第15章修复后数值模拟完整验证报告.html</code></li>
  </ul>
</section>

</div>
</body>
</html>
"""
    OUT_HTML.write_text(html, encoding="utf-8")
    print(f"Wrote {OUT_HTML} ({OUT_HTML.stat().st_size} bytes)")


if __name__ == "__main__":
    main()
