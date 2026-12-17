"""Build both standalone Chinese HTML speaker-notes and technical reference manuals.

Reads:
- presentation/index.qmd (43 slides: main CCWZ presentation)
- presentation/extensions.qmd (32 slides: corrections, frontier paradigms & 3 extensions)
- research/finite-optimum-check.json (exact SymPy/NumPy verified metrics)

Writes:
- docs/slides/演讲稿与改错详解.html
- docs/slides/扩展与改错演讲稿.html

Automatically invoked by presentation/scripts/build_deck.py after publishing docs/slides/.
"""
from __future__ import annotations

import html
import json
import re
from dataclasses import dataclass, field
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
MAIN_QMD_PATH = ROOT / "presentation" / "index.qmd"
EXT_QMD_PATH = ROOT / "presentation" / "extensions.qmd"
CHECK_JSON_PATH = ROOT / "research" / "finite-optimum-check.json"
MAIN_OUT_PATH = ROOT / "docs" / "slides" / "演讲稿与改错详解.html"
EXT_OUT_PATH = ROOT / "docs" / "slides" / "扩展与改错演讲稿.html"


@dataclass
class SlideEntry:
    index: int
    slide_id: str
    title: str
    classes: list[str]
    kicker: str
    section_key: str
    section_title: str
    source_html: str
    equations: list[tuple[str, str]] = field(default_factory=list)
    takeaway: str = ""
    media_cues: list[str] = field(default_factory=list)
    notes_paragraphs: list[str] = field(default_factory=list)


MAIN_SECTION_ORDER = [
    ("00", "封面与汇报导航"),
    ("01", "01 · 引言与研究问题"),
    ("02", "02 · 模型设定与核心公式推导"),
    ("03", "03 · 稳态均衡、福利与政策发现"),
    ("04", "04 · 过渡动态与冲击传导"),
    ("05", "05 · 论文模型硬伤诊断"),
    ("06", "06 · 逐项改错与模型修复方案"),
    ("07", "07 · 文献脉络、拓展与结语"),
    ("A", "精选问答附录（A1–A5）"),
]

EXT_SECTION_ORDER = [
    ("00", "封面与专题导航"),
    ("01", "01 · 原模型四项硬伤复盘与定位"),
    ("02", "02 · 逐项改错的完整方程级方案"),
    ("03", "03 · 基于 CCWZ 的后续改进文献"),
    ("04", "04 · 同主题平行建模范式与实证设计"),
    ("05", "05 · 面向 CCWZ 的三条扩展模型推导"),
    ("06", "06 · 重算路线、选型指南与致谢"),
    ("A", "精选问答附录（A1–A3）"),
]


def classify_main_section(slide_id: str, classes: list[str], kicker: str) -> tuple[str, str]:
    if "appendix" in classes or re.match(r"^a\d+-", slide_id):
        return ("A", "精选问答附录（A1–A5）")
    if slide_id in {"cover", "toc"}:
        return ("00", "封面与汇报导航")
    if slide_id.startswith("intro-") or kicker.startswith("01"):
        return ("01", "01 · 引言与研究问题")
    if slide_id == "sec-02" or kicker.startswith("02"):
        return ("02", "02 · 模型设定与核心公式推导")
    if slide_id == "sec-03" or kicker.startswith("03"):
        return ("03", "03 · 稳态均衡、福利与政策发现")
    if slide_id == "sec-04" or kicker.startswith("04"):
        return ("04", "04 · 过渡动态与冲击传导")
    if slide_id == "sec-05" or kicker.startswith("05"):
        return ("05", "05 · 论文模型硬伤诊断")
    if slide_id == "sec-06" or kicker.startswith("06"):
        return ("06", "06 · 逐项改错与模型修复方案")
    return ("07", "07 · 文献脉络、拓展与结语")


def classify_ext_section(slide_id: str, classes: list[str], kicker: str) -> tuple[str, str]:
    if "appendix" in classes or re.match(r"^ext-a\d+-", slide_id):
        return ("A", "精选问答附录（A1–A3）")
    if slide_id in {"ext-cover", "ext-toc"}:
        return ("00", "封面与专题导航")
    if slide_id == "ext-sec-01" or kicker.startswith("01"):
        return ("01", "01 · 原模型四项硬伤复盘与定位")
    if slide_id == "ext-sec-02" or kicker.startswith("02"):
        return ("02", "02 · 逐项改错的完整方程级方案")
    if slide_id == "ext-sec-03" or kicker.startswith("03"):
        return ("03", "03 · 基于 CCWZ 的后续改进文献")
    if slide_id == "ext-sec-04" or kicker.startswith("04"):
        return ("04", "04 · 同主题平行建模范式与实证设计")
    if slide_id == "ext-sec-05" or kicker.startswith("05"):
        return ("05", "05 · 面向 CCWZ 的三条扩展模型推导")
    return ("06", "06 · 重算路线、选型指南与致谢")


def md_inline_to_html(text: str) -> str:
    """Convert inline Markdown emphasis while strictly preserving LaTeX math
    ($...$ and $$...$$) and safe inline HTML tags."""
    tokens: list[str] = []

    def stash(match: re.Match[str]) -> str:
        idx = len(tokens)
        tokens.append(match.group(0))
        return f"\x00TOK{idx}\x00"

    protected = re.sub(r"\$\$[\s\S]*?\$\$", stash, text)
    protected = re.sub(r"(?<!\$)\$(?!\$)([^\n$]+?)(?<!\$)\$(?!\$)", stash, protected)
    protected = re.sub(r"</?(?:a|i|b|em|strong|sub|sup|code|br|span)\b[^>]*>", stash, protected)

    protected = protected.replace("&", "&amp;").replace("<", "&lt;").replace(">", "&gt;")
    protected = protected.replace("&amp;amp;", "&amp;").replace("&amp;lt;", "&lt;").replace("&amp;gt;", "&gt;")

    protected = re.sub(r"\*\*([^*]+?)\*\*", r"<strong>\1</strong>", protected)
    protected = re.sub(r"\*([^*\n]+?)\*", r"<em>\1</em>", protected)
    protected = re.sub(r"`([^`]+?)`", r"<code>\1</code>", protected)

    def restore(match: re.Match[str]) -> str:
        raw = tokens[int(match.group(1))]
        if raw.startswith("$"):
            return html.escape(raw, quote=False)
        if raw.startswith("<a "):
            raw = re.sub(r'href="#/([^"]+)"', r'href="#slide-\1"', raw)
        return raw

    return re.sub(r"\x00TOK(\d+)\x00", restore, protected)


def extract_equations(body: str) -> list[tuple[str, str]]:
    """Extract display math blocks ($$...$$) with optional nearby labels."""
    equations: list[tuple[str, str]] = []
    lines = body.splitlines()
    i = 0
    seen: set[str] = set()
    while i < len(lines):
        line = lines[i].strip()
        if line.startswith("$$"):
            if line.endswith("$$") and len(line) > 4:
                eq_body = line[2:-2].strip()
                end_i = i
            else:
                buf = [line[2:]]
                end_i = i + 1
                while end_i < len(lines):
                    cur = lines[end_i]
                    if "$$" in cur:
                        buf.append(cur.split("$$", 1)[0])
                        break
                    buf.append(cur)
                    end_i += 1
                eq_body = "\n".join(buf).strip()
            label = ""
            for back in range(i - 1, max(-1, i - 6), -1):
                prev = lines[back].strip()
                if not prev or prev.startswith(":::") or prev.startswith("$$"):
                    continue
                if prev.startswith('<span class="tag'):
                    continue
                if prev.startswith("**") and "**" in prev[2:]:
                    label = re.sub(r"\*\*", "", prev).rstrip("：:").strip()
                    break
                if len(prev) <= 44 and not prev.startswith("-") and not prev.startswith("<"):
                    label = prev.rstrip("：:").strip()
                    break
                break
            norm = re.sub(r"\s+", " ", eq_body)
            if norm and norm not in seen:
                seen.add(norm)
                if equations and label and equations[-1][0] == label:
                    label = ""
                equations.append((label, eq_body))
            i = end_i + 1
        else:
            i += 1
    return equations


def extract_takeaway(body: str) -> str:
    match = re.search(r":::\s*\{\.takeaway-bar[^}]*\}\s*([\s\S]*?)\n:::", body)
    if not match:
        return ""
    raw = " ".join(line.strip() for line in match.group(1).splitlines() if line.strip())
    return md_inline_to_html(raw)


def extract_media_cues(body: str) -> list[str]:
    cues: list[str] = []
    if "includes/model-stage.html" in body:
        cues.append("交互图解：两国一般均衡四阶段分步流向图（原课件支持 4 阶段逐步展开）")
    if "includes/theta-explorer.html" in body:
        cues.append("交互工具：封闭 / 开放基准尾部指数 $\\theta(\\xi)=\\alpha\\xi(e-1)$ 实时滑块检验")
    for match in re.finditer(r'<img\b[^>]*alt="([^"]+)"', body):
        cues.append(f"配图：{match.group(1)}")
    return cues


