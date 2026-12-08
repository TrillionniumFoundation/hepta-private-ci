# 正值 harmonic NDU 的误差传播与条件 critic 接口

## 1. 本增量的边界

仓内 [f3a1725 的非熵递归规范](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/f3a172526a895a1d87f50a9832be9932b1d88458/experiments/multimodal_output_portfolio/recursive_ndu_20261208/portfolio_math/NON_ENTROPIC_RECURSIVE_NDU_SPEC.zh-CN.md)
已经定义 `H(p,v)=1/sum(p/v)`、有限 Bellman 递推、正值域、完整参数梯度、
条件倒数矩回归，以及有效但偏宽的绝对误差界。本文件沿用该 profile，
补充更紧的区间界和适合实现的相对误差分析；不把该 profile 或下述
初等不等式主张为新的通用递归效用理论。

所有比较都固定完整状态、可行控制集、信息过滤、外部 objective、核和
效用单位。未知支持、错误动作屏蔽、未来信息泄漏和预算违约不属于
下列数值误差界能自动覆盖的问题。

## 2. 绝对误差：更紧的全局常数

设 `p` 为概率向量，所有 continuation values 位于同一个正区间
\(m\le v_i\le M\)，且 \(m>0\)。记

\[
H_p(v)=\left(\sum_i p_i/v_i\right)^{-1}.
\]

每个坐标的偏导数均非负，且

\[
\sum_i\partial_{v_i}H_p(v)
=H_p(v)^2\sum_i p_i/v_i^2
=\frac{\mathbb E X^2}{(\mathbb E X)^2},\qquad X=1/v.
\]

令 \(a=1/M,b=1/m,\mu=\mathbb EX\)。由
\((X-a)(X-b)\le0\) 得
\(\mathbb EX^2\le(a+b)\mu-ab\)。因此

\[
\frac{\mathbb EX^2}{\mu^2}
\le\frac{a+b}{\mu}-\frac{ab}{\mu^2}
\le\frac{(a+b)^2}{4ab}
=\frac{(M+m)^2}{4mM}=K(m,M).
\]

最后一个一元函数在 \(\mu=2ab/(a+b)\) 达到最大值。沿连接 `v` 和
`w` 的线段积分梯度，得到

\[
|H_p(v)-H_p(w)|\le K(m,M)\|v-w\|_\infty.
\]

取 `v=(m,M)`、`p=(m/(m+M),M/(m+M))`，梯度和等于该界；可从区间
内部任意逼近，所以这是该区间上的最优统一 Lipschitz 常数。
例如 `m=1,M=9` 时，旧有效上界为 81，新界为 `25/9`。
它仍可能大于 1，不能把 harmonic 聚合误认为绝对误差非扩张。

### 转移核的全变差误差

若 `p,q` 定义在同一个完整支持上，令
\(d=\operatorname{TV}(p,q)=\tfrac12\sum_i|p_i-q_i|\)。有

\[
|H_p(v)-H_q(v)|
\le \frac{M(M-m)d}{m+(M-m)d}.
\]

证明：倒数均值的差至多 `(1/m-1/M)d`，二者的较小均值至少为 `1/M`。
对正数 `x` 和 `e`，`1/x-1/(x+e)` 随 `e` 增大、随 `x` 减小而增大，
代入上述两界即得结果。取 `p=delta_M`、`q=(1-d)delta_M+d delta_m`
可达到等号。该式优于线性化后的旧界
`M^2(1/m-1/M)d`，并保留了大误差时的有界性。

若 `R=i+beta H`，立即项和折扣固定，则两界乘以 `beta`。
完整 Bellman 值或策略比较还需逐阶段传播，而不能只报告某一层残差。

## 3. 相对误差：正值坐标中的非扩张

定义对数距离
\(d_{\log}(v,w)=\max_i|\log v_i-\log w_i|\)。
如果此距离不超过 `epsilon`，则
`exp(-epsilon)w <= v <= exp(epsilon)w`。
`H` 的单调性和一次齐次性直接给出

\[
|\log H_p(v)-\log H_p(w)|\le d_{\log}(v,w).
\]

对 \(R(v)=i+\beta H_p(v)>0\)，若 `i>=0,beta>=0`，同样有

\[
|\log R(v)-\log R(w)|\le d_{\log}(v,w).
\]

例如上界来自 `i+beta exp(epsilon)H(w) <= exp(epsilon)R(w)`；
下界同理。若还存在共同的 `i_min>0` 和 `beta<=beta_max`，且
`H<=M`，沿对数坐标中的路径求导可进一步得到

