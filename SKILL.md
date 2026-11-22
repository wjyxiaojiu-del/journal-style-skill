---
name: journal-style
description: 植物学论文期刊风格润色执行器（含国内 Word 稿件专项）。基于 333 篇真实期刊论文（园艺学报中文综述/研究论文、HPJ/HR/PBT 英文综述/研究论文、Nature Plants/Molecular Plant/Nat Commun 顶刊）蒸馏的写作规范、中英文混排规则与植物学润色词库。当用户要求润色、改写、按期刊风格写作、中译英、投稿前检查、文体体检、或"Word 稿件清理"时使用。支持 quick/standard/deep 三档润色。
---

# Journal Style — 植物学论文润色执行器

基于 333 篇真实期刊论文蒸馏数据，对植物学论文做**可验证的风格润色**。国内 Word 稿件（中英文混排、标点、数字单位、文档格式）走 §0 的 domestic 通道。

## 0. 先判定目标（缺什么就问用户）

四个维度决定加载哪套规范与词库：
1. **语言**：中文 / 英文；**载体**：国内期刊 Word 稿件默认走 domestic 通道
2. **体裁**：综述 / 研究论文
3. **目标期刊**：园艺学报 → zh；HPJ/PBT → author-year；HR → 上标数字；Nature Plants/Molecular Plant/NC → Nature 系
4. **润色档位**（用户没说默认 standard）：
   - `quick`：只做 L1 机械修正（10 分钟内）
   - `standard`：L1 + L2（默认）
   - `deep`：L1 + L2 + L3 逐段风格重写（约等于一次 co-writing）

## 1. 加载规范（按目标读取 references/）

| 目标 | 规范文件 | 额外必读 |
|------|------|------|
| **润色特定部件（标题/引言/讨论/图注/语法/投稿件）** | **`references/section-submission-guide.md`**（专项） | 对应体裁规范 |
| **只润色摘要（任意语言/体裁）** | **`references/abstract-polishing-guide.md`**（专项） | 对应体裁规范 |
| **中文 Word 稿件（国内期刊，所有体裁）** | **`references/domestic-word-rules.md`（先行，L1 主依据）** | `references/plant-polishing-rules.md` §一~三、七 |
| 中文综述（园艺学报） | `references/zh-review-guide.md` | 同上 + `domestic-word-rules.md` |
| 中文研究论文（园艺学报） | `references/zh-research-guide.md` | 同上 |
| 英文综述（HPJ/PBT/HR） | `references/en-review-guide.md` | `references/plant-polishing-rules.md` 全部 |
| 英文研究论文（HPJ/PBT/HR） | 用 §3 英文研究论文速查 | 同上 |
| 英文研究论文（Nature Plants/MP/NC） | `references/en-nature-guide.md` | 同上 |

## 2. 诊断 pass（改之前先量化）

对用户稿件计算（中文按每万汉字，英文按每万词）：
- 句长（中位、长句占比）、被动/主动、we 或 本研究/本文密度
- 衔接词密度（Moreover 系 / 同时系）、转折词、Notably 系
- 自指句（This review… / 本文中…）与展望/缺口密度
- 引用格式（author-year vs 数字制）、引用密度
- 植物学规范项：基因/蛋白斜体正体、品种引号、单位格式、术语一致性

与目标规范的"量化基线"表对照，列出**偏离 >50% 的项**作为润色重点。诊断结果先给用户看，再动手。

## 3. 三级润色执行

### L1 机械修正（确定性规则，直接改）

**中文 Word 稿件先跑 `references/domestic-word-rules.md` 八大类**：
一 中英文混排（中西文空格、全角半角分语境、Liu C 姓空格）
二 数字与量词（阿拉伯+量词、千分位空格、一字线范围）
三 单位格式（μmol·m⁻²·s⁻¹、*P* 斜体、数字单位间空格）
四 术语格式（基因斜体/蛋白正体、拉丁学名、品种引号、缩写展开）

**英文/通用规则**：
- 引用格式转换（author-year ↔ 数字制）；作者姓名空格（LiuC → Liu C）
- 基因/蛋白/突变体斜体正体规范（见 plant-polishing-rules §一）
- 拉丁学名斜体与缩写规范、品种名引号（§二）
- 单位与数字格式（§三）；P 值斜体
- 图表引用句式统一（§五对照表）
- 中式冗余删改（§四替换表逐条扫描：in order to / plays an important role / with the development of / the results showed that 滥用等）
- 英文语法高频错扫描（中文作者清单：冠词 the 遗漏、时态混用、data 单复数、悬垂分词、"In this paper" → "In this study"，见 section-submission-guide §五）
- 部件专项润色入口：标题/引言/讨论/图注按 section-submission-guide §一~四逐段执行；全文顺序按其 §七

