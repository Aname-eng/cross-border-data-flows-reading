# 课件结构与演讲规划｜CCWZ：生产、贸易与跨境数据流动

## 汇报定位

- **场合与听众：** 南开大学云鹰读书会（45 分钟主讲 + 15 分钟讨论），面向熟悉 CES 需求、垄断竞争与一般均衡分析的经济学研究生。
- **风格与版式：** 纯白画布 + 南开紫（`#6E1B57`）主色，学术深蓝（`#1E4E8C`）表商品/贸易、青蓝（`#0F766E`）表数据流、砖红（`#B42318`）表硬伤诊断、深绿（`#1B6B46`）表修复方案；1280×720 无滚动一屏呈现，支持交互演示与 16:9 静态 PDF 导出。
- **结构配比：** 共 **43 页**，含 **38 页主线**（原论文主线 23 页约占 60.5%、硬伤诊断与逐项改错 11 页约占 29%、文献脉络与结语 4 页约占 10.5%）+ **5 页精选问答附录**。
- **语言风格：** 平实严谨的学术中文，主讲内容与演讲稿去除防御性免责话术、工程型表述与夸张修饰词，所有公式与数值均注明原论文或独立代数验证出处。

## 主线幻灯片清单（38 页）

| # | Slide ID | 章节 | 标题 | 核心内容与视觉资产 |
|---:|---|---|---|---|
| 1 | `#cover` | 封面 | 生产、贸易与跨境数据流动 | 论文中英文题名、作者、NBER WP 31416（2023/2025 rev.）、南开大学校徽 `assets/nankai-logo.png` |
| 2 | `#toc` | 目录 | 目录 | 七大主线章节与五页附录可点击导航卡 |
| 3 | `#intro-motivation` | 01 引言 | 数据要素的特殊性为何重写国际贸易问题 | 非竞争性与加工劳动、隐私与四地分离、数据本地化背景、核心三问 |
| 4 | `#intro-findings` | 01 引言 | 论文主要发现与本次报告的分析架构 | CCWZ 五项核心结论总览 + 下半场四项硬伤诊断预告 |
| 5 | `#sec-02` | 02 分节 | 模型设定与核心公式推导 | 章节过渡页 |
| 6 | `#three-objects` | 02 模型 | 三个数据对象、下标口径与期内时序 | $D_t \to \varphi_{ij,t} \to \Phi_{i,t}$、资本与数据更新方程、下标产地/上标使用地口径 |
| 7 | `#model-stage` | 02 模型 | 两国一般均衡框架：四阶段交互结构 | 互动模型图 `includes/model-stage.html`（4 阶段按钮） |
| 8 | `#household-foc` | 02 模型 | 家庭效用最大化：消费、劳动、供数与资本 Euler | 家庭目标与预算、$w_t$、$P_{D,t}$、$M_{t,t+1}$ 与资本 Euler |
| 9 | `#ces-layers` | 02 模型 | 两层商品 CES 与工作数据 CES 聚合 | 最终品 $\rho$、批发品 $m$、工作数据 $\omega$ 价格指数与相对需求 |
| 10 | `#firm-euler` | 02 模型 | 中间品企业生产技术与数据投资 Euler 方程 | 生产函数展开 $\alpha\xi$、$MC_t$、Bellman 数据 Euler 与稳态使用者成本 $u_\Phi$ |
| 11 | `#intermediary` | 02 模型 | 数据商：跨国非竞争加工与零利润条件 | 国内/出口双加工线共用 $D_t$、$P_D D=\gamma\mathcal{V}$、加工劳动比、零利润与供数联立 |
| 12 | `#regimes` | 02 模型 | 五种开放制度切换与一般均衡闭合 | 五种制度图示、$\mathbb{I}_H/\mathbb{I}_F$ 切换、市场出清与原文风险分担方程 |
| 13 | `#sec-03` | 03 分节 | 稳态均衡、福利与政策发现 | 章节过渡页 |
| 14 | `#calibration` | 03 稳态 | 参数校准与双边参与约束定义 | 原论文 `ccwz-table1-calibration.png`、稳态福利三项分解、双边参与区间定义 |
| 15 | `#welfare-curves` | 03 稳态 | 数据鸿沟如何冻结商品贸易，数据流如何重启开放 | 原论文 `ccwz-fig1-welfare-levels.png` 与 `ccwz-fig2-welfare-gains.png`、实际贬值与数据补偿 |
| 16 | `#headline-result` | 03 稳态 | 双向数据流大幅拓宽双边贸易可行区间 | 自绘 `table2-intervals.svg`、`[0.75, 1.22] → [0.48, 1.61]`、壁垒收窄效应 |
| 17 | `#asymmetric-mismatch` | 03 稳态 | 原始数据与工作数据跨国错位及“后发优势” | 原论文 `ccwz-fig4-asymmetric-gaps.png`、低 $\xi$ 国供原始数据与高 $\xi$ 国用工作数据、区分福利增量与长期赶超 |
| 18 | `#policy-games` | 03 稳态 | 政策交互博弈：商品壁垒主导福利，数据壁垒起策略配合 | 原论文 `ccwz-fig5-optimal-policy.png` 与 `ccwz-fig6-policy-welfare.png`、$d_P=1$ 与数据政策回应 |
| 19 | `#sec-04` | 04 分节 | 过渡动态与冲击传导 | 章节过渡页 |
| 20 | `#irf-productivity` | 04 动态 | 对称国家生产率冲击：开放经济工作数据转为顺周期 | 原论文 `ccwz-fig7-irf-productivity.png`、挤出逆周期 vs 跨境补充顺周期 |
| 21 | `#irf-privacy-cost` | 04 动态 | 隐私冲击与进口成本冲击：相反的国内外传导方向 | 原论文 `ccwz-fig8-irf-privacy.png` 与 `ccwz-fig9-irf-datacost.png`、$\omega$ 反向调节机制 |
| 22 | `#irf-asymmetric` | 04 动态 | 不对称数据鸿沟下的周期性分化 | 原论文 `ccwz-fig10-irf-asymmetric.png`、低 $\xi$ 国受正冲击反现逆周期下滑 |
| 23 | `#irf-depreciation` | 04 动态 | 数据积累的动态效应：部分折旧 vs 完全折旧 | 原论文 `ccwz-fig11-irf-depreciation.png`、状态线性化式与波动平滑效应 |
| 24 | `#sec-05` | 05 分节 | 论文模型硬伤诊断 | 砖红诊断分节页 |
| 25 | `#flaw1-exponent` | 05 诊断 | 硬伤一（上）：企业动态优化违反二阶条件且无有限最大值 | $\pi^{op}=C\Phi^\theta,\ \theta=\alpha\xi(e-1)$、封闭 $20/3$ 与开放 $4/3$、JT (2020 fn. 2) 与 CWXZ (2022 Prop. 3.2) 对照 |
| 26 | `#theta-explorer-slide` | 05 诊断 | 硬伤一（中）：封闭与开放基准尾部指数交互检验 | 互动滑块 `includes/theta-explorer.html`（$\xi$ 阈值 0.15 与 0.75） |
| 27 | `#flaw1-profit-coasting` | 05 诊断 | 硬伤一（下）：稳态负利润、全局极小点与停购占优证明 | 自绘 `firm-profit-coasting.svg`、现值分解、封闭 $-17.85\%$、开放 $\xi>1.053$ 转负、$V_{\text{coast}}=4.666$ vs $V_{\text{SS}}=1.007$ |
| 28 | `#flaw2-ces-markup` | 05 诊断 | 硬伤二：开放经济两层嵌套 CES 加成推导错误与加成跳变 | 倒置嵌套冻结 $P_{i,t}=1$ 得 $1.25$ vs 严格 Atkeson–Burstein $\varepsilon_H=13$（加成 $1.083$）、封闭 1.05→开放 1.25 跳变 |
| 29 | `#flaw3-4-wedges-risk` | 05 诊断 | 硬伤三与硬伤四：壁垒楔子蒸发与不对称单位权重风险分担 | $(d_P-1)P_F Y_F$ 与 $(d_D^*-1)P_{\varphi,F}\varphi_F$ 蒸发偏向 $d_P=1$；单位权重风险分担推出 $P^*C^*/C=(P^*)^{1/2}$ 隐含永久转移 |
| 30 | `#sec-06` | 06 分节 | 逐项改错与模型修复方案 | 深绿修复分节页 |
| 31 | `#fix1-bounded` | 06 修复 | 改错一（推荐基准）：有界有效数据服务替换幂函数 | $g(\Phi)$ 与状态弹性 $\varepsilon_g(\Phi)$ Euler 替换式、自绘 `bounded-service.svg` |
| 32 | `#fix1-alternatives` | 06 修复 | 改错一（替代方案）：CRS 重设、凹性约束与显式许可合同 | CRS Cobb–Douglas、$\alpha\xi(e-1)<1$、有限数据包 + 固定许可费与数据商零利润、凸安装成本 |
| 33 | `#fix2-3-ces-wedges` | 06 修复 | 改错二与改错三：修复嵌套 CES 加成与补齐壁垒入账 | 恢复标准 Galí–Monacelli 嵌套或严格 AB 可变加成；关税返还、冰山损耗与合规资源三条闭合方程 |
| 34 | `#fix4-minor-roadmap` | 06 修复 | 改错四、局部修正清单与修复重算路线图 | 不对称稳态贸易平衡 $B=0$ 或内生权重、三处局部方程修正简表、四步重算路线 |
| 35 | `#lit-predecessors` | 07 文献 | 前序文献脉络：CCWZ 的真正增量在哪里 | JT (2020)、Ichihashi/Acemoglu/BBG、Cong et al. (2021/2022)、Farboodi–Veldkamp (2024) 四柱对照 |
| 36 | `#lit-followups` | 07 文献 | 后续代表研究分叉：量化贸易、政策协调与实证边际 | 王永进等 (2025)、Dubus et al. (2026)、Ito–Tomiura (2025)、Demirer et al. (2026)、Kässi–Lehdonvirta (2026)、Lee (2025) |
| 37 | `#future-extensions` | 07 拓展 | 三条后续拓展方向：安全许可、信息饱和与吸收能力 | 方向 A 安全许可与固定合规成本、方向 B 质量/饱和与算力互补、方向 C 研发训练与内生能力 $H_t$ |
| 38 | `#closing` | 07 结语 | 总结与致谢 | 整体学术评述、附录快捷索引与致谢 |

## 精选问答附录（5 页）

| ID | 标题 | 返回主线 |
|---|---|---|
| `#a1-notation` | 附录 A1 · 核心符号、变量与价格口径速查表 | `#three-objects` |
| `#a2-table2` | 附录 A2 · Table 2 双边贸易与正数据流完整可行区间 | `#headline-result` |
| `#a3-proof` | 附录 A3 · 现值分解、一次性偏离与停购占优完整推导（含 `theta-regimes.svg`） | `#flaw1-profit-coasting` |
| `#a4-empirical` | 附录 A4 · 后续实证与量化研究对照表 | `#lit-followups` |
| `#a5-references` | 附录 A5 · 核心参考文献 | `#closing` |

## 静态导出与交互约定

- `includes/model-stage.html` 在直播中可按 4 阶段步进，在 `?print-pdf` 与打印模式下自动展开完整终态。
- `includes/theta-explorer.html` 默认显示封闭基准 $\theta=20/3$ 并提供开放切换与 $\xi$ 滑块，静态导出呈现清晰默认视图。
- 每页均配备完整演讲稿（`::: {.notes}`），独立可阅读版本同步导出为 `docs/slides/演讲稿与改错详解.html`。
