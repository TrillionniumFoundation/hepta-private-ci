# V2 多父 manifest 到 V1 registry 的拒绝边界

基线：`5be885e8dd2ab7aa4e1e90c202dc28e2cdf5badb`。本说明只针对 Artifact owner 的兼容注册、相应落盘阶段和 live dataset 绑定，不声称新增通用 DAG registry 或权重遗忘。

## 原问题

`LearningArtifactManifestV2.predecessor_ids` 保留最多 64 个父身份；其 canonical preimage 和 digest 覆盖完整父集合。V1 `ArtifactManifest.predecessor_id` 只有一个 `Option<StableId>`。原转换在恰好一个父时取该父，在零个或两个以上父时一律写 None。

V1 eligibility 从 `predecessor_id` 沿链查每个祖先是否仍为 Candidate。两个以上父被写成 None 后，V1 将其视为根，不能从被丢弃的父关系传播后续 revocation。这既不是保守的 DAG 近似，也不是完整 preimage 能自动弥补的行为。

原基线红控制通过真实 `LearningArtifactOwnerService::publish`、原测试 signer/trust、实际私有目录和持久 CURRENT/ACK 复现：带两个父的 V2 manifest 得到 `Ok(ArtifactPublicationReceiptV1)`。实际 nextest summary 为 1 项运行、0 通过、1 失败、334 跳过；仓库 local profile 的两次自动尝试均在同一错误接受断言失败。这个结果属于原基线测试，不是候选通过记录。

## 部分转换的定义

设经过 V2 验证的父集合为 P。新的兼容转换 C 为：

\[
C(P)=\begin{cases}
\mathrm{None}, & |P|=0,\\
\mathrm{Some}(p), & P=\{p\},\\
\mathrm{UnsupportedCompatibilityLineage}, & |P|\ge2.
\end{cases}
\]

转换不修改原 V2 manifest、rollback predecessor、dataset/lineage 集合或 canonical bytes。对定义域内 0/1 父，生成的整个 V1 manifest 与原实现逐字段相同；原 registry 的存在性、generation、kind、objective、祖先资格检查继续执行。对 2+ 父，转换没有返回可注册的 V1 manifest，因此不能把它降格成根或任意选择一个父。

这不表示所有其他 V2 lineage 字段都进入 V1；它们仍由原完整 preimage 保管。修复保证父关系没有在 V1 兼容边界被静默丢弃。未来若实现多父 registry，需要显式新数据模型、全部父集验证和撤销闭包，不能删除此拒绝并恢复旧投影。

## Owner 的实际效果边界

| 入口 | 拒绝发生的位置 | 尚未发生的效果 |
| --- | --- | --- |
| `begin_publication` | 当前 writer/scope 检查后、创建和持久化 Prepared 前 | Prepared 文件及恢复状态 |
| `stage_compatibility_registration` | 原 registry append 参数转换时 | Register 记录及 registry 内存状态 |
| `ensure_payload_durable_inner` | 当前 writer 检查后、生成并写 payload 前 | payload、PayloadDurable phase 和 checkpoint |
| `ensure_registry_durable_inner` | 原首个 `persist_manifest_provenance` 的转换检查 | provenance、registry 文件、RegistryDurable phase |
| `ensure_witness_durable_inner` | 当前 writer 检查后 | witness、signed head、CURRENT、WitnessDurable phase |
| `acknowledge_inner` | 当前 writer 检查后 | 新 ACK phase 和 checkpoint |
| `resume_publication` | snapshot 转换成可继续操作的 transaction 前 | multi-parent 恢复继续采用 |
| `record_pft_contract` | writer 检查后、contract marker 写入前 | PFT 前置 contract marker |
| `persist_pft_sidecars` | writer 检查后、实际 shard 写入前 | PFT sidecar/shard 文件 |
| `bind_live_dataset_v1` | 原 V2 admission 和 dataset 检查后、构造 binding 前 | 可供 bounded use 的 live binding |

普通和 PFT payload wrappers 共用相同 inner 阶段。仅在最终 `persist_checkpoint` 拒绝是不够的，因为 payload、witness 或 CURRENT 可能已经被写入。因此检查放在实际效果之前，并覆盖 PFT 的两个独立前置写入口。

`ArtifactPublicationTransactionV1::begin/from_snapshot` 仍可以保留纯 rich metadata；它们不是 owner 授权或文件持久化。新的 owner 拒绝不能被这类纯内存 transaction 绕过。V1 支持的正常阶段顺序、当前 writer/lease、CURRENT head 和 withdrawal 检查均继续保留。

## 历史和撤销语义

原历史 ACK 查询以及 acknowledged terminal fast path 保持为历史事实读回；原 receipt 的 authority 为 DENY_ALL。它们不表示当前可用、重新续租、重新训练或自动采用。不能为了修复新注册，把已经发生的旧 ACK 改写成“从未发生”。

新建或继续中的 owner phase 对多父拒绝。旧多父 provenance 一旦被拿来证明一个 V1 根投影，decode/restore 会显式拒绝。已经只剩 V1 的历史记录不能凭空恢复丢失父集；现有 generic V1 eligibility 也没有自动迁移成 DAG。

只接收 V1 manifest 的低层 registry/storage API 不含 rich 父集合，本修复不会为其恢复调用者未声明的关系，也不把它们重解释为完整 DAG 或全局训练准入接口。

0/1 父路径继续使用原单父 registry：撤销祖先后，子对象本身可仍为 Candidate，但 `is_eligible` 和 `eligible_candidates` 必须排除它。此行为是使用资格撤销，不是从子模型中删除训练数据贡献。

## 验证口径

候选测试使用真实 owner/registry/private-storage API。原子性快照覆盖相对目录/文件名和文件内容；它不声称固定文件系统访问时间。直接 payload 回归验证拒绝后没有 payload/phase checkpoint；后续阶段回归从实际旧 payload fixture 开始，要求 registry/witness/ack/resume 均拒绝且 transaction snapshot 与全部 durable bytes 不变。

后续阶段测试的 transaction 是纯内存 Prepared preview；它验证入口早拒绝，不是持久 RegistryDurable/WitnessDurable checkpoint 的冷恢复实验。原子性测试先取得同一 owner 的合法原 ACK，再确认每个 2/3/64 父请求被拒、原 ACK 和全目录内容不变、被拒请求无 ACK，随后同一 owner 仍能完成新的合法发布。

`native-003-candidate` 的实际完整目标 crate summary 为 **340 passed、1 skipped，23.674 s**；7 个新增回归均有原 PASS 行。唯一原有直接跳过是仅供 fault-matrix 子进程使用的 `owner_host_process_fault_worker`。后续 `just fix` 和 `just fmt` 分别退出 0；fix 未改变源码，fmt 仅格式变化，经完整差异复核后保管最终八文件身份，未在 fix/fmt 后重跑测试。

所有 native 运行、失败、源前后 hash、完整 stdout/stderr、fix/fmt 及发布身份分别记录，不把外层 runner exit 0 当作内部测试通过，不把自动重试算作新的独立样本，不把历史资格计入本轮。最终通过数量以实际 nextest 原始 summary 为准。
