# 真实 owned generation 合同的最小修订

本目录是独立 v2 准备，当前没有执行 fixture、模型、Core 或 native。v1 源码和已完成的 14 方法、17 次合成 review 保留原样；那组资格证明了其合成记录范围，没有证明它可以原样接受真实 owned 记录。

## 已发现的接线问题

已恢复的 Hepta 提交 `4c1b7b8775acbbf4d68b36a42a313bb3a362e7a3` 中，`hia_agent_store._reference_uint64` 明确要求 canonical u64 decimal string；`hia_agent_service._reference_slot_adopt` 用 `str(generation)` 保存代数，`_reference_slot_acquire` 读取该字符串，`_invoke_lease_body` 将同一个值保留在 response 和 invocation-buffer metadata。`hia_slot_ledger_native._lease_value` 的输出同样通过 ASCII 解码得到字符串。`OwnedSlotLeases` 冻结并保留这些原值，不转成整数。已合格研究预算 overlay 没有改变这些 owned 路径。

v1 回执却要求 lease 和 response 中的 generation 为 Python `int`，且全部合成 fixture 用 `1`。因此它会拒绝真实的 `"1"`。这属于表示合同不一致，不能通过改写原 intent、done 或 metadata 来掩盖。

## v2 的唯一语义变化

新 contract/result schema 分别以 `.v2` 结尾。`canonical_generation` 只接受 ASCII 正整数的规范十进制字符串：`[1-9][0-9]{0,19}`，数值小于 `2^64`。本 numeric role 延续 v1 的正代数限制 `1..2^64-1`；Hepta 的通用 u64 合同还允许 `"0"`，但 generation 0 不属于本次新建数值 slot 的接纳域，拒绝它不表示通用 Hepta generation 0 非法。

实际 invocation 拟由已合格原服务在隔离副本中正式采用同一 kernel 后获得 generation `"1"`。本修订不赋予采用权限；这是后续需独立冻结的科学入口。

整数、布尔、浮点、负数、前导零、正号、空白、Unicode 数字和溢出字符串都拒绝。response 必须也是规范字符串且与原 lease 完全相等；buffer metadata 仍按完整规范 JSON 对比，不执行任何类型归一化。不同 lease ID、不同 artifact 或不同 metadata generation 都不能混用。

原精确 G/b/λ 解码、G−mI 的正定证书、精确球、残差、gap、失败状态、metadata after 门以及 `decision=null` 等权限边界逐字不变。v2 数值结果仍只可能是 proposal，不是模型质量、参数写入或生产采纳授权。

## 预声明的小型资格

`fixture_generation.py` 只从原 v1 test 文件保留 fixture 构造器，改变三个 generation 字面量和 schema。所有 case 用原 completed-refusal `status=7`，避免运行 SPD 或残差计算。6 个方法共 22 次 full receipt review：

| 组 | 次数 | 预期 |
|---|---:|---|
| 字符串 1 与 u64 最大值、完整 metadata 一致 | 2 | `NUMERIC_REFUSED`，原 output 哨兵不变 |
| contract 类型、格式、范围畸形 | 12 | `NOT_EVALUATED/LEASE_DOMAIN`，0 artifact read |
| response 整数、布尔、浮点、不同规范值 | 4 | `NOT_EVALUATED/NATIVE_LEASE_IDENTITY` |
| buffer metadata 的整数或不同字符串 | 2 | `NOT_EVALUATED/CAPTURED_BUFFER_PROVENANCE` |
| 不同 lease ID | 1 | `NOT_EVALUATED/CAPTURED_BUFFER_PROVENANCE` |
| 不同返回 artifact | 1 | `NOT_EVALUATED/NATIVE_LEASE_IDENTITY` |

fixture 是人工内存对象，不伪装成真实 HIA 调用。以上 22 次只检验来源格式与状态边界，不能替代一次真实 owned 调用。旧 17 个数值答案不重复运行；它们只与旧 v1 源码身份相连。diff 和旧源码原件使 unchanged 数学部分可单独审查。

## 后续真实入口必须另外满足

实际 kernel/编译/evaluation 身份来自已完成的 LDL159 q1；新 namespace 的原始 owned acquisition、pending/complete SQL 记录和外层 raw intent/done 均须保存。必须读取实际返回三个 buffers，并在数值 review 后重新核完整 bytes/metadata。未知调用不得换 key 重试、不得伪造 done 或释放 pending lease。

冻结原 TRAIN G/b 与既有 λ 仅用于一次 native fixed-λ 数值功能资格。不得调用拟合、λ 搜索、模型、teacher、PMF 或 TEST；不得修改原 direct/Adam 候选。真正的数学检查、原生调用与来源接口资格分别计数。若新算序返回非零状态或实际 δ 超球，保留失败，不缩放参数或更改 λ。
