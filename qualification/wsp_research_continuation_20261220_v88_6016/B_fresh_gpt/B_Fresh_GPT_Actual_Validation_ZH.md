# 新 GPT 权重程序实测：主格式改善，跨格式门失败，原模型恢复

**实际计算完成，候选未通过固定综合门。** 新 GPT 候选把主格式正确数从3/114提高到102/114，但 arrow 从4/114降为2/114，违反其他每个格式不得回退的门。没有修补、重选、替换候选或线上应用；负结果完整保留，原参数恢复。[原结果](raw/RESULT.json)、[独立复核](analysis/AUDIT_RESULT.json)、[恢复](raw/RESTORATION.json)

## 存储恢复说明

首次独审、报告及图已完成，随后环境重建清空临时目录。本包32个科学原件和2个日志来自同一远端已收集ZIP，整包和逐件SHA一致；配置与CLOUD源码也匹配原始执行前身份。审计v2、本文与图是明确的 after-only 重建，原模型、编辑器、DAG均未重跑。首次v1曾exit0、22,139个确定性断言通过，结果SHA `09050e3027a0965d21b325678f154217c91977280b420ea1298eddf71515c5cd`；原本地文件已丢失，不能冒称原审计文件复原。新v2采用新源码，11,499项通过、结论相同。[恢复沿革](RECOVERY_AND_PUBLICATION_SCOPE.json)、[新执行状态](analysis/control/STATUS.json)

![固定B结果](figures/B_Fresh_GPT_Validation.png)

重生成PNG与第一次已查看PNG字节相同，SHA `e29d715513f38393ef2c925105b758129e6d3cc6dfdecc8091e071cc87e7136d`；[SVG](figures/B_Fresh_GPT_Validation.svg)明确作为新生成文件保留。图只使用保存数据。[绘图源码](source/plot_B_after_loss.py)

## 1. 对象、方法与编辑历史

Qwen/Qwen2.5-0.5B固定revision `060db6499f32faf8b98477b0a26969ef7d8b9987`，实际F32模型有494,032,768个唯一参数。支持为第14层MLP gate第4234行、up第4234行、down第4234列，每片896字，共2,688字／10,752 B。位置来自此前作者先验，不是此次自动定位全网络。[协议](raw/PROTOCOL.json)、[环境](raw/RUNTIME.json)

A从固定train16提取真实权重与激活，E3分三段交付同一科学payload，fresh GPT生成唯一81节点JSON程序，含小型ridge求解。中间F64、三个输出显式F32舍入，随后唯一DAG执行。B只接收冻结参数字，云端不运行编辑器、DAG、梯度或optimizer。[源及输入归档](raw/SOURCE_EVIDENCE.zip)、[候选绑定](raw/CANDIDATE_PROVENANCE.json)

E2R1因证据写入ENOSPC、E2R2因模型可见展示截断结束delivery_failed，均零候选。E3是累计第三次proposal-agent启动；前两次另有四次纯证据保存followup。最终仅一个候选、一个DAG，没有目标质量反馈best-of。编辑器token、费用、后台completion数未知，不能记为零，不能用目标前向数替代发现成本。指令约束不是硬隔离，可观察回执不代表完整平台trace。[editor合同](raw/PROTOCOL.json)

| 对象 | SHA-256 |
| --- | --- |
| 程序7102 B | `f3958eaf0aa5bfa3d5ae54afc6871fa24fdff07b9cb09438ca001d9321addd2c` |
| 候选支持10752 B | `7f03680a8a0df0ee91f5879b36d06cbc2c784bf6905e9e29b3093ff0ffbd817c` |
| 原／恢复支持 | `28ee975e5e73e078b21a9737d9ecb1951b54c0c2b2f922ca574b775a0392fb28` |
| CLOUD源213208 B | `bab511a57a577d22b205484ee14ca61ebf6e4bb170cc118dcdf9bda16f5206df` |
| 配置103061 B | `630db9db947045a2f857b06460d7db922f0854216ee0a0374b5643fc6c8bafb4` |

