# Razr 主线增量接入说明：Q61、NDU 训练与手机采用边界

状态：固定提交的源码与原执行记录核对，外加下述有限线性读出证明；没有新模型调用、训练、手机动作或性能测量。

主线基准为 7e675161a3c9c8c3b7985389c7c63d41de622323 及其父提交 00b776c041b6861273df65d41462869a76b9d17e。手机接线证据固定到 de25523664161462d41971cd7e50f2e11e677dc8；B1 原始数据接线固定到 864fd4b4c658c6ce0fb780b93856d83a01509894。本文是增量接入规范，不把上游研究结果提升为 Razr 已有能力。

## 1. 两个主线提交实际增加了什么

| 增量 | 已有证据 | 对 Razr 的可用部分与边界 |
|---|---|---|
| Temporal V2 Q61 回复接纳 | Rust 1.100.0 实际编译执行，回读既有账本：接纳原 4089 个成功回复，保留原 19 个拒绝；新 HIA 调用、模型调用、独立前缀均为 0 | 可复用严格数值域、完整请求 echo、checked i128 残差与拒绝语义；64-byte 请求 / 112-byte 回复不包含手机 owner、scope、权重版本或权限 |
| Cell 成本 phase | 查明 fresh decision、commit validation、cold recovery、candidate replay 的实际调用边界；提出有版本的 attempt 记录 | 是待实现接口设计。原 CellExecutionCostV1 七字段不能承载所有新开销，不能在原 V1 record 尾部静默追加字段 |
| 选择平台区 | 同一有限策略、目标、价格与时钟下，被基线严格支配的模型可在一个邻域内保持最优组合值不变 | 权重能力训练需要自身候选目标与研究预算；不能要求每个小编辑都先提高当前服务选择器的最终最优值 |
| 生成结果反馈 | 给出合法观察、信息时钟、后验、费用和原子提交条件；原真实目录仍有统一最优策略 | 增加反馈不自动带来正收益。合成正例不是 Razr 数据，也不是原真实目录的收益 |

Q61 的实际通过证据是 R1 的 Rust 1.100.0。COST_PHASE_CONTRACT_DRAFT 末段仍提到固定 Rust 1.96，但同提交的 R2 状态明确 result_status=not_observed、fixed_rust_196_qualification_claimed=false；该末段不能当作 Rust 1.96 已通过的证据。[S1–S4]

## 2. 手机两套 ABI 必须分别接入

| 项目 | 当前 GPU renewal 路径 | HTP leased316 phone readout |
|---|---|---|
| 模型包 | HCSNRZR1：64-byte header + 4092 个 FP32，共 16432 B | 独立 phone head：1988 个 FP32，共 7952 B，无头部；不是整个 stem |
| 输入与状态 | 32 个中性特征；64 个状态值；读出键为实际存储 latent32 加常数 1 | 32 个中性输入；316 个 F64 recurrent state 值；读出键为 71 维 |
| 可编辑头 | 28×33，含 bias | 28×71；slot10 / Java weightIndex20 |
| 原身份 | cf801d92029d8d346abf6cd53b22356f80ce48cff913738292f02db0a2a1aced | 936d8e414eb284d1b53c3e85ef5f18238e7de266ce8da7f852c05f07970d0929 |
| 现有编辑入口 | core/checked_head_edit.py 包装原 protected_head_edit | phone_readout_editor 的 masked / checked edit |
| 部署限制 | HOST CPU proposal 不等于 GPU 数值资格或服务采用 | 实际 native 逐 bit 核 compiled flat weights，Java 固定 stem/head 身份；改 head 需新 C/header、JNI 与身份绑定，不能只替换 asset |

HTP 的 71 维中，0–63 为 hidden，64–67 为四路 memory，68 为 receipt fact，69 为 unknown flag，70 为常数 1。编辑保留原 receipt/unknown 列约束及未授权行。316 是状态数量，不是权重数量；GPU 的 4092 是整个小模型系数数量，不是 HTP 参数量。

两套编辑器都要求实际 FP32 存储后重新核对增量、保护和留出门。已发布 HOST 合成测试不构成真实任务训练；business_adoption_allowed 仍为 false。Q61 temporal state 又是第三个数值契约，不能直接当作这两套手机状态或权重格式。[S5–S7]

## 3. B1 可用监督只有四个坐标

