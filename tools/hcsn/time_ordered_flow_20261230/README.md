# 连续输入下的 HCSN 时间有序传播

本模块接续 R12/R19 的完整分布 CTMC。已有的首达、Erlang 恢复、reset、矩阵指数和状态续算均不重复计作新成果。新增的是**时间上仿射变化的生成元的冻结误差界、按容差选步，以及包含数值误差的完整概率区间**。

输入是同一有限状态空间上的两个非负跳转率矩阵。输出保留完整状态分布。它适用于一段中持续变化的输入，不把两个端点的平均生成元当作准确的全过程。

## 1. 精确模型和范围

使用行分布，令

\[
Q(t)=A+(t/T)\Delta,\qquad \Delta=B-A,\quad 0\le t\le T.
\]

每个非对角元素是输入 binary64 的精确有理数；对角元重建为同一行非对角元的负和。因而 $Q(t)\mathbf1=0$ 严格成立。输入可用零对角的 rate array，也可用仅有舍入级守恒残差的完整生成元。显著不守恒的对角值被拒绝。此接口不把 tilted generator 的增长解释为概率守恒。

若未来将 $Q$ 由金融自由边界、神经状态或网络参数计算，当前数学模型仍只以传入的最终非对角数值为准。边界求解误差、空间网格误差、反射截断和 Erlang 替代固定不应期的模型差异均需另计。

## 2. 可计算的时间误差界

令 $\|M\|_\infty=\max_i\sum_j|M_{ij}|$，并设

\[
L=\|\Delta\|_\infty,\quad C=\|[A,\Delta]\|_\infty,
\quad K=\|\Delta^2\|_\infty.
\]

将区间等分成 $N$ 段，每段使用中心点生成元的指数。对任意初始概率行向量，精确连续传播与理想实数 midpoint 乘积满足

\[
\|p(T)-\widehat p_N(T)\|_1\le
\min\left\{2,\frac{LT}{4N},
\frac{CT^2}{12N^2}+\frac{KT^2}{64N^3}\right\}.
\]

当 $[A,\Delta]=0$ 时，全族生成元两两可交换，中心点指数本身准确，冻结误差为零。这不意味着其浮点求值也无误差。

**证明。** 在一个长度 $h$ 的区间，以中心为原点，写 $Q(s)=M+sD$，$s\in[-h/2,h/2]$。Duhamel 恒等式给误差积分 $\int sF(s)ds$，其中

\[
F(s)=U(-h/2,s)D e^{(h/2-s)M},\qquad
F'(s)=U(-h/2,s)([M,D]+sD^2)e^{(h/2-s)M}.
\]

两侧传播都是随机矩阵，诱导无穷范数为一。利用 $\int s\,ds=0$ 减去 $F(0)$，积分得到

\[
\|\text{local error}\|_\infty
\le \|[M,D]\|_\infty h^3/12+\|D^2\|_\infty h^4/64.
\]

直接不消去中心项则得到 $\|D\|_\infty h^2/4$。跨段 telescoping 和 Markov 收缩允许误差相加。代入 $D=\Delta/T$、$h=T/N$ 即得结论。

代码使用 `Fraction` 对最终二进制输入计算 $L,C,K$ 及比较条件，选择满足界的最小整数 $N$。超出 `max_steps` 时拒绝，不能默默降低精度。`fixed_steps` 是显式诊断入口，可能不满足所传 tolerance；是否满足可直接比较返回的 `bound` 和 `tolerance`。

对于不是严格仿射的另一个守恒生成元 $Q_*(t)$，若另有可信界
$\int_0^T\|Q_*(t)-Q(t)\|_\infty dt\le\varepsilon$，可将 $\varepsilon$ 加到上式。仅知道两个端点不足以得到该界。

## 3. 包含数值误差的概率包络

`propagate` 是 SciPy binary64 诊断路径；时间误差界没有自动包含其 `expm` 误差。`enclose` 则沿用仓库已有有理 uniformization 思路，扩展为跨段完整分布：

1. 每段选取覆盖最大离开率的二次幂 $\nu$。
2. 非对角转移概率向下取整到 $2^{-b}$ 网格，对角补足，使整数转移矩阵严格随机。
3. 用向下／向上整数乘法推进每个坐标，保留上下界。
4. Poisson 权重、指数的正项 Taylor 部分和几何余项均以精确有理数计算；所有未保留的 Poisson 质量有显式上界。
5. 生成元量化的每段误差 $h\|Q-\widetilde Q\|_\infty$ 通过收缩累加。两条真实概率分布之差质量为零，单个坐标最多承受总 $L^1$ 扰动的一半。

最终上下端点包含冻结、生成元量化、逐乘舍入和 Poisson 截断。JSON 的显示端点也向外舍入。返回的 `exact_lower`、`exact_upper` 是对应的精确有理数。

兼容字段 `uniformization_l1_bound_upper` 只记录**生成元量化扰动**；它不是数值总误差。逐乘舍入和 Poisson 误差已进入坐标包络，不应再次忽略或混算。

本实现的可信基础包括 Python 任意精度整数与 `Fraction` 的算术语义。它仍需面向 HIA 的整数范围、溢出、循环上限和实际部署验证，不能用 Python 的通过结论代替原生验证。

## 4. 已执行检查与原始失败

本地修订 2 的 218 项检查全部通过，覆盖 2/3/5/10 状态、不同时间步、自动步数、严格包络、可交换特例、非法速率、不守恒输入和资源上限。

