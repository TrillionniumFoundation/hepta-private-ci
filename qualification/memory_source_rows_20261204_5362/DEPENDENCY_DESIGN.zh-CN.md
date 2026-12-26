# Memory 分片、独立行 payload 与 strict SourceSet 的依赖边界

此新切片独立基于已发布 `8663927d75e653dd1c329a25e9eed623b1a04b67`。此前 Memory 消费事务的 5 份源码保持冻结，本文件不改变它们。此文档先固定真实接口和非循环依赖，后续源码及测试的资格另行记录。

## 1. 不允许出现的自引用

若把 `row.source_digest` 定义成 `SharedExperienceUseV1::source_support_digest()`，同时将完整 row（含该 digest）放进被授予的 Memory 文本，便要求求解：

\[
D=H(\operatorname{MemoryDocument}(D)).
\]

这里 `source_support_digest` 又包含 Memory content SHA，因此仅仅调整 serializer 顺序并不能消除循环。正确的字段依赖如下。图中的 source facts 是原 capture / Decision 事实，Memory 权限摘要另行计算；没有从外层授权返回独立 payload 的边。

```mermaid
flowchart TD
    F["原 capture / Decision 事实"] --> P["独立行 payload"]
    T["已知 parent / encoder / scope"] --> P
    P --> D["payload 摘要与总长度"]
    P --> C["有界分片正文"]
    D --> C
    C --> M["实际 Memory revision"]
    M --> G["原 owner 的 Replay grants"]
    G --> L["实际锁内读完全部分片"]
    L --> R["逐行核验 / 实际 Encoder"]
    T --> R
    R --> U["外层 SourceSet 与权限 union"]
    G --> U
    U --> Q["完整 usage / ModelUpdate"]
```

所有需要未来 Memory revision、policy ID、grant revision、权限 union、最终 request dataset digest 或 use digest 才能计算的字段，都不能反向嵌入独立 payload。原 source/Decision 的 digest 保留其独立事实身份，不替换成 Memory 权限摘要。

## 2. 真实已有 API 可以复用什么

| 既有代码 | 可复用内容 | 不能从它推出的能力 |
|---|---|---|
| `cell_head_update_observations.rs::source_set_training_material` | 从真实私有 learner 导出完整 normalized source、原 scalar rows、实际 strict retention partition | 输出是描述，不是 source grant；不能靠事后 grant 授权此前 preprocessing |
| `cell_head_source_set_training_material.rs::validate` | 原 strict domain、完整 i128 矩重算、源/行/retention group 完整覆盖、parent/context 和预算检查 | 不认证用户或真实来源，也不能恢复可拟合的 learner |
| `cell_head_source_set_training_rows.rs::validate` | 原 row/source/encoder/generation/input/feature digest、Q24 输出、one-hot target 与排除集的检查 | 标量中的 feature vector 不是 `SharedFeatureBatchV1` |
| `CellHeadSourceSetTrainingPreviewV1` / `UseV1` | 外部不能直接构造的实际 journal 描述入口，完整 inputs / use digest | 不足以给 payload producer 制造虚构 grant；也不适合作为独立 payload 的内层摘要 |
| `CellHeadActionOnlySourceSetV1::contributions` / `source_contexts` | 真正 normalized source 顺序、完整源声明 | contexts 不是用户或 grant，统计 digest 不等于来源身份 |
| `CellHeadUpdateLearnerV1` 的私有 `source_retention.row_sources` | 实际每条 retention row 的 normalized source index | 不能用重新声明的组别替代 |
| `SharedEncoderOwnerV1::encode_for_cells` | 使用原 request 调用真实 driver，核绑定后产生私有 batch | 冷 scalar row 缺少原输入，不能伪造 pass-through driver 来重新铸 batch |

现 strict cold dataset 的明确上限是 training 256 行、retention 256 行、输入宽度 64、action 宽度 16、完整 canonical dataset 1 MiB；strict material 可包含多份 i128 Gram/RHS，因此上限另为 16 MiB。Memory 文本为 64 KiB，source grants 总数至多 16。它们不是相同预算，不能假设一份 Memory 可以容纳整个 strict material。

### 冷行的实际缺项

目前 scalar training row 是八元组：row ID、独立 source digest、encoder digest、generation、input digest、feature digest、Q24 feature vector、targets。retention row 把 generation 改为 parent/candidate 两代，其余字段同源。

