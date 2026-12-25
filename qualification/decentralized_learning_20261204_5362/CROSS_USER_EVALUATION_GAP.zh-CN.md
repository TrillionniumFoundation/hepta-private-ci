# 跨用户真实评估：已存在的权限组件、尚未闭合的执行证据

审查日期：2026-12-04。范围是 **A 用户轨迹产生候选 → B 用户独立任务上的真实收益**，不把不同 run、不同 agent、不同签名 key 自动当作不同用户，不把合成对照当作已经测得的学习增益。

## 1. 结论与本次工作边界

已有代码足以支撑进一步接线，不能据此宣布跨用户 transfer 已完成：

1. Chain 的旧 business readback 明确限定同 principal/agent/cell 的不同 run；它不能证明独立 B，也不应删除该约束来制造证明。
2. native Q24 action-head 已把 `source_scope` 与 `head_scope` 分开。多来源数值合并可以保留 A 的原始 scope，并共用 B 的 consumer scope；这里不存在必须把 A 重命名成 B 的数学要求。
3. Hepta 已有真实 owner API、原始 Replay grant、root-signed trust distribution、签名 actor/controller separation、fenced holdout 和 cross-consumer artifact reuse 组合。缺口不是“完全没有权限框架”。
4. 已审的 cross-consumer 实现针对 **tabular terminal artifact**；其 qualification runner 处理输入的 OPE observations，没有在 runner 中实际冷调用 Q24 parent/candidate。现有正向测试明确是合成 policy contrast。
5. 当前核验的冻结原件没有可满足本目标的独立 B 原始输入、真实两臂执行与完整曝光来源。不能通过再造 fixture、补写一个 `independent=true`、换 principal 字符串、补造时间或复用已经看过的 holdout 闭合。

本次只读审查源码与原件，并给出新 profile 的最小接线边界；没有修改旧 profile，没有运行训练、模型推理或长 CI，没有产生新的跨用户收益数字。下文的 proposed profile 尚未注册或实现，不是新发布的产品能力。

## 2. 固定版本与可复核证据

- Hepta 本地审阅版本：`5e462866fca29675b667cf670cad137d8807ad3f`。该本地 commit 本身不发布到远端，也不等于受保护 main；最终交付计划以 `7b43fe820cd4c4498faf31cbe0d0b3a69c7d37d4` 为 parent squash 发布。源码内容身份保留为附录中的原 Git blob 与 SHA-256。
- Chain 源码基线：`d078e4effd39192d3193688c43840a9d37f4509d`。这里分析的 business/loop identity 语义未被本轮 plain-prediction 修复放宽。
- 历史 evidence 另以 GitHub 读取的 `c57031678aee09fb04493fda049d67258f8588cf` 为准，避免把后来的执行或新的来源拼回旧声明。
- 附录给出各源码文件的 Git blob 与原始字节 SHA-256。Hepta 浏览链接指向本轮交付分支 `fix/cell-source-set-retention-audit-20261204-5362`，供发布后导航；分支后续可移动，内容以表中的 blob/SHA-256 为准，不能把浏览链接当不可变版本身份。代码依据以 `[Hn]`、`[Cn]` 对应附录；外部历史原件以 `[En]` 对应下表。

