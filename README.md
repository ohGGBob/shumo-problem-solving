# shumo-problem-solving · 数学建模竞赛全流程解题 Skill

把一个数模赛题从「读不懂」推进到「可提交的论文」的 **Agent Skill**（供 DeepSeek Harness / 各类 agent preset 使用）。覆盖国赛 **CUMCM**、美赛 **MCM/ICM**，以及电工杯、华为杯、MathorCup、APMCM 等赛种。

> 本地二次开发版 **v1.13.0**（2026-12-06），基于上游 `8ad5373`。保留原 Skill 的决策门禁、题型路由与紧急模式。

## 先跑一个完整例题

从仓库根目录执行。只需 Python 3.8+，无第三方依赖；目标必须是新目录或空目录：

```powershell
python -X utf8 examples/produce_pricing/run.py --out ./demo-pricing
```

打开 `demo-pricing/report/main.md`，可看到模型和朴素基线在同一批测试日的 MAE、误差带实际覆盖率、成本压力情景及价格–贡献曲线。它使用合成数据，**不是竞赛标准答案**；数据、结果、报告和 SHA-256 清单由同一次运行生成。详情见 [生鲜定价复现实例](references/worked-example-2023c.md)。

应用到自己的项目时，先在决策卡锁定验证口径，再配置[数值验模规则](references/validation-checklist.md)。Markdown 论文可用[结果键模板](references/reproducibility.md)生成正文、表格与图注；交稿计分板会自动寻找项目规则和成稿对应的源模板（例如 `report/main.template.md`）。没配规则不算通过，成稿中未绑定的内容仍要人工核验。

回归命令：

```powershell
python -X utf8 -m unittest discover -s tests -v
python -X utf8 tools/skill_audit.py
```

## 一句话介绍

读题拆解 → 真题定位 → 模型假设 → 模型选型 → Python 求解 → 灵敏度/误差分析 → 论文与摘要。全程按「多方案先行、用户拍板」推进；目标是输出可核验的模型、结果与论文，而不是承诺获奖。

## 目录结构

```
shumo-problem-solving/
├── SKILL.md          # 技能入口：门禁 / 铁律 / 质量三支柱 / 路由表 / 标准流程 / 收口
├── references/       # 55 个专题文档（按需加载路由，勿一次全读）
├── tools/            # skill_audit.py —— A–G 七项体检器，升级后一键回归
└── scripts/          # 25 个脚本（13 个零第三方依赖 + data_profiler/insight_miner/xlsx_deliverable 需 pandas/openpyxl + img_tools/chart_read 需 pillow/pymupdf + plot_style 需 matplotlib + pdf_extract 需 PyMuPDF + ref_search 需联网 + gen_defense pptx 需 python-pptx）
```

## 核心特性

- **强制确认门禁 · 决策卡片制**：数据处理 / 模型选型 / 论文，都走**一次一张决策卡片**（候选 3–4 个、各自讲清优劣、我的建议），禁止一键生成全部成果；**按小问推进、边做边教**——第 N 问闭环确认后才进第 N+1 问，绝不提前抛后面小问的决策；到达门禁按「状态/动作/文件影响/备选/风险」五要素汇报，不许只问「是否继续」。详见 `references/decision-cards.md`。
  - **「全自动」/「直接完成」只解锁连续执行，不解锁自主决策**——三类决策仍须给多方案。
  - 只有**显式点名「紧急模式」**（客观时间极紧）才切换为"自主决策 + 决策留痕"，详见 `references/emergency-mode.md`。
