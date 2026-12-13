# journal-style — 植物学论文期刊风格润色与论断校准 Skill（v2.0）

面向植物学与园艺学中英文科研写作（研究论文 / 综述）的可执行 Skill，兼容 Antigravity、Claude Code、Codex、Cursor 等支持 `SKILL.md` 规范的 AI 编程与写作助手。

---

## 核心理念

1. **科学事实保护为第一优先级**：数字、量级、有效数字、单位基准、`n`、`SD/SEM`、*P* 值、统计检验、否定、比较对象及文献题录（以一手原文为准）不得因文风润色被篡改或编造；按体裁区分数值保留策略（研究论文全量锁定；综述允许将单篇枝节原始参数移入表格或精简，只保留规律与代表性趋势）。
2. **五级裁决优先级与 7 级动词强度阶梯**：冲突时严格按 **证据等级 ＞ 信息完整性 ＞ 逻辑关系 ＞ 句法效率 ＞ 语体风格** 裁决；中英文结论动词按证据等级匹配（`demonstrate > show > indicate > suggest > be consistent with > be associated with > may reflect`；中文：`证实/证明 > 表明 > 显示 > 提示/说明 > 与……一致 > 与……相关 > 可能反映`），相关/观测数据不越级写成因果，离体/整果/跨物种证据不互相替代。
3. **两条主线清晰分离（主线 A 反防御 vs 主线 B 去 AI 味）**：
   - **主线 A（反防御与论断校准）**：用“删掉限定词后，句子是否仍被手头数据或文献支持”作为留删一句话判据，配合四层留删判据与 5 类段落任务清单，只删五类冗余叠甲（情态叠加、从句嵌套、转折堆叠、括号补丁、否定回旋），严防误删必要科学限定与连接 `A → B` 的论证桥梁；Discussion 遇到竞争性理论禁止和稀泥。
   - **主线 B（去 AI 味与连贯性重塑）**：清零空泛套话、英文压缩自造词、机械对称排比、段中冒号与普通词双引号，治理“报菜名流水账”“表文复读”与“段尾辩证法口癖”。
4. **语料观察只作参考，不作配额或合格线**：历史 333 篇集合（《园艺学报》/ HPJ / HR / PBT / Nature Plants / Molecular Plant / Nature Communications）的遗留统计均标为 `legacy_unverified`，不设词频配额，不输出“期刊相似度总分”；具体投稿格式以目标刊现行官网为准（已核验 HPJ 2026-11-22 作者指南）。

---

## 四档工作模式

| 档位 | 定位 | 边界 |
| :--- | :--- | :--- |
| `quick` | 确定性、等义的 L1 机械修正 | 不转换引文、不重排段落、不改动内容组织 |
| `standard`（默认） | L1 + 必要的 L2 句段清理 | 拆打结长句、理顺指代、按体裁执行反防御与去 AI 味 |
| `deep` | L1 + L2 + 已有证据范围内的 L3 结构优化 | 含综述大换血四步法（抽链—聚类—真承接—清口癖），保留原改对照 |
| `review-coherence` | 综述连贯性诊断与减法把关 | 面向作者亲自执笔；只定位、给删减与衔接骨架，固定四栏输出，严禁代写整段 |

---

## 支持场景与按需加载路由

| 目标场景 | 核心规范 | 配套规范 |
| :--- | :--- | :--- |
| **论断校准 / 反防御性写作 / 去叠甲（任意语言/体裁）** | `references/anti-defensive-calibration.md` | 对应体裁规范 |
| **特定部件（标题/引言/讨论/图注/语法/投稿配套）** | `references/section-submission-guide.md` | 对应体裁规范 |
| **摘要专项（中/英文研究与综述）** | `references/abstract-polishing-guide.md` | 对应体裁规范 |
| **中文 Word 稿件（国内期刊排版叠加层）** | `references/domestic-word-rules.md` | `references/plant-polishing-rules.md` |
| **中文综述（《园艺学报》参考）** | `references/zh-review-guide.md` + `references/zh-review-micro-style.md` | Word 稿另叠加 `domestic-word-rules.md` |
| **中文研究论文（《园艺学报》参考）** | `references/zh-research-guide.md` | 同上 |
| **英文综述（HPJ / PBT / HR）** | `references/en-review-guide.md` | `references/plant-polishing-rules.md` |
| **英文研究论文（HPJ / PBT / HR）** | `SKILL.md` §7.1 | 同上 |
| **英文研究论文（Nature Plants / MP / NC）** | `references/en-nature-guide.md`（分刊独立核验） | 同上 |
| **目标不明（通用植物学）** | `references/plant-polishing-rules.md` | `zh-generic` / `en-generic` |

