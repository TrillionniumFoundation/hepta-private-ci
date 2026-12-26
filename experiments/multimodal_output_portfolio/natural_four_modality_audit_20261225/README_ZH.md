# E64 自然四模态原件恢复与现有训练链审计

日期：2026-12-25。研究依据固定为 `bfffb444e74313430427877dc5c433e64942b266`，不把该分支中的工作自动当作 main 已完成的生产装配。

**完整自然输入 bank 已重新取得，现有可用检查点和实际训练负结果也已定位。本轮没有重新训练、生成媒体、运行 encoder 或把旧评价集改称新的 holdout。** 这次解除的是原件访问和接口定位阻塞；下一轮应从已完成的真实四模态链继续，而不是重复 source-only pilot。

本目录只发布元数据和接口说明。原媒体、目标、向量、逐 context 记录、参数原词、主机路径及原始工具返回保留在私有任务目录。公开机器可读记录见 [METADATA_RECEIPT.json](METADATA_RECEIPT.json)。

## 1. 本轮实际重新取得了什么

| 对象 | 当前核对的字节数 | SHA256 | 本轮覆盖 |
|---|---:|---|---|
| E64 transport ZIP | 2,803,293 | `173987dba2cc71f5bde849dc07b06d7b3b6d14143f4cb4737c02d4672d6d63e5` | 固定文件版本的 43 个分块、分块 SHA、整包 SHA、295 个成员 CRC 与 SHA |
| bank manifest | 61,803 | `c7fab5b1b86aef45aa2cadd047f01e097899abeaa6365f806007fc6fb88898fc` | 原件完整读取；与已冻结 bank 身份一致 |
| 原 E64 result | 51,949 | `bc52939f7ee6257b274f58c6ac0300210ba2883e06c85ce6b6a440b7c610b7c3` | 294 项完成文件清单逐件对照；加 result 自身共 295 件、2,766,359 B |
| 已选 head8 检查点 | 3,308,588 | `90fab334794c9dbfae2b1eaf8d64fd97497cd14ca6c615a53686ac18d24b6654` | 当前远端整文件 SHA 与本地完整恢复 SHA 一致；未解释参数数值 |
| 已冻结 stateful 训练输入 ZIP | 580,684 | `6689b628aed6014f15ddccbf28e14f233549e1dda772d32f721fb1db87f7046d` | 完整恢复，37 成员 CRC 与 manifest SHA 全部通过；没有解码目标 |
| 一次 stateful joint update 原 ZIP | 98,448,793 | `7e9ee6d7fd5e7685f734a74f4e168ce661cf56df28a85f964974d991cc6eed14` | 当前远端完整文件 SHA 与公开原身份一致；本轮未下载或重新逐成员审计该大包 |
| 缓存 encoder 权重 | 1,488,915,288 | `197a32965d4b1105faf060417baa899e193fb73cd401f42ec9295234d5553d79` | 当前完整文件 SHA；未加载模型 |
| 缓存 encoder config | 4,455 | `b8f1e9931b57fbc054acdb445c41765d55b0074c58d145fa82839941ad1b5bb3` | 当前完整读取及 SHA |

