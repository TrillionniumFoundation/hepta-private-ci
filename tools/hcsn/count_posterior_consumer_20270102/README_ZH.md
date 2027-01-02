# 完整计数帧到连续先验参考状态

本组件补齐一条具体数值接口：完整 PCT1 帧 → 原截断 Beta 模型的精确联合后验与下一步预测 → 原 ContinuousCountBayes.step 可继续消费的 State。它不安装业务状态、不提交 owner 命令，也不结算成本。

## 当前有效证据

六个科学输入已按原冻结字节数、SHA256、Git blob 恢复。原 PROTOCOL.json 的 SHA256 是 4cd717464de5dc26d2c086c2e679a4e98e121515eeaba075455085f35f0cc9b0。

独立后继运行 pocket4_r1 已实际完成：HeptaRuntime 本地 CPU、Python 3.12.14、科学退出码 0、约 4.486 秒。六输入前后相同，完整 17 成员 ZIP 已回收并核验全部 CRC 和 16 个载荷摘要。原件 ZIP 的 Git blob 是 66e24b7c44cfccdab131beef22c0d35012a68f54，SHA256 是 82704af3f0f56985f6681dfd67f7d596b7da7add1ab5b79dc95f1b85a39a48ac。

包装源面向 Colab 的单文件契约，文件名因此保留 colab；本次实际运行后端是 pocket4，本次 Colab/Kaggle 执行次数为 0。原始结果位于 research/cell_system_review_20261231/count_posterior_consumer_20270102/pocket4_r1/。完整运行器和原协议也在 ZIP 内。

首次本地 R0 曾观察到退出码 0、29.063 秒和相同计数，但环境切换丢失其尚未持久化的原结果与日志。本交付不复造 r0 目录，不用后继结果替代旧原件。readout.py 和 qualify.py 的恢复字节与原冻结身份完全相同；后继执行另立身份和原件。

## 使用

从仓库根目录导入：

    from tools.hcsn.count_posterior_consumer_20270102.readout import read_count_frame
    from tools.hcsn.continuous_prior_reference_20261231.continuous_count import ContinuousCountBayes

    view = read_count_frame(
        frame_bytes,
        expected_history=(0, 1, 1),
        expected_frame_sha256=original_frame_sha256,
        horizon=64, p_alpha=1, p_beta=1, h_alpha=1, h_beta=1,
    )
    following = ContinuousCountBayes(64, 1, 1, 1, 1).step(+1, view.reference_state)

帧历史使用整数 0/1，原 step 使用 −1/+1。joint、evidence、forecast_plus 和后验矩为 Fraction；只有原 State 边界转换为 binary64。读取不推进 cursor。forecast_plus 指向已承诺前缀之后的下一观测；第一观测没有 hazard trial，非空长度 t 的前缀只有 t−1 次已发生隐藏转移。达到 horizon 后仍可只读计算下一步数学概率，但原 step 继续拒绝推进。

接口检查完整 66,688 字节、不可变 bytes、精确 tuple 整数历史、规范摘要、头、保留区、历史尾部、计数域及两个符号平面总量。它从完整前缀重算整数路径数，逐槽验证全部 8,320 个 u64，因此保持总量却伪造可达性的表也会被拒绝。摘要及数学一致性不证明真实观测来源，也不授予 owner 权限。

## 充分统计量与积分推导

与原参考相同：初始隐藏符号均匀；一条流内固定 p、h 独立；p 的 Beta(aₚ,bₚ) 先验限制在 (1/2,1)，h 的 Beta(aₕ,bₕ) 先验限制在 (0,1/2)。四个形状参数均为 1…8 整数，horizon 为 1…64 整数。隐藏符号以 h 翻转，观测以 p 与当前隐藏符号相符。

令 Nₜ(z,f,c) 为与当前观测前缀对应的路径数，z 为终点符号，f 为隐藏翻转数，c 为观测相符数。非空前缀内每条同类路径的权重是

\[
\tfrac12 h^f(1-h)^{t-1-f}p^c(1-p)^{t-c}.
\]

令 Iₚ、Iₕ 为相应归一化截断先验下的多项式矩，则