def parse_qmd_slides(qmd_text: str, classifier) -> list[SlideEntry]:
    body_text = re.sub(r"\A---[\s\S]*?---\s*", "", qmd_text, count=1)
    header_re = re.compile(r"^##\s+(.+?)\s*\{([^}]+)\}\s*$", re.MULTILINE)
    matches = list(header_re.finditer(body_text))
    slides: list[SlideEntry] = []

    for idx, match in enumerate(matches, start=1):
        title = match.group(1).strip()
        attr_str = match.group(2)
        id_match = re.search(r"#([A-Za-z0-9_-]+)", attr_str)
        if not id_match:
            raise ValueError(f"Slide {idx} ({title}) is missing an explicit #id")
        slide_id = id_match.group(1)
        classes = re.findall(r"\.([A-Za-z0-9_-]+)", attr_str)

        start = match.end()
        end = matches[idx].start() if idx < len(matches) else len(body_text)
        chunk = body_text[start:end].strip()

        notes_match = re.search(r":::\s*\{\.notes\}\s*\n([\s\S]*?)\n:::\s*\Z", chunk)
        notes_raw = notes_match.group(1).strip() if notes_match else ""
        content_without_notes = chunk[: notes_match.start()].strip() if notes_match else chunk

        kicker_match = re.search(r'<div class="kicker[^"]*">([\s\S]*?)</div>', content_without_notes)
        kicker = kicker_match.group(1).strip() if kicker_match else ""

        source_match = re.search(r'<div class="slide-source">([\s\S]*?)</div>', content_without_notes)
        source_raw = source_match.group(1).strip() if source_match else ""
        source_html = md_inline_to_html(source_raw) if source_raw else ""

        notes_paras = [
            md_inline_to_html(" ".join(p.splitlines()).strip())
            for p in re.split(r"\n\s*\n", notes_raw)
            if p.strip()
        ]

        sec_key, sec_title = classifier(slide_id, classes, kicker)
        equations = extract_equations(content_without_notes)
        takeaway = extract_takeaway(content_without_notes)
        media_cues = [md_inline_to_html(c) for c in extract_media_cues(content_without_notes)]

        slides.append(
            SlideEntry(
                index=idx,
                slide_id=slide_id,
                title=title,
                classes=classes,
                kicker=kicker,
                section_key=sec_key,
                section_title=sec_title,
                source_html=source_html,
                equations=equations,
                takeaway=takeaway,
                media_cues=media_cues,
                notes_paragraphs=notes_paras,
            )
        )
    return slides


def render_slide_card(
    slide: SlideEntry,
    deck_href: str,
    audit_sections: set[str],
    repair_sections: set[str],
) -> str:
    badge_cls = "badge-nankai"
    badge_text = f"第 {slide.index:02d} 页"
    card_cls = "slide-card"
    if "appendix" in slide.classes:
        badge_cls = "badge-muted"
        badge_text = f"附录 · 第 {slide.index:02d} 页"
        card_cls += " is-appendix"
    elif "audit-divider" in slide.classes or slide.section_key in audit_sections:
        badge_cls = "badge-red"
        card_cls += " is-audit"
    elif "repair-divider" in slide.classes or slide.section_key in repair_sections:
        badge_cls = "badge-green"
        card_cls += " is-repair"
    elif "section-divider" in slide.classes:
        badge_cls = "badge-blue"
        card_cls += " is-divider"

    parts: list[str] = [
        f'<article class="{card_cls}" id="slide-{html.escape(slide.slide_id)}">',
        '  <div class="slide-card-head">',
        '    <div class="slide-head-left">',
        f'      <span class="slide-badge {badge_cls}">{badge_text}</span>',
    ]
    if slide.kicker:
        parts.append(f'      <span class="slide-kicker">{html.escape(slide.kicker)}</span>')
    parts.extend(
        [
            '    </div>',
            f'    <a class="slide-jump" href="{html.escape(deck_href)}#/{html.escape(slide.slide_id)}">打开对应幻灯片 →</a>',
            '  </div>',
            f'  <h3 class="slide-title">{md_inline_to_html(slide.title)}</h3>',
        ]
    )

    if slide.media_cues:
        cues_html = "".join(f'<span class="cue-pill">{c}</span>' for c in slide.media_cues)
        parts.append(f'  <div class="cue-row">{cues_html}</div>')

    if slide.equations:
        eq_items: list[str] = []
        for label, eq in slide.equations:
            label_html = f'<div class="eq-cap">{md_inline_to_html(label)}</div>' if label else ""
            safe_eq = html.escape(eq, quote=False)
            eq_items.append(
                f'    <div class="eq-item">{label_html}<div class="eq-math">$$\n{safe_eq}\n$$</div></div>'
            )
        parts.append('  <div class="eq-strip">\n' + "\n".join(eq_items) + '\n  </div>')

    if slide.takeaway:
        parts.append(f'  <div class="takeaway-snippet">{slide.takeaway}</div>')

    notes_html = "\n".join(f'    <p>{p}</p>' for p in slide.notes_paragraphs)
    parts.extend(
        [
            '  <div class="speech-box">',
            '    <div class="speech-label">逐页口播演讲稿</div>',
            notes_html,
            '  </div>',
        ]
    )

    if slide.source_html:
        parts.append(f'  <div class="slide-foot">来源：{slide.source_html}</div>')
    parts.append("</article>")
    return "\n".join(parts)


