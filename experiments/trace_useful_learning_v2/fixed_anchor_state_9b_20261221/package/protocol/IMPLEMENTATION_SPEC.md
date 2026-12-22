# Source-aware ridge 多代续训：固定源码审计与最小实现规格

审阅者：`/root/joint_review`。日期：2026-12-21（America/New_York）。
源码基线：`TrillionniumFoundation/hepta-private-ci@02b56ee24047cbe905e05cf71282b2d5822f4233`。
性质：独立静态审查与实现规格；本审阅未运行训练、数值实验、Rust 编译/测试、安装或 Git 推送，也未修改联合 gate 工作树。

## 1. 结论

可以做合法的多代线性 readout 续训，但不能把现有两个 generation/zero-prior 检查放宽后称为完成。底层数值 learner 已支持实际父代 g 到 g+1；现在缺的是运行父模型的实际身份读回、完整继承来源、跨批次行实例去重，以及这些状态的恢复和撤回闭包。

最小数值路线选择 **MovingPriorNewUniqueRowsV2**：以实际已安装、且当前可用的父 head 为本轮 prior，仅拟合尚未被该训练谱系使用的新行实例。该路线可以保留现有 native ridge 求解器。它是明确的逐批正则目标，不是固定原始 anchor 的累计 ridge，也不提供持续质量提升、全模型 BP 替代或训练加速证明。

目前审阅面没有能把 source-aware ridge artifact 与“当前已安装 head”连起来的生产 adapter。不能用传入 manifest、普通 Cell 状态分区、publication ACK、selection digest 或 `installed: true` 补这个证据。下一项可直接实现的有界增量，是 **真实已发布父 artifact 的读取/识别 + 继承来源闭包与新行编译器**；其类型明确叫 `CurrentPublishedRidgeParentV2`，不能叫 Installed。执行多代 fit 必须等待实际运行 owner adapter 提供安装读回，或在单独授权的只读运行 owner 中真正完成安装和读回。

## 2. 固定源码与审查边界

`FIXED_SOURCE_BUNDLE.json` 保留 27 个固定 ref 文件的原字内容、Git blob SHA 与永久 URL。原字内容按 Git blob 格式重新计算 SHA，27 项全部一致。它覆盖 agentd profile/source/fit/load、neuron contract/statistics/learner/state owner、artifact pin/current reader/registry/withdrawal，以及现有 bundle、selection、split/iteration 边界。报告中的源文件名均可在该包查到确切内容与路径。

额外 `RLS_SOURCE_REFERENCES.json` 保留已发布 RLS README、独立数学审阅和实现源码。本次只读，没有重跑该诊断。已实际比对其 README 在原发布 `f070929d1e6c1dacba13ab3a16726d404ffbffad` 与本审计 ref 的内容和 blob 完全相同：`110ab174201dc3934869c17a9b7d3f95802efdea`。

GitHub 默认搜索曾返回另一个索引 ref 的 `cell_population.rs`。该文件在固定 02b56ee 实际返回 404，未纳入本审计；root 已确认其属于另一个尚未应用的三方预览。本报告不据此断言仓库所有分支都没有安装实现。

近期 restore/Circuit/learned-abstain 联合实现另有 gate。它们的实际通过结果由 research_evidence 的原始 receipt 负责；本报告不把这些结果当成多代训练证据，也不复写其冻结文件。

## 3. 实际调用链及不可删掉的检查

