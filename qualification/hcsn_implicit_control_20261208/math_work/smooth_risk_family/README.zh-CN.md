# 凹形状风险族：同 generator/reset 的 C1 值、真实 renewal 与共享 QVI

日期：2026-12-08。代码与结果位于本目录；此前 `weight_work/smooth_risk/` 的二次风险算子、已上传的 `qvi_temporal_network/` p=2 网络保持不变。

**结论。** 二次形状 `2H-H²` 可以推广为有明确条件的一族凹变换。经正确 source 归一，它们都给出指定 threshold policy 的“折现事件计数 + 非负 running risk reward”，并可与原 Call advantage 共享一个经过逆向设计的最优 QVI。具体 `f_p(H)=1-(1-H)^p, p>=2` 的值对状态、边界和形状参数具有连续一阶导数，因而允许后续加入可学习形状。

**必须保留的区别。** `f_p(H)` 不是 first-hit transform，R 不是纯事件数或原 He–Xiong put。真实 renewal 仍是 `delta H(a)`。风险 source 的正则性严格弱于值：p=2 的端点在停止区存在 source 对 p 的跳变；2<p<=3 时 source 在状态边界一般也不是 C1。这些事实不妨碍下述固定合同证明，但不允许声称整个 reward/forward 图由此全域光滑。

## 1. 固定过程与一般形状的条件

活动态满足

\[
dX_t=\mu\,dt+\sigma\,dB_t,\qquad
\mathcal L=\mu\partial_x+D\partial_{xx},\quad D=\sigma^2/2,
\quad r>0,\ \sigma>0.
\]

选择下边界 b；首次到达后立即记一次事件，等待固定 refractory 时间 τ>=0，期间无 running reward，随后从固定物理位置 a 恢复。若 a<=b 且 τ>0，释放后立即再记事件并重新等待。正 τ 排除该分支的 Zeno 累积。τ=0 时必须有 a>b；非累积和可积性仍是可接受控制策略的要求。

记

\[
\kappa=\frac{\mu+\sqrt{\mu^2+2r\sigma^2}}{\sigma^2}>0,
\qquad \delta=e^{-r\tau},\qquad
H_b(x)=e^{-\kappa(x-b)_+}.
\]

`model.py` 在 μ<0 时使用等价形式 `2r/(sqrt(mu²+2r sigma²)-mu)` 避免相消。活动区内

\[
(\mathcal L-r)H=0,\qquad H(b)=1.
\]

H 才是真实折现首次到达变换。给定一般形状 f，以下是充分条件：

\[
f\in C^2([0,1]),\quad f(0)=0,\ f(1)=1,\quad
f'\ge0,\ f''\le0,\quad f'(1)=0.
\]

因此 h<=f(h)<=1。设

\[
d_f=1-\delta f(H_b(a))>0,\qquad A_f=d_f^{-1},\qquad
R_f(x)=A_f f(H_b(x)).
\]

正 τ 自动给出 `d_f>=1-delta>0`。对于一般非严格递增凹 f，**τ=0 和 a>b 仍不能单独保证 d_f>0**：f 可能在到达 1 之前已形成值为 1 的平台；此时必须另外检查 `f(H(a))<1`。下文具体 f_p 在 h<1 时严格小于 1，因此 τ=0 的正 gap 足够。

## 2. source、smooth fit 与真正的概率含义

活动区内由链式法则

\[
\mathcal L[f(H)]
=rHf'(H)+D\kappa^2H^2 f''(H).
\]

所以定义