- **四条铁律**：参考文献先验证后引用 · 计算结果有单一可复现来源 · 赛种规则先核当年官方 · 附件完整登记与核验。
- **质量三支柱**：① 逻辑严密性（假设—模型双向自洽）② 解题创新性（有用 + 可检验 + 有贡献）③ 论文撰写质量（BAO 对标 + 逐节技法 + 改前改后对照）。每问初稿过 mini-gate、交稿过 full gate。
- **BAO 论文撰写对标**：从真实 O 奖/国奖范文（Baseline→Advanced→Outstanding）反推逐节写作动作与句式，含美赛 A/B/C 题型写法差异。
- **国赛 A/B/C 三题型端到端范本**：`worked-example-2023c.md`（数据）、`worked-example-2018a.md`（机理/热传导）、`worked-example-2020b.md`（优化/DP）。
- **美赛双范式范本**：`worked-example-2026-mcmA.md`（机理范式）、`worked-example-2026-mcmC.md`（统计逆问题范式，与 A 互补）。
- **亮点预埋**：`lightning-skeletons.md`——A/B/C 各 3 个可移植骨架（模型组合 + 证据链 + 论文落点模板 + 预写清单），赛前预写、赛中命中即套。
- **2026 AI 合规**：`gen_ai_report.py` 自动生成「AI工具使用声明」+ 支撑材料「AI工具使用详情」（四要素 + 匿名），见 `references/ai-usage-report.md`。
- **紧急模式**：`emergency_run.py` 7 阶段 checkpoint 不跳步 + 红警自动降级 + finish 一键收口。
- **错题本**：`pitfalls-cookbook.md`——20 条真实翻车实录（P1–P20），对照三支柱与铁律逐条自查。
- **排版双格式交付**：`typesetting-delivery.md`——国赛版式规范 + Word/LaTeX 双路线 + 交稿格式自查（对应百分制"排版 15 分"）；Figure Contract 见 `figure-polish.md` §9、百分制定稿评分见 `paper-quality-gate.md` 关卡六（≥85 才定稿）。
- **评委视角**：`judge-view.md`——历年评阅要点提炼的 8 条通用信号（快速算法/交叉验证/计算时间/协同鼓励…）+「看得懂找得到信得过用得上」四得自查 + 交稿前 30 分钟裁判预演。
- **PDF 全文提取**：`pdf_extract.py` 逐页提取 PDF 题面/附件全文（页标记 + 元数据 + 空页/扫描件检测），防读题遗漏；多后端降级（PyMuPDF→pypdf→pdftotext）。
- **表格数据概览**：`data_profiler.py` 一条命令摸清 xlsx/csv 结构（形状/缺失/常量列/疑似 ID/多表关联键），C 题读数据第一件事，避免赛中手写探索代码；`--inventory` 生成数据清单。
- **数据完整性铁律（防 AI 幻觉）**：铁律四——不读完不算懂，读全再判断。先建 `data_inventory.md`（与 data/ 逐项对照），数字必有出处，禁凭印象报数。详见 `data-reading-discipline.md`。
- **摘要国一化打磨**：摘要占 30 分、评委第一印象——`abstract_check.py` 量化查数字密度（≥6 数字/每句 1 个）、四要素、灵敏度、套娃词、数字对账；`abstract-crafting.md` 给四段式模板与修辞清单。
- **C 题数据叙事挖掘**：`insight_miner.py` 半自动挖候选发现（强相关/偏态/分组差异/时间趋势/异常/缺失），`data-storytelling.md` 把候选变成"发现→证据→图→论文落点"四要素的硬发现——数据题国一的真正分水岭。
- **逐段核验原则（防核验漏）**：上下文有限，不整篇通读找问题——选主线 → 切分段 → 逐段闭环排查（问题落盘 `verification_log.md`）→ 一段不核=未完成 → 跨段一致性单独过。详见 `verification-chunking.md`。
- **图片查看与提取**：`img_tools.py` 查看图片信息 / 放大看小字 / 裁剪局部 / 从 PDF 提取内图 / 扫描件整页渲染——配合模型视觉模态读题读图。
- **图表识别**：`chart_read.py` 把题面/数据里的图抽/渲染出来（整页高清 + 内嵌图原分辨率），生成结构化「图表识别清单」（markdown + json，每图一张识别卡：类型/标题/坐标轴+单位/图例/趋势/关键数值/论文转写句），交由带视觉的模型逐项识读→转写论文图解读句——读图不漏图、不瞎说。
- **防模型空转**：`sanity_check.py --distinct` 输出退化检查（预测全同值/解全一样当场抓住）+ `validation-checklist.md` 决策保持性检查（简化模型与完整模型最终决策必须一致）+ 图表用途四分类纪律（诊断图不入正文、每图必配解读）。

## 快速上手

把它放进你的 agent preset 的 skills 目录（以 DeepSeek Harness 为例）：

```
C:\Users\<你>\.dsh\.agent-presets\<preset>\skills\shumo-problem-solving\
```

保持 `SKILL.md` + `references/` + `scripts/` 结构即可，skill 加载器以 `SKILL.md` 为入口、按阶段路由读取 `references/`。之后在对话里直接发一道数模题（或「只写摘要」「只做灵敏度」），skill 即生效。

## references/ 导览（55 个，按阶段分组）

> 完整路由表见 `SKILL.md`「按需加载路由表」——**动手前先查那里，别一次全读**。