| 位置 | 实际合同 | 对多代的含义 |
| --- | --- | --- |
| agentd `shared_ridge_profile.rs::prior_head/contract` | 固定 generation 1，全零 action/value/U 权重及 bias；contract 的 generation/prior 与该实际 head 一致 | 不能仅令 generation 自增而继续伪装零 prior |
| `shared_ridge_source.rs::from_current` | 一个真实 Memory Replay use、一个 frozen Ledger snapshot、原 signed relations；从当前源字节构造行 | 一个源的重验不覆盖祖先所有源 |
| `shared_ridge_cell.rs::validate_initial_parent` | 实际 prior 必须等于 profile 的零 head；Parameters、DatasetIndependent、无 source datasets、无 predecessor/rollback | 此限制刻意避免丢失 trained parent 的来源，不是一个应直接删除的 bug |
| `shared_ridge_publication.rs::load_ridge` | 重新 prepare 当前源，并再次检查初始 parent、row sources、definition、encoder、完整 update input binding | 多代 cold load 也必须改为重建完整闭包，不能只改 fit |
| neuron `cell_ridge_update.rs::new/propose` | definition 必须匹配实际 prior 的 head digest、encoder、generation、feature/action；请求 g→g+1；精确输入绑定 | 数值层没有 gen1-only 限制，保留该层 checks 可复用 moving-prior 路线 |
| `head_learning_contract.rs::merge_exact/merge_permuted` | 完整 contract 相等，包括 prior 与 generation；只允许有名动作置换；sample sets 必须不相交 | 不能把两代不同 prior 的统计量直接 merge，不能默默重复累计行 |
| intelligence `CellRidgeArtifactPinV1::source_dataset_digests` | 父 manifest 全部 source datasets 与本轮 numerical snapshot 的集合并 | 现有继承能力应保留；参数 hash 不是来源替代品 |
| `CellRidgeArtifactPinV2::expected_binding` | 继续并入 row sources，要求对应 numerical snapshot，检查 64-source 上限 | 全闭包必须绑定并受限，不能只留下本轮两项源 digest |
| `cell_ridge_artifact_owner.rs::validate_parent/load/with_head` | 当前真实 registry、withdrawal、父 manifest/support、实际 payload、consumer 的 owner/storage identity | 旧 ACK 不产生当前可用模型；每次使用仍需 fresh owner 检查 |
| `registry.rs::lineage_is_eligible` | 遍历 predecessor，全祖先必须仍为 Candidate；循环/缺失均拒绝 | 祖先 quarantine/revoke 必须继续阻断后代 |