def render_correction_appendix(data: dict) -> str:
    ss = data["steady_state_profit_and_coasting"]
    closed = ss["closed_baseline_xi_1"]
    open10 = ss["open_baseline_xi_1"]
    open_zero = ss["open_xi_zero_profit"]
    open15 = ss["open_xi_1_5"]
    open175 = ss["open_xi_1_75"]
    ces = data["nested_ces_and_markup"]
    crs = data["repairs"]["crs_production"]["examples"]
    bounded = data["repairs"]["bounded_service"]
    local = data["local_consistency"]
    checks_count = len(data["checks"])
    passed_count = sum(1 for v in data["checks"].values() if v)

    def pct(val: float) -> str:
        return f"{val * 100:.2f}%"

    return f"""
<section class="appendix-manual" id="correction-appendix">
  <div class="section-banner banner-red">
    <div class="banner-eyebrow">专题附录 · 独立数学核查与方程级修复手册</div>
    <h2>原论文四项模型硬伤与逐项改错详解</h2>
    <p>依据 Chang、Cong、Wang 与 Zhang（NBER Working Paper 31416，2025 年 3 月修订版）正文与 Appendix A 逐式推导，对照 Jones &amp; Tonetti（2020，AER）及 Cong、Wei、Xie &amp; Zhang（2022，JEDC），全部数值均通过符号推导与数值核验独立测算（{passed_count}/{checks_count} 项检验通过）。</p>
  </div>

  <div class="manual-block" id="app-overview">
    <h3>一、四项结构性模型问题总览</h3>
    <div class="table-scroll">
      <table class="acad-table">
        <thead>
          <tr>
            <th>编号</th>
            <th>模型硬伤</th>
            <th>原文出处</th>
            <th>关键数值与判定依据</th>
            <th>方程级改错方向</th>
          </tr>
        </thead>
        <tbody>
          <tr>
            <td><span class="tag-pill red">硬伤一</span></td>
            <td>企业动态最优化违反二阶条件、无有限极值、稳态亏损且停购占优</td>
            <td>§2.1–2.2、Appendix A.1–A.2、Table 1–2</td>
            <td>封闭 $\\theta=20/3$，稳态净利润 $F/Y={closed['net_profit_share'] * 100:.2f}\\%$；开放基准 $\\theta=4/3$，停购现值 $V_{{\\text{{coast}}}}={open10['v_coast']:.3f}$ 为稳态 $V_{{\\text{{SS}}}}={open10['v_ss']:.3f}$ 的 {open10['v_coast_over_v_ss']:.2f} 倍；开放 $\\xi>{ss['open_xi_zero_profit_threshold']['value']:.3f}$ 转负</td>
            <td>有界有效数据服务 $g(\\Phi)$（推荐）；或 CRS Cobb–Douglas 生产函数；或固定接入许可费合同</td>
          </tr>
          <tr>
            <td><span class="tag-pill red">硬伤二</span></td>
            <td>开放经济两层嵌套 CES 加成推导错误与加成跳变</td>
            <td>§2.2 式 (6)、Appendix A.2 式 (A.3) 与 p. A-3</td>
            <td>严格弹性 $\\varepsilon_H=m(1-s_H)+\\rho s_H={ces['true_elasticity_eps_H']:.0f}$（加成 $13/12\\approx {ces['markup_open_atkeson_burstein']:.3f}$）；原文冻结 $P_{{i,t}}=1$ 误得 $m/(m-1)={ces['markup_open_ccwz']:.2f}$，净加成率由 $5\\%$ 跳升至 $25\\%$</td>
            <td>恢复标准 Galí–Monacelli 嵌套（封闭与开放统一 $\\rho/(\\rho-1)=1.05$），或在原嵌套下采用 Atkeson–Burstein 可变加成</td>
          </tr>
          <tr>
            <td><span class="tag-pill red">硬伤三</span></td>
            <td>贸易与数据壁垒 $d_P, d_P^*, d_D, d_D^*$ 缺少宏观入账去向</td>
            <td>§2.2 pp. 10–13、式 (7)、(10)–(11)、Figure 5</td>
            <td>四项价格楔子差额 $\\Delta_{{\\text{{leak}},t}}$ 在家庭预算与生产约束中凭空蒸发，机制上偏向得出 Figure 5(b) 的零最优关税 $d_P=1$</td>
            <td>显式选定并闭合：关税定额返还 $T_t$、真实冰山损耗 $Y_H+d_P^*Y_H^*$ 或合规服务部门资源约束</td>
          </tr>
          <tr>
            <td><span class="tag-pill red">硬伤四</span></td>
            <td>不对称稳态直接套用单位权重完全风险分担</td>
            <td>§2.2 p. 10 预算约束与 p. 13 风险分担式</td>
            <td>预算仅设无风险债券却施加 $(C^*/C)^{{-\\sigma}}=P^*$；$\\sigma=2$ 时 $P^*C^*/C=\\sqrt{{P^*}}$，高 $\\xi$ 国（$P^*>1$）隐含向低 $\\xi$ 国的永久消费转移</td>
            <td>不对称稳态改用贸易平衡 $B=0$ 闭合，或在完备市场中由初始财富内生确定相对 Pareto 权重 $\\vartheta$</td>
          </tr>
        </tbody>
      </table>
    </div>
  </div>

  <div class="manual-block" id="app-flaw1">
    <h3>二、硬伤一详解：企业动态优化失效、稳态负利润与停购证明</h3>
    <h4>2.1 经营毛利超线性指数与前序文献凹性边界</h4>
    <p>Appendix A.1（p. A-1）与 A.2（p. A-3）将中间品企业的工作数据采购量 $\\varphi_t$ 设为连续无上限选择变量，当期扣除线性采购支出 $P_{{\\varphi,t}}\\varphi_t$，数据存量按 $\\Phi_{{i,t+1}}=(1-\\delta_\\Phi)\\Phi_{{i,t}}+\\varphi_t$ 积累。在 CES 需求弹性 $e\\in\\{{\\rho, m\\}}$ 与生产函数 $y_i=A\\Phi_i^{{\\alpha\\xi}}k_i^\\alpha n_i^{{1-\\alpha}}$ 下，给定 $\\Phi_i$ 对 $(k_i,n_i)$ 与产量 $y_i$ 最优化后，当期经营毛利满足（SymPy 符号确认）：</p>
    <div class="eq-box-manual red">
      $$\\pi^{{\\text{{op}}}}(\\Phi_i)=C_e\\Phi_i^\\theta,\\qquad \\theta=\\alpha\\xi(e-1),\\qquad C_e=\\frac{{1}}{{e}}Y^{{1/e}}\\left(\\frac{{e-1}}{{e}}\\frac{{Y^{{1/e}}}}{{c_0}}\\right)^{{e-1}}>0.$$
    </div>
    <p>代入 Table 1（p. 15）基准参数 $\\alpha=1/3, \\xi=1, \\rho=21, m=5$，封闭经济 $\\theta=20/3\\approx 6.667>1$，开放经济基准 $\\theta=4/3\\approx 1.333>1$，Table 2 扫描上界 $\\xi=1.75$ 时升至 $\\theta=7/3\\approx 2.333>1$。一次性采购 $L$ 单位数据的贴现净收益至少为 $-q_t L+\\beta C_e L^\\theta\\to+\\infty$（$L\\to\\infty$），企业问题不存在有限最大值。</p>
    <div class="callout-grid">
      <div class="callout-card">
        <div class="callout-title">前序文献对照 1：Jones &amp; Tonetti (2020, AER, p. 2828 fn. 2)</div>
        <p>明确要求 $\\eta&lt;1/\\sigma$（“For firm size to be finite, the increasing returns from data must be smaller than the price elasticity with respect to size coming from CES demand”）。其 Table 2 基准取 $\\eta=0.06, \\sigma=4$，满足 $\\eta=0.06&lt;0.25$（利润指数 $\\eta(\\sigma-1)=0.18&lt;1$）。</p>
      </div>
      <div class="callout-card">
        <div class="callout-title">前序文献对照 2：Cong, Wei, Xie &amp; Zhang (2022, JEDC, Prop. 3.2)</div>
        <p>同合作团队前作显式要求在位企业利润份额 $\\Pi\\equiv 1-(1-1/\\gamma)(1+\\eta)&gt;0$，代数上严格等价于 $\\eta(\\gamma-1)&lt;1$。CCWZ 沿用内部规模报酬递增形式却设定 $\\alpha\\xi=1/3$ 与高弹性 $\\rho=21, m=5$，越过了凹性边界。</p>
      </div>
    </div>

    <h4>2.2 动态现值分解、稳态负利润与永久停购占优</h4>
    <p>定义稳态数据使用者成本率 $u_\\Phi\\equiv\\beta^{{-1}}-1+\\delta_\\Phi$。在 $\\beta=0.99, \\delta_\\Phi=0.025$ 下，精确分数为 $u_\\Phi=139/3960\\approx 0.035101$，折旧与使用者成本之比 $\\delta_\\Phi/u_\\Phi=99/139\\approx 0.712230$。将 $\\varphi_t=\\Phi_{{t+1}}-(1-\\delta_\\Phi)\\Phi_t$ 代入企业贴现现值并按期重排，得到精确恒等式：</p>
    <div class="eq-box-manual red">
      $$V(\\{{\\Phi_t\\}})=\\underbrace{{C_e\\Phi_0^\\theta+q(1-\\delta_\\Phi)\\Phi_0}}_{{\\text{{由 }}\\Phi_0\\text{{ 决定的常数}}}}+\\sum_{{t=1}}^\\infty \\beta^t\\underbrace{{\\big(C_e\\Phi_t^\\theta-u_\\Phi q\\Phi_t\\big)}}_{{h(\\Phi_t)}}.$$
    </div>
    <p>原文稳态 Euler 方程满足 $u_\\Phi q\\bar\\Phi=\\alpha\\xi\\,\\mathrm{{MC}}\\cdot Y=\\theta C_e\\bar\\Phi^\\theta$，即 $h'(\\bar\\Phi)=0$；但二阶导数 $h''(\\Phi)=\\theta(\\theta-1)C_e\\Phi^{{\\theta-2}}>0$（$\\forall\\,\\Phi>0$），故 $\\bar\\Phi$ 是 $h(\\Phi)$ 的<strong>严格全局极小点</strong>，且 $h(\\bar\\Phi)=(1-\\theta)C_e\\bar\\Phi^\\theta&lt;0=h(0)$。将稳态收入归一化为 $R=1$，稳态净利润占比与永久停购（$\\varphi_t\\equiv 0$，存量按 $\\Phi_t=(1-\\delta_\\Phi)^t\\bar\\Phi$ 衰减）现值分别为：</p>
    <div class="eq-box-manual">
      $$\\frac{{F_{{\\text{{SS}}}}}}{{R}}=\\frac{{1}}{{e}}\\left(1-\\frac{{\\delta_\\Phi}}{{u_\\Phi}}\\theta\\right),\\qquad V_{{\\text{{SS}}}}=\\frac{{F_{{\\text{{SS}}}}}}{{1-\\beta}},\\qquad V_{{\\text{{coast}}}}=\\frac{{1/e}}{{1-\\beta(1-\\delta_\\Phi)^\\theta}}.$$
    </div>
    <p>因每期 $h(\\Phi_t^{{\\text{{coast}}}})&gt;h(\\bar\\Phi)$，只要 $\\theta&gt;1$ 必有 $V_{{\\text{{coast}}}}&gt;V_{{\\text{{SS}}}}$。这证明：即使强行在原文线性定价框架外附加共同数据包采购上限 $\\varphi_{{i,t}}\\le\\bar\\varphi_t$ 封堵向上偏离，企业仍会选择永久停购。</p>
    <div class="table-scroll">
      <table class="acad-table">
        <thead>
          <tr>
            <th>经济设定</th>
            <th>参数</th>
            <th class="num">指数 $\\theta$</th>
            <th class="num">毛利占比</th>
            <th class="num">数据支出</th>
            <th class="num">净利 $F/R$</th>
            <th class="num">稳态 $V_{{\\text{{SS}}}}$</th>
            <th class="num">停购 $V_{{\\text{{coast}}}}$</th>
          </tr>
        </thead>
        <tbody>
          <tr>
            <td>封闭经济基准</td>
            <td>$\\rho=21,\\ \\xi=1.0$</td>
            <td class="num">20/3 (6.667)</td>
            <td class="num">{pct(closed['gross_profit_share'])}</td>
            <td class="num">{pct(closed['data_spend_share'])}</td>
            <td class="num neg">{pct(closed['net_profit_share'])}</td>
            <td class="num neg">{closed['v_ss']:.3f}</td>
            <td class="num pos">+{closed['v_coast']:.3f}</td>
          </tr>
          <tr>
            <td>开放经济基准</td>
            <td>$m=5,\\ \\xi=1.0$</td>
            <td class="num">4/3 (1.333)</td>
            <td class="num">{pct(open10['gross_profit_share'])}</td>
            <td class="num">{pct(open10['data_spend_share'])}</td>
            <td class="num">{pct(open10['net_profit_share'])}</td>
            <td class="num">{open10['v_ss']:.3f}</td>
            <td class="num pos">{open10['v_coast']:.3f} ({open10['v_coast_over_v_ss']:.2f}×)</td>
          </tr>
          <tr>
            <td>开放盈亏临界</td>
            <td>$m=5,\\ \\xi=139/132\\approx 1.053$</td>
            <td class="num">139/99 (1.404)</td>
            <td class="num">{pct(open_zero['gross_profit_share'])}</td>
            <td class="num">{pct(open_zero['data_spend_share'])}</td>
            <td class="num">0.00%</td>
            <td class="num">0.000</td>
            <td class="num pos">{open_zero['v_coast']:.3f}</td>
          </tr>
          <tr>
            <td>开放高数据重要性</td>
            <td>$m=5,\\ \\xi=1.5$</td>
            <td class="num">2.000</td>
            <td class="num">{pct(open15['gross_profit_share'])}</td>
            <td class="num">{pct(open15['data_spend_share'])}</td>
            <td class="num neg">{pct(open15['net_profit_share'])}</td>
            <td class="num neg">{open15['v_ss']:.3f}</td>
            <td class="num pos">{open15['v_coast']:.3f}</td>
          </tr>
          <tr>
            <td>开放 Table 2 上界</td>
            <td>$m=5,\\ \\xi=1.75$</td>
            <td class="num">7/3 (2.333)</td>
            <td class="num">{pct(open175['gross_profit_share'])}</td>
            <td class="num">{pct(open175['data_spend_share'])}</td>
            <td class="num neg">{pct(open175['net_profit_share'])}</td>
            <td class="num neg">{open175['v_ss']:.3f}</td>
            <td class="num pos">{open175['v_coast']:.3f}</td>
          </tr>
        </tbody>
      </table>
    </div>

    <h4>2.3 改错一：四条可落地的方程替换方案</h4>
    <div class="repair-grid">
      <div class="repair-card green">
        <div class="repair-tag">方案 1A · 推荐新基准</div>
        <h5>有界有效数据服务 $g(\\Phi)$</h5>
        <p>将式 (4)、(7) 中的 $\\Phi_i^\\xi$ 替换为饱和函数：</p>
        <div class="eq-box-manual">
          $$g(\\Phi)=\\bar g\\exp\\!\\left\\{{\\frac{{\\xi}}{{\\kappa}}\\left[1-\\left(\\frac{{\\Phi}}{{\\bar\\Phi}}\\right)^{{-\\kappa}}\\right]\\right\\}},\\quad \\kappa&gt;0$$
        </div>
        <p>稳态处保留局部弹性 $\\varepsilon_g(\\bar\\Phi)=\\xi$，远端收敛至 $\\bar g e^{{\\xi/\\kappa}}$；数据 Euler 将固定 $\\xi$ 改为状态弹性 $\\varepsilon_g(\\Phi_{{t+1}})=\\xi(\\Phi_{{t+1}}/\\bar\\Phi)^{{-\\kappa}}$。SymPy 验证稳态局部严格凹性要求 $\\kappa&gt;\\theta-1$（封闭基准 $\\kappa&gt;{bounded['kappa_min_closed']:.3f}$，开放基准 $\\kappa&gt;{bounded['kappa_min_open']:.3f}$），并须同步校验 $V_{{\\text{{SS}}}}\\ge V_{{\\text{{coast}}}}$。</p>
      </div>
      <div class="repair-card green">
        <div class="repair-tag">方案 1B · 技术凹化</div>
        <h5>CRS 生产函数或凹性约束</h5>
        <p>改写为联合规模报酬不变 Cobb–Douglas 技术：</p>
        <div class="eq-box-manual">
          $$\\begin{{aligned}}Y_i &= A\\Phi_i^{{\\alpha_D}}k_i^{{\\alpha_K}}n_i^{{1-\\alpha_D-\\alpha_K}}, \\\\ \\theta_{{\\text{{CRS}}}} &= \\frac{{\\alpha_D(e-1)}}{{1+\\alpha_D(e-1)}}\\in(0,1)\\end{{aligned}}$$
        </div>
        <p>在封闭 $\\rho=21$ 下，$\\alpha_D=10\\%, 25\\%, 40\\%$ 时 $\\theta_{{\\text{{CRS}}}}$ 分别为 {crs['alpha_D_10pct']['theta_closed']:.3f}、{crs['alpha_D_25pct']['theta_closed']:.3f}、{crs['alpha_D_40pct']['theta_closed']:.3f}，稳态净利润占比分别为 {pct(crs['alpha_D_10pct']['net_profit_share_closed'])}、{pct(crs['alpha_D_25pct']['net_profit_share_closed'])}、{pct(crs['alpha_D_40pct']['net_profit_share_closed'])}。若保留递增报酬形式，则须施加 $\\alpha\\xi(e-1)&lt;1$。</p>
      </div>
      <div class="repair-card nankai">
        <div class="repair-tag">方案 1C · 合同重构</div>
        <h5>有限数据包与固定接入许可费</h5>
        <p>在 $0\\le\\varphi_{{i,t}}\\le\\bar\\varphi_t$ 基础上，废除线性单价采购 FOC，改为固定接入许可费 $F_{{\\text{{lic}},t}}$（或两部定价菜单）：企业订阅决策满足动态参与约束 $V(\\text{{订阅}})\\ge V_{{\\text{{coast}}}}$，数据商零利润条件改写为：</p>
        <div class="eq-box-manual">
          $$\\int_0^1 F_{{\\text{{lic}},i,t}}\\,di=P_{{D,t}}D_t+w_t(l_{{H,t}}+l_{{H,t}}^*)$$
        </div>
      </div>
      <div class="repair-card blue">
        <div class="repair-tag">方案 1D · 稳健性对照</div>
        <h5>企业侧凸安装成本</h5>
        <p>引入数据治理与接入成本 $\\Gamma(\\varphi_t)=\\frac{{\\kappa_c}}{{1+\\nu}}\\varphi_t^{{1+\\nu}}$（资源约束同步扣除），Euler 左侧变为 $P_{{\\varphi,t}}+\\Gamma'(\\varphi_t)$。因要求 $1+\\nu&gt;\\theta$（封闭基准需 $1+\\nu&gt;20/3$），曲率较高，定位为稳健性检验。</p>
      </div>
    </div>
  </div>

  <div class="manual-block" id="app-flaw2">
    <h3>三、硬伤二详解：开放经济嵌套 CES 加成错误与逐式修复</h3>
    <p>CCWZ §2.2 式 (6) 将 Galí–Monacelli（2005）的两层嵌套顺序倒置：外层按 $\\rho=21$ 聚合连续品种 $i\\in[0,1]$，内层批发品 $Y_{{i,t}}=(Y_{{H,i,t}}^{{(m-1)/m}}+Y_{{F,i,t}}^{{(m-1)/m}})^{{m/(m-1)}}$ 内仅有本国与外国<strong>两家离散厂商</strong>。合并两层需求得 $Y_{{H,i,t}}=P_{{H,i,t}}^{{-m}}P_{{i,t}}^{{m-\\rho}}Y_t$。因单家企业调价直接推动品种价格指数 $P_{{i,t}}$（弹性等于市场份额 $s_H$），严格需求弹性为 Atkeson–Burstein（2008）加权形式（SymPy 验证）：</p>
    <div class="eq-box-manual red">
      $$\\varepsilon_{{H,i,t}}=m(1-s_{{H,i,t}})+\\rho\\,s_{{H,i,t}}\\xrightarrow{{m=5,\\ \\rho=21,\\ s_H=0.5}}\\varepsilon_H={ces['true_elasticity_eps_H']:.0f}\\implies \\mu_{{\\text{{AB}}}}=\\frac{{13}}{{12}}\\approx {ces['markup_open_atkeson_burstein']:.3f}.$$
    </div>
    <p>原文 Appendix A.2 在求导前提前将均衡归一化 $P_{{i,t}}=1$ 代入并冻结 $Y_{{i,t}}$，得出错误固定加成 $m/(m-1)={ces['markup_open_ccwz']:.2f}$，致使 $\\rho=21$ 在开放经济中消失，制造出封闭（${ces['markup_closed_ccwz']:.2f}$，净加成 $5\\%$）到开放（${ces['markup_open_ccwz']:.2f}$，净加成 $25\\%$）的 5 倍净加成率跳变。</p>
    <div class="callout-grid">
      <div class="callout-card green">
        <div class="callout-title">改法 A（推荐）：恢复标准 Galí–Monacelli 嵌套顺序</div>
        <p>外层按弹性 $m$ 合并国别商品篮子 $Y_t=(Y_{{H,t}}^{{(m-1)/m}}+Y_{{F,t}}^{{(m-1)/m}})^{{m/(m-1)}}$，内层按弹性 $\\rho$ 聚合连续企业 $Y_{{H,t}}=(\\int_0^1 Y_{{H,i,t}}^{{(\\rho-1)/\\rho}}di)^{{\\rho/(\\rho-1)}}$。单家零测度企业无法影响 $P_H$，封闭与开放加成统一为 $\\rho/(\\rho-1)=1.05$。</p>
      </div>
      <div class="callout-card blue">
        <div class="callout-title">改法 B：保留原嵌套并采用严格 Atkeson–Burstein 可变加成</div>
        <p>将开放定价改写为 $P_{{H,i,t}}=\\frac{{\\varepsilon_{{H,i,t}}}}{{\\varepsilon_{{H,i,t}}-1}}\\mathrm{{MC}}_t$（其中 $\\varepsilon_{{H,i,t}}=m(1-s_{{H,i,t}})+\\rho s_{{H,i,t}}$），外国市场按 $s_{{H,i,t}}^*$ 对称写出，并同步校验基于 $\\varepsilon_H$ 的企业凹性条件。</p>
      </div>
    </div>
  </div>

  <div class="manual-block" id="app-flaw34">
    <h3>四、硬伤三、硬伤四与三处局部修正及重算路线</h3>
    <div class="callout-grid">
      <div class="callout-card red">
        <div class="callout-title">硬伤三：壁垒楔子缺少宏观会计去向与三条闭合方程</div>
        <p>加总两国批发商、中间品企业、数据商与家庭预算后（SymPy 符号验证），世界经常账户每期净漏出：</p>
        <div class="eq-box-manual red">
          $$\\begin{{aligned}}\\Delta_{{\\text{{leak}},t}} &= (d_P-1)P_F Y_F+(d_P^*-1)P_H^*Y_H^* \\\\ &\\quad +(d_D^*f_t-1)P_{{\\varphi,F}}\\varphi_F+(d_D f_t^*-1)P_{{\\varphi,H}}^*\\varphi_H^*.\\end{{aligned}}$$
        </div>
        <p>缺失关税返还使提税失去一阶税收红利，偏向得出 Figure 5(b) 的 $d_P=1$ 角点解。<strong>修复三条口径任选其一并严格贯穿全系统：</strong>（1）<em>关税返还</em>：家庭预算加 $T_t=(d_P-1)P_F Y_F+(d_D^*f_t-1)P_{{\\varphi,F}}\\varphi_F$（外国对称，世界漏出严格归零）；（2）<em>真实冰山损耗</em>：生产约束改为 $Y_H+d_P^*Y_H^*=A(\\Phi^\\xi k)^\\alpha n^{{1-\\alpha}}$ 与 $d_D\\varphi_H^*=BD^\\gamma(l_H^*)^{{1-\\gamma}}$；（3）<em>合规服务部门</em>：将合规劳动计入劳动出清。</p>
      </div>
      <div class="callout-card red">
        <div class="callout-title">硬伤四：不对称稳态单位权重风险分担与修复</div>
        <p>家庭预算（p. 10）仅含无风险债券，均衡定义（p. 13）却硬套 $(C_t^*/C_t)^{{-\\sigma}}=P_t^*$。在 $\\sigma=2$ 下推出 $P^*C^*/C=\\sqrt{{P^*}}$：当本国 $\\xi&gt;\\xi^*$、物价偏低（$P^*&gt;1$）时，单位权重强制高 $\\xi$ 国向低 $\\xi$ 国进行永久性净消费转移，人为扭曲 Figure 1–4 与 Table 2。</p>
        <p><strong>修复方案：</strong>不对称稳态比较改用贸易平衡闭合 $P_H^*Y_H^*+p_H^*\\varphi_H^*=P_F Y_F+p_F\\varphi_F$（零净对外资产 $B=0$）；若在动态中采用完备市场，须写出带内生 Pareto 权重的 $(C_t^*/C_t)^{{-\\sigma}}=\\vartheta P_t^*$ 并由期初跨期预算约束确定 $\\vartheta$。</p>
      </div>
    </div>

    <h4>4.1 同步清理的三处局部方程不一致</h4>
    <div class="table-scroll">
      <table class="acad-table">
        <thead>
          <tr>
            <th>局部修正项</th>
            <th>原文写法</th>
            <th>修正方程</th>
            <th>定量影响</th>
          </tr>
        </thead>
        <tbody>
          <tr>
            <td>随机 Euler 联合期望</td>
            <td>$Q_{{t,t+1}}\\mathbb{{E}}_t[X_{{t+1}}]$ 将随机折现因子提至期望外</td>
            <td>$q_t=\\mathbb{{E}}_t\\big[M_{{t,t+1}}(\\alpha\\xi\\frac{{T_{{t+1}}}}{{\\Phi_{{t+1}}}}\\mathrm{{MC}}_{{t+1}}+(1-\\delta_\\Phi)q_{{t+1}})\\big]$</td>
            <td>补齐风险溢价协方差项，确保非线性动态精确</td>
          </tr>
          <tr>
            <td>数据商价格约束</td>
            <td>式 (A.5) 将 $P_{{i,\\varphi,t}}$ 设为无约束最大化变量</td>
            <td>显式施加竞争限价 $P_{{i,\\varphi,t}}\\le P_{{\\varphi,t}}$ 或改写为价格接受要素优化</td>
            <td>消除数据商线性目标随价格无界发散的形式漏洞</td>
          </tr>
          <tr>
            <td>禁流 CES 归一化对齐</td>
            <td>§2.3 仅商品贸易直接令 $\\varphi_t=\\varphi_{{H,t}}$</td>
            <td>对齐式 (9) 当 $\\varphi_F\\to 0$ 的极限 $\\chi^{{1/(\\omega-1)}}\\varphi_H$（基准 $\\chi=0.5, \\omega=5$ 时缩放因子为 {local['data_ces_ban_limit_factor']:.4f}）</td>
            <td>消除禁流基准与极高壁垒极限之间 15.91% 的有效数据断层</td>
          </tr>
        </tbody>
      </table>
    </div>

    <h4>4.2 修复后的四步重算顺序</h4>
    <ol class="roadmap-list">
      <li><strong>锁定企业技术与嵌套结构：</strong>选定有界数据服务 $g(\\Phi)$ 或 CRS 生产函数，并恢复标准 Galí–Monacelli 商品嵌套。</li>
      <li><strong>重标封闭经济稳态：</strong>核验局部与全局二阶条件、$F/Y&gt;0$ 及 $V_{{\\text{{SS}}}}\\ge V_{{\\text{{coast}}}}$，重新标定 $\\xi, \\kappa, B$。</li>
      <li><strong>重解五种开放制度与 Table 2：</strong>在贸易平衡闭合（$B=0$）与统一归一化口径下重算 Figure 1–4 福利曲线、参与区间与跨国分工错位。</li>
      <li><strong>重算最优政策博弈与脉冲响应：</strong>在家庭预算补齐关税返还 $T_t, T_t^*$ 后重算 Figure 5–6，并在联合期望随机 Euler 下重算 Figure 7–11。</li>
    </ol>
  </div>
</section>
"""