| 阶段 | 文件 |
|---|---|
| 开题 / 定题 / 节奏 | `topic-selection.md`、`timeline.md`、`rules-and-deadlines.md` |
| 真题定位（国赛） | `cumcm-years.md` → `cases-2021.md`…`cases-2025.md` |
| 真题定位（美赛） | `cases-2026-mcm.md`（六题解析 + O 奖率）、`mcm-icm-guide.md`（25 页硬上限 + 页面预算） |
| 其他赛种 | `contests-catalog.md`（电工杯 / 华为杯 / MathorCup / APMCM / 深圳杯…） |
| 数据 / 清洗 | `preprocessing-pipeline.md`、`data-science-playbook.md`、`bigdata-playbook.md` |
| 数据 / 图片读取 | `data_profiler.py`（表格概览/清单）、`img_tools.py`（图片提取/放大/裁剪）、`chart_read.py`（图表识别/识别清单）、`pdf_extract.py`（PDF 全文） |
| 数据完整性 | `data-reading-discipline.md`（铁律四：先建 data_inventory、数字必有出处、漏读自查、禁凭印象） |
| 数据叙事 | `data-storytelling.md`（C 题国一胜负手：发现→证据→图→论文落点四要素，insight_miner 挖候选） |
| 摘要打磨 | `abstract-crafting.md`（摘要 30 分：四段式模板 + 数字密度规则 + 修辞清单，abstract_check 量化检查） |
| 核验分段 | `verification-chunking.md`（逐段核验：选主线→切分段→逐段闭环→一段不核=未完成→跨段一致性单独过） |
| 假设 / 选型 | `assumptions-justification.md`、`model-recipes.md`、`longitudinal-threshold.md` |
| 求解实现 | `code-templates.md`（基础）、`advanced-methods-templates.md`（DiD / Sobol / MCMC / CVaR / MILP / pvlib） |
| 检验 | `validation-checklist.md` + `scripts/sanity_check.py` |
| 逻辑 / 创新（支柱一二） | `logic-rigor.md`、`innovation-playbook.md`、`lightning-skeletons.md` |
| 论文（支柱三） | `paper-skeleton.md` → `bao-paper-writing.md` → `figures-and-abstract.md` → `figure-polish.md` → `paper-quality-gate.md` |
| 赛题范文 | `worked-example-2023c.md`、`worked-example-2018a.md`、`worked-example-2020b.md`（国赛 A/B/C）、`worked-example-2026-mcmA.md`、`worked-example-2026-mcmC.md`（美赛双范式） |
| 排版 / 交付 | `typesetting-delivery.md`（国赛版式规范 + Word/LaTeX 双路线 + 格式自查） |
| 写作打磨 | `chinese-writing-advanced.md`（中文）、`english-writing-mcm.md`（美赛英文 / Summary Sheet / Policy Letter） |
| 降 AI 味 / 降重 | `writing-deai-dedup.md` → `deai-rewrite-bank.md` |
| 赛中 / 收口 | `mid-contest-warning.md`、`emergency-mode.md`、`pitfalls-cookbook.md`、`reproducibility.md` |
| 评委视角 | `judge-view.md`（评阅要点 8 信号 + 四得自查 + 裁判预演） |
| 合规 | `ai-usage-report.md` |
| 赛后 | `defense-and-presentation.md`、`post-contest-review.md` |
| 模型适配 | `model-adaptation.md`（DeepSeek 系通用） |
| 决策交互 | `decision-cards.md`（一次一张卡 / 按小问推进 / 边做边教） |

## scripts/ 一览（25 个）

> 除 `plot_style.py` 需 matplotlib、`pdf_extract.py` 需 PyMuPDF、`img_tools.py`/`chart_read.py` 需 pillow/pymupdf、`data_profiler.py`/`insight_miner.py`/`xlsx_deliverable.py` 需 pandas/openpyxl、`gen_defense.py --format pptx` 需 python-pptx 外，脚本仅用标准库（PIL 可选、缺失时 `figcheck.py` 自动跳过 DPI 硬检），Python 3.8+ 直接跑。**脚本与模型型号无关。**

