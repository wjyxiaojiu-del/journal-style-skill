# 植物学领域润色规则（条件式词库）

遵守 `../SKILL.md` 的科学事实边界与优先级。词库不是批量替换指令；先识别物种、实体和证据强度，正确表达可不改。表中符号是辨识示例而非命名权威，具体刊规本轮未外部核验，使用前查官网。

## 一、基因 / 蛋白命名规范（投稿前核查）

以下前缀并非唯一映射（如 Cs 可用于柑橘或黄瓜）；基因、蛋白、等位基因、构建体可能共享符号，不能凭大小写判定或重命名。

| 物种 | 属种前缀 | 基因（斜体） | 蛋白（正体） | 突变体示例 |
|------|------|------|------|------|
| 拟南芥 | At | *AtMYB2* | AtMYB2 | *myb2*（示例，具体等位编号需核对） |
| 水稻 | Os | *OsCER1* | OsCER1 | *cer1-1*（示例，需核对） |
| 玉米 | Zm | *ZmMYB4* | ZmMYB4 | — |
| 番茄 | Sl | *SlCNR* | SlCNR | *lecer6* |
| 苹果 | Md | *MdKCS2* | MdKCS2 | — |
| 葡萄 | Vv | *VvCER2-1* | VvCER2-1 | — |
| 梨 | Pbr/Pb | *PbrKCS28* | PbrKCS28 | — |
| 柑橘 | Cs/Cit | *CsCER7* | CsCER7 | — |
| 黄瓜 | Cs | *CsGLF1* | CsGLF1 | *csGLF1* |
| 蓝莓 | Vc | *VcKCS19* | VcKCS19 | — |
| 冬瓜 | Bh | *BhWAX* | BhWAX | — |
| 大豆 | Gm | *GmMYB* | GmMYB | — |
| 棉花 | Gh | *GhCER* | GhCER | — |
| 白菜 | Br | *BrCER1* | BrCER1 | — |
| 杨树 | Pt | *PtKCS* | PtKCS | — |

规则要点：
- 大小写、连字符和等位编号遵循具体物种及已确认命名，不要求家族成员必有连字符；*cer1-1* 之类不能仅凭形式推断是何物种的等位基因。
- 基因通常斜体、蛋白通常正体，但保留注册符号的大小写（如 AtMYB2 蛋白，不改为 ATMYB2）。mRNA、突变体与株系字体按实体和适用规范确认；"the AtMYB2 protein" 中蛋白符号正体。
- 启动子/报告构建体如 pAtMYB2:GUS、互补株系如 COM-AtMYB2，先确认原始构建体名称及分隔符，再按刊规排版，不把构建体当单一基因自动改名。
- 无字形歧义的已列示例：*OsCER1*（水稻，*Oryza sativa*）；缩写后仍为斜体 *O. sativa*。番茄学名为 *Solanum lycopersicum*，不能写 Solanium；旧 SI/Sl 含混基因示例不猜测替换，须核对原始符号。

## 二、拉丁学名与分类规范

- 属+种通常首次全称斜体，后续在无歧义时缩写：*Mangifera indica* → *M. indica*。命名人依分类语境与已核验刊规决定；需要且已确认时写 *Mangifera indica* L.，L. 正体，不能给所有首次学名强加命名人。
- 已确认的栽培品种名通常正体单引号：'台农 1 号'、'Keitt'、'Idared'；不把商品名、株系号或未确认材料自动改为品种名。
- 杂交/多倍体写法保留原文语义，格式按规范核对；CDS/cDNA 正体。

## 三、单位与数字规范

- 蜡含量可按单位面积 μg·cm⁻²，或按质量 mg·g⁻¹ 表示；FW/DW 是鲜重/干重基准，原文有则保留，缺失须确认，不能由排版补入。
- 单位须对应实际指标：水势可用 MPa，气体通量可用 μmol·m⁻²·s⁻¹；导度、透性等取决于定义，cm·h⁻¹ 与 mol·m⁻²·s⁻¹·MPa⁻¹ 不能未经换算/基准确认互换。
- 数字与单位间空格：6 792 万 t → 英文 "67.92 million tonnes"（6792 × 10⁴ ÷ 10⁶ = 67.92，保留有效数字）；"5 min"“3 h”“12 d”（min/h/d 不加缩写点）
- P 值字体如 *P* < 0.05；n = 3、χ²、t 等按统计记号和刊规排版，不改样本量、SD/SEM、P 值或检验名称。
- 温度：25 ℃（中文）/ 25 °C（英文）；仅等值排版，不改变处理温度或时长。

## 四、中式表达 → 期刊地道表达（英文润色替换表）

