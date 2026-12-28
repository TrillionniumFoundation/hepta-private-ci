# P2：严格 dual 完成记录到原 Artifact owner 的独立发布目的

基线 P1 代码 `535d1d270ff5ba9733e72b651301daac044b8bde`，codex-rs `7fa14fba4354d5ece4f3f4923a763069df374d1e`。P1 完整 459 tests 已通过。P2 是新的授权/持久化接缝，不能以 P1 数值测试替代。开始实现前冻结本合同。

## 初始闭合片

只做明确的 genesis generation 1 → signed dual generation 2 发布。候选必须由真实 `CellHeadDualCompletedEntryV1` 借用构造，完整匹配原严格 journal 的 request/use/parent binding/candidate bytes；冷 ABI 必须为 P1 确定性 signed identity。初始构造显式拒绝非 genesis parent，避免未来 C-only journal 被错误用于宣称继承 A+B 已成立。

预览重新进入实际 Current、两原 Memory policy、原完整 dual row payload、原 ModelUpdate 和原严格 journal cold read。只有 journal、Memory 和 Current 全部后验成功后，才返回私有 issuer-facing preview。来源 identity 为真实 Replay entry 的 `SharedReplayOriginV1`，没有公有 JSON/布尔构造器；其 commitment 只用于完整数据绑定，不能自行授权。

发布需要原 Current owner 的实际 registry 另行签发新 purpose `cell.head.publish.strict-dual-source.action-only.v1` / destination `hepta.neuron.cell-head-dual-publication`。scope 精确绑定原 owner/custody/consumer、完成 use、所有原 policy metadata、完整候选解释，以及真实 Artifact publication operation/manifest/payload/signed-head/predecessor。原 Replay、旧 ModelUpdate、低维 ParentUse 都不代替此 purpose。

新的 scope entry 只能在同一原 Current+Replay 借用内存在，公开入口第一行的同一绝对 deadline 传入所有锁和 nested checks；不重置、不扩大原 30 秒上限。实际发布仍需在原 `with_recorded_completion` 回调内传入当下 Completed entry，并重查完全相同的原 ModelUpdate observation。发布前、写后和 scope exit 均检查新 publication purpose、原源、原 Current；原 journal 自己保留独立 after-consumer / wrapper-exit 结果。

Artifact 侧复用原 `LearningArtifactOwnerService.publish`、原 writer lease、签名 CURRENT、withdrawal frontier、完整签名 predecessor closure、真实持久 ACK 和 pinned bytes。新 profile/manifest 与旧低维 binding 分离。完整 predecessor closure 的结构限制仍是 1..32、gen1 leaf、严格代际下降、所有节点可达、最多 64 dataset / 有界 lineage。所有 current/withdrawal 校验保留。

## 结果和失败

数值和持久化事实不能因权限后验失败被隐藏。实际 ACK 即使随后 source/Model/publication/Current 检查失败，也保留 receipt、错误和可见已发生工作；它不授权使用。新 scope wrapper 保留已经进入的 consumer value、scope exit 和独立新目的后验，不能因为 token wrapper 报错把 ACK 变成“未执行”。所有输出 DENY_ALL。

P2 本片不单独授权冷推理或下一轮 ParentUse。P3 将从原 ACK/current/journal 恢复高维 published cell，分别取得新 ShadowModelUse / ParentUse；并在实际新 C fit 与再发布后保留 A/B/C 原来源及独立撤销权。初始 P2 的非 genesis 拒绝不能为方便而删掉。

## 原生验收

新 ABI baseline / 实际 signed 1024 dual fit / 原 Current owner 两独立 policy / 原 ModelUpdate / 原严格 File journal+witness / 原 Artifact writer+signedhead+ACK 正例。负控包括旧目的与换 scope 拒绝、两 policy 各自撤销、新 publication lease 撤销、原 ModelUpdate 撤销/修订、完全规范但换候选或签名操作、旧 opaque encoder 冷 ABI 拒绝、非 genesis seed 拒绝、实际 ACK 后 scope/原 ModelUpdate 撤销与事实保留。检查 Artifact ancestor withdrawal/精确 CURRENT，不把凭空伪造 JSON 当“验证过来源”。原 D34 native owner 8 条回归重跑的理由是新入口复用同一绝对 deadline 抽取和新增真实 source origin 方法；P1 已充分验证的数值无需重复独立 campaign。

每片 <500 行 reviewable change，最终组合实际资格。测试、fix/fmt、精确源对应和所有失败仍完整保存。无 merge/adoption/Evaluation/usefulness/settlement 声明。
