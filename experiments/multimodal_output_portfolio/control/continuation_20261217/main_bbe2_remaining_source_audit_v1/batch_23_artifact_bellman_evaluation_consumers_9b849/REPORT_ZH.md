# Batch23 全文审计：数值调用、artifact 资格与评价消费者

## 结论与覆盖

固定 `9b849ab60cb26677831b3fcac409317093e9585e` 的本批 50 件原源已经逐段全文阅读：**498,116 字节、14,375 行、94 个完整段，源文本截断为零**。它们是 49 件测试/测试支持文件及 1 件 target-host measurement example。本批补充的是完整功能与回归语义，不能把这些路径数当作新增了 50 个生产实现。

正式固定树前置为 ROOT 已接受的 **1,093 路径**（回执 `6c0c427403ac4417a4441f5f4d389a1697f78207`），本批无重复并集为 **候选 1,143**，待 ROOT 独立接受。仓内总路径基数仍为 12,636，故不是全仓完成。dd25 的四文件变更已经另由 ROOT 接受到 **1,095**；本包另列这 50 件在 dd25 上的同 blob 映射及候选 1,145，但不自行授予新版本信用。

本批确认三件实质事实：

1. 项目已有真实数值拟合、保存载荷、新进程冷加载/预测的测试源；这比“有 checkpoint 标签”更具体。
2. 评价 runner 与 authenticated durable Decision writer 也有真实 API 接线和恢复测试，但同一链里的候选 policy 仍是明确的非模型 fixture，概率、部分指标和多数 stage 仍手填。
3. target-host 测量 example 存在一处局限明确的目录句柄平台兼容差异：五处未采用仓内已有 Windows 打开方式。列为 **F23-01 静态修复设计**，没有把预期 Windows 失败写成实际回执。

全量身份、分段、每文件语义结论分别保存在 SOURCE_IDENTITIES、READ_SEGMENTS、SOURCE_READ_NOTES 和 SOURCE_REVIEW_MATRIX。原 READ_PROGRESS_012 作为历史件保留。额外读取的 ledger Cargo.toml 仅做平台声明交叉引用，零新增覆盖信用。

## 1. 数值训练/推理确实存在到什么程度

`hepta-bellman-operator/src/loaded_tests.rs`（原 blob `629b36757ff16637cd85030418afead577849dc5`）19–77 行实际调用小型 tabular fit、encode、pinned load 与 prediction；194–258 行把一次拟合得到的 baseline/candidate 文件交给三个不同测试子进程依次加载 baseline→candidate→baseline。子进程 157–192 行只做 decode/load/predict。这是数值 payload 的冷恢复接口，不是事件 checkpoint；但此审计没有执行该测试，文件内也没有生产选择器或全模态 encoder。

`dataset_bound_tests.rs` 通过冻结数据集 receipt 和证据验证进入 fit。`world_model_tests.rs` 从三条样本拟合 action 条件分支及奖励均值。后者的 2:1 分支计数用 Q32 质量表达，不能把近似质量报告成精确实数 2/3 与 1/3。样本、actor 和 ledger cut 都是固定 fixture，不是实际独立采集的训练数据。

`hepta-intelligence/tests/cell_circuit_route.rs` 111–204 行调用真实 Q24 head/router/selected child 数值接口，测试绑定输入、roster、policy 和候选顺序，并保留 margin/uncertainty abstention。其 SharedEncoderDriver 在 39–54 行只复制已给定 feature vector：**确实调用了 encode 方法，但没有执行原始文字/音视频/图片 encoder**。权重直接构造，未由训练或 loader 产生。

`neuron_runtime_tests.rs` 64–97 行更明确地用 Control 构造常量 drive/prediction 和成功 resource receipt。212–246 行证明 named caller 的授权/adapter/runtime/journal 合同；不能据此宣称真实模型 forward 已在该测试路径执行。NDU 字段是 snapshot digest。

## 2. 评价 runner 与 durable learning stage 的接线

`hepta-intelligence/src/evaluated_shadow_test_support.rs` 的 209–275 行真实调用 ProductEvaluationRunner 的 temporal comparison、qualification bundle、signed qualify，以及 file holdout 的 retained-anchor recovery。它把已有时间切分 estimator 和评价协议组合起来，具有实际接口价值。

同一文件也把边界写得很清楚：277 行 policy bytes 为 **“opaque test policy bytes, never an actual model”**；500–576 行手工设置 candidate/baseline 的评价概率 3/4 与 1/4；40–50 行 Sink.persist 只组合并返回 digest，并不落盘。不能因函数名含 persist，就声称 qualification evidence 在这个 fixture 中持久保存。

`evaluated_shadow_tests.rs` 178–270 行则确实走 authenticated durable Decision 写入、独立 witness、cold reopen、exact replay。host 的 record_learning 方法会 panic，禁止用 proposal digest 代替 durable append。这里真实保存的是 **Decision**。483–522 行的 abstain/slow path 也只记录 Decision；没有伪造 terminal Outcome。`learning-ledger/src/shadow_tests.rs` 184–222 行另行验证独立 Outcome 与后续 Credit 的规则。Credit 记录不是数值 optimizer update。

