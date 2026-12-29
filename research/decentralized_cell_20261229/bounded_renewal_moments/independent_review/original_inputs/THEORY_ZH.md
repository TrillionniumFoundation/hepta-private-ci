# 重复发放过程到有界 NDU 的正六维矩提升

日期：2026-12-29（America/New_York）。研究实现对应 lift.py。

## 1. 固定过程与目标

沿用 main489 的 STOCHASTIC_RENEWAL_LIFT_ZH.md：ready→inactive 以率 h(t) 发放，inactive→ready 以率 1/2 恢复，N 记录发放次数。h(t)∈[0,1] 是固定外生路径；N0=0，R0~Bernoulli(a0)。神经时间不是执行墙钟。

固定 η>0，q=exp(-η)，a=1-q，令 Y=1-q^N。每条路径都有 0≤Y<1。它表达重复事件的饱和效用，无需截断 N，也不把 E[N] 的界当作 N 的确定性界。它是一个明确的新任务读出，不等于原始无界计数收益，也不包含任意 (B,N) 联合效用。

记 G_r=E[q^(2N)1_{R=r}]、S_r=E[q^N(1-q^N)1_{R=r}]，r=0,1。按 (G_1,G_0,S_1,S_0,m,s) 排列，m=E[Y]、s=E[Y²]。生成元逐项给出：

```
G_1' = -h G_1 + (1/2) G_0
G_0' = q² h G_1 - (1/2) G_0
S_1' = -h S_1 + (1/2) S_0
S_0' = q a h G_1 + q h S_1 - (1/2) S_0
m'   = a h (G_1 + S_1)
s'   = a² h G_1 + 2 a h S_1
```

初值是 (a0,1-a0,0,0,0,0)。发放把 q^N 乘 q，q^(2N) 乘 q²；恢复不改变 N。发放时 Y 增量为 a q^N，Y² 增量为 a²q^(2N)+2a q^N(1-q^N)，得到最后两行。Poisson 支配保证非爆炸，有界函数允许应用生成元并交换期望。

六维矩阵的非对角元非负，精确流保持非负。还有恒等式：

```
m + G_1 + G_0 + S_1 + S_0 = 1
E[q^N] = G_1 + G_0 + S_1 + S_0
E[q^(2N)] = G_1 + G_0
Var(Y) = s-m² = E[q^(2N)] - E[q^N]²
```

分段常 h 的解为按真实时间顺序相乘的六阶矩阵指数。不同段一般不交换，不能先平均 h。理论也适用于有界可测外生 h 的线性非自治方程；程序只实现明确的分段常路径。

## 2. 稳定计算与数值范围

直接计算 1-PGF(q)、1-2PGF(q)+PGF(q²)，在小 η、小时间时会发生消减。六维提升累加 m、s 的非负源项，a 用 -expm1(-η) 计算。较大 m 时用 PGF 形式计算方差，减少接近 1 的数相减；两种原始方差都写入结果。

当前 F64/SciPy 实现限定 η∈(0,32]、最多 128 段、总神经时间≤128。范围和守恒检查使用 2e-12 容差，容差内极小负方差置零并记录。这不是 expm 的全域舍入误差界；certified_roundoff_bound 保持 null。精确实数定理与有限浮点资格分别成立。

## 3. 接入现有双矩 NDU

设 Δ>0、ρ≥κ≥0、β≥0，定义

```
H(u) = (1+Δρ)u + Δκ log cosh(u)
F(Y) = E[Y] + Δr - βΔ(sqrt(1+Var(Y)/Δ)-1)
U(Y) = H^(-1)(F(Y))
```

这正是固定 main489 moment_risk.py 的 from_moments 目标。H'≥1+Δ(ρ-κ)>0，所以逆存在、唯一，Lipschitz 常数 C=[1+Δ(ρ-κ)]^-1。调用前校验原文件 SHA256 a03626e97176fd46bdc49c9015b261cbb04daf948514992f5e7b7fac9b74dbec，未复制改写另一套效用求解器。

对任意有界方向 V，固定概率 law 的方向导数为

```
DF(Y)[V] = E[(1 - β(Y-E[Y])/sqrt(1+Var(Y)/Δ)) V].
```

