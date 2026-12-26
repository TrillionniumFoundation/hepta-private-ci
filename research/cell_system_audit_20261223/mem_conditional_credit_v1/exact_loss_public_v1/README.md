# MEM 同接受集合精确损失：实际 HIA 构建与 14 项数值结果

**新核已完成真实 B3 编译、实际 ELF 独立静审和一次固定 14 项原生资格。** 8 项合法输入结果正确，6 项数值域拒绝保持原输出字节，14 个 BEGIN 与 14 个 RETURN 完整配对，未知调用为 0。实际保留 owner 前缀的 Rust 消费仍是独立的下一步。

## 数值合同与为何需要该核

设 Q=2^24，m=k/4、m'=k'/4，目标整数总和 S=Σy，均在声明的整数域。对同一已接受集合：

```text
delta_numerator_q48 = (m' - m) * (N * (m' + m) - 2 * S)
delta_loss = delta_numerator_q48 / Q^2
```

该差值保留整数分子，避免先把两个损失各自舍入到 Q24 后，误将微小增损视为相等。Rust 的完整统计仍需保留 N、S、平方和及原参数/集合上下文；平方和仅在这个同集合差值中相消。负差值只代表此固定集合、固定平方代理的改善。

数值核允许 N=1..256；现有 owner 的连续已接受 use 最多 254 个，因为 WRITE 与 READ 同时消耗原 completed 上限，额外 WRITE/RESET 还会减少可用数。不能用数值 N=256 的案例代替真实 owner 容量证明。

## 实际构建与机器码静审

一次 B3 编译使用固定 ef784f65 编译器、完整 254 份来源与原 bootstrap；object 为 12,424 B，ELF 为 21,288 B。object 与链接 ELF 的 11,841 B text 完全一致。独立审阅核对 2,336 条指令和 251 个分支/调用；最大 native 栈增量为 6,800 B（含调用者返回地址，不含宿主已有栈）。

全部输入读取落在 192 B 输入内；24 个输出写覆盖恰好 192 B。六个正常拒绝分支均在第一次输出写之前，workspace 无解引用；ELF 无 DT_NEEDED 或外部 relocation。宿主仍负责有效指针、执行期间输入稳定、非空 overlap 拒绝及实际加载对象身份。

第一次正常 Colab 计划因所选账户繁忙而未取得运行资源，编译/应用调用均为 0；随后在已授权的本地 HeptaRuntime 路径完成一次构建和一次数值执行。没有更换账户重试来覆盖原拒绝。

## 14 项结果

| 例 | 状态 | 精确 Q48 差值分子 |
|---|---:|---:|
| l1-sixty-four-loss-increase | 192 | 211106232532992 |
| l2-sixty-four-decrease | 192 | -4398046511104 |
| l3-sixty-four-equal | 192 | 0 |
| l4-eight-grid-small-increase | 192 | 2 |
| l5-eight-same-credit-decrease | 192 | -12 |
| l6-n256-positive-bound | 192 | 18014398509481984 |
| l7-n256-negative-bound | 192 | -18014398509481984 |
| l8-identical-head-equal | 192 | 0 |
| r1-zero-count | 0 | 拒绝，零写 |
| r2-count257 | 0 | 拒绝，零写 |
| r3-old-off-grid | 0 | 拒绝，零写 |
| r4-new-above-domain | 0 | 拒绝，零写 |
| r5-target-sum-above-domain | 0 | 拒绝，零写 |
| r6-target-sum-i64-min | 0 | 拒绝，零写 |

较小的 +2 与 −12、以及边界的 ±18014398509481984 均得到精确原输出。超过 JavaScript 安全整数范围的差值在公开 JSON 中使用十进制字符串；受控原记录保留原始字节，未经过浮点 JSON 重编码。

本轮固定六项拒绝只覆盖 N、参数格点/范围与目标和范围。输入长度、输出容量、workspace 长度、magic、版本、空绑定、reserved 和 aliasing 没有新增动态案例，不能把这 14 项称为所有非法 ABI 情形的覆盖。

## 原件与成本

资格目录共 154 文件、81,334 B。根代理读取原完整结果、独立检查器结果和 14 份原 RETURN，并核对保留索引中的大小与 SHA。公开 [DERIVED_RESULTS.json](DERIVED_RESULTS.json) 只记录派生摘要与原件身份；完整原字节保留于受控存储。

14 次 f0 周围观测区间合计 453,273 ns，单次 21,931–66,856 ns；该范围包含 FFI/计时开销。原资格 wrapper 为 495,270,094 ns，本地 wrapper 写报告前为 907,236,652 ns，外层 h 为 1,261 ms。它们相互包含，不能相加，也不是端到端训练加速测量。旧 MEM/trace/forward、Reader、训练、正式数据、实际 owner 前缀的新调用均为 0。

下一步只把已有真实接受前缀、完整父/候选 head、上下文和此实际 ELF 接入同一个 Rust 消费者，限定至多一次新 exact-loss 调用。已有 21 次三核链与本次 14 项数值资格分别保留，不重复执行以凑覆盖。

## 公开源码

本目录的 ABI、固定协议及 source 下 13 份代码共 **15 文件**，保持原被测字节不变；对应完整大小与摘要见 [PUBLIC_SOURCE_MAP.json](PUBLIC_SOURCE_MAP.json)。[exact_loss.hepta](source/exact_loss.hepta)是实际编译文本，[generate_exact_loss.py](source/generate_exact_loss.py)是与其逐字核对的生成源，[exact_reference.py](source/exact_reference.py)提供独立整数参考。

两份包含私有宿主位置的部署清单未重新公开。公开索引保留它们的身份及编译器版本/摘要，但不是旧运行的原 manifest 或可复用授权。构建脚本仍要求真实 compiler export、bootstrap、recovery receipt、完整源清单和输入绑定；本目录供源码复核，新位置的运行需以实际路径形成自己的清单。冻结协议中的“尚未执行”字段是事前协议内容，实际执行状态见本 README 与 DERIVED_RESULTS.json。