原 027 NPU Notes B1 是一个独立 task episode。12 个候选有 336 个 head 坐标，只有以下四个坐标具备原 dispatch、独立效果读回和同一 owner commit 的完整关联：CREATE→21、TITLE→22、BODY→22、REOPEN→21。其他 332 个坐标保留 null / mask=false。BODY 不属于 head23；未执行的 OBSERVE、未 dispatch/commit 的 FINISH 不能变成正例或零目标。工具 Back 有效果读回，但没有对应模型候选与数值提交，也不能强行补成一个 head 标签。

这四个 1.0 是原动作效果的支持标签，不是已校准的成功概率或 NDU 效用；标签映射与训练目标需在拟合前固定。

该原任务有 5 次效果读回、4 次 owner commit、16 次模型 forward、176 次 dense 和 195 个 JNI receipt；这些是同一任务的不同事件，不是相同数量的独立样本。已有 336/336 个输出位模式匹配，只证明该批固定 features71 的 HOST FP32 readout 接线，不证明全 recurrent 重放、泛化或 QNN 全输入域误差界。原执行为自定义 HTP scalar FP32 路径，没有 HMX 执行证明。[S6]

下一份可执行编辑请求仍缺：独立 episode 的已核验留出标签、明确 protection 和实际 stored-F32 update budget。不能把同一 B1 的不同轮次分作独立 train/heldout。ID 不重叠仅是结构检查，还需原件证明独立采集。零前向启动失败不提供读出训练样本；仅当预声明结果判据真的证明某次动作失败时才可给负标签，否则保留 unknown。

## 4. 完整前缀重放与反馈顺序

Temporal V2 改 τ 会改变 config digest，必须从 sequence=1 重放原完整前缀，不能继承旧 τ 的末尾 checkpoint。[S1]

对应手机候选应固定模型、特征 ABI、输入与效果来源、原初始状态、全部状态提交以及数值后端身份。改变 recurrent、encoder、配置或影响状态演化的参数时，从其原初始边界完整重放，保存每步状态和输出；不能只在最后一帧换权重。仅改线性 head 时，可先用已冻结 latent 做有限读出检查，但这不能冒充候选的闭环轨迹：一旦候选选择了不同动作，原任务后续观察是旧动作的真实结果，不能直接当作新动作产生的结果。

手机效果反馈应沿原 authority 链进入：动作实际派发 → 独立效果读回 → 原 owner 对同一 candidate/attempt 的提交 → 之后才可供下一次决策使用。未来任务终端和留出结果只用于离线评价，不回流进当前动作选择。加入新观察时应登记其读取、评分、等待、保留与提交成本，以及真实可重新决策的时刻；不能免费插入一个信息节点或事后移动评分阈值。

若定义有限反馈 bins，应在采集前冻结 train-only law、自排除、空支持拒绝/已授权 fallback 和原奖励合同。改变观察后不能把新时钟的值变化全部归为策略提升。原 image 研究“统一最优动作下适应性差距为零”的结论只适用于其固定目录；不能直接推出 Razr 的所有观察都无用，也不能借其合成正例宣称手机反馈已有效。[S3,S4]

## 5. 固定特征线性 head 的动作保持充分条件

下面是本文给出的有限点充分条件，不表示已经完成 QNN 误差验证。

对固定样本 i，令 φ_i 为同一实际存储的特征键，GPU 维度为 33，HTP 为 71，均包括原常数列。冻结实际比较的同一动作集合 A_i 和原合法性规则。令 g_i,a 为父版本实际使用的分数，a_i 为唯一 argmax，且

\[
m_i=g_{i,a_i}-\max_{a\ne a_i}g_{i,a}>0,\qquad
r=\max_{a\in A_i}\|\Delta w_a\|_2.
\]

Δw 必须从候选与父版本的最终存储权重解包后计算。设已单独验证的 ε_i 满足，对该点所有比较头都有