### L2 句段改写（按目标期刊密度）
- 拆长句：一句一动作，句长压到基线（英文 18–21 词、中文 60 字左右）
- 语态调整：目标密度（中文研究 7 千字语态中性；英文研究被动 35–135/万词按刊；Nature 系方法被动+故事线 we 主动）
- 衔接注入：按密度目标补 Moreover 系 / However / Notably（不得堆砌）
- 自指句：综述/顶刊论文补 "This review highlights… / In this review, we… with emphasis on…" / "Here we show that…"
- 缺口句：每 2–3 节一个（中文"有待/亟待"，英文 "remains poorly understood / an open question"）
- 中译英去中文腔：判断前置、名词化排比转动词驱动

### L3 风格对齐重写（deep 档）
- 按目标期刊重排章节骨架（中文研究论文五章制 / Nature 系无编号连贯叙事）
- 展望/结论段按期刊惯例重写（中文=方案式分点；Nature 系=结尾不展望，gap 在引言）
- 摘要按目标字数与四步/三段式重写
- 图表配置建议（若与目标刊典型配置差距大，给增删建议而非强改）

## 4. 体检复核（润色后必做）

统一体检脚本（支持 docx/pdf/txt 直读，输出"稿件 vs 基线"对照表 + 定性检查清单）：

```bash
python -I "<skill-dir>/scripts/check.py" <稿件路径> --profile <目标>
# profiles: zh-research | zh-review | en-research-hpj | en-review-hpj | en-nature
```

- 逐项输出 ✓/⚠（偏离基线 >1.5x 或 <0.5x 标 ⚠），⚠ 项即润色重点
- 旧脚本（check-zh-research.py 等）保留作分项详查
- **Word 稿件另过 domestic-word-rules.md §八技术层**：上标下标（m⁻²、CO₂）、样式层级、三线表、图表 dpi、交叉引用域更新

## 5. 输出格式

- **默认**：润色对照表（原句 → 改句 → 修改理由分类 L1/L2/L3），逐条列出，不打乱用户文档
- 用户要"直接改文件"：另存 `<name>_polished.docx`（不改原文件），改动处以 Word 批注标注理由
- 中文论文的英文目标：输出英文正文 + 引用格式已转换的说明；提醒参考文献格式转换需书目工具配合

## 6. 植物学硬规则（任何档位都执行，详见 references/plant-polishing-rules.md）

- 基因斜体 / 蛋白正体 / 突变体小写斜体；物种前缀表（At/Os/Zm/Sl/Md/Vv/Pbr/Cs/Vc/Bh/Gm/Gh/Br/Pt）
- 拉丁学名斜体，首次全称 + 命名人，之后缩写；品种名正体单引号
- 单位空格与斜杠格式（μg·cm⁻²、mg·g⁻¹ FW）；*P* 斜体
- 中文文献中英对照双列（园艺学报）；硕士论文可引
- 术语一致性七项检查（§七）

## 7. 速查基线表（每万词/字，中位数，详见 references）

| 目标 | 句长 | 被动 | we/本研究 | 自指 | 展望/缺口 | Moreover 系 | 引用密度 |
|------|----:|----:|----:|----:|----:|----:|----:|
| 中文综述（园艺学报） | 62 字 | — | 本文 9 | 14/19 篇"本文中系统" | 2 | 同时/此外 7.9 | 34–69 篇 |
| 中文研究论文（园艺学报） | 62 字 | 中性 | 本研究 9 | 目的句 2.2 | 2 | 7.9 | 34.5 篇 |
| 英文综述 HPJ | 21.3 词 | 37 | 1.4 | 1.8 | 2.3 | 11.8 | 79（a-y） |
| 英文综述 HR | 19.7 词 | 47 | 4.3 | 3.2 | **5.2** | 9.5 | 上标 |
| 英文综述 PBT | 19.3 词 | 38.5 | 1.1 | 1.9 | 2.5 | 11.7 | 75（a-y） |
| 英文研究 HPJ/HR/PBT | 19.5–22.9 词 | 100–135 | 5.6–20 | — | 1–2 | 7.5–9 | 28–37（a-y）|
| **Nature 系研究** | 21.5–23.5 词 | 100–118 | **30–34** | Here we 0.8（NP） | 0.7–1.2 | 4–7.6 | 上标 |
| Nature Plants 综述 | — | — | — | — | — | — | 上标 |

## 8. 语料与数据

- 中文综述 19 篇：`<corpus-dir>/园艺学报综述\`
- 中文研究论文 110 篇：`<corpus-dir>/园艺学报研究论文\`
- 英文综述 64 篇：`<corpus-dir>/英文综述风格语料\{HPJ,HR,PBT}\`
- Nature 系 89 篇：`<corpus-dir>/顶刊植物学英文语料\{NaturePlants,MolecularPlant,NatComms}\`
- 同主题对照研究论文 51 篇：`<your-paper-pdf-dir>\`
- 指标 JSON：`<analysis-dir>\{corpus-distill,yyxb-research-style,review-style-v2,nature-style,en-style-fingerprint}.json`

## 注意

- 语料为植物/园艺领域；非植物领域沿用句长/语态/衔接指标，领域词频表需重算。
- 引用格式转换涉及全部参考文献，提醒用户用 Zotero/EndNote 配合，不要手改几百条。
- 体检脚本对 docx 计数偏差 ±10%，对 PDF 语料已校准；对比看趋势与相对值。
