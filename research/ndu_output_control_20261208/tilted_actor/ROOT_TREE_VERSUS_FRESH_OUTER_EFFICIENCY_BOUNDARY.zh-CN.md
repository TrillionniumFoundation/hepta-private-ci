# 完整成功根与 fresh outer：相反的方差×成本排序

本文只把已经给出的 `G_terminal≡1` 反例展开为精确公式，不新增算法、模型网格或 native 实验。它比较同一目标的两个无偏辅助估计器，说明统一二阶上界较小，不等于统一计算效率更好。

## 1. 完全指定的有限模型

一个公开数据类、恰好 H≥1 个内容步；每步两个动作，以共享 logit φ 给 `P(A=+)=sigmoid(φ)`。在 φ=0，每次动作独立等概率，单步 score 为 `S_t=±1/2`。固定生成器、固定终端效用 `G_terminal=1`，内容层共同 `i=1−β`，`0<β≤1`。所有状态的 U、reciprocal C 都等于 1，目标 `∇φ logU_*=0`。

一个 class draw/初始化、一个原内容 proposal、一个 terminal query 各计 1 primitive，控制 coin 的物理费用另计。这里没有把 primitive 数解释为 native CPU、GPU 或媒体墙钟。终端 coin 总成功，所有内部 query 因而直接沿一条 H 步物理路径返回成功，无任何失败 query 或重试。

## 2. 完整成功根后端

第一次完整根必成功。返回 `G_tree=−Σ_(t=1)^H S_t`，其成本恒为 class draw 1、内容 proposal H、terminal query 1。因此

\[
E G_{tree}=0,\quad \operatorname{Var}(G_{tree})=H/4,\quad
E W_{tree}=H+2,\quad
\boxed{\operatorname{Var}(G_{tree})E W_{tree}=H(H+2)/4.}
\tag{1}
\]

## 3. 同根选择后运行 fresh outer

原根成功后丢弃内部 future，再运行 fresh outer。每行第一次 child query 总成功，因此当行的 race coin 以概率 β 返回 edge，以概率 `1−β` kill。设 N 是最终返回的 live edges 数，则

\[
P(N\ge j)=\beta^j,\qquad
\operatorname{Var}(G_{outer})=E N/4
=\frac14\sum_{j=1}^{H}\beta^j.
\tag{2}
\]

每条被返回的 action score 与此前的 auxiliary coin 独立，交叉项均值为零。达到第 t 行的概率为 β^t，其中 t 从 0 开始；剩余深度为 H−t，该行即便最终 kill，也已经支付一个原 proposal 和完整 child query，即 `H−t+1` primitive。连同已发生的 global root，

\[
E W_{outer}=H+2+\sum_{t=0}^{H-1}\beta^t(H-t+1).
\tag{3}
\]

式 (3) 包括所有检验与被丢弃的 future，未将它们免费化。

### β=1/2

有限几何和恰给

\[
E W_{outer}=3H+2,\quad
\operatorname{Var}(G_{outer})=(1-2^{-H})/4,
\quad
\boxed{\operatorname{Var}(G_{outer})E W_{outer}
=(3H+2)(1-2^{-H})/4.}
\tag{4}
\]

当 H 增大，(1) 为二次增长，(4) 为线性增长。fresh outer 虽做了更多工作，但在此模型明显降低零梯度附近的采样噪声。

### β=1

所有 H 行都 live，两个后端的方差均为 H/4；通用 fresh-outer 后端仍额外执行前瞻查询，

\[
E W_{outer}=H+2+H(H+3)/2=(H^2+5H+4)/2.
\tag{5}
\]

此时完整成功根后端保持相同方差并节省工作。β=1 的递归 reciprocal 可展平，不应无理由继续支付通用正流后端的所有 lookahead。

## 4. 一个 H=2 算术对照与解释范围

| β 与后端 | 真实梯度 | 方差 | 期望 primitive | 方差×期望 primitive |
|---|---:|---:|---:|---:|
| 任意 β，完整成功根 | 0 | 1/2 | 4 | 2 |
| β=1/2，fresh outer | 0 | 3/16 | 8 | 3/2 |
| β=1，fresh outer | 0 | 1/2 | 9 | 9/2 |

这三行是公式的有理数代入，没有新随机实验。它们只否定这两个后端之间的**统一方差×成本排序**，不说明任一后端已在 Hepta 原生任务上提高训练收益。

该指标比较独立重复无偏估计器在固定均摊 primitive 预算下的渐近 Monte Carlo 方差；它忽略 native 各 primitive 价格差异、固定开销、实际 wall time、优化轨迹以及不同参数方向。这里真梯度为零，也没有相对误差或正信噪比保证。对已知常数效用，合适的零均值控制变量甚至可直接消去噪声；本文不把两个未加控制变量的后端当成全部可行方法。实际选择仍须同时考虑同目标、完整费用、方差、截断偏差和可验证训练收益。
