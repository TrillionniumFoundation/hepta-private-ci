# 面向 Hepta RSI 的 HCSN 共享干细胞：实现与边界

本文保留首次设计与对应资格的技术说明；后续三档训练、完整 latent、冻结测试及新增角色的当前状态见 [HCSN_Stem_Architecture_Audit_20261227_ZH.md](HCSN_Stem_Architecture_Audit_20261227_ZH.md)。复现命令以 [源码 README](../../tools/hcsn/rsi_stem_20261227/README.md) 为准。

日期：2026-12-27。状态：新结构已实现并完成 CPU 数值资格。三档 foundation model 尚不能据此称为训练完成，架构质量最优性也尚未成立。

## 1. 选择与继承

选择仓库 Erlang 价格通道与两状态 renewal ODE 作为可扩展基元，提供 `HCSNStem` 事件/潜在状态接口。语言模型是单独的可选资格包装器。核心没有 FFN、可训练 norm、固定随机大主体或填充参数：每层只有 drive/time/gate/out 四个全连接矩阵及偏置，全部暴露给权重编辑器。

继承源固定为 `TrillionniumFoundation/hepta-private-ci@12ef25af15e40b53b44b277e61d799f670127b4a`：

- `tools/hcsn/erlang_flow_20261224/cell.py`，Git blob `9555bd0babd982f1d894c2437f3e5f63d753bcc0`。
- `tools/hcsn/erlang_flow_20261224/continuous.py`，Git blob `fceee125d239b35616499cd8426c688385523828`。

原始 `continuous.evolve` 根据旧边界构造率、在半步重估率；它不能直接进行仿射扫描。本实现明确去掉同层旧边界对率的反馈，率仅由本层输入给定。更改带来可结合的精确更新，同时削弱同层自主非线性反馈。它不是原始 RK4、live-feedback midpoint、Brownian QVI 或所有原生 HIA 机制的精确复制。

仓库已有真实 1,016,475,200 参数六层 AVText 及 CPU/GPU 编辑实验。核读 `billion_edit/RESULTS.md` 后确认：其七矩阵可写 4,980,736 参数；hidden direct 冷 NLL 4.1678，projection-only 为 4.0649；正确/打乱 hidden 标签之差的区间跨零。新的全体可编辑主体是工程候选，在同数据、预算、验收的对照之前不能称为“全仓最优”。已有原机 checkpoint 的证据也不表示当前执行器已取得它们。

## 2. 一个 HCSN block

输入为事件/潜在向量，先作无可训练参数的 RMS 归一化。矩阵方向统一为 `weight[out,in]`。drive/time/gate 分别计算驱动、内部时长与输出门：

- `drive_pre = W_drive x + bias_drive`。
- `dt = dt_min + (dt_max - dt_min) sigmoid(W_time x + bias_time)`。
- `gate = sigmoid(W_gate x + bias_gate)`。

默认内部时钟范围 `[0.05,1]`。物理事件间隔及单位需要另外绑定到输入契约，不能默认学习时钟等于现实时间。

在 `z = 0.825 - drive_pre` 计算原源归一化 equity、loss 与 jitter-averaged hit probability，记为 `(c,p,f)`。每维保持边界 `b` 与 ready mass `a`：

\[
\dot b=0.75\left(\frac{3c+9p+4af}{16}-b\right),\qquad
\dot a=0.5(1-a)-af.
\]

这是冻结率区间内的连续 Poisson-reset 占用动力学。`events` 是区间内 `a*f` 的积分期望计数，不是以终点符号冒充首达概率；两标量占用状态也不是一般连续扩散分布的充分统计量。

令 `lambda=0.5+f`、`a_eq=0.5/lambda`、`b_eq=(3c+9p+4a_eq*f)/16`、`r=0.75`。精确冻结率映射为：

\[
d_b=e^{-r\Delta},\quad d_a=e^{-\lambda\Delta},\quad
I=\int_0^\Delta e^{-r(\Delta-s)}e^{-\lambda s}\,ds,
\]
\[
q=0.25rfI,\quad r_b=(1-d_b)b_{eq}-qa_{eq},\quad r_a=(1-d_a)a_{eq},
\]
\[
b'=d_b b+q a+r_b,\qquad a'=d_a a+r_a.
\]

在 `lambda ≈ r` 处使用原源相同的 `expm1`/局部展开避免消减。BF16/FP16 权重下状态算术保持 FP32。输出为 `h + residual_scale * out(gate * 6*(b_new-.375))`，默认 `residual_scale=1/sqrt(L)`。层间稠密通信；下一层率依赖整个输入向量。因此整体仍然非线性，扫描只利用给定输入时的状态映射结构。

## 3. 稳定性和并行化究竟证明了什么

当 `c,p,f` 均在 `[0,1]`，ODE 在 `b=0,1` 和 `a=0,1` 的向量场都指向闭方形内侧，所以 `[0,1]^2` 是不变域。这是内部两状态的界，不能推出任意编辑后的 dense residual 输出、所有业务决策或整个 RSI 系统都稳定。

固定同一输入率时，状态差的线性映射为上三角矩阵 `[[db,q],[0,da]]`。由 `q <= 0.25*f*(1-db)` 得到无穷范数上界：

\[
\|M\|_\infty\le\max\{e^{-0.5\Delta},\ 0.25+0.75e^{-0.75\Delta}\}<1.
\]

默认最小时长 `0.05` 的统一上界约 `0.97531`。它只比较同输入下两条状态轨迹；跨层驱动会随下层状态变化，不能把该数值当作全网络收缩率。它也提示默认单 cell 最慢记忆大约几十步，长期 RSI 记忆仍需多时间尺度实测和外部 MemoryRead，不能以单 cell 稳定性代替长时任务能力。

两个 token 映射 `M2(M1(state))` 的组合仍为相同五系数形式：`db2*db1`、`db2*q1+q2*da1`、`db2*rb1+q2*ra1+rb2`、`da2*da1`、`da2*ra1+ra2`。实现提供顺序版本与 Hillis–Steele inclusive scan。后者有 `O(log T)` 深度、`O(T log T)` 工作量；目前没有融合成线性工作量 CUDA kernel，因此不能宣称扫描已带来实测 GPU 加速。

普通非线性 RK4 每子步需要四次场求值，并存在先前状态依赖；本项目已有批量 RK4 核精确复现它，但不据此虚构时间并行。解析新 profile 去掉了 rate feedback；HX 的边界表示和历史/头分离思路可借用，但 HX 的任务质量、编辑可达性或速度结论不能自动移植。
