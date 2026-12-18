# 固定窗口的未修正 renewal 聚合算子

本目录把原 `renewal_transport` 中分别传播的 cohort 按线性叠加合并，保存一个聚合密度历史。它针对同一有限网格的事件强度 `J` 与原梯形计数提供代数等价实现；浮点求和顺序可能不同。等价性限定在新旧实现共同接受的参数域，不包含旧逐 cohort 拒绝语义、全部质量诊断或 cusp 修正。

独立归纳证明与范围审阅见 [REVIEW_ZH.md](../audit/aggregate_renewal_review/REVIEW_ZH.md)。原核与旧实现分别见 [moving_boundary.py](../moving_boundary.py)、[renewal_transport.py](../renewal_transport.py)。这些源没有修改。

## API 与状态

```python
from aggregate_renewal.forward import AggregateProfile, evaluate

profile = AggregateProfile(
    times=[0.0, 0.1, 0.2, 0.3, 0.4],
    refractory=0.1,
    nodes=128,
    cutoff=4.0,
    mass_tolerance=1e-8,
    array_budget_bytes=64 * 1024 * 1024,
)
tape = evaluate(
    profile,
    boundary=[0.0, 0.01, 0.02, 0.01, 0.0],
    initial_margin=0.18,
    reset_margin=0.12,
    drift=0.02,
    sigma=0.3,
)
```

`AggregateProfile` 固定均匀时间网格、正整数步不应期、节点、截断与数值预算。时段数范围为 `1..1024`，节点为 `16..1024`；不接受可训练的时间或配置。普通 NumPy 物理输入使用 CPU FP64，初始 margin、重置 margin 与 diffusion 为正数。

`AggregateTape` 保存 `profile`、`boundary`、四个物理标量、`density`、`intensity`、`mean_count` 和 `diagnostics`。`density` 形状为 `(N+1, M)`，全部返回数组设为只读，输入边界和时间均复制。后续独立 VJP 可由 `density[n] * profile.weights` 恢复源端质量，不需要 cohort 历史或 reset-flux 矩阵。

这里 `p_n = density[n]` **不含恰在 `t_n` 释放的原子**。设 `d = refractory / dt`，`a_n = drift - (b[n+1]-b[n])/dt`，递推为

\[
m_n=p_n\odot w,\qquad
e_n=\begin{cases}\Delta t\,J_{n-d},&n\ge d,\\0,&n<d,\end{cases}
\]

\[
J_{n+1}=m_n\cdot f_n+e_n f_n(x_r)+\mathbf 1_{n=0}f_n(x_0),
\]

\[
p_{n+1}=m_n K_n+e_n K_n(x_r,\cdot)+\mathbf 1_{n=0}K_n(x_0,\cdot),
\qquad p_0=0,\ J_0=0.
\]

`K`、`f`、Gauss 节点与权重直接调用原函数。最早非零重置贡献是 `J[d+2]`，因为 `J[0]=0`。计数使用与旧算子相同的 `np.trapezoid(J, times)`。

末段也计算了 `p_N`。`diagnostics["terminal_grid_mass"] = p_N @ weights` 是新增的离散网格质量；它不等于旧代码以解析 survival、再生时间梯形和末端释放约定计算的 `active_mass`。本接口不返回同名旧质量证书，也不接收末态密度的梯度上游。

## 独立的局部数值门

对源端质量 `m_n` 和本步原子，分别计算解析 local hit 总量 `H_n`、解析 survival 总量 `S_n`、输入质量 `I_n` 和更新后的网格质量 `Q_n`。调用原 `hit_and_survival`，核始终包含段内触边，没有阈值裁剪或概率重归一化。

尾上界为源端权重和原子系数乘以同段自由 Gaussian 过程落在 `cutoff` 以上的概率并相加，记为 `T_n`。令 `tau = mass_tolerance * max(1, I_n)`，检查

\[
|I_n-H_n-S_n|\le\tau,\qquad
-\tau\le S_n-Q_n\le T_n+\tau.
\]

还检查所有质量、强度和密度为有限非负值；失败明确抛出异常，不静默裁剪。诊断保存真实有符号求积缺口和尾上界。这是新的局部稳定性检查，不能恢复每个旧 cohort 的累计 hit/survival 与尾界，也不是严格的全局误差包络或概率守恒证明。末段多出的密度计算也可能增加拒绝情形。因此资格面板要求旧实现与新实现分别通过后才比较数值。

## 预算与复杂度

| 项目 | 旧实现 | 当前聚合实现 |
|---|---|---|
| Forward cohort 状态 | 当前全部 cohort `O(NM)`，另有 `O(N²)` reset 表 | 保存聚合历史 `O(NM)`，无 reset 表 |
| 旧 manual VJP 保存的传播历史 | `O(N²M)` | 为独立 VJP 提供 `O(NM)` 密度 tape |
| 局部核工作区 | `O(M²)` | `O(M²)` |
| 稠密 cohort/aggregate 矩阵乘法的算术量 | `O(N²M²)` | `O(NM²)` |

新 profile 的显式 FP64 数组估算为

\[
8[(N+1)M+16M^2+32M+16(N+1)]\ \mathrm{bytes}.
\]

其中第一项是完整密度历史，其余为保守的局部矩阵、向量和配置余量。预算在创建 Gauss 网格前检查；完成后还检查真实保留数组字节数。它是单个固定窗口 tape 与工作区的 named-array 预算，不是进程 RSS、BLAS/LAPACK 内部缓存或多个并发实例的保证。旧 `RenewalProfile` 预算保持原样，新 profile 使用独立的存储算法与估算，没有绕过或放宽旧预算。

这些是数组/算术复杂度分析，不是已测的端到端加速比。本实现保存整个窗口，尚未实现跨窗 checkpoint、`O(M+delay)` 流式状态或近似 cusp 权重压缩。

## 冻结小面板

[protocol_v1.json](protocol_v1.json) 固定四条路径：单段无重置、平坦无重置、hump 重置和 `delay=1` 的交替路径。分别比较完整 `J`、梯形计数和逐行独立 cohort 叠加密度，检查初始释放索引、两种平移不变性和只读数组。还包括十项域拒绝与独立预算检查；容差为 `atol=rtol=2e-12`。协议本身不代表已经通过。

预算案例使用 `N=128, M=128`：新估算为 `2,278,528` bytes，旧 profile 估算为 `12,423,344` bytes。共享 `3 MiB` 预算下应由旧 profile 正常拒绝、新 profile 按自身公式接受；同时检查 `estimate-1` 在调用网格生成前拒绝、恰等于 estimate 时允许 profile 构造。这里只核对预算机制，不测量 RSS。

先发布源码、协议和哈希，再以一个全新输出目录运行：

```bash
python -B research/hcsn_moving_boundary_20261218/aggregate_renewal/qualify.py \
  --source-commit PUBLISHED_40_CHARACTER_SHA \
  --output-dir research/hcsn_moving_boundary_20261218/aggregate_renewal/results/run_unique
```

启动器原子创建新目录，已有目录或文件一律拒绝；每个 stage 独立写入，保留失败、partial、最终 summary 及前后源哈希。该面板不重跑旧 Monte Carlo，不检查 cusp 修正，也不作性能优势论证。尤其即使某条路径的 cusp 系数恰为零，其边界参数导数也不能自动由本未修正算子的 VJP 代替。
