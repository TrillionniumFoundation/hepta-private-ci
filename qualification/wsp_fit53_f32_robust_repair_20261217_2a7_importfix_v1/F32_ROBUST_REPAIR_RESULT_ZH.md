# Fit53 F32 reference 保值修复：实际完成结果

日期：2026-12-17（America/New_York）。原数学冻结及旧量化负结果见 [fe5abdc2](https://github.com/TrillionniumFoundation/hepta-private-ci/commit/fe5abdc21dbe81359d0962d37836060329eaaa02)。首次入口漏 `import json`，在科学 claim、模型/world/solver 读取前失败；原件保留。随后仅补这一行，全部数学、输入和预算不变，独立冻结于 [3c61c821](https://github.com/TrillionniumFoundation/hepta-private-ci/commit/3c61c82171f629dea0bf26a7da670b2ff8471778)，新目录只执行一次科学实验。完整方法和舍入证明见本目录 `FROZEN_PLAN_AND_PROOF_ZH.md`。

## 质量结果

**新完整 F32 候选在全部已曝光 design33、两套固定 law 上，逐状态保住原 FP64 improved reference 的完整价值。** 这关闭本次明确的设计集量化缺陷，不构成未知市场或未见世界保证。

| 比较 | 每 law 受损状态 | 每 law 改善状态 | 受损根 | 改善根 | independent 根差均值 | learned 根差均值 |
|---|---:|---:|---:|---:|---:|---:|
| 新 F32 − 原 FP64 reference | 0 | 56 | 0/33 | 0/33 | 0 | 0 |
| 新 F32 − 原 parent 策略 | 0 | 352 | 0/33 | 9/33 | +0.04697042645 | +0.04594129714 |
| 新 F32 − 前次有损 v2_F32 | 0 | 15 | 0/33 | 1/33 | +0.00705066595 | +0.00746158893 |

相对 reference 改变 28 个动作，相对前次 v2_F32 改变 5 个动作。33 个根值重新与 reference 完全相等，恢复 train_06 因量化丢掉的根收益。parent_F32 在前次四臂已逐状态证实与 parent_FP64 策略值相同；本次复核保存的完整 Bellman 值，没有计作新增 parent Actor 前向。

## 为什么修复有效

旧 WAIT 的唯一最大值余量约 1.46e−11，接近旧数值 guard 2^-36；这不是 exact tie。F32 相对扰动约 1.7e−9，足以令 READ 胜出。本次用实际 F32 W1/b1、原 `represent` 和原单状态运算顺序重新生成 hidden；8,202 个分组与 witness 保持固定。每个 unsafe 动作一律使用 2^-14 正余量，连续解只舍入一次。

所有 hidden+bias 坐标满足绝对值不超过 1。逐字核验 head F32 误差 ε≤2^-22 后，每个 continuation readout 扰动至多 49ε；理想 terminal 函数 ±tanh(z/2) 至多 49ε/2，任意 score 差统一界为 98ε。因此 2^-14−98ε=79/2097152>2^-15。部署余量 2^-15 在执行前冻结，没有事后调小。

舍入后另用原有向 tanh 区间重算全部多项式约束，并对原 Actor 的实际 sigmoid/FP64 dot 逐状态检查，不能把理想函数界直接当作任意机器实现证书。

| 检查 | 实际结果 |
|---|---:|
| 连续 QCQP 约束数 | 36,348 |
| 精确非负对偶支持 | 46 |
| 连续目标 gap 上界 | 1.5334309204e−11 |
| 舍入后比较 slack，已扣 2^-15 | ≥3.0492456774e−5 |
| 实际 witness−unsafe 分数差 | ≥6.1013580685e−5 |
| 原 Actor unsafe 选择 | 0 |

31,888 条实际状态比较全部通过；最小实际余量精确值为 274780739239/4503599627370496。

## 参数距离与最优性范围

最终 head 相对 parent_F32 的范数为 **0.08712585370953263**，reference head 到同一中心为 **0.10591780024943252**，减少 **17.7420%**。共同 W1 charges 列删除不计入 head 半径；包含 W1 的完整网络修改范数为 **0.5005696883875494**。不能把 head 百分比当作完整网络同幅缩减。

强凸对偶 gap 只证明固定 hidden/witness/margin 连续 QCQP 的近最优性。最终 F32 候选具有独立可行性和原 Actor 价值证据；没有证明离散 F32 参数格、所有 witness、所有架构或未知 law 的全局最优。

## 完整文件、成本和边界

`CANDIDATE_FROZEN.safetensors` SHA256 为 `4fb6dc02dfd1ed5f6c7622efbe61d0d7650dd195fa3d0a356a12c482eb14e429`。它含四个完整 F32 张量、4,324 词；相对 parent_F32 改变 w1/w2/b2 三张量的 244 词。b1 虽未改动仍完整读取。物理表、confusion 及非 network 模板不变。私有补丁清单绑定每词旧/新小端字节，并提供全局/每成员有限 L2 上限 1。

科学运行 36.220 秒，峰值 RSS 439,696 KiB；单次 SLSQP 4 迭代、2.879 秒。完成 13,452 次原 represent、13,452 次原 Actor.predict、66 次完整 DP、26,904 次精确状态更新、80,712 次保存值 Bellman 代入。源码、输入、数值 profile 执行后匹配。

这里始终是 **F32 存储 → 全四张量转 FP64 → 原 Actor 运算**。原生 Rust/HIA owner 与真实完整 episode provider 是并行的独立软件资格，本结果不替代其记录，不授予部署资格。旧四臂量化损失和本次入口失败均保留；没有新世界、种子、test/Fresh128 读取、神经反向传播或 alpha 预算。
