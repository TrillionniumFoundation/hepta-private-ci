# 独立静态审阅：固定不应期重复事件层 VJP

审阅对象为开发中的 [manual.py](../../renewal_vjp/manual.py)、
[torch_bridge.py](../../renewal_vjp/torch_bridge.py) 及既有
[renewal_transport.py](../../renewal_transport.py)。
源码/语义指纹见 [source_snapshot.json](source_snapshot.json)。只核对数学和索引，
没有修改实现、运行正式探针、重跑已有资格或作性能测量。

**结论：本快照的 Volterra 反向递推、cohort 行对应、核/通量局部导数及物理参数
链式法则一致；未发现必须改变算法的索引或符号问题。** 这是固定数值求积映射
的一阶静态审阅，仍需其独立冻结后的数值资格，不能称连续时间梯度已经获证。

## 1. 先反传 Volterra 方程

设时间步长 h，不应期为 d 个时间步，R_{r,i} 表示在日历时刻 r 释放后、
在时刻 i 的首次触达密度。现有前向为

\[
J_i=f_i^0+h\sum_{\ell=0}^{i-d-1}J_\ell R_{\ell+d,i}.
\]

上端释放年龄为零，正 reset margin 的密度为零；下端 J_0=0。
因此代码省去梯形端点不会漏掉非零的半权重项。i 按降序反传时应为

\[
\bar f_i^0=\bar J_i,\quad
\bar R_{\ell+d,i}\mathrel{+}=h\bar J_iJ_\ell,\quad
\bar J_\ell\mathrel{+}=h\bar J_iR_{\ell+d,i}.
\]

`upper=i-delay_steps`、`reset_flux[delay_steps:i,i]` 与 `intensity[:upper]`
一一匹配；所有被更新的 J_l 均早于当前 i。bar_J[0] 不再传播是正确的，
因为 J_0 是固定零，而非一个依赖输入的首次触达值。

## 2. cohort 行对应与空间传播

第 i 段（从零计）开始时，旧行包含初始 cohort 及从 t_0 到 t_{i-1} 的 reset
cohort，共 i+1 行；本段新出生于 t_i 的 reset cohort 是最后一行。
因此 `lam=[bar_initial_flux[i+1], bar_reset_flux[:i+1,i+1]]` 长度为 i+2，
`lam[:-1]` 对旧行，`lam[-1]` 对本段新生行。

对于旧行，令 M_{rj}=D_{rj}w_j 表示各行密度乘空间权重，K 为本段 killed kernel，
f 为网格起点的局部通量，下一段密度为 MK。反向为

\[
\bar M=\lambda_{old}\otimes f+\bar D_{next,old}K^T,\qquad
\bar K=M^T\bar D_{next,old},\qquad
\bar f=\lambda_{old}^TM,\qquad
\bar D=\bar M\odot w.
\]

代码 `bar_density[:-1]` 去掉的是当前新生行，长度与 M 匹配；随后单独处理
`bar_density[-1]` 对 reset kernel 的梯度。反向回到第 0 段时，两行分别为初始
margin 与 reset margin，直接通量和 kernel 的初始距离导数均已累加。
末段不生成以后不再使用的 density；单段 n=1 情形也无需已存质量矩阵。

## 3. 核、通量及物理参数导数

记 z=y-x-ah、u=2xy/(sigma²h)、n 为均值 x+ah 的 Gaussian 密度，
B=1-exp(-u)，K=nB。独立微分给

\[
K_a=\frac z{\sigma^2}K,\quad
K_x=n\left[\frac z{\sigma^2h}B+\frac{2y}{\sigma^2h}e^{-u}\right],
\]

\[
K_\sigma=n\left[\left(\frac{z^2}{\sigma^3h}-\frac1\sigma\right)B
-\frac{2u}{\sigma}e^{-u}\right].
\]

首次触达密度 f 的三个导数为

\[
f_a=-\frac{x+ah}{\sigma^2}f,\quad
f_\sigma=\left(\frac{(x+ah)^2}{\sigma^3h}-\frac1\sigma\right)f,\quad
f_x=\left(\frac1x-\frac{x+ah}{\sigma^2h}\right)f.
\]

均与实现一致。B 使用 -expm1(-u)，避免小 u 的直接相减。
由 a_i=mu-(b_{i+1}-b_i)/h，b_i 加 bar_a_i/h、b_{i+1} 减 bar_a_i/h，
mu 梯度为所有 bar_a_i 之和，sigma 梯度汇总所有本地依赖。reset margin 同时
影响直接新生通量及以后传播的 newborn kernel，两条链都已保留。

## 4. 接口和后续验收边界

- 此 API 的 initial/reset 输入是 margin。整条边界共同平移时输出不变，
  边界梯度和应为零；若外层用绝对初值 V_0，应自行链式处理 x_0=V_0-b_0。
- times、网格、截断和不应期是固定配置。不能对取整后的 delay_steps 声称连续
  不应期梯度；改变网格或穿越数值拒绝边界也不是该局部 VJP 的定义域。
- Torch 桥仅提供 CPU/FP64 一阶导数，`once_differentiable` 明示不支持二阶导数。
  保存输入张量并在 backward 访问其版本计数，可发现前向后原位改动输入。
- mean_count 使用梯形权重作为强度上游，首点虽有半权重，其值及物理导数均为零。
- 小 tape 保存强度/重置通量；backward 一次重放并保存 O(n²m) cohort 质量。
  声明的数组预算是一项明确资源约束，不是进程 RSS 的严格上界，也不是 CUDA
  或全 recurrent 网络性能结论。
- 极端参数下局部乘积仍可能越出有限浮点导数域；最终有限性拒绝不可被改写为
  全域梯度保证。正式数值面板仍应包含有符号上游、全部物理输入、边界平移和
  固定网格有限差分，且保留拒绝与精化限制。

本快照没有把 reset margin 当作常数误删其梯度，也没有把固定离散求积的反传
宣称为任意内生随机反馈边界的可微模型。后续源码变化需要重新对应语义指纹。
