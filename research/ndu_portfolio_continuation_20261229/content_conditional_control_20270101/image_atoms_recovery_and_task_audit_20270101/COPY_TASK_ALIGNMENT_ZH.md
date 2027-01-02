# 重构 copy、合法动作与生成目标的对齐审计

**2027-01-02 后续状态：** 原R5的11件缺失输入已找回，原科学任务已实际完成并完整读回，见[跨仓执行更新](../../R5_EXECUTION_CROSS_REPOSITORY_UPDATE_20270102_E789_ZH.md)。下文的缺件描述是本审计原截点的历史状态；copy目录与未来任务的研究判断不因执行恢复而改变。

本稿只读现有源码、冻结身份与封存结果；新增模型调用、评分、拟合、逆求解和科学执行均为 0。[审计 JSON](COPY_TASK_ALIGNMENT_READBACK.json)保存 16 件源码身份、原结果 pins 与 44 项字段检查。源码核哈希不等于逐行全仓审计。两项后续 A/B 都是待审规格，不修改既有冻结，也不回填 R5 缺失的 11 件原输入。

## 1. 已有事实改变了怎样的结论

静态语音的 source 与 target 是同一段有符号 PCM，图像也是同一张归一化输入的 clone。若服务仅要求重现用户已经给出的数据，identity 在信息上允许且可达到零误差。原训练已记录 target_copy_upper_bound；这不是本轮新增的学习能力。固定 encoder/decoder、解析 readout 或 rank8 候选没有 raw-copy 分支，不能临时将其替换为 copy。

同 capture 路径还已经实际执行 known_image_copy_and_video：图像复制合法已知 frame 3，视频由原模型生成未来 frames 4–7。四请求的 image 原评分均为零，video loss 与输出 SHA 与 NDU/full-parallel 相同，声明资源成本更低。但 copy 是独立参考，未进入十项 selector 目录；R4/R5 继承的任务 manifest 也没有把它变成动态候选。

所以，修好 silence 负结果只能推进固定表示下的重构质量，不能独自证明压缩率、生成新内容或四模态共同语义能力。

## 2. 静态训练与 rank8 的 copy 边界

| e470 冻结中的源码与已读范围 | 事实 |
|---|---|
| training_data.py 52–77、100–129 | 每 split 每模态 64 例；image 为 uint8→FP32/255→FP64，speech 为 int16→FP32/32768→FP64；125–129 行两模态均 source 与 source.clone() target。manifest 明示两模态并非共同语义上下文，heldout 已暴露。 |
| training_models.py 172–190 | 图像整图 MSE；语音有效长度 mask MSE；continuation 分别为 −1/4−image_loss 与 −1/4−speech_loss/2。 |
| training_baselines.py 31–36 | 128 个 −1/4 continuation、per_example_mse=0、0 neural；明确是无 bottleneck 的 identity 上界。这里只算标量，没有执行 copy 输出与 owner 事务。 |
| run_rank8.py 267–286；readout_math.py 126–130 | 候选只有 original、silence、rank8。raw-copy 不在候选表。 |

同一浮点 source 与其 target clone 的有效元素相减恰为零，因此 identity 的零 MSE 不需要未来 target。该论证不保证只能读 latent 的 decoder 也能做到。

原训练 [BASELINES.json](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/82655405824dbd8bd56d55fd86ae0d11ae35d849/research/ndu_portfolio_continuation_20261229/natural_inputs/global_ndu_training_round_v1/actual/results/BASELINES.json) 已保存共同 U = **−0.24524399808614883**、mean=−0.25、variance=0、128 原子；同一常量标量跨 split 复用。原 blob e09d4a18cc587c7fe32f11172693d5da0b10e722，36,854 B，SHA256 fc82b1ecb7f7d22e7d48c6f7cf22ce54ddec7fe29aea493a911729347a78e5b5。

共同目标满足 H(u)=1.02u+0.005 log cosh(u)=μ−0.1(√(1+v)−1)。合法 continuation≤−1/4，风险项非负，且 H′≥1.015>0；两模态零损失的常量 law 因此给出该标量目标的上界。这是代数判断，没有新增根计算。

上界把 image 与 speech 同时置为零损失；e470 只替换 speech head、image 固定，不能把该总值称为此 head 可达。也没有以旧 image atoms 代替 e470 未保存的当前 image atoms。common_value 没有 MAC、owner IO、时延或输出传输费用输入，与收费 portfolio 的数值不可直接横比。


## 3. 已执行的 known-image copy 与真实费用

