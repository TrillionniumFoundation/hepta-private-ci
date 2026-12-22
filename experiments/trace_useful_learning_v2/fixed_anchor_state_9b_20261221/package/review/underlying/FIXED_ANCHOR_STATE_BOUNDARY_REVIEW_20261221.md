# 固定原始锚点累计状态：独立源码与数学边界复核

审阅人：joint_review。此稿核对现有底层合同及下一实施片的边界，尚未审阅新状态实现。未编译、未运行实验、未改实施树。取证源码是完整核验的 ee850c3f8d29da5bac7260d9399b173acfb3f6f8 / codex 0040786aab89b22d17cdd5331437fe5abdd838ad；source_checkpoint 已确认 §9A 后继基线 5729c54b 的三个 numeric 核心文件与下列 SHA 相同。

## 结论

当前可合法交付：从真实、当前已发布且来源闭合的 V1 g2 父读取原 g1 profile，建立固定原始 anchor 的累计样本索引、精确未正则化矩、来源闭包和 snapshot；在同一原始合同下构造新唯一行，再合并。此状态不产生 g3 candidate，不是 installed-parent 证明，也不扩大原 Replay 训练目标授权。

CellHeadRidgeLearnerV1 将 definition.runtime、prior、statistics contract、request.from_generation 绑定到同一个 prior，不能表达“实际 base 是 g2，但正则化 anchor 是 g1”。保留旧限制是正确的；改 generation 或改用 g2 prior 都不等于固定原始锚点。

## 1. 已读源码

| 文件 | 字节 | SHA256 |
|---|---:|---|
| head_learning_contract.rs | 9948 | fcc5e511885dbc126e7c8e6824afa9482028ba6f5cdd690194a1bf8eb144e8a6 |
| head_ridge.rs | 11272 | 9699e903f716eb63686ac0f1c2f12bb6911cb2649dc9b8f402bcf922dc015f60 |
| cell_ridge_update.rs | 13318 | 2c8568152e0332a357d1acf7bf5b8de46cafcccc32196486bf9f41828b9e1c7a |
| cell_head.rs | 11914 | 2fbef7c3e3ae1723eb0fe4038d0af05d2854c25bbb9ce356a41e95870a57e5a8 |
| head_learning_contract_tests.rs | 6786 | 3d8684fb2c902729390ccc17d0fdc2c4405066de4ff84ce11c18215d7d9dab11 |
| head_ridge_tests.rs | 8479 | 22192ab31b1a8f516590b89dec3a79a572d184b402c91ec521194e5ecec78fc6 |
| cell_population_staged.rs | 7961 | ec59593643804df376b15bf7d44a11d41c0aa84bb86f6590d9108fda06a59796 |
| cell_population.rs | 7595 | 7748c18c925050ec5a658ece7c95a636994fa352709ed000656d101c50a1fbe3 |

来源绝对路径另存 SOURCE_MAP.json。此前 §9A 审阅位于 /private/tmp/hepta-joint-9a-static-review-d01ae8c518bc/v1/INDEPENDENT_9A_STATIC_REVIEW_20261221.md，仅涵盖 published-parent/来源编译。

## 2. 统计接口与数学目标

HeadLearningContractV1 固定 encoder、feature schema、normalization、target units、objective、prior、generation、feature width 和有序 action IDs。snapshot_binding 包含该合同、排序 sample identities、Q48 Gram、action-major RHS。它是数值输入身份，不证明许可或有用性。

from_rows 接受非空、至多 65,536 个唯一 sample，feature width ≤64、action 数 ≤16，并追加 Q24(1) bias；所有矩以 i128 精确累加。merge_exact 要求完整合同相同、样本严格不交；merge_permuted 仅允许明确的按 action ID 对应的动作重排，不能改变其它语义。跨包装去重必须先在认证 Decision 身份层完成。

令 z 包含 bias，D_t 为累计唯一集合。固定原始 W_0、固定 lambda：

F_t(W) = sum_{i in D_t} ||W z_i - y_i||² + lambda ||W - W_0||_F²。

保留 G_t = sum z_i z_i^T 与 B_t = sum y_i z_i^T，则：

W_t (G_t + lambda I) = B_t + lambda W_0。

新增唯一 delta 只增加未正则化 G/B，全局 prior 只加一次。实际 ridge_objective_digest_v1 明确正则化 bias；通用 statistics 测试中任意 fixture label 不是生产 objective 的替代定义。

固定累计状态必须保持原 g1 contract、generation 与 ridge_prior_digest_v1(original_anchor)。实际部署代次是另一维度。已发布 online_ridge_recurrence_20261221 的移动锚点与同 W/不同矩反例说明两种目标不能混称；本次未重算这些研究。

数学构造 delta 的矩约 O(n_new d²)，有界求解约 O(d³+a d²)。端到端来源复验仍可能读取全部历史来源，样本/来源索引还占 O(n)，因此不能由矩合并直接宣称整体只依赖新增行或普遍训练加速。原 WORKSPACE_BYTES=1 MiB 明确排除调用者统计、分配器开销和 RSS。

G/B 足以确定最优参数及同一数据集内的目标差，一般并不足以重建绝对 SSE 常数 sum ||y_i||²。若报告绝对损失，需要保存该量、实际 rows，或明确依赖已验证 one-hot 的单位范数事实；纯状态片无需新增损失声明。

## 3. 建议的纯状态不变量

