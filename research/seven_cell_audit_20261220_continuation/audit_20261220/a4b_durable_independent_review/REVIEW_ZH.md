# A4b Stage3 独立审阅：受控 temporal attempt 的原 Store 持久化与冷恢复

## 结论

**PASS_LIMITED_CONTROLLED_DURABLE_QUALIFICATION。** 本次在固定源码、实际日志和保留原字节上，确认受控来源的 scalar-credit attempt 已形成有限闭环：完整材料冻结、原权限管理者复核、唯一 live permit、实际 A3/A2 调用、既有两帧 Store 写入，以及独立进程的历史数据回读。未发现需要阻断该有限切片整合的功能问题。

通过范围限于当前九个受控案例及已审代码路径。生产 Memory/用户权限、真实 CellPartitionOwner 轨迹来源、候选采用、EVAL/selection、收益和 RSI 仍 OPEN。此报告只新增独立只读核验，未运行 Rust 测试、credit、拟合、native kernel 或新的候选生成。

## 固定对象与独立核验

| 对象 | 固定标识 |
|---|---|
| 执行前合同提交 | `0a2dfd1d422bca5501b059b6b3680118d16cd133` |
| 前置 completion 切片提交 | `946da28489353c42f9a648b421bcff27042aa51d` |
| 前置 temporal 源码树 | `969fdc90ae471bc683dc6da51662e40b03c24e30` |
| 最终 20 文件 temporal 源码树 | `7a7f2468dd72784baacee4fbf852377dd84094ec` |
| 最终 45 文件证据树 | `1b4cf011c112362bc4d58380fcc86651c42f709c` |
| PROVENANCE Git blob | `87a0cae61d3eebf310311dd011682d0f9e9f63cf` |
| PROVENANCE SHA-256 | `d91905b15818131b1ce4c76f9837715b53a9d3d57d6d98deaacbc3495c7751a1` |
| 404 文件归档 Git blob | `3273f2e80b78f950024785214c7354a331cb0658` |
| 归档 SHA-256 | `e1bc3f4dc4eca1732b93c6beed7617ebaff459761528f0529004fdff2a49406a` |