\[
\left|(g'_{i,a}-g_{i,a})-\Delta w_a^\top\phi_i\right|\leq\epsilon_i .
\]

则任一竞争头 a 都满足

\[
g'_{i,a_i}-g'_{i,a}
\ge m_i-2\bigl(\|\phi_i\|_2r+\epsilon_i\bigr).
\]

证明只用 Cauchy–Schwarz 与两个头的误差三角不等式。因此

\[
\boxed{\quad m_i>2\bigl(\|\phi_i\|_2\max_a\|\Delta w_a\|_2+\epsilon_i\bigr)\quad}
\]

足以保持该点的原唯一 argmax。若只有“父执行”和“候选执行”分别相对实数线性式的误差界，ε_i 至少要覆盖两者之和，不能只计一侧。整个存储增量的 Frobenius/L2 预算可作为 r 的上界，但不能使用尚未序列化的 FP64 提议范数。

使用限制：

- 按每个实际 φ_i 计算范数；这里不假设全部未来输入的全局界。
- ε_i 必须说明设备、dtype、归约/FMA、后端、编译件及适用点。CPU 参考误差或若干已测样本不能自动成为 QNN 全局保证；未验证时不应用该结论。
- 原和候选特征若不同，上式前提不成立；应完整重放或另证特征扰动项。
- tie、动作集合变化、owner/permission 变化均不在证明内。argmax 保持也不证明最低分、abstain 阈值、执行合法性、效果或任务完成。
- 有限保护点的动作保持用于回归保留；它不能证明模型在新任务上有能力提升。

上游对量化终端另给出 |Q_q(x)-Q_q(y)|≤q ceil(δ/q)≤δ+q（δ=0 时为零），而不是全局光滑 Lipschitz 声明。其 q=1e−10 属于原 NDU 实验，不能未经新契约搬到 Razr head 或任务评分中。设备浮点、状态序列化及求解残差仍需分别计入。[S3,S5,S7]

## 6. 研究预算、服务采用和任务完成分别建模

**能力训练。** 用已授权研究预算生成候选，冻结监督坐标、保护集、独立验证、数据权限与更新限额。可记录拟合/排序改进，即使当前服务最优值暂时仍由基线取得；不能因此谎报任务完成或直接部署。

**服务采用。** 候选固定后，才按原任务、独立未来 episode、完整费用、设备数值与状态事务、scope/期限、cleanup 和回滚门验收。未通过的候选保持研究状态。下单任务需相应订单结果；查票需匹配参数的实际结果；备忘录需内容与持久化/重开证据。stop/noop/安全拒绝可以是合法退出，除非原任务本身就是停止，否则不能充当完成率或正反馈。

**跨期研究。** 若由一个全局 NDU 决定研究投入，状态需包含模型版本、候选表现信念、剩余服务任务和研究预算；动作需覆盖研究费用、随机耗时、成功/失败/Unknown、信息到达、posterior、验收及回滚。将“研究”和“不研究、保留父模型”放在同一预声明问题中比较，不能把研究设为免费或事后调价使候选胜出。[S3,S4]

手机成本接入至少区分：

| phase | 保留的实际发生量 |
|---|---|
| FreshDecision | 编码、实际本地 forward、回复核验；普通失败仍计已发生部分 |
| CommitValidation | 当前协议真正执行的再次校验；不得删掉 compare-before-persist 降低账面成本 |
| RecoveryReplay / Lookup | 恢复的新读取/校验成本；无实际调用的 lookup 不制造调用数，不重收历史模型费用 |
| CandidateReplay / Fit | 父版本和全部候选、完整前缀、拒绝候选、拟合与留出验证 |
| Build / Qualify / Adopt | 编译、数值与业务资格、采用/回滚的实际开销 |

上述 phase 名称用于接入设计，未宣称手机已有完整 durable 计量。由原 owner 持久保留 intent/预算预留，再记录 Measured 或 Unknown；崩溃和失联不能用零或重试时间填掉旧 Unknown。选择 KEEP 不退回已发生研究成本。wall、CPU、内存/字节、能耗与效用 cost_q32 分开；未实测项目保持未知，单位换算与价格需固定 accounting profile。102 rounds、176 dense、ABI 字节数和微基准时间都不能自行变成 NDU 账单或实际端到端加速结论。[S1,S2]

## 7. HIA 与下一步接线

已发布 r2 在 HOST 用正式 Hepta d5d9b688 编译/验证/执行三个 Core 程序，并把真实返回值送入未改的 actual032 typed consumer：0→5 分钟/20 轮，1→10 分钟/40 轮；相同返回值保留相同 intent。22 项 ABI 检查通过，13 项为预期拒绝。它只验证“正式算术结果选择已授权初始预算”的因果链，手机 App 尚未执行 HIA，也未调用 start handoff；测试中的合成安装 SHA 不是手机授权身份。[S8]

r3 另有一个 Java 运行时源码检查点：历史工具响应已观察到 19 次 Java / 原 Core 逐例正向调用对照和 10 项预期拒绝；请求索引字符串 fixture 另观察到 3 次正向调用、4 项预期拒绝。它不是完整产品资格，product_consumer_executed=false；actual032 adapter 编译、MainActivity 调用点修改、实际 Android / 手机执行也均为 false。原件归档未完成，环境重置后两份原 RESULT、逐命令输出以及生成器/探针等原件已丢失；现存 OBSERVED-STATE 是新写的观察摘要，不是原 RESULT。已另立 r4 重建完整可复跑流程，不能据此把 r3 原件补造为已保存，本文也不预告 r4 已通过。[S9]

最小继续顺序为：

1. 先独立闭合原手机资源与 cleanup，完成 033 基础修复的真实封包与手机资格；旧失败不改写。新研究不替代这一门。
2. 分 GPU33 / HTP71 ABI 采集独立真实 episode，保留原键、状态前缀、dispatch/effect/commit 与 Unknown mask；新增明确保护、留出和更新预算后再提出候选。
3. 对最终存储候选做有限保留与排序检查、完整前缀及设备数值资格；HTP 新 head 通过新 native 身份及新 graphs 接入。只有新的后台业务任务与独立清理证据能证明服务采用。
4. HIA App 接入独立推进：在 App 执行已验证标量子集并与原解释器对照，接原 UI 授权上限、原 selected installation、permission start/attempt 和 GeneralAppSession.start；不续期活动 lease。随后另做真实后台任务验证。
5. 完整费用观察、版本化 journal 与候选收益分别验收；任何一项未通过都不提升为通用 foundation、全部 App 或 RSI 已闭合。

本说明只新增规范和有限证明，没有改变权重、模型调用数、原数据、App 接线或部署资格。

## 固定来源

- [S1：Q61 接纳与成本缺口](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/7e675161a3c9c8c3b7985389c7c63d41de622323/research/cell_system_review_20261231/temporal_v2_hia_admission_r1/HIA_Q61_ADMISSION_AND_COST_GAP_ZH.md)，并核 [R1 实际执行](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/7e675161a3c9c8c3b7985389c7c63d41de622323/research/cell_system_review_20261231/temporal_v2_hia_admission_r1/EXECUTION_R1.json) 与 [R2 未观测状态](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/7e675161a3c9c8c3b7985389c7c63d41de622323/research/cell_system_review_20261231/temporal_v2_hia_admission_r1/R2_OBSERVATION_STATUS_AT_PUBLICATION.json)。
- [S2：成本 phase 契约草案](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/7e675161a3c9c8c3b7985389c7c63d41de622323/research/cell_system_review_20261231/temporal_v2_hia_admission_r1/COST_PHASE_CONTRACT_DRAFT.md)。
- [S3：选择器平台区与模型升级](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/00b776c041b6861273df65d41462869a76b9d17e/research/ndu_portfolio_continuation_20261229/content_conditional_control_20270101/theory/SELECTION_PLATEAU_AND_MODEL_UPGRADES_ZH.md)。
- [S4：生成结果反馈设计](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/00b776c041b6861273df65d41462869a76b9d17e/research/ndu_portfolio_continuation_20261229/content_conditional_control_20270101/theory/GENERATED_IMAGE_FEEDBACK_DESIGN_ZH.md)。
- [S5：GPU checked editor](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/de25523664161462d41971cd7e50f2e11e677dc8/tools/hcsn/mobile_razr_20261227/core/CHECKED_HEAD_EDIT.md)，并核同目录 checked_head_edit.py、provider.py 与 CHECKED_HEAD_EDIT_QUALIFICATION.json。
- [S6：B1 原始轨迹及实际 HTP ABI](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/864fd4b4c658c6ce0fb780b93856d83a01509894/tools/hcsn/mobile_razr_20261227/candidates/027/learning-data/notes-b1-leased316/README.zh.md)，并核同目录 ABI-SOURCE-BINDING.json 与 extracted-r1/RESULT.json。
- [S7：28×71 编辑器契约](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/de25523664161462d41971cd7e50f2e11e677dc8/tools/hcsn/mobile_razr_20261227/phone_readout_editor/README.zh.md)。
- [S8：正式 HIA 到 actual032 预算的 HOST 因果接线](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/de25523664161462d41971cd7e50f2e11e677dc8/tools/hcsn/mobile_razr_20261227/candidates/032/hia-budget-causal-r2/README.zh.md)，并核同目录 actual-host/qualification-r1/RESULT.json。

- [S9：r3 源码检查点的历史观察摘要](https://api.github.com/repos/TrillionniumFoundation/hepta-private-ci/git/blobs/bd1a9e7ca92ddeec4d45cc099a5d98e3dbc73c84)：1758 B，SHA256 e86c02e5a8a3e1d241a1db74e3893773c26e462c377f8d6d4cd34047d35ca0ae；所在独立 subtree 为 16836bfe5c946064afae1dedf4bd4241271a2f89，complete_qualification_artifact=false、raw_results_preserved_in_checkpoint=false。原件丢失状态由该候选负责代理在环境恢复后只读确认；没有把摘要当作新测试。
