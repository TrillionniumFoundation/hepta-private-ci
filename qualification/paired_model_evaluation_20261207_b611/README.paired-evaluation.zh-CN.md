# 两来源派生模型与独立基线 Evaluation：真实 owner 资格记录

本片已完成真实原始来源、原训练 journal、实际 Artifact ACK 与专用数值借用的资格。成对使用 gen3 candidate 与 gen2 baseline 时，candidate 的 A/B 两份 Evaluation grant 和 baseline 的独立 A grant 缺一不可。源码封存于本地提交 `8eaf0c0dcc32545330fc50c2c5a15c54395085ea`，完整 `codex-rs` tree 为 `83dd3b041506b37a1d89699995db618337fc1698`。

**本片证明的是限定来源结构下的权限执行与拒绝行为。** 新评估输入及标签来源 C 的用途授权、独立评估管理、跨仓私有 panel／ledger 接通、完整成本真实性、用户级独立采样、女巫抵抗、全宿主回滚抵抗、模型采用、FinalUse、PoUW 和结算不在本片已闭合范围。后续真实跨仓接通在独立分支开展，未将尚在运行的新代码放入此已资格源码树。

## 变化及必要性

已有两来源 gen3 模型包含 A 的继承来源和 B 的新训练来源。原 ParentUse 或 ModelUpdate 目的不能自动产生 Evaluation 权限；candidate 的 Evaluation 权限也不能自动覆盖独立 baseline。若在已持有 A/B Current 与 metadata 借用时再次进入 A 的顶层 owner，可能重复获取同一锁。新 paired entry 因此在既有 A/B 借用内部检查第三份精确 baseline grant，重用真正的原 A verifier，避免嵌套重入。

candidate 使用原 `CellHeadEvaluationUseRequestV1` 与两个原始 registry 的专用目的。baseline 新 operation 分别为 `cell.head.baseline-evaluation.prepare.v1`、`cell.head.baseline-evaluation.execute.v1`，destination 为 `hepta.neuron.baseline-cell-evaluation.v1`。它们绑定实际已 ACK 的完整 gen3 origin、继承的完整 gen2 publication identity、原 owner、consumer、workspace、预声明 attempt、phase、phase-work、选定 CURRENT 与同一预算。公开 selector 和 JSON 仍不能构造 live entry。

公共入口最早的 `Instant` 覆盖 binding、Current／metadata 获取、数值回调及 release 后验。生产单次入口仍限制为原来的 30 秒，AuthorityClock 仍独立检查实际 grant 时间。Prepare 与 Execute 完整重入，不能把 Prepare 的 lease 当作 Execute 的许可。

baseline 数值读取从原 A 的 `CellHeadSourceSetTrainingJournalV1` 读取真实 gen2 完成物，并经专用 `CompletedCellHeadBaselineEvaluationV1` 路径恢复实际 publication、ACK、snapshot 和 payload。它重新验证：gen2 generation 为 2、唯一 gen1 predecessor、原起始 payload／binding／artifact／producer、`first_manifest`、严格 completed-use、完整 publication identity，以及同一当前 Artifact owner 的 trust、storage binding、witness、withdrawal、祖先和 CURRENT。仅比较三个 completion hash 不够；完整 ACK identity 的比较是必要条件。

candidate 与 baseline 的 dedicated shadow 都只释放有限数值借用，保留 `DENY_ALL` 和 `candidate_adopted=false`。两份模型的结果、source 后验、Artifact 后验与三份目的 grant 的后验分别返回；撤权或截止时间失败不擦除已经发生的计算记录。

## 实际测试结果及失败保留

最终 12 个 Evaluation 控制由一个 10 PASS 的运行与修正后的 2 PASS 运行覆盖，**没有声称存在一次完整 12/12 运行**。完整命令、stdout／stderr、成本、各次源码和原始 JSON 位于 `EVIDENCE.zip`；`VERIFICATION.json` 给出哈希和映射。

| 实际阶段 | 观察 | 解释 |
| --- | --- | --- |
| 原 paired 编译检查 | PASS，0 tests | 只确认接口可编译；不作为运行资格 |
| 原 clock 的首个原生运行 | 11 项：8 PASS、3 FAIL | 三项在实际 gen3 fixture 的来源 metadata deadline 失败；还未进入 Evaluation grant，不删掉这些成本与失败 |
| u64 clock 试验的初次 wrapper | 0 tests，失败 | 稀疏工作树缺 root justfile；其后一个 unsupported sparse 参数错误同样在测试前失败 |
| 修正 wrapper 后 | contracts 201/201 PASS；Evaluation 11 项中 10 PASS、1 TIMEOUT | 超时项把两次刻意等待 30 秒放入同一 60 秒测试框架窗口 |
| 把两个不同边界分开为独立测试 | 2/2 PASS；分别约 46.247 秒和 46.192 秒 | 仅修改两个测试文件；生产 30 秒和测试框架原 60 秒均不变 |
| scoped `just fix`、`just fmt` | 均 PASS | 预期文件未被 clippy 改写；格式变化逐项审读；未机械复测 |

