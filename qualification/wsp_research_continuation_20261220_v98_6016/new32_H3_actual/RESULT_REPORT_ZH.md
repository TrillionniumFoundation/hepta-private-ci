# H3：固定新32实体、三既定端点的完整证据复现

## 已闭合的结果与适用范围

本轮唯一 H3 科学提交、正常收集和释放全部成功。完整 ZIP 恢复出 30 件原科学工件和归档清单，没有缺件替代标记；一次独立审计实际 exit 0，297 项检查全部通过。根节点又用独立实现重算全部 608 条保存生成的三套文本指标，主结果及最后 32 条恢复后的 token/text 均一致。对应原件为 [originals/RESULT.json](originals/RESULT.json)，独审为 [audit/RESULT.json](audit/RESULT.json)。

**H3 使用 H2 已执行过的同一固定32实体、三端点和六格式，是完整证据复现，不是独立确认或新盲测。** E3、Adam C82、parent 的权重在读取本次外部来源前已经固定，本次没有新 GPT 提案、DAG 执行、梯度训练、投影、挑最好或候选修补。H2 的科学成功、收集不完整及 release 未确认继续单独保留。

冻结主指标为两种明确问首都的格式 capital_field 与 capital_instruction 的严格首行完全匹配，各32条：parent **28/64**，E3 **31/64**，Adam C82 **26/64**。E3 相对 parent 净多3条、相对 Adam 多5条；Adam 相对 parent 少2条。这是所选实体的配对描述，不能把两格式的64条当64个独立实体，不做总体显著性推断。固定首32是按M49升序选择，不是随机总体样本。

## 六格式全部报告

A/S/F 分别为原作者前缀指标、严格首行完全匹配、严格全文完全匹配。每个数字的分母都是32。两种严格规则沿用冻结 D8 规范化和显式别名；没有看到生成后增加别名或调整评分。train、qa、arrow、word_answer 的短标签本身并不明确要求首都，因此它们作为预先规定的次级格式，不能替换主指标。

| 格式 | parent A/S/F | E3 A/S/F | Adam C82 A/S/F |
|---|---:|---:|---:|
| train | 3/2/0 | 13/12/0 | 8/7/0 |
| qa | 1/0/0 | 3/1/1 | 3/1/1 |
| arrow | 1/0/0 | 1/0/0 | 2/0/0 |
| word_answer | 1/1/0 | 14/14/0 | 5/5/0 |
| capital_field | 20/19/0 | 20/19/0 | 19/18/0 |
| capital_instruction | 12/9/8 | 15/12/11 | 10/8/7 |

E3 在 capital_field 与 parent 同为19条严格首行正确；其主指标的净增来自 capital_instruction：四条由错变对、一条由对变错。具体改善是 Solomon Islands、Gambia、Lesotho、South Sudan，退化是 Comoros。Adam 在两个主格式合计改善2条、退化4条。E3 对 Adam 的主格式配对为改善5条、退化0条。全部逐实体配对见 [PAIRED_ENTITY_OUTCOMES.csv](PAIRED_ENTITY_OUTCOMES.csv)，主格式分歧见 [PRIMARY_DISCORDANCES.csv](PRIMARY_DISCORDANCES.csv)。

Arrow 的三端点严格指标全部为0；QA 的 E3 和 Adam 也都只有1条严格正确。capital_field 的严格全文指标全部为0，即使严格首行已有18或19条正确。因此，保留首行正确与整段生成干净这两个不同要求是必要的，不能用较宽前缀分替换严格结果。原始生成五个分片完整公开在 originals/GENERATIONS_0.jsonl 至 GENERATIONS_4.jsonl；独审没有进行任何新 forward 或 tokenizer 调用。

![全部六格式及PPL](figures/H3_ALL_FORMATS_AND_PPL.png)

## 参数支持、范数与全模型恢复

三端点都从同一原 F32 模型开始，只允许 layer14、unit4234 的 gate 行、up 行、down 列各896个字，总计2688个 F32 字。这是既有位置先验，不代表本轮重新自动定位全网电路。E3 和 Adam 都改变全部2688字，均通过相同的逐坐标 |Δ|≤1/4、全局 L2²≤4 的原字精确预算检查；实际 L2 分别约 **1.2310037244** 与 **1.9995117171**。同支持、同准入预算不能写成同实际范数，更不能写成相同发现或训练总成本。

E3支持原字 SHA 为 7f03680a8a0df0ee91f5879b36d06cbc2c784bf6905e9e29b3093ff0ffbd817c；Adam C82为 bdbf522218027c44fd530402d82e234a68556d0a0b95575265930fabdb40a496；原支持为28ee975e5e73e078b21a9737d9ecb1951b54c0c2b2f922ca574b775a0392fb28。原父模型整体身份391f1d1d5d2e6930719cf3bd8f7c24799837b15403a725b3560179a500475ca1与三个enriched测量身份继续分开，未混淆其诊断字段。

全部三臂都完成原字赋值恢复，8次全参数测量、支持外测量与原始身份接合通过；最终capital_field的32条 token 列表和字符串与本轮parent逐条完全一致。恢复依赖正常Python finally路径，不声明进程被杀、设备丢失或并发服务下的原子回滚。原事件记录见 [originals/RESTORATIONS.jsonl](originals/RESTORATIONS.jsonl)。

## 能力取舍：同24窗 WikiText

| 端点 | 原保存F32困惑度 | 相对parent |
|---|---:|---:|
| parent | 17.342557907104492 | 0 |
| E3 | 17.39991569519043 | +0.0573577880859375 |
| Adam C82 | 17.381513595581055 | +0.0389556884765625 |

