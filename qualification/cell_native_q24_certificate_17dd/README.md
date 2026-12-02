# Q24 原生 readout 的条件最优性证书

本阶段把先前仅覆盖实数仿射目标的 ActionOnly ridge 证书，接到真实
`CellHeadV1::evaluate` 的整数执行。**源码 `6778e7d579ee6b7e6fcfe15ade036ac7f8e71c26`
通过 Neuron 包 329/329 项测试、0 跳过；scoped fix 和最终 fmt 均通过且源码不变。**

这关闭的是固定特征、原有 one-hot 标签与已声明训练集上的数值边界。它没有认证
teacher、数据使用许可、远程算力、有用性、独立泛化或最终候选采用。

## 实际改变

新增 `CellHeadActionOnlyStatisticsV1::certify_native_gap`，要求原父代样本及真实
encoder owner 产生的候选代 batch。它重新积累并比较完整行身份、Gram 与 RHS，
检查两个 batch 的输入摘要、特征摘要和实际特征值相同，然后实际执行候选的全部
action/value/uncertainty 输出。代次、绑定、冻结参数或输出范围不匹配时，不返回证书。

源码没有 relabel feature generation，也没有从普通持久化向量构造执行凭证。
计时包括重新积累、hash 与 readout 执行；生成两个代次 batch 的 encoder 工作在
此调用之前，需要由 host 另外计入总成本。当前代次耦合并未由本阶段解除。

原生 readout 对整行累加结果只截断一次。对第 i 个样本，令
`g_i = gcd(2^24, X_i1, ..., X_id)`，则每个输出的截断误差至多为
`(2^24-g_i)/2^48`。整数特征使这个误差对所有 Q24 参数都为零。

新证书把原仿射 gap、实际候选损失增量和所有有效 Q24 比较模型的统一截断界相加，
使用向上舍入。比较范围要求这些模型在同一训练集上成功执行、使用同一 prior，
并保持原 tail。详细证明、bias 正则化约定及 i128/u128 上界见 [PROOF.md](PROOF.md)。
动作之间没有足够分数间隔时，截断仍可改变平局结果，因此没有从数值界推导动作准确率。

## 原生资格与完整失败记录

| 事项 | 实际结果 |
| --- | --- |
| 初次 job | `1a237d2f3b0-e37d-e43`，明确 failed/exit 1，输出完整且终态确认 |
| 初次 test 命令 | 7.390 秒，exit 101；新测试的 `assert_eq` glob 导入歧义，编译未过，未运行测试 |
| 具体修复 | 显式导入 `pretty_assertions::assert_eq`；生产算法没有改变 |
| 修复后 job | `1a237d559ba-e37d-e69`，明确 succeeded/exit 0，输出完整且持久化 |
| `just test -p codex-hepta-neuron --offline --test-threads 2` | 329 pass、0 skip；命令 21.685 秒，nextest 8.749 秒 |
| `just fix -p codex-hepta-neuron --offline` | exit 0，11.682 秒 |
| 最终 `just fmt` | exit 0，2.317 秒；之后没有重新跑测试 |
| 源码记录 | 10,501 个物化文件，1,029 个明确稀疏省略；test 前后、fix 后、fmt 后 inventory 完全一致 |
| 编译并发上限 | 2；修复后的整条 gate 约 43 秒；没有新的模型训练或 GPU 搜索 |

五个新增控制覆盖整数特征零附加界、实际小于一 LSB 的损失差与 logits 平局、
改动来源/标签与代次/特征不匹配、仿射可认证但原生输出越界，以及极小/满位数
dyadic bound 的向上相加。原 encoder 是明确的合成投影，owner、batch、cold artifact
及实际 readout API 均来自生产实现。

## 可复查证据

- `native/gate_0` 保留第一次失败的原 receipt、runner、输入包与原日志。
- `native/gate_1` 保留修复后完整 gate 的对应材料。
- `native/transport.json` 保存两个原 job 的请求身份与权威终态，不用新调用覆盖旧失败。
- `native/inventory_base.json.gz` 与 `inventory_deltas.json` 可逐字重建两个 job 的三种
  完整源码 inventory；它们不是只有改动文件的清单。
- `native/source_verification.json` 保存从两个原生归档读出的 20 项源文件校验，分别
  与原 `37e73db...` 和修复后的 `6778e7d...` Git 对象逐字一致。
- `native/original_archives.json` 保存两个原完整归档的字节数、SHA256 与固定文件版本；
  本证据包共享重复 inventory，以免重复保存兆字节相同材料。
- `EXACT_Q24_BRIDGE.json` 是 0.123 秒精确 Fraction 推导控制；它不是原生执行证据。

运行 `python3 qualification/cell_native_q24_certificate_17dd/verify_native_evidence.py`
可核对完整 inventory 重建、原阶段日志 hash、原生源码 pins 与准确测试总数。该检查
只验证已保存证据，不启动 Rust 测试或训练。
