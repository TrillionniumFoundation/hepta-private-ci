# Immutable JointWorldModel → counted Riccati：适配器合同与证明

## 1. 依赖与实现位置

候选只增加 riccati_joint_model.rs 和独立 sibling tests，并在原 riccati_common_clock.rs 与 lib.rs 各加入显式注册/导出。父件是 counted source bundle f1190f23785cfcee04a8073c855fcb9634c66ab5；原 counted 算术正文、原 Q48/Q32 核和旧测试均保持原字。本件尚未编译、测试、fmt 或执行任何模型。

已全文读取 80c6fd8e5464e23587d62ad3c16ba2122ab88f7f 的 hepta-ndu/Cargo.toml（590 B / ff15f07ef859b35fa455280469f039f56268c39e826e9a7d5e7ae5cf945136bf）；其中已有 codex-hepta-bellman-operator、contracts、neuron、types。无需新增 Cargo 依赖。该 ref 的 joint_world_model.rs 与 Root 指定 a09 原件 3b2712484c257e5ae2d61fb57fa523c6669e0cd3 全字相同。公开 API、WorkControl、WorldModelSample/Error 和 StableId 的实际定义也已读回并逐件保存 pin。

JointWorldModelV1 的 model/estimate 表全部私有。原 fit 只接受最多 16,384 个唯一 sample_id 与唯一非零 evidence_digest，按 (state_id, action_id) 分组，再按 (next_state_id, exact outcome raw) 合并，最多 1,024 atoms。它保留每个原 source membership，并生成 model_digest 与 estimate_digest。原 predict_joint_transition 只从这个不可变模型读取并克隆已有 estimate；public JointWorldModelPredictionV1 是 detached inspection value，不能作为本适配器输入。

## 2. 最小入口

evaluate_joint_counted_riccati_v1(model, request, control, cumulative_work) 接收：

- 不可变 JointWorldModelV1 的共享借用。
- JointCountedRequestV1：预期 model_id、dataset_digest、state_id/action_id，现有 CountedRiccatiContextV1、共同时长与 terminal_fee，以及 continuation 表。
- 现有 WorkControlV1 与 caller 持续保留的累计工作计数。

request.context.source_counts_digest 必须等于这次真实 predict 返回的 model_digest；conditional_law_digest 必须等于真实 estimate_digest。这两个字段在本适配器中有明确的接口约定，不能任意填一个非零 digest 即通过。其余 objective/units/preference/continuation digest 仍为 caller 声明的语义身份，不会因此变成受认证的真实世界 law。

每个 continuation 以 (next_state_id, exact FixedQ32 outcome) 作键，并给出完整 continuation 值区间、child clock、child accumulated cost 和非零 continuation evidence digest。输入须按原模型的 canonical key 顺序列出；不排序、不删项、不选择任意一个重复项。输出保留这次真实 prediction 的全部原 counts/sources、实际交给 counted 核的 service，以及 numeric receipt。

没有接收 owner 的参数，也没有原状态 choose/commit/confirm 调用。成功只产生数值候选；失败不改变 owner。唯一可变引用是显式累计工作账，它在失败时保留已接受的收费。

## 3. 为什么这保留原联合经验 law

固定原 (state,action) estimate。对每个 canonical key k=(next_state,outcome)，令 I_k 是原 source membership，n_k=|I_k|。原模型的构造保证这些集合是这组 observed samples 的不重叠划分，M=sum_k n_k=sample_count。

适配器必须内部调用 predict_joint_transition，不接受 caller 传入的 detached prediction。逐个 key 的相等检查，加上 continuation 数量必须恰等于原 atom 数，给出一对一完整对应。原模型本身的 canonical keys 唯一，因此重复、遗漏、额外、错序或仅相同 next_state 而 outcome 不同的映射均不能被当作相同 atom。还核原 count 等于该 atom 的 sources.len，并将原 sum count 与原 M 再作检查。

于是实际交给 counted 核的两个未舍入整数和严格是
S_lo=sum_k n_k raw(v_k.lo)，S_hi=sum_k n_k raw(v_k.hi)。
Q=2^32，真实经验条件均值的 raw 坐标位于 [S_lo/M,S_hi/M]，对应 utility 区间是 [S_lo/(M Q),S_hi/(M Q)]。不存在重新归一遗漏样本，也未把 ProbabilityQ32 的 largest-remainder 近似当成原质量。prediction 中保留 probability 仅为忠实原 inspection；新计算正文完全不读取它。

每个 atom identity 由真实 model/estimate identity、next_state 和 exact outcome 派生；evidence 另绑定该 atom 的 count、全部 sample_id/evidence，以及所配 continuation evidence。原 counted receipt 再绑定全部值区间、原 counts、P、clock、C、duration 和 fee。hash 保留来源身份，不证明样本独立性、真实性或业主授权。

## 4. Outcome、费用与信息时钟

outcome 在本 API 中仅是精确联合匹配键。适配器没有 outcome+continuation 或 flow后减fee 公式。continuation.value 必须已经使用同一个完整 terminal-cost 语义，例如终值 R−C 的原递归值；它不是“尚未加即时 reward”的默认变量。

原 counted 核仍检查 child_clock=parent_clock+duration、child_C=parent_C+terminal_fee、deadline≤11、duration≤9、成本非负且盒内、P各轴∈[−Q32,Q32]、值区间∈[−4,0]。这些数值/身份等式不证明原 state_id 在语义上保留了 clock、C、P 或公开 history。调用者必须提供完整状态编码与同一 objective/units/continuation evidence 的接合，不能把省略 C 的经验分组冒充充分状态。

