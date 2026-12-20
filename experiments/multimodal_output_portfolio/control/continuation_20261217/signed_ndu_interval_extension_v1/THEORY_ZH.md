# 有符号递归 NDU：共同值域、单调性、伴随与误差

## 0. 身份与适用范围

这是 signed_ndu_interval_extension_v1 的静态数学扩展。没有执行模型、求解器、候选、逆根 oracle、测试或 HIA；没有改动正在接收的 full-theta 实验、旧正值核、旧分数、旧质量门或 Git ref。真实 codec 的失败值 -1 和已计入终端值的费用原样保留，不作截断、平移或重新归一化。

本次研究由两个已冻结实现的定义出发：

- recursive_ndu_adjoint.py，8999 B，SHA256 25d681e27beee037425d150c673ba8d55958024747765be8e7d212cdb7737b71，Git blob 12d44ff17840810bf24348e1d89343cb5563cf9f。
- running_reward_bridge.py，13569 B，SHA256 a7d743d1158fd9fc670f52d1c5dd902d48eca8af7c08bdb99b29890cdd040508，Git blob 49ec2125edba831eaa923f46b477a40ae8b0c887。

两者目前明确要求值在 [0,1]，不能仅改变一条输入断言就称为有符号支持。下文是新的算子域及证明，不声称旧代码已实现这些结论。其固定参数检查仍须保留有限性及原 beta、cubic、dt 不超过 10^6 的数值准入；数学命题本身可在所列更一般的有限参数上成立。

## 1. 精确定义与本项目固定 profile

设子值 x_i 在共同闭区间 I=[l,u]，D=u-l，权重 w_i 非负且 Z=Σ_i w_i>0，p_i=w_i/Z。令

\[
\mu=\sum_i p_i x_i,\qquad
v=\sum_i p_i(x_i-\mu)^2,\qquad C=\mu-\alpha v.
\]

节点 rate r 是给定当前可观察状态后确定的一个标量。它不依赖本节点随后抽取的分支。固定 h、beta、eta 定义

\[
F(y)=y+h(\beta y+\eta y^3)=a y+b y^3,\quad
a=1+h\beta,\quad b=h\eta,\quad
T_r(x,w)=F^{-1}(hr+C).
\]

全文默认 alpha、h、beta、eta 非负、a>0、b≥0、l≤0≤u，且 D>0 时 2 alpha D≤1。D=0 且 I 含零时只有 I={0}，可直接按实际 RHS 处理，不除以 D。

项目 implicit profile 为

\[
\alpha=\frac14,\quad h=\frac18,\quad
\beta=1,\quad\eta=\frac18,\quad
F(y)=\frac98y+\frac1{64}y^3.
\]

因此在 I=[-1,1] 上 D=2、2 alpha D=1，
F(-1)=-73/64、F(1)=73/64。这里 cubic 指 eta；逆函数实际三次项系数 b=h eta=1/64。早期 HIA 两结果原型的 b=1/32 是另一个 profile，不能用它的整数常数替代这里的定义。

## 2. 条件期望减方差在整个共同有符号盒中单调

固定 p，对任意子值坐标，

\[
\frac{\partial C}{\partial x_i}
=p_i[1-2\alpha(x_i-\mu)].
\]

由于
\[
x_i-\mu=\sum_{j\ne i}p_j(x_i-x_j)\le D(1-p_i),
\]
有
\[
\frac{\partial C}{\partial x_i}
\ge p_i[1-2\alpha D(1-p_i)]\ge0.
\]

于是当 2 alpha D≤1 时，C 在整个 I^n 上逐坐标单调。等号 2 alpha D=1 仍然成立，而且偏导至少 p_i^2；正概率坐标严格增加，零概率坐标的一阶贡献为零。本项目 [-1,1]、alpha=1/4 正好属于这一闭边界，不需要人为增加一个 alpha 安全余量。