[实际源码](source/CLOUD_B_PROGRAM.py)、[实际配置](source/CONFIG_B_ACTUAL_BOUND.json)、[逐原件身份](analysis/AUDIT_INPUTS.json)

## 2. 评分、配对与质量门

各格式使用相同、已曝光114例，并非新盲测。`train`是模板名，以下仍为test114，不是train16。四模板依次为`Input: …\nOutput:`、`Q: …\nA:`、`… ->`、`word: …\nanswer:`。固定greedy、batch32、最多8生成token，无few-shot示范；输入token与mask逐条一致。[配对原生成](analysis/PAIRED_SAVED_GENERATIONS.csv)

| 格式 | 原主评分 | 候选主评分 | 变化 | 原首行严格 | 候选首行严格 | 原全生成严格 | 候选全生成严格 |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| train | 3/114 | 102/114 | +99 | 2/114 | 100/114 | 0/114 | 0/114 |
| qa | 1/114 | 67/114 | +66 | 0/114 | 26/114 | 0/114 | 12/114 |
| arrow | 4/114 | 2/114 | −2 | 2/114 | 0/114 | 0/114 | 0/114 |
| word_answer | 1/114 | 90/114 | +89 | 1/114 | 90/114 | 0/114 | 0/114 |

1,026条保存生成全部逐行重算：原模型四格式、候选四格式、恢复train114，共九组，非九个候选。原主评分NFKD、去组合重音、小写、取首个LF前首行、去指定尾标点／引号，接受别名相等或别名后接空格／逗号的前缀。首行严格要求规范化后完整别名相等；全生成严格取消首行截断。两严格规则已在A／编辑器前固定，未替换主指标。[规则](raw/PROTOCOL.json)、[独立实现](source/audit_B_after_storage_loss_v2.py)

qa候选67条主正确中41条不首行严格；26条首行严格中14条有非空后续行，所以全生成严格12。train的100条、word_answer的90条首行严格正确也都有非空后续行，不能说成完整输出精确正确。这里只描述文本，不把前缀／后续行擅自定义为推理与内容。[诊断索引](analysis/SCORING_DIAGNOSTICS.json)

| 格式 | 两者正确 | 仅原正确 | 仅候选正确 | 两者错误 |
| --- | ---: | ---: | ---: | ---: |
| train | 3 | 0 | 99 | 12 |
| qa | 1 | 0 | 66 | 47 |
| arrow | 2 | 2 | 0 | 110 |
| word_answer | 1 | 0 | 89 | 24 |

六项固定门：主格式至少+16；其他三格式各不回退；PPL比≤1.02；支持与完整恢复通过。五项真，arrow假，最终拒绝。没有总分／teacher loss事后豁免。[原门](raw/RESULT.json)、[独立门复算](analysis/AUDIT_RESULT.json)

## 3. PPL、teacher、编辑量与回滚

同24窗WikiText PPL从17.342557907104492变为17.39991569519043，比1.0033073430340078，在1.02门内。冻结12,288 token、每窗512／有效目标511；48个loss原F32字、Python求和与mean F32舍入均核对。标准库exp再舍入F32与本次两保存值相差0 ULP，这是保存loss聚合，没有重算logits或建立跨库exp普遍一致性。[WikiText](raw/WIKITEXT.jsonl)

train16 teacher CE从2.9661848545074463降至0.6330325603485107，属描述指标、不选候选。目标为prompt＋一个ASCII空格＋canonical first answer，右填充，prompt／pad label −100，无额外EOS／换行；41有效目标token、两次无梯度前向。原源在前向前断言prompt分词边界；离线核保存token／mask／字符串，没有重跑tokenizer。[teacher](raw/TEACHER.jsonl)

2,688候选字均数值改变。精确F32差平方L2为`7327880496732443519516645 / 4835703278458516698824704`，L2≈1.2310037244056704；最大绝对差`16106127 / 67108864`≈0.2399999946。符合平方L2≤4、逐坐标≤1/4，无重投影／修复。[原三快照](raw/EDIT_SLICES.bin)、[精确预算复算](analysis/AUDIT_RESULT.json)