原 joint samples 没有 innovation、duration、reset 或 held P 字段。本适配器不会臆造这些字段。duration/P 在服务开始已知且服务内部无新可见信息时，才适用同一个 F_exp(4ad)(E[child])。随机费用/不同 child clocks 不在这个 common-service 类型内；应由原合法事件图显式拆分，而不是把它们塞进同一固定 fee。

## 5. 对数值核的继承

在上述 conditional-law 和 continuation 前件成立时，counted 核先把精确 S_lo/M、S_hi/M 向外包成 Q32 mean，再调用已冻结的 Q38→Q48 Taylor / Mobius outward 核。它保留额外 mean rounding 分子和最终区间。新适配器没有复制指数或 flow 实现，没有换 mean/flow 顺序，也没有宣称最终全图只有一层的误差。

这个区间仍须由现有 choice 合同处理。所有其他动作的 upper 不能严格落在候选 lower 以下时，应返回 ambiguity；本适配器本身不选动作。未决或失败不能取消已经实际发生的计算成本；同时不能扣除并未执行的任务动作名义费用。

## 6. Clone 前预算与失败账

WorkControlV1 的 checkpoint 是对 caller 给定累计数的检查，并不在内部累加。新入口使用同一个 &mut cumulative_work，先 checked_add，再 checkpoint，成功才接受该项费用；入口不会把已有累计量清零。

原 predict 没有 controlled 版本，而且会克隆整个支持集。因此在调用它以前，先接受最大 copied-payload reservation：

B_copy = 16384*(size_of(JointSampleSourceV1)+128)
       + 1024*(size_of(JointTransitionAtomV1)+128)
       + size_of(JointWorldModelPredictionV1)
       + 2*size_of(StableId)+5*128。

StableId 的现有私有构造限制其内容至多 128 UTF-8 bytes。sources 与 atom Vec 的元素本体已在 size_of 项中，动态 ID 内容另列；lookup 临时两 ID 与返回的三个顶层 ID 均包含。此公式上界被复制的有效 payload，未冒称包含分配器管理空间、机器指令数或实测 wall time。它被作为明确的保守 structural work 收费，无论最后支持集较小或 lookup 不支持都不退款。

随后在分配 children、序列化每个 atom/source 和调用原 counted kernel 前继续预收费。固定定义为：入口 1；children 256K；每 atom 512+164*source_count；原核 4096+256K。总接受费用为 B_copy+4097+1024K+164M。K≤1024、M≤16384；没有无界数据循环。所有乘法的操作数都先由不可变模型的注册帽限定，u64 范围充足，累计加法使用 checked_add。

取消、deadline、预算或后续身份/数值拒绝都会保留已有累计收费。没有在 clone 后才首次检查取消；clone 以前已经同时检查并收费。clone 是一个有界但不可中断的标准库操作，返回后立即再 checkpoint；这属于 cooperative deadline，不承诺任意 allocator/OS 行为下的硬实时中断。正常外层资源限制仍应保留。

这个工程工作计数不等于 MAC、utility fee 或硬件性能。进入真实 owner 时，实际求解成本如何计入业务费用仍由原成本合同决定；本件不免费增加计算，也不自行修改原费用口径。

## 7. 回归源与尚未执行的门

八个 authored sibling tests 覆盖：同 next_state 的不同 outcome 与精确 2/3 counts；篡改 detached inspection 对真实模型无影响；遗漏/额外/错序/错 outcome；模型与 dataset/law/source binding；child clock/C 和不重复扣费；clone 前取消/预算及原 unsupported pair；跨调用累计费用与整数溢出；不同源改变证据；1024 atoms/16384 samples 全帽保留。最后两项分别在对应测试中核来源变化与全支持。

其中零时长、M=3 的期望来自精确 -2Q32/3，故 outward raw 区间为 [-2863311531,-2863311530]；未调用一个待测函数来生成期望。完整 sources 和 count 直接与原 predict inspection 作相等比较；这部分是接口接合检查，不冒充独立模型拟合理论。完整帽例全部 continuation=0，是 Riccati 固定点；同时使用 P=(-Q,-Q)、duration=9，触及原最大指数 27/32，实际 Rust 运行时应经过原 40 项核。

本交付仅源码/文本静态核对。下一实际必须用新的隔离 derivative checkout/target，在父 counted/Riccati 正常门被接受后，沿仓库现有 Bazel/just test→fix→fmt；fmt 后不重新测试。当前正在运行的 Riccati checkout/target 不修改，Git refs 由 Root 管理。没有扩展依赖、没有新模型/Reader/owner 或 H 运行。

## 8. 真实支持、风险和抽样边界

完整 observed empirical support 不等于完整 population support。未观察 (state,action) 仍由原模型返回 UnsupportedStateAction；本适配器不会外推。要把该经验 law 用于真实优化，仍需来源/抽样条件、状态充分性、公开策略类、条件覆盖、law或耦合误差及统一置信/风险预算证明。偏置采样、未登记的时长/P/reset、隐藏 atom 给 actor 的信息泄漏和不一致 continuation 都不由数值计数验证消除。

联合 atom 的索引是积分/evaluator 索引，不向 actor 增加隐藏 outcome 或 sample_id。若 outcome 不是已公开观察，各 continuation 必须来自同一条满足公开 key 一致性的后续 policy；不能给每个隐藏 atom 独立选最优动作后宣称一个可执行策略。context.continuation_digest 只绑定 caller 声明的这项来源，不能代替其合法性证明。

receipt 中 synthetic=true、DENY_ALL 沿原模型保留。它不签发 authority、不认证 owner、不证明真实风险可行，也不自动把一个 cell 的值升级为全局 NDU 最优。