def render_extensions_appendix(data: dict) -> str:
    crs = data["repairs"]["crs_production"]["examples"]
    checks_count = len(data["checks"])
    passed_count = sum(1 for v in data["checks"].values() if v)

    def pct(val: float) -> str:
        return f"{val * 100:.2f}%"

    return f"""
<section class="appendix-manual" id="extensions-reference">
  <div class="section-banner banner-green">
    <div class="banner-eyebrow">专题速查附录 · 扩展模型核心方程与范式闭合对照</div>
    <h2>三条扩展模型推导总览与六类范式闭合机制速查</h2>
    <p>汇总 CCWZ 修复底座上的三条模块化扩展路径（路线 A 安全许可、路线 B 质量与算力互补、路线 C 内生吸收能力）核心解析方程，以及 2020–2026 年六类数据贸易范式的有限最优闭合机制（底层修正方程全部通过 {passed_count}/{checks_count} 项符号与数值校验）。</p>
  </div>

  <div class="manual-block" id="ext-app-routes">
    <h3>一、三条扩展模型核心解析方程速查</h3>
    <div class="repair-grid">
      <div class="repair-card nankai">
        <div class="repair-tag">路线 A · 跨境安全许可与合规合同</div>
        <h5>连续出口比例 $x$、安全投入 $e$ 与固定合规成本 $F$</h5>
        <p>消去加工劳动后化简为三变量联合目标：</p>
        <div class="eq-box-manual">
          $$\\begin{{aligned}}
          G(D,x,e) &= (v_H+v_F x)D \\\\
                   &\\quad - kD^2(1+bx^2 e^{{-se}}) \\\\
                   &\\quad - \\tfrac{{h_e}}{{2}}e^2 - F\\mathbf{{1}}_{{\\{{x&gt;0\\}}}}
          \\end{{aligned}}$$
        </div>
        <p>条件最优供数与安全投入闭式解（$W$ 为 Lambert $W$ 主实分支）：</p>
        <div class="eq-box-manual">
          $$D^{{\\text{{opt}}}} = \\frac{{v_H+v_F x}}{{2k(1+bx^2 e^{{-se}})}}$$
          $$e^{{\\text{{opt}}}} = \\frac{{1}}{{s}}\\,W\\!\\left(\\frac{{kbs^2 D^2 x^2}}{{h_e}}\\right)$$
        </div>
        <p>仅当开通出口的净增量 $\\Delta&gt;F$ 时才开通（广延边际）；资源约束扣除 $\\frac{{h_e}}{{2}}e_t^2+F\\mathbf{{1}}_{{\\{{x_t&gt;0\\}}}}$。</p>
      </div>
      <div class="repair-card green">
        <div class="repair-tag">路线 B · 数据质量折算与算力对数互补</div>
        <h5>有效单位 $z_F=\\upsilon_F\\varphi_F$ 与双饱和算力乘数</h5>
        <p>物理流量质量弹性为 $\\omega-1$（$\\omega&lt;1$ 时提质减量增效）；以算力服务 $\\mathcal{{M}}_t$ 替换无限幂函数：</p>
        <div class="eq-box-manual">
          $$T_t = A_t K_t^\\alpha n_t^{{1-\\alpha}}\\exp\\!\\left[\\zeta\\frac{{\\Phi_t}}{{k_0+\\Phi_t}}\\frac{{\\mathcal{{M}}_t}}{{m_0+\\mathcal{{M}}_t}}\\right]$$
          $$\\frac{{\\partial^2\\ln T}}{{\\partial\\Phi\\,\\partial\\mathcal{{M}}}} = \\frac{{\\zeta k_0 m_0}}{{(k_0+\\Phi)^2(m_0+\\mathcal{{M}})^2}} &gt; 0$$
        </div>
        <p>乘数恒处于 $[1, e^\\zeta)$，天然闭合单企业有限最优；算力消耗 $c_M\\mathcal{{M}}_t$ 计入总资源约束。</p>
      </div>
      <div class="repair-card blue">
        <div class="repair-tag">路线 C · 研发训练与内生吸收能力积累</div>
        <h5>能力状态 $H_t$、双 Euler 与稳态追赶比</h5>
        <p>能力按 $H_{{t+1}}=(1-\\delta_H)H_t+\\zeta_H R_t^a\\Phi_t^{{1-a}}$ 积累，最优训练投入与稳态追赶比满足：</p>
        <div class="eq-box-manual">
          $$\\begin{{aligned}}
          R_t &= (\\zeta_H a v_t)^{{\\frac{{1}}{{1-a}}}}\\Phi_t, \\\\
          \\frac{{H}}{{\\Phi}} &= \\frac{{\\zeta_H^{{\\frac{{1}}{{1-a}}}}(a v)^{{\\frac{{a}}{{1-a}}}}}}{{\\delta_H}}.
          \\end{{aligned}}$$
        </div>
        <p>须配合 $(\\alpha\\xi+\\nu)(e-1)&lt;1$ 或有界服务 $g(\\Phi)$ 确保双状态联合凹性，资源约束为 $Y_t=C_t+I_t+R_t$。</p>
      </div>
      <div class="repair-card green">
        <div class="repair-tag">修复底座 · CRS 与结构校验锚点</div>
        <h5>规模报酬不变（$\\rho=21$）与四项闭合基准</h5>
        <p>在 CRS 技术下，经营毛利指数恒满足：</p>
        <div class="eq-box-manual">
          $$\\begin{{aligned}}
          Y_i &= A\\Phi_i^{{\\alpha_D}}k_i^{{\\alpha_K}}n_i^{{1-\\alpha_D-\\alpha_K}}, \\\\
          \\theta_{{\\text{{CRS}}}} &= \\frac{{\\alpha_D(e-1)}}{{1+\\alpha_D(e-1)}} &lt; 1
          \\end{{aligned}}$$
        </div>
        <p>当 $\\alpha_D=10\\%, 25\\%, 40\\%$ 时，$\\theta_{{\\text{{CRS}}}}$ 分别为 {crs['alpha_D_10pct']['theta_closed']:.3f}、{crs['alpha_D_25pct']['theta_closed']:.3f}、{crs['alpha_D_40pct']['theta_closed']:.3f}，稳态净利润占比为 {pct(crs['alpha_D_10pct']['net_profit_share_closed'])}、{pct(crs['alpha_D_25pct']['net_profit_share_closed'])}、{pct(crs['alpha_D_40pct']['net_profit_share_closed'])}。同步恢复 Galí–Monacelli 嵌套、补齐关税返还 $T_t, T_t^*$ 与贸易平衡 $B=0$ 后即可作为三条扩展的统一底座。</p>
      </div>
    </div>
  </div>

  <div class="manual-block" id="ext-app-paradigms">
    <h3>二、六类跨境数据流建模范式的有限最优闭合对照</h3>
    <div class="table-scroll">
      <table class="acad-table">
        <thead>
          <tr>
            <th>建模范式与代表文献</th>
            <th>数据进入方式</th>
            <th>有限最优闭合机制</th>
            <th>核心政策与实证量级</th>
          </tr>
        </thead>
        <tbody>
          <tr>
            <td><strong>CCWZ 原模型 (2023/2025)</strong></td>
            <td>原始 $D\\to$ 加工 $\\varphi\\to$ 企业存量 $\\Phi^{{\\alpha\\xi}}$</td>
            <td><span class="tag-pill red">未闭合</span> 封闭 $\\theta=20/3$（净利 $-17.85\\%$），开放 $\\theta=4/3$（停购 $4.666$ 对 $1.007$）</td>
            <td>双向数据流将可行贸易区间从 $[0.75, 1.22]$ 扩至 $[0.48, 1.61]$</td>
          </tr>
          <tr>
            <td><strong>多行业量化（王永进等 2025；2026）</strong></td>
            <td>行业外部数据规模 $(D_n^j)^{{\\psi_j}}$；算力中间商</td>
            <td>行业外部性（单企业视总规模外生），自动满足利润凹性</td>
            <td>GDPR 降欧 $0.37\\%$、全球 $0.17\\%$、中 $0.01\\%$；中国最优扶持 $+0.07\\%$</td>
          </tr>
          <tr>
            <td><strong>需求网络与选址（Dubus 2026；Kässi 2026）</strong></td>
            <td>跨国用户数据网络；本地合规配额约束</td>
            <td>自由进入零利润闭合品种数，或外生合规配额上界</td>
            <td>CES 无需协调、VES 单边过度开放；下游数据中心开业 $+49\\%$</td>
          </tr>
          <tr>
            <td><strong>信息预测饱和（Farboodi–Veldkamp 2026 <em>ReStud</em>）</strong></td>
            <td>交易生成含噪信号，Kalman 滤波更新精度存量</td>
            <td>随机状态演化赋予预测误差正下界，边际信息回报天然饱和</td>
            <td>2018 美国数据易货致 GDP 漏计上限约 $6\\%$；解释加成背离约 $82\\%$</td>
          </tr>
          <tr>
            <td><strong>算力互补与研发增长（Demirer <em>JPE</em>；Sun–Trefler <em>JIE</em>；JT；Cong；Lee）</strong></td>
            <td>CES 数据—算力互补；AI 算法互补；国家研发部门</td>
            <td>参数凹性红线（JT $\\eta&lt;1/\\sigma$；Cong $\\eta(\\gamma-1)&lt;1$）或研发部门归口</td>
            <td>欧云存储 $-25\\%$–$26\\%$、弹性 $0.33$–$0.44$；严限制降 AI 乘数 $13.2\\to 7.5$</td>
          </tr>
          <tr>
            <td><strong>平台合同与治理因果（Bergemann 2024 <em>AER</em>；Ferracane 2026；OECD–WTO 2025）</strong></td>
            <td>平台精准定向广告；开放/条件/控制三类治理</td>
            <td>有限信号与估值空间机制设计；异质企业全球贸易均衡</td>
            <td>碎片化降全球 GDP $4.5\\%$、DFFT 增 $1.77\\%$；日企 TFP 滞后 $+5\\%$–$6\\%$</td>
          </tr>
        </tbody>
      </table>
    </div>
  </div>
</section>
"""


