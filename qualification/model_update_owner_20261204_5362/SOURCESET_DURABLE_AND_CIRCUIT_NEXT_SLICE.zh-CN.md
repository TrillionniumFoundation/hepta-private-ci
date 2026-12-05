# SourceSet durable 与 Cell Circuit 的下一最小切片

2026-12-04。这是固定源码基础上的实现差异设计，尚未实现，未运行模型、GPU 或编译任务。源码基线为 `d2b83c515900ec7f7b67701344ea7ef72f12cb6f`（tree `2511499ba2abab869ee9ed9f0f6fab753ebab407`）；正在资格验证的 budgeted raw owner 与 ModelUpdate 适配应另外引用各自原生 receipt，不能把它们的资格延伸到本设计。

## 一、先明确已经存在的接口边界

基线 `cell_head_action_only_source_set.rs` 保留最多 16 个**声明的 context**和 256 条训练 row。每个规范化 contribution 保留完整 parent、binding、head scope、supervision、row ownership 和 i128 Gram/RHS。`from_contributions` 只允许共同 parent、feature ABI、consumer scope、route、action semantics、target recipe，按 context 排序并合并同 context 的分片。单个 context 不是一个用户，也不是一个授权。

`cell_head_update_source_retention.rs` 在这些规范化 contribution 上绑定非空 holdout group，要求全部 source contribution 和全部 retention row 精确覆盖。实际 proposal 检查每组 action SSE 不增加，同时保留原 aggregate/pointwise/argmax 等门。该组归属是 host 声明，内容承诺没有认证真实来源。新 raw durable exporter 则明确拒绝 `statistics.is_some()` 或 `source_retention.is_some()`；这是正确的域隔离，不能删掉 guard 后复用 raw material validator。

与此独立，`cell_edge.rs` 能执行真实 base owner 加一条固定上游 Cell 的 ReLU action-logit 边；`cell_edge_selection.rs` 对 Direct 与 Relu 各拟合一次。后者目前的训练目标含 action 和 value 共 `a+1` 个 target，在**同一训练 rows**上计算 SSE、参数漂移和算术代理；并不是独立 heldout utility，也不是现有 ActionOnly raw ModelUpdate 的相同训练操作。

## 二、SourceSet durable 最小数据变化

建议首先只实现一个明确的 **strict SourceSet ActionOnly durable profile**。若 aggregate-only 也有产品需求，应拥有另一个明示 policy/profile，不能以可选字段悄悄关闭逐来源保护。下述名字仅为设计占位，不能写成现有 API。

| 边界 | 当前 raw 形状 | SourceSet/strict 必须保留的差异 |
|---|---|---|
| Owner binding | 一个 source owner ID / authorization ID | 独立有界、规范排序的原 source owner/grant 列表；不能拿 union digest 充当原 owner |
| 解释上下文 | 一个 supervision | 全部规范化 context 的完整 supervision/source scope，以及共同 parent/binding/head scope |
| 训练材料 | 原始训练/retention scalar rows + plan | 原 rows，加每条 row 的 context、真实来源切片、原 owner/grant 归属；与实际 private contribution 一一核对 |
| 统计来源 | 不存在 | 全部规范化 contribution digest/row commitments，union context/digest；不是只记录 aggregate 矩阵 |
| Retention | 一个总集合 | 每个 group 的 context、当前 contribution digest、完整配对 row commitment；全组非空、精确分配 |
| Frozen cut | 一个 source_frontier | 每个原 owner 的完整 frozen slice/cut 与输入解释；可另有规范化总 digest，但总 digest 不能替代明细 |
| Current source observation | 一个 readback | 所有原 grant 的当前 revision/expiry/revocation/scope 观察；任一缺失/变更/拒绝均不能拟合 |
| ModelUpdate binding | budgeted raw 操作类 | 全新 source-set/strict 操作类与域；bind 完整来源列表、材料、policy、parents、全部预算 |
| Cold recovery | 只读原 admission/completion | 同样只读，不从 JSON 构造统计训练能力、Encoder batch 或新的 live permit |

必须允许两种合法映射：同一声明 context 中有多份实际 grant；同一 grant 可覆盖多个声明 context。若第一个版本为了有界实现而把 grant 数限制为 16，这只能是一个单独的 profile 限制，不能称为「16 个 context 所以只有 16 份授权」。超限就明确拒绝，不能把原 grant 合并成一个伪授权。