此结论固定 p 和 r。共同神经参数 theta 同时改变子值、权重和 rate 时，必须使用第 6 节的全链式导数，不能从子值偏导非负推出 theta 更新必然改进。

这一对所有概率分布统一有效的单调条件是尖锐的。若 2 alpha D>1，取两个端点 l,u，并让 u 的概率 p 足够小，则上端坐标导数
p[1-2 alpha D(1-p)]<0。由连续性可在区间内部选一个足够小的上端增量而得到反向变化。

一个具体反例说明为何不能沿用旧 [0,1] API 允许的 alpha≤1/2。取 alpha=1/2、p=(1/4,3/4)。从 x=(1/2,-1) 增加第一坐标得到 y=(1,-1)：

\[
C(x)=-\frac58-\frac12\frac{27}{64}
=-\frac{107}{128},\qquad
C(y)=-\frac12-\frac12\frac34=-\frac{112}{128}.
\]

所有输入均在 [-1,1]，第一坐标增加却使 C 减少 5/128。新的 signed 准入必须检查 2 alpha D≤1，不能只把旧下界 0 改为 -1。以上是代数反例，未作为计算案例运行。

## 3. 值域不变性、逆函数与负值语义

由 (x_i-l)(u-x_i)≥0，取期望并整理得到

\[
v\le(\mu-l)(u-\mu)\le D(\mu-l).
\]

因此 alpha D≤1 已足以保证

\[
C\ge l+(1-\alpha D)(\mu-l)\ge l,\qquad
C\le\mu\le u.
\]

这是比单调性更弱的条件，二者不应混称。单调条件成立时也可将全部坐标分别与常数 l、u 比较，得到相同不变性。若 alpha D>1，端点分布中 u 的小概率 p 给出
C-l=pD[1-alpha D(1-p)]<0，因此针对所有 law 的不变条件也不能无条件放宽。

F'(y)=a+3by²≥a>0，故 F 在实线上严格递增且具有全局逆函数 g。因为 l≤0≤u、a≥1、b≥0，

\[
F(l)\le l,\qquad F(u)\ge u.
\]

当 r=0 时 C∈I⊆F(I)，从而 g(C)∈I。更一般地，只要明确假设 F(l)≤l、F(u)≥u，同一论证成立；全局逆与以下 Lipschitz 结论仍另外依赖 a>0、b≥0。

\[
0<g'(z)=\frac1{a+3b\,g(z)^2}\le\frac1a.
\]

本项目在整个实线上有 |g(z_1)-g(z_2)|≤(8/9)|z_1-z_2|；若逆像在 [-1,1]，还可使用 g'≥64/75。这些界对正负 z 都成立。

负的终端 payoff 按原值输入，失败输入 -1 不会被改成 0。但 F 的偏好模型会把确定负延续值向零收缩：在 r=0、恒定子值 -1 的节点，输出 g(-1)>-1；添加零风险递归层会继续改变其折扣后的值。正值同时向零折扣。这是原奇三次 F 的时序偏好，不是数值裁剪。若产品语义要求失败无论深度都保持 -1，需要另外定义失败吸收/终止边界，不能声称当前算子已满足那种性质。

C 对常量平移满足 C(x+c)=C(x)+c，但有三次项时一般 g(z+c)不等于g(z)+c。把 [-1,1] 平移到 [0,1] 并继续使用同一 profile 不保留原 NDU；本扩展不采用这种替换。

## 4. Running reward 的真实 RHS 门

对于给定节点，正确的可接受条件是

\[
F(l)\le hr+C\le F(u).
\]

这是实际 RHS 域检查。不是把超界结果 clamp 回 I。严格区间证明若无法判定该条件，应输出域未决；若已证实际值超界，则拒绝。二进制浮点参考应拒绝非有限参数、乘积、和、导数或逆根结果，不能用残差报告替代域检查。

当 h>0，一个对 I 内所有 law 统一有效且由端点常数 law 说明为必要的 rate 区间是

