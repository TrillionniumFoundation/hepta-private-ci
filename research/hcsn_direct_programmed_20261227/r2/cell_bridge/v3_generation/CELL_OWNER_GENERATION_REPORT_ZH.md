# 真实 CellOwner 跨 publication generation 的交接

## 已完成的边界

本阶段把冻结的 v2 provider 接到真实 canonical CellOwner 的跨版本生命周期：成本权重 adopt 后 publication generation 从 1 变为 2，rollback 后再前进到 3。每次接管都创建独立的新 owner 和新日志；旧 owner 的已提交结果继续通过 canonical 只读接口精确回放。实际 provider 的后验、事件计数、内部时间、对数证据及已发生的精确成本账本保持不变。

最终资格执行通过六组检查，共有 **8 次真实 provider 推理、7 次 canonical Cell 提交**。另一次推理在实际进程退出 73 后保留 pending admission，用来验证不可绕过的交接阻断。两个发布交接场景分别实际退出 74 和 75，并由新进程读取原始发布记录后完成接管，未重复发布参数。

这些结果关闭的是本地、合作调用者通过同一个宿主操作时的具体生命周期边界。没有更改 canonical Rust crate，没有注册产品 provider，没有建立远程调用者身份认证；它也不代表 0.1B/0.5B/1B 稠密 stem 已接入此运行路径。

## 使用的真实接口

三个完整 canonical crate 的 218 个文件来自 `a09f6a410113eea200c5d4651d1c61d8dc7e0fea`，构建前逐文件验证身份。宿主复用冻结 v2 的 `NeuronInferenceControlPort`、`SharedEncoderOwnerV1` 和 `CellHeadV1`，没有用重定义 trait 或复制类型声明替代实际库。

`CellOwnerJournalV1` 的 admission table 明确冻结 definition、初始 source frontier 和 writer epoch。现有 API 不迁移该表。`reset_at_frontier` 只重置 temporal checkpoint，并在已有 pending admission 时返回 `InferencePending`，不能用来更换 bundle。

旧 owner 的读取使用实际 `CellOwnerJournalReadbackV1::open`，并提供原来的 `FileAnchorWitnessStore`、完整 partition specs、generation 和 source frontier。该类型在完整且已见证的日志上提供 `snapshot`、`lookup` 和 `pending_inference`；不创建、修复或执行模型。宿主以只读文件描述符打开旧日志和 witness，且在读取前后核对文件字节摘要。

新 generation 的 owner 有独立目录、独立日志和 witness、递增 writer epoch，以及重新绑定 generation 的 definition/head。**旧 sparse checkpoint 不转移。** 新 owner 的 sparse checkpoint 从空开始；跨版本保留的历史状态来自 provider 的持久化后验和成本账本。这两个状态层不能混称为同一次 checkpoint migration。

## 实际资格结果

| 检查 | 实测结果 |
|---|---|
| generation 1→2→3 | 成本 adopt、live 使用、成本 rollback、live 使用均经过真实 canonical Cell 推理与提交 |
| 旧结果回放 | generation 1、2、3 的原始 receipt 逐字段相等；回放不产生 provider 推理 |
| 原 owner 强行换绑定 | 更换 generation 被原 witness 拒绝；更换 encoder/definition 或 source frontier 被原日志拒绝；旧文件字节不变 |
| 旧 admission pending | adopt、rollback、reset 和更换 generation 的重开均被阻断，不创建 successor，不改变 provider 状态 |
| 发布后退出 74 | 参数已发布，但 active manifest 尚未切换；新进程按完整原请求只读查回发布记录，完成接管；旧结果在交接期间仍可回放 |
| successor 初始化后退出 75 | 原始 successor 日志保持 pristine；冷恢复重开同一 successor，文件字节不变，再启用新 owner，未重复发布 |
| 发布前拒绝 | 无效 adopt 不产生新 journal event；在原 provider head 和旧 owner 完全未变的条件下，显式 reconcile 撤销未发布意图 |
| 已完成 handoff 重试 | 返回同一份原始交接记录；相同 request ID 但 payload 变化被拒绝 |
| 来源与受保护状态 | 修改来源契约、或修改 protected digest 的数据库副本均被实际 provider restore 拒绝；原数据库保持不变 |

主测试流使用同一 live posterior，通过独立标量 Bayes 更新核对后续状态。原成本模型对一次 hold 的已发生成本为 `0.019999998807907107`；编辑后的下一次 hold 成本为 `0.07999999523162843`。账本用实际 FP64 成本的精确有理数表示相加，旧历史没有按新价格重新计价。Rollback 后新的 hold 再按原成本计费，同时保留编辑期已经发生的成本。

最终 provider journal 记录为：4 个 initialize、8 个 encode、3 个 propose_cost、3 个 adopt、1 个 rollback。这个计数来自实际 SQLite event 表；没有把初始化、权重编辑或回放计为模型推理。

## 持久化交接协议

