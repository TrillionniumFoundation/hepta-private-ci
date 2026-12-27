# NDU 递归信用分配与 Q32 误差界：实际验证结果

日期：2026-12-27。冻结源提交：0d14e7d04e404c28b3617b44ae051d1a0d11bf06。
本文件记录冻结协议之后实际执行的结果；原始、未裁剪结果为同目录 RESULT.json。
结果 SHA256：dff5afe8833100f43855a6104ccc2e056869561d339841a893aaf7cd730b202b，119591 字节。

## 1. 本片解决的问题

全局 NDU 不能简单作为所有细胞共享的一个局部更新标量。即使局部 action score 正确，跨时间、跨状态传播时也必须保留递归 aggregator 对 continuation 的导数。本片给出固定有限状态模型的精确递归梯度，以及与当前 Rust NDU 数值实现一致的定点舍入误差界。两者分别处理信用归因和数值判定，不能互相替代。

生产源码对照冻结在 26eb2d635916be55600fdd1c47cc4d07d24e2805；审阅的 main 48370c50f61ca13cba5eb4d33c0f5df3a7fd13bf 没有修改这些源码。具体文件和 SHA256 在 PROTOCOL.json 中。DERIVATION.md、credit_exact.py、quantization.py、run_exact.py 和 PRERUN_MANIFEST.json 均先于本次执行推送。

## 2. 递归梯度

设有限状态、动作及有限 horizon，P、初始分布、终值、reward 和 aggregator 固定，对可微策略 πθ 求导。记

\[
c_t=\sum_a\pi_\theta r_t,\qquad
z_t=\sum_a\pi_\theta P_tV_{t+1},\qquad
V_t=F_t(c_t,z_t).
\]

令 \(f_t=\partial_cF_t\)、\(k_t=\partial_zF_t\)，则

\[
g_t=b_t+k_tP_t^\pi g_{t+1},\qquad
b_t=\sum_a\partial_\theta\pi_\theta(a\mid s)
       [f_t(s)r_t(s,a)+k_t(s)q_t(s,a)].
\]

从 \(\alpha_0=\mu\)、\(\alpha_{t+1}=(P_t^\pi)^\top(k_t\alpha_t)\) 得

\[
\nabla_\theta(\mu^\top V_0)=\sum_t\alpha_t^\top b_t.
\]

α 是导数传播权重，不应被当成归一化占用概率。参数依赖的 transition、reward、aggregator、初始分布和终值都需要各自链式法则项。冻结前独立审查发现 transition 扩展说明需要明确：\(\sum_a\pi(\partial_\theta P)V\) 是 \(\partial_\theta z\) 的项，进入 \(\partial_\theta V\) 时必须再乘 k；现存冻结文稿已修正，固定 P 的主定理与测试不受影响。

离策略形式使用包含当前动作的累计重要性权重 W，以及不含当前时刻 k 的前缀乘积 D。行为策略必须覆盖目标策略支持，使用相同 P 和初始分布；q、k 的模型正确性、重要性权重方差和真实反馈来源仍需单独保证。本片没有把模型内恒等式当成真实环境中的无偏估计结论。

## 3. 与生产 Rust 一致的数值界

生产 NDU 路径最多 512 个事件，discount 在 [0,1]，输入和终值均在共同 bounds 内。Q32 乘法使用 nearest/ties-even，随后以 i128 加法并 clipping。比较对象是使用相同已经表示成 Q32 的输入、相同 clipping 的实数递归；不包括输入量化之前的误差。

令 \(S=2^{32}\)，则每步

\[
e_t\le d_te_{t+1}+\frac1{2S},\quad e_T=0,
\qquad e_0\le\frac H{2S}.
\]

两个候选差值严格大于各自误差界之和，才足以保证这个实数比较对象的符号；相同 H 的保守阈值为 H/S。H=512 时阈值为 1/8388608 个效用单位。这只是数值误差门槛，不包含统计不确定性、模型误差、资源成本或结果来源信任。

HIA plasticity 的 Q32 乘法是 toward-zero，不能直接沿用这里的 half-quantum 界。实际负例 raw inputs (1,3221225472) 在 toward-zero 下返回 0，nearest/ties-even 返回 1；前者的实数误差为 3/(4S)，超过 1/(2S)。

## 4. 冻结后实际执行

命令：

~~~sh
python -B run_exact.py /tmp/cell-ndu-credit-results-3aaa-r1
~~~

执行环境 Python 3.12.16；进程实际观察到 RLIMIT_CPU=115 秒、地址空间 1 GiB、文件 16 MiB、core dump=0，并设置 120 秒 alarm。实际 CPU 3.42626212 秒，wall 3.964865382 秒，exit 0。该片是短小精确算术验证，没有新原生调用，也没有修改生产状态。

| 验证 | 实际结果 | 解释 |
|---|---:|---|
| 两状态、两动作、有理数模型 | 24/24 一致 | horizon 1/2/4，四个参数点，γ=0 或 1/10 |
| 三种独立梯度构造 | 完全相等 | dual 全展开、反向 adjoint、完整行为前缀枚举 |
| 行为动作前缀 | 2912 个 | 使用精确 Fraction，不靠浮点近似判等 |
| 传播时误用单位系数 | 16 个案例不等 | 保留真实局部 b，只改 alpha 的传播 |
| 传播时误用固定线性折扣 | 8 个案例不等 | 非线性 continuation 导数确实有作用 |
| 缺失目标支持 | 明确拒绝 | 没有用零权重掩盖不可识别动作 |
| 小尺度单步穷举 | 128871 条全部通过 | S=4/8/16 的明确有限域；不是全 Q32 穷举 |
| 真正 Q32 多步路径 | 20 条全部通过 | H=1/2/8/64/512，各四类输入 |
| 满足严格数值 margin 的成对判定 | 149/149 符号成立 | 只统计满足预先定义阈值的 pair |
| 生产 golden vector | 完全一致 | raw [5755256177,4509715661,4294967296] |

研究 aggregator 为 \(F(c,z)=c+\beta z+\gamma z^2\)，β=1/2；它用于检验链式法则，并未注册为生产 evaluator。四类多步路径包括 i64 极值和单位折扣、接近单位的 represented discount、半折扣与正负一 quantum、固定种子的全 i64 输入。每步误差由精确 Fraction 检查，原始路径、状态、梯度、负控、输入摘要和执行约束全部保存在 RESULT.json。

生产 golden 的 discount 使用精确表示值 3435973837/S，而不是把它替换成理想 4/5。

## 5. 闭合范围及下一步连接

本片闭合了固定模型下“非线性递归 NDU 的跨期信用权重是什么”以及“当前 NDU Q32 evaluator 在同 represented inputs 下的确定性舍入误差门槛”两个具体推导和验证项。

仍需真实环境或系统接口完成的工作：

- 将行为 propensity、完整前缀、来源和延迟结果绑定到真实执行记录；缺支持不能由算法补造。
- 为不同 cell 的 score、eligibility、q/k estimator 建立实际实现及独立评估，记录估计偏差和方差。
- 在 candidate promotion 中同时计入数值阈值、统计下界和完整成本；算术正差不能单独授予采用权限。
- 保持生产整数 evaluator 与用于优化的实数 relaxation 语义分开；后者梯度不是离散整数映射的导数。
- 在真实 neuron owner、canonical stages 和独立 evaluation 的连接完成后，再判断是否存在可重复净改进。

本片没有把 24 个研究模型案例或 20 条路径当成七类细胞、通用 RSI 或全仓完成的证据。DERIVATION.md 提供一般条件下的推导；有限执行结果负责检查该推导的具体实现与负控。