\[
\frac{F(l)-l}{h}\le r\le\frac{F(u)-u}{h},
\quad\text{即}\quad
\beta l+\eta l^3\le r\le\beta u+\eta u^3.
\]

本项目为 r∈[-9/8,9/8]。例如全体子值 1、r=9/8 时 RHS=73/64、输出恰为 1；子值 -1、r=-9/8 时输出恰为 -1。此 rate 区间是“所有 law 统一保证”的条件，并非单个节点实际合法性的必要条件。例如子值全零、r=2 时 RHS=1/4 仍合法。

h=0 时不使用上述除法；rate 必须有限，但对数值与导数的贡献为零。对于 beta=eta=0 的 mean/MV profile，均匀覆盖整个 I 的 rate 区间退化为 {0}；一个具体节点仍可有更大的合法 rate，须由实际 RHS 判定。故三 profile 应分别检查，不能用 implicit 的 rate 区间替代另外两种。

随机 edge reward r_i 必须进入随机变量 x_i+h r_i 后再计算方差，包含相应交叉项。不能把它偷换为这里的单一节点 rate，更不能把随机成本的风险项丢掉。已从 terminal payoff 扣除的同一 utility fee 不应再作为内部 rate 扣一次；预算状态动力学和效用成本则可各自出现，二者本来承担不同语义。

## 5. 完整有符号区间传播

所有端点用精确有理数或带证明的向外舍入表示。下列步骤针对原始非负权重区间与有符号子值区间。它们不假设不同区间端点能够同时取到；丢弃依赖只会扩大包围。

1. 对每个乘积 w_i x_i，取四个端点乘积的最小和最大；不能把正值公式 w_lo*x_lo、w_hi*x_hi 直接复用到负值。
2. x_i² 的区间在跨零时为 [0,max(x_lo²,x_hi²)]；负区间两端平方的顺序相反。由此构造 m_num=Σw_i x_i 与 s_num=Σw_i x_i² 的区间。
3. Z=Σw_i 的下端必须严格正。对带符号 m_num/Z 使用四个端点商的 min/max；非负 s_num 也可统一使用该规则。如果调用者已经从真实 law 证明 Z=1，才可跳过除法。“Σp_lo≤1≤Σp_hi”本身不证明每个实现的精确归一关系。
4. mean 与所有子值支持的凸包相交。second moment 与各个子值区间的平方支持的凸包相交；不得把 signed support [l,u] 或未经重排的 [l²,u²] 当作二阶矩支持。
5. 对 mean 区间也用跨零平方规则。原始 variance 包围为 [s_lo-max(mean²),s_hi-min(mean²)]。与已证明的 [0,D_support²/4] 相交。在 [-1,1] 上统一方差上界是 1，旧 [0,1] 的 1/4 无效。
6. C 的原始包围为 [m_lo-alpha*v_hi,m_hi-alpha*v_lo]。满足第 3 节条件时，可以与 I 相交；这是利用已证明的数学不变性收紧证书，不是改变任何样本的值。
7. 加上 h*r 的包围，并以实际域或已证明的统一 rate 条件验收 RHS。仅在已证明 RHS⊆F(I) 后报告 signed 递归值。
8. g 单调，故对 RHS 两端分别严格反解即可包围输出。负端点采用第 8 节的有号舍入，不使用正根下界直接取负。

两个最小算术风险例：w∈[1,2]、x∈[-1,-1/2] 时乘积范围是 [-2,-1/2]，正值端点规则会错误地产生 [-1,-1]；分子 [-2,-1] 除以 [1,2] 也应得到 [-2,-1/2]，不能只算 lo/hi 与 hi/lo。

原 Q128 向外 floor/ceil 运算本身可以支持负有理数，但旧聚合公式和旧局部宽度上界不能自动继承。需要按本节重推 signed 宽度预算并单独验收；本文件没有静默扩大旧 Q128/Q80 精度或旧运行限额。原 exp/tanh/softmax、正值质量列和参数可实现性证明保持原身份。