| 编号 | GitHub 固定原件 | Git blob | 实际说明 |
|---|---|---|---|
| E1 | [consumer / ledger READOUT](https://github.com/TrillionniumFoundation/Trillionnium-Chain/blob/c57031678aee09fb04493fda049d67258f8588cf/evidence/cell-consumer-ledger-cross-readback-20261123/READOUT.json) | `4adaabd8188986f0c148423deaaf94f379768f73` | `same_released_pair=false`；candidate、freeze、request、study、admission 均不相等；两边 scope 为 `engineering_fixture`；真实独立 consumer 与业务效果为 UNVERIFIED。 |
| E2 | [inline-source OBSERVATION](https://github.com/TrillionniumFoundation/Trillionnium-Chain/blob/c57031678aee09fb04493fda049d67258f8588cf/evidence/cell-inline-source-preflight-20261123/OBSERVATION.json) | `0efa3884ef2713855f4fe8ac607c764527bcc6e8` | researcher-authored engineering fixture / offline inspection；authenticated participants、evaluated predictions、development reservations、native payments 均为 0。 |
| E3 | [adopt-v1 business review](https://github.com/TrillionniumFoundation/Trillionnium-Chain/blob/c57031678aee09fb04493fda049d67258f8588cf/evidence/cell-learning-business-readback-20261109/adopt-v1-review.json) | `2b8f26edab4276e0834b0aee3f0303448ffffac3` | 已观察到原 actor 下一次 use；independent consumer、原始执行认证、完整 custody、签名核验、真实模型训练核验均为 false；HOLD_NO_GO。 |
| E4 | [no-update-v9 business review](https://github.com/TrillionniumFoundation/Trillionnium-Chain/blob/c57031678aee09fb04493fda049d67258f8588cf/evidence/cell-learning-business-readback-20261109/no-update-v9-review.json) | `e1b46160183d8f1588698710e0dca06a050e38f1` | NoUpdate 路径保留同类边界；不能用下一次执行成功推导训练改进。 |

这些是已核验原件的结论，不是声称所有部署、所有未提供的私人数据中都不存在 B。

## 3. 三种不同能力不能合并成一个“跨用户已通”

### 3.1 旧 Chain readback：同一 actor 的下一次 use

`review_business_iteration` 从原 request 构造 source actor，从最终 receipt 构造 next-use actor；要求 `same_principal && same_agent && same_cell && distinct_run`。报告主动输出 `independent_consumer_verified=false`、`SAME_ORIGINAL_ACTOR_DISTINCT_RUN_ONLY`、`MISSING_ORIGINAL_INDEPENDENT_CONSUMER_RECEIPT`。这是旧 profile 的正确边界。[C1]

`dev_loop_identity` 可以绑定 parent/candidate、source exposure、runtime、evaluation 等 digest，但 `native_consent_sha256` 是非零 digest 的结构检查，不能代替原始授权验证。配对 identity 相等也不自动证明来源控制权、参与者独立性或业务收益。[C2]

### 3.2 native Q24：可保留不同 A，但没有自动授权

`CellActionHeadTrainingSpecV1.source_scope` 是 Observe 来源；dataset 的 scope 是 Decide head 的 consumer。context digest 同时承诺两者。`CellHeadActionOnlySourceSetV1` 要求各贡献共用 parent、binding、consumer head scope、route/action/target semantics，同时保留各来源上下文。[H1,H2]

因此，A 的 `source_scope.principal_digest` 与 B 的 `head_scope.principal_digest` 可以不同。多份贡献必须属于同一个 consumer head，是为了定义同一个待解目标；这个条件不等于“禁止跨用户训练”。源码同时明确：scope/digest 是内容绑定，不认证 teacher、数据权利、用户独立性或标签真实性。[H1,H2]

现有 `evaluate_holdout` 拒绝训练 `row_id` 或 `input_digest` 重用，并要求传入 head 等于本次 candidate。它给出 candidate 的实际 native kernel SSE/误差与耗时，不执行 parent 对照，不输出独立 B 的 task success，不执行跨用户质量门，也不授予 adoption。[H3] Source-set 版本把全部来源 rows/inputs 交给同一排重规则；它并未证明未知来源没有曝光，也未证明整个预训练语料无污染。[H2,H3]

### 3.3 cross-owner terminal：权限组合已存在，模型族和科学证据仍有边界

可复用的真实能力包括：

| 位置 | 已做的工作 | 不能据此推出 |
|---|---|---|
| `hepta-memory/shared_experience.rs` | owner 产生私有字段的 `SharedExperienceUseV1`；精确 consumer/workspace、Replay purpose、memory revision/content、policy revision 与当前有效性；再次读 owner 可发现撤销/变化。[H4] | Recall 可用于训练；Replay 自动等于 ModelUpdate；另一 workspace 自动是另一独立用户。 |
| `hepta-learning-ledger/trust_distribution.rs`、`signed_evidence.rs` | 外部固定 root 验证 signer distribution；Ed25519 验证 payload、role、trust/objective、epoch、有效期/撤销；actor separation 比较 principal、credential chain、key 和 host 维护的 controller。[H5,H6] | 签名内容科学为真；两个人无串谋；提交者可以自己定义可信 roster。 |
| `hepta-agentd/shared_terminal_source_binding.rs` | 原始 Generator 签名 Decision → 原 Replay source 的关系，保留 decision support 与 source support 两种 commitment。[H7] | 自报 source digest 就是授权；该签名证明外部 teacher 隐藏状态或未观测轨迹。 |
| `cross_owner_terminal*.rs` | A training provenance 不变；B 自己的当前 Replay grant、evaluation owner、独立 evaluator/selector；原 artifact publication ACK、current registry、withdrawal 与载入字节反复校验。[H8–H10] | Q24 source-set 已接进该 adapter；B 已在真实任务上从 Q24 候选获得收益。 |
| `hepta-intelligence-eval/product_runner.rs`、`fenced_holdout.rs` | 冻结设计、最终 holdout 先持久消费再释放、OPE 对照估计、签名 qualification 与持久发布。[H11,H12] | OPE 行来自真实冷调用；一次小实验足以声明 SystemLongitudinal。 |

`cross_owner_terminal_validation::validate_evaluation` 当前还要求 `EvaluationClaimScopeV1::SystemLongitudinal`。不应为一次小规模配对试验伪造纵向时间，或为了让它通过而降低旧门槛。[H9]

更具体地，`FinalHoldoutProviderV1::release_after_consumption` 返回 `TemporalComparisonInputsV1`，其中 candidate/baseline 都是提供者给出的 `OpeRow`。runner 验证和计算这些输入，不在该函数里启动两份待比较模型。[H11] `cross_owner_terminal_test_evaluation.rs` 的正例用 4096 条手工构造行与预设 action probabilities，源码明确说明它是 synthetic policy contrast、不是 measured learning improvement；测试签名和真实统计计算不能改变这些输入的来源。[H13]

同时，`CrossOwnerTerminalPreviewV1` 的确会从 owner publication 冷读/核对 tabular payload，并在预测时复核 current owner。它是有效的读取/权限能力；不能把这个单候选 tabular preview 与前面的 OPE fixture 拼成“Q24 parent 与 candidate 在独立 B 上已真实配对执行”。[H10,H13]

## 4. 最小可实现的新 profile

建议另立明确窄范围的 `hepta.cell.cross-principal-paired-eval.q24.v1`。这是**建议名称**，不改现存 namespace；第一版仅支持固定 encoder/feature ABI 下的 native action-only Q24 head、只读影子任务和一个已冻结候选。目标是测一个指定 B cohort 上的增益，不是自动 adoption、奖励、共识或 foundation-model qualification。第一版沿用 source-set 现有最多 16 个来源上下文、256 条训练 rows 的数值边界；维数、载荷与并发上限也由冻结 profile 固定。最终评估样本量单独设计，不把训练 rows 上限冒充统计充分性。[H2]

### 4.1 必需输入与拒绝条件

| 输入组 | 必须由谁提供/核验 | 必须绑定或拒绝的内容 |
|---|---|---|
| 原始 A 轨迹 | A 的源 owner、原 Generator/observer，以及现有可信 signer 配置 | 可观测 user/tool/action/outcome 事件、teacher/provider/model/API 版本或可用识别信息、原 request/trace digests；保留无法观测的字段为 unavailable。无需假造或获取 teacher 的隐藏思维链。 |
| 授权关系 | Memory 当前 Replay owner；相应 ModelUpdate authority owner | 原 source revision、用途、参数 scope、目标 consumer B、有效期、撤销 frontier；Replay 与更新权分别验证。授权引用与真实 source records 一一相接，不能只接一个 consent hash。 |
| 固定学习对象 | artifact/encoder/learning owner | 同一 parent 的完整字节 digest、encoder/tokenizer/normalizer、feature ABI、action semantics、target recipe、router/composition、数值 profile、candidate generation；候选必须来自这份 parent/来源闭包。 |
| B 身份与任务 | B 的 consumer host、独立 evaluator、外部固定 trust configuration | A/B principal、credential/key/controller 关系真实可核；不同 agent/run/key 不充分。B 自己的任务来源、允许评估的范围和 outcome verifier 不能由 A 提交者自由改写。 |
| 评估冻结 | B 的 evaluator/holdout owner | 采样规则、完整 task manifest、metric、retention/safety 门、比较数量、停止规则、失败处理和预算。任务标签不给模型；候选冻结后不得依据本次结果重新选模型。 |
| 两臂执行 | B 的已冻结 native evaluator/worker | 真实 cold-load parent 与 candidate、逐任务原始 response、runtime/binary/source 身份、输入/输出绑定、独立 attempt identity、实际成本；一臂缺失、错误/超时记录被删除、复用历史 output 均拒绝。 |
| 结果与当前状态 | evaluator 与相应 owner | 重新计算指标；复核当前授权、withdrawal、完整依赖；分别报告内容一致、签名认证、运行出处、统计收益的状态，不能合并为一个 submitted `verified=true`。 |

父模型与候选都必须是允许在 B 任务上测试的对象。使用者给出的“用户愿意加入”不自动构造另一独立 B 的身份、Memory grant 或签名。

### 4.2 非泄漏的事件顺序

一种不需要长期空跑的实现顺序是：

1. 在学习与任何最终 holdout 结果可见之前，固定任务族、数据来源准入、采样规则、指标、效果阈值、比较次数、停止规则及资源上限。把 A 的训练/统计来源与所有调参、路由选择、retention anchors 的曝光登记入同一闭包。
2. 冻结 A 的合法来源并产生唯一待测 candidate；持久承诺 parent/candidate 的精确字节和全部选择尝试。若候选已经生成，则必须保留当时原始记录，不能追补“当时未看见 B”的声明。
3. B 的独立 owner 按预注册规则，从候选承诺之后的新任务流抽样；或使用此前已承诺、始终未向训练/选择方释放的 B 私有任务集。两种方法都要求在第一次预测前冻结实际 task manifest 与执行规则。
4. holdout owner 先消费一次性评估额度，再释放两臂必需的输入；不向模型释放 labels。各 task/episode 只按预定安排进入 paired run。任何失败也消耗该次已释放的 holdout，不能静默恢复额度后挑一个更好结果。
5. 先把两臂原始回执持久化，再让独立 outcome verifier 评分、计算差值与不确定性；冻结结果，之后才允许讨论下一候选。后续候选需要新 holdout 或有明确重复使用控制的独立 profile。

最小排除集必须包括所有 source-set contributions、raw training rows、统计累计来源、retention anchors、超参数/候选选择集、router tuning 与 teacher 调用中看过的相关材料。至少同时检查原 event/episode lineage、规范化原输入、encoder/token 输入 digest 与 feature 输入 digest；仅换一个 row ID 不能绕过。

这些检查只能证明**已登记闭包内**的不重用。文本改写/语义近重复仍需来源级隔离或预先固定的去重规则；未知 teacher 训练集、父模型预训练污染、提交者隐瞒的曝光不可能靠 hash 不相等消除。因此报告应写“本次在线更新与已登记选择过程未接触 B holdout，基于列出的 owner/exposure 证据”，不写“证明任何历史训练均无污染”。同一 frozen parent 对照能减少共有预训练因素的影响，但不能自动证明完全无污染。

### 4.3 真正的 paired cold execution

第一版两臂使用相同 task bytes、action mask、外部只读环境快照、预算、超时和 verifier，parent 与 candidate 仅允许 frozen profile 声明的 trainable action-head 参数差异。每一臂必须从字节重新加载、通过 native decoder/pin，并由真实 encoder owner 为对应 generation 产生 batch；不能把旧 batch 改 generation 标签后冒充 fresh encoding。[H1–H3,H10]

cold 指新 worker 的受核验模型加载边界。记录 worker incarnation、启动时间/nonce、PID、实际载入字节 digest 和装载回执；“PID 不同”本身不证明受信执行，也不能推出 CPU page cache 或 GPU cache 已清空。两臂顺序按预先安排随机/交错平衡，环境无法重放的任务必须报告这一限制。

评估端不应再调用 teacher 来辅助被测候选；否则那是另一个带 teacher 成本的系统。对已经选好的动作，需要有独立可复核的 task outcome，例如在隔离环境执行固定测试/规则；仅降低 one-hot logit SSE 不能代替真实任务成功率。运行结果不触发用户账户上的外部写入或支付。

已有 source-set/Ridge 可以是训练器，已有 owner/cold-load 组件可以是边界实现；二者接通前不能用“理论上可重新加载”填入真实 cold-run receipt。

## 5. 收益与成本应该怎样量化

第一轮规模应由能回答的问题和现有原始材料决定，不以占用 20/24 小时为目标。零模型调用的 metadata/permission preflight 先挡掉缺失材料。少量真实任务可以验证执行与绑定是否通，不能自动承担泛化有效性的统计结论。正式 n、任务族和阈值应根据最小有意义效果与实际方差预先固定，并受预算约束。

### 5.1 配对效果

二值 task success 记录四格：两者成功 `n11`、仅候选成功 `n10`、仅 parent 成功 `n01`、两者失败 `n00`。直接可解释的点估计为：

\[
\widehat{\Delta}=\frac{n_{10}-n_{01}}{n},\qquad
n=n_{11}+n_{10}+n_{01}+n_{00}.
\]

必须同时报告回退 `n01`、弃答、超时、执行失败与 missingness。不可把失败候选 task 从分母删除；是否按 failure、censored 或 invalid 处理要在冻结规则中写明，仍保留原始计数。

在独立任务假设成立时可使用预先选择的配对二值精确推断；同一用户/episode 里的多次 task 相关时，应按独立 episode/user group 做聚类推断或报告不足，不能把复制出来的 task 当独立样本放大显著性。只有一个 B 的实验最多支持这个 B/cohort 的条件性结论；“用户越多系统越强”需要之后多个独立 B 与时间窗口的观测。

连续 utility 同样以逐任务 `utility_candidate - utility_parent` 聚合，说明范围、缺失、聚类和比较数量。收益阈值、retention 非劣门和置信要求应被冻结；未达门、区间过宽和负收益都是允许的真实结果。one-hot/SSE 是诊断量，不与 task usefulness 混用。

### 5.2 实测成本

| 阶段 | 最少报告 |
|---|---|
| A 轨迹/标签 | teacher 实际调用与 tokens（可获得时）、采集/授权检查耗时、来源字节；共享原本调用的额外开销与原始调用总成本分别报告。 |
| encoding / training | encoder wall/CPU/GPU 时间、rows、维数、统计累计/合并、求解、量化/保存时间；实际峰值/边界值分开，不把 solver 计数叫总 FLOPs。 |
| artifact / authority | serialization、transport bytes、存储、冷读、签名/owner/currentness 核验耗时。 |
| B parent / candidate | 分臂的 load、encode、inference、outcome 验证、wall/CPU/GPU、memory 与 timeout/error；记录隔离和调度开销。 |
| 所有尝试 | 被拒、失败、NoUpdate、候选选择、回滚与重试，不只保留最后胜出候选。 |

没有测到的值写 `not_measured`/缺失及原因，不能填 0；只有仪表实际证明的零才写 0。能耗需真实仪表，不从 wall time 直接编出节能结论。

每次学习的增量总成本应含来源处理、编码、训练、合并、存储/传输、权限验证及评估开销。复用后每次任务收益与推理成本再单独计量。只有在确定正净收益且说明任务分布/重复使用假设后，才可估计摊销次数；一次候选成功不等于可支付的经济收益。

## 6. 最小代码落点与拒绝回归

最小实现应在现有 native owner 组合内新增一个窄 adapter，不在 Chain 旧 business join 中加入跨用户例外，也不把旧 Python SmolLM paired runtime 当成当前 Q24 worker。

| 工作 | 应复用/新增的位置 | 必须保留的边界 |
|---|---|---|
| 原始来源与授权解析 | 复用 `hepta-memory/shared_experience.rs`、`hepta-agentd/shared_terminal_source_binding.rs` 和 `hepta-contracts/authority_lease.rs`；为 Q24 contributions 建立逐来源关系。[H4,H7,H14] | 不新建自授权 signer；owner 当前读在使用边界复核；Replay 与 ModelUpdate 分离。 |
| 固定原件与来源封闭 | 复用 learning-ledger snapshot/签名及 Q24 source-set 私有贡献枚举。[H2,H5,H15] | 不把 union 伪装成单一 source；原 grant/parent/feature ABI 必须可追溯。 |
| paired native executor | 新的单一 Q24 paired evaluator 模块/宿主入口，使用原 native encoder/head decoder 与 owner pin。 | evaluator 实际产出两臂回执；调用者不能提交 arbitrary OPE rows 作为 cold execution 证据。 |
| holdout / 统计 | 复用 fenced consumption 与 preregistration 设计；新增与 paired native receipt 相匹配的窄 claim scope。[H11,H12] | 不降低既有 SystemLongitudinal 要求；一次性 B profile 不冒充纵向 qualification。 |
| Chain readback | 等原始新 profile 成熟后增加新的只读 identity join。 | 不能仅凭该 join 授予奖励、FinalUse 或共识权。 |

先写对真实接口的拒绝回归才有工程价值：A/B 同 controller 但换 key；B grant 的目的为 Recall；source policy revision 在 load 前变化；遗漏一个 contribution/anchor；原 task 换 ID 重放；candidate 换 parent/ABI；只有一臂产物；两臂复用一次执行；teacher 在评估中调用；超时 attempt 被删；试图重复消费最终 holdout；不同 release 的 consumer 与 evaluation 被拼接；withdrawal 后复用缓存。

这些测试的成功只能标作“拒绝规则按预期工作”。正向 fixture 可以验证编解码或统计公式，不能产生 `real_independent_consumer_verified=true`。在当前原始证据缺失时，再提交一个永远 HOLD 的外壳或自签名成功样例，不会缩短下面的科学缺口。

## 7. 当前必须保留的 blocker

| Blocker | 当前具体依据 | 真正闭合所需原件 |
|---|---|---|
| 独立 B 与合法来源未接上 | E1/E3/E4 明确 independent consumer 未核验；E2 authenticated participants 为 0；native scope digest 只是声明。 | 已有可信 owner 配置下的真实 A/B/controller 关系、原 source trace、A/B 当前必要 grant，以及任务来源/使用权引用。 |
| 没有同一学习对象的 B 配对执行 | E1 的 candidate/freeze/request/study/admission 不同；cross-owner preview 是 tabular 单候选；native source-set 不是该 profile。 | 同一 parent 推出的 candidate；B 的同一 heldout taskset；两臂冷读/编码/调用/结果的原始 bound receipts。 |
| 完整曝光与真实 heldout 未证明 | E2 是离线 researcher fixture；Q24 evaluator 仅剔除声明的训练 rows/inputs；未提供包含 anchors/选择/调参的完整 owner exposure 闭包。 | 原始学习/选择记录、B 的独立 prefrozen 或前瞻采样承诺、一次消费记录和可复核排除集。 |
| 真实 usefulness 未测量 | H13 的正例手工生成 OPE 行；H11 的统计计算不执行被比较模型；H3 的 SSE 不等于任务收益。 | 真正任务上的 independent outcome、parent/candidate 成功/失败对照、不确定性与未达门结果。 |
| 总成本与可扩展收益未闭合 | 原件未给该新 profile 的全部训练/授权/两臂执行成本；现有 solver 局部耗时不是系统成本。 | 同一批真实试验的全尝试成本、增量开销；之后多个独立用户/任务簇的复制结果。 |

本轮可以明确关闭“是否存在可复用跨用户权限/holdout 组件”这一调查问题：**存在**。不能关闭“独立 B 已从 A 训练产生真实收益”：**缺上述原始材料与实际接线**。即使后者有了正结果，也仍与链上奖励、PoUW 的安全/稀缺成本关系、公众共识资格、长期自组织及全新 foundation model 分开验证。

## 附录：源码身份

以下哈希均由固定审阅 commit 的原始文件字节计算，未把本地同时修改的未提交文件当作已发布源码。改为交付分支浏览链接时，已逐一确认这 15 份 Hepta 源文件与表中原始字节一致；表中的本地 commit 不要求能从远端访问。

### Hepta 本地审阅版本：`5e462866fca29675b667cf670cad137d8807ad3f`

| 编号/文件 | Git blob | SHA-256 |
|---|---|---|
| H1 [codex-rs/hepta-neuron/src/cell_head_update_action.rs](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/fix/cell-source-set-retention-audit-20261204-5362/codex-rs/hepta-neuron/src/cell_head_update_action.rs) | `6daadaaf7132337ea1db5bfdd20f8bf87cb8406b` | `8d39f77842d9aa2a8a5291e476dee58fc5a14024999336fed6d1dbfd92c60890` |
| H2 [codex-rs/hepta-neuron/src/cell_head_action_only_source_set.rs](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/fix/cell-source-set-retention-audit-20261204-5362/codex-rs/hepta-neuron/src/cell_head_action_only_source_set.rs) | `a44c8732b1ee3fbd4c3bd875ce2b7c3ff338827e` | `2e17261ec10cd9a100bb43b35ddf713ee39cf42dcb44f21e03a460ac3f237090` |
| H3 [codex-rs/hepta-neuron/src/cell_head_ridge.rs](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/fix/cell-source-set-retention-audit-20261204-5362/codex-rs/hepta-neuron/src/cell_head_ridge.rs) | `cf02e265626b5677796f86f569d16b6558987222` | `b93056ee5e798f062678f223521d50c57f8edc1839f5bc0f7025c9385857b509` |
| H4 [codex-rs/hepta-memory/src/shared_experience.rs](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/fix/cell-source-set-retention-audit-20261204-5362/codex-rs/hepta-memory/src/shared_experience.rs) | `1f366b67081391288a25ab5ea7173e80b25a8414` | `a64fb342dd55a1a69d9d6a759aeb6db549de87d0e3ab5495e045779bd8df6b2a` |
| H5 [codex-rs/hepta-learning-ledger/src/signed_evidence.rs](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/fix/cell-source-set-retention-audit-20261204-5362/codex-rs/hepta-learning-ledger/src/signed_evidence.rs) | `979019c0a447e0c7e61a730024d31e4e0873524b` | `fd061172939460ff0788b4f9a52803939bc134b77ad30a541b3208e1ba3724b3` |
| H6 [codex-rs/hepta-learning-ledger/src/trust_distribution.rs](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/fix/cell-source-set-retention-audit-20261204-5362/codex-rs/hepta-learning-ledger/src/trust_distribution.rs) | `4a077f8f9601b0ca1dc5973c044da2201b8c6686` | `d2bb2d34091aabe350a71785d8d32cf40fa669cfdc3cf1e25a5152ae566fd03b` |
| H7 [codex-rs/hepta-agentd/src/shared_terminal_source_binding.rs](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/fix/cell-source-set-retention-audit-20261204-5362/codex-rs/hepta-agentd/src/shared_terminal_source_binding.rs) | `3ba1e4ceaf696293b124931baeb001e7accae34e` | `75b2f6ee92f16c703f6cc61316fcd888670275157b39c429b4eec8d829782eaf` |
| H8 [codex-rs/hepta-agentd/src/cross_owner_terminal.rs](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/fix/cell-source-set-retention-audit-20261204-5362/codex-rs/hepta-agentd/src/cross_owner_terminal.rs) | `d967ac3386be50a0f2126a430f323d307d87d211` | `60cc3509369718b199f1b459a71a0db27417e81a350375bb586d6bed1ff57348` |
| H9 [codex-rs/hepta-agentd/src/cross_owner_terminal_validation.rs](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/fix/cell-source-set-retention-audit-20261204-5362/codex-rs/hepta-agentd/src/cross_owner_terminal_validation.rs) | `61dc4aabaf36eaa83a6a4d5937e248f041dc4a60` | `68810557743c557ddb3f2124607e4246b94e7c9a0e8522e7ee607ce88fc286c2` |
| H10 [codex-rs/hepta-agentd/src/cross_owner_terminal_preview.rs](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/fix/cell-source-set-retention-audit-20261204-5362/codex-rs/hepta-agentd/src/cross_owner_terminal_preview.rs) | `f714acc55cde9e07a2cdcc3e12222835c86ad6f7` | `ae571d26a7cc578994c84fbb19c1db7a4c383b425818196d3bf4a703874ce274` |
| H11 [codex-rs/hepta-intelligence-eval/src/product_runner.rs](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/fix/cell-source-set-retention-audit-20261204-5362/codex-rs/hepta-intelligence-eval/src/product_runner.rs) | `d407375ed7a8f645523e58f0f9435b0359b6f25d` | `15e82c5fb2b58ec0fffbb74e2b05be75ede0f3d0e21603b95e047edd6ca9fcf4` |
| H12 [codex-rs/hepta-intelligence-eval/src/fenced_holdout.rs](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/fix/cell-source-set-retention-audit-20261204-5362/codex-rs/hepta-intelligence-eval/src/fenced_holdout.rs) | `b46cb572492afa8646b92e5213ce9c47a4feaf7d` | `da730741b87b34a0896594ab65b3226b93cbcf9c57b27d7f1c44d32f94b6c4c5` |
| H13 [codex-rs/hepta-agentd/src/cross_owner_terminal_test_evaluation.rs](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/fix/cell-source-set-retention-audit-20261204-5362/codex-rs/hepta-agentd/src/cross_owner_terminal_test_evaluation.rs) | `dac04097f5f04e4fbfe65e35bb5424c1eb67879f` | `668b3dd9d74060901c08e82ad9d57e879a39b56cb7e25019cdb3fe63783b9211` |
| H14 [codex-rs/hepta-contracts/src/authority_lease.rs](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/fix/cell-source-set-retention-audit-20261204-5362/codex-rs/hepta-contracts/src/authority_lease.rs) | `2de127a11228844d2ef0f446c84399830b1983cc` | `c3864e57fa413723d99a3bc69fc741d78aa460f3f30668b2c4fc17b6414d790c` |
| H15 [codex-rs/hepta-learning-ledger/src/dataset_receipt_v3.rs](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/fix/cell-source-set-retention-audit-20261204-5362/codex-rs/hepta-learning-ledger/src/dataset_receipt_v3.rs) | `342c645e29b6b525df447c8971a24f4fcd69e5c2` | `534799c43eb6cab7ede909139338efdd38fc024611284160b2959f9342980c78` |

### Chain：`d078e4effd39192d3193688c43840a9d37f4509d`

| 编号/文件 | Git blob | SHA-256 |
|---|---|---|
| C1 [scripts/cell_learning_business_join.py](https://github.com/TrillionniumFoundation/Trillionnium-Chain/blob/d078e4effd39192d3193688c43840a9d37f4509d/scripts/cell_learning_business_join.py) | `d6bc0054c0a7acf5eb5aab36bf05c7a4f5a83ddc` | `d389e752e0b30cfa0a4eb6d592c04c148d617bd592e2d9c9e8bf4b242d2c73fe` |
| C2 [scripts/dev_loop_identity.py](https://github.com/TrillionniumFoundation/Trillionnium-Chain/blob/d078e4effd39192d3193688c43840a9d37f4509d/scripts/dev_loop_identity.py) | `8aa4f9d347332d9562c53a554751af4acfce7497` | `0c5250bf78f61b7eb9cfdfbac1177c9f6c008f11086bd2b57f2edf840e61c4ad` |
| C3 [scripts/dev_intake_evaluation.py](https://github.com/TrillionniumFoundation/Trillionnium-Chain/blob/d078e4effd39192d3193688c43840a9d37f4509d/scripts/dev_intake_evaluation.py) | `3a291c702db577a4e879ad7890906448f3862e39` | `7b6106677dd4062384fc30c40b59359e9fb0ed9b0efe6d0b6c3414212583709a` |