七个 derived Evaluation 控制覆盖原目的／完整 plan-phase-work-budget 绑定、计算后撤销 lease、计算后 deadline、Prepare 后继承 A 与新 B 的独立 policy veto，以及 baseline／child Artifact withdrawal。五个 paired 控制覆盖独立 baseline 目的、只撤销 baseline grant 后保留两份实际数值结果、整个入口 deadline、错误原 gen2 journal／ACK／pins／genesis，以及 admission 等待超时后不得进入数值计算。

所有数据均为明确 authored fixture。真实 owner、journal、签名 ACK、Current、撤权和 I/O 路径并不等同于独立用户、真实线上分布或新的基础模型能力证据。

## 时钟优化的严格范围

三个 contracts 文件采用 root 已独立验证的 u64 clock 编码路径。此前源 `authority_frontier_file.rs` 与 root 的基线 SHA256 `9a91cce2663ca8e052f5f83d9b1aeae0a494ac819c3a836adf01b75719b9d885` 一致后才移植。普通 generic `create/open` 保留；本片仅将实际测试 clock floor 改为显式 `FileAuthorityFrontierStoreV1::<u64>::create_clock`，registry 和 Current 存储仍使用原 generic 路径。

此改动保留原 clock policy、整个文件读取、记录校验、单调性与 fsync，不通过截断历史或放宽 deadline 换取通过。Linux 本片重新实际运行 201 项 contracts；不把 root 的另一个宿主性能数字直接套用到本片，也不声称完整 operator 集成已经发布。编码优化提交 `17f96f587207e8f67fe647ffcf8142c7c3c8dcec` 与 paired source 提交一并保留。

## 源码、二进制与证据

源代码最终 tree 为上述 `83dd3b...`。实际测试在格式化前运行；`SOURCE_AFTER.json` 固定全部 21 个最终文件，`EVIDENCE.zip` 保留各次 tested-source、style before／fix／fmt／after、完整 diff、未纳入修改的旧文件原字节及恢复记录。格式审查只声称可读的源码差异检查，不宣称形式化编译等价。

实际测试二进制已在 ai395 原机器上另存，避免后续构建覆盖：

| 目标 | 大小 | SHA256 |
| --- | ---: | --- |
| derived Evaluation ELF | 874470672 bytes | `e92866b9fc4d45a4d1f8a7af26b5b96ba8190d298a81c0afdb48f5a1850d9066` |
| paired Evaluation ELF | 874725144 bytes | `356674e6987a115257c4147986b6002ec2ffd8106143b045c65cb506c9f2f8c8` |

公开证据 ZIP 为 1,586,408 bytes，SHA256 `5bef642d8d0361a03981ab74c80dfcd3fed9ea4ba39dcaadf7591df58444cca0`，包含 1,584 个 payload 文件和校验 manifest。它保留公开资格输出及源码，不导出私有 owner 数据库、私有 journal 或密钥，也不内嵌以上大型 ELF。完整原始宿主证据与二进制继续保留。封存、哈希与构建时间不冒充纯数值执行性能，也不是外部完整成本包络的认证。

前一 derived-only 本地提交 `0a73da43eb1348bce88bb0ed0cb2ba27232a5304` 曾两次通过原 ProfHepta gh 通道读身份，但后续只读 GitHub 请求超时，均未创建远端 branch 或 PR。此次若经已授权的 Hepta GitHub connector 投影，会明确记录新的 GitHub commit identity 并核对完整 `codex-rs` tree；不会将投影 commit SHA 假称为本地原提交。所有发布均为 draft，不合并、不部署。

## 下一接口仍须完成什么

固定 Chain 私有 retained panel 已能一次性 grade；原 conditional ledger 已能原子保留完整 cluster 与不退还的风险预算。然而旧 `NativePanelJoin.execute` 在外层 Hepta 后验返回前就可能 `complete_cluster`。后续实际接通必须由原 live owner 保留 Prepare 的随机产物与完整成员，在真实计算之前提交全部成员，在真实计算之后先持久保留结果和成本，等 candidate、baseline、全部来源、两份 Artifact 及 release 后验均通过后才调用原账本。签名 JSON 或一个新结果文件不能代替这条真实 continuation。

该后续实现必须继续单列 C 的输入／标签用途权及外部完整成本前提，并面对重复、并发、崩溃、当前撤权、换源、换 ELF 和未知 intent。完成这些工程边界也不会自动证明去中心化的统计独立性、经济可验证效用或 foundation model 的规模收益。
