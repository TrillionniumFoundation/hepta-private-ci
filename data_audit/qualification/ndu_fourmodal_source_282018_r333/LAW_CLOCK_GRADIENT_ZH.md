# 固定公共历史下的 law / clock 全导数接缝

身份：本审计的独立符号推导；0 数值入口、0 模型、0 H。不改变任何原冻源。

## 1. 前件

固定有限 DAG、固定合法动作 catalog、固定公共事件顺序与共同 next instant；同 tick 时还须固定事件序号。节点的状态/encoder belief 是当时公共历史可测的，不是未观察私有状态或目标标签。

在一个参数邻域内拓扑、观测分区、支持和终止结构保持不变；有正条件质量的分支可微。若某项质量为零，应改用直接 dp 的合法边界公式，不能直接写 log p。下述普通导数不覆盖改变 hit边界/披露分区的情形。所有失败/Unknown结果必须在原声明律内，不因计算或执行失败筛掉后重新归一化。

先固定一个可实施策略，或明确策略 law 本身可微。有限 max 的 tie 只有方向包络；不得把任意 tie-break 的梯度当唯一最优值梯度。

## 2. 一个 row 的精确链式

令固定公开节点 h、动作 a 的条件均值为
\[
m_\theta=\sum_j p_\theta(j\mid h,a)V_{\theta,j},
\qquad
Q_\theta=\Phi_{E_\theta}(m_\theta),
\qquad
\Phi_E(m)=\frac{4Em}{4-(E-1)m}.
\]

这里 child V 已含正确累计费用/真实时钟/公开状态；费用在终值中一次。令 D=4-(E-1)m，则
\[
A=\partial_m\Phi_E(m)=\frac{16E}{D^2}>0,
\qquad
B=\partial_{\log E}\Phi_E(m)=\frac{4Em(4+m)}{D^2}.
\]
在 E≥1、m∈[-4,0] 上 B≤0；终点 m=0 或 -4 时 B=0。

因此
\[
dQ=A\left[\sum_jp_j\,dV_j+
                \sum_jp_jV_j\,d\log p_j\right]+B\,d\log E.
\]
后一和等于 \(\sum_jV_j\,dp_j\)。\(\sum_jdp_j=0\) 允许减去预先冻结的 baseline，但不能删掉该项。policy score 与 physical joint-law score 只有在真实合法因子分解成立时才可相加分解；不能凭 duration、cost、result各自边际构造独立积。

若 \(E=\exp(4ad)\)，则
\[
d\log E=4(d\,da+a\,dd).
\]
a、d 对同一参数的导数包括已声明的 state/encoder/preference路径。若 flow还含其他显式参数，须另加其偏导；不能用只含 fixed-clock 的同图验证代替。

terminal若为 \(V=g-C\)，则 \(dV=dg-dC\)，累计fee仅扣一次。改变fee、clock或law后不再是“只有terminal loss变化”的目标。

## 3. 反向累加与公开可实施性

给 row 一个上游 cotangent λ，其 child 边贡献为 λ A p_j；所有 incoming、重复共享child和共享参数路径均累加。row 的 law贡献为 λ A V_j dp_j，clock贡献为 λ B dlogE。这个递推是固定公共图的全目标链式，不允许每个私有 hidden atom 独立选择动作。

参数化随机服务完成时间如果在 pending survival / partial signal 中透露信息，必须保留相应共同观察格或完整公开 trace law。单个 terminal(duration,result,cost) 联合表若丢中间filtration，仍不充分。按私有 duration 各自先 flow 再平均，通常不是原公共过程。

## 4. 与已读实现的对照

- InitialStatePortfolio.root_loss 是 entropic joint-context/path objective；它通过未detach的 log_probabilities 保 actor-law项，但其导数形式不是上述Riccati row。内部HCSN time_pre影响状态路径，不是已测physical clock。
- NeuralMedia.soft_partition 是连续proposal surrogate；实际tree用largest-remainder counts和argmax/序列化。不能把软score直接叫rounded-law梯度。
- 固定一动作、参数只影响leaf loss且law/clock/fee固定时，若只经过一个共同Riccati flow，则目标方向是普通mean terminal梯度乘共同正数A；这一profile不能区分“global NDU”与缩放普通loss的方向。多层/状态相关flow可能改变leaf权重，但仍须保所有路径和score项。
- Float研究的autograd是该声明浮点/连续扩展的导数，不自动是Q24/Q32/RNE或实际bytes程序的参数导数；选择midpoint、clipping、reload和实际评估需要各自保留语义。

这些是设计前件与代数结论，未运行模型、finite differences、参考入口或新科学试验。
