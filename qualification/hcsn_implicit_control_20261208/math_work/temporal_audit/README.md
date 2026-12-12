# 新 Torch temporal QVI neuron 的独立数学与源码审阅

审阅对象为主线程新增 `qvi_temporal_network/neuron.py`。版本与 SHA-256
记录在 `SOURCE_REVIEW.json`。本目录独立用 NumPy 和先前已验证的 QVI/
smooth-risk 求解器核对数学；本地未执行 Torch/autograd，后者由云端
检查单独提供证据。

## 已发现并修复的具体问题

最初源码在完成 \(\mu-\dot b\) relative-coordinate transport 后，用
旧边界 \(b\) 注入 refractory release。此时 active vector 已属于
新边界 \(b+\Delta t\dot b\) 的坐标，所以释放质量的 physical 均值
变成 \(a+\Delta t\dot b\)，而非固定 reset \(a\)。

主线程已经把释放位置改为 `reset_deposition(b + dt*b_dot)`。独立
纯 age-front 质量回归表明，\(\dot b=\pm .6\)、\(\Delta t=.0125\)
时旧式误差为 \(\pm .0075\)，修正后 physical 均值保持 \(a=.2\)。

## 局部价格与 inverse-QVI 合同

固定 \((\mu,\sigma,r,q,a,\tau)=(-.5,.25,.5,1,.2,.1)\)，wall 区间
\([-.45,-.05]\) 对应正 reset gap \([.25,.65]\)。`contract_cost(b)`
是已证明最优边界方程的逆，端点成本为
\([.051090525,.350580991]\)，整个区间保持正值。

在 moving-grid center \(x=b+y\) 上，Call advantage 只依赖 \(y\)，
而 risk amplitude 和 age fields 仍依赖 \(a-b\)。源码分别实现了
这些依赖；没有把 active Call 缺少显式 \(b\) 误当作漏梯度。
归一化 risk 为 \((1-e^{-r\tau})R\)，归一化 Call 为 \(C/C(L)\)。

两个网格上共 34 个 boundary/price 合同，与独立 QVI/smooth-risk
解的最大误差为 `4.44089e−16`；字段对 boundary 的解析导数与有限
差分最大误差为 `1.60122e−10`。它们是连续 frozen-contract prices
在网格上的取值。有限体积、age bins 与 spline reset 是数值近似，
这些字段不等于其有限 Markov 链的精确 Bellman value。

## 有限递推的正性、质量与区间不变量

wall update 的比例 \(1.5\Delta t=.01875\) 位于 \([0,1]\)，所以是
旧 wall 与区间内 sigmoid target 的凸组合。由此 wall 始终留在声明
区间，且 \(|\dot b|\leq .6\)。relative drift 为 \(\mu-\dot b\)，
范围包含在 \([-1.1,.1]\)。

当 \(h=.05\)、\(D=\sigma^2/2=.03125\) 时，centered interior rates
的最小值为 `1.5`；计入 Dirichlet absorbing 端点的最大 outflow CFL
为 `.60625`。因此显式更新的转移和留存系数均非负。

reset B-spline 权重非负、归一，age shift 不丢质量，右端流出进入
escape mass。于是对任意有限训练参数，只要初始化为合法概率 law，
每步保持

\[
p\geq0,\quad a_{\mathrm{age}}\geq0,\quad e\geq0,
\qquad \mathbf1^Tp+\mathbf1^Ta_{\mathrm{age}}+e=1.
\]

独立随机 law/速度/网格的十个检查中，最大质量误差 `4.44089e−16`，
所有更新后质量非负。这是所声明有限递推的不变量，不是无限时域
梯度或任务质量的结论。

B-spline 在支持始终位于网格内部时有 exact physical mean \(a\)，
但方差是 \(h^2/3\)。粗网格方差 `.000833333`，细网格缩小四倍。
因此它是 Dirac reset 的平滑数值近似。age 字段使用 midpoint
quadrature，queue 采用一阶 age transport；相应误差需由 refinement
核验。空间半步、时间四分之一步保持同一连续参数与物理 horizon。

## 网络拓扑和参数计数

当前网络为 4+4 cells。逐类 trainable count 是
`20+8+16+24+8+80+10=166`。下层独占 raw-input weights；跨细胞只允许
8 条 self-boundary links 和 16 条 lower→upper boundary links。
head 仅读取上层 boundary 的时间均值和最终值。

切断 lower→upper links 后，上层整个状态递推与下层输入无关。这从
源码依赖图及逐时刻归纳成立，云端可再检验输出相等和输入梯度为零。

`frozen` 对照冻结的是 reset-dependent amplitude 与 age-price 合同；
active relative-coordinate C/psi 本来不显含 boundary。它应按这个
具体消融解释。`memory` 是独立低维时序对照，不继承 QVI 最优性。

有限盒上端是真吸收并收集 escape；半轴连续 QVI 没有这个出口。因此
实验应保存 escape mass，必要时报告上界截断与网格/时间 refinement。
同连续参数移到新网格时应只复制 trainable parameters，重新生成
centers、age waits、endpoint masks 等 buffers。

复现本目录数学检查：`python review.py`。结果防覆盖，全部原始案例
保留在 `RESULTS.json`。源码审阅与 NumPy oracle 均未修改主线程文件。
