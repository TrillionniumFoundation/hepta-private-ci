# Standalone whitening 严格包围：原失败与继任实际报告

## 结果

准确反例成立：原二维 binary64 反向求解返回 [0, nearest(1/3)]，第一 Q24 为 0；固定-bit 方程准确解的第一坐标为 -1/(3·2^14)，应取 raw -341。

继任唯一入口完成原 9 个固定案例，395 项独立语义检查全部通过。它保持旧数值域、核心、全部输入、预期期望数、精度和资源帽；唯一源码改动是 checker 的矩阵/行索引。没有 H、Rust、Reader、模型、owner、参数或旧 fixture 执行。旧生产 API 未改，实际 Rust whitening 尚未因此获得新保证。

## 首次失败完整保留

入口前原源包 381ac9debc91094fce70f9d9492071c6f3dafa20，71,461 B，SHA256 3723bc61e4feaa055359be84c2265b4029f7a08c02a1f0947b65f6e5274cc847，已全文回读。

首次入口完成第一个向量及其两个 interval 层：旧 raw 行 [0,5592405]；新严格 raw 行 [-341,5592405]。52 项核查后，checker 将保存的一行错误地与 expected 的整个单行矩阵比较而失败。其结果为 8,314 B，SHA256 347756185d1d3bbb05c7118ceb6e0eac51bbc75532de4292304b99456ccda7d7。后八个案例当次未执行。

原 first_error、完整第一案例输出和所有 counters 均保留；不是求解器没有返回，也不是数学反例不成立。

经 Root 明确同意，仅将 c.expected.legacy_raw 改成 c.expected.legacy_raw[0]。一行 unified patch 正反还原相等；没有修改数值期望或放松检查。

继任源包 c6b93431a2591f26fcdf48f8b63260a38524e2ad，94,794 B，SHA256 9942b1426c53d5d20e183c23b856b1f409de51ed5924ea212e8a05ff43f0279e，包含原失败及原 checker，入口前全文回读。

## 继任固定结果

| 固定输入 | 实际返回 |
| --- | --- |
| 原消去反例 | p64 的第一坐标包围为 [-342,-341] Q24 tick，诚实未决；p128 唯一 raw 为 -341 |
| 正 even half | 两个有限 grid 均未决；允许 exact fallback 后取 0 |
| 正 odd half | 两个有限 grid 均未决；exact 后取 2 |
| 负 even half | 两个有限 grid 均未决；exact 后取 0 |
| 负 odd half | 两个有限 grid 均未决；exact 后取 -2 |
| half 且不允许 exact | ambiguous_quantization；没有采用 raw |
| 真输出 200、原 maxZ=100 | outside_original_domain；没有 clipping 或扩大 bound |
| OriginalIncrement 有符号 ties | 原词准确值依次取 [0,2,0,-2,0] |
| 零对角 | 求解前 invalid_input / SingularTransform，保留该预期拒绝 |

每个准确 expected 解先通过原 words 上的 zL=s 核实；每个实际 interval 都包含该 truth。Checker 用独立的 sign/absolute-quotient parity，而核心用 signed floor/remainder。所有被采用 raw 都是准确真坐标的 RNE，误差≤半 Q24 tick，没有 EPS 放宽。

原 counterexample 的准确 residual 第二项为 2^-54，准确 solve error 第一项为 1/49152；当前旧量化误差字段不包含这一项。一般误差链的证明为 eL=r，倒向 b_j=(|r_j|+Σ|L_ij|b_i)/L_jj，完整 raw 误差≤b_j+|shadow_j−raw_j/Q|。

## 实际计数与范围

继任有 9 个 case 尝试；72 次 binary64 原词解码、8 个 shadow row、13 个 shadow component、7 个 exact residual row；13 个固定 interval 层、33 个坐标递推、148 个 grid roundings、4 个 exact fallback row。与预冻结计数全部一致。

统一有理核实际：18,432 守卫、2,040 个 rational results、4,664 GCD 步；最大 reduced 129 位、intermediate 1,075 位，远低于原 8,192/16,386 位帽。flow/exp/conditional atoms 均为 0。Checker 为 395 项语义检查，不与算术守卫混算。

继任 module.first_error 保留最后的预期 SingularTransform 拒绝；driver.first_unexpected_error 为 null。首次意外 shape 失败没有从档案中移除。总计是原失败入口 1 次和明确继任入口 1 次，不能写成从未失败的一次运行。

缓存端 3 ms（原失败）与 10 ms（继任）只是执行记录，不是生产 Rust 或模型性能。继任结果 58,230 B，在固定 2 MiB 输出帽内。

## 剩余边界

这是可复用的数学 reference 与严格包围方法，尚未改造 main Rust 的 receipt/stronger-profile 接线。Digest32 和 authority gate 未执行；没有伪造生产 receipt。对于原域内极小对角、条件数或巨大分母，有限工作帽可能返回 budget_exhausted；跨 RNE 边界只能未决或得到另一份明确 exact 证明。

输入原词被当作准确实数，不包含上游估计误差、测量不确定性或新坐标模型误差。未决不派新下游动作；已经发生的数值计算仍完整计费，不能退款或免费。