[固定执行合同](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/0a2dfd1d422bca5501b059b6b3680118d16cd133/research/seven_cell_audit_20261220_continuation/rust_temporal_credit_durable/EXECUTION_CONTRACT_ZH.md)和[前置 completion 切片](https://github.com/TrillionniumFoundation/hepta-private-ci/tree/946da28489353c42f9a648b421bcff27042aa51d/research/seven_cell_audit_20261220_continuation/rust_temporal_credit_durable)确定此次增量的起点。最终 Git PROVENANCE、README 和 training_run.rs 已直接读回，并与 ROG 对应字节一致。

独立核验进程为 `1a296c4e82e-d253-22bc`，exit 0。核验读取 1,117 个不同文件，结束时所有读取文件的 SHA-256 均与首次读取一致；实际核验用时约 0.148 秒，仅作为审计进程记录，不构成性能基准。没有向作者源码、测试输出或 retained 目录写入。

检查覆盖：

- 三个实际执行阶段的源码快照重建、日志原字节、输入清单与退出码。
- 相对前置 completion 切片的 316 个原产品、A2/A3、材料及环境输入逐字不变。
- 十个改动源文件的 preformat、final、声明 Git blob 与实际文件一致；九个为新增文件，lib.rs 仅新增注册。
- 45 个交付文件、404 个原 retained 文件，以及 tar 中全部 404 个常规成员逐字一致。
- 九个原 journal/witness、18 个阶段快照、完整 admission 材料、实际 completion 与候选 payload 的对应关系。

## 实际执行与成本口径

| 阶段 | 源码输入数 | 原执行结果 | 本阶段 credit | 原执行 wall 秒 |
|---|---:|---|---:|---:|
| durable_round1 | 325 | 两处预算所有权编译错误，exit 101，未执行测试 | 0 | 10.647527 |
| durable_round2 | 325 | 6 passed，9 个受控案例；7 个其他测试被筛除 | 4 | 2.909561 |
| cold_round1 | 326 | 独立进程 1 passed；13 个其他测试被筛除 | 新增 0 | 0.819216 |

首轮为 `o.budget` 非 Copy 移动和 fixture budget 使用后的再次使用错误。修订只增加一次借用与一次 clone；失败源码、日志及两行差分均保留。新增 cold probe 后只执行该 probe，没有再次执行原六项 live 测试。

四次 credit 分别来自 Candidate、NoUpdate、FutureFeedback 和 completion lost-ACK 案例。冷读日志中的四个 `Some(1)` 是这四个历史事实。18 个快照中存在同一次 attempt 的重复保存，不能把快照数或回读次数累计为额外 credit。

冷读的零新增 credit 由限定 probe 无 Fixture、learner、authority 创建和无 credit/propose 调用的代码路径，以及精确测试筛选共同支持。它不是额外的进程级全局插桩计数。旧 raw 字节兼容与旧 17 gates 属于此前证据，本次没有重新执行或重新计数。

本轮环境为 **Rust/cargo 1.100.0、just 1.58.0**，使用 A4 系列隔离锁及自定义 `just → cargo test --offline --locked`。它与原仓 Rust 1.96、原锁和原 nextest 配方的组合资格分开。记录的 wall/CPU/RSS 包含宿主编译、owner、codec 和 I/O 成本；A2 数值预算不覆盖整链硬时限或内存隔离。

## 来源、权限、计算与写盘接线

1. **冻结真实已接纳材料。** Controlled Fixture 通过真实 ArtifactOwnerService 发布三种工件，文件回读并 append bundle；A3 验证实际 head payload，严格解码 HEPTACH1。九个冻结 payload 与各自保留的实际发布 head 文件逐字相同。bundle owner head、registry receipt、semantic head、payload digest 和声明 source frontier 保持各自含义。

2. **审核完整用途。** 新的 `TemporalCreditAuthorizationOwnerV1` 使用完整材料与 owner/budget 描述。受控管理员在签发本地 policy 前，比较自己创建的 rows、payload、contract、参数坐标、scope、bundle 和 manifest。source-use 与 model-update 是分别观察的许可，保存观察不能作为新许可。该研究 trait 不等于原 raw/ridge 私有 use carrier 已完成生产迁移。

3. **持久 admission 后才返回 live permit。** `create` 检查原始新空文件及空 witness；`admit` 在原 append 前消耗本 handle 的接纳机会。只有 append/witness ACK 成功后才返回不可 Clone、不可序列化且字段受限的 permit。冷 `open` 即使读取 Empty 也不能接纳，`recover` 不恢复许可。

4. **执行前重新核验，保存原计算事实。** `run(self)` 消耗 permit，重读 source-use，再进入 model owner 的当前 consume 闭包。闭包内再次调用真实 A3，将实际 source receipt 和完整材料与冻结值比较后，调用原 A2 propose。完成记录直接取原 port.attempt 和候选 payload；没有用冷解码或重新计算来补造候选。

5. **A3 返回后写盘。** A3 的 CURRENT 回调内只有有界本地计算；返回后才在 model consume 闭包内经原 Store append completion。若实际 attempt 已产生，后续失败仍携带它；若尚无 attempt，则保持 Unknown 与原错误，不能补造完成记录。model/source/proposal 入口次数仅描述本次运行。

上述顺序核验没有提供跨 owner 原子撤销、跨进程 lease 或采用事务。原始唯一文件路由、独立 witness scope、目录持久化和 adapter 的真实权限实现仍是宿主合同。

## 九个案例与 Unknown 语义

| 案例 | 原 journal 最终帧数 | 回读状态／结果 | 历史 credit 记录 |
|---|---:|---|---|
| candidate | 2 | Completed，原 Candidate 与 213 字节候选 | 1 |
| no-update | 2 | Completed，原 NoUpdate，无候选 | 1 |
| credit-error | 2 | Completed，原 FutureFeedback／InvalidInput，无候选 | 1 |
| precheck-source | 1 | AdmittedUnknown，原 SourceUseDenied | 未知；本次 model/source/proposal 为 0/0/0 |
| precheck-model | 1 | AdmittedUnknown，原 ModelUpdateDenied | 未知；本次 0/0/0 |
| precheck-current | 1 | AdmittedUnknown，原 ManifestTimeWindow | 未知；本次 1/0/0 |
| admission-ack | 1 | CommitUncertain 后恢复同一 AdmittedUnknown | 未知；本次未返回 permit，consumer entry 为 0 |
| completion-ack | 2 | CommitUncertain 后恢复同一原 Completed | 原始 1，恢复不追加 |
| cold-empty | 0 | Empty；冷 API 不接纳 | 无完成记录；本次授权读取为 0 |

**precheck-current 的实际拒绝位置已经明确。** 原 `CURRENT_RUN_OBSERVATION.json` 是 `Source(Manifest(ManifestTimeWindow))`，在 A3 的 manifest gate 返回，尚未进入 CURRENT view/cache 和 payload consumer。因此此案例不能单独证明 signed CURRENT/cache 过期分支已运行。作者最终 README 已按此修订；没有为了扩张覆盖而新增实验。

三个前置拒绝案例的本次 proposal entry 为 0，可以说明本次明确未进入 propose；这不把任何冷 `AdmittedUnknown` 解释成历史零调用。admission lost-ACK 案例的“未返回 permit”同样不改变 Unknown 的历史语义。

completion lost-ACK 在失败值中保存了实际原 attempt，entry 为 1/1/1，原 credit 为 1。恢复前后 journal/witness 与其原 uncertain 快照逐字相同，完成记录和候选字节完全一致。该结果支持既有原文件的有限 ACK 恢复路径，未覆盖任意崩溃位置、任意磁盘故障或所有 owner interleaving。

## 原字节与独立进程冷恢复

归档为 95,474 字节，包含 404 个实际文件；逐成员核对大小、SHA-256、路径集合和原文件内容全部相同。没有解压覆盖作者目录，也没有执行归档内容。

保留数据包含九个原 journal/witness、各阶段快照、canonical admission/material/completion、原 candidate、实际受控 policy、本次失败观察，以及真实产品发布的历史 source artifacts。独立核验确认 admission 中保存的材料就是对应 frozen-material 原字节；source/model 观察绑定同一完整 use digest，并分别使用声明 source frontier 和 semantic head frontier。

独立 cold 进程没有原 live Fixture、A2 port 或 authority 对象，只解码保存材料并打开原数据 Store。它将回读的 canonical admission/completion/payload 与原快照逐字比较。原 404 个输入前后不变，四个完成记录仍各自保留一次历史 credit，其余状态维持 None。

“data-only”指没有 live permit 或 learner 计算能力；原 Store 的 open/recover 在一般情况下仍可能进行存储初始化或恢复工作。本轮九个已保留原文件的字节确实未变，不能据此把所有 cold API 描述成操作系统层面的只读 I/O。保留的 source-artifacts 副本也不转移原 owner、文件锁或权限。

## 格式化与源码资格

十个改动源文件合计新增 1,405 行、删除 0 行；其中九个新文件加 lib.rs 的 17 行注册，最大改动文件为 257 行。这里仅描述该切片的改动，不声称仓库所有文件满足统一行数门槛；Stage1 已记录的旧 lib.rs 受控例外仍按原说明保留。

最终 `just fmt` 的退出码为 0。全部十个文件的最终字节与实际测试时的 preformat 字节不同，因此最终 manifest 明确 `tested_as_this_whole_snapshot=false`，格式化后没有重跑本切片。原始 325 输入 live 快照、326 输入 cold 快照及最终 326 输入快照分别封存。未改动的 316 个前置输入逐字一致。

| 最终关键源文件 | Git blob |
|---|---|
| training_types.rs | `b3ae6657c7f261c3481f561661f8f3080bfe78b2` |
| training_wire.rs | `4ab5a13ab66143272dcef27aa0ce63a9c7b09bb9` |
| training_profile.rs | `239960a044266f27309a0ce08dff764237f30cef` |
| training.rs | `5de0e3cab816c67f5f62bfb1c6fede32e4d393bf` |
| training_run.rs | `7493842baf769628ada2d179bb6816d66947c801` |

完整十文件最终 SHA-256、Git 对象和 preformat 对应关系见 PROVENANCE 与本报告的 REFERENCE_INPUTS。后续原仓 Rust 1.96/原锁组合测试必须保留为独立执行记录，不能回写本轮历史资格。

## 尚待闭合的边界

- **真实数据与生产权限。** ControlledQualificationAuthority 只覆盖管理员自己创建的受控输入。真实 CellPartitionOwner 轨迹、来源处理与 replay 权限、用户 model-update 权限、生产适配器仍待接线。早先材料读取本身也需要既有处理权限，后来 admit 无法追溯授权。
- **采用与持续运行。** 当前持久保存的是 attempt/candidate。真实选择、EVAL、部署、回滚、下次请求使用新状态及收益检测没有因本切片自动闭合。
- **原子性与可信实现。** source/model 顺序观察及后续持久化不构成跨 owner 原子事务。profile 的纯 transition 和 authority 的 consume 语义是受信实现合同，不是隔离任意第三方实现的证明。
- **覆盖范围。** 本阶段四个实际 attempt 均调用 credit 一次。尚无新增的 pre-attempt A2 拒绝案例或 computed 零 credit deadline 案例；completion codec 的旧边界检查不能被重新计为 Stage3 执行覆盖。
- **预算与环境。** A2 数值预算与宿主处理成本分开；本切片隔离环境资格与原 monorepo 资格分开。最终格式化版本未在该执行记录中重测。
- **方法收益。** 持久化与冷恢复证明功能接线及记录一致性，不提供泛化、抗遗忘、训练提升或 RSI 的新证据。

## 独立报告复查材料

独立工作目录为 `/home/qian-qi/hepta-seven-cell-4f93-a4b-durable-independent-review-v1`。以下对象由独立 reviewer 创建，仅上传 Git blob，未更新任何 ref。

| 文件 | Git blob | SHA-256 |
|---|---|---|
| REVIEW_RESULT.json | `2a0189c32210ba9d2dd458ddfbce223457a34740` | `a116ca827e841bc0eb7a5eee9a32417d6ded2d8d95c0177650f81cd1f77cc67a` |
| CHECK.py | `f0b842781731ba934286bf58ec2668e75914fa5c` | `7020a63a22c08f7c9255d9c4a502a29461f3be6f1c41fc195b32eb69e75b1f3d` |
| REFERENCE_INPUTS.json | `fe9c56cd4c985b375ee392775a94a916a75b398c` | `bf334a3a6f4db9639aaf23b99e7a05ee37d353e3c50f746b25bccd5bec019598` |

CHECK.py 只读取作者的固定源码、原执行日志、retained 文件及归档，在独立目录写出核验结果。结果包含各案例、原阶段成本、精确源/结果 pins、核验类别以及全部读取输入前后未变的结论。