## 6. Terminal / raw weight / rate 伴随

记 U=T_r(x,w)，s_F=a+3bU²。固定 profile 与拓扑，精确一阶导数为

\[
\frac{\partial U}{\partial x_i}
=\frac{p_i[1-2\alpha(x_i-\mu)]}{s_F},
\qquad
\frac{\partial U}{\partial r}=\frac h{s_F},
\]

\[
A_i=(x_i-\mu)-\alpha[(x_i-\mu)^2-v],\qquad
\frac{\partial U}{\partial w_i}=\frac{A_i}{Zs_F}.
\]

推导：dmu/dw_i=(x_i-mu)/Z，dv/dw_i=((x_i-mu)²-v)/Z；对 F(U)=hr+mu-alpha v 作隐式微分。Σp_i A_i=0，因此 Σw_i ∂U/∂w_i=0，与同乘 raw weight 不改变归一概率相符。

裸 softmax 概率 p=softmax(ell) 才给出 ∂U/∂ell_i=p_i A_i/s_F。项目实际 q=(1+11 softmax(ell))/16 有地板混合，不能把 q 当作该裸 softmax 的 p 来使用此简式。应先返回 raw-weight cotangent，再通过真实 q 的 Jacobian 收缩。

有限 DAG 上令根伴随为 1，逆拓扑逐边累加

\[
\lambda_j\mathrel{+}=\lambda_n\frac{\partial U_n}{\partial x_j}.
\]

重复 child、跨父节点共享延续均逐次累加；不可达节点的 terminal、weight、rate 梯度为零。共享节点只有在代表同一可观察后续问题时才允许别名合并，此语义由外层 admission 证明。

同一参数排列 theta 的总梯度是

\[
\nabla_\theta J
=\sum_{\text{terminal }t}\lambda_t\nabla_\theta\phi_t
+\sum_{n,i}\lambda_n\frac{A_{ni}}{Z_ns_{F,n}}\nabla_\theta w_{ni}
+\sum_n\lambda_n\frac{h_n}{s_{F,n}}\nabla_\theta r_n.
\]

这明确覆盖同一 theta 同时影响 encoder/flow/decoder/policy 的三类输出。它不提供 learned profile、拓扑切换、codec 量化或公共分组跳变的导数。边界导数是光滑延伸在可行方向上的一阶导数；零权重仅允许非负方向。

数学有限导数不代表任意二进制浮点计算顺序都不会中间溢出。实现可以保守拒绝发生中间溢出、下溢未决或非有限收缩的情况；不能把这种拒绝解释成精确梯度必然无穷。

## 7. 稳定性、Q32 与多层误差

由第 2 节非负 child 偏导及 Σ_i p_i(x_i-mu)=0，

\[
\sum_i\frac{\partial U}{\partial x_i}=\frac1{s_F}\le\kappa:=1/a.
\]

固定 law、rate 与 profile 的单节点在 sup 范数下为 kappa-Lipschitz。mean 与 MV 为 kappa=1；本 implicit 为 8/9。实际域可用全局光滑 g 延伸作差值论证，所报告节点仍须验收在 I 中。

对同一固定 DAG、同一精确 law 与 rate，若所有 terminal 的扰动绝对值≤epsilon，则根误差≤epsilon。所有路径恰有 L 个相同收缩节点时可强化为 kappa^L epsilon；存在浅层 STOP/不同深度时，不能把最大深度 L 代入这一强化式。一般逐节点安全递推是

\[
e_n\le\kappa_n\max_{j\in child(n)}e_j+e_{local,n}.
\]