SHARED_CSS = """
:root {
  --bg: #FFFFFF;
  --surface: #FAFBFD;
  --ink: #1F2937;
  --muted: #5B6472;
  --line: #DCE2EA;
  --line-nankai: #D9C3D3;
  --nankai: #6E1B57;
  --nankai-dark: #541242;
  --nankai-soft: #F7F2F6;
  --blue: #1E4E8C;
  --blue-soft: #F3F6FA;
  --teal: #0F766E;
  --teal-soft: #EEF8F6;
  --red: #B42318;
  --red-soft: #FDF2F2;
  --red-border: #F2C4C0;
  --green: #1B6B46;
  --green-soft: #EEF7F2;
  --green-border: #B7DEC9;
  --sidebar-w: 276px;
}

* { box-sizing: border-box; }
html { scroll-behavior: smooth; }
body {
  margin: 0;
  background: var(--bg);
  color: var(--ink);
  font-family: "Microsoft YaHei", "Noto Sans SC", "PingFang SC", "Helvetica Neue", Arial, sans-serif;
  font-size: 15.5px;
  line-height: 1.72;
}

.masthead {
  position: sticky;
  top: 0;
  z-index: 50;
  background: rgba(255, 255, 255, 0.96);
  backdrop-filter: blur(8px);
  border-bottom: 2px solid var(--nankai);
}
.masthead-inner {
  max-width: 1360px;
  margin: 0 auto;
  padding: 12px 24px;
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: 16px;
}
.brand {
  display: flex;
  align-items: center;
  gap: 12px;
  min-width: 0;
}
.brand-logo {
  width: 38px;
  height: 38px;
  object-fit: contain;
  flex-shrink: 0;
}
.brand-title {
  font-size: 16px;
  font-weight: 700;
  color: var(--nankai);
  line-height: 1.25;
}
.brand-sub {
  font-size: 12.5px;
  color: var(--muted);
}
.mast-actions {
  display: flex;
  align-items: center;
  gap: 8px;
  flex-shrink: 0;
  flex-wrap: wrap;
}
.btn {
  display: inline-flex;
  align-items: center;
  gap: 6px;
  padding: 6px 12px;
  border-radius: 6px;
  font-size: 13px;
  font-weight: 600;
  text-decoration: none;
  cursor: pointer;
  border: 1px solid var(--line-nankai);
  color: var(--nankai);
  background: var(--nankai-soft);
  transition: background .15s, color .15s;
}
.btn:hover {
  background: var(--nankai);
  color: #FFFFFF;
}
.btn-primary {
  background: var(--nankai);
  color: #FFFFFF;
  border-color: var(--nankai);
}
.btn-primary:hover {
  background: var(--nankai-dark);
}

.page-shell {
  max-width: 1360px;
  margin: 0 auto;
  padding: 28px 24px 72px;
  display: grid;
  grid-template-columns: var(--sidebar-w) minmax(0, 1fr);
  gap: 32px;
  align-items: start;
}

.sidebar {
  position: sticky;
  top: 78px;
  max-height: calc(100vh - 96px);
  overflow-y: auto;
  padding: 16px;
  border: 1px solid var(--line);
  border-top: 3px solid var(--nankai);
  border-radius: 10px;
  background: var(--surface);
}
.nav-group-title {
  margin: 12px 0 6px;
  padding-bottom: 4px;
  border-bottom: 1px solid var(--line);
  font-size: 12px;
  font-weight: 700;
  letter-spacing: 0.03em;
  color: var(--nankai);
}
.nav-group-title:first-child { margin-top: 0; }
.nav-link {
  display: flex;
  justify-content: space-between;
  align-items: center;
  gap: 8px;
  padding: 6px 8px;
  margin: 2px 0;
  border-radius: 6px;
  color: var(--ink);
  text-decoration: none;
  font-size: 13px;
  line-height: 1.35;
}
.nav-link small {
  color: var(--muted);
  font-size: 11.5px;
  flex-shrink: 0;
}
.nav-link:hover {
  background: var(--nankai-soft);
  color: var(--nankai);
}
.nav-link.nav-audit:hover {
  background: var(--red-soft);
  color: var(--red);
}
.nav-link.nav-repair:hover {
  background: var(--green-soft);
  color: var(--green);
}

.main-col { min-width: 0; }
.hero-panel {
  padding: 28px 30px;
  margin-bottom: 28px;
  border: 1px solid var(--line-nankai);
  border-left: 6px solid var(--nankai);
  border-radius: 10px;
  background: linear-gradient(135deg, #FFFFFF 0%, #FAF5F9 100%);
}
.hero-eyebrow {
  font-size: 12.5px;
  font-weight: 700;
  letter-spacing: 0.06em;
  color: var(--nankai);
  margin-bottom: 6px;
}
.hero-panel h1 {
  margin: 0 0 6px;
  font-size: 28px;
  line-height: 1.25;
  color: var(--ink);
}
.hero-en {
  font-size: 15px;
  color: var(--muted);
  font-style: italic;
  margin-bottom: 12px;
}
.hero-meta {
  display: flex;
  flex-wrap: wrap;
  gap: 10px 18px;
  font-size: 13.5px;
  color: var(--ink);
  margin-top: 10px;
}
.hero-meta span {
  padding: 3px 10px;
  border-radius: 999px;
  background: #FFFFFF;
  border: 1px solid var(--line);
}

.chapter-block { margin-bottom: 34px; }
.sec-head-bar {
  display: flex;
  align-items: center;
  justify-content: space-between;
  padding: 10px 16px;
  margin-bottom: 16px;
  border-radius: 8px;
  background: var(--nankai-soft);
  border-left: 5px solid var(--nankai);
}
.sec-head-bar.is-audit {
  background: var(--red-soft);
  border-left-color: var(--red);
}
.sec-head-bar.is-repair {
  background: var(--green-soft);
  border-left-color: var(--green);
}
.sec-head-bar h2 {
  margin: 0;
  font-size: 19px;
  color: var(--nankai);
}
.sec-head-bar.is-audit h2 { color: var(--red); }
.sec-head-bar.is-repair h2 { color: var(--green); }
.sec-count {
  font-size: 12.5px;
  font-weight: 700;
  color: var(--muted);
}

.slide-card {
  margin-bottom: 18px;
  padding: 18px 22px;
  border: 1px solid var(--line);
  border-radius: 10px;
  background: #FFFFFF;
  box-shadow: 0 1px 2px rgba(15, 23, 42, 0.03);
  scroll-margin-top: 84px;
}
.slide-card.is-audit { border-left: 4px solid var(--red); }
.slide-card.is-repair { border-left: 4px solid var(--green); }
.slide-card.is-divider { background: #FCFDFF; border-left: 4px solid var(--blue); }
.slide-card.is-appendix { background: #FAFBFD; border-left: 4px solid var(--muted); }

.slide-card-head {
  display: flex;
  justify-content: space-between;
  align-items: center;
  flex-wrap: wrap;
  gap: 8px;
  margin-bottom: 8px;
}
.slide-head-left {
  display: flex;
  align-items: center;
  flex-wrap: wrap;
  gap: 8px;
}
.slide-badge {
  display: inline-block;
  padding: 2px 9px;
  border-radius: 999px;
  font-size: 12px;
  font-weight: 700;
}
.badge-nankai { background: var(--nankai-soft); color: var(--nankai); }
.badge-blue { background: var(--blue-soft); color: var(--blue); }
.badge-red { background: var(--red-soft); color: var(--red); }
.badge-green { background: var(--green-soft); color: var(--green); }
.badge-muted { background: #EEF2F6; color: #475569; }

.slide-kicker { font-size: 12px; color: var(--muted); }
.slide-jump {
  font-size: 12.5px;
  font-weight: 600;
  color: var(--nankai);
  text-decoration: none;
}
.slide-jump:hover { text-decoration: underline; }
.slide-title {
  margin: 0 0 10px;
  font-size: 18px;
  line-height: 1.35;
  color: var(--ink);
}
.cue-row {
  display: flex;
  flex-wrap: wrap;
  gap: 6px;
  margin-bottom: 10px;
}
.cue-pill {
  font-size: 12.5px;
  padding: 3px 10px;
  border-radius: 6px;
  background: var(--blue-soft);
  color: var(--blue);
  border: 1px solid #D7E3F3;
}

.eq-strip {
  margin: 10px 0 12px;
  padding: 12px 16px;
  border-radius: 8px;
  background: var(--nankai-soft);
  border-left: 3.5px solid var(--nankai);
  overflow-x: auto;
}
.slide-card.is-audit .eq-strip {
  background: var(--red-soft);
  border-left-color: var(--red);
}
.slide-card.is-repair .eq-strip {
  background: var(--green-soft);
  border-left-color: var(--green);
}
.eq-item + .eq-item {
  margin-top: 10px;
  padding-top: 10px;
  border-top: 1px dashed rgba(110, 27, 87, 0.22);
}
.eq-cap {
  font-size: 12.5px;
  font-weight: 700;
  color: var(--nankai);
  margin-bottom: 4px;
}
.slide-card.is-audit .eq-cap { color: var(--red); }
.slide-card.is-repair .eq-cap { color: var(--green); }
.eq-math { font-size: 15px; }

.takeaway-snippet {
  margin: 8px 0 12px;
  padding: 9px 14px;
  border-radius: 6px;
  background: var(--teal-soft);
  border-left: 3.5px solid var(--teal);
  font-size: 14px;
}

.speech-box {
  margin-top: 8px;
  padding: 12px 16px;
  border-radius: 8px;
  background: var(--surface);
  border: 1px solid var(--line);
}
.speech-label {
  font-size: 12px;
  font-weight: 700;
  color: var(--nankai);
  letter-spacing: 0.04em;
  margin-bottom: 6px;
}
.speech-box p { margin: 0 0 8px; text-align: justify; }
.speech-box p:last-child { margin-bottom: 0; }
.slide-foot { margin-top: 10px; font-size: 12.5px; color: var(--muted); }
.slide-foot a { color: var(--nankai); }

.appendix-manual {
  margin-top: 44px;
  padding-top: 16px;
  border-top: 3px solid var(--nankai);
}
.section-banner {
  padding: 22px 26px;
  border-radius: 10px;
  margin-bottom: 24px;
  border: 1px solid var(--red-border);
  border-left: 6px solid var(--red);
  background: var(--red-soft);
}
.section-banner.banner-green {
  border-color: var(--green-border);
  border-left-color: var(--green);
  background: var(--green-soft);
}
.banner-eyebrow {
  font-size: 12px;
  font-weight: 700;
  color: var(--red);
  letter-spacing: 0.05em;
  margin-bottom: 4px;
}
.section-banner.banner-green .banner-eyebrow { color: var(--green); }
.section-banner h2 { margin: 0 0 8px; font-size: 24px; color: var(--ink); }
.section-banner p { margin: 0; font-size: 14.5px; color: #374151; }

.manual-block {
  margin-bottom: 28px;
  padding: 20px 24px;
  border: 1px solid var(--line);
  border-radius: 10px;
  background: #FFFFFF;
  scroll-margin-top: 84px;
}
.manual-block h3 {
  margin: 0 0 12px;
  padding-bottom: 8px;
  border-bottom: 1.5px solid var(--line-nankai);
  font-size: 19px;
  color: var(--nankai);
}
.manual-block h4 { margin: 18px 0 8px; font-size: 16px; color: var(--blue); }
.manual-block p { margin: 0 0 10px; text-align: justify; }

.eq-box-manual {
  margin: 10px 0 12px;
  padding: 10px 14px;
  border-radius: 8px;
  background: var(--nankai-soft);
  border-left: 4px solid var(--nankai);
  max-width: 100%;
  overflow-x: auto;
}
.repair-card .eq-box-manual,
.callout-card .eq-box-manual {
  font-size: 0.86em;
  padding: 8px 10px;
}
.eq-box-manual.red { background: var(--red-soft); border-left-color: var(--red); }
mjx-container[display="true"] {
  max-width: 100%;
  overflow-x: auto;
  overflow-y: hidden;
  padding: 2px 0;
}

.table-scroll { overflow-x: auto; margin: 12px 0; }
.acad-table {
  width: 100%;
  border-collapse: collapse;
  font-size: 13.2px;
  line-height: 1.48;
}
.acad-table thead th {
  padding: 8px 8px;
  text-align: left;
  color: var(--nankai);
  background: var(--nankai-soft);
  border-top: 2px solid var(--nankai);
  border-bottom: 1.5px solid var(--nankai);
  font-weight: 700;
}
.acad-table tbody td {
  padding: 7px 8px;
  border-bottom: 1px solid var(--line);
  vertical-align: top;
}
.acad-table tbody tr:last-child td { border-bottom: 2px solid var(--nankai); }
.acad-table .num { text-align: right; font-variant-numeric: tabular-nums; white-space: nowrap; }
.acad-table .neg { color: var(--red); font-weight: 700; }
.acad-table .pos { color: var(--green); font-weight: 700; }

.tag-pill {
  display: inline-block;
  padding: 2px 8px;
  border-radius: 999px;
  font-size: 12px;
  font-weight: 700;
  white-space: nowrap;
}
.tag-pill.red { background: var(--red-soft); color: var(--red); border: 1px solid var(--red-border); }

.callout-grid, .repair-grid {
  display: grid;
  grid-template-columns: repeat(2, minmax(0, 1fr));
  gap: 14px;
  margin: 12px 0;
}
.callout-card {
  min-width: 0;
  overflow-wrap: break-word;
  padding: 14px 16px;
  border-radius: 8px;
  border: 1px solid var(--line);
  border-top: 3px solid var(--nankai);
  background: var(--surface);
}
.callout-card.red { border-top-color: var(--red); background: #FFFAFA; }
.callout-card.green { border-top-color: var(--green); background: #F7FCF9; }
.callout-card.blue { border-top-color: var(--blue); background: #F8FAFD; }
.callout-title { font-size: 14.5px; font-weight: 700; color: var(--ink); margin-bottom: 6px; }

.repair-card {
  min-width: 0;
  overflow-wrap: break-word;
  padding: 15px 17px;
  border-radius: 8px;
  border: 1px solid var(--line);
  background: #FFFFFF;
}
.repair-card.green { border-left: 4px solid var(--green); background: #F8FCF9; }
.repair-card.nankai { border-left: 4px solid var(--nankai); background: #FCF9FB; }
.repair-card.blue { border-left: 4px solid var(--blue); background: #F7FAFD; }
.repair-tag { font-size: 12px; font-weight: 700; color: var(--green); margin-bottom: 4px; }
.repair-card.nankai .repair-tag { color: var(--nankai); }
.repair-card.blue .repair-tag { color: var(--blue); }
.repair-card h5 { margin: 0 0 6px; font-size: 15.5px; color: var(--ink); }
.repair-card p { margin: 0 0 8px; font-size: 14px; }
.repair-card p:last-child { margin-bottom: 0; }

.roadmap-list { margin: 8px 0 0 20px; padding: 0; }
.roadmap-list li { margin-bottom: 8px; }
code {
  padding: 1px 5px;
  border-radius: 4px;
  background: var(--nankai-soft);
  color: var(--nankai);
  font-size: 0.9em;
}
.doc-footer {
  margin-top: 32px;
  padding-top: 14px;
  border-top: 1px solid var(--line);
  font-size: 13px;
  color: var(--muted);
  display: flex;
  justify-content: space-between;
  flex-wrap: wrap;
  gap: 8px;
}

@media (max-width: 980px) {
  .page-shell { grid-template-columns: 1fr; }
  .sidebar { position: static; max-height: none; }
  .callout-grid, .repair-grid { grid-template-columns: 1fr; }
}

@media print {
  @page { size: A4; margin: 16mm 15mm 18mm; }
  .masthead, .sidebar, .slide-jump { display: none !important; }
  .page-shell { display: block; padding: 0; max-width: none; }
  body { font-size: 11pt; line-height: 1.55; }
  .slide-card, .manual-block, .eq-box-manual, .callout-card, .repair-card {
    break-inside: avoid;
    box-shadow: none;
  }
  .appendix-manual { break-before: page; }
}
"""