`lane_f_shadow_vertical.rs` 的范围不同：它在进入 stage engine 之前调用 sparse_tick、local prompt shadow、intuition 和 propose_v2，再把预先得到的 digest 回填各 port；LearningRecorded 采用 proposal digest，context/dispatch 是标签。这是原 shadow-only 组合，不应与 evaluated-shadow 的真实 durable append 混称为同一成熟度。

## 3. “候选发布成功”并不意味着训练证据已独立重算

`pft_boundary_candidate_tests.rs` 12–15 行把 solver trace、primal/dual check、nonlinear forward 和 cost receipt 定义为四个 literal byte fixture；262–305 行默认 payload、Converged 与计数也是 fixture。测试认真核验 request/graph/metric/layout/measure/checkpoint/data、证据字节、完整 solve 计数、owner authority、current head 和 withdrawal。它证明交接约束的预期，不证明测试实际运行了 solver/JVP/VJP/forward。

`plasticity_product_tests.rs` 会调用 deterministic 参数候选生成器并记录 UpdateCandidates 或 NoAdmissibleUpdate。eligibility、modulator、learning rate 是显式常数，评价区间在 229–242 行手填 candidate=1、baseline=0。它没有把 update 应用到模型权重后再做 forward；anchor committer 本身是内存 fixture。失败 anchor 持久化仍 poison writer 的负例值得保留，不能为追求“闭合”而弱化。

## 4. 数学条件、统计条件与当前资格

Bellman authenticated/applicability 测试中的 ellipticity、Holder、Lipschitz、rank、residual 和 Pass 是输入 fixture。签名角色独立和 payload 身份验证不能证明连续 HJB 适用条件或全局 NDU 最优性。有限 Bellman reference 的 golden vector 也不是连续 PDE 的比较原理。

OPE 与 sequential estimator 测试区分 exact weight/ESS 判据和 nearest-even Q32 报告；未知 outcome 不作为零 reward，逐深度 support 和 terminal convention 都有明确负例。它们估计给定策略的数据，不是对多模态输出 portfolio 做最优控制求解。

`ope_confidence_tests.rs` 78–107 行明确构造 common-shock 场景说明：128 个不同标签不能创造独立随机变量。assumptions_digest 只是预登记信息。citation confidence 也区分 point precision 与 lower confidence bound，少量 perfect/高 microprecision 样本可能不够。`longitudinal_time_tests.rs` 和 memory citation census 都明确使用合成凭据与虚拟时钟；不会因未来窗口字段齐全而自动成为实际未来观察。

artifact pinned/current-view、dataset revocation、producer 历史绑定和 signer revalidation 测试均保持当前资格与历史事实的区别。current revoke 不等于删除载荷；原证据过期不抹除曾有的 controller。holdout raw journal 的 exact replay 与 risk-budget wrapper 对重复消费的拒绝是两个不同合同。provider 失败、外部 CAS 已提交但结果未知和冷恢复后预算仍已花费的事实均被保留。

## 5. F23-01：目标机测量目录句柄

固定 `learning-ledger/examples/target_host_qualification.rs`（blob `61c2527e300ca4a828e7d78903864b3916c2a72b`）116、117、138、173、174 行用 `File::open(&root)` 打开目录。同批全文读取的 evaluated-shadow 测试已给出 Windows 专门 helper：读写目录句柄加 FILE_FLAG_BACKUP_SEMANTICS，之后仍执行真实 sync。ledger Cargo.toml 也有 Windows 分支，example 自身没有 Unix-only 约束。

这是一处可定位的普通平台兼容缺口。若 Windows 在测量范围内，应复用上述 cfg-specific helper 并替换五处调用；native Windows 结果本次未观察，不能写成已复现。若维护者明确仅支持 Unix，应显式收窄合同。完整最小设计见 F23_MINIMAL_TARGET_HOST_DIRECTORY_DESIGN_ZH.md，未修改原件。

该 example 自己很谨慎：输出把 power-loss、longitudinal-efficacy、production-activation 三项固定 false。append latency、rotation、reopen、storage、optional RSS 的可测性不等于模型质量或生产接受。任何修复必须保留这三项和原资源/锁/信任门槛。

## 6. 对原研究目标的具体含义

这批源代码支持“小型数值 estimator、候选治理和恢复接口已经具备多块组件”，也指明了最需要补的接线：真正 raw-input encoder 与实际 numerical head/transition 的 forward，模型产生的候选策略概率进入同一固定 NDU/cost 评价，合格更新写入数值 payload，然后新进程加载相同权重再次预测。不能把 run-start checkpoint、NDU digest、signed label 或参数 proposal 当作该链的替代物。

本文的缺口描述限于所读文件和已有实际调用证据，不据此宣称仓内其他路径必定不存在适配器。下一固定 50 件转向 control-plane 的 planner/NDU/weight、owner/publication、organ/module 生命周期和对应回归，以继续查真正消费者。它们 728,233 字节，仅完成身份固定，未赋予阅读信用。

本包没有运行 Rust/Python 项目、测试、模型、科学或 H/native，没有修改生产源或 ref。metadata 校验只校字节、行段、身份和集合；它不能替代语义阅读或测试。F23-01 与既有 F16/F18/F19/F21/F22 是不同范围，本批没有重新包装旧发现为新修复，没有变更任何已有科学结论或未知运行状态。
