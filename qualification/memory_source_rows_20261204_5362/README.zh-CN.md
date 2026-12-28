# Strict SourceSet 独立行视图与 Memory 分片：首版候选

**状态：源码与 8 项测试定义已形成；尚未运行 Rust 编译、格式化、Clippy 或测试。** 本切片独立基于已发布 `8663927d75e653dd1c329a25e9eed623b1a04b67`，不修改另一路已经冻结的 Memory transaction consumer 五份源码，不继承此前 442 项测试或任何模型效果资格。

## 实现的实际边界

新增 `CellHeadSourceRowsViewV1` 从真实 strict SourceSet learner 的私有训练行、实际 normalized source 和实际 retention partition 导出。导出前复核完整训练输入绑定；只接纳 action-only one-hot、SourceSet 和逐来源 strict retention，raw / 单源 / aggregate-only learner 都拒绝。

同一个视图也可从真实私有 `CellHeadSourceSetTrainingPreviewV1` / `UseV1` 读取。这条路径先执行原 strict material 的全部 cold 检查：原 scalar dataset domain、完整 Q24 行和 targets、完整 i128 Gram/RHS 重算、normalized source / retention group 覆盖、原 parent / context / 预算。原 `validate` 的判定逻辑保留，只提取一个返回已检查材料和行的私有 helper，旧调用方仍只取原 Facts。没有第二套较弱矩阵检查，也没有公开 DTO → 私有 feature batch 的构造器。

每条描述保存 role、原 row ID、独立 capture / Decision source digest、实际 source context、encoder、generation、input digest、feature digest、完整 Q24 features 和 targets。retention 行保存前后两代；原 strict constructor / cold checker 已经要求两个 batch 的其余特征事实匹配。外层 payload 另绑定已知 parent artifact、action binding、consumer head scope、encoder 和两代，以及各实际 source 的完整 interpretation。

`select` 精确选择完整行子集，拒绝重复、缺失、错误 role、错误 source context；规范行顺序和 source 顺序。选择操作不产生来源许可。

## 为什么 payload 不依赖未来 Memory grant

独立 payload 排除 Memory policy ID/revision、Memory content hash、权限 frontier、最终 SourceSet union、最终 request dataset/use digest 和数值计划。它保留已经存在的 source 事实，而不把 `row.source_digest` 换成未来 `source_support_digest()`。因此无需求解 `D = H(document(D))`，也无需为了获得 preview 而先捏造一份 grant。

改变 grant/frontier/owner budget/ridge plan 必须改变后续实际 use；这些外层变化不会反向改变已经被 Memory 授予的相同行事实。真正的参数 scope、预算、计划和 ModelUpdate 仍必须由后续原 owner 在消费处核验，本切片不授予重训或扩大 scope 的权利。

生产方导出时已经读取了这些行，所以必须预先具备相应 source/processing authority。之后的 Memory grant 不能追溯授权之前的 preprocessing。

## 分片及解码

独立内容 profile 为 `hepta.cell.action-only.source-rows.v1`；Memory 文档 profile 为 `hepta.cell.action-only.source-rows.memory-shard.v1`。这是内容类型，不是新的 authorization purpose。

每份文档使用完整 canonical JSON，包含完整 payload digest、完整 byte length、part index、part count 和 fragment。编码器按完整编码后的大小划分 UTF-8 边界，计入 JSON 转义和全部头部；每份最多 65536 bytes，至多 16 份，独立 payload 配置上限为 1 MiB。不能因为原 strict material 允许 16 MiB，就默认这条 Memory 运输路径也能容纳 16 MiB。若实际编码超过上述完整文档容量，明确拒绝。

解码首先约束文档数、单份完整 bytes、声明长度和累计 fragment bytes；核对相同 profile、payload 摘要、总长度、连续且唯一的 index 和 count，再分配完整 buffer。所有分片和重组后的 payload 都必须 canonical，最终完整摘要必须相同。允许输入分片顺序不同，但不把重复分片当作去重成功；缺片、多片、混配其他 payload 或改变头部均拒绝。

`DecodedCellHeadSourceRowsV1` 仍然只是**不受信任的行描述**。其形状检查限制 source/row/vector 数量、role、generation 和 source ID 格式；完整数值和原 source 事实须通过 `require_actual_rows` 与实际私有来源的视图逐字段相等来确认。一个攻击者重算所有传输摘要仍不能让改过的 feature 值、targets、source、input、encoder 或 parent 与实际视图相等。格式正确不意味着数值事实、权限或 usefulness 成立。