| 原表达 | 条件式建议（不是强弱升级表） |
|------|------|
| In order to explore/investigate… | To explore/investigate …；不自动改成检验假设的 To test whether |
| The results showed that …（重复） | 可直接陈述其后的原结果；We found that 仅用于本研究，不添加图号、增幅或 significantly |
| plays an important/critical role in | 保留原证据层级；contributes to/functions in 也需语义相符，不能无证据升级为 is required for/is essential for |
| With the development of …（空泛开头） | 仅在无实质信息时删去；具体技术背景保留 |
| more and more studies | an increasing number of studies（原文确有增长含义时）；不凭空声称 evidence 积累 |
| has a great significance for | 可改为具体且已有依据的意义表述，不补应用效果 |
| in order to / so as to | to（目的关系不变时） |
| due to the fact that | because（原因关系不变时） |
| respectively | 对应关系清楚可保留；standard/deep 重排时逐项核对映射 |
| it can be seen from Fig. 3 that | Fig. 3 shows … / As shown in Fig. 3, …（图号及命题不变） |
| study on the … of | studies of … / … research（按原意和语法） |
| firstly, secondly | First, / Second, 为可选风格，不是必改错误 |
| obviously / very | 可删无依据强调；不自动替换为 markedly/substantially 来暗示效应量 |
| make a comparison | compare（语法及比较对象不变） |
| approximately about | about（二选一，保留近似含义） |
| At present / Nowadays | 有时间边界则保留，不自动改为范围不同的 To date |
| good/bad method | 含义不清时请作者说明评价维度，不凭空改为 robust/effective/unreliable |

## 五、图表引用句式对照

| 历史分组（刊规待查官网） | 结果引用示例 | 图引用示例 | 表引用示例 |
|------|------|------|------|
| 园艺学报（中文） | 结果表明……/ 由图 3 可知…… | 如图 3 所示 | 表 2 显示 |
| HPJ/PBT（引文历史观察为 author-year） | Fig. 2a shows … / We found that … (Fig. 2) | (Fig. 2a, b) | (Table 1) |
| HR（引文历史观察为数字上标） | Fig. 3a–c | (Fig. 3c, d) | 按该刊要求 |
| NP/NC（各自核验，不与 HR 合并） | Extended Data Fig. 3 仅在该刊及稿件确有此类图时 | 按该刊要求 | 按该刊要求 |
| Molecular Plant（单独核验） | As shown in Figure 1A … | (Figure 1A) | (Table S1) |

- 多面板引用可见 Fig. 1a–c、Fig. 1a and 1b；补图可见 Supplementary Fig. S1 / Fig. S1。字母大小写和 Supplementary/Extended Data 必须对应现有图与具体刊规。
- 图注首句可用简明主题句；如 "MdKCS2 promotes wax alkane biosynthesis" 仅在该因果结果已有证据时使用，不从示例补结论；再逐面板说明。

## 六、期刊惯用结构句式

以下仅供整理原有论证，不用于补缺口、实验、机制或文献；may、possibly 等限定及原有因果层级必须保留。后续实验建议只能另列待作者考虑，不擅自加入润色稿。

**引言 gap 句：**
- "Although … , whether/why/how … remains poorly understood."
- "However, the mechanism underlying … has not been fully elucidated."
- "Whether X directly contributes to Y is unknown."

**目的句（研究论文）：**
- 中文："为此，本试验以……为材料，探究……，以期为……提供依据。"
- 英文 Nature 系："Here we show that …" / "Here we identify … as …"
- 英文 HPJ/PBT："To investigate the role of X, we …" / "In this study, we examined …"

**讨论对比句：**
- 一致："This result is consistent with the previous finding that … (Zhang et al., 2021)."
- 矛盾："However, our results contrast with … , possibly because of differences in …"
- 局限："We cannot exclude the possibility that …" / "A limitation of this study is …"

**综述展望句：**
- "…remains poorly understood at the post-translational level."
- "An open question is whether X acts upstream or downstream of Y."
- "Future studies should prioritize in situ validation in the target fruit."

## 七、术语一致性检查清单

- [ ] 同一实体命名一致；基因 *OsCER1* 与蛋白 OsCER1 字体可不同。SI/Sl 等字形歧义查原始命名，不批量替换
- [ ] 属种名全称/缩写无歧义；命名人是否需要按分类语境与刊规确认；品种名与株系区分
- [ ] 单位基准一致或明确区分；μg·cm⁻² 与 μg/cm² 可等价排版，不判为科学错误；FW/DW 不擅补
- [ ] 缩写与全称对应，例如 epicuticular wax 可定义为 EW；AW/EW 等不同缩写先核对作者定义，不猜测展开
- [ ] 图表编号、面板与正文引用对应；不凭缺号补造图表
- [ ] 星号和字母可对应不同比较，核对图注、n、SD/SEM、P 值与检验，不机械统一符号
- [ ] 时态符合所述对象：方法/本次结果常用过去时，普遍事实与图表描述可用现在时；合法混合不强改