证明由 DVar(Y)[V]=2E[(Y-EY)V] 直接得到。当 Y∈[0,1] 且 β≤1 时，括号非负，其期望等于 1。因此 F 对逐路径 payoff 改善单调，沿 [0,1] 内的线段有 |F(Y)-F(Y')|≤||Y-Y'||∞，U 的相应界为 C 倍。ρ>κ 时 C<1；等号情形不能称严格收缩。

这条 β≤1 是对所有 law 成立的充分门槛，未声称必要。程序在该研究 adapter 中拒绝 β>1；它没有改动上游 Driver 可表达的更广域。方差风险是中心化 L2 范数组成的凸函数，F 凹；H 凸且严格递增，H^-1 凹且递增，故 U 也凹。这是固定 law 下的 payoff 性质，不证明自适应改变 h、网络联接或观测 law 后仍满足同一控制结论。

现有 moment_risk.py 的有限显式概率接口要求正概率及有限事件数；本实现调用它的 from_moments，不把可能有零质量的 CTMC 状态冒充满足该接口，也不假称构造出了无限维创新坐标。具体径向全方差目标直接由有界 Y 的两个矩定义。

## 4. 独立有限计数参考与目标误差

为独立核对提升，在 N<K 时保留 (N,R)，把所有 N≥K 的状态聚为一个吸收状态。由于 N 不会下降，该聚合精确给出 min(N,K) 的 law。没有删除尾概率，也没有对剩余质量重归一化。定义 Y_K=1-q^min(N,K)，则

```
0 ≤ Y-Y_K ≤ q^K 1_{N≥K}
ε = q^K P(N≥K)
0 ≤ E[Y]-E[Y_K] ≤ ε
0 ≤ E[Y²]-E[Y_K²] ≤ 2ε
|Var(Y)-Var(Y_K)| ≤ 4ε
```

最后一式用 |m²-m_K²|≤2|m-m_K|。上游 moment_error_bound 因而给出固定 reward 下的效用误差界 C(1+2β)ε；数值根残差另加 C 倍。程序比较时把声明的浮点比较容差单列，未将它包装为严格舍入界。六维实现本身直接计算未截断 Y 的矩，有限计数模型只作独立参考。

恒定 h=1/2 时还有独立等待时间参考：初始 ready 条件下，第 n 次发放时间服从 shape=2n-1、rate=1/2 的 Erlang 分布；初始 inactive 时为 shape=2n。两者按 a0 混合就给出 P(N≥n)。另外，资格脚本用稀疏 Poisson uniformization 逐步迭代 count law，并明确保留被省略的 Poisson 质量；它不复用六维矩阵。

## 5. 实际核验

冻结三个源文件后实际执行了 **253/253** 项检查，主体耗时约 0.411 秒：216 个完整尾聚合误差/效用界案例、18 个独立 Erlang law、12 个独立 uniformization、2 个 80 位 Decimal 小时间参考、3 个分段常输入、1 个顺序敏感性案例、1 个域外 β 拒绝。无随机训练、无用户样本、无候选采用。

所有案例最大守恒误差为 2.44249e-15。T=η=1e-12、h=1/2、a0=.4 时，80 位参考均值约 2e-25、二阶矩约 2e-37；六维计算相对误差约 1e-16 至 2.1e-16，而直接 F64 的 1-PGF 给 0。另一个小时间案例的朴素 PGF 方差约 1.11e-16，真实方差约 2e-21。这说明稳定累积在这些具体情形解决了实际消减问题，不能据此声称任意参数全域相对误差已证明。

输入顺序案例的正向均值约 .1537167621，反向约 .1460754465，验证了不能任意交换段。全部原值和源摘要见 RESULTS.json；一般结论由上述生成元与误差推导提供，有限数值例子核对实现。

## 6. 接口与剩余条件

接口需要绑定实际外生 schedule、神经时间、恢复率、η、初态、读出语义、driver 与来源版本。Python 字典和 digest 不认证真实数据或授权。当前 bounded_utility 假定输入确为 moment_lift 的结果，并只实现上述充分 β 门；它不是接收任意外部矩估计的生产准入系统。

本工作闭合了一个具体的 renewal→有界任务矩→现有 NDU 数值链路。随机互联后的 E[hR] 相关性、由未知语义学习 η/目标、任意 (B,N) 联合效用、动态策略观测结构、联合 Cell 收缩、HIA 原生数值实现和独立用户的任务收益仍需各自验证。六维闭合的成本不随未截断计数状态数增长，但只适用于这一个固定 η 的读出族，不覆盖任意 nonlinear foundation model。

### 固定来源

- [随机 renewal 过程与原均值解释](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/489409ae14c07c2c8cded4b9ecb9719625cb45ad/research/hcsn_rollover_theta_20261229/STOCHASTIC_RENEWAL_LIFT_ZH.md)
- [现有 moment NDU 实现](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/489409ae14c07c2c8cded4b9ecb9719625cb45ad/experiments/multimodal_output_portfolio/moment_ndu_risk_20261229/moment_risk.py)
- [现有 moment NDU 条件推导](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/489409ae14c07c2c8cded4b9ecb9719625cb45ad/experiments/multimodal_output_portfolio/moment_ndu_risk_20261229/THEORY_ZH.md)
