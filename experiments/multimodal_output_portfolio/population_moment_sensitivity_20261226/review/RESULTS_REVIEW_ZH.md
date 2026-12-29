# Population C/B/Z 完整导数：实际交接

本片完成了完整实数推导和一次固定小型有理数核对；原 native weighted-law 的 25 项测试没有重跑。原生补丁已由 root 发布到 7325316fbbe76bead42668dbfd06b98a3d5706a9，本片没有修改它或任何 consumer/RunStart。

## 主要结论

在 p_i=w_i/Σw、a_i=x_i−E x、b_i=y_i−E y、C=E aaᵀ、B=E baᵀ 的同一条件律下：

- dot C=Σ dot p aaᵀ+Σp(dot x aᵀ+a dot xᵀ)；
- dot B=Σ dot p baᵀ+Σp(dot y aᵀ+b dot xᵀ)；
- C 正定时 dot Z=(dot B−Z dot C)C⁻¹；
- 给定 barZ=G，D=GC⁻¹、barC=−sym(ZᵀD)，再回传 raw weights、increment、continuation 及均值；
- RatePerSecond 必须同时微分 C/h 与 RHS B/h。显式存储 h 项相消，物理增量含 sqrt(h) 的链式项仍然存在；
- 两个正质量原子最多识别一维创新，不能支撑多维满秩 Z；
- 本层 current_fee 仍在实际 C0 cubic 反解外扣，branch 费用进入 continuation。共同费用虽从 B/Z 消失，仍改变均值和递归价值。

正文明确区分事件概率 p、输出资源配置 pi_out/alpha、离散路由 pi_route。只有实际控制到 law/state/continuation 的 Jacobian 才能把这些 cotangent 接回资源配置；没有将 raw weights 当四模态 portfolio。

## 独立精确例

三原子非均匀非线性例（全部费用在 theta 邻域为正）得到：

C=19/16，B=5/4，Z=20/19；
dot C=−5/16，dot B=75/128，dot Z=2225/2888。

完整方向分解为：

| 路径 | 对 dot Z 的贡献 |
|---|---:|
| 质量/概率 | 125/1444 |
| 状态 increment | 235/361 |
| continuation | 2/19 |
| 分支费用 | −11/152 |

四项之和精确为 2225/2888。中心化 JVP、独立 raw 多项式 quotient 和 VJP 配对均相同。省去任何一条路径都会得到不同有理数。

四原子、二维 increment、二维 utility 的方向为

dot Z = [[35731/30720, 30809/30720], [−4313/7680, 7493/7680]]。

包含均值 seed 的 JVP–VJP 配对两侧精确为 22628467/23181312。这一矩阵例核转置与中心化路径，参考没有调用被测的 centered JVP/VJP。

## 实际运行

唯一数学运行 job1a2b32964ac-d253-31343，desktop /usr/bin/python3.12，exit0、complete/durable，stdout568B/stderr0，未超时、无重试。

7 块、56 精确断言；22 个完整请求、21 个完整返回、1 个预期 rank 拒绝；63 个原件。直接算术包装器2274次，独立多项式系数包装器3066次。计数不冒称 Fraction 内部所有 bit operations。程序CPU 0.104690745s，wall 11.855798330s，包含逐返回持久化。

原 ZIP 30309B，SHA256 8acf1d68d5f5b5e3316e7a80597764b6613c0aa950115c63b399c9be4aed4877；RESULT SHA256 d53a4514ae1a678adb8f076650a7238135bc0990759ae31c25cb102dfb582f98。完整返回在 first_exact_q1；本报告不替代原件。

## 范围

这是数学链的完整证明以及固定精确例的独立代数核对。没有模型、银行、目标样本、codec、LP、Rust旧测试或 production adoption。本文没有认证普通 F64 的矩舍入误差，没有把 Q24/argmax/round 变成可微操作，也没有声称新的 native sensitivity API 已接生产。

接下来的最小实现增量应限于现有 hepta-ndu 数值模块：给 tangent 的同一线性系统求解和对应 VJP，并复用原满秩/条件数/residual 门。不能伪造 ConditionalMomentsV1 来借用 solver，也无需另造 RunStart 或调度层。任何真实硬输出收益仍走原全局 NDU/外部 CE 与固定 baseline 的独立接受程序。