因此，当原 codec 已证明其 Q32 RNE terminal 相对所定义真实 terminal 误差≤2^-33，且两者仍在 [-1,1]，原逐根≤2^-33 和两候选差值≤2^-32 的保守桥仍成立。不改原比较余量。这个结论固定概率和拓扑，不替代 policy F32、Hamilton 分配、冷加载或 codec 误差证书。Q32 是缩放 2^32 的表示，±1 对应 ±2^32，不能存入 signed 32-bit 整数。

对已经给定的精确离散 law，Q16 逆根下取整满足 0≤U-k/Q<1/Q。若输入真实 payoff 先按 Q16 RNE，则另有单节点≤kappa/(2Q) 的输入传播误差；再做逆根下取整需另加 <1/Q。逐层都舍入时应使用上式传播，不能把每层一 ulp 说成整个图一 ulp。rate 误差 delta_r 另贡献≤kappa*h*delta_r。

如以后还量化概率，令 TV(p,q)=1/2 Σ|p_i-q_i|。沿概率单纯形线段，C 的方向导数可写成
Σ dp_i B_mu(x_i)，其中 B_mu(x)=x-alpha(x-mu)²；其在 I 上单调，振幅≤D(1+alpha D)。故

\[
|T(p,x)-T(q,x)|
\le\kappa D(1+\alpha D)\,\mathrm{TV}(p,q).
\]

本项目该保守常数为 8/3。它是 utility 对 law 的影响界，不是旧动作概率实现自身的 TV 界；两者不能混用。该界不是必要最优常数，本包没有靠调整这个常数改原质量验收。

## 8. 负逆根下界必须使用 -ceil

F 为奇函数，g 亦奇。若 z≥0，n=floor(Q g(z))，并有精确等号标记 E=[F(n/Q)=z]，则

\[
\lfloor Qg(-z)\rfloor=
\begin{cases}
-n,&E,\\
-n-1,&\text{非 }E.
\end{cases}
\]

直接对正根 floor 取负，在非格点根时得到的是上界。一个确实来自两结果 Q16 law 的反例为 p=Q/2、A=-1、B=0、值为 A/Q 和 B/Q：

\[
C=-\frac1{2Q}-\frac1{16Q^2},\qquad -1/Q<g(C)<0.
\]

正确下取整为 -1，朴素取负会给 0，不能作 lower certificate。附属 INTEGER_SPEC_ZH.md 给出完整有符号商余数及 u64 分拆，未运行 oracle。

## 9. 旧全局上界工具不能直接迁移

当 b>0 时

\[
g''(z)=\frac{-6b\,g(z)}{(a+3b\,g(z)^2)^3}.
\]

g 在正半轴凹、负半轴凸。旧正域 Jensen 强化、cubic-inverse 切线上界与 t=0 的 U≤rhs/a 不能原样推广到 signed 域。对 rhs<0，有 g(rhs)>rhs/a，已直接反驳那个“上界”。需建立分区的有效包络或另一个全局证书，不能仅把 LP 的变量下界改为 -1。

固定 catalog 旧 upper 也不覆盖生成器改变后的新 class。本扩展不更新旧 lower/upper/gap，不把单调性、有限 DAG adjoint 或有限功能测试称为共享参数全局最优、Bellman 收敛或真正全模态训练完成。连续时间一致性、比较原理、稳定性、控制可拼接性各有独立前提。

## 10. 本次结论与后续准入

固定 alpha=1/4、beta=1、eta=1/8、h=1/8 的 [-1,1] 扩展在精确数学上成立：CE 单调、r=0 值域不变、逆函数 8/9-Lipschitz、三类输出伴随与 Q32 固定-law 稳定桥均可证明。

需要独立实现及验收的部分是 signed interval 聚合/逆根、signed API validator、完整宽度预算、有号整数 lowering 和实际保存对象的 signed 重评。正值旧结果不可改写；已经失败或未选择的 frozen 实验不可通过后继扩展追认成功。

本文与另外两份规范均为静态证明。同行仅纸面复核了第 2 节 p_i² 下界及整数分拆的核心恒等式；没有把这条局部意见描述成全源码/运行验证。
