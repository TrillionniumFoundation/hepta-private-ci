# 有序 rank-one v2：对称性修复通过，总等价门仍失败

这次新版本实际完整执行了冻结协议，但 `RESULT.json.passed = false`、内层退出码 `1`。修复使三个子进程的所有 snapshot 都通过原严格 Gram 对称性和正定性检查，三个实际 `propose()`、raw-statistics 合并求解、两次拒绝都执行完成。总失败来自预先固定的候选差异阈值，没有改阈值、筛掉候选或重跑挑选结果。

## 实际数值

| baseline 批宽 2 与两个独立批宽 1 分片的比较 | 最大绝对差 | 最大归一化差 | 冻结 1e-10 阈值 |
|---|---:|---:|---|
| returned features | 2.861898451512676e-11 | 2.861194163201572e-11 | 通过 |
| raw Gram | 3.0855614070735005e-11 | 3.0756314045556194e-11 | 通过 |
| raw cross | 5.723796545238635e-12 | 5.7199088669925295e-12 | 通过 |
| proposed weights / bias | 3.5801415998459873e-10 | 3.45384712269183e-10 | **失败** |

归一化差为 `abs(a-b)/(1+max(abs(a),abs(b)))`。以上四项都不是逐位相等。充分统计量的分组加法变化，以及原 BatchedFlow 在不同 batch 宽度下返回的浮点特征差异，意味着不能把两个候选称为对完全相同数值设计矩阵的等价求解。本轮没有将差异归因于任何单一机制的额外实测，也没有重新生成特征消除它。

`results/FLOAT64_CASES.json` 以实际 baseline 的四行作为共同参考，SHA256 `0d99143d951524f207a5a8afacdf78493eba19afc4066cc2e7f4c6cad1c69fa7`。`results/FLOAT64_PARTITION_CASES.json` 使用实际分片返回的四行，SHA256 `07f832710ef0b64318336ed4e8aa8aa15ab54acfd99198ee18259522e4a27093`。两者各为 3072 B，包含同一组四个实际 proposal 的完整 FP64 bits。local candidates 只拟合各自两行；它们不被称作四行目标的最优解。对这两个明确不同的参考矩阵进行精确二进有理数后验分析，是独立算术复核，不是补做原等价门或改变其结论。

重复 source IDs 在改变 delivery name 后仍被拒绝；另一 observation law 的有效哈希 epoch 也被拒绝。两次拒绝前后 accumulator digest 都为 `7fc63f25f0d8a9d9055bf870ee0bb9d27a304e9bcd5c232c4820166c00954070`。这是固定本地研究 harness 的实际结果，不是持久化多 owner 事务或来源认证证明。

## 完整成本与来源

- 新版本：6 次 observe、8 个 forward examples、3 次 actual propose、1 次 merged solve、0 backward。
- 连同原失败版本：11 次 observe、14 个 forward examples、5 次 propose、1 次 merge。不同旧 unit rows 仍为 4，新 task episodes 为 0。
- 新内层完整墙钟 31.057940284 秒，harness 墙钟 30.113615205 秒；这是含导入、冷进程、检查的耗时，不是全系统训练性能比较。
- Colab / sunfo / CPU，request `hepta-hcsn-epoch-rankone-4379-v2`。最初一次账户准备查询失败，inspect 确认 `PLANNED` 且无 effects / receipts。经只读核对原 CLI 的明确续进规则，同 request 续进到唯一一次 runtime allocation、kernel submission 和 run submission。没有重放任何未知远程 effect。
- provider 最终 `COLLECTED`，释放回执确认 `phase=released`、release submit attempts 为 1。传输成功不改变科学实验失败。
- 原始云端完整归档 83652 B，SHA256 `d84e85217fc4332332991633b0fa546546c7767e9c252d6f29fb29910fabbe27`。所有逻辑文件和新输入归档的 14 个固定文件逐字节核对一致。`results/FILES.json` 列出所有公开结果与完整进程回执包身份。

`SOURCE_DELTA_REVIEW.json` 还用 AST 核对：旧与新 `validate_statistics` 完全相同；`StreamingRidge.__init__`、`snapshot`、`restore`、`propose` 完全相同，唯一方法差异是 `observe` 的有序累加。独立 learning RULE 身份已经更新；旧 producer 的失败保留在相邻目录。

## 下一具体接口

现有 3ffe 的 `HcsnShadowReadoutV1::load` 仍硬钉旧 backend 源 SHA；诚实携带新 backend 身份的 contract 会被旧入口拒绝。后续准备独立研究 consumer profile / entry，用新 source 与 RULE 严格绑定原始 v2 产物，保持旧入口的所有 pins 和行为、`DENY_ALL`，只验证冷加载和 read-only FP64 forward。即使新入口成功，也不代表通过本轮总等价门、生产 adoption、源认证或真实用户效用。