\[
g_f(x)=A_f\left\{r[f(H)-Hf'(H)]-D\kappa^2H^2f''(H)\right\},
\qquad x>b.
\]

凹性给出 `f(h)-h f'(h)>=f(0)=0`，而 f''<=0，故 g_f>=0。固定 f 的 source 有界，尾部衰减；R_f 也有界。因此固定 threshold policy 的折现源积分存在。

在停止区将 source **明确延拓为其边界极限**：

\[
g_f(x)=A_f[r-D\kappa^2 f''(1)],\qquad x\le b.
\]

该延拓不会改变立即干预 policy 的 running integral，因为它不在停止区停留；但它是第 4 节全局 QVI 契约的一部分，不能默默替换成另一个外部奖励。

R_f 满足

\[
(r-\mathcal L)R_f=g_f\quad(x>b),\qquad
R_f(b)=1+\delta R_f(a),\qquad R_f'(b+)=0.
\]

停止区 R_f=A_f，故左右一阶导数均为零。值在状态边界 C1；可能存在二阶导数跳变，但广义 Itô 公式中没有由一阶导数跳跃产生的 local-time 项。

令事件时刻为 T_n。该值的明确含义是

\[
R_f(x)=\mathbb E_x\!\left[
\sum_n e^{-rT_n}
+\int_{\text{active times}}e^{-rt}g_f(X_t)\,dt\right].
\]

这里的期望针对已声明 b 的 reset policy。R_f 单独并非“最大化风险”的最优控制值：在活动区 R_f<=A_f，而立即干预的风险回报为 A_f；一般不能从 policy evaluation 推出风险目标自身的最优性。

### 2.1 renewal 推导不使用 f 伪装首次到达

设 killed source potential 为

\[
B_f(x)=\mathbb E_x\int_0^{T_b}e^{-rt}g_f(X_t)\,dt
=A_f[f(H_b(x))-H_b(x)].
\]

第二个等式来自相同的 killed PDE、零边界条件和有界性；它不是独立实验的计算方法。因真实首次到达变换是 H，续接方程为

\[
R_f(a)=\frac{B_f(a)+H_b(a)}{1-\delta H_b(a)},
\qquad
R_f(x)=B_f(x)+H_b(x)[1+\delta R_f(a)].
\]

代入后才得到 `A_f f(H)`。分母 `1-delta f(H(a))` 是为 smooth-fit 值选择的 **source 归一系数**；它不是一个新的 hitting renewal 系数。

若错误地使用未归一的 source `(r-L)f(H)`，实际 reset 值是

\[
V_{\rm unscaled}(x)=f(H_b(x))
+\frac{\delta H_b(x)f(H_b(a))}{1-\delta H_b(a)},
\]

于是

\[
V_{\rm unscaled}'(b+)
=-\frac{\kappa\delta f(H_b(a))}{1-\delta H_b(a)}<0
\]

（有限正常合同下）。因此 source 归一是保持 smooth fit 的必要构造步骤，不能省略。

### 2.2 refractory 相位与样本轨迹

剩余等待时间 s∈[0,τ] 时

\[
R_{f,\rm age}(s)=e^{-rs}R_f(a).
\]

在事件发生时，从活动边界值 A_f 进入剩余等待 τ 的值 `delta R_f(a)`，两者相差一次事件奖励 1。因此空间 smooth fit 不意味着单个样本的 value/reset 时间轨迹为 C1。population 观测的连续性必须由 law 与通量演化另外证明；本目录不重复该证明。

## 3. 具体可学习族 f_p

对于 p>=2，令 h=H、z=1-h：

\[
f_p(h)=1-z^p,\qquad
f_{p,h}=pz^{p-1},\qquad
f_{p,hh}=-p(p-1)z^{p-2}.
\]

采用 p=2、z=0 时 `z^0=1` 的正确极限。p>2 时 `f_{p,hh}(1)=0`。归一分母可以稳定地写成

\[
d_p=(1-\delta)+\delta(1-H_b(a))^p,
\quad A_p=d_p^{-1},\quad R_p=A_p f_p(H_b(x)).
\]

本节 A_p 的下标表示“选择第 p 个形状”，不是参数导数。

对应活动区 source 为

\[
g_p=A_p\left\{
r[1-z^p-phz^{p-1}]
+D\kappa^2p(p-1)h^2z^{p-2}\right\}.
\]

`model.py` 用 `expm1/log1p` 和小 h 的收敛级数计算 `f-h f_h`，避免两个 O(h) 项相减而损失正的 O(h²) 项。`integral_oracle.py` 独立采用

\[
f_p(h)-h f_{p,h}(h)=I_h(2,p-1)
\]

这个 regularized incomplete-beta 恒等式计算同一 source，随后实际积分 killed Green kernel；它不调用候选模型。

### 3.1 值关于状态、b 与 p 的导数

以下 b 导数固定物理 x、a，以及 μ、σ、r、τ；不能把它解读成“固定原 cost 不变却任意移动最优边界”的导数。

定义

\[
\dot f_p(h):=\partial_p f_p(h)=-z^p\log z,
\qquad 0^p\log0:=0,
\]

\[
F_b(x):=\partial_b f_p(H_b(x))
=\mathbf1_{x>b}\,\kappa H_b(x)\,p[1-H_b(x)]^{p-1}.
\]

两者在 h=1 / x=b 的延拓均为 0。于是

\[
\partial_x R_p=-A_pF_b(x),
\]

\[
\partial_b A_p=\delta A_p^2F_b(a),\qquad
\partial_p A_p=\delta A_p^2\dot f_p(H_b(a)),
\]

\[
\boxed{\partial_bR_p=A_pF_b(x)
+\delta A_p^2F_b(a)f_p(H_b(x))},
\]

\[
\boxed{\partial_pR_p=A_p\dot f_p(H_b(x))
+\delta A_p^2\dot f_p(H_b(a))f_p(H_b(x))}.
\]

在满足 d_p>0 的局部参数域，R_p 与这些一阶导数联合连续；p=2 采用参数域内的单侧导数。a=b 也没有一阶导数跳跃，因为 F_b(a) 在该点趋零。p=2 时值一般不是状态 C2；p>2 时状态二阶导数在边界趋零。对单个有限 p，这些是解析正则性结论，非仅由有限差分观察推断。

正 τ 提供以下保守的全域值导数界：

\[
|\partial_xR_p|\le\frac\kappa{2(1-\delta)},\quad
0\le\partial_bR_p\le\frac\kappa{2(1-\delta)^2},\quad
0\le\partial_pR_p\le\frac1{e p(1-\delta)^2}.
\]

理由是 `max_h p h(1-h)^(p-1)=(1-1/p)^(p-1)<=1/2`、`max_z -z^p log z=1/(ep)` 和 `A<=1/(1-delta)`。需要覆盖 p 区间时，用区间下端 p_min 替换最后一式的 p。对网络中归一后的 `(1-delta)R_p`，相应界乘以 `1-delta`。这些不是全网络收敛、训练误差或 law 离散导数界。

### 3.2 source 参数导数及不能删掉的正则性限制

在活动区 0<h<1，记无幅度源项

\[
S_p(h)=r[f_p-hf_{p,h}]-D\kappa^2h^2 f_{p,hh}.
\]

则

\[
\partial_hS_p=-rh f_{p,hh}
-D\kappa^2[2h f_{p,hh}+h^2f_{p,hhh}],
\]

\[
f_{p,hhh}=p(p-1)(p-2)z^{p-3},
\]

其中 p=2 的三阶导数恒为 0，不使用不定形式 `0*0^-1`。形状导数为

\[
\begin{aligned}
\partial_pS_p={}&r[-z^p\log z-hz^{p-1}(1+p\log z)]\\
&+D\kappa^2h^2z^{p-2}[(2p-1)+p(p-1)\log z].
\end{aligned}
\]

因此活动区

\[
\partial_bg_p=(\partial_bA_p)S_p+A_p\kappa h\partial_hS_p,
\qquad
\partial_pg_p=(\partial_pA_p)S_p+A_p\partial_pS_p.
\]

停止区的 source 为

\[
g_p(x\le b)=
\begin{cases}
A_2(r+2D\kappa^2),&p=2,\\
rA_p,&p>2.
\end{cases}
\]

因此，当固定 x<=b 而 p↓2 时，source 极限比 p=2 的 source 少 `2D kappa² A_2`。R_p 的值与一阶导数却仍连续。API 在 p=2 停止区的 `source_derivatives['shape']` 返回 NaN，明确表示不存在有限导数；不能把它替换成 0。

固定 p 时，source 在状态边界连续，但其状态/边界一阶导数有如下区别：

| 形状范围 | source 在 x=b 的行为 |
|---|---|
| p=2 | 左右一阶导数不匹配，非 C1；对 p 还存在上述跳变。 |
| 2<p<3 | 活动侧导数因 `(x-b)^(p-3)` 可发散，非 C1。 |
| p=3 | 活动侧导数有限但通常与停止侧不同，非 C1。 |
| p>3 | source 的一阶导数匹配；在远离 p=3 的紧参数域可使用联合 C1 性。 |

若后续算法直接对 source 做全域 AD 或要求 C1 reward contract，应选 p_min>3 或另造在端点具有更高阶平坦性的族。若算法只使用当前网络的价值字段，R_p 的 C1 性已满足这部分局部字段要求；这不自动证明完整 law 离散路径的光滑性。

## 4. 与 Call advantage 共享一个声明清楚的最优 QVI

沿用 `math_work/new_free_boundary/` 已证明的 base contract：running reward qx、每次事件成本 c>0、固定 a、等待 τ。其最优值为 U、最优边界为 b、`I=U(b)=-c+delta U(a)`，以及

\[
C=U-I\ge0,\qquad
I=\frac qr\left(b+\frac{\sigma^2\kappa}{2r}\right).
\]

**先固定这个 base 合同以及由其 b 构造的 g_f。** 对 λ>=0，声明新的完整目标为 running reward `qx-lambda g_f(x)`，事件成本 `c+lambda`，相同 generator、reset、refractory；候选最优值

\[
W_\lambda=U-\lambda R_f.
\]

其干预算子为

\[
\mathcal M W_\lambda
=-(c+\lambda)+\delta W_\lambda(a)
=I-\lambda A_f=W_\lambda(b).
\]

所以全状态干预优势

\[
W_\lambda-\mathcal M W_\lambda
=C+\lambda(A_f-R_f)\ge0.
\]

活动区 continuation residual 为 0。停止区的 residual 必须保留 f''(1) 项：

\[
\begin{aligned}
&(\mathcal L-r)W_\lambda+qx-\lambda g_f\\
&=qx-rI+\lambda A_fD\kappa^2 f''(1)\le qx-rI<0,
\qquad x\le b.
\end{aligned}
\]

因此在相同的可接受策略、折现可积性与横截条件下，`max{continuation, M W-W}=0`；标准 verification 经广义 Itô 与可选采样给出任意策略的值不超过 W，阈值策略达到 W。正 τ、有界 source 与线性增长 U 足以继承本 benchmark 已声明的可积性条件。τ=0 分支沿用 base 的非累积可接受策略条件；不在本目录额外引入可能无限事件的非法控制。

该证明说明同一 b 对所有 λ>=0 仍然最优，故固定 base 合同和预构造 source 时

\[
\boxed{\partial_\lambda W^*=-R_f.}
\]

这使 C1 风险值成为同一个声明目标的真实参数敏感度。λ 同时改变 running penalty 和 event cost；不是单独改变原始 c。f_p 变化也改变了 source 契约；在相同 base b 下 `partial_p W*=-lambda partial_p R_p` 只是这个逆设计目标族的敏感度。

λ<0 时上述 obstacle 与停止不等式均可能失效，不能外推。也不能对每个 trial boundary 重新构造一次 source，再声称它们是在比较同一个外部目标。

## 5. 独立数值验收

`PROTOCOL.md` 在运行前声明固定 cases/gates。第一次正式 qualification 全部通过；此前一次标量 API smoke check 暴露 `numpy.float64` 不支持原位索引的问题，已通过将 source-b 导数显式建成 0 维数组修正，未改变公式或验收阈值。没有隐藏一轮失败的正式资格实验。

`integral_oracle.py` 不导入候选模型。它分别数值积分真实 inverse-Gaussian first-passage density 和 killed Green kernel，再以 `delta H(a)` 续接。source 的 elementary 与 incomplete-beta 两种计算也独立；oracle 没有调用 `B=A(f-H)` 闭式来证明自己。

| 检查 | 本次实测结果 |
|---|---:|
| 合同数，p∈{2,2.5,3,5} | 24 |
| 独立 FPT/Green 风险积分点 | 96 |
| 最大 scaled 风险积分误差 | 1.4385e-14 |
| 首次到达变换积分最大绝对误差 | 4.4409e-16 |
| 活动 PDE 最大 scaled residual | 6.9629e-16 |
| value matching 最大 scaled residual | 9.8078e-17 |
| 值导数有限差分项数 | 612 |
| 值导数 h=1e-5 最大 scaled 误差 | 1.8419e-8 |
| source 导数有限差分项数 | 408 |
| source 导数 h=1e-5 最大 scaled 误差 | 4.2296e-8 |
| 与旧 p=2 算子的最大 scaled 差异 | 2.5239e-16 |
| 共享 QVI 合同/形状/λ 组合数 | 48 |
| 最大 QVI 正违反 / complementarity residual | 3.4106e-13 |
| scalarized objective 独立积分最大 scaled 误差 | 1.4574e-15 |
| λ 敏感度独立积分差分最大 scaled 误差 | 2.4301e-12 |

详细数值、源文件 SHA256、接触极限、分支检查和非正则性负对照见 `RESULTS.json`。值的 scaled error 分母为 `1+abs(reference)`，不是纯相对误差；表中没有将 machine precision 当作解析证明。梯度有限差分也包含更粗/更细步长，h=1e-6 的值/source 最大误差分别为 2.31e-9 / 9.87e-10。

未归一 source 的负对照在本 fixtures 上出现最大边界斜率绝对值 32.14；当前网络中间 b 的 p=2 source 参数跳变极限约为 0.34238。它们说明失败语义真实存在，不能因正例积分通过就删去。

复现：

```bash
python math_work/smooth_risk_family/qualify.py
```

只依赖 NumPy、SciPy，以及已存在的 base-QVI 模块依赖；没有任务训练数据、GPU 或外部模型调用。

## 6. API 与后续受控加入形状参数

```python
from model import Contract, SmoothRiskFamily

risk = SmoothRiskFamily(Contract(shape=2.5))
fields = risk.evaluate([-0.3, -0.25, 0.0, 0.8])
R = fields['risk_plus_events']
dR_db = fields['derivatives']['boundary']
dR_dp = fields['derivatives']['shape']
source = fields['running_risk_source']
age_value = risk.refractory_value([0.0, 0.05, 0.1])
```

`state_second_derivative_away_boundary` 在 p=2 的 x=b 返回 NaN，因为该二阶导数不存在。`active_second_derivative` 给出活动侧公式（x=b 时为右极限），仅供活动区 PDE 检验使用；不把它误报为停止侧或二阶全局导数。source 的导数 NaN 规则见第 3.2 节。

对于当前 8 单元时序网，后续每单元加入一个 p，将参数从 166 增至 174。它改变的是每个单元相同 generator/reset 合同下的风险 source 族；C、physical law 离散、reset 和跨单元仅传 b 的拓扑都可以保持。若保持 boundary scheduler 的输出和速度域，已有 CFL/概率正性约束也可继续独立验收。

但本目录**未修改或训练该 174 参数版本**。合理下一步应固定已有 p=2 pilot，再单独声明形状范围、初始化、随机种子与训练预算，比较同一初始 p 的 frozen-shape / learnable-shape arm，并与 172 参数 MLP 等基线报告真实 wall time/内存/准确率。增加 8 个参数不等于等计算预算；完整 law 的成本仍然存在。

使用 `p=2+softplus(theta)` 会使有限 theta 下 p 严格大于 2，无法精确复现 p=2 初值；若采用这种实现，需要承认初始形状也变了，并做同初值对照。直接约束 p>=2 可保留精确 p=2，但优化器投影/裁剪的数值路径可能有自己的 kink。不能用值本身 C1 来省略这层实现审计。

上述结果关闭的是局部解析形状族、reward/reset 语义、共享 QVI 和一阶参数梯度这一块；它没有证明多模态能力、训练优于 BP、最优隐藏 targets 可获得、full-law 网络全局最优控制或学术首创。

## 7. 研究定位与来源

本目录的 source/reset/QVI 公式和证明为当前合同的直接推导，属于 reward 逆设计。**幂形状本身已有精确先例**：Wang (1996) 原文 §5.2、印刷第 82 页把 `1-(1-h)^p` 称为 dual-power distortion；因此包括 p=2 在内的函数不能主张首创。完整构件先例与基线讨论见 `../qvi_temporal_network/NOVELTY_AND_BASELINES.zh-CN.md`。相关原始背景包括：

- He–Xiong (2012), *Rollover Risk and Credit Risk*, [作者原文](https://www.princeton.edu/~wxiong/papers/rollover.pdf)：本项目的金融建模启发，不是当前 Brownian reset / risk-source 合同。
- Christensen–Salminen (2017), *Impulse control and expected suprema*, [作者全文](https://arxiv.org/pdf/1503.01253)：固定 reset、running-reward resolvent 归约及解析控制方法的先例；不是本目录公式的优先权证明。
- Ng–Harada–Russell (1999), *Policy invariance under reward transformations*, [原始论文](https://people.eecs.berkeley.edu/~pabbeel/cs287-fa09/readings/NgHaradaRussell-shaping-ICML1999.pdf)：policy-preserving reward shaping 背景；不将其离散定理未经验证直接替代本目录连续 impulse 证明。
- Klimmek (2014), *Parameter dependent optimal thresholds, indifference levels and inverse optimal stopping problems*, [原文 DOI](https://doi.org/10.1239/jap/1402578639)：逆最优 stopping 的背景。具体 reset/source/shape 组合的首创性仍需要精确 claim 和引用链核查。
- Wang (1996), *Premium Calculation by Transforming the Layer Premium Density*, ASTIN Bulletin 26(1), 71–92，[原始论文](https://www.casact.org/sites/default/files/database/astin_vol26no1_71.pdf)：上述形状的直接先例，不包含本目录的神经网络构造。