训练和 retention 的来源授权都要覆盖。一个训练 contribution 的 group 可能使用另一份有效 holdout grant，但它依旧必须有经过真实 owner 核实的来源关系；单凭 group.context 等于训练 context 不够。

### 2.1 应在私有模块内部导出，而不是开放 Deserialize

`CellHeadActionOnlyStatisticsV1` 的 rows/moments 是私有字段，`contributions()` 返回的 typed 对象只公开 context/digest；新 material exporter 应放在统计模块可见范围内，导出只读 scalar observations 与内容承诺。不要给该类型、`SharedFeatureBatchV1` 或 live permit 加反序列化构造器。

Strict learner 不再保留调用者原始 groups 数组，已经保留的 `SourceRetentionPartition.row_sources` 与实际 `data.retention`、规范化 `sources.contributions()` 足够重建同一规范分组。导出必须使用这份实际私有分配，不能接受新的调用者 group 数组。应把 constructor 与 exporter 的规范分组编码抽成同一私有 serializer，避免两个身份公式漂移；校验新的材料 digest 与 learner 已绑定的 dataset/base digest 一致。

保存矩阵不是必须条件：若保留完整 raw rows、每条 row 的来源归属、完整 contexts 与真实 private statistics 导出的承诺，cold validator 可以只校 scalar 内容/承诺，或在单独 host 预算内从 scalar 数据重算 i128 moments 进行数据完整性校验。重算只能得到描述性数据，不能恢复训练能力。若选择保存全部矩阵，必须为其独立计量：在 `p=65,a=15,s=16` 时，仅 16 份贡献和一份 union 的 i128 Gram/RHS 就有 `17×16×(65²+15×65)=1,414,400` 字节，尚不含 parent、row commitments、JSON 和恢复副本。现 raw 的 1 MiB observation 上限不能凭直觉宣称覆盖它。

### 2.2 新材料必须同时固定两种顺序

context/contribution/group 元数据按 context/row ID 规范排序；同源分片调整不改变其语义身份。原 update dataset 的 raw training/retention 向量顺序仍是既有 dataset bytes 的组成部分，不能声称它本来已经 permutation invariant，也不能在新 serializer 中悄悄排序后继承旧 dataset digest。

撤回任何真实 row 后，normalized contribution.digest、SourceSet context/digest、strict group 的 statistics 绑定、dataset/base、use digest 及 ModelUpdate lease 必须相应变化。旧 group 或旧 lease 都不得复用。减去本轮统计不等于消除 parent/encoder 中更早的数据影响，也不构成模型 unlearning 证明。

## 三、权限与预算时序

建议沿用 raw journal 已实现的原始尝试纪律：完整 private learner preview → 所有来源的真实 admission readback → exact ModelUpdate readback → 写原 admission → 再读全部 source uses → 原 ModelUpdate owner 的真实 `with_model_update` → 校准原 admission 观察 → 实际 proposal → 验证及持久化原 completion。Unknown 冷状态不重拟合；DENY_ALL 不改变。

但有一个必须先决策的边界：SourceSet 的编码、i128 accumulation、merge、group hashing 发生在 `propose` 之前。若 host 的源处理许可明确允许这些预处理，则先核实该许可并用独立 host 预算完成，之后的 ModelUpdate lease 只授权所声明的 fit 操作。若产品 policy 要求**一切数值训练**都在 ModelUpdate 内，则不能拿已经构造好的 SourceSet preview 声称符合要求；要把预览固定为原 raw source set/目标法则，发出绑定这些完整输入的操作许可，再在真正消费者闭包内构造 statistics。不要倒推或假造此前的训练许可。

定义 `n` 训练行、`r` retention 行、`s` 规范化 context 数、`d` 非 bias 特征、`p=d+1`、`a` action 数：

\[
S_0=ap+\frac{p^3-p}{6}+(p+a)p(2p-1),\qquad R=2r(a+2)d.
\]

当前 raw solve 预算含 `np(p+a)+S_0+R`；已有 SourceSet 的后续 solve 只含 `S_0+R`；strict 再加 `2r+s`。现 proposal 的 solver payload 为 `8(2p²+2ap+4p)`，strict 的既有 working bound 另加 768 字节。新 profile 必须沿实际统计 solver 计数，不能把 raw full-fit 公式复制过来后声称是实际相同工作，也不能把先前 accumulation 变成零成本。数值预算、来源/统计构造预算、retained materials/frame 预算、整个 host 的 CPU/RSS/deadline 分别说明。

