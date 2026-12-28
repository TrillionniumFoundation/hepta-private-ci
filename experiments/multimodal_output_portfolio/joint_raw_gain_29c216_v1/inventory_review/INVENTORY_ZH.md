# JointRawGain V1 失败前缀：完整 INDEX 库存归因

## 1. 结论

这次实际失败是 **完整 typed skeleton 的累计唯一 node-JSON 字节门被触发**。它发生在第六个完整 forward 已返回、下一次 `gain.target_free_probe.request` 尚未取得 durable ACK 时。没有完成全部 20 个 forward，没有执行四组最终 FD 比较，不能称为方向导数失败。

本报告只读取根已全量取回的原 INDEX 和 PROCESS，并进行标准库 JSON、SHA、整数库存与源级调用顺序核对。没有运行 reader、tuple packing、原或新 codec、native、模型、probe、FD 或新目标。新 V1R1 的表示节省量和能否在原预算内完成，仍未实测。

固定输入：

| 原件 | 字节 | SHA256 |
|---|---:|---|
| INDEX.original.json | 1,546,304 | f3449049dee0634f36eb4ecd7ca20a865f81f72235c4af043c6fdd1d8baf1bbe |
| PROCESS.original.json | 493,991 | 5223ca9f1c64c083209e09ac42704a303b3867966bf5d9c97aeae6a787016d8a |

旧 producer MF 为 `9159d14f07ed49e988f6ae9b8c3a684fe4da53c3e07be16b95aae18858f6d5ff`。本包另保留其原 manifest、retention、contract、experiment 和 h2_calls 原字。这些原件没有修改。

## 2. 已封存库存精确闭合

INDEX 前的全部已登记文件分解如下。此表来自完整 descriptor 库存相加，并与 INDEX/PROCESS 的精确整数相同；本次没有重新读取远端每个压缩 blob。

| 类别 | 文件数 | 保存字节 |
|---|---:|---:|
| 唯一 CAS 压缩 blob | 2,337 | 69,532,687 |
| 完整 logical entry 元数据 | 763 | 1,109,912 |
| 每 entry 完整比较报告 | 763 | 750,581 |
| 完整 stencil 外部图记录 | 6 | 8,828 |
| INDEX 前合计 | **3,869** | **71,402,008** |
| INDEX 自身 | 1 | 1,546,304 |
| close 后合计 | **3,870** | **72,948,312** |

唯一未压缩 CAS 字节为 **124,231,688 B**。该数是 INDEX 的 2,337 件 raw descriptor 逐项相加，也是 PROCESS.close 的原值；它不同于逻辑图反复引用相同数组的累计量。

完整 prefix readback 保存 769 个原报告：6 个外部 stencil 图和全部 763 个 logical entry，所有保存的 typed return 都为 passed、无 live constructor/数学 replay。这个事实只覆盖已封存前缀，不能把未完成的请求补成 entry，也不能把整个科学资格改为成功。

## 3. 哪个门触发，哪些门没有触发

| 原门 | 原上限 B | 已记录 B | 余量 B |
|---|---:|---:|---:|
| 唯一 skeleton node JSON | 16,777,216 | **16,584,463** | **192,753** |
| 唯一 stencil node JSON | 33,554,432 | 17,584,940 | 15,969,492 |
| 唯一 raw blob | 243,269,632 | 124,231,688 | 119,037,944 |
| work 期间磁盘，扣除原 INDEX reserve | 243,269,632 | 71,402,008 | 171,867,624 |
| close 后 typed evidence 磁盘 | 251,658,240 | 72,948,312 | 178,709,928 |

原 `gain_retention.emit_part` 在接收新 node fragment 时先检查当前角色的 `node_bytes + len(nodes_jsonl)`，再登记该 node hash、数组 blob、node blob 与 part capture。原 traceback 明确止于这项检查，并报 `Predeclared complete typed-node byte budget`。

因此，在该次失败检查处，被拒绝的新 fragment 大于当时剩余的 **192,753 B**。这两个 metadata 原件没有该失败 fragment 的完整字节或 hash，不能给出其精确大小，也不能声称为它恢复了一份缺失原件。若同一未完成图在更早 flush 已写过部分 blob，其归属也不能仅由 INDEX 的 closed-entry 列表判定。