描述性 row 类型可以 serde 解码，但没有拟合或权限能力；视图本身不实现 Deserialize。解析函数也不接受 source permission boolean。调用者提供的字符串应来自当前锁内的 Memory use；这个前提由后续真实 owner adapter 建立，本 parser 不能自行认证 SQLite owner。

## 原 cold 格式尚不能恢复真实 Encoder 请求

原 scalar 行没有 `SharedEncoderRequestV1.input_features_q24` 和原请求 ID。已有 features 与 input digest 不足以重建任意 Encoder 的原输入。故本切片没有通过身份 driver、反序列化或输入摘要伪造 `SharedFeatureBatchV1`；也没有把解码器称为完整的 Memory → SourceSet 训练桥。

下一步需明确携带原 input recipe / 输入向量，在 live Memory entry 内调用真实 Encoder owner，并核 input / feature 摘要及完整数值。对既有真实 learner 的来源核验则可直接使用本次完整行比较接口，依然要把每份实际 Memory grant、当前引用承诺、参数 scope、完整 required grant 集和实际 ModelUpdate 绑定到原 durable attempt。

同组分片必须保留全部 grant 的合取，不能拿其中一个 fragment 的许可代表整个 payload。跨 owner 分片不能因为摘要相同就合成一个 owner 的授权。多个 coauthorizer 对同一行的授权也不能因为数值 union 去重而被遗漏。外层 current owner / grant bridge 仍未在本切片实现。

## 新增 8 项测试定义

测试模块为 `cell_head_training::source_set_training::tests::source_rows`，使用既有真实 Encoder owner 产生的私有 feature batch；来源权限仍是原明确 fixture，并不冒称真实用户许可。没有任何拟合、GPU 或模型效果试验。

| 测试 | 鉴别点 |
|---|---|
| `actual_strict_live_preview_and_use_rows_match_without_fitting` | 实际 learner、private Preview、private Use 三入口完整相等；原三个 source grant 各有精确子集；真实 admit 后主动丢 permit，保留 Unknown，不发生 fit / completion |
| `independent_payload_ignores_outer_grants_frontiers_and_moment_partitioning` | 改外层 grant/frontier/预算/计划后 actual use 不同，但原行 payload 不变；SourceSet 统计分片规范化不改变来源归属 |
| `exact_selected_rows_bind_context_role_and_complete_subset` | 规范顺序、合法子集、漏行/重复/错误 role / context 拒绝 |
| `maximal_actual_private_shape_roundtrips_bounded_complete_documents` | 64 features、15 actions、256 training + 256 retention、16 declared contexts 的真实私有 batch；完整分片计头部/转义、乱序重组、精确 payload 预算与少 1 byte 失败 |
| `missing_duplicate_extra_and_mixed_payload_fragments_are_rejected` | 缺片、重复、额外片、另一个完整 digest、长度/count/index/fragment 改动拒绝 |
| `well_framed_untrusted_edits_still_require_actual_full_row_comparison` | 八类内容更改后重算完整传输 digest；即使正确解码，实际全字段比较仍拒绝 |
| `transport_limits_and_canonical_profile_are_enforced_before_use` | 0/超过 1 MiB、空集合、17 份、完整文档超过 64 KiB、非 canonical/未知 profile 拒绝 |
| `raw_and_aggregate_only_learners_cannot_export_strict_source_rows` | 无 raw 或 aggregate-only fallback |

以上为待运行测试定义，不是通过数量。大形状夹具只是有界序列化与类型绑定见证，不是 512 个真实用户、独立信息或 usefulness 证据。

## 资源和余项

payload/document 数值上限约束序列化保留 bytes；JSON 解析暂态、重组、已有 material 的完整 cold 重算、逐字段比较和编码器的二分分片试算均为有界 host 工作，不算在原 ridge proposal 的数值工作预算，也不冒充 RSS 上限。多 grant 重复覆盖可造成重复读取/验证，后续 host 仍需实际限额。

本切片未改变数值拟合算法、训练/retention 排除规则、ModelUpdate token、Memory grant schema、adoption 或 FinalUse。源码资格需独立 review + 原 Neuron 回归 gate；Memory owner 消费事务的资格另行取得。完整 foundation model、自由文本到 finite-action 标注、独立用户规模效应和 PoUW 外部效用均没有被这条运输接口证明。