| 脚本 | 作用 |
|---|---|
| `init_project.py` | 生成目录骨架 + 锁版本 `requirements.txt` + `export_results.py` + **论文模板**（`--template cumcm/mcm/both`）+ **数据清单模板**（铁律四） |
| `check_env.py` | **赛前环境体检**：Python/库版本/中文字体/磁盘/可写/seed 可复现（`--strict` 警告也计失败） |
| `check_results.py` | 默认筛查未匹配数字；Markdown 用 `--template` 精确核对指标键、单位和精度，可加 `--render` 生成成稿 |
| `crosscheck.py` | **跨文件数字一致性**：摘要/正文/图注同一数字各写各的（19.43 vs 19.5）一次找出 |
| `sanity_check.py` | 用 `--rules` 读取按题配置的边界、有限值、数组加和与输出多样性规则，兼容原 CLI 规则 |
| `verify_refs.py` | 参考文献核验清单 + 孤儿/悬空引用检测 |
| `ref_search.py` | **文献真实检索与核验**（需联网，OpenAlex API）：搜真实文献直出 GB/T 7714 草稿，`--verify DOI` 确认存在性 |
| `figcheck.py` | 位图 DPI、命名和成稿中的本地图片路径；标题、单位、图中数据仍需人工核对 |
| `xlsx_deliverable.py` | **Excel 交付物「行列位」体检**（题目给 `resultN.xlsx` 模板时必跑）：`probe` 先看模板契约（表头行/标签列/数据行列区间，空模板也能推断）、`check` 体检"表头被覆盖 / 标签被数值覆盖 / 错位 / 末行末列空 / 空洞 / 溢出" |
| `plot_style.py` | 科研绘图一键美化（配色 / 字号 / 中文字体 / 300dpi 导出，需 matplotlib） |
| `dedup_scan.py` | 降 AI 味 + 降重自查 v2（中英分层词库 + 密度 + 题干 n-gram 比对 + `--dup-span` 查重式连续字符重复自检） |
| `decision_log.py` | **决策日志**：每次拍板留痕，可导出论文「设计意图」与 AI 使用详情素材 |
| `gen_ai_report.py` | **2026 国赛 AI 使用报告**：参考文献前声明 + 详情四要素 + 匿名 |
| `prize_gate.py` | **国一冲刺计分板**：交稿前一条命令聚合 7 项校验出 PASS/FAIL 表 |
| `emergency_run.py` | **紧急全流程编排器**：7 阶段 checkpoint 不跳步 + 红警 + finish 一键收口 |
| `review_survey.py` | 赛后四维复盘（数据/模型/写作/协作） |
| `log_run.py` | **极简实验追踪器**：qN.py 里记录多版本对比（model/params/metrics），`export` 导模型演进图 |
| `time_budget.py` | **赛程时间预算看板**：`--watch` 盯 72h 红线，超时红色+响铃报警 |
| `gen_defense.py` | **答辩 PPT 生成器**：`--format revealjs` 12 页骨架（零依赖放映）或 `--format pptx` |
| `data_profiler.py` | **表格快速概览**：形状/缺失/常量列/ID/关联键，`--inventory` 生成数据清单 |
| `insight_miner.py` | **数据洞察挖掘**：相关/偏态/分组差异/时间趋势/异常/缺失候选发现，带来源+论文落点 |
| `abstract_check.py` | **摘要国一化检查**：数字密度/四要素/灵敏度/套娃词/数字对账（`--results`） |
| `img_tools.py` | **图片查看/提取**：info/zoom/crop/from-pdf/page/batch（配合视觉模态读题） |
| `chart_read.py` | **图表识别**：from-pdf 抽图渲染 / page 单页高清 / manifest 生成「图表识别清单」(md+json) / read 单图识别卡——交给视觉模型逐项识读，转写论文图解读句 |
| `pdf_extract.py` | **PDF 全文提取**：逐页全文 + 页标记 + 完整性报告，防读题遗漏 |

### 三条命令撑起一稿

```bash
# 开赛前 10 分钟（在真正建模用的那个 Python 环境里）
python scripts/check_env.py --strict

# 交稿前 30 分钟（项目目录）
python scripts/prize_gate.py <项目目录> --source 题干.txt

# 发现一致性红项后逐条修
python scripts/crosscheck.py <项目目录>/report/main.md
```

> 计分板口径：`prize_gate` 默认把「警告」显示为 `WARN` 且**不计红项**（如 sympy/torch 等可选库未装属正常），只有真阻断项才判红——保证"红项 = 必须修"。想连警告一起清，加 `--strict`。

## 数据来源与致谢

论文撰写技法提炼自公开整理的数模优秀论文（Baseline / Advanced / Outstanding 三档，见 [Math-Modeling-BAO 教程站](https://wxj630.github.io/Math-Modeling-BAO/)），仅用于学习、研究与复现对照；论文版权归原作者、参赛队与竞赛组织方所有。本 skill 只做「技法蒸馏」，不收录论文原文。

## License

Apache License 2.0，见 `LICENSE`。欢迎 fork / 提 issue / 提 PR。