\[
W_t=\tfrac12 N_t I_h(f,t-1-f)I_p(c,t-c),\quad
E_t=\sum W_t,\quad Q_t=W_t/E_t.
\]

空前缀为两个符号各 1/2，矩总次数均为 0。非均匀初始符号需要额外保存起点分类；时间变化参数、任意耦合先验和其他观测模型不能直接继承此充分性。

既有 integral_table 提供精确比值 rₙ,ₛ=I(s+1,n−s)/I(s,n−s)。从 I(0,0)=1 开始，

\[
I(0,n+1)=I(0,n)(1-r_{n,0}),\qquad
I(s,n+1-s)=I(s-1,n+1-s)r_{n,s-1}.
\]

因此可用正有理数乘法构造所有归一化矩。代码复用原积分表，没有另设近似先验或做浮点证据归一化。

## 完整联合预测

确定 (z,f,c) 后，p、h 的条件密度仍分解，其均值分别为积分比值 p̄_c、h̄_f。令 a_z 在 z 为正时等于 p̄_c，否则为 1−p̄_c。对 t≥1，

\[
P(Y_{t+1}=+\mid Y_{1:t})
=\sum Q_t(z,f,c)\{(1-\bar h_f)a_z+\bar h_f(1-a_z)\}.
\]

空前缀去掉翻转项。先在类别内积分再混合，保留参数与符号相关性。后继原始 RESULT 中，均匀形状先验、历史 (0,1,1) 的联合预测为 183/320，三个全局均值代入为 72961/131072。原 step 因此消费完整质量数组，而不是仅三个均值。

## 单次 binary64 转换界

在 p 子区间 [5/8,3/4] 与 h 子区间 [1/4,3/8] 上，长度均为 1/8，x 和 1−x 均不小于 1/4。形状指数之和不超过 14，归一化常数不超过 1；总次数 n 的归一化矩因此至少为 2⁻³¹⁻²ⁿ。

t≤64 时，非零路径数至少为 1，非零 W 至少为 2⁻⁶³⁻²⁽ᵗ⁺max(0,t−1)⁾，从而至少为 2⁻³¹⁷。Eₜ 是不超过 1 的观测序列概率，因此非零 Q 也至少为 2⁻³¹⁷，不会发生 binary64 转换下溢。

在最近偶数舍入语义下，u=2⁻⁵³ 给出 |fl(Qᵢ)−Qᵢ|≤uQᵢ，整体 L1 转换误差及精确求和的存储总质量偏差均不超过 u，结构零保持为零。原模型用 math.fsum 检查归一化。此界只约束一次转换；它不是任意后续浮点轨迹或 native kernel 的统一误差证明。

## 后继运行的实际范围

| 检查 | 实际完成 |
|---|---:|
| 三种先验下全部长度 0…5 二进制前缀 | 189 |
| 八个冻结长参考帧 × 三种先验 | 24 |
| 原 ContinuousCountBayes.step 消费 | 378 |
| 独立枚举隐藏路径 | 61,422 |
| 畸形帧、历史、配置及摘要拒绝 | 24 |
| 原 horizon 拒绝 | 12 |
| prior 身份拒绝 | 1 |
| 断言 | 295,265 |

短历史 oracle 枚举全部隐藏路径，并用交替多项式积分；实现使用整数计数 DP 与正比值积分。长历史 oracle 使用组合计数公式与交替多项式积分。联合分布、证据、预测及短历史矩要求精确相等；原 step 后续浮点状态使用预先冻结的 10⁻¹² 绝对阈值比较。

子 Python 在 exec 前实际调用 resource.setrlimit，设置 CPU 120 秒、地址空间 512 MiB、单文件 8 MiB；科学墙钟 110 秒，为外层 120 秒预算留归档时间。无 pip 安装，无自动重试。纯标准库依赖，至少需要 Linux/Python 3.10。

长帧是已有参考字节，不是本轮恢复的新原生输出缓冲区。新 native 调用、业务 owner 写入和成本结算均为 0。真正的 owner 版本、观测收据、采用与写入仍需独立生产接线证据。
