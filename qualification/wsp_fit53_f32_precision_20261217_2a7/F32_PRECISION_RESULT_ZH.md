# Fit53 F32 精度资格：发现一个会传播到根收益的量化缺陷

日期：2026-12-17（America/New_York）。四臂协议先冻结于 [a70512a0](https://github.com/TrillionniumFoundation/hepta-private-ci/commit/a70512a02aa8df76c9d6c5bbc9461fe261ca2280)，随后只执行一次。原始全部结果、三个 F32 完整文件及逐状态回放均保留。

## 结论

**原 FP64 v2 的完整 reference 保值证书不能直接移交给 F32 参数文件。** 在 33 个已曝光设计世界上，v2 的 F32 存储只改变 1 个动作，却使两条固定 law 各有 5 个状态受损，并让 1/33 个根收益下降。问题发生在 near-zero 比较余量；它不是实际平局，也不是底层物理算子失效。

这里始终是 **F32 参数存储 → 全部四张量转 FP64 → 原始 Actor FP64 运算**。没有运行 F32 全算术、HIA 全模型推理或生产交易。

## 严格四臂结果

| 比较 | 动作改变 | 每 law 受损状态 | 受损根 | independent 根差均值 | learned 根差均值 |
|---|---:|---:|---:|---:|---:|
| parent_f32 − 原 parent_fp64 | 0 | 0 | 0/33 | 0 | 0 |
| reference_f32 − 原 reference_fp64 | 3 | 3 | 0/33 | 0 | 0 |
| v2_f32 − 原 v2_fp64 | 1 | 5 | 1/33 | −0.00705066595 | −0.00746158893 |
| reference_f32 − parent_f32 | 157 | 2 | 0/33 | +0.04697042645 | +0.04594129714 |
| v2_f32 − parent_f32 | 175 | 0 | 0/33 | +0.03991976050 | +0.03847970822 |
| v2_f32 − reference_f32 | 28 | 5 | 1/33 | −0.00705066595 | −0.00746158893 |

v2_f32 仍在相对原 parent 的全状态比较中保持不退，337 个状态、8 个根改善；但它已经丢失原 v2 相对更好 reference 的保值属性。reference_f32 则在 train_02 两个状态和 validation_07 一个状态退步，根值未变，进一步说明只看根平均或检查父版本安全不足以完成部署资格。

重新运行的 parent_fp64 与旧缓存 80,712 个 score 字逐 bit 完全一致。各 F32 臂每个状态的 5 个非固定 score 均出现字变化，但绝大部分没有改变决策。三臂相对各自原 FP64 版本的最大 score 绝对变化分别为 2.6871e−8、2.6688e−8、2.5614e−8。所有臂均无 exact maximum tie。

## 单一 v2 翻转的完整定位

状态是 `train_06 / 87`：tick 4、budget 3、无 observation history、未 broken、无 pending、charges 0.0375。

| 分数 | 原 v2 FP64 | F32 存储后的原 Actor |
|---|---:|---:|
| WAIT，动作 1 | 0.41696204131621617 | 0.4169620461738194 |
| READ，动作 2 | 0.4169620413016643 | 0.4169620478683387 |
| WAIT − READ | +1.4551859717e−11 | −1.6945193027e−9 |

旧策略有唯一最大值；其余量接近旧求解器的 `2^-36` 数值 guard。原编译器对编号更大的 unsafe 动作允许 0 理论 margin，因而这个约束可以落在仅有数值 guard 的边缘。F32 后 READ 超过 WAIT，并沿完整 continuation 链传播：train_06 根值 independent 下降 0.23267197647，learned 下降 0.24623243458。

通过保存的 mass / bank、原 public_features 和冻结矩阵重构 hidden，两臂 continuation 输出均逐 bit 匹配已保存的实际 Actor 输出。hidden 最大绝对变化 2.0396448065e−8。把 WAIT−READ 的线性读出按保存 binary64 词解释为精确有理数，变化分解为：

| 来源 | 对 WAIT−READ 的影响 |
|---|---:|
| hidden 改变，固定旧 head | +5.1825950752e−10 |
| head / bias 改变，固定旧 hidden | −2.2273309893e−9 |
| head × hidden 交叉项 | +2.7408468925e−16 |

两个实际 FP64 dot 的残差均小于 7e−17。主导因素是 head/bias 的 F32 存储舍入，hidden 变化反而部分抵消这次翻转。这段后验归因只是已保存数据的数学重构，未新增 Actor.predict、模型选择、优化或数据曝光。

## 实际执行与证据范围

四个网络张量为 w1[48,85]、b1[48]、w2[4,48]、b2[4]，共 4,324 个 F32 字。每一文件全部读入原 Actor，非 network 物理模板与所有解析表不变，mass / bank 跨四臂一致。parent_f32 到 reference_f32 或 v2_f32 各改变 244 个字。完整文件 SHA：

- parent_f32：`f4ffb8bb33d261299accdef21610ab4b09f7e090848664e719a0dc91cad83bfa`
- reference_f32：`efc21b8894755367d893449e132eb896b80e963ea0c37079cfdfc82ef657fcf2`
- v2_f32：`33408beb3050899eda03d4cf531ce9d1c8b1ff71b4c08432463a0384b8ec24fe`

一次执行完成 53,808 次原 Actor 前向、264 次完整双 law DP、107,616 次精确状态值更新、80,712 次旧值 Bellman 代入；外层耗时 8.389 秒，峰值 RSS 101,852 KiB。输入和源码执行前后 SHA 全匹配，CPU 数值 profile 与上一版 v2 相同。零训练、零新世界、零新种子、零 fresh holdout；不能把这些已曝光设计世界升级成统计外推证据。

下一版必须单独冻结：实际 F32 W1/b1 对应的 hidden、所有 unsafe 比较的正 margin、一次求解后的一次 F32 舍入、舍入后明确保留的有效余量，以及完整原 Actor / reference 状态值检查。本报告的失败与数字不会由后续修复覆盖。
