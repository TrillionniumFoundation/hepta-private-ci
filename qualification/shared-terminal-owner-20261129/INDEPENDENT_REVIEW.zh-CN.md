# Shared terminal publication bridge：冻结版本独立复核

## 结论

在下列精确冻结源码和已执行测试范围内，**未发现新的阻断性缺陷**。初审发现的「已 ACK 后来源撤回遮断历史对账」已经通过独立的只读恢复接口修复；随后识别的「首次加载可更换合法 owner 信任/存储上下文」也已通过发布时固定身份、加载时比较身份修复。

这份复核确认的是组件之间的授权、产物身份和恢复边界。它不等于完整 Agentd 守护进程资格、真正的跨用户接入、学习收益、Adopt、FinalUse 或结算闭环。

## 精确身份与证据

- Canonical upstream base：`5a56dcd08da438ee17a79e60ba2001e04d3f7db6`。
- 冻结的本地 bridge projection commit：`e64d32b91258a02a159b96c3ff1739c11d5be0de`。这是独立源码投影历史，不是 upstream ancestry。
- Bridge patch SHA256：`0de25a5dbe0326f76821112d0e0a04063c2d4a3d08dda3b8e6e19c99c7c94f57`。
- `shared_terminal_cell.rs` SHA256：`2b4fbf2e50b81a9831415e47dd2b59888266298bca1c3c1b7e15f450ac907d77`。
- `shared_terminal_publication.rs` SHA256：`0dfbf2a359f142471d6c4de07a59033e4eec609c5dcb87e981cfaf8b78895512`。
- 依赖的 `owner_service.rs` SHA256：`548590651465f2b307579a362d81d102e064c570e9ae2bccf655fcba0ac547d7`。

Reviewer 独立读取了完整相关实现、集成测试、fixture、owner 恢复代码和 pinned reader；将七份本地源码逐一计算 SHA256，与 ROG 实际测试记录比较，全部相同。ROG scoped `just fix` 和本地 `just fmt` 之后的七份源码仍逐字节相同。准确副本保存在 `reviewed-source-v3/`；全部身份在 `reviewed-source-v3-identities.json`，原作者的最终身份和资格记录也保留在本目录。

ROG 的实际命令为：

```sh
just test -p codex-hepta-agentd --test terminal_cell_owner --locked --offline
```

实际 nextest 结果：**2 passed，1 个既有 ignored profile 跳过**。两个运行的测试分别是 `real_owner_decision_outcome_freeze_fit_registry_reload_and_withdrawal` 和 `clean_agent_recall_replay_training_load_and_source_withdrawal`。完整日志的 SHA256 为 `98efc4f4fe1be3779d99e0e8b784648b23313397f6871c2fc2816611acd7c941`，与结果 JSON 一致；远端进程记录确认 succeeded、exit 0、完整持久输出。

另有 artifact owner 的 **123 passed、1 个原有 ignored** 单元测试。该次测试的 owner 源比最终版本少一个纯转发的 `trust_digest` getter，资格记录明确说明这一点。完整最终版本随后经成功 Clippy 编译，并进入上述 ROG 真实组件集成测试；本复核没有把较早的 123 项日志冒充最终同字节日志。

## 已闭合的两项缺陷

### 1. 来源撤回后仍可诚实恢复同一历史 ACK

`publish` 先执行无副作用的 `PreparedTerminalPublicationV1::prepare`，核对 candidate、payload、完整 manifest、dataset 和 source-use lineage，然后检查当前 Replay/source 和 ledger。

来源失效时，它只调用 `acknowledged_publication_receipt(&request)`。该接口使用 `&self`，不进入 `publish`，不推进 Prepared，不重写 payload、registry、CURRENT 或 checkpoint，不清除恢复 fence，也不创建新 operation。它会核对完整原请求和 checkpoint，要求已有阶段确为 Acknowledged，并按原 acknowledged time 认证原签名、witness 和 registry/storage binding。

找到历史 ACK 时，adapter 返回带原 receipt 的 `PublicationAcknowledgedSourceUnavailable` 错误；没有返回 `PublishedSharedTerminalCandidateV1` 或可用模型句柄。未知 operation 只返回来源错误。真实 Memory 来源修订后，集成测试验证同请求恢复原 receipt、owner status 不变；未知 operation 没有 ACK，status 同样不变。

artifact owner 的独立测试进一步比较 transactions、payloads、registries、heads 四类目录的完整字节映射，验证 expiry 和 shutdown 之后的历史读取不改数据或状态；无记录和非 ACK 阶段不产生终态 receipt，payload/head/manifest 漂移均拒绝。

`prepare` 在原 admitted_at 验证 manifest 是为了允许历史读取。新发布仍经过当前来源检查、当前 signed head 认证以及使用 request.now 的原 transaction admission/preview，因此没有把历史恢复语义扩大成过期的新发布许可。

