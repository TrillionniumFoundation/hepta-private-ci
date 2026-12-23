# MNIST 原 q52 缺失批次：20 个正概率区间消失节点的定位

## 结论

对三个已保存的 seed 7103 / edited c=-10 批次各解码一次，检查全部 9,600 个 post-T 动作节点，发现 **20 个坏节点，恰好来自 3 个输入**。原先 96 条 edited q52 缺失中，其余 **93 个输入**在本次检查的 actor1 分布中没有单独触发该 guard；它们因原逐 arm 整批处理而同时缺失。原缺失 mask、P/q 评分及 c 均未更改。

本诊断实际 H 作业 `1a2a2ac76f0-d253-129dc` 已 succeeded / exit 0，output complete、durable、terminal confirmed；stdout 86 B、stderr 0 B，均完整 EOF。170 项核对通过，20 项固定输入的 size/SHA 首末相同。只有 3 次 NPZ 解码，模型 forward、叶评分、旧/新 compiler、RNG 调用均为 0。

## 三个批次的确切位置

以下批次编号、local b 和 token 索引全部从 0 开始。所有坏节点的第二个 token 都是 j=9，均为 T 之后选择 I（动作 index 2）的正概率槽。

| 批次 | 文件 | 输入 ID | local b | 初始 token i | 坏节点数 | 随批缺失但未单独触发的输入 |
|---|---|---:|---:|---|---:|---:|
| 135 | BATCH_04320.npz | 2004327 | 7 | 0,1,4,5,7,8,9 | 7 | 31 |
| 240 | BATCH_07680.npz | 2007695 | 15 | 0,1,2,3,4,5,6,7,8,9 | 10 | 31 |
| 290 | BATCH_09280.npz | 2009294 | 14 | 0,5,9 | 3 | 31 |
| 合计 | 三个原文件 | 3 个输入 | — | 全部 20 个前缀 | 20 | 93 |

这里的 3200 行不是 3200 个输入。冻结 `model.tree` 的 `xt` 是 `[B,i,j,96]`，actor 概率为 `[B,10,10,3]`；旧 `quantize` 在失败前 reshape 为 `[-1,3]`。因此扁平行号为 **r=100b+10i+j**。本诊断还核对了四维原概率与扁平失败概率的 C-order 字节完全相同，未靠行数猜映射。

## 保存的 binary64 证据

全部 20 个节点都有相同结构：

- 动作顺序为 STOP、T（非法）、I；legal mask=[true,false,true]。
- 保存 p 为 `[1.0, 0.0, ε]`，其中 ε 严格大于 0。
- 保存 CDF 为 `[1.0,1.0,1.0]`；lower 为 `[0.0,1.0,1.0]`；width 为 `[1.0,0.0,0.0]`。
- 失败的是 I 槽 `p>0` 而 `width=0`，不是非法 T 槽、非有限值或 p 已下溢为零。

20 个 ε 的最小值为 `4.93412662586576e-17`（hex `0x1.c717c56054418p-55`），最大值为 `1.1019415948982208e-16`（hex `0x1.fc2e4d24fd98dp-54`）。全部小于 `2^-53`。这些是原保存值；没有重新计算 softmax 或 CDF。

例如输入 2004327、i=0、j=9、r=709：

| 数值 | 保存的精确 hex |
|---|---|
| p(STOP) | `0x1.0000000000000p+0` |
| p(T) | `0x0.0p+0` |
| p(I) | `0x1.cd55cf9c3ec3fp-54` |
| CDF(STOP)、CDF(T)、CDF(I) | 均为 `0x1.0000000000000p+0` |
| I 区间宽度 | `0x0.0p+0` |

原 softmax 的浮点 p 向量允许舍入误差；将保存 p 当精确 dyadic 数时，此例元素之和为 1+ε，而不是字面有理数 1。旧代码先用 binary64 cumsum，再除以末端累计值；保存结果已显示 I 区间消失。本次没有追溯重算中间累计值，也没有把新“精确比例再归一化”profile 冒称原 P 或原 q52。

原 helper 的顺序是检查 CDF guard，成功后才计算 midpoint cell counts。因此本次事实是 **旧 q52 构造在产生该 actor1 的整数计数之前被拒绝**，不能把不存在的 counts 或终端 q 分数当作已测得的零。原文件中确实不存在 edited_actor_1_counts、edited_actor_1_cdf 和 edited_q_mass；失败保存的 CDF 使用单独的 failure 字段。

## 完整 mask 账本

| 原 guard 或补充观察 | batch 135 | batch 240 | batch 290 | 总计 |
|---|---:|---:|---:|---:|
| 检查的 actor1 节点 | 3200 | 3200 | 3200 | 9600 |
| 正概率槽宽度为零 | 7 | 10 | 3 | 20 |
| 正概率槽宽度为负 | 0 | 0 | 0 | 0 |
| CDF 非有限 | 0 | 0 | 0 | 0 |
| CDF 末值不等于 1 | 0 | 0 | 0 | 0 |
| p=0 槽宽度不为 0 | 0 | 0 | 0 | 0 |
| 合法动作 p=0 | 0 | 0 | 0 | 0 |
| 同批 baseline actor1 的坏节点 | 0 | 0 | 0 | 0 |

全部 20 个坏节点的三段前缀在保存的 P 因子和已成功生成的 q52 前缀计数下均为正：初始 token i → 根动作 T → 精修 token j。BAD_NODES.jsonl 完整保存三个 P 因子的原 hex/精确乘积和三个 q52 counts 的整数乘积/Q³。因此这些不是已证零支持的不可达前缀；这里仍不补造失败的第四段 q52 动作计数。

## 产物与复核范围

- `BAD_NODES.jsonl` 原样保留全部 20 节点；`BAD_NODE_INDEX.csv` 给出 ID、i/j、行号和 I 概率 hex。
- `ALL_NODE_MASKS.csv.gz` 保留全部 9,600 节点，`PER_INPUT_SCOPE.csv.gz` 保留全部 96 个缺失输入，不按好坏删行。
- 三份 `BATCH_*.saved_diagnostic_arrays.npz` 保存本次读取的 12 个原数组以及完整派生 lower/width/masks；它们是诊断子集，不冒称完整原导出文件。
- `SUMMARY.json`、`CHECKS.json.gz`、`INPUT_BINDINGS_PUBLIC.json`、`ACTUAL_EXIT_RECEIPT.json` 和公开 manifest 固定来源及真实退出。私有完整原始 H 回包、可执行路径绑定和前后身份在独立交付目录保存。

输入链为原导出 MANIFEST → seed RESULT/BATCH_EVIDENCE → 三个原 NPZ → 数组 SHA/shape → 映射与 mask；旧源固定在 publication `1bd6cd40ac4b806d381322673e2866a484a55ec1`，其中 `export_core.py` SHA 为 `2e0bebc3184b2a2c034a0829513c53d3813cd2ee0d27962af68b837cc7668408`，旧 `proposal_masses.py` SHA 为 `5d1eb7e9fb6b01f6dfae8cd941270e07337cd42fc59e9cce83d8848f9ba2cd96`。

本次只定位三个已失败批次，不逐数组重审其他 310 批或其他 seed；不重新评分、选 c、删负项或修改原 missing mask。后继正支持 profile 可以在资格通过后另用这些保存概率比较，但尚未执行新 profile，也没有据此给出新的质量、CE、速度或部署结论。