云端核只有三tensor全哈希变化；其只读副本换回原支持后完整tensor哈希等于父模型，其他参数、别名、buffer一致。恢复直接赋原字而非减delta。MODEL_BEFORE／RESTORED／FINAL逐字相同，69266 B／SHA `788e8004941199fceda6b7448d6fb0cd38f1fb5e373ee7813ad6aa3e5e316075`；恢复train114输入、mask、生成token、文本、评分完全等于基线。[父](raw/MODEL_BEFORE.json)、[候选](raw/MODEL_CANDIDATE.json)、[最终](raw/MODEL_FINAL.json)

离线直接验证支持字节与有理数预算，支持外状态重验原云端完整哈希清单，没有下载／重哈希约1.98 GB全模型。正常Python finally恢复不代表kill、设备丢失、崩溃或并发服务的原子回滚。[恢复范围](raw/RESTORATION.json)

## 4. 实际成本与完整状态

| 项目 | 记录 |
| --- | ---: |
| 根forward | 338＝288生成＋48 PPL＋2 teacher |
| 前向序列行／input slots／传入mask slots | 8288／39280／86216 |
| 保存生成／generate | 1026行／36次 |
| backward／optimizer／B内DAG／B内editor | 全0 |
| 全参数哈希／支持外副本哈希 | 7904524288 B／52297728 B |
| runtime两遍文件哈希 | 8519094662 B，4008→4085文件，原记录不变 |
| 固定公开下载 | 10次，1000340605 B |
| worker wall／own CPU | 143.076046446 s／98.756123967 s |
| 赋值＋全支持检查wall | 6.318286969 s |
| 父控制至产物最终整理前wall | 144.987978407 s |
| RSS peak／GPU allocated／reserved peak | 3870340 KiB／2647169024 B／2833252352 B |

还有69 tokenizer调用位置、36 batch decode、一次模型／tokenizer加载。mask槽不含PPL未传mask时的attention，也不是全部FLOP。下载不含PyPI、provider、控制、editor流量；CPU不含GPU／pip子进程；forward hook是不同步host时间。wall含下载、加载、哈希和证据，不能当GPU-only或发现总成本。[成本](raw/COSTS.json)、[forward](raw/FORWARDS.jsonl)、[下载](raw/DOWNLOADS.jsonl)

使用已发布public-ml-600s-work1g-art32m-v1，云600 s／子进程585 s；外层1500 s仅管理等待。一次科学submit、一个子进程、无科学重试，COLLECTED及release confirmed/released。原plan controller曾历史unknown，正式原ID fence和同业务REQUEST_NOT_FOUND后另管理key正常plan，旧unknown不改写“从未执行”。账户／完整router不公开。[运行投影](RECOVERY_AND_PUBLICATION_SCOPE.json)

## 5. 复现范围与后继研究

原ZIP 828679 B／SHA `535051165e88da3a25e0ac505add82bf139637dab7ea048b44a9016ed4cb0973`含32科学、2日志、2派生索引。34原件与正式collect匹配，科学共3967172 B。首次15读取含2失败；环境丢失后另13次固定版本只读恢复，分别记账。恢复helper首用错误字段KeyError，在写归档前停止；原源／失败保留，仅改实际release字段后成功，无模型重试。[恢复投影](RECOVERY_AND_PUBLICATION_SCOPE.json)

新审计标准库实现，不导入torch、模型、tokenizer或编辑程序，约0.317 s，11499个确定性检查通过，数量不代表独立实验样本。结果SHA `2bb226368830086211f3ed822421a725b9f9fbb1f6943e32d4f7ba801f5f1dc5`。[全检查](analysis/CHECKS.zip)、[复现入口](README.md)

已验证从真实内部证据产生新程序、有限准入、精确编辑、实测拒绝和原字恢复。未证明最优编辑、总发现成本优于训练或HeptaTrader收益修复；未直接验证Hepta状态／First-Passage／Reset／Call-Put／Belief／Continuation Q／NDU。固定C比较由主线独立处理，此分支不读C质量。后继E3八组合只对相同候选g/u/d整片做000…111全报告，用于诊断、不求解／训练／投影／挑最好／替换B；另冻源码预算后才可能执行。
