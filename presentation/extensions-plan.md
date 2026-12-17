# 专题课件规划｜模型改错、扩展推导与跨境数据流前沿文献对比

## 汇报定位

- **场合与听众：** 南开大学云鹰读书会进阶专题研讨（40 分钟主讲 + 20 分钟讨论），面向已了解 CCWZ 基准框架、关注模型修正、结构扩展与最新文献脉络的经济学研究生。
- **风格与版式：** 沿用南开大学云鹰读书会纯白画布 + 南开紫（`#6E1B57`）学术模板（`theme.scss`），1280×720 严格一屏无溢出，支持独立浏览器展示（`docs/slides/extensions.html`）、16:9 静态 PDF（`deliverables/CCWZ-extensions-corrections-deck.pdf`）与独立中文 HTML 演讲稿手册（`docs/slides/扩展与改错演讲稿.html`）。
- **结构配比：** 共 **32 页**，含 **29 页主线** + **3 页精选问答附录**。
- **视觉资产：** 复用 `assets/nankai-logo.png`、`assets/firm-profit-coasting.svg`、`assets/bounded-service.svg`，并嵌入两张专题白底南开紫 SVG 图：`assets/paradigm-matrix.svg`（横向建模范式坐标图）与 `assets/extension-routes.svg`（修复底座与三条扩展路线总图）。

## 主线幻灯片清单（29 页）

