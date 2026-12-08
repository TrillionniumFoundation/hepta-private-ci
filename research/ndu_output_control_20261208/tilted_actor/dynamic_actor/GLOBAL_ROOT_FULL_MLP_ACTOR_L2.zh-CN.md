# Global proper-pair root-success：完整 MLP actor 的二阶矩

这是独立短推论，接已发布的 `GLOBAL_PROPER_PAIR_ROOT_SUCCESS_GRADIENT.zh-CN.md` 与 `NATIVE_ACTOR_L2_AND_TILTED_MOMENT_TRANSFER.zh-CN.md`。不修改任何 native 候选或训练协议；没有 Torch、随机或 provider 调用。当前实际候选只开放最后一层，本推论不把它的资格扩展为全 MLP 资格。

## 1. 固定参数点与正确 filtration

固定数据 law、encoder/generator/emission、kernel、动作支持与有限 horizon。现在令 actor 参数 φ 包括 `W1,b1,W2,b2` 四块；在一个完整 root 及所有接受重试中 φ 固定。给定公共输入 x，两条原部署轨迹独立。目标 T 只用于离线评分，不改变生成器、动作 law 或任何生成 seed。

令 `s_{j,t}=∇φ log πφ(A_{j,t}|history_{j,t})`。要求固定状态下的合法支持不依赖 φ，且正支持或零质量分量导数为零，微分交换成立。通过先暴露完整数据 `(x,T)`、再依次暴露两条路径的动作及环境创新，可以选择共同 filtration，使每个策略 score 都是 martingale difference。若允许提前停止，用可预测的 active indicator 补零；任何 STOP 动作本身仍计入 score。

冻结 generator 不代表忽略过去策略对当前状态分布的影响：该影响由过去的离散动作 score 捕获。在当前条件状态处求 actor score，features 当常数；本推论不含 generator θ 的直接导数。

设完整双轨 score 为 `S=Σ_{j,t}s_{j,t}`，并假设各项 L2，则不同项交叉矩为零，因此

\[
E[SS^T]=\sum_{j=1}^2\sum_{t=0}^{H-1}E[s_{j,t}s_{j,t}^T]. \tag{1}
\]

这是原策略 physical law 下的等式，无需已接受 root 的轨迹内部再具有 martingale 性。

## 2. 一次全 root 倾斜只有常数 RN 代价

使用同一全局 proper-pair `X∈[1/2,1]`，总体 `q=EX≥2/3`。完整 root 接受 `Bernoulli(X)` 后，其概率 law 的密度是 `X/q≤3/2`。成功返回 `G=-S`，故有矩阵界

\[
E[GG^T]=\frac{E[XSS^T]}q
\preceq\frac32\sum_{j,t}E[s_{j,t}s_{j,t}^T]. \tag{2}
\]

特别地 `Cov(G)≼E[GG^T]`。这里没有逐步相乘的 horizon 密度常数，也不需要 positive-flow recursive critic。整个正确数据 root 重新抽取，避免要求在每个中间 public history 下重新采样 hidden-target posterior。

固定 cap N、全部未接受时返回零，有

\[
E[G_NG_N^T]=[1-(1-q)^N]E[GG^T],
\]

所以相同上界仍成立。该 cap 估计的是已声明 finite primitive 的梯度；不是无偏 `∇log H`。cap 与数学偏差不能借数值或 provider 失败改变。

## 3. 完整 tanh MLP 的显式界

真实 actor 为 `h=tanh(W1 F+b1)`、`logits=W2 h+b2`，hidden 宽度 `d_h`。对合法动作，`r=e_A-π` 满足 `||r||²≤2`。令 `u=diag(1-h²)W2ᵀr`，则四块 score 为 `r hᵀ,r,u Fᵀ,u`，从而

\[
\|s(F,A)\|^2\le2\{d_h+1+\|W_2\|_{op}^2(\|F\|^2+1)\}. \tag{3}
\]

记同分布两条 physical 路径在 t 的 feature moment 为 `M_t=E||F_t||²`。式 (1)–(3) 给出

\[
\boxed{E\|G\|^2\le
6\sum_{t=0}^{H-1}\{d_h+1+\|W_2\|_{op}^2(M_t+1)\}.} \tag{4}
\]

路径不对称时，使用 `3 Σ_{j,t}{d_h+1+||W2||op²(M_{j,t}+1)}`。这是参数点上的充分条件；跨 optimizer updates 还需权重范数与 feature moments 的相应统一控制。

如果显式只训练最后一层，式 (3) 缩为 `B²=2(d_h+1)`，式 (4) 相应变成 `E||G||²≤3HB²`。这解释当前候选使用 uniform bound 的范围，不能反向证明全 MLP 也有 uniform score。

## 4. 如何接旧 native feature-moment 条件

旧 native L2 附录已给冻结有限参数、固定有限 H、理想 sampled endpoint/reset law 的电压界：`|v_next|≤|Gaussian endpoint|`，故

\[
M^v_{n+1}\le(L\sqrt{M^v_n}+\Delta B_n)^2+\sigma^2\Delta.
\]

有限时域 adaptation、content、event、slots 的显式界，加上 public、feedback、budget/clock metadata 的二阶矩，组成 `M_t<∞` 的充分条件。对当前 fixed-horizon、无 verify/外部反馈、elapsed metadata 固定零的候选，需检查的条件比一般控制 runtime 少；仍须实际固定数据、参数和理想核定义，不能把 `isfinite` 校验当总体 L2 证明。若未来启用平方误差 verify，随机 public 通常需相应四阶矩；未知外部反馈或重尾时钟不能省略。

式 (4) 不控制 encoder/core/media 的 θ-gradient：生成器的 hitting score、survivor transport、quantized codec 导数与其二阶矩是另一套条件。它也不证明 root-success 比 centered proper-score 梯度更高效。即使 (4) 有限，目标几乎不依赖 actor 时，返回的负 score 仍可能保留不消失的噪声；应单独比较实际方差与全部 root 成本。