---

## 双只读体检脚本（纯标准库，零外部依赖）

两个脚本均严格只读（支持 `.docx` / `.md` / `.txt`，`check.py` 另支持 `.pdf`）、不写盘、不联网，**仅输出客观计数或启发式线索，不打分、不判合格/不合格、不替代人工与专业排版核查**。

### 1. 通用文体与中文综述连贯性线索检查：`scripts/check.py`

```bash
python -I -X utf8 "<skill目录>/scripts/check.py" "<稿件路径>" --profile <名称> --scope full|body|abstract|excerpt --json
```

- 可用 `--profile`：`zh-research`、`zh-review`、`en-research-hpj`、`en-review-hpj`、`en-nature`、`zh-generic`、`en-generic`
- 对 `zh-review` / `zh-generic` 额外输出 `review_signals` 4 项启发式线索：`paragraph_tail_summary_rate`（段末总结口癖）、`defensive_hedge_rate`（审计式叠甲）、`weak_transition_opener_rate`（段首弱衔接词）、`long_sentence_rate`（按 `。！？` 切分的超 50 汉字长句）。
- 历史基线均设为 `legacy_unverified`（`comparison_status: not_compared`），旧版分项脚本 `check-en-research.py`、`check-en-review.py`、`check-zh-research.py` 保留为兼容转发入口。

### 2. 中文微观 AI 味与标点病灶检查：`scripts/check_micro_zh.py`

```bash
python -I -X utf8 "<skill目录>/scripts/check_micro_zh.py" "<稿件路径>" [--topic wax] [--json]
```

- 默认扫描中文摘要与正文，跳过 `.docx` 表格与 `w:del` / `w:moveFrom` 删除修订，并在 `参考文献 / References` 处自动截断。
- 输出 6 类启发式线索：`段中冒号`、`空泛高大上套话`、`机械对称连接词`、`普通词双引号`、`超长解释性小括号`、`英文压缩词与禁词`（`--topic wax` 可追加表皮蜡质专题高频词检查）。

---

## 安装与使用

### 方式一：从 GitHub Release 安装（推荐）