固定主线 1eae859c89457baaaa51ecaa8a1913b37c08a3ee 的 [selector 实际包](https://github.com/TrillionniumFoundation/hepta-private-ci/tree/1eae859c89457baaaa51ecaa8a1913b37c08a3ee/research/ndu_portfolio_continuation_20261229/natural_inputs/shared_capture_conditional_selector_v1) 定义过去 frames **0–3 共四帧**，未来 frames 4–7。image 输入和评分 target 都是 frame 3 按原灰度权重 [77,150,29]、crop[2:30,2:30] 得到的 28×28 视图。policy_inputs.py 95–114 行校验它与当前 capture 的过去原件一致；TaskPreferenceManifest 明写 image_target=known frame3 reconstruction，image_is_future_prediction=false。未来只在输出提交后的 terminal scorer 揭示。

KnownImageCopyAdapter 验证 CPU FP32、shape(1,28,28)、范围及输入摘要；一次 initialize 从 NEW 到 TERMINAL，返回真实 emission。quote 为 0 MAC、0 neural、0 model event、3,136 输出 B；执行仍做验证、两次 clone（记录 6,272 B）、序列化、owner 事务及留存。fixed_dispatch.py 16–77 行把它安排在生成 slot 1，同时执行原视频前缀。video 的目标 frame 4、5、6、7 分别在生成 slot 1、3、5、7 输出，不可混淆 frame 编号与生成槽。

以下全部读取原封存记录，未重新评分或回收原 Tensor：

| 同一请求的整条路线 | MAC | neural | model events | 逻辑输出 B | used owner operations |
|---|---:|---:|---:|---:|---:|
| known_image_copy_and_video | 2,193,408 | 8 | 448 | 52,288 | 20 |
| original_full_parallel | 2,506,240 | 10 | 476 | 52,288 | 21 |
| 当时 NDU selector | 2,506,240 | 10 | 476 | 52,288 | 24 |

四请求各自的 copy image loss F64 word 都是 0000000000000000；四个 video loss words 及对应输出 entry/SHA 与另两路线逐项一致。复制合法已知目标的零误差既有源码依据，也有原评分记录。它不说明未来视频误差为零。

copy 的 setup=1,100,000 ticks，八阶段费用为 [11050880,3748000,3662720,3616640,3662720,3616640,3662720,3816640]，合计含 setup **37,936,960 ticks**；full-parallel 为 43,445,280 ticks。价格 scale=10^10，各阶段费用与共同 setup 分别进入原逆递推；总 ticks 仅供核账，不能把效用写成终值减总 ticks。host 时间另测，不等于已完整货币化，也不能把 0 neural 的 copy 分支称为零总成本。

| 请求 | 当时 NDU 相对最佳 copy 参考的估计净优势 | 事后净优势 |
|---|---:|---:|
| train / bear | −0.01502496286865018 | −0.01438326021422014 |
| validation / blackswan | −0.01496665346522667 | −0.02608756937179182 |
| test / bmx-trees | −0.01270878539621911 | −0.02038021226291912 |
| test / scooter-black | −0.02486771856836505 | −0.01691282514011336 |

完整 Decimal 原字符串保留在审计 JSON。这是历史固定开发任务的实际负结果，不是新的泛化试验。其在线 full_setup_ndu_value=null，后封存 TERMINAL_AUDIT 另存完整点值；该审计 formal_full_setup_interval_claim=false、true_conditional_value_established=false。不能把历史 native 的这些费用/收益转交给后来 R4/R5 新 backend 作为已执行结论。

portfolio_catalog.py 仍枚举 image absent/present × first 0..4 video，共十项；present 是神经图像路线。TaskPreferenceManifest 的 CATALOG_RULE 与 catalog SHA a943a34a… 固定这十项；R5 response_contract.py 44–45 行只接受 from_frozen_catalog。copy 作为已执行参考的事实不改变这些准入门。


## 4. 独立后续 A：原 known-frame3 任务显式准入 copy

A 保持原过去/目标/评分、八槽期限、四资源轴与价格数值，建立新 task/catalog/binding 身份。最小候选集合为 **15 项**：image_mode∈{omit,neural,known_copy} × video_prefix∈{0,1,2,3,4}。新增五条 copy 路线；原十项、R4/R5 科学原件保留。

### 必须实现的最小差异

1. **目录与任务。** 用显式 image_mode 替换 image 布尔含义，增加五条可序列化计划、每槽 action/progress/费用；更新 TaskPreferenceManifest、目标、source/model generation、动作与资源 digest。旧严格准入应继续拒绝新目录，不能在旧 hash 下添加动作。
2. **真实 image 成员。** 在运行创建时就绑定可审的组合 adapter，allowed_actions 至少覆盖原 initialize/readout/stop 与新 copy_known。持久状态必须包含 mode，拒绝 copy 后再 neural、重复 emission、跨 mode 恢复。copy_known 复用既有 KnownImageCopyAdapter 的输入校验、实际克隆与输出逻辑；不能在付费计划提交后偷偷换 adapter/binding。
3. **调度与预算。** copy 在 slot 1 直接从 NEW 发出一个 image；不执行 slot 0 的神经 image initialize。raw_provider 需显式只对 initialize/copy_known 提供同一已校验过去输入；原“仅 initialize 可读 raw”的条件必须同步修改。动作进度从计划逐槽累计，不能继续用 bool image 推出恒定两次神经动作。copy 完成后不追加 image stop；省掉的一次动作与其 owner 费用须按实际事务记录核对。
4. **law 与合法信息。** 对同一已验证过去 image，copy 分支的 image loss 为确定性 0；原神经 image 继续使用原经验估计，video 四帧保持同 capture 配对。没有读取未来 target 的理由。不能把 copy 的确定性 0 误装成从未来观察得到的校准预测。
5. **planner 与回执。** 旧响应键集只容纳十项，应使用新 schema，覆盖全部十五项或附新的有效支配证明。若沿全目录逐计划八逆根加共同 setup 的旧结构，根数从 81 变为 121；必须在任何执行前重算计量/容量/费用，不能继承原 caps 已通过。若采用归约，只给实际算过的值与工作，不补造十五项数值。
6. **实际资格。** 每种新 mode 至少核输出 manifest、真实 observed_cost、预算、未 ack outbox、已有输出后的新进程恢复、源/输入前后身份。完整原值/receipt 作为恢复依据；公开投影无执行授权。既有 copy 固定参考继续保留，以检测新增规划开销是否抵消选择收益。

### 可用的归约与不可用的推广

对相同 video_prefix，若 copy 与 neural 都在同一任务、同一预算可行：copy 的终端 image loss=0≤原神经非负 loss；已报价的 copy 各槽费用与四轴资源不超过对应 neural 路线。原受限 profile 满足 βM≤1，有限支撑上的风险算子保持坐标单调，H 的逆也单调，因此在**该固定模型与声明价格**下 copy 可弱支配 neural image 路线；严格性还要核实际正费用或严格质量差。应把这组前提做成资格门，不把较大的局部 value 当所有 NDU profile 的通用剪枝法。

这可以删除被支配的 neural-image 分支，但不能无条件删除 omit：输出字节、操作上限或新增硬资源轴可能使 copy 不可行。若把先前只测量的 host 时间/内存复制成本纳入价格，还须重验费用支配。任一候选数值/预算失败而无可靠上界时，保持全局 frontier incomplete。

A 修复的是“合法有利参考不在可选目录”的缺口。它可能更常选择 copy，仍只是把已知内容正确、便宜地交付；不会因此获得新内容生成资格。若所有当前请求都由固定 copy+最大可行 video 前缀支配，固定策略可能比收费选择器更经济，应如实保留该比较。


## 5. 独立后续 B：同 context 的 future-image + future-video

B 不修改 A 的历史结论，另立任务身份；只使用现存已封存 capture/window，不构造新媒体。现在不读取未来目标或运行新评分。

| 合同字段 | 最小可审规格 |
|---|---|
| 输入与截止 | 同一 capture、window_start=0；只给过去 RGB frames 0、1、2、3 和原已知 image view，观测在 frame 3 结束。不能给未来 raw、目标统计或基于本请求未来损失的特征。 |
| image 目标 | 改为 **future frame 4** 的灰度 crop：逐 RGB 像素 g=(77R+150G+29B+128)//256，取 rows/cols 2..29，再按原 uint8→FP32/255 归一化。公式来自原 context_contract.py 53–62 / bank_contract.py 151–160；不能把整段 FUTURE 直接传给“取最后一帧”的旧 helper 而意外选到 frame 7。 |
| video 目标 | 同一 capture 的 RGB frames 4、5、6、7，维持原 32×32×3 与归一化/顺序。image 与 video 的首个目标共享真实 frame 4。 |
| 输出与评分 | image 一个 28×28 FP32 输出；video 各帧 3×32×32 FP32。维持缺失 loss=1、MSE 的原有限检查与 math.fsum 归约；终值 −image_loss/2−Σvideo_loss/8。改变 target 必须改变 score/task/bank/model-to-task 身份，旧 law 不得覆盖。 |
| 揭示 | 所有选定输出、费用、outbox 与选择先提交；随后独立 terminal scorer 才可读 FUTURE。test 不用于分箱、阈值、目录、预算或候选选择。当前 21/7/6 是已暴露开发划分，不能改称新独立测试。 |
| 最小对照和目录 | image_mode={omit,原神经输出,past-image persistence}；video_mode={omit,原神经前缀1..4,past-RGB persistence前缀1..4}，合计 **3×9=27 项**。相同 mode 一旦选定保持整条前缀一致。两个 persistence 都只复制过去 frame 3，属于未来预测基线，不能预置其未来 loss=0。 |
| 新实现边界 | A 的 copy image 可复用合法输入与输出，但评分目标已改变。video persistence 需要新的真实 adapter/quote/状态/输出资格；目前未实现，不能只在 value 表添零成本结果。原神经图像模型仍只是固定重构模型，不能未经训练就称为合格 future-image predictor。 |

### 共享前缀怎样付费

video 长前缀复用真实同一初始化与状态推进：initialize 一次，随后每个 readout/advance 各计一次；不把四个目标当四个独立模型重复付初始化，也不因输出共用历史而免掉推进/读出。copy 路线的验证、克隆、输出、owner/outbox/恢复仍按实际记录。规划器评估多个候选的费用和最终实际生成费用分别记录，全部进入新声明合同。

当前 image 与 video 是两个模型；输入同 context 不等于已经共享 encoder 计算，不能凭共同来源扣掉两次实际 forward。若未来增加“从实际 video frame 4 输出派生 image”的路线，必须单列父输出引用、确定转换、输出费用、已有前缀恢复和去重键，只有一次真实上游调用可付一次。这条派生路线不在上述 27 项最小集合，本稿也未实施。

### 新 law、训练与通过条件

原 CellLaw 把 image 处理为给定 cell 的固定 image_point，这种简化不能直接当作未来 image 的全条件 law。新 bank 需按同一 train capture 保留每条新路线的 image-future4 与四个 video future losses、合法暴露时间、输入/输出/费用身份；同 atom 的配对不能打散，也不能把两个模态边际独立重混。只使用当前过去特征仍只是冻结有限经验模型，不获得校准未来或信息充分性的资格。

新阶段先完成合法输入、真实输出、费用与恢复资格，再报告：相对 persistence 的每输出 loss、同预算净 NDU、所有候选的保留/拒绝与选择开销。只有数值区间严格分离才声称所声明模型内的唯一最优；统计不确定、未分离或候选失败都应保留。没有 beat persistence 就保留负结果，不放宽阈值或用 test 反选任务。

若随后训练 future-image/head，训练目标必须改为 train 的 future frame 4，并冻结 train-only 拟合与 development-validation 采用门；test 仍只最终读出。那是独立新实验，不能与旧重构六步、三步、rank8 的结果作单因素因果对照。本审计原截点的R5当时仍缺11件精确原输入；本草案没有合成这些字节。后续已沿原字节完成恢复与实际执行，见页首更新。


## 6. 两种验收不能互相冒充

**学习压缩/重构能力。** 应固定 decoder 能看到的 latent、其实际字节/精度、可用 metadata、双方是否已持有模型权重，以及是否允许 raw cache/skip；核对输出质量、传输/存储与编解码成本。架构维度变窄不自动证明总 bit rate 更低。在这种合同中，raw identity 可以是无瓶颈上界，但不一定是同码率可行候选。当前原件没有替这些额外合同完成资格。

**条件生成新内容。** B 把两个目标都移到输入截止之后，使复制过去成为可被证伪的预测基线。它能区分“交付已知数据”和“根据过去预测未见数据”，仍只覆盖固定像素预测任务。它不等于用户文本指令遵循、自然语音生成、跨模态语义一致性、任意视频生成或开放环境最优控制。要向原全模态目标推进，还须单独冻结同一语义任务的输入、各模态目标/效用、合法采样/反馈和端到端生成状态；当前独立图像/语音的均匀任务混合没有提供这些证据。

已有 owner、事务/恢复、区间/JVP 与有限策略集合可以作为执行和数值部件复用；它们不提供缺失的任务语义、预测器校准或模型质量。A 是目录纠正，B 是最小新的生成任务合同；两者都不能把未完成项直接标成已闭合。

## 7. 原件与本次读取范围

- 静态源码绑定 e4701ca599253db26b34f7dfadaaaed05634aeb8258cb6d68dc0c2c09c4f95b4；旧 BASELINES 固定 82655405824dbd8bd56d55fd86ae0d11ae35d849。
- 真实 copy 参考绑定 selector 在 1eae859c89457baaaa51ecaa8a1913b37c08a3ee 的已发表原件。TERMINAL_AUDIT blob 40021ae1a04382b19f4de3a0ceae8c32e8642031，207,135 B / SHA256 3470eb2bcace1656e6a41865801fb213c88f91f7704bc2dd4fae219df06bf46a；各请求 RESULT pins 见 JSON。
- R5 任务/response 约束核对 d21d06dd8e0566665b39b7b80226b746db402a0b6934236b199a42dd4c6830b8 的对应源，旧科学未改。本次只核相关接口和保存记录，未把 historical private paths、媒体、权重或 bank rows 复制到公开附件。
- 原文记录中的 output SHA 由原执行/收集代码生成，本轮仅对已保存 manifest/评分字段做一致性检查；没有重新读取私有 outputs.bin。实际 point 值、旧 root 残差和历史功能资格没有升级为完整统计或浮点区间证书。