- 原 anchor 来自已验证的 V1 profile/祖先关系。当前支持的原 g1 是 dataset-independent zero prior；不外推成任意训练过 anchor 已受支持。
- 初始累计矩从原真实认证 rows 重建，并核对原 row_sources numerical snapshot；不从 g2 参数反推矩。
- 分别绑定原 anchor、真实 published parent/manifest、Ledger storage binding/activated trust、Memory consumer、Cell 与所有语义 profile。
- 相同 Decision 成员同值只计一次，异值整批拒绝；独立 Decisions 即便数值相同仍不同。增量 sample 集合与累计集合严格不交。
- merge 后累计 HeadStatistics 与完整唯一 rows 一次性重建逐项相等；来源闭包保存旧源和所有保留新源，64 源限制按真实完整并集判断。
- “没有新行”是数据层 NoUpdate；“未来拟合参数未变化”是模型层 NoUpdate。后者仍需保留新样本及累计矩，不能丢掉历史或下一轮重复计入。
- 数据 state revision 与模型 generation 分离。未实际采用新模型，不创建或宣传新安装代次。
- 来源撤回、冲突或错误 parent 关闭消费者。拒绝继续使用优于未经验证的逆矩 downdate；新的 Memory wrapper 不能替代被撤回旧源。
- 累计 state 的完整行、矩、闭包和身份一起绑定，不能让任意 caller-supplied 矩、参数摘要或 serialized installed 标记赋权。

## 4. checkpoint/恢复的两个边界

source_checkpoint 的方案是有界 codec 保存 exact members、规范 retained batch claims、固定矩与完整源并集；恢复先要求真实冷读得到 g2 CurrentPublishedParent，再重读所有 batch owner 并重建。这个方向保持纯数值边界。

第一，Gram/RHS 的合法界可超过 u64（当前累加界约 2^70），需要明确 exact i128 编码，避免 Value/f64 中转；固定 16 字节或规范十进制编码均可。长度、数量、字段和排列的规范检查须在资源界内执行。

第二，只有 actual g2 parent + untrusted checkpoint 时，可以验证“当前许可 + 声明数据的自洽重建”，不能独立证明它就是过去某个特定 pending state。删去新增 batch 并提供另一份完全自洽的较小累计集合，可能仍是合法的新请求；这不允许删除真实 g2 已训练来源，却影响“原 checkpoint 身份”表述。若要证明原 state，需独立可信 expected state/snapshot binding；仅在 sidecar 中再写一个自己的摘要不增加可信来源。若当前没有可信持久 state owner，准确称为按不可信声明重建的纯数值状态，不宣称持久历史身份已获证明。

## 5. 为什么原 V1 learner 不能直接用于 descendant

CellHeadRidgeLearnerV1::new 要求 runtime head/encoder/generation/input width 与 prior 相同，statistics.require_head(prior)，objective/prior_digest 精确相符。propose 要求 from_generation == prior.generation，candidate_generation 为相邻 successor。

fit_cell_head_ridge_v1 返回保持 prior generation 的纯数值拟合。V1 adapter 再构造该 prior 的 successor，并相对该 prior 判定 changed_parameters。因此，用 g1 锚只能得到原 g1→g2 语义；用 g2 当前头则改变了正则化 prior。新累计状态不应通过放宽这些检查进入旧接口。

未来最小新合同必须分别包含：

1. 固定统计 anchor/head/manifest、原 contract、lambda/objective 与语义 schema。
2. 真正安装 owner 取得的 current base：Cell/principal、bundle/definition/head、generation、安装版本/前沿及有效消费句柄。
3. 累计 row index、moments snapshot、完整来源闭包与当前复验结果。
4. 明确的 descendant Replay 授权：anchor、当前 base/目标代次或受约束 lineage、Cell、encoder、参数 mask、用途与撤回条件。原 V1 精确 parameter_scope 不自动扩展。
5. 新的数值到候选 adapter：用原 anchor 解累计目标，相对 actual current base 比较 action 变化，保留 current base 的非 action 行与阈值，经真实 update owner 建立 g_t→g_t+1 候选。
6. 同时保存实际 artifact parent g_t 与独立 fixed anchor 关系；不得把实际父替换回 g1 来绕过 g2 来源、撤回或采用历史。

这些是未来接口规格，不是当前实现声明，也不建议用空 trait 或布尔 installed 字段充作完成。

## 6. 当前 Cell run 原语不等于安装端口

已读 CellPopulationRunV1 明确消费 host-selected 完整 definition table，open 后保留固定 versions。version_vector 是描述性身份；reset_at_frontier 是源失效的 writer-fenced reset，明确不执行参数采用。

CellPreparedDispatchV1/CellPendingDispatchV1 的 private token 绑定原 step、cohort versions、journal admission 与原时钟，用于 deferred inference。prepare/admit/sample/record 成功不证明训练模型已安装。

未来 host adapter 要从真实 runtime/Cell owner 读取当前安装表和值，条件检查 base version/source frontier，提交采用，再读回实际生效值。publication ACK、version_vector 或 caller manifest 不能单独创建安装能力。恢复旧 run 必须保留原 table、原文件/独立 witness 和原 clock epoch；新开无关文件不是恢复原 run。

## 7. 新实现最小验收建议

新增真实 owner 路径覆盖：初始化 snapshot 与原 source 一致；增量与 pooled 重建精确相同；重复 wrapper/旧 snapshot 不增计数；冲突、任意语义/anchor/generation 变化拒绝；旧/新来源撤回和祖先 expiry、owner 身份及 64 源边界保持；状态输出不产生 g3 artifact，旧 trained-parent fit 拒绝不变。新增 codec 应覆盖 exact i128、大尺寸拒绝、字段改写及自洽但不同 state 的准确恢复语义。

阅读原统计/拟合测试仅支持理解接口；此稿不报告任何新测试通过。具体新源码、正式 just test、fix/fmt、持久性及平台资格均需独立实际证据。