1. 在本仓库 [Releases](https://github.com/wjyxiaojiu-del/journal-style-skill/releases) 下载最新 `journal-style-v2.0.zip`。
2. 解压到你的通用 Skill 目录，使路径形如：
   - 通用 `~/.agents/skills/journal-style/SKILL.md`
   - 或对应客户端目录（如 `~/.claude/skills/journal-style/`、`~/.codex/skills/journal-style/`）

### 方式二：Git 克隆

```bash
git clone https://github.com/wjyxiaojiu-del/journal-style-skill.git ~/.agents/skills/journal-style
```

安装后直接在对话中说明目标语言、体裁、目标期刊与档位（如 `standard` / `deep` / `review-coherence`）即可调用。

---

## 目录结构

```text
journal-style/
├── SKILL.md                                  # 主指令：事实边界、路由、四档模式、L1–L3 执行与体检入口
├── README.md                                 # 本说明文档
├── LICENSE                                   # MIT License
├── .gitignore
├── references/
│   ├── anti-defensive-calibration.md         # 论断校准与反防御性写作专项（裁决优先级、7级动词、四层判据）
│   ├── abstract-polishing-guide.md           # 摘要专项指南（四模板 + 反报菜名 + 微观去AI味4条）
│   ├── section-submission-guide.md           # 部件与投稿专项（标题/引言/讨论/图注/语法/投稿配套件）
│   ├── plant-polishing-rules.md              # 植物学领域规范（基因/蛋白/拉丁名/单位/中英表达替换）
│   ├── domestic-word-rules.md                # 国内期刊 Word 排版叠加层（混排/数字/单位/术语/OOXML检查）
│   ├── zh-review-guide.md                    # 中文综述写作规范（三层连贯性、八大病灶、作者本位反防御）
│   ├── zh-review-micro-style.md              # 中文综述微观文风实战规范（9条死命令、替换表、对照示范、60秒自检）
│   ├── zh-research-guide.md                  # 中文研究型论文写作规范
│   ├── en-review-guide.md                    # 英文综述写作建议（HPJ / HR / PBT）
│   ├── en-nature-guide.md                    # Nature Plants / Molecular Plant / NC 分刊观察
│   └── baselines.json                        # 历史语料分布存档（全部标为 legacy_unverified，禁用自动比较）
├── scripts/
│   ├── check.py                              # 统一只读文体体检脚本（7 profiles + review_signals）
│   ├── check_micro_zh.py                     # 中文微观 AI 味与标点病灶只读检查脚本（纯标准库）
│   ├── check-en-research.py                  # 兼容转发入口
│   ├── check-en-review.py                    # 兼容转发入口
│   └── check-zh-research.py                  # 兼容转发入口
└── tests/
    ├── test_check.py                         # check.py 指标与 review_signals 单元测试
    ├── test_entrypoints.py                   # 入口契约、只读与路径隔离回归测试
    ├── test_micro_zh.py                      # check_micro_zh.py 单元测试
    └── polishing_cases.json                  # 14 条行为评审合成用例
```

---

## 运行测试

在技能根目录执行（使用 `-B` 避免生成 `.pyc`）：

```bash
python -I -B -X utf8 -m unittest discover -s tests -v
```

当前全套 **71 项**回归测试全部通过。

---

## 更新日志

### v2.0（2026-12-13）

- **反防御与论断校准体系融合（`references/anti-defensive-calibration.md` + 全指南对齐）**：
  - 引入五级裁决优先级、中英文 7 级动词强度阶梯与研究设计匹配硬线；
  - 落地“删掉限定后是否仍被数据/文献支持”一句话判据与四层留删判据，保护 `A → B` 论证桥梁，严防“去 AI 味”误删必要科学限定；
  - 梳理五类“叠甲”写法改法、5 类段落任务清单、审稿人六类问题纪律（含 Discussion 冲突理论严禁和稀泥）与 11 项定稿自检；
  - 协调体裁分工：背景条件内置主句，关键争议与核心证据缺口用简洁边界句独立交代，细节局限入表注。
- **中文综述微观文风与纯标准库体检工具（`zh-review-micro-style.md` + `scripts/check_micro_zh.py` + `tests/test_micro_zh.py`）**：
  - 固化中文综述 9 条微观死命令、跨领域/专题替换表、真实“AI 味病句 → 老教授改句”及标杆句法示范、60 秒自检清单；
  - 新增纯标准库脚本 `check_micro_zh.py`（零外部依赖，直接解析 `.docx` 并跳过表格与删除修订）与 11 项专项单元测试；
  - 对英文与摘要指南瘦身并补入“微观去 AI 味 4 条”与“以一手原文为准 / 文外三项缺口核对清单”。
- **综述连贯性重构与 `review-coherence` 模式（`SKILL.md` + `zh-review-guide.md` + `scripts/check.py`）**：
  - 新增 `review-coherence` 固定四栏减法把关档位、L3“抽链—聚类—真承接—清口癖”四步法、三层连贯性与八大病灶表、正文—图—表零复读规范，并区分研究论文与综述的数值保留策略；
  - `check.py` 新增中文综述 `review_signals` 四项启发式线索，修复 `.docx` 双语表头 `References` 误截断等问题；
  - 补入 `domestic-word-rules.md` §8.7 Word OOXML 段落标记合并规则，修复 `zh-research-guide.md` 过时节号引用，清理仓库历史 `__pycache__` 缓存并正式打包 Release。

### v1.1（2026-11-22）

- 确立科学事实保护最高优先级、基因命名防呆、333 篇语料 `legacy_unverified` 诚实化、`HPJ` 官方作者指南核验及 `scripts/check.py` 统一只读入口。

---

## License

[MIT](LICENSE)