多源顺序读取与 ModelUpdate ConsumerEntry 不自动构成跨 owner 原子撤销事务。第一版可明确遵循「检查授权开始，已开始尝试仍记录，未来使用另行撤销」语义；如果需要更强的原子政策，需要所有原 owner 支持协同 reservation/lease，而不是将 readback 向量 hash 成一个新 token。

## 四、SourceSet 下一切片的具体验收点

实现范围应集中在实际 exporter、完整 source owner 调用和原 durable state machine，不增加仅接受声明 digest 的授权 validator。最有区分力的测试是：

1. 同一 context 内两份真实 grant，其中一份撤销：即使 aggregate moments、另一份 grant 和所有 row 数没变，也拒绝实际数值入口。
2. 一个 grant 合法覆盖两个 context：完整 row/context mapping 通过；把一行移到未授权 context 拒绝。
3. 各组 raw 内容、真实归属或 normalized contribution 任一改变：旧 admission/group/lease 不能复用；同源重新分片保持规范承诺。
4. 真正 source owner 不可用、过期、撤销或 ModelUpdate ConsumerEntry 拒绝：没有 attempt/candidate，保留 Unknown；不能用缓存读回替代。
5. 完整完成及两处进程退出：保留原结果/Unknown，冷开不能恢复训练能力；最终 observed/frame/host 预算分别有明确边界。

这仍不足以称为生产多教师训练：新 invocation-input 观察仅记录本次 `prepare` 前的完整输入，不证明早于历史首次 Decision。来源 adapter 还必须由原 Learning writer/Generator 证明真实首次输入—Decision 因果关系。对旧 run 后补采集的 observation 不能补签原 Decision 关系。

## 五、Direct / frozen ReLU 的可执行下一切片

建议下一次代码任务是**只读的 heldout evaluator + 精确候选映射**。它使用已有真实 `CellEdgeEncoderV1`/`CellHeadV1` 内核；不搜索新拓扑、不重新训练，不把结果发布到运行时。这样可以先闭合“是否应加这一条实际边”缺失的评估证据。

输入至少固定：完整 parent/no-change bytes、Direct/Relu candidate bytes、实际 upstream bytes、各自 binding 和共同 action 候选顺序/语义、训练与优化用 retention 的完整排除清单、由独立 owner 冻结的 heldout cohort、预注册 utility/cost plan。不能把公开且可任意构造的 `CellEdgeSelectionRunV1.selected` 当作 private 验证状态。

执行三个实际路径：

- **NoChange**：原 parent 与原 base encoder，原参数完全不变；
- **Direct**：拟合后的 direct candidate 与其匹配的 edge-profile encoder；
- **Relu**：拟合后的 candidate 与 pinned 上游 artifact 组成的真实 edge encoder。

Direct 是一个训练后的候选，不是 no-change 控制。原 parent 的 encoder digest 与 Direct 的 edge encoder digest 也不是同一个 ABI；必须用各自真实 owner，不能重标记现有 batch。Relu 输出维度 `d+a_up` 必须保持 ≤64，action 维数及 trainable scalar 限制继续约束每个候选。

对相同的 heldout raw inputs 分别调用真实 owner，再实际 evaluate。训练和优化用 retention 的 row ID 与输入摘要应在所有来源并集上排除；进一步的 principal/episode/time 独立性来自真实 lineage，不能由新建 row ID 或不同 hash 代替。任何候选错误/abstain 必须按预注册规则保留为失败/负效用或声明证据不足，不能丢行后只在成功交集上报优胜。

当前 selector 是 ActionAndValue，不能直接接入 ActionOnly ModelUpdate。第一版评估可以忠实支持当前全 target profile，但不得把 value label 填零伪装真实监督。若目标是用户动作模仿，应新增独立 ActionOnly topology proposal profile，并为每个结构的真实 parent/feature ABI/预算分别取得正确 lease。原 raw 操作类不能自动授权“试两个结构、改 feature ABI、训练 value”。

### 5.1 Utility 与成本的具体接法

训练 SSE 可以诊断，不能作为真实任务 utility。用独立 owner 记录的执行结果定义主要 utility；若暂时只有合法 teacher action labels，报告 action imitation accuracy/SSE，明确它们不是外部任务收益。对真实决策策略进行离线评估还需要已知行为 propensity/支持度、非泄漏 outcome 和正确 cluster 处理；确定性 teacher 的单动作轨迹不能识别所有替代动作的反事实效用。