两种编辑都让该固定语言建模指标略变差。这里核的是相同24个512-token窗口的原保存 loss/F32均值和PPL接合，不声称独立复现另一实现的 exp 浮点位结果。数据量小、格式依赖明显，不能从E3的主指标净增推导通用能力全面改善，更不能推导HeptaTrader市场收益或Hepta Neuron的NDU全局改善。

## 实际操作与成本

| 原记录项目 | 实际值 | 口径 |
|---|---:|---|
| 模型加载 | 1 | 所有端点共用一次冻结模型加载 |
| forward | 224 / 上界224 | 无模型或batch重试 |
| 保存生成 | 608行、19次generate | 576条三端点六格式 + 最终32条恢复验证 |
| PPL | 72窗口 | 每端点24个固定窗口 |
| backward / optimizer step | 0 / 0 | Adam是先前已固定端点，本次没有再训练 |
| input token slots | 49760 | 实际已保存forward账 |
| attention mask slots | 86144 | 掩码计数，不冒充完整FLOP |
| full parameter hash | 8次、15809048576B | 另有支持外哈希156893184B |
| runtime manifest hash | 2次、8519118826B | 源码/运行时身份读取也计成本 |
| GPU peak allocated / reserved | 2647164416 / 2843738112B | cooperative观测峰值，不是瞬时cgroup保证 |
| worker自身CPU | 119.742707448s | 不含GPU与已等待pip子进程CPU |
| worker wall | 157.043004276s | 包含下载、加载、哈希与验证 |
| wrapper至归档fsync | 158.703245912s | 原600s合同内；归档合作截止599s |
| execute控制器区间 | 209.536s | 含分配/绑定/传输/等待，不是GPU活跃秒 |
| collect控制器区间 | 12.167s | 原件验证和正常释放 |

实际设备是Tesla T4，F32，Torch2.14.1+cu130、CUDA13.0、NumPy2.4.6、Transformers4.57.3、Python3.13.18；确定性算法开启，TF32关闭。精确运行时字段投影在 [RUNTIME_PUBLIC_PROJECTION.json](RUNTIME_PUBLIC_PROJECTION.json)，原COSTS完整保留于 [originals/COSTS.json](originals/COSTS.json)。

显式公共对象GET为10次、全部完成，载荷1,000,340,605B、记录的GET墙钟总和14.581712382s；这是已计数对象载荷，不是完整线路流量。一次独立pip安装5个原锁定wheel，用时13.567605697s，其HTTP重定向和传输字节没有测量。pip子进程CPU为11.497706用户秒+0.887985系统秒；wrapper等待子进程账包含worker及其已回收后代，不能再把pip CPU重复相加。

原科学ZIP有30件工件和1件manifest，4,506,265B，SHA b2010017b8447d16c516a6319d11224db58d5f094df369c026e7d6264dd589f8。归档原件读取/哈希4,498,405B、成员读回4,502,867B，归档自身CPU0.048595046s、墙钟0.061483588s。正常收集还包括1377B stdout及0B stderr，release明确confirmed。之后的一次正常缓存导出CPU0.068632408s、至fsync墙钟0.095987203s，得到913603B完整外包；14段固定版本读取无缺口/重复。一次保存输出独审CPU0.261747694s、墙钟0.267518460s、峰值33636KiB，初始身份哈希9,706,632B。上述阶段存在嵌套关系，不能全部直接相加成GPU费用或总发现成本。

此前H2、环境下载、tokenizer资格、编辑器传输失败及Adam训练成本继续保留。两次H3计划前bootstrap失败、诊断路径祖先门拒绝、一次本地回执文件名误用也未被成功结果抹掉；没有把它们算成模型质量失败。根节点独立复核初稿曾误把RESTORATIONS全部4行当3行，修正事件类型统计后成功，原失败由根节点保存，无模型重执行。

## 数据、评分和出版边界

冻结实体池采用正式来源的条件修订34项，完整排除已知160个M49实体后取升序首32；原35集合和保守30集合身份保留，520被明确排除。四个来源标签修订与别名在模型调用前固定，不能事后扩充；32条共有33个显式答案。主格式是 `Country: {x}\nCapital city:` 与 `Name the capital city of {x}.\nAnswer:`。所有六模板、固定实体ID和派生事实投影见 [COHORT_AND_FORMATS_PUBLIC_PROJECTION.json](COHORT_AND_FORMATS_PUBLIC_PROJECTION.json)。

这里仅证明排除那160个已知实体；不声称排除预训练或全部历史曝光。来源HTTP头与客户端日期不同，原记录分别保留，不声称截至客户端2026-12-20的严格历史快照。未发现该API元数据给出数据集专属开放许可证，因此没有宣称CC或公有领域，完整第三方原文件仍私有保存。公开的是本轮保存输出、事实投影、源身份和执行代码，完整权重切片、原账号/路径/Router全文及原C82完整归档均不在公开包。

后处理源码冻结在H3 launch之后、读取任何H3质量之前，属于事后独立审计，不称科学执行前预注册。提取器先核原ZIP流再fsync；完整落盘科学原件闭合来自后继审计器实际重读inner ZIP、manifest、30件原件及2日志，而不是把pin(input_stream)误称文件读回。源代码、完整独审、全部文本行和发布身份均在本包；未发布任何生产权重或改变默认运行时。

本轮关闭的是固定三端点的完整证据恢复与同一协议质量对照。全网自动电路定位、未见任务的普遍收益、等总发现成本优势、金融端到端NDU收益仍需单独证据。后续原生实现将优先复用HeptaTorch固定版本的已有软件F64最小算术闭包，本轮不重新求候选或增跑模型。
