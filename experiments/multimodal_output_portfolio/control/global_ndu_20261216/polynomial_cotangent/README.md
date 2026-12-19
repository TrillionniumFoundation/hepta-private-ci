# 条件多项式均值的逐样本余切与 Torch 一阶接口

本实现把现有 [polynomial_moments](../polynomial_moments/README.md) 的校正梯度接入普通反向传播，免去显式构造每个样本的全参数梯度矩阵 `[M,P]`。旧核、reset law 和先前 Torch adapter 的冻结字节保持不变。

## 目标、采样与无偏性

在固定父分支条件下，设完整联合轨迹副本 `ξ_i` 条件独立同分布，奖励 `R_i=Rθ(ξ_i)`，`μ=E[R]`，固定多项式 `ψ(μ)=Σ_{k=0}^d c_k μ^k`，且 `M≥d`。定义

\[
U_k=\binom Mk^{-1}\sum_{|I|=k}\prod_{i\in I}R_i,\qquad
U_0=1,\qquad \widehat U=\sum_{k=0}^d c_kU_k.
\]

各指标互异，因此 `E[U_k]=μ^k`。这是经典 U-statistics 构造在本项目接口上的实现，不是新的通用无偏性定理。与先前 `[M,P]` 核的统计目标完全相同。

\(\widehat U\) 对每个样本分别线性：
\[
\widehat U=A_i(R_{-i})+w_i(R_{-i})R_i,\qquad
w_i=\partial\widehat U/\partial R_i.
\]
在支持不随参数改变、可交换微分与积分、各项可积的条件下，令 `S_i=∂θ log qθ(ξ_i)` 为固定观测坐标的 score。对与本批采样独立的固定基线 `b`，
\[
\partial_\theta\psi(E R)
=E\sum_i w_i\{\partial_\theta R_i+(R_i-b)S_i\}.
\]
证明使用 `E[S_i | R_-i,parent]=0`，将完整 score 项 `Uhat·S_i` 中的 `A_i` 与 `w_i b` 消去。这里不承诺任意基线都降低方差；高阶乘积仍可能具有很大方差。

## 归一化前向与反向递推

前向记录 `U[n,k]`，初始化 `U[n,0]=1`、其余为零：
\[
U_{n,k}=(1-k/n)U_{n-1,k}+(k/n)R_nU_{n-1,k-1}.
\]
以末端伴随 `bar_U[M,k]=c_k` 反向遍历 `n=M,…,1`：
\[
w_n\mathrel{+}=\bar U_{n,k}(k/n)U_{n-1,k-1},\quad
\bar U_{n-1,k}\mathrel{+}=\bar U_{n,k}(1-k/n),\quad
\bar U_{n-1,k-1}\mathrel{+}=\bar U_{n,k}(k/n)R_n.
\]
每一步用新的 predecessor 数组累加，避免原位覆盖。余切计算时间、记录空间均为每分支 `O(Md)`，不含参数维数 `P`；批量保存的余切还占 `O(BM)`。这不把模型参数、激活或整个训练过程的内存变成 `O(Md)`。

对任意有限数组 `G_i∈R^P`，逐样本代数恒等式 `Σ_i w_i G_i` 等于旧核输出的多项式梯度。同索引 `(R_i,G_i)` 可以相关；统计无偏性要求跨副本独立以及 `E[G_i]=∂θE[R_i]`。

## 接口与接线契约