def build_document(
    *,
    slides: list[SlideEntry],
    section_order: list[tuple[str, str]],
    audit_sections: set[str],
    repair_sections: set[str],
    deck_href: str,
    page_title: str,
    brand_title: str,
    brand_sub: str,
    hero_eyebrow: str,
    hero_title: str,
    hero_en: str,
    hero_desc: str,
    extra_nav_html: str,
    mast_buttons_html: str,
    appendix_html: str,
    footer_left: str,
    check_data: dict,
) -> str:
    main_slides = [s for s in slides if "appendix" not in s.classes]
    app_slides = [s for s in slides if "appendix" in s.classes]

    grouped: dict[str, list[SlideEntry]] = {k: [] for k, _ in section_order}
    for s in slides:
        grouped[s.section_key].append(s)

    nav_links: list[str] = [
        f'<div class="nav-group-title">一、逐页演讲稿（{len(slides)} 页）</div>',
    ]
    for sec_key, sec_title in section_order:
        sec_slides = grouped[sec_key]
        if not sec_slides:
            continue
        first_idx = sec_slides[0].index
        last_idx = sec_slides[-1].index
        page_range = f"P{first_idx:02d}–P{last_idx:02d}" if first_idx != last_idx else f"P{first_idx:02d}"
        nav_cls = "nav-link"
        if sec_key in audit_sections:
            nav_cls += " nav-audit"
        elif sec_key in repair_sections:
            nav_cls += " nav-repair"
        nav_links.append(
            f'<a class="{nav_cls}" href="#sec-group-{sec_key}">'
            f'<span>{html.escape(sec_title)}</span><small>{page_range}</small></a>'
        )
    nav_links.append(extra_nav_html)

    sections_html: list[str] = []
    for sec_key, sec_title in section_order:
        sec_slides = grouped[sec_key]
        if not sec_slides:
            continue
        banner_cls = "sec-head-bar"
        if sec_key in audit_sections:
            banner_cls += " is-audit"
        elif sec_key in repair_sections:
            banner_cls += " is-repair"
        cards_html = "\n".join(
            render_slide_card(s, deck_href, audit_sections, repair_sections) for s in sec_slides
        )
        sections_html.append(
            f'<section class="chapter-block" id="sec-group-{sec_key}">\n'
            f'  <div class="{banner_cls}"><h2>{html.escape(sec_title)}</h2>'
            f'<span class="sec-count">{len(sec_slides)} 页</span></div>\n'
            f'{cards_html}\n'
            f'</section>'
        )

    passed = sum(1 for v in check_data["checks"].values() if v)
    total = len(check_data["checks"])

    return f"""<!doctype html>
<html lang="zh-CN">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>{html.escape(page_title)}</title>
<style>{SHARED_CSS}</style>
<script>
window.MathJax = {{
  tex: {{
    inlineMath: [['$', '$'], ['\\\\(', '\\\\)']],
    displayMath: [['$$', '$$'], ['\\\\[', '\\\\]']],
    processEscapes: true
  }},
  options: {{
    skipHtmlTags: ['script', 'noscript', 'style', 'textarea', 'pre', 'code']
  }}
}};
</script>
<script defer src="https://cdn.jsdelivr.net/npm/mathjax@3/es5/tex-mml-chtml.js"></script>
</head>
<body>
<header class="masthead">
  <div class="masthead-inner">
    <div class="brand">
      <img class="brand-logo" src="assets/nankai-logo.png" alt="南开大学校徽" onerror="this.style.display='none'">
      <div>
        <div class="brand-title">{html.escape(brand_title)}</div>
        <div class="brand-sub">{html.escape(brand_sub)}</div>
      </div>
    </div>
    <div class="mast-actions">
      {mast_buttons_html}
      <button class="btn btn-primary" type="button" onclick="window.print()">打印 / 存为 PDF</button>
    </div>
  </div>
</header>

<div class="page-shell">
  <aside class="sidebar" aria-label="文档目录">
    {''.join(nav_links)}
  </aside>

  <main class="main-col">
    <section class="hero-panel">
      <div class="hero-eyebrow">{html.escape(hero_eyebrow)}</div>
      <h1>{html.escape(hero_title)}</h1>
      <div class="hero-en">{html.escape(hero_en)}</div>
      <p style="margin:0;">{hero_desc}</p>
      <div class="hero-meta">
        <span>主线页数：{len(main_slides)} 页</span>
        <span>问答附录：{len(app_slides)} 页</span>
        <span>符号与数值校验：{passed}/{total} 项通过</span>
      </div>
    </section>

    {''.join(sections_html)}

    {appendix_html}

    <footer class="doc-footer">
      <span>{html.escape(footer_left)}</span>
      <span>全部数据与公式均依据原论文方程独立推导并经符号与数值核验（{passed}/{total} 项通过）</span>
    </footer>
  </main>
</div>
</body>
</html>
"""