\[
\sum_i\frac{\partial\log R}{\partial\log v_i}
=\frac{\beta H}{i+\beta H}
\le\frac{\beta_{\max}M}{i_{\min}+\beta_{\max}M}
=\kappa<1.
\]

同一合法动作集合上的 `max`、精确正值 STOP payoff，以及预先声明的
固定正区间投影都保持这一界。投影必须本来就是所选 profile 的定义，
不能为了通过验证临时加 clamp 而声称目标没有改变。

两项限制十分关键：

- `i=0` 时，即使 `beta<1`，对数误差常数仍为 1；乘以折扣只是给 log
  value 加常数，不是对数坐标中的收缩。
- `i<0` 时此非扩张结论不成立。例如 `i=-0.9,beta=1`，确定性
  continuation 从 1 增至 1.1，输入比例 1.1，聚合值却从 0.1 增至 0.2，
  比例为 2。成本处理必须服从已注册的正值域与联合结果定义。

## 4. 条件 critic 必须估计正确的量

应回归
\[
s(x,a)=\mathbb E[1/V_{k+1}(S')\mid x,a],\qquad H(x,a)=1/s(x,a).
\]

可以用受正值域约束的参数化来表示 `s`，但监督目标必须保持这个条件
算术均值。例如平方损失对随机 target `1/V_next` 的条件期望最小点
就是 `s`；`exp(o)-Y o` 的条件期望最小点也满足 `exp(o)=E[Y|x,a]`。
网络限制、有限优化、cross-fit、外推和校准仍要独立验证。

不能把 `log(1/V_next)` 当监督 target 做平方回归，然后指数化并取倒数。
那会得到另一种几何聚合。例如 `V=1,9` 各半，真实 `H=9/5`，错误的
log-target 方法给出 3。二者差异是目标被改变，不是训练精度误差。

在正值域内有精确关系
\[
|\log\widehat H-\log H|=|\log\widehat s-\log s|.
\]
这说明条件倒数矩的乘法误差直接变成效用的乘法误差，避免先套宽的
`M^2` 绝对误差常数。该恒等式不意味着拟合损失已经给出了统一校准界。
有限粒子的均值可以估计 `s`；直接取该均值的倒数通常有有限样本偏差。

## 5. 有限时域的策略证书

设 `Q*_k` 是真实最优 continuation 对应的正值 action value，STOP 也
包括在候选中。假设在全部可能到达的状态和合法动作上，真的建立了
`|log Qhat_k-log Q*_k|<=epsilon_k`。令策略对 `Qhat` 贪心。
单步最优性给出

\[
\log Q_k^*(a_k^*)-\log Q_k^*(\widehat a_k)\le2\epsilon_k.
\]

若每层真实递归算子在上述对数距离中的常数为 `kappa_k`，并且精确
终局相同，则后向归纳得到

\[
0\le\log\frac{V_k^*}{V_k^{\widehat\pi}}
\le D_k=2\sum_{j=k}^{H-1}
\left(\prod_{r=k}^{j-1}\kappa_r\right)\epsilon_j.
\]

若又有 `V*_k<=M_k`，绝对 regret 至多
`M_k(1-exp(-D_k))`。这个结论要求相同合法集、完整真实核和统一误差；
平均训练残差、已访问状态上的误差、被训练 critic 自己输出的区间都
不能直接代替此前提。仅有 Bellman residual 时，须先传播为 value/Q
误差；核、observer、单位转换和数值误差也要一起计入。

归档示例取 `[m,M]=[1,9]`、`i>=1/5`、`beta<=4/5`，故
`kappa=36/37`；假设每层真实统一 log-Q 误差不超过 `1/1000`，传播
20 层。JSON 中给出的界是这些假设成立时的计算结果，不是已训练
神经 critic 的实测保证。

## 6. 本次执行证据

`harmonic_stability_reference.py` 使用 `fractions.Fraction` 验证：

- 5 个正区间的绝对 Lipschitz 极值；
- 每个区间 21 个 TV 极值，共 105 个精确等式；
- 2,048 个不同维度的有理概率/正值样本上的绝对界、TV 界、相对界和
  聚合器对数导数和；
- log-target 偷换、折扣不收缩 log 误差、负立即项扩大相对误差的反例。

这些计算为上述证明提供独立实现检查，不是以抽样代替证明。
没有执行神经网络、优化器或媒体生成。完整结果和脚本 SHA256 保存在
`harmonic_stability_results.json`，须与真实 kernel/critic 的后续资格分开。