本次恢复的是后续 transport ZIP。原 E64 发布记录中的 ZIP 是 **1,747,280 B、SHA `bf8aec643d9de8058c22e4c51fc26481d1ee0b33ffd6eb31c756e5aa2797b3fd`**；不能把两个容器当作同一个文件。本轮以原 result 清单校验 transport 中完整原件，从而恢复相同逻辑 bank。原 E64 身份及已完成 64 次 encoder forward 的证据见 [固定 E64 执行与审计](https://github.com/TrillionniumFoundation/hepta-private-ci/tree/bfffb444e74313430427877dc5c433e64942b266/research/ndu_natural_p16_20261223/e64_verification)。

缓存模型为原 API 指定的 `google/embeddinggemma-2`，revision `f9972ac22e696a105c482202646979e33e4b5a1e`，实际 config 架构字段为 `EmbeddingGemma2Model`。本轮只重新核对权重与 config，不声称原 15 项依赖资产、整个 Python 环境都已恢复。原 launcher 指定的 Python 可执行文件目前不存在；一次只读目录查询尝试因此 exit 127，随后用系统 Python 完成目录元数据查询。没有把环境缺失或查询进程误写成模型执行失败。

## 2. 已经运行的研究与仍是源码快照的部分

在一处历史目录找到的 `natural-phase-pilot` 快照明确记录了 source-only、尚无环境 manifest、没有执行科学代码。它不代表后续研究没有运行。后续私有训练运输、真实 Colab 科学结果和独立审计已存在；应以对应执行记录判断状态，不能只读旧模块开头的 SOURCE-ONLY 文本。

| 已有阶段 | 固定范围和实际结论 | 下一轮必须保留的限制 |
|---|---|---|
| E64 | 16 个自然 context，四种输入，64 次冻结 encoder forward；每种输入产出 768 个 unit F32 词 | 没有训练大 encoder；bank 可用不等于自然生成质量已成立 |
| 正式 plain / phase_fixed / phase_trainable 三臂 | 三组各四次候选更新；最终 trainable 相对 fixed 的有限评价 CE 差约 `+9.48e-8`，两组都低于 plain | 三组文本仍全部为空；fixed/trainable 初始参数相同但初始实际生成律不同，原因果控制项失败 |
| 32 步文本 head、两步 joint 提案 | head8 与 head32 都恢复非空有效文本；按预定 first-pass 规则选 head8，随后两个 joint 候选均拒绝 | 只在原八个训练 context 上评价；不能事后改选 head32 或抹掉被拒绝候选 |
| 持续状态的一次联合更新 | 18 块、825,228 个梯度坐标的两条保存路径逐词一致；更新算术独立重建一致 | proxy 目标增加，但实际四模态 codec 条件 CE 均值下降 `0.005197287441529974`；after 不能作为优于 before 的模型交付 |
| 保存 law / payload 的四格诊断 | 原 M16、连续同下限、M256 三档全部保留；M16 概率项贡献为正、payload/反馈项为负 | 提高概率分辨率或换精确 sampler，不能单独修复本次内容退化；不是参数因果识别 |

上述结果的完整来源分别为 [正式三臂](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/bfffb444e74313430427877dc5c433e64942b266/research/ndu_natural_phase_20261223/FORMAL_THREE_ARM_RESULTS_ZH.md)、[文本 head 与 joint 提案](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/bfffb444e74313430427877dc5c433e64942b266/research/ndu_natural_proposal_20261223/CAPABILITY_TRAIN_RESULTS_ZH.md)、[一次持续状态联合更新](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/bfffb444e74313430427877dc5c433e64942b266/research/ndu_stateful_saved_audit_20261223/results/RESULTS_ZH.md) 和 [保存法则重加权诊断](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/bfffb444e74313430427877dc5c433e64942b266/research/ndu_stateful_law_reweight_20261223/results/RESULTS_ZH.md)。本轮阅读这些固定结果，没有重算科学指标。

历史 stateful reader 的 `RESULT.json` 是待终态记录，顶层 `passed=false`。本轮完整读取的 `TERMINAL.json` 绑定该 RESULT，明确 `passed=true`；对应原 durable job 当前返回 succeeded、exit 0、stdout 完整。两个文件必须联合解释，不能把 RESULT 改写成另一个版本。该通过只针对原件和算术审计，不表示实际输出增益通过。

### 当前可复用检查点的角色

head8 是上述文本恢复阶段实际选择的 anchor，原完整布局 827,147 个 F32 参数。当前 head8 原文件与布局仍可定位。后续 stateful before 把其基础参数逐词拷贝、将原 24 个 phase 参数精确升为 F64，再加入零公开驱动与投影；因此 stateful before 不是原 head8 文件的同类型别名。

已有独立保存数组审计给出的 stateful before 全部 22 块混合参数原词共 3,309,076 B、SHA `adf4fb14a59682863da9f2c594b85972fbc59e0ebea61eca83fbfa66b5325afe`；唯一 after 同大小、SHA `ed9b624ffd493f2ce4f984c2a86701c89dfb3af5734cdbb221a697960b7a7150`。本轮重新取得该参数审计并核对其来源大包完整 SHA，没有重新解析这些参数词或重新运行其导数。最新生成的 after 与可接受的 anchor 必须区分。

## 3. 可调用的输入、输出和训练接口

这些是固定旧研究源码已经提供的接口，不是本轮新建的模型，也不是 native HCSNQ001 的别名。

| 层 | 实际接口 | 输入及返回合同 |
|---|---|---|
| bank 读取 | 旧 `bank_input.Bank(root).load(split)` | 先按 `train` / `eval` 筛选，再读取选中媒体、目标、向量；每例 F32 `[4,768]` embedding、F32 `[4]` mask、四份 decoded targets；逐件 SHA 校验 |
| 已选训练输入读取 | [`input_model.load(input_paths)`](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/bfffb444e74313430427877dc5c433e64942b266/research/ndu_stateful_joint_cloud_20261223/input_model.py) | 精确接受 `head8.f32le` 和原训练 ZIP；返回 `Prepared`，含 F32 `[8,4,768]` embeddings、`[8,4]` masks、分离的 target bytes、完整参数原块和 origins |
| anchor 构造 | 同文件 `before_model(prepared, engine)` | 拷贝所有 base 参数、精确提升 24 个 phase 参数、调用 `zero_drive_initialization`；返回 model、body、projection；不调用初始化 RNG |
| 持续初态 | [`StatefulPhaseMedia.begin(embedding, mask, body)`](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/bfffb444e74313430427877dc5c433e64942b266/research/ndu_stateful_phase_media_20261223/stateful_phase_media.py) | 四模态各 `768→4` 的可训练 stem 拼成 16 维，再形成 `CENTER + SCALE*h` 的 F64 `[1,2,4,2]` 物理态，执行原四个宏步 |
| actor 与 head | 同文件 `policy(state)`、`policy_logits(state)`、`head(state, mode, innovation)` | actor 只读当前状态、公开 mask 和剩余次数；head 只读当前状态、模态和内部创新；target、context 编号不作为控制输入 |
| 实际观测延续 | 同文件 `observe(..., kind="serialized_feedback", payload=...)` | 读取实际载荷派生的 16 维反馈，44 维公开投影产生 held input；只在确有下一决策时推进完整 F64 carry，不重新编码或重置物理态 |
| 可微生成图 | [`generate_two_step`](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/bfffb444e74313430427877dc5c433e64942b266/research/ndu_stateful_phase_media_20261223/stateful_recursive.py) | 先生成完整无目标 raw head/state tree；使用声明的 continuous-floor law 和可微反馈；后续评分回调独立 |
| 实际生成图 | [`generate_actual_two_step`](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/bfffb444e74313430427877dc5c433e64942b266/research/ndu_stateful_actual_20261223/stateful_actual.py) | no-grad、无目标、无评分、无 RNG；完整枚举四动作各两个创新及 STOP，9 决策节点、76 payload、73 叶、81 边；每树质量总和精确为 1 |
| 参数与 VJP | `named_optimizer_tensors`；[`run_joint_update`](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/bfffb444e74313430427877dc5c433e64942b266/research/ndu_stateful_joint_update_20261223/joint_update.py) | 12 个 active base 块、4 个 body 块、2 个 projection 块；825,228 个坐标，Torch reverse-mode；四个旧 flow 块保留但不用、不更新 |

模态顺序明确是 **text、image、audio、video**，不是 MP1 的另一种枚举顺序。每例原 embedding 文件为 `4×768×4=12,288` B，四行分别绑定输入载荷 SHA 和 unit F32 SHA；不能交换音频与图像后仍使用旧身份。encoder 输出已冻结，现有梯度到小 stem、body、policy、heads 和投影，不到原大 encoder。

`input_model.load` 的严格旧 bundle/hash/context 合同用于重放历史一次实验。新 cohort 或新模型版本需要新增有来源绑定的接口与协议，不能删去旧检查来冒充相同实验。完整 bank 的旧两侧均已被以往研究使用；以后只能把它们称为 development 数据。manifest 的 `train` / `eval` 字段仍原样保存，不会因新协议而获得新的独立性。

## 4. 实际四种产物和训练 proxy 的差别

原 head 共有四类输出：文本 F32 `[64,257]`（256 个 byte 类别及 EOS），图像 3,072 个值（32×32 RGB），音频 16,000 个值（16 kHz、单声道、一秒），视频 12,288 个值（四帧 32×32 RGB）。图像、音频、视频 head 使用 tanh 约束输出范围。实际文本走逐位置 argmax、EOS 截断及 UTF-8 有效性检查；它不是自回归语言 decoder。图像输出 PNG、音频输出 PCM16 WAV、视频输出固定无压缩 AVI。旧任务以真实序列化及解码后的 byte edit / 像素或 PCM 重构指标评分，不能把高重构分数直接解释成通用语义能力。

实际法则从 F32 actor 概率的精确有理表示取得五个正整数计数，总数为 16；每种 refinement 的两个创新各占条件质量的一半。模型通过实际 payload 的公开反馈延续状态。与此对应，旧可微训练使用连续同下限法则、soft feedback 和 raw head 评分。两者在概率、离散文本、量化媒体以及反馈状态上有不同计算路径。

最新 joint proxy 的 [`TargetPanel`](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/bfffb444e74313430427877dc5c433e64942b266/research/ndu_stateful_joint_update_20261223/joint_quality.py) 对全部八个训练目标评分：文本取有效字节加 EOS 的平均 cross entropy；数值模态取归一化 raw head MSE；按固定训练集零输出损失缩放，计算 `q=exp(-scaled_loss)`，再形成 `1/4 + 3*q_correct/4 - mean(q_wrong)/4`。这些目标只进入离线损失，未进入生成器的状态或动作输入。

该 proxy 与实际 codec 质量不等价。既有一次更新已给出明确反例：proxy 增加 `0.0009487407998633457`，而实际条件 CE 均值减少 `0.005197287441529974`。后来的固定输出重加权中，M16 条件 CE 的概率贡献为 `+0.007037711293790`，payload/反馈贡献为 `-0.012234998735320`。下一步若只改变整数概率精度而不处理生成内容和反馈退化，不能声称已解决这项训练阻塞。以上是保存结果上的诊断，不是对所有训练步骤的定理。

## 5. Utility、费用和梯度的准确范围

实际终端质量是逐叶组合的

\[
G=\tfrac18\sum_{m=1}^{4}q_m+\tfrac12\min_m q_m,
\qquad R=G-\mathrm{fee}.
\]

旧 stateful 一次更新用 `c=(0,0)`、`gamma=(1,1)`、`kappa=(1,1)`、`continuation_beta=1` 的递归熵效用特例。训练目标是八个**条件 CE 的平均**；均匀合并 cohort 后的 pooled CE 另报。二者不能混为一个全局 root CE。未来若采用用户所要求的全局 law NDU，必须明确 root 的 context 分布及聚合顺序，在新的冻结协议中实现对应目标。

stateful 费用是外置研究价格：initial `1/8`，真正的首个 live continuation `1/32`，四模态 emission 分别为 `(1/64,1/32,1/32,1/16)`，提前 STOP 为 `1/256`；最后一次 refinement 后没有未使用的 physical step 或额外 STOP 费。质量回调不含这些费用，评分时只扣一次。它不等于正式三臂的旧深度费用、不等于本轮 QVI 的整数计算预算，也不等于 MP1 Q24 tariff；没有实测硬件成本或同设备速度对照。

原共同生成图的两条 VJP 路径逐坐标相同，是一次保存图上的一致性证据。它既不是实际 argmax/codec/count16 目标的普遍可微性证明，也不是不使用 BP。before 的零公开投影令 held input 为零，四个 `phase.U_0` 坐标的保存梯度为零；这一事实完整保留。当前 body 只有 28 个外部仿射坐标，不能因为总 active 参数约 82 万便称整个 Hepta 物理模型的全部参数都已优化。

## 6. 与本轮 native QVI 工作衔接时的边界

旧自然模型使用 16 个 F64 膜/适应坐标的 carry profile。当前 HCSNQ001 是 8 cells 的 active/age/escape 质量律与边界，共 400 个存储坐标、8 条质量约束。二者并非相同状态空间、相同推进算子或相同已训练参数布局。

可直接复用的是已有自然输入 bank 的身份、显式模态顺序、真实 codec 与评分合同，以及已选 head8 作为旧 profile 的独立比较基线。把旧 head 接到 QVI 当前边界或全状态读出，必须新增明确的读出映射、参数布局和 VJP；不能把 16 维旧 head 输入直接解释成 8 维 boundary，或把 tanh stem 本身叫作 Hepta body。新推理封装还需独立绑定 tokenizer/codec profile、产物分布、预算及模型身份。

最有价值的后续实作是：在另行冻结的 profile 中保留当前完整 anchor 和实际生成路径，用所有四种序列化产物作评价；让训练候选按预先固定的实际 utility 与模态约束选择，保留全部拒绝项；把可微 proxy 改进与真实 codec 改进分开报告。若用完整 QVI 状态替换旧 carry，应同时报告旧 profile anchor、固定 QVI 和可训练 QVI 的定义，而不宣称历史 checkpoint 可无损跨 profile 迁移。

新的自然泛化结论需要新的、尚未用于设计或选择的数据及冻结规则。当前恢复的 16 个 context 可以用于接口开发、完整可复核的有限实验和历史负结果回归；它们不能提供新的独立确认。

## 7. 本轮检查没有覆盖的内容

本轮没有重新运行原 encoder、神经前向、梯度、训练、目标解码、实际生成、原数值独审或新的确认集。大 stateful ZIP 只重核整包 SHA，22 块参数的统计与结论继承已绑定的独立审计。当前 encoder 的两个文件可读并不表示原解释器和依赖包已重建。现有 private600 包是已完成运输与输入准备的证据，不能当作一个尚待重复执行的科学 pilot。

下一轮运行前所需的私有文件路径、完整原始工具返回及可重放输入已单独交接给执行 owner；本目录不包含这些私有内容，也不改变任何历史结果、主线权限或云任务状态。