宿主通过本地独占文件锁串行化自己的调用。正常交接先读取旧 owner 的真实只读状态，确认没有 pending admission，再持久化交接意图。参数发布使用同进程内的 SQLite 事务；之后验证原始来源契约、受保护事件/预测权重、live posterior、事件计数、时间与证据、历史精确成本完全未变。只有新 owner 初始化成功、交接记录落盘之后，active manifest 才切换到 successor。

交接尚未完成时，普通新推理被阻断。恢复在 SQLite `mode=ro` 下查询原 request ID，核对完整 request wrapper、request digest、record digest、scope、revision，以及当前 provider head 和 state。它不调用缺失的 mutation。若原始发布已经存在，则完成原交接；若发布不存在，只在同一宿主同步 SQLite 操作已返回或退出、provider 与旧 owner 完全未变时撤销未发布意图。该“缺失后撤销”规则不适用于模型推理，也不适用于存在远程延迟提交的发布服务。

交接记录保存旧 owner 配置和文件摘要、新 owner 初始化结果、前后 provider head、受保护状态摘要和原 publication request。它是本地宿主保存的审计记录，不是签名、权限凭证或对外身份认证。

## 发现并保留的失败

首次 native 编译暴露了 fixture 拆分时的两个机械性可见性错误，已在真实执行前修复，错误输出保留。首轮实际资格执行走通了 1→2→3、旧结果回放和 pending 阻断，但在 cold publication reconcile 处失败：`Journal.transact` 实际保存的是 `{payload: mutation, expected_revision, expected_generation}` 完整 wrapper，初稿错误地比较了内层 mutation 的 digest。修复后明确核对完整 wrapper，并把它绑定到当前 provider head。首轮失败目录和当时源码字节均保留，没有将它计为通过。

第二轮通过后，独立审阅指出 successor 已初始化但 active manifest 尚未发布的窗口仍只有源码分析。最终轮增加真实退出 75，验证该窗口的 cold reopen，并将内部 `_finish` 明确限制在宿主持锁调用中；同时补上已完成 handoff 的精确重试。

## 格式、构建和证据身份

使用原仓库命令 `just fmt --base 143a05e75e0c2bc3bb2b7d23196316dff5968eb0`，退出码为 0。格式化后的 Rust 源码重新编译，再运行上述资格。冻结 v1 文件在该 gate 前后不变；打包时再次核对冻结 v2 的全部六个源码文件身份。

最终另将冻结的 `r2/knowledge/portability/` 五个 Python 文件纳入原仓库 formatter 的变更范围，再运行同一命令，退出码为 0。原 formatter 对该 tools 路径没有配置 Python owning group，故记录为零个 Python formatter group，不能描述成这些 Python 文件接受了未配置的格式化。五个文件和 v1/v3 受观察 Rust 文件的前后字节摘要完全相同；详见 `FINAL_FORMAT_GATE.json`。此次 gate 没有改变已资格源码，因此没有重复运行不必要的资格测试。

最终 native executable SHA256 为 `49abbabffa503a63f0f6988a8529acafaa11e82cb21a3c7be08c5a30b3f1b9ed`。最终执行 job 为 `1a2ba5f2703-49c7-2827`，authoritative status 为 succeeded、exit 0、output complete 且 durable。

`BUILD_RECEIPT.json`、`FORMAT_GATE.json`、`canonical_sources.json`、`Cargo.lock` 和最终 `QUALIFICATION.json` 保留源码及构建身份。真实 owner/witness 二进制、每次 native 调用的配置与 stdout/stderr、执行测量记录、交接记录和 SQLite 快照一并归档。SQLite 以 gzip 保存，`SQLITE_SNAPSHOTS.json` 同时记录压缩前后摘要。旧源码快照追加 `.txt` 后缀，避免后续格式化改变已冻结证据字节。

## 仍然明确未覆盖的边界

当前 coordinator 只协调遵守同一宿主锁的本地调用者；没有阻止拥有同一操作系统账户的进程绕过宿主直接操作 provider 或文件。产品 artifacts owner、源使用许可、外部 identity 和 FinalUse 接入仍需独立实现。

该验证在同一 Linux boot 的单调时钟 epoch 内进行；没有证明跨重启时钟迁移。只有受保护物理模型不变的成本编辑可保留 provider state；变更物理矩阵、观察律、state schema 或特征维度需要独立迁移与重新资格。该 v3 仍使用冻结 v2 的九特征已知规律 provider，未宣称新的 artifact provider、稠密 stem 或 HIA 后端已替换这条路径。

尚未穷举所有文件系统故障和每个 fsync 边界，也没有关闭 v2 中“provider 已提交、宿主执行测量记录尚未 durable”时缺失原始测量的窗口。校准仍是明确的集成 fixture，预测向量为显式零参照，完整 native allocation 覆盖未宣称通过。`all_crash_gaps_closed`、产品注册及 lifecycle authentication 在机器可读结果中均保持 false。