它们没有原 `SharedEncoderRequestV1.input_features_q24`，也没有原 `SharedFeatureBatchV1.request_id`。所以第一版可实现的行视图和分片 decoder 只能恢复**描述性行事实**。如果要从 payload 开始重新生成可拟合的私有行，需另保留实际 input recipe / 输入向量，在 live Memory entry 内调用真正 Encoder owner，再比较 input/feature digests 和完整数值。任何 DTO → `SharedFeatureBatchV1` 的反序列化捷径都不接受。

## 3. 最小行视图接口

行视图应同时支持真实 live producer 与已绑定 journal 的只读比较：

- live producer 从实际 strict learner 导出，使用它私有的 normalized contribution 和 retention partition；无需先捏造一份 journal owner/grant 来获得 preview。
- `PreviewV1` / `UseV1` 的行视图复用原 strict material 的完整 cold 验证。只读视图不携带 live batch、fit permit 或 source authority。
- 共用的 canonical row 表示保存所有行数值与独立来源事实；选取一组 row IDs/context 时，必须精确找到实际行、拒绝重复/缺行/错误 kind 或 context。
- view 的 payload 仅包含选定实际行、其实际 source interpretation，以及已知目标 parent/artifact/binding/encoder/scope/generations。它排除外层 grant list、use digest、source permission frontier、最终 SourceSet union 和最终 request dataset digest。

选择行不是授予这些行的训练权。producer 必须已经具有相应读取/预处理权限；consumer 之后必须用原 Memory owner 的当前 Replay 去授权真实 payload。

## 4. 分片头、重组与 dataset 混配

独立文档使用自己的明确内容 profile，不新增 authorization purpose，也不接受 raw / aggregate / 旧统计 profile 作为 fallback。每个分片头至少包含：

| 字段 | 计算顺序与检查 |
|---|---|
| 内容 profile | 固定新 tag；未知字段与未知版本拒绝 |
| 完整独立 payload digest | 对完整 canonical payload 计算；在创建 Memory 之前已确定 |
| 完整 payload byte length | 1～1 MiB 的独立预算；并受最多 16 份 Memory 实际编码容量约束 |
| part index / part count | 0-based index，count 为 1～16；不接受重复、缺失、额外或不连续分片 |
| 当前 fragment | 完整编码成 Memory 文本后必须 ≤64 KiB；不能只检查 fragment 长度而忽略 JSON 转义/头部 |

重组先检查所有头和总长度/预算，再分配完整 payload；校验 canonical 编码与完整 digest 后才解析行结构。混合另一 dataset 的部分分片、替换 parent/scope/target、改总长度/count 或只替换合法 JSON 的行字段，都必须被 header 一致性、payload digest 或对实际行视图的逐字段比较挡住。

分片重排可以规范化后重组；同一 index 重复不能被去重成成功。必须保留参与重组的每份真实 Memory use 和每个 policy revision。

## 5. owner 分组与每份 grant 的真实语义

分片属于独立 payload，其外层 owner 身份来自 live Memory entry，不从文本中的 owner 字符串取得。相同 payload 被两个真实 owner 分别授权时，不能把他们压缩成一个 grant，也不能把相同 context 当成相同 owner。

分组至少使用“真实 owner + 独立 payload digest”；同组的所有 fragment grant 必须同时有效且完整。不同 owner 的片段不能仅因 header 相同而拼成一个 owner 的完整许可。若多个 owner 对相同完整行共同授权，外层来源检查须保留全部必需 grant，而数值 union 只按原严格规则接纳该行一次。

单独一份 fragment grant 只授予其片段中的内容。完成重组后使用完整行，是全部必需片段 grant 的合取；不得把其中某个片段单独描述成对整个 payload 足够的许可。每份 grant 与它参与的完整组、实际 row cover 的关系在外层 use observation 中固定，不反写进 payload。

未知第三方权利、引用祖先权利以及用户身份真实性仍需要实际 owner 的上游授权链。本代码可以核验声明所需的原 grant 是否当前有效和逐行覆盖，不能从数字摘要推断所有真实世界权利人。

## 6. 后续组合的实际顺序

真实 live Memory entry 内，先读完整已授权文档，再做独立分片重组、完整行视图比较或真实 Encoder 重算；随后才生成实际 `Statistics`、normalized SourceSet、strict retention partition 和完整外层权限 union。外层 owner observations 绑定 policy/Memory/citation 当前事实与完整实际行/组，最终 use 绑定 parent、全部预算及完整材料。真实 ModelUpdate consumer 包住实际拟合与 durable completion。

初次行视图/decoder 切片不会声称所有上述步骤已经接线。测试应使用真实 owner 产生的私有数值行来导出与比较，验证分片混配和完整数值变更，而不把新增的描述性 parser 叫作训练资格或新 foundation model。