所有源对应：
[固定源码目录](https://github.com/TrillionniumFoundation/hepta-private-ci/tree/02b56ee24047cbe905e05cf71282b2d5822f4233/codex-rs)。

## 4. “已发布”“已选择”“已安装”的精确差别

`propose_cell_update` 开头就说明不修改 live weights、不 adopt candidate。其 owner snapshot 比较 definition/source frontier/writer epoch，能挡住并发变化，但不能证明该 definition 对应运行中实际安装的参数。它没有从运行 owner 读取 artifact ID、manifest、payload 或当前 head 的接口。

`CellPartitionOwnerV1::admit` 接受调用方提供的 definition，登记私有状态分区；`reset_at_frontier` 只推进 source frontier/writer epoch、清空 checkpoint，不改 definition。持久化 `CellOwnerJournalV1::initial_owner` 仍以 host 传入 specs 调用 admit，header 固定这些 definitions。重开 journal 不会自行发现新模型。

`CellParameterBundleOwnerV1::publish` 是内存组合记录的 CAS，receipt 为 DENY_ALL；它检查 shared base、clone/reinitialized component 继承和 parent，但不装载实际 tensor、不设置运行 route。它也没有专门表示“以 trained parent 为数值 prior 更新 head”的 source-aware lineage。不能把 `Reinitialized` 当成免除历史依赖的标签。

`selection.rs::record_verified_selection` 明确只写独立 selection 证据，不 activate。`load_selected_candidate` 只创建仍需 current view 的缓存 consumer。

`cell_split_owner.rs::CellSplitExecutionPortsV1` 已定义真实 artifact CAS、迁移、shadow、predecessor fence、FinalUse+CNS cutover 的责任；文件明确说 canonical Agentd startup 未安装这些生产 ports。trait 本身及其 mock 不是完成了安装。

因此，当前精确缺失的是：

1. 一个由实际运行 owner 产生的当前安装观察，绑定 principal/agent/cell、实际 generation、bundle/definition/head、artifact registry/storage identity 和当前版本/epoch。
2. 这个观察与 `load_cell_ridge_artifact_v2` 读出的确切 payload、完整 source closure 之间的交叉核验 adapter。
3. 续训前后重读同一运行 owner，并在下一代采用时执行真实 CAS/fence 的路径。普通 state snapshot 可以辅助检查，不能代替前两项。

若 root 选择先建设一个仅提供 advisory 的持久 readout runtime owner，也必须真正由它持有当前参数、切换、持久记录并读回；应明确这种安装只覆盖该服务。生产 CNS 路由/外部 effect 的切换仍须现有对应 owner 的授权边界，不能借 advisory 安装扩大权限。

## 5. 最小数值目标：moving-prior，仅新唯一行

用 C_g 表示从实际当前父 artifact 读取的、已经量化的 action 权重与 bias；z 含原固定特征与常数 bias 坐标。设 I_g 为该谱系已训练的行实例集合，N 为本轮已通过实际 owners 验证的行。先按第 6 节规则得到 Delta = N \\ I_g，然后定义：

\[
C_{g+1}^{*}=\arg\min_C\left[
\sum_{i\in\Delta}\|Cz_i-y_i\|_2^2+
\lambda\|C-C_g\|_F^2\right].
\]

lambda、feature/target units、feature/action 顺序、normalization 必须冻结。prior 用真正持久父 payload 中的 Q24 值，不能使用此前未量化的临时解。仍由现有 native solver 给出 Q24 candidate 和其现有残差/界；本规格没有改变该数值证明。

新 contract 的 prior digest 与 generation 都描述 C_g。新统计量只含 Delta，因此能原样调用 `CellHeadRidgeLearnerV1`。历史集合 I_g 只用于去重和来源闭包，不能又无声明地加到本轮 loss。

Delta 为空时，完成父/current-source 检查后返回 NoUpdate，不制造空统计量、不为了 generation 改名而发布新模型。非空 Delta 若量化后的 action 参数不变，同样遵守现有 NoUpdate；新谱系是否记录“已尝试但未改变”的行必须单独定义，不能把这些行冒充已经产生了新 artifact 的贡献。最小方案只推进成功发布并实际采用的训练谱系；exact retry 与 operation ID 仍防重复副作用。

**明确不同于累计 ridge。** 已发布 [RLS 反例 §4](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/f070929d1e6c1dacba13ab3a16726d404ffbffad/experiments/trace_useful_learning_v2/online_ridge_recurrence_20261221/README.md) 给出 lambda=1、原 anchor=0、两行 x=y=1：

| 算法 | 精确标量解 |
| --- | --- |
| 第一行、原 anchor | 1/2 |
| 两行、原 anchor | 2/3 |
| 只第二行、以第一代解为新 anchor | 3/4 |
| 两行、以第一代解为新 anchor | 5/6 |

moving-prior 可定义得正确，但有批次/顺序依赖；不能称为 fixed-anchor RLS 的等价实现。相同 head 也不决定历史 Gram/RHS，该文 §4.2 已给出同 W=1/2 的不同历史在加入同一新行后分别为 1/3 和 2/5。

## 6. 行实例身份、冲突与去重

当前 `compile_rows` 的 sample ID 由原 Decision record ID 与原 event digest 构成。它不因换了 frozen dataset 而改变，这有利于识别同一原始 Decision 的重复摄取。特征来自经关系验证的实际 Memory 字节；one-hot target 来自原 authenticated Decision，完整动作集合必须与 profile 相同。

最小 V2 维持同一可信 Ledger owner/scope、principal/agent/cell、固定坐标系；在 row index 中显式绑定这些 owner/scope 身份，不允许仅凭相同文本 record ID 跨 owner 混合。跨用户或跨 Ledger 联邦的等价事件规则另行设计，不能由一次本地去重顺带授权。

保留 `BTreeMap<RowInstanceKey, ContributionV2>`，每项至少包括原 record ID/event digest、固定 feature/target schema、实际 features/targets 的 canonical binding，以及负责该行的 source-entry 身份。

规则必须区分：

- 同一实例、同一 features/targets/语义：只计一次；在新 batch 中不再入 Delta。换 source wrapper、snapshot、artifact generation 不能制造第二个训练实例。
- 同一实例、不同 features、target、坐标含义：整个 prepare 拒绝；不能 last-write-wins、覆盖旧 row 或直接把两个值相加。
- 数值恰好相同、但确为不同原始 Decision 实例：保留两次贡献。它们是两个样本实例，不能按数值去重，也不能因此声称统计独立。
- 只有已有行的重复 batch：NoUpdate，现有 artifact/current pointer 不变。
- Dataset correction、unlearning、source revision 改变：先触发旧闭包重验失败。不能用一份新 frozen snapshot 把旧父权重里的依赖清除。

`HeadStatisticsV1` 已拒绝重复 sample，且只暴露总 moments/样本集合，不包含逐行 features/targets。V2 应先在 authenticated rows 层去重，再构造现有 statistics；不放宽其 DuplicateSample 检查。最小实现重读并重建有界历史 rows，可暂不设计可修改的统计量缓存。

## 7. 来源闭包与撤回传播

新增 `RidgeSourceClosureV2`，由实际 source/ledger/artifact 读取构建，字段私有；任何 sidecar 解码值都只能是未验证请求。每个 retained source entry 需要保留：

- 实际 Memory policy/revision/use 与原 Replay consumer、parameter target、source support；
- frozen Ledger receipt、原 Generator signed relations、Ledger/trust scope 及重新验证所需真实 owner 定位；
- profile/coordinate/objective-family 身份；
- row-instance contribution map 或可重建该 map 的原始输入；
- immediate parent artifact/manifest 与完整 parent closure 的 canonical commitment。

孩子闭包应为真实 parent 闭包与本轮所有实际依赖的 source entries 的规范并集，并绑定完整去重后的历史 row index。既要检查 digest 一致，也要重读真实 owners；参数 digest、row digest、catalog 中声称的 provenance 均不能授予访问。

最小实现选择保守继承：如果本轮某 source 提供了有贡献的新行并同时含重复行，仍完整保留其源依赖；不能利用另一份同内容来源替换父模型的旧权限。所有 source permissions、Ledger correction/unlearning、artifact withdrawals 在 prepare/fit/publish/load/predict 的适当边界前后重验；失败关闭 consumer。旧 ACK 仍只做历史 reconciliation，不恢复权限。

V1 Replay target 是精确的 opaque parameter_scope，且 profile 固定初始 prior。V2 必须明确新的目标/后代使用语义，并由真实 Memory owner 执行。不得仅因为还是同一个 Cell 就默默扩张旧 V1 grant。可从真实 owner 允许的 V2 genesis scope 建立新链；将 V1 trained parent 迁入 V2 时，需要显式核实所有继承源的目标权限，而不是重新签旧 Decision、丢旧关系或重新贴标签。

artifact manifest 继续携带完整 source union；现有 V1/V2 pin 的父 source 继承逻辑保留。每个孩子必须有真实 immediate predecessor，原 anchor 的身份另存。registry 的祖先 quarantine/revocation 继续递归阻断，withdrawal registry 检查全源集合。新 closure digest/row-index digest/objective-mode digest 进入 versioned compatibility 与 lineage binding，防 sidecar 偷删祖先。

当前 lower owner 校验孩子与 immediate parent 的 manifest 时间窗口，registry 祖先遍历检查的是状态。不要把这说成已逐一重新验证全部祖先的 manifest expiry。V2 应显式规定祖先到期政策；初版可保守重验所保留的祖先 manifests，后续若要缩减，必须另有清楚的有效性合同。

**撤回不是自动 unlearning。** moving-prior 的旧源影响已经进入 C_g；删除当前 batch 中该源的 rows 或执行一次 rank-one deletion 不能从 learned prior 中消除影响。最小合法行为是拒绝后代继续使用并 quarantine/重新构建。重新构建需从干净 anchor 和仍许可的数据开始，在独立 lineage/owner 资格中证明；不能继续挂在已撤回 parent 下而要求 registry 放行。

## 8. parent 的三方等式与防并发条件

未来 `InstalledRidgeParentV2` 只能由内部真实 adapter 构造，至少验证：

1. 运行 owner 当前安装观察的 generation、head、bundle/definition、Cell scope，与拟训练 definition 一致。
2. artifact owner 当前 registry/admission 的父 artifact、manifest/support、payload，与同一运行观察一致；实际读取并 decode bytes。
3. 该 artifact 绑定的 closure/row index，经真实 Memory 与 Ledger owners 重建后完全一致，且原始/继承来源当前仍可用。

读取三个 store 不是跨 store 原子事务。应保留单调版本/epoch 或既有 current-view witness，使用“捕获—重验—CAS/fence”序列，遇到任何变化就拒绝。若要求跨 store 线性化成功声明，还需实际共同 fence/提交 owner；不能把重复读自身当成通用原子性证明。

新行的 source frontier 与父运行状态的旧 frontier 不必相等：必须通过真实 owner 的显式 source-frontier 迁移来推进。不能直接改 request.source_frontier 让 mismatch 消失。`reset_at_frontier` 可作为原有清 checkpoint/fence 机制的一部分，但不会安装新 head，也不能替代新代 definition 的实际采用。

## 9. 选择的下一项可实际实现增量

### A. 先做真实读取与来源编译，保持 fit gate 关闭

这是在现有源码上可独立 review、可运行真实 owner 测试的较小 patch，不需要假装已有 production install port：

| 拟新增/修改文件 | 最小职责 |
| --- | --- |
| agentd `shared_ridge_rows.rs`（新） | 从 V1 compile_rows 提取不改变语义的 authenticated row 构造；保留现有完整动作集合、字节/行数、one-hot、重复 Decision 拒绝；返回真实行及其原关系绑定 |
| agentd `shared_ridge_parent.rs`（新） | 通过现有真实 load/current artifact 接口读取精确父 payload；验证 manifest、完整 V1 source；返回私有字段 `CurrentPublishedRidgeParentV2`。名字和文档明确不证明 installed |
| agentd `shared_ridge_continuation_sources.rs`（新） | 同 owner/scope 的有界 closure 重建、旧/新 row-instance 去重、冲突拒绝、Delta statistics，以及 before/after source validation |
| agentd `shared_ridge_source.rs` | 仅委托提取后的共用构造，保持 V1 行为；不删除 initial-parent/zero/generation 条件 |
| agentd 支持测试模块 | 真实 Memory/Ledger/artifact owner 的父读取、重复 wrapper、conflicting row、旧源撤回、sidecar 少祖先等用例 |

此增量交付“真实父候选与续训输入已检查”，不交付“真实父已安装/多代已经运行”。它不是只声明一个 bool，也不是空 trait/mock 被报告成功。

### B. 接真实安装 owner，再开放 MovingPriorV2

需选定真正持有当前 head 的 runtime owner，接入第 8 节三方核验。可复用现有 split/selection/fence/CNS 的适用步骤，但目前没有完整 ridge-specific 实现可直接调用。若建立新的 advisory readout runtime owner，须有实际 payload/current pointer/durable recovery/CAS，且权能明确限定。

该 adapter 完成后，新增 `fit_ridge_continuation_v2` 使用实际 installed parent + Delta statistics + 完整 closure。采用 versioned profile/restore pin/compatibility；V1 API 保持旧资格边界。artifact 候选仍 DENY_ALL，独立评价与选择、真实采用是后续不同 owner 步骤。下一轮必须从实际新 current parent 读取，而不是直接把上轮 fit 返回对象作为 parent。

### C. 当前不做的快捷改动

- 不删 `validate_initial_parent` 或把 generation==1 改为 >=1。
- 不把手工重写 generation 的零 head 当父参数。
- 不用父 head hash、manifest list、已签 ACK 代替原始来源闭包。
- 不把已发布 candidate 或 selected evidence 标成 installed。
- 不把新 source 批次与 old+new source 闭包混为一个 dataset。
- 不更改现有 native old/new learned-abstain 行为或冻结测试树。

## 10. 多代 cold restore 的必要字段与状态次序

V2 restore 需要精确保留 objective mode、实际 parent artifact/manifest、完整 closure/row index、原 fit request 与原 publication request、目标 head identity、运行安装版本的独立可信定位。sidecar 不可自带权威 current 指针或可生效的 owner/trust 自声明。

新进程必须先恢复真实 artifact/Memory/Ledger/runtime owners，再按当前 now 校验全部 source 和 parent，重新构建统计/绑定，读取已发布 head；不得 fit、publish、重新签名来“恢复”。原 request.now 与当前 now 保持分离，exact publication reconciliation 的历史语义不能被改变。

恢复模型后启动新 Circuit run，与恢复一个已经悬挂的 Circuit frame 是两项能力。已有 E2E 是前者；在内存保留 frame 后仅重开 Automation 也不是跨进程 frame 恢复。多代增量不得扩大已有实验证据范围。

## 11. 固定 original anchor + cumulative：另一条明确路线

若目标是每轮都等价于历史唯一 rows 的一次 batch ridge，应定义固定 C_0 与相同 lambda，累计 moments 只包含每个实际行实例一次：

\[
G_g=\sum_{i\in I_g}z_i z_i^T,\quad
H_g=\sum_{i\in I_g}y_i z_i^T,\quad
C_g(G_g+\lambda I)=H_g+\lambda C_0.
\]

这条路线要把三种身份分开：当前运行父 artifact、固定原始 numerical anchor、累计 authenticated source/row state。现有 learner 把 actual prior 同时用作 definition/head/generation 与正则 anchor；不能把 C_0 的 generation 改成 g 来假装与运行父相同。

安全实现需要专门 learner/pin 或显式 anchor 参数：验证实际 parent 的当前安装；对 anchor-generation contract 的累计统计求解；只替换实际 parent 的 action groups，保持未训练参数；以实际 parent 比较是否 NoUpdate；最终发布 g+1 且 immediate predecessor 为真实 parent。anchor 与 parent 两种身份、累计统计与全部源闭包都进入 binding。

可以先每轮从有界、仍许可的原始 rows 重建统计，避免早期引入可损坏的持久 inverse。已发布 RLS §4.3 证明一个有效删除的精确 denominator 可在 Q24 inverse 中变为 0；不能把 epsilon clamp、改变 lambda、忽略删除或静默减精度称为同一个目标。没有本任务新增的 finite-precision RLS 性能/稳定性资格。

## 12. 容量、迁移与实际 gate

保留当前资源边界：每个源 <=1 MiB、每 snapshot/关系/observation <=4096，统计总行数 <=65536、d<=64、a<=16；V2 需额外限制总源/总字节/祖先深度/重验成本，不能只给每个子集合限额。

artifact source union 上限仍为 64。若每代都新增互异的 numerical snapshot、Memory support、frozen dataset 三个 digest，最坏每次成功更新增加 3 项，第 21 次为 63 项，第 22 次会超界；实际取决于去重。这是明确容量范围，不应假报为漏洞或通过删旧来源“解决”。更长在线运行要另做可验证聚合/分层 lineage 合同，当前不承诺无限代。

开放多代 fit 前的最小 gate：

| 真实场景 | 必须观察到 |
| --- | --- |
| generation 1→2→3→4 | 每轮 parent 是运行 owner 实际当前安装的 payload；新进程重开后仍读到同一版本；禁止纯内存递传替代 |
| V1 published 但未安装；另一个相同参数/不同 artifact；旧 generation | 都不能生成 Installed token |
| 同一 Decision 包在重叠 snapshot/Memory wrapper 中 | Delta 只计算一次；真实不同 Decision 的相同数值保留两次 |
| 同一 row key 不同特征/目标；action/feature 重排 | 拒绝或仅走已声明的有名映射，不能默默覆盖 |
| 祖先 Memory revoke、Ledger correction/unlearning、artifact withdrawal | 后代 fit/load/predict 与 Circuit use 按当前边界关闭；缓存/旧 ACK 不恢复 |
| sidecar 删除/替换旧 closure 节点；祖先到期 | 在加载实际 owner 时拒绝；到期语义有明确预期 |
| prepare 后父 pointer/epoch 变化；并发两个候选采用 | stale parent/CAS 失败，exact retry 不重复采用 |
| ACK 丢失/崩溃、随后来源撤回 | 可以辨认历史提交，但不得据此给可用模型 |
| 空 Delta、无参数变化、边界容量 | NoUpdate/显式超限；不能伪造新训练代或 drop 来源 |
| 目标数学检查 | moving-prior 与固定-anchor oracle 分别核对；RLS 反例保证没有混用 |
| 多代接 Circuit | source closure 全链有效；learned abstain/selected-child/one-shot 保留；混代共享 encoder/generation 资格单独核实 |

实际 native/Agentd gates 由 root/research 在审后候选运行；本次没有以文档、类型定义或 fixture 模拟宣布上述 gate 通过。

## 13. 当前状态与提交建议

第一跳限制与多代缺口已用固定代码定位。现有数值解、真实 artifact 当前性与祖先撤回能力可以复用。最小实现应先完成第 9A 的真实读取/输入闭包，再选择真实运行 owner 完成 9B；只有当真实 g2 parent 安装读回、g3/g4 更新与跨进程恢复/撤回用例实际通过，才可关闭“source-aware 多代在线训练” blocker。

固定-anchor cumulative 路线有独立已发布数学/有限诊断支撑，仍缺它自己的 native 数值/owner/persistence 集成。它不应与 moving-prior V2 合并声称同一目标已完成。无论哪条路线，都还只是固定特征线性 action readout，未由此证明 foundation model 涌现、跨模型优势汇合或 useful-work 的独立质量收益。