这不是总磁盘门、raw 总门或 stencil 门触发。PROCESS 也明确不是 timeout：数学 wall 为 185.45099497609772 秒，user CPU 57.668017 秒、system CPU 1.021241 秒，max RSS 141,820 KiB。墙时、CPU 和原件记录 I/O 不混为一个成本；本次没有进一步实测分解墙时。

## 4. 失败前沿与调用顺序

最后一件完整 entry 是：

- sequence 763，文件 `000763.json`；
- phase `generator_minus_row1`；
- label `gain.complete_forward.return`；
- 1,462 B，SHA `36ce295a8d4881b49651a7400b67f52e5089c32183699fe498d9ebfcd488084c`。

它的已保存 typed report 为 443 nodes、16,396 visits、37 arrays/1,501,984 array bytes、4 alias refs，stencil_instances 为 0。

随后 `gain_experiment.run` 请求 `gain.target_free_probe`。原 `h2_calls.call` 的顺序是先 `keep(label+'.request', args/kwargs)`，取得 durable receipt 后才进入 `fn(*args, **kwargs)`。本次在 request 的 `_encode → emit_part` 中抛错，故这一行的 `probe.evaluate` 没有进入。没有对应的完整 request entry，也没有第六份 probe return。

已保存标签计数为：

| 返回类别 | 已完整返回 |
|---|---:|
| gain.complete_forward.return | 6 |
| 每种 modality 的 gain.candidate.m.return | 各 6，合计 24 |
| gain.target_free_probe.return | 5 |
| gain.complete_reverse.return | 2 |
| 每种 modality 的 gain.candidate_raw_vjp.m.return | 各 2，合计 8 |
| gain.once_readout_vjp.return | 2 |
| gain.complete_case.return | 2 |

两份完整 case 对应 center 和 zero_gain；generator_minus 第二行已生成，但未完成该行 probe，整个 generator_minus case 因而未闭合。最终四组 `gain.fixed_fd.*` 的比较不在这个前缀中。旧 8 次授权 public decode 与 warmup 的 8 次 modal.actuator、2 次 h2.current_candidate return 分开保留，不把 warmup 忽略成零成本。

## 5. 逻辑图压力定位：可以精确说明的量

INDEX 的完整 typed reports 可以按每条 entry 的 phase/label 汇总 nodes、visits、array bytes 和 alias；这些是**逻辑出现量**，同一 raw CAS 可被多条图引用，不能当作独立磁盘 bytes 或物理 I/O bytes。

全部 763 图合计 24,018 nodes、2,984,536 visits、665,728,368 logical array bytes、77,139,501 logical immutable-byte bytes、529 alias refs、78 stencil instances。有限容器节点数量与较多 visits 并存，与原图中长纯 scalar tuple 在每个 logical graph 内逐元素编码的源码路径一致；它不是对每个 node blob 内容的新反序列化或尺寸归因。

主要阶段如下：

| phase | entries | sequence | logical array bytes | visits |
|---|---:|---|---:|---:|
| inputs | 133 | 1–133 | 20,051,112 | 260,940 |
| checkpoint | 125 | 134–258 | 21,594,176 | 12,793 |
| warmup_row0 | 110 | 259–368 | 227,845,496 | 938,414 |
| warmup_row1 | 110 | 369–478 | 227,845,496 | 938,158 |
| fixed_directions | 2 | 479–480 | 4,253,768 | 92,920 |
| center_row0 | 56 | 481–536 | 31,612,912 | 142,055 |
| center_row1 | 57 | 537–593 | 31,612,912 | 142,124 |
| zero_gain_row0 | 37 | 594–630 | 25,409,312 | 126,127 |
| zero_gain_row1 | 38 | 631–668 | 25,409,312 | 126,172 |
| generator_minus_owner | 25 | 669–693 | 780,240 | 513 |
| generator_minus_row0 | 36 | 694–729 | 25,409,312 | 126,084 |
| generator_minus_row1 | 34 | 730–763 | 23,904,320 | 78,236 |

按 label 汇总，8 个 `modal.actuator_validate:request` 有 402,480 visits，8 个 `modal.actuator:request` 有 372,184 visits；5 个已保存 `gain.target_free_probe.request` 有 239,061 visits。6 个完整 forward return 合计 98,376 visits。它们是请求/返回保全的真实结构负担，不能仅以末级 output 数组大小估算完整记录费用。

