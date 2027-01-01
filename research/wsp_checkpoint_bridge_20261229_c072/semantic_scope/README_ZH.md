# First-Passage、Reset 与量化：验证范围的可执行反例

这些控制实验用于确定 WSP 必须验证哪些性质；没有加载实际 HeptaTrader Checkpoint，也没有证明某个生产模型存在这些缺陷。

## 概率质量守恒不足以验证完整语义

`semantic_scope_controls.py` 实际调用固定 SHA 的 HIA `first_passage_mass` 机器码 6 次。该内核验证有限性、概率范围和三事件质量和。完整原生资格试验见 HeptaRuntime 提交 `e8ca503341bbd4224ba6e02b748084c570d1fad9`；这里的 6 次调用是额外的语义控制。

| 控制 | 实际结果 | WSP 需要补充的约束 |
|---|---|---|
| 两个期限各自质量和为 1，但首次命中 CDF 下降 | 两次质量检查均通过 | 同状态、同边界下的期限单调性 |
| 上下通道调换，质量和不变 | 质量检查通过，指定收益值由 0.25 降到 −0.25 | 通道方向、收益及全局目标绑定 |
| 仿射编辑在保护输入上不变且列和为 0 | 保护点通过；范围外点出现负概率并被内核拒绝 | 真实使用域上的概率范围与覆盖 |
| 三事件边际相同，条件命中时间为 0.25 或 0.75 | 边际均通过；指定 reset 后价值为 3/8 或 1/8 | 剩余期限、命中时间与 reset 状态的联合信息 |

Reset 价值使用 host Python 的精确二进制分数计算，没有实现原生 Reset 动力学。如果实际 Continuation Q 已经编码对应的条件期望，最后一行不构成该 Q 的缺陷。数学推导与适用条件见 `SEMANTIC_FRONTIER.md`。

## 精确零空间也会因落盘舍入产生漂移

`quantized_preservation_control.py` 用两维权重构造理想保护漂移严格为零的编辑；存储转换后 F32/F16/BF16 漂移分别为 `2^-22`、`2^-10`、`2^-7`。F32/F16 转换由 Python `struct` 完成，BF16 使用有限值 round-to-nearest-even 位操作；输出执行是逐步舍入的 F32 参考加法。这不是目标 GPU 或 Runtime 全模型执行资格试验。

因此预算和保护检查必须施加到最终候选字节，并在目标执行器上验证实际输出；不能只验证 F64 理想位移的投影残差。推导见 `QUANTIZATION_FRONTIER.md`。

## 文件与复现

`artifact_manifest.json` 绑定本目录的归档字节。两个 origin manifest 保留最初执行路径。`native_bundle.json` 记录编译身份；为避免把二进制复制品当作源代码交付，本目录没有嵌入机器码文件。

```bash
python3 -B semantic_scope_controls.py --library /absolute/path/to/first_passage.so --output /new/output/semantic_controls.json
python3 -B quantized_preservation_control.py --output /new/output/quantized_preservation_control.json
```

第一条需要由固定 Runtime 源与编译后端重建的内核，driver 会核对其 SHA。两条命令都应使用新输出路径，保留本目录的原始执行回执。