可预注册净效用 `U - λ_c C` 为一个主要指标，并把安全/各 cohort 退化作为约束；也可将 utility superiority 与成本上限独立注册。不要在看结果后重调价格。现 `MetricRoleContractV2` 已区分 PrimarySuperiority、NonInferiority、AbsoluteConstraint，无须再造一个所有指标都必须严格改进的 selector。若使用其现有区间门，必须忠实使用其保守端点规则，而不是声称已经实现新的 paired-difference CI。

已有 `CellEdgeCostV1` 可提供 base/upstream 实际调用、失败数、完整形状 affine-product 上界、ReLU 数量、产生特征数及 elapsed/construction 时间。所有候选训练/失败/未选中尝试的成本都要保留。它们的嵌套 wall intervals 不相加为总时间，算术单位价格也不等于实际 CPU、RSS、网络或延迟。若将来加入跨节点通信，要另外记录 bytes、序列化、排队与 deadline；不能用“一条边”或参数数目代替这些成本。

评估候选的 owner 输出应绑定完整 artifact/edge/upstream/encoder/plan/dataset 身份与实际结果。之后才能接现有 `prepare_self_evolution_selection_v1`：它要求真实 ledger membership、冻结 plan、独立 evaluator/observer、未来窗口和独立 selector 签名。一个本地 heldout 描述性 receipt 不满足这些生产前提。此切片的验收是“实际执行与测量正确、身份绑定不可替换、数据不泄漏”，不是一次小数据测试中 ReLU 恰好胜出。

## 六、如何继续到 merge / split / 自组织

不能把三个不同动作称为同一种 merge：

| 动作 | 当前可成立的条件 | 不成立的推断 |
|---|---|---|
| 统计合并 | 相同 parent、feature ABI、目标法则；完整 row ownership；SUM moments 后父 prior 只加一次 | 不能把不同教师/不同特征空间的权重均值视为等价 pooled learning |
| 结构合并/剪枝 | 显式提出 NoChange / 去边 / 共享 encoder 等候选，在独立效用和成本门下选择 | 带 ReLU 的组合通常不能精确折叠成一层线性 head；相同平均分也不证明全域等价 |
| 专家分裂 | 有可在真实推理时取得的区分变量、明确 router、每支非空支持、联合计入路由成本及组别收益 | 多复制相同 cell 或给同特征的矛盾标签分配新 ID，不能创造缺失信息 |

`CellSplitPlanV1` 当前描述 predecessor → 一个 child 的 artifact CAS、state migration、shadow、独立 selection、FinalUse、supervisor fence、CNS route cutover；基线检索仅找到测试里的 `MockOwners` 实现，模块文档明确 startup 不安装生产 port。这个 seam 不等于两个专家并存的 router。真实多分支 split 要新增 topology/router artifact 与原 authority/adoption owner 的实际接线，不能从 plan 名字推断已完成。

最小顺序是：先完成固定三路径的 heldout 执行证据；再让两个明确候选经实际 evaluator/selector 签名；最后对一个真实 route 做有监督的 shadow/canary/CAS 与 rollback。拓扑搜索应先限制候选数、深度、fan-in/out、特征 ABI、总计算/通信预算，并收取探索失败的成本。通过这个局部循环可以逐步保留有实际收益的边，删除没有收益的边；没有保证它在非平稳多用户环境中收敛到全局最优 circuit。

## 七、这一方向仍不能证明什么

更多用户只扩大可能的授权数据和资源，不保证独立信息、目标一致、所有组收益或无限可并行。固定特征下冲突标签可使所有组同时严格改进不存在；本轮已有精确反例，不应用更长训练掩盖不可行性。引入可合法取得的 router context 可能解除部分冲突，但未知任务覆盖、隐藏 teacher state、长程 credit、奖励可验证性、通信瓶颈、对抗污染和节点激励仍是独立问题。

局部 closed-form/RLS/moments 更新能省去该局部线性头的反向传播，不等于免除 representation learning，也不证明权重编辑可以替代 foundation model 预训练。现 Direct/ReLU 实际边最多证明一种受限组合接口可执行；上述 heldout 切片若通过，也只证明固定候选的执行、绑定与测量正确。形成可综合多家大模型长处的新 foundation model，仍需跨真实任务、用户群、时间和资源规模的外部证据，不能靠新的 validator、更多测试数量或一次 toy 排名声称完成。