| # | Slide ID | 章节 | 标题 | 核心内容与视觉资产 |
|---:|---|---|---|---|
| 1 | `#ext-cover` | 封面 | 模型改错、扩展推导与跨境数据流前沿文献对比 | 论文拓展与模型修正标识、南开校徽 `assets/nankai-logo.png` |
| 2 | `#ext-toc` | 目录 | 目录 | 六个专题模块可点击双栏导航卡 |
| 3 | `#ext-sec-01` | 01 分节 | 原模型四项硬伤复盘与定位 | 砖红诊断分节页 |
| 4 | `#ext-flaw1-recap` | 01 复盘 | 硬伤一复盘：超线性利润指数、稳态亏损与停购占优 | `assets/firm-profit-coasting.svg`、现值分解、JT 2020 fn. 2 与 CWXZ 2022 Prop. 3.2 对照 |
| 5 | `#ext-flaw234-recap` | 01 复盘 | 硬伤二、三、四复盘：加成跳变、壁垒漏出与不对称转移 | 嵌套 CES 弹性 13 vs 5、世界账户净漏出 $\Delta_{\text{leak},t}$、单位权重支出比 $\sqrt{P^*}$ |
| 6 | `#ext-sec-02` | 02 分节 | 逐项改错的完整方程级方案 | 深绿修复分节页 |
| 7 | `#ext-fix1-bounded` | 02 改错 | 改错一（路径 1A，推荐基准）：有界有效数据服务 $g(\Phi)$ | `assets/bounded-service.svg`、$g(\Phi)$ 与状态弹性 $\varepsilon_g(\Phi)$ Euler、局部凹性 $\kappa>\alpha\xi(e-1)-1$ |
| 8 | `#ext-fix1-crs-contract` | 02 改错 | 改错一（路径 1B & 1C）：CRS 重设与显式许可合同 | CRS $\theta_{\text{CRS}}<1$ 与 $F_{\text{CRS}}/R>0$（7.50%–15.72%）；有限数据包 + 固定许可费零利润；凸安装成本 |
| 9 | `#ext-fix2-3-equations` | 02 改错 | 改错二与改错三：嵌套加成统一与壁垒三口径闭合 | 恢复标准 Galí–Monacelli 嵌套 vs AB 可变加成；关税返还 $T_t$、真实冰山损耗、合规劳动三口径 |
| 10 | `#ext-fix4-local-recompute` | 02 改错 | 改错四、局部方程修正与一般均衡重算次序 | 不对称贸易平衡闭合 / 内生 Pareto 权重、三项局部笔误修正表、四步重算链 |
| 11 | `#ext-sec-03` | 03 分节 | 基于 CCWZ 的后续改进文献 | 章节过渡页 |
| 12 | `#ext-lit-chinese-ge` | 03 后续 | 作者团队延续与中文多国量化一般均衡推进 | 王立勇等 (2026《经济研究》) 119 国增长；王永进等三部曲（2024 经研 / 2025 金研 / 2026 季刊） |
| 13 | `#ext-lit-io-geo` | 03 后续 | 理论政策协调、数据中心选址与市场扩大扭曲 | Dubus et al. (2026) CES vs VES；Kässi–Lehdonvirta (2026) 158 国 $+49\%/+32\%$；Mao et al. (2026) |
| 14 | `#ext-lit-micro-id` | 03 后续 | 从纯数值校准走向微观因果与结构识别 | Quan (2023/2024)；Hu et al. (2026 *ROIE*)；Dong et al. (2026)；Liu et al. (2024) & Xie–Zhang (2024) |
| 15 | `#ext-lit-gap` | 03 后续 | 后续文献的共同绕行与尚未填补的理论缺口 | 界定换骨架趋势与原 CCWZ 骨架逐式修复重算空白 |
| 16 | `#ext-sec-04` | 04 分节 | 同主题平行建模范式与实证设计 | 章节过渡页 |
| 17 | `#ext-paradigm-map` | 04 范式 | 横向建模范式坐标图：各学派如何避开有限最优陷阱 | `assets/paradigm-matrix.svg` + 四类有限最优闭合机制总结 |
| 18 | `#ext-paradigm-info-compute` | 04 范式 | 范式一与范式二：信息预测饱和与数据—算力强互补 | Farboodi–Veldkamp (2026 *ReStud*)、Eeckhout–Veldkamp、李兆睿等 (2024)；Demirer (*JPE*)、Sun–Trefler (2026 *JIE*) |
| 19 | `#ext-paradigm-growth-platform` | 04 范式 | 范式三与范式四：产权研发增长与平台社会数据设计 | Jones–Tonetti (2020 *AER*)、Cong et al. (2021/2022)、Lee (2025)；Bergemann–Bonatti (2024 *AER*)、Acemoglu (2022)、Ichihashi |
| 20 | `#ext-paradigm-governance` | 04 范式 | 范式五：治理制度测度、信任红利与 GDPR 微观因果 | Ferracane et al. (2025/2026)、OECD–WTO (2025)、Ito–Tomiura (2025)、Goldberg (2024)、Aridor (2023)、Heinen (2026) |
| 21 | `#ext-sec-05` | 05 分节 | 面向 CCWZ 的三条扩展模型完整推导 | 深绿扩展分节页 |
| 22 | `#ext-routes-overview` | 05 扩展 | 修复底座与三条扩展路线架构总图 | `assets/extension-routes.svg`、模块化单主线设计原则 |
| 23 | `#ext-routeA-setup` | 05 扩展 | 路线 A（上）：连续出口许可 $x$、安全投入 $e$ 与劳动消元 | 出口许可技术、风险衰减隐私成本、固定成本 $F$ 与加工劳动消元 |
| 24 | `#ext-routeA-solution` | 05 扩展 | 路线 A（下）：Lambert $W$ 解析解、开通门槛与实证预测 | $D^{\text{opt}}$、$x^{\text{opt}}$、$e^{\text{opt}}=\frac{1}{s}W(\cdot)$、门槛 $\Delta>F$、总额税闭合与广延/集约预测 |
| 25 | `#ext-routeB-derivation` | 05 扩展 | 路线 B：质量折算、有界乘数与数据—算力对数互补 | $\upsilon_F$ 折算、有界乘数 $\exp[\zeta\frac{\Phi}{k_0+\Phi}\frac{\mathcal{M}}{m_0+\mathcal{M}}]$、交叉导数 $>0$、算力 FOC 与新 Euler |
| 26 | `#ext-routeC-setup` | 05 扩展 | 路线 C（上）：内生吸收能力存量 $H_t$ 与研发训练投入 $R_t$ | 归一化技术、能力积累方程 $H_{t+1}=(1-\delta_H)H_t+\zeta_H R_t^a\Phi_t^{1-a}$、双影子价值与最优 $R_t$ |
| 27 | `#ext-routeC-euler` | 05 扩展 | 路线 C（下）：双 Euler 方程、稳态追赶比与识别策略 | 能力 Euler、含内生训练回报的新数据 Euler、稳态 $H/\Phi$ 与防潜变量化识别策略 |
| 28 | `#ext-roadmap` | 06 总结 | 从修复基准到扩展论文的实施路线与选型指南 | 三条路线选型决策表 + 三阶段实施路线 |
| 29 | `#ext-closing` | 06 总结 | 总结与致谢 | 三点核心结论、附录索引与致谢 |

## 精选问答附录（3 页）

| ID | 标题 | 返回主线 |
|---|---|---|
| `#ext-a1-paradigm-table` | 附录 A1 · 跨境数据流六类建模与实证范式横向对照全表 | `#ext-paradigm-map` |
| `#ext-a2-check-summary` | 附录 A2 · 四项硬伤与修复方案的精确数值复核对照表 | `#ext-fix1-crs-contract` |
| `#ext-a3-references` | 附录 A3 · 专题核心参考文献目录（2020–2026） | `#ext-closing` |