完整 6 个 stencil 的节点字节可从其原 graph descriptors 单独定位并与 CAS descriptor 核同：

| 原 packet 顺序 | 模态 | parts | nodes | node bytes |
|---|---:|---:|---:|---:|
| packet SHA3236… | I | 1 | 3,844 | 653,949 |
| packet SHA3236… | A | 2 | 32,005 | 4,428,380 |
| packet SHA3236… | V | 1 | 30,724 | 3,707,137 |
| packet SHAd5b3… | I | 1 | 3,844 | 653,325 |
| packet SHAd5b3… | A | 2 | 32,005 | 4,436,380 |
| packet SHAd5b3… | V | 1 | 30,724 | 3,705,769 |

这些 packet 身份的完整原值与每个 part/node/capture pin 都在机器可读报告中。不能仅凭表格顺序替换为另一 cohort 行号。

## 6. 不能由 INDEX 推出的精确归因

原 INDEX 的 `entries` 只保存每个 entry 文件的 bytes/SHA 和 phase/label，没有逐 skeleton 图的 parts、node hashes、数组槽和完整 DAG 内容。因此它不提供“某个 phase 消耗了多少唯一 skeleton node 字节”的精确分解。这个量需要原 entry/part 数据，不能把逻辑 visits 按比例分配成唯一 bytes。

`unique_node_blob_bytes` 是按两种 encoding_role 各自去重的累计量，INDEX 没有 skeleton 角色的完整 hash 集合。本报告不擅自假定 skeleton/stencil 两集合绝无交集。由现有 metadata，只能给非 node raw 唯一字节的保守区间 **[90,062,285, 106,646,748] B**；不把区间任一端冒称精确分类值。

同样，2337 个 CAS descriptor 是全部已经登记的 blob，但缺少 closed-entry→所有 raw blob 的完整依赖关系，不能从本次报告确定是否有失败图先写的未闭合 fragment，也不能自动删除所谓“孤立”blob。所有原件保留。

## 7. `INDEX.failed=false` 的真实含义

原 INDEX 中该字段确为 **false**，PROCESS.passed 则是 **false**。这不是两次不同执行：旧 Store 只在 projection、candidate mismatch 或 comparison 等特定异常路径设置 `self.failed=True`；普通 `_encode` 的 node-byte gate 直接抛错，未统一更新该旗。

所以 `INDEX.failed` 不能独立用作全程成功门。完整运行结果必须读 PROCESS/normal/receipt；本次错误 traceback、exit1 和缺失后续返回是决定性事实。`complete_readback.passed=true` 只表示已经存在的完整 prefix 图能够读回。新 consumer 必须保持这个区别；本报告没有回写原 INDEX、PROCESS 或 source。

## 8. 对已冻结 V1R1 无损表示修订的含义

本实际库存支持把问题定位到旧表示层的 skeleton 累计门，而不是修改科学矩阵、把 gain 当比例计算费、提高上限或删掉完整对象。已另封的 V1R1 用明确有界 flat scalar tuple 的完整二进制字表示，同时保留每 logical tuple instance、同对象别名、等值但独立 tuple 的区分、原 stencil 结构和跨边界别名拒绝；其正确性仍以独立 source peer 与未来实际读回为准。

本库存没有运行该新编码，因而不报告新的 node/raw/disk 消耗，也不承诺 20 forward 全矩阵一定在旧 16 MiB/232 MiB/240 MiB 门内通过。原 480/60/540 秒、3 GiB AS、全部原价/科学定义和完整失败保全仍不能因这次数据而静默改变。

## 9. 可复核材料

`source/inventory_saved.py` 仅使用标准库，对两个已固定 JSON 做完整 SHA、descriptor 相加、entry/return-count/typed report 关联。一次执行的原请求、工具返回和完整机器报告均保留；报告中的 3,919 个字段级检查不是科学实验数。

`metadata/RESULT.original.json` 为 1,099,369 B，SHA `8264720d2aeabc6b4c8434ef1f3aafeee94e7bdfd927b69a304a4172c4d60b4b`，包含全部 763 条 entry/比较/typed 关联、全部 phase/label 汇总、原错误与所有具体限制。原 INDEX/PROCESS 和四件相关旧源码另存 `inputs/`。所有物理原件及数学失败仍保持原身份，未做任何科学重放。