### 2. 首次 load 固定原 publication owner

`PreparedTerminalPublicationV1::publish` 在真实 owner 发布前记录原 signed head 的 storage binding 和 owner 的既有认证 trust digest。它不会为取得这些值增加一次 ACK 后的 CURRENT I/O 失败窗口。

`PublishedTerminalArtifactV1::load` 在读取并构造缓存之前，要求当前 receipt binding 和 trust digest 都与发布时相同。测试分别构造了另一合法 storage binding，以及同 storage binding 但改变合法 signer epoch 上界的另一 trust 配置。两个 owner 都真实发布了相同 registry history 和 payload；两个替代 owner 在首 load 均被 `Binding("publication owner")` 拒绝。

这些测试不是用无效签名制造普通失败，确实覆盖了两个独立合法 owner 上下文之间的替换。

## 其他已核对的边界

| 边界 | 冻结实现和验证 |
| --- | --- |
| Candidate 来源 | Candidate 字段私有，构造来自真实 Replay source read、受限 dataset freeze/read/fit，所有 authenticated decisions 要求同一精确 source support。相同文字、不同 source 身份不能互换。 |
| Payload 与 manifest | 实际重新编码的 candidate 字节必须等于 request payload；bytes digest、size、artifact ID、Policy kind、generation、producer、objective、profile 和单一 dataset 都必须匹配。 |
| Replay lineage | 完整 source-use digest 绑定 policy ID、policy revision 和 source support；manifest 必须保留该 digest 及 artifact/sensor/profile 承诺。缺少绑定不能只靠一份自洽的外部 manifest 绕过。 |
| Registry 投影 | V1 compatibility registry 的 support 是完整 V2 manifest digest；没有把 dataset digest 当成 manifest digest。published load 检查完整投影和原 ACK head 在当前链中。 |
| 首 load | 先检查真实当前 Replay/dataset，再获取 owner 的认证 CURRENT；读取实际 snapshot/payload 后再次检查来源。模型 pin 保留确切 payload、artifact、dataset、sensor、objective、profile、generation。 |
| 后续 predict | 每次重新检查真实来源、dataset 和 owner CURRENT。原 trust 不可变化；`RevalidatingCandidate` 继续检查 storage binding、单调链前缀、完整 manifest、资格和撤回。 |
| 失败后的缓存 | 来源或 CURRENT 读取失败主动清空缓存；内部 predict 在检查前 take 缓存，拒绝或 unwind 不自动重开。集成测试破坏 CURRENT 后恢复原文件，旧 handle 仍不可用。 |
| 来源撤回 | Memory correction 后，即便 artifact registry 仍认为产物 eligible，已加载 published model 的下一次使用仍失败。来源约束没有被 registry 资格替代。 |

## 真实组件和测试环境的区别

集成使用实际 `CognitiveStore::open`、`LedgerWriter`、`LearningArtifactOwnerService::open`、真实签名校验和实际持久化文件。没有用 mock artifact owner 替换验证逻辑。fixture 的签名密钥、内容和任务则明确是测试数据，不为产品授予任何 authority。

验证 workspace 使用 generated facade 引入两个实际 shared-terminal 模块及其真实依赖，并运行原集成测试。facade 排除了完整 `hepta-agentd` 的 app/runtime。日志和 `bridge-validation-record.json` 明确标注此范围。因此可确认组件接线已通过；不能据此宣称整个后台服务已实际启动、连续接收外部用户轨迹、完成独立用户采纳或产生支付效果。

## 仍需保留的产品边界

1. `predict_published` 返回的是只读数值预测，不授予选择、Adopt、FinalUse 或外部执行权限。真正的效果边界仍必须核对当前 authority 和 source dependency。
2. V2 manifest 绑定的是声明；training-code、runtime、device、schema、normalization 字段不在这个 adapter 内被测量认证。测试中相应值也是明确的 fixture digest。
3. Generic artifact reader 不会因一个 lineage digest 自动理解 Memory Replay grant。后续调用方不能丢掉 adapter 的实际源依赖检查后改走裸 registry 路径。
4. 重开 artifact owner 的测试保留了内存中的 candidate/publication handle，尚不是整个 Agent 冷启动后仅依靠持久数据重建全部 Replay/dataset/publication/trust 关系。
5. 独立读取与预测之间没有全局分布式权限锁。原 pinned reader 文档已经要求宿主在实际外部效果边界串行化 view publication 和 use；本组件没有放宽这一责任。

本 reviewer 没有修改作者源码，也没有重复运行已完成的 Rust 测试。结论基于上述精确源码、独立身份核对、已执行日志和其对应的测试断言。