def write_clean(path: Path, content: str) -> None:
    cleaned = "\n".join(line.rstrip(" \t") for line in content.splitlines()) + "\n"
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(cleaned, encoding="utf-8", newline="\n")


def main() -> None:
    check_data = json.loads(CHECK_JSON_PATH.read_text(encoding="utf-8"))

    # 1. Main presentation speaker-notes & 4-flaw correction manual
    main_slides = parse_qmd_slides(MAIN_QMD_PATH.read_text(encoding="utf-8"), classify_main_section)
    main_extra_nav = (
        '<div class="nav-group-title">二、模型硬伤与改错专题</div>'
        '<a class="nav-link nav-audit" href="#app-overview"><span>四项硬伤总览表</span><small>汇总</small></a>'
        '<a class="nav-link nav-audit" href="#app-flaw1"><span>硬伤一：有限最优与停购</span><small>详解</small></a>'
        '<a class="nav-link nav-audit" href="#app-flaw2"><span>硬伤二：嵌套 CES 加成</span><small>详解</small></a>'
        '<a class="nav-link nav-repair" href="#app-flaw34"><span>硬伤三/四、局部修正与重算</span><small>方案</small></a>'
    )
    main_buttons = (
        '<a class="btn" href="index.html">主汇报课件</a>'
        '<a class="btn" href="#correction-appendix">直达改错详解</a>'
        '<a class="btn" href="扩展与改错演讲稿.html">切换至扩展专题稿</a>'
    )
    main_html = build_document(
        slides=main_slides,
        section_order=MAIN_SECTION_ORDER,
        audit_sections={"05"},
        repair_sections={"06"},
        deck_href="index.html",
        page_title="生产、贸易与跨境数据流动｜逐页演讲稿与模型改错详解手册",
        brand_title="生产、贸易与跨境数据流动 · 演讲稿与模型改错详解手册",
        brand_sub="南开大学 · 云鹰读书会｜CCWZ (NBER WP 31416, 2025 修订版)",
        hero_eyebrow="云鹰读书会 · 完整逐页演讲稿与方程级改错手册",
        hero_title="生产、贸易与跨境数据流动",
        hero_en="Production, Trade, and Cross-Border Data Flows — Chang, Cong, Wang & Zhang (NBER WP 31416, 2025 rev.)",
        hero_desc=(
            f"本手册与交互式 Reveal.js 主汇报课件逐页同步，完整收录全部 <strong>{len(main_slides)} 页</strong>"
            f"（{sum('appendix' not in s.classes for s in main_slides)} 页主线 + {sum('appendix' in s.classes for s in main_slides)} 页精选问答附录）"
            "的页面标题、核心公式、配图提示与逐页演讲稿，并附《原论文四项模型硬伤与逐项改错详解》专题附录，支持浏览器直接阅读与 A4 打印。"
        ),
        extra_nav_html=main_extra_nav,
        mast_buttons_html=main_buttons,
        appendix_html=render_correction_appendix(check_data),
        footer_left="南开大学 · 云鹰读书会｜《生产、贸易与跨境数据流动》精读讲义与改错手册",
        check_data=check_data,
    )
    write_clean(MAIN_OUT_PATH, main_html)
    print(f"Built {MAIN_OUT_PATH} ({len(main_slides)} slides + 4-flaw correction appendix)")

    # 2. Extensions & frontier literature speaker-notes manual
    if EXT_QMD_PATH.exists():
        ext_slides = parse_qmd_slides(EXT_QMD_PATH.read_text(encoding="utf-8"), classify_ext_section)
        ext_extra_nav = (
            '<div class="nav-group-title">二、扩展方程与范式速查</div>'
            '<a class="nav-link nav-repair" href="#ext-app-routes"><span>三条扩展核心方程速查</span><small>推导</small></a>'
            '<a class="nav-link" href="#ext-app-paradigms"><span>六类范式闭合机制对照</span><small>汇总</small></a>'
        )
        ext_buttons = (
            '<a class="btn" href="extensions.html">扩展专题课件</a>'
            '<a class="btn" href="#extensions-reference">直达速查附录</a>'
            '<a class="btn" href="演讲稿与改错详解.html">返回主汇报演讲稿</a>'
        )
        ext_html = build_document(
            slides=ext_slides,
            section_order=EXT_SECTION_ORDER,
            audit_sections={"01"},
            repair_sections={"02", "05"},
            deck_href="extensions.html",
            page_title="模型改错、扩展推导与前沿文献对比｜专题演讲稿手册",
            brand_title="模型改错、扩展推导与跨境数据流前沿文献 · 专题演讲稿手册",
            brand_sub="南开大学 · 云鹰读书会专题研讨｜CCWZ 逐式修复、2024–2026 前沿与路线 A/B/C",
            hero_eyebrow="云鹰读书会 · 专题扩展逐页演讲稿与推导速查手册",
            hero_title="模型改错、扩展推导与跨境数据流前沿文献对比",
            hero_en="Corrections, Structural Extensions, and Frontier Paradigms Beyond CCWZ (2023/2025)",
            hero_desc=(
                f"本手册与独立专题 Reveal.js 课件逐页同步，完整收录全部 <strong>{len(ext_slides)} 页</strong>"
                f"（{sum('appendix' not in s.classes for s in ext_slides)} 页主线 + {sum('appendix' in s.classes for s in ext_slides)} 页精选问答附录）"
                "的标题、核心推导公式与完整逐页演讲稿，并附《三条扩展模型推导总览与六类范式闭合机制速查》附录，支持浏览器直接阅读与 A4 打印。"
            ),
            extra_nav_html=ext_extra_nav,
            mast_buttons_html=ext_buttons,
            appendix_html=render_extensions_appendix(check_data),
            footer_left="南开大学 · 云鹰读书会｜CCWZ 模型改错、扩展推导与前沿文献对比专题讲义",
            check_data=check_data,
        )
        write_clean(EXT_OUT_PATH, ext_html)
        print(f"Built {EXT_OUT_PATH} ({len(ext_slides)} slides + extensions reference appendix)")


if __name__ == "__main__":
    main()