首次运行有三项参考比较失败，原始 JSON 和当时源码保留。失败发生在数学冻结误差为零、精确有理包络宽度约 $2.22\times10^{-16}$ 的二态可交换例。独立 100 位闭式复核得到两例 DOP853 的绝对误差约 $1.82\times10^{-16}$ 和 $1.79\times10^{-15}$，另一例 binary64 `expm` 的误差约 $1.58\times10^{-16}$。ODE 截断／舍入及 `expm` 求值误差使这些参考值不能充当如此窄区间的真值。修订 2 对这几例改用独立的二态闭式及 80 位区间求值；没有改变生产传播器、包络算法或门槛。其余 ODE 对照仍作为数值诊断，包络的数学成立不依赖该对照。

另一个审查者用 90 位二态积分因子闭式／一维积分，执行 17 个正控和 3 个拒绝控，全部通过。审查覆盖低整数精度、不同段数、非零 $\Delta^2$、自动最少步数、非平凡可交换族和零生成元。见独立审查报告。

## 5. 动态轨迹实验

使用 R12 单内容特例的八个 active 格点和两个 recovery 阶段，固定合成 rate 生成规则，36 条完整轨迹，每条六段连续 ramp。比较同一模型下的独立连续 ODE、单次 midpoint 冻结和本方法；没有训练、没有私有 checkpoint，也不是 SNN／Transformer 的学习能力比较。

三个情景为一般 ramp、较长间隔、反向且加快的 ramp。原始结果保存全部轨迹、分段选择、误差和成本。自适应方法需要更多矩阵指数并付出有理计划成本；准确率改进不等于速度改进。

## 6. 使用

```python
from tools.hcsn.time_ordered_flow_20261230.flow import plan, propagate, enclose

left = [[0.0, 2.0], [1.0, 0.0]]
right = [[0.0, 0.25], [4.0, 0.0]]
schedule = plan(left, right, duration=0.5, tolerance=1e-3)
candidate = propagate(schedule, [1.0, 0.0])
bounds = enclose(schedule, [1.0, 0.0])
```

`enclose` 要求初始 binary64 概率精确归一，可用满足该条件的二进制有理质量；它本身不接收区间 prior。外部初始区间与跨 Plan 严格续算由下节新增的 `sequence` 接口处理。`propagate` 允许舍入级归一偏差用于浮点续算，不会自动重归一化；其数值诊断不替代严格入口。

```sh
OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1 python -m tools.hcsn.time_ordered_flow_20261230.qualify --output /absolute/new-result.json
```

来源：R12 的 [有限状态模型和命题](../unified_cell_r12_20261031/theory/PROPOSITIONS.md)；既有 [有理 uniformization 方法](../../../research/wsp_continuation_20261226_29b5/robust_law_identifiability/qualify_law_ambiguity.py)。本轮贡献是连续仿射输入的误差控制及其与完整区间传播的组合。

## 7. 区间初态、跨 Plan 续算与冷进程恢复

新增 `sequence.py` 将上述严格传播器扩展到外部固定的多段 Plan。它保持冻结的 `flow.py` 不变，以不可变 Fraction 端点表示
\(\mathcal P=\{p:l\le p\le u,\;\sum_i p_i=1\}\)。每个 Plan 对所有单位初态调用 `enclose` 得到随机转移矩阵的逐元素包络，再对每列在 \(\mathcal P\) 上求精确线性极值。剩余质量按成本排序分配，随后利用总质量为一收紧坐标。证明和范围见 [SEQUENCE_THEORY.zh.md](../../../research/hcsn_free_boundary_flow_20261230/SEQUENCE_THEORY.zh.md)。

```python
from fractions import Fraction as F
from tools.hcsn.time_ordered_flow_20261230.sequence import Law, advance, dumps, loads

initial = Law((F(99, 1000), F(899, 1000)),
              (F(101, 1000), F(901, 1000)))
first = advance(initial, (schedule,))
restored = loads(dumps(first))
second = advance(restored, (schedule,))
```

既不把区间中点归一化，也不在组合时额外除以 2。输出是外包络；丢弃跨坐标相关性可能使多段区间变宽。该路径需要每段每个基向量各调用一次严格传播，不能当作低费用的浮点推进。`dumps/loads` 只保存 Law、维度和格式；调用者须另行绑定 Plan 序列、续算位置、状态布局和源码身份。

本地资格的 94 项检查全部通过，其中有 24 项拒绝控。2/3/5/10 状态案例分别检查了 2/6/30/252 个初态顶点，四组冷进程续算均与整段执行得到完全相同的 Fraction 端点。独立 DOP853 及 90 位两态积分因子参考提供有限数值对照，严格成立仍由组合证明和基础 `enclose` 合同支持；没有把数值参考称为一般严格真值。

默认资源合同：2–16 状态、每次不超过 16 个 Plan、128 次基向量调用和 1,024 个 basis×midpoint 步；Plan 输入有理数限 128 bits，Law 端点限 4,096 bits，JSON 限 128 KiB。超限明确拒绝。`fixed_steps` 计划可能大于其记录的 tolerance，组合继续使用其真实 bound；不能把调用成功当作容差已经满足。

此接口不适用于随真实未知概率状态而变化的闭环计划。对同一固定计划，随机转移对初始分布线性；依赖状态的生成元通常不满足这个条件。完整闭环模型仍需其他误差分析。

```sh
OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1 python -m tools.hcsn.time_ordered_flow_20261230.qualify_sequence --output /absolute/new-sequence-result.json
```