- `polynomial_mean_cotangents(values, coefficients)`：输入非空一维有限实数组，返回 `moments/value/weights/sample_count/degree`，用 float64 计算。
- `polynomial_law_value(reward, log_density, fixed_coefficients, fixed_baseline=0., sample_dim=0)`：reward 与 log_density 必须同形、CPU float64；每个其余维度坐标是一条条件分支，沿 sample_dim 放置完整联合副本。
- 前向为上述多项式 U 估计；一阶 VJP 为 `reward ← upstream*w`、`log_density ← upstream*w*(reward-baseline)`。权重在此 VJP 中固定，`create_graph=True` 明确拒绝。
- 系数是一维固定向量，基线是有限 Python 标量；二者须独立于当前采样且不参与求导。可训练系数需要另加 `Σ c'_k U_k`，本接口不提供该扩展。
- `M` 是条件 IID 的完整联合轨迹数量，不是文字、声音、图片、视频四个相关输出头的数量。共享潜变量的 joint score 只计一次。
- reward 图提供固定观测坐标下的显式 payoff 偏导，log_density 图提供同一坐标下的 law score。不能同时传入重参数样本的完整 pathwise 导数与 `logp(xθ)` 的 total derivative，否则会重复计算。
- 对现有 reset law，固定/分离 `count=N` 与 `gap=U`，用现有 adapter 得到 score，再用 `V=b-U` 重构 reward，保留其对 barrier 的显式偏导。若完全使用参数无关基噪声的重参数化路径，则不要额外加入同一随机因素的 law score。
- 每个随机因素必须只有一个 score 入口。若子模块已返回该因素的 law VJP，父层不能再次把它包含在自己的 log_density 中。
- log_density 数值不改变当前已采样前向值；其 VJP 表示总体采样律导数。因此不能用固定 reward、直接扰动 log_density 数值的普通有限差分来验证这个 score VJP。

## 嵌套 NDU 中的使用位置

对已选定的目标 `E_{S'}[Ψ(Vchild(S'))]`，在每个固定 `S'` 分支内校正子值的条件均值多项式，再对父分支取期望；不能把不同 `S'` 的样本混在一起，从而改成 `Ψ(E Vchild)`。本模块不决定哪种 NDU 离散化是唯一标准。

局部无偏性适用于确定性或相对该批采样条件独立的上游余切。若将同一个随机 `Uhat` 输入任意非线性 outer loss，其产生的相关 upstream 会重新引入嵌套偏差；本接口并未消除该偏差。独立分支、显式外层 U-statistic 或另行证明的一致估计仍是必要设计条件。一般非多项式 Ψ 还需要受控近似误差与方差分析。

## 验证与运行范围

`verify_cotangents.py --numpy-only --output receipt.json` 的最终源代码预检实际通过 4 组：独立子集/Fraction oracle、旧核任意 G 收缩、普通 pathwise 有限差分、own-sample 独立性/非零基线/域检查。Python 3.12.16、NumPy 2.3.5；最大收缩误差 `4.163336342344337e-17`，有限差分误差 `1.3606643589625378e-11`。该回执明确 `torch_executed=false`，不是 Torch 运行证明。

完整 CPU 命令为 `python verify_cotangents.py --output verification.json`，共 9 组；新增 Torch 检查包括 reward gradcheck、Bernoulli 完整枚举总体梯度、现有 fixed-gap law 与真实非线性 payoff 的五坐标接线、批量/非连续 sample axis、higher-order 与域拒绝。reset-law 接线是工程 fixture，不是多模态训练结果。

源码身份和完整 Torch 运行回执由相邻 RUN/CI 记录绑定；必须采用本模块的新回执，不能沿用旧 reset adapter 的 8 组结果。验证器只使用确定性枚举，无随机抽样、训练、最优 trial 选择或 GPU。NumPy-only 与完整模式记录各自实际执行范围。

核心与桥接明确拒绝超出可表示范围的部分溢出/下溢；这不是所有消减误差的形式化证明。接口仅支持 CPU float64 一阶反向传播，不承诺 Hessian、forward AD、GPU、可训练多项式系数或自动纠正错误的随机图接线。

## 来源与关联

[Hoeffding (1948), A Class of Statistics with Asymptotically Normal Distribution](https://doi.org/10.1214/aoms/1177730196) 给出经典 U-statistics 背景；[Rainforth et al. (2018), On Nesting Monte Carlo Estimators](https://proceedings.mlr.press/v80/rainforth18a.html) 讨论嵌套 Monte Carlo 的偏差与收敛。项目目标、反例与误差条件见 [全局 NDU 技术补遗](../TECHNICAL_NOTE_ZH.md)。
