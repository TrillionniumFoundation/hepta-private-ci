# 概率约束跳跃 NDU：既有证明的精确对接与定量补充

**状态：独立纸面推导与来源审计，SOURCE_ONLY，待根和独立同行审阅。** 未执行数学求值器、ODE、矩阵指数、项目函数、模型、H 或本地程序；没有新的 actual。Git 操作仅为读取与不可变 blob 保全。本文不声称理论新颖，不把已有结论重新登记为首次发现。

本文固定一个有限状态、有限动作、有限强度研究模型。名义联合跳率、费用、风险偏好、终端值与信息状态是外部合同；理论不能证明真实 encoder 已识别这些对象，不能把强度对手当作改变了 nominal sampler，也不推出共享神经参数的全局最优或泛化。

## 1. 已经存在的结论与本轮增量

以下原件均完整读取，全部 Git 原返回与 UTF-8 正文另存 SOURCE_READS.original.json。SHA256 是对完整读回原文计算的字节身份，不是数学资格替代。

| 既有原件 | 精确 Git blob | 本轮确认的覆盖 |
|---|---|---|
| 有限状态跳跃 NDU V2，17,769 B | 65a620f41e1293588ff1b2a6e1c372eed4c3c5c3 | signed 联合矩算子、隐式 logcosh 时钟、不变盒、保序/收缩、显式全时域一阶误差、每步数值误差尺度 |
| 有限 CTMC 连续极限，14,794 B | c40a6333ad7fb1a92dd5502c5edc94ce2c4a87f0 | 同一 signed/logcosh profile 的 Euler 行、完整策略误差和时间收敛 |
| 置信与可测反馈补充，4,069 B | 54bc26fb280deeb1459e220f9e2003b3696ca102 | 固定置信度不等于网格序列依概率收敛；可测反馈比较 |
| 稀有转移矩标定，8,361 B | d31c8b4544f71b3973540c9d5c1ea8b553de49f2 | 在原 signed 合法盒及条件 IID 下，利用 O(h) 离开概率改进两个矩的统计半径；明确 exp(hQ) 尚需另审 |
| CP51 概率约束统一混合极限，9,687 B | f17583dc15b4caa31417b4c6e1a70fad7dc7cb08 | 原概率 G+、精确有限 h 散度式、共同扩散/跳跃风险预算、唯一 τ 方程、零强度/β0、纯跳跃 O(h²) 一步误差 |
| CP51 有限 fuel QVI，13,639 B | aeec4405865f9f6c4e1cdd4bb5e2dddf35b3b33b | 当前 γ_h(G+−hc) 合同、全空间比较、有限 fuel 障碍存在唯一性与完整网格一致收敛；明确没有自由边界整体 O(h) 阶数 |
| CP52 稳健 CTMC verification，29,419 B | e97162c66240d1eaed6a4e4404356b9ea0a66b05 | 有界扭曲强度、真实过程构造、AC Dynkin、可测反馈与矩形顺序对手的策略取得，含零最优强度 |

CP51 两正文的完整 SHA256 分别是
1b5c251fcf124b61d08bc3443c1c7ad513c34c05971b9e7f3ae7e8ecd46c7d71、
91139ea62134e40a4db6ce288d78b55143e646a7fb16500187763e1efe0d51b2，
确与 CP52 原指针对应；没有把 SHA256 前缀猜成 Git SHA。

因此，概率约束的跳跃生成元、τ/KKT、当前折扣合同、有限 fuel 网格收敛和连续时间策略解释已经存在。本文保留其归属，新增或补明下列定量接口：

1. 用整个可行球的径向缩放获得更弱的步长前提和更紧的纯跳跃误差，不依赖最优 τ 的下界。
2. 给出两个第一、第二矩率完全相同、但 G+ 生成元严格不同的具体例子，指出旧两矩统计资格不能越出其原 signed 域。
3. 自包含证明有限 law 的 TV 稳定性，把 Euler 行接到真实 exp(hQ) 行，并在无 Stop/reset 的固定有限状态问题中给出显式全时域 O(h) 及完整策略误差。
4. 把这些证明转成下一次有限检查应保存的对象和门；没有执行该检查。

## 2. 固定概率算子和精确有限跳跃问题

对 h>0、β≥0、有限名义概率 p，定义

\[
G^+_{h,p,\beta}(v)=
\min_{\substack{q_i\ge0,\ \sum_iq_i=1,\ q\ll p,\ \tau\ge0\\
\sum_{p_i>0}(q_i-p_i)^2/p_i+h\tau^2\le h\beta^2}}
\left\{\sum_iq_iv_i+h(\beta-\tau)\right\}. \tag{1}
\]

零名义概率要求零候选概率，先删去零坐标再除法。可行域非空紧，最小值取得；τ≤β，所以罚项非负。名义 q=p、τ=β 可行。因候选系数 q 是概率，G+ 全空间保序、现金平移且 sup 范数 1-Lipschitz，并且

\[
\min_i v_i\le G^+(v)\le\sum_i p_iv_i\le\max_i v_i. \tag{2}
\]

β=0 时 q=p、τ=0，算子精确等于名义均值。这里没有 β·span(v)≤1 的额外值盒门。

固定基准状态值 v0，正跳率 λ_j>0、Λ=Σλ_j、差值 Δ_j=v_j−v0。允许没有正跳率。对 hΛ<1，Euler 行为

\[
p_0=1-h\Lambda,\qquad p_j=h\lambda_j. \tag{3}
\]

在正跳率坐标写 q_j=hλ_j r_j，r_j≥0。归一化强制

\[
q_0=1-h\sum_j\lambda_jr_j.
\]

令 w_j=r_j−1。逐项展开 Pearson 散度得到精确式

\[
\frac{d_p(q)}h=
\sum_j\lambda_jw_j^2+
\frac h{1-h\Lambda}\left(\sum_j\lambda_jw_j\right)^2. \tag{4}
\]

因此，只要保留 q0≥0，

\[
H_h(\Delta):=\frac{G^+_{h,p,\beta}(v)-v_0}{h}
=\min\left\{\sum_j\lambda_jr_j\Delta_j+\beta-\tau:
\begin{array}{l}
r\ge0,\ \tau\ge0,\\
\sum\lambda(r-1)^2+
\frac h{1-h\Lambda}[\sum\lambda(r-1)]^2+\tau^2\le\beta^2,\\
h\sum\lambda r\le1
\end{array}\right\}. \tag{5}
\]

这只是已归档 CP51 精确混合散度式在单主体、无扩散时的特化。

记 Q*=Λ+β√Λ。任一满足式(5)球约束的点均有
Σλr≤Λ+√Λ(Σλw²)^{1/2}≤Q*。因此

\[
hQ^*\le\tfrac12 \tag{6}
\]

同时保证 hΛ<1（Λ>0 时）和 q0≥1/2，最后一个约束自动成立。没有正跳率时 q0=1，H_h=0；不对 Λ=0 作除法。若仅 hΛ<1 而未验证 q0 门，则不能从(5)删去它。

## 3. 极限问题、支持集合和径向误差

定义既有的约束强度生成元

\[
H_0(\Delta)=
\min_{\substack{r\ge0,\tau\ge0\\
\sum_j\lambda_j(r_j-1)^2+\tau^2\le\beta^2}}
\left\{\sum_j\lambda_jr_j\Delta_j+\beta-\tau\right\}. \tag{7}
\]

有效强度是 μ_j=λ_jr_j，零 λ 强制零 μ。这里 μ 只定义风险评价中的对手；实际生成数据仍按名义 λ 的合同采样。

### 3.1 已有 KKT 的独立复核与闭式

β=0 时唯一 r=1、τ=0，所以 H0=ΣλΔ。β>0 时，固定 r 最优取最大允许 τ。最优点不会在 τ=0 的球面：向名义 r=1 作小幅凸组合，线性项变动 O(ε)，新出现的 −τ 改善为 O(√ε)。因此 τ>0。等价目标

\[
\sum\lambda r\Delta+\beta-
\sqrt{\beta^2-\sum\lambda(r-1)^2}
\]

在有效球内严格凸；可行域凸。其 KKT 条件为

\[
r_j=(1-\tau\Delta_j)_+,\qquad
\Psi(\tau):=\tau^2+\sum_j\lambda_j\min(\tau\Delta_j,1)^2=\beta^2. \tag{8}
\]

对 Δ_j<0，min(τΔ_j,1)=τΔ_j；对 Δ_j>0，该项增加到阈值后保持常数。τ² 使 Ψ 在 [0,∞) 严格递增，Ψ(0)=0、Ψ→∞，故唯一根存在。支持切换、重复差值、负差值均不破坏此结论；没有把 min 平方误写成只截正部的平方。

令 S={j:τΔ_j<1}，I 为其补集。等号属于零强度一侧。则

\[
\tau^2=\frac{\beta^2-\sum_{I}\lambda_j}
{1+\sum_{S}\lambda_j\Delta_j^2}, \quad
H_0=\sum_{S}\lambda_j\Delta_j+\beta-
\sqrt{\left(\beta^2-\sum_I\lambda_j\right)
\left(1+\sum_S\lambda_j\Delta_j^2\right)}. \tag{9}
\]

分子严格为正，因为 τ>0。允许 S 为空：此时 τ=√(β²−Λ)>0，并须逐个核 τΔ_j≥1。候选集合只有在其全部严格活动/非活动 KKT 关系通过后才可采用，不能凭分子为正就选用。零率直接省略；空跳集合给 τ=β、H0=0。

这恢复 CP51/CP52 已有公式，并把每个支持分支的值写成便于保存验证的一个根式；不声称是新发现。

### 3.2 新的径向缩放比较

在(6)下令 t=√(1−hΛ)。任一极限可行点 (w,τ) 映成
\[
w'=tw,\quad r'=1+tw,\quad\tau'=t\tau.
\]
因为 0<t≤1 且 w≥−1，所以 r'≥0。式(5)左侧等于
\[
t^2\left(\sum\lambda w^2+\tau^2\right)
+h\left(\sum\lambda w\right)^2
\le(1-h\Lambda)\beta^2+h\Lambda\sum\lambda w^2
\le\beta^2. \tag{10}
\]
由(6)，其基准质量也合法。因此整个极限可行集可径向送入有限 h 可行集，虽两者支持一般不同。

有限 h 可行集包含于极限可行集，先得 Hh≥H0。把极限最优点径向送入，则目标差为
\[
(1-t)\left(\tau-\sum_j\lambda_jw_j\Delta_j\right).
\]
名义点 (w,τ)=(0,β) 可行，故最优点的括号至少为 β、特别地非负；Cauchy–Schwarz 再给

\[
0\le H_h-H_0
\le (1-\sqrt{1-h\Lambda})\,\beta
\sqrt{1+\sum_j\lambda_j\Delta_j^2}
=\frac{h\Lambda\beta\sqrt{1+\sum\lambda\Delta^2}}
{1+\sqrt{1-h\Lambda}}. \tag{11}
\]

β=0 或 Λ=0 时两者精确相等。相较 CP51 的 2hLB√(1+LR²)，这里无需 4hL(1+LR²)≤1，不需把最优点原样放入有限球，也不需一个小 τ 分母。仍是同一概率约束问题；未改变原算子或忽略基准概率。

若所有最优强度正，式(9)退化为 signed 生成元
\[
\sum\lambda\Delta-\beta(\sqrt{1+\sum\lambda\Delta^2}-1).
\]
越过支持阈值时须用(7)–(9)，不能仅以第一二矩继续使用这个 signed 公式。


## 4. 第一、第二矩率相同不够：完整反例

取 β=2、基准值0，比较两个正跳率集合：

\[
A:\ (\lambda,\Delta)=(1,1),\qquad
B:\ (\lambda_1,\Delta_1)=(1/6,2),\
   (\lambda_2,\Delta_2)=(4/3,1/2). \tag{12}
\]

两者都满足
\[
\sum\lambda\Delta=1,\qquad \sum\lambda\Delta^2=1.
\]
对任意共同合法 Euler 步长 h，它们甚至具有完全相同的有限步名义均值 h 和方差 h−h²。所以 signed 一步公式均为
\[
G^0/h=3-2\sqrt{2-h},
\]
signed 极限均为 3−2√2。

约束问题却不同。A 的唯一 jump 被截为零，τ_A=√3，故
\[
H_A=2-\sqrt3.
\]
B 的第一项非活动、第二项活动。候选
\[
\tau_B^2=\frac{4-1/6}{1+(4/3)(1/2)^2}=\frac{23}{8},
\qquad \tau_B=\frac{\sqrt{46}}4
\]
满足 2τ_B≥1、τ_B/2<1：分别由 46>4 和 46<64 精确核定。因此
\[
H_B=\frac{8-\sqrt{46}}3. \tag{13}
\]
并且 H_B>H_A。其差为 (2+3√3−√46)/3>0，因为
(2+3√3)²=31+12√3>46，最后一步由 √3>5/4 得到。全为纸面代数，没有数值根求解。

由(11)的局部收敛，这两个名义 law 在足够小 h 的 G+ 值也不相同，差为 h(H_B−H_A)+O(h²)。因此仅保存均值/方差、仅用两矩校准到完全相同，都不能在该全支持范围确定约束 G+。这是关于信息不足的反例，不是对旧 signed 合法域结果的否定。

旧稀有转移矩标定明确要求 βM≤1 和 signed 备份；它的两个矩误差事件不能直接迁移为全范围 G+ 的误差事件。下一步若用概率约束 G+，应保留完整联合转移 law/强度，或另给直接控制 G+ 的充分统计量及统一误差证明，不能沿用两个矩就宣布全 law 已资格化。

## 5. 有限 law 的 TV 界：包括零概率

此节给后续真实 CTMC 桥所需的自包含证明。固定一个有限值表 v∈[L,U]^m，D=U−L，名义 law p 与 p' 可有不同零集合。TV(p,p')=(1/2)Σ|p_i−p'_i|。

### 5.1 单调包络恒等式

去掉 q≥0 但保持总质量1、同一 Pearson 球的 signed 问题有精确值
\[
G^0_{h,p,\beta}(w)=m_p(w)-
\beta h\left(\sqrt{1+\operatorname{Var}_p(w)/h}-1\right). \tag{14}
\]
对应 signed 最优
\[
q_i^0=p_i\left(1-\frac{\beta(w_i-m_p(w))}
{\sqrt{1+\operatorname{Var}_p(w)/h}}\right),\quad
\tau^0=\frac{\beta}{\sqrt{1+\operatorname{Var}_p(w)/h}}.
\]
β=0 仍成立；零 p 给 q_i^0=0。

有精确恒等式
\[
G^+_{h,p,\beta}(v)=
\max_{L\le w_i\le v_i}G^0_{h,p,\beta}(w). \tag{15}
\]
L 可以是共同值盒下界，不必等于 min(v)。

证明：对任意 w≤v，任一概率候选 q 的目标在 v 处不少于在 w 处，后者不少于 signed 最小值，因此 G+(v)≥G0(w)。另一方面，右侧连续函数在紧盒取得最大 w*。G0 关于 w 为光滑凹函数，且其导数就是 q0。正 p_i 且 w_i*=L<v_i 时，因 m_p(w*)≥L，导数 q_i^0≥p_i>0，与下端最优必要条件矛盾。若 L<w_i*<v_i，则 q_i^0=0；若 w_i*=v_i>L，则 q_i^0≥0；若 L=v_i=w_i*，同样因其为最小值而 q_i^0≥p_i。零 p 坐标无影响。因此 q0≥0 且 q_i^0(v_i−w_i*)=0。该 signed 最优点在(1)中可行，其 v 目标恰等于 G0(w*)，得到反向不等式。没有执行 clip-renorm，也没有声称任意截断候选都是最优。

### 5.2 law-Lipschitz 界

对固定 w∈[L,U]^m，沿 p_t=(1−t)p+tp'，
\[
|\partial_t m_{p_t}(w)|\le D\,TV(p,p'),
\]
而
\[
\partial_t\operatorname{Var}_{p_t}(w)
=\sum_i(p'_i-p_i)(w_i-m_{p_t}(w))^2.
\]
括号函数在 [0,D²]，所以导数绝对值至多 D² TV(p,p')。风险项对非负方差的导数为 β/[2√(1+Var/h)]≤β/2。积分并在同一盒上取 max，(15)给
\[
|G^+_{h,p,\beta}(v)-G^+_{h,p',\beta}(v)|
\le K_D\,TV(p,p'),\qquad K_D=D+\frac{\beta D^2}{2}. \tag{16}
\]
零概率边界没有小分母；不要求 p、p' 的支持相同。界不依赖 h，但共享同一 β、同一值表和同一风险 profile。更换 β、费用或目标须另计误差。

## 6. 从 Euler 行接到真实有限 CTMC 行

设 Q 是有限 CTMC 生成矩阵，非对角元非负、行和0，最大离开率不超过 Λbar。对 0≤hΛbar≤1，Euler 核 I+hQ 合法。Λbar=0 时 Q=0、两核都为 I。否则置 P=I+Q/Λbar，a=hΛbar；P 为随机矩阵，uniformization 恒等式为
\[
e^{hQ}=e^{-a}\sum_{k=0}^{\infty}\frac{a^k}{k!}P^k,\qquad
I+hQ=(1-a)I+aP.
\]
各行概率差的 TV 不超过系数差的正质量：
\[
\sup_i TV(e^{hQ}(i,\cdot),(I+hQ)(i,\cdot))
\le a(1-e^{-a})\le a^2=h^2\bar\Lambda^2. \tag{17}
\]
具体地，I 的系数差 e^{-a}−1+a≥0，P 的系数差 −a(1−e^{-a})≤0，其余系数非负，总正质量恰为 a(1−e^{-a})。这同时证明二阶常数，不把矩阵指数当作程序已计算。

结合(16)，对值表 span≤D、β≤B，
\[
|G^+_{h,e^{hQ}(i,\cdot),\beta}(v)
-G^+_{h,(I+hQ)(i,\cdot),\beta}(v)|
\le (D+BD^2/2)\bar\Lambda^2h^2. \tag{18}
\]

因此真实 CTMC 行与 Euler 行有同一个约束生成元；Euler 的精确方差公式并未被冒用到 exp(hQ)。
该步确实补上旧 rare-transition 文稿明确留出的 exp(hQ) 时间一致性接口。

控制情形必须声明 exp 的整个矩阵。最直接合同是有限控制集合，每个 a 有固定有限生成矩阵 Q^a，步内持有所选 a。状态特定的 A_i 也可使用预先声明的有界 Q^{i,a} 扩展，且第 i 行必须是该动作的真实名义行；只有一行 λ 而未说明步内其他状态的控制，不能凭空定义 exp(hQ)。不同合法扩展可能改变有限 h 问题，(18)仅说明它们在同一统一率帽下具有相同首阶极限。

一个连续时间 Markov 反馈可在跳后按新状态换动作；它与“网格内一直持有初选动作”不是相同有限 h 策略。下节用统一局部误差证明两种有限近似接到同一极限，绝不把它们在有限 h 逐字等同。

### 6.1 完整率误差的可实施界

固定 β 和差值表，比较两组 λ、λ'，补零对齐全部目的状态。Euler 概率的 TV 精确为
\[
\frac h2\left(|\Lambda-\Lambda'|+\sum_j|\lambda_j-\lambda'_j|\right).
\]
先用(16)，除以 h，再由(11)取极限，得到
\[
|H_0^\lambda(\Delta)-H_0^{\lambda'}(\Delta)|
\le \frac{K_D}{2}
\left(|\Lambda-\Lambda'|+\sum_j|\lambda_j-\lambda'_j|\right)
\le K_D\sum_j|\lambda_j-\lambda'_j|. \tag{19}
\]
此处 D 是实际全部值（含基准值）的 span。相比“两矩相同”，完整联合率的统一误差有一个直接传到生成元的严格接口。若其还来自有限样本，覆盖概率、依赖、失效和步长序列须另证；本文未提供新的统计 actual。


## 7. 当前折扣合同下的有限状态 O(h) 收敛

本节限定**只有 flow 和固定终端值**的有限时间问题，不把下述阶数推广到自由 Stop/reset 边界。那些边界的无阶一致收敛已经由 CP51 单独证明。

状态 i=1,…,d，动作 A_i 非空有限。每个合法动作固定名义跳率、β_i^a∈[0,B] 和运行费 c_i^a，|c_i^a|≤C；ρ≥0 为共同贴现率。实际定义 exp 的全部生成矩阵均有离开率≤Λbar。参数不随 h 重新拟合。终端 g∈R^d，时间 T<∞。共享一个 actor 参数而不能逐状态独立选动作时，以下最优算子是更大矩形策略类的上界，不能称为该共享参数类已实现的最优。

定义 γ_h=(1+ρh)^−1，以及 Euler 或精确 CTMC 两个明确版本
\[
(T_hv)_i=\max_{a\in A_i}
\gamma_h\left(G^+_{h,p^a_h(i,\cdot),\beta_i^a}(v)-hc_i^a\right). \tag{20}
\]
运行费位于 G+ 外且在 γ 内；不另加原 logcosh 隐式项。此式就是 CP51 的 ℓ=−c 合同，而不是前述 signed/logcosh 两篇文稿的时钟。

极限向量场为
\[
H_i(v)=\max_a\{H_{0,i,a}(\{v_j-v_i\})-c_i^a-\rho v_i\},
\qquad u'(s)=H(u(s)),\quad u(0)=g. \tag{21}
\]
s 为剩余可用时间，非向前日历时间。

### 7.1 存在、比较与稳定性

记 Qbar=Λbar+B√Λbar。每个内层候选 μ 满足 Σμ≤Qbar，且可行集不依赖 v。故
\[
|H_{0,i,a}(\Delta)-H_{0,i,a}(\widetilde\Delta)|
\le Qbar\|\Delta-\widetilde\Delta\|_\infty .
\]
有限 max 后，H 在整个 R^d 上 Lipschitz，常数
\[
L_H=2Qbar+\rho. \tag{22}
\]
全局 Lipschitz 积分方程可在短区间以收缩迭代构造，再逐段延伸；线性增长界排除有限时爆炸，得到唯一全时域解。

若 v_i−w_i=δ=max_j(v_j−w_j)≥0，则每个差值
(v_j−v_i)−(w_j−w_i)≤0。μ≥0 给 H_i(v)−H_i(w)≤−ρδ。对解的正最大差应用上 Dini 导数并交换两解，得保序与
\[
\|\Phi_s(v)-\Phi_s(w)\|_\infty\le e^{-\rho s}\|v-w\|_\infty. \tag{23}
\]
ρ=0 是非扩张，没有虚构严格收缩。

G+ 的(2)还给 T_h 全空间保序且 γ_h-Lipschitz。取
\[
M=\|g\|_\infty+TC,\quad D=2M.
\]
ODE 解和全部 t_n=nh≤T 的精确离散值均在 [−M,M]^d。离散部分由
\(\|T_hv\|_\infty\le\gamma_h(\|v\|_\infty+hC)\)
归纳。ODE 的移动上界 \(\|g\|+sC\) 在上面有 Δ≤0、H0≤0，在下面有 Δ≥0、H0≥0，所以向量场分别不超过 C、不小于 −C。这个不变范围不需要 βD≤1。

### 7.2 完全显式的常数

选择预声明 h0>0，使 h0 Qbar≤1/2；Qbar=0 时此条件为空。令
\[
\begin{aligned}
C_H&=Qbar\,D+C+\rho M,\\
K_J&=\frac{B\bar\Lambda\sqrt{1+\bar\Lambda D^2}}
 {1+\sqrt{1-h_0\bar\Lambda}},\\
K_P&=(D+BD^2/2)\bar\Lambda^2,\\
K_{\rm step}&=K_J+\chi K_P+\rho C_H,\\
K_{\rm time}&=K_{\rm step}+\tfrac12 L_H C_H ,
\end{aligned} \tag{24}
\]
其中 Euler 版本 χ=0，exp(hQ) 版本 χ=1。Λbar=0 时 K_J=K_P=0，分母为2。所有常数与 N 无关，只用固定模型、T 和声明的 h0；没有执行数值优化或选择有利结果。

在 |v|≤M 时，|H_i^a(v)|≤C_H。式(11)给 H_h−H0≤hK_J，式(18)额外给 χhK_P。又
\[
\frac{T_h^a(v)-v_i}{h}
=\gamma_h\left[\frac{G^+_h(v)-v_i}{h}-c_i^a-\rho v_i\right].
\]
所以
\[
\|T_hv-v-hH(v)\|_\infty\le K_{\rm step}h^2. \tag{25}
\]
有限最大值不要求离散与连续的活动动作相同。

沿实际 ODE 轨迹，速度≤C_H；由积分形式与(22)，
\[
\|u(s+h)-u(s)-hH(u(s))\|_\infty
\le\tfrac12 L_H C_Hh^2.
\]
这里 s+h≤T，轨迹始终在上述盒内；不假设任意盒边界初值延伸一步后仍留在同一固定盒。与(25)合并得到所需局部误差。

### 7.3 全时域误差及数值误差

取 h=T/N≤h0，V_0=g、V_{n+1}=T_hV_n。由非扩张递推，
\[
\|V_N-u(T)\|_\infty
\le K_{\rm time}h^2\sum_{k=0}^{N-1}\gamma_h^k
\le K_{\rm time}Th. \tag{26}
\]
ρ>0 时更精确为
\[
K_{\rm time}\frac{h(1+\rho h)}{\rho}(1-\gamma_h^N);
\]
ρ=0 时直接使用 N 项，不能除以ρ。T=0 是零步原终端值。

若真实实现逐步满足
\[
\|\widetilde V_{n+1}-T_h(\widetilde V_n)\|_\infty\le\eta_n,
\]
则由于(20)在全空间非扩张，
\[
\|\widetilde V_N-u(T)\|_\infty
\le\gamma_h^N\|\widetilde V_0-g\|_\infty+
K_{\rm time}h^2\sum_{k=0}^{N-1}\gamma_h^k+
\sum_{n=0}^{N-1}\gamma_h^{N-1-n}\eta_n. \tag{27}
\]
不必偷偷裁剪数学值；若实际核只有一个受限数值域，必须另外保证每次输入在该域或拒绝。

统一 η_h 的附加最坏误差≤Tη_h/h。η_h=o(h) 是由本界推出一致收敛的充分缩放；η_h=O(h²) 保留一阶。它须包含完整 law、根包围、值算术、动作优化和实现误差。固定 Q96 只资格化其已给定的有限算例；若没有证明完整 η_h 的缩放，不能从固定字长或一个 LOCAL_WIDTH_MET 标签推出任意 h→0。

若 T 不在网格上而取 floor(T/h)，还须加未走时间的 C_H h。不可把尾段省略当作零误差。

### 7.4 完整部署策略和初始 NDU

对每个网格时段、每个状态事先给出一个合法动作表 π，按**自己的递归 children**求 J^{h,π}。把 π 解释为该时间段中每次状态改变后仍按当前状态选择动作的连续 Markov 反馈，其 Carathéodory 自身值记 J^π。每个固定动作向量场有同一 L_H、C_H，逐段重复以上估计给
\[
\|J^{h,\pi}-J^\pi\|_\infty\le
E_h:=K_{\rm time}h^2\sum_{k=0}^{N-1}\gamma_h^k.
\]
故若某个初态的可靠完整离散策略误差为
\(0\le V_N(i)-J^{h,\pi}(i)\le\varepsilon_{\rm deploy}\)，则
\[
0\le u_i(T)-J^\pi_i(T)\le\varepsilon_{\rm deploy}+2E_h. \tag{28}
\]
仅有初态门时只作初态声明；不把选定动作的局部 gap 直接充作完整策略误差。

连续值的控制解释可按已全文核的 CP52 过程证明限制到无中途 Stop/reset 的终端问题：有界扭曲率、控制者先行动作、对手见动作后矩形响应，累计收益率为 −c+β−√(β²−N)。有界强度的 thinning 过程不爆炸；同一 AC Dynkin 上下夹逼给(21)的最优值。这是继承的顺序稳健语义，不是把风险对手变为真实 nominal 生成器，不是一个未知的任意神经策略。

若外层初始聚合另有**固定**的概率 law ν 和固定初始 G+ profile，则其 1-Lipschitz 性把(26)–(28)的统一逐状态值误差直接传到初始效用。若只知道一个状态的误差，不能推全部 ν 的初始结论；更换 ν、初始风险或时钟也必须另列对应误差。原固定请求 μ 不因这条推论变成训练后的可调权重。

### 7.5 全联合率误差如何传到整体值

若另一声明模型使用同样 β、ρ、动作集合和终端，而全域率与费用误差满足(19)右侧加 |c−c'|≤ε_model，在共同值盒内，则最大差比较给
\[
\|u(T)-u'(T)\|_\infty\le
\begin{cases}
\varepsilon_{\rm model}(1-e^{-\rho T})/\rho,&\rho>0,\\
T\varepsilon_{\rm model},&\rho=0.
\end{cases} \tag{29}
\]
这是确定的模型误差接口；若初值不同，另加 e^{−ρT} 初值差。真实率估计和 state sufficiency 仍未实际闭合。式(12)说明“两个矩相同”不能代替这里所要求的全联合率控制。


## 8. 不能合并的合同与明确反例边界

1. **基准质量门不是装饰。** λ=1、β=2、h=1/2、r=9/4、τ=0 时，(5)的球左侧为25/8≤4，但 q0=−1/8。这里(6)未满足。如果删除 q0≥0 而不核小步长充分条件，便接受了负概率。本文的径向界仅在声明条件下使用自动基准可行性。

2. **固定启动费不缩成运行费。** c 是单位时间费用，才在(20)乘 h。原每次 setup、commit、Reset 或启动的固定点费用保持点费用；若每个 h 都必须再付一次固定正费，其极限可能完全不同。不能为了得到(21)悄悄把这类费用改成 hc。

3. **有限 fuel 已有收敛，但没有借此取得 O(h) 自由边界阶数。** CP51 对固定 Stop、严格降 fuel 的即时 Reset、终点 reset 闭包和同新时间层 Reset 已给比较、AC 解及完整网格收敛；原文主动保留整体阶数未证。本文(26)限于没有中途 Stop/reset 的 ODE。不能把局部 O(h²) 直接穿过一般移动障碍，或者把首达强制边界当有限强度事件。终点禁止 Reset 时，左极限仍可能跳跃，原相容条件和包络规则不变。

4. **扩散与跳跃只有一个风险预算。** 已读 CP51 的共同极限为
\[
\min_{\substack{\eta\in\mathbb R^m,\ r\ge0,\ \tau\ge0\\
|\eta|^2+\sum\lambda(r-1)^2+\tau^2\le\beta^2}}
\{\eta\cdot z+\sum\lambda r\Delta+\beta-\tau\}. \tag{30}
\]
KKT 为 η=−τz、r=(1−τΔ)_+，且
\[
\tau^2(1+|z|^2)+\sum\lambda\min(\tau\Delta,1)^2=\beta^2.
\]
不能分别给扩散和跳跃一只完整 β 球，再把两个惩罚相加。Gaussian Euler 的指数小正性修正不能覆盖有 O(h) 概率、O(1) 幅度的 jump；式(12)恰显示其支持截断留下首阶影响。

5. **矩形策略不是共享网络可实现性。** 有限集合逐状态取 max、同一原始图的全策略上界、一个有限参数共享 actor 的最大值，是三个不同对象。控制表示不足、预算/历史遗漏、同一参数跨状态耦合、target-free 输入合法性均未被本有限状态证明解决。

6. **没有修改 nominal law。** μ 是内层风险评价的扭曲强度；采样器、encoder、物理 forward 的 λ 仍由外部模型规定。数学验证对手所用 CTMC 不代表一次真实模型轨迹已经服从 μ，更不代表已训练一个新的 nominal law。

## 9. 下一有限检查的明确计划（未实现、未运行）

当前缺口已不在“是否存在概率约束跳跃极限”这个命题，而在把某个真实 nominal 模型和费用合同接到可验证的一步核，以及完整支持保存/有限算术误差。已有 Q96 finite-probability producer/reader 可作为未来的算术来源；只有绑定其最终原字身份、覆盖新输入域并补足完整误差后才能复用，不能凭相同函数名沿用 actual。

下列是一个可以进一步冻结为源码的有限工作负载，不是已批准的正常请求，也不预填任何 PASS。

### 9.1 固定 8 个局部模型与 4 个步长

统一基准 v0=0，除空跳案例外按下面顺序列原 λ、Δ；固定
h∈{1/16,1/32,1/64,1/128}。零率项必须在原输入中保存，再由有效支持映射省略，不静默丢原记录。

| ID | λ | Δ | β | 必须保留的数学边界 |
|---|---|---|---|---|
| J00 | 空 | 空 | 0 | 空率、零风险 |
| J01 | 空 | 空 | 2 | 空率、正风险但值仍为0 |
| J02 | (1/2,1/2) | (−1,2) | 0 | 名义均值精确分支 |
| J03 | (1) | (1) | 2 | 全 jump 不活动，H=2−√3 |
| J04 | (1/6,4/3) | (2,1/2) | 2 | 同矩反例的混合支持 |
| J05 | (9/16) | (1) | 5/4 | 精确阈值 τ=1，零强度等号 |
| J06 | (1) | (−1) | 2 | 负差值不截零 |
| J07 | (4/3,0,1/6) | (1/2,−2,2) | 2 | J04 的置换与零率填充 |

这里 Λ≤3/2、β≤2，有 √(3/2)<5/4，因此 Q*<4，最大 h=1/16 满足 hQ*<1/4，足以核(6)。这只是精确有理/平方比较的计划，不是一次程序执行结果。

共 **32 个有限 h 的 G+ 求值记录、8 个极限生成元记录**。所有支持候选和拒绝理由必须保存，不能只留选中值。极限 τ 用独立的端点平方/阈值条件包围；有限 h 原子包括基准质量，不得把极限支持直接代替有限 h 支持。

每个记录至少保存完整原输入、有效零率映射、全部候选及固定平局规则、q/τ 原始包围、可行精确 qhat（若使用）、原目标上下界、径向候选及其球值、真实基准质量、(11)上下界和所有未通过项。β0/空率/阈值分别显式记录，不加 epsilon。

### 9.2 两个精确 CTMC 模型，不调用新的 exp 黑箱

固定
\[
Q^1=\begin{pmatrix}-1&1\\0&0\end{pmatrix},\qquad
Q^2=\begin{pmatrix}-1/2&1/2\\1/4&-1/4\end{pmatrix},
\]
共同 uniformization 率1、值表(0,1)、β=2，使用同四步长、两源状态：共 **16 个额外 G+ 求值记录**。

可用 m=16 的精确有理截断 Poisson 条件混合
\[
\widehat P_h=
\frac{\sum_{k=0}^{16}(h^k/k!)P^k}
{\sum_{k=0}^{16}h^k/k!}.
\]
它本身是精确随机矩阵。真实 Poisson 尾的上界可用
\[
\Pr(N\ge17)\le
\frac{h^{17}/17!}{1-h/18}
\]
（这里 e^{-h}≤1，之后各项比≤h/18）。条件截断 law 与完整 law 的 TV 不超过这个尾，因此用(16)对真实 exp(hQ) 的 G+ 作外包。独立 reader 用完整有理矩阵幂、系数和几何尾关系核验，不 import producer，不调用 exp、模型或 nominal sampler。无需将有理近似冒作精确矩阵指数。

两部分合计预定 **48 个有限概率 G+ 记录、8 个极限记录**。根求解/候选/区间算术的实际调用数必须由最终源码另行完整枚举，不能把“一个记录”假称“一个平方根调用”。这不是一个 ODE 求解器，不能从这些有限点另声称实测渐近阶数或全模型表现。

### 9.3 保存验收与负例

后继 reader 应独立检查：

- 完整输入、名义 law、β/h/费用及 source/normal/实际生命周期的全字身份；
- 全部支持候选，不只获胜候选；原矩可由 pairwise 差重算，根只用有理端点平方；
- (4)的 rank-one 项、q0 及归一化；两个正性来源不能相互替代；
- 径向映射完整 operands，(10)与(11)的所有量和方向；
- J03/J04 的相同第一二矩、不同支持和值区间；J05 等号不声称严格正 q；
- 16 个有理 uniformization law 的完整矩阵、截断权重、尾和 TV 修正；
- 未来如果扩到时间递推，必须保留 own-policy 的自己的 children，并将每步完整 η_h 代入(27)。

至少固定以下 8 种负例，保存完整被改输入/输出和拒绝：负 q；q0 被删；零名义率处正 q；β0 时非名义 q；将 J05 零强度误记为严格活动；J03 偷用 signed 负强度；J03/J04 因两矩相同而误合并 law；删去 uniformization 尾却宣称精确 exp。

这是下一阶段源合同草案。CPU、AS、单件/总字节、失败前缀、绝对 work/close、完整 source-before/after 与 actual 准入仍须在真正实现后静审并冻结。本文没有生成一个未核资源上界的可派发 normal，也没有运行上述任何一项。

## 10. 可发布的结论边界

已核旧文献足以回答“概率约束 G+ 是否有有限强度跳跃生成元，以及有限状态有限 fuel 能否收敛”：在其明示合同下，已有完整证明。本文不重新认领这些结果。

本轮实质补充是(11)的径向误差及更弱门、(12)–(13)的两矩不足反例、(15)–(19)的零概率友好 law/真实 CTMC 桥，以及无 Stop/reset 情形(24)–(29)的明确全时域、部署和模型误差公式。新的真实 blocker 是 nominal 联合 law/状态充分性与完整有限算术实现接口；这些不能由有限 fixture、既有 sampler 或上述理论自动宣称通过。

所有 parent 原字、既有不利结果和未执行状态均保留。本文 actual=null；source-only 证明待独立审阅；没有修改任何旧科学源、运行目标、固定启动费、Git ref 或历史 PASS/HOLD。

## 原件访问索引

- [65a620f41e1293588ff1b2a6e1c372eed4c3c5c3](https://api.github.com/repos/TrillionniumFoundation/hepta-private-ci/git/blobs/65a620f41e1293588ff1b2a6e1c372eed4c3c5c3)：17769 B；SHA256 c7e4a7ba7e073af1f0f460e1cf3eafcf9d24cbb051e4a8e89928181193c0416e。完整原文及原 Git 返回已保全，未据 hash 代替全文审阅。
- [c40a6333ad7fb1a92dd5502c5edc94ce2c4a87f0](https://api.github.com/repos/TrillionniumFoundation/hepta-private-ci/git/blobs/c40a6333ad7fb1a92dd5502c5edc94ce2c4a87f0)：14794 B；SHA256 e62b0308818763c4d1fb1c224b2e237f911370c4c639362b0fd0d3990d9ca4d5。完整原文及原 Git 返回已保全，未据 hash 代替全文审阅。
- [54bc26fb280deeb1459e220f9e2003b3696ca102](https://api.github.com/repos/TrillionniumFoundation/hepta-private-ci/git/blobs/54bc26fb280deeb1459e220f9e2003b3696ca102)：4069 B；SHA256 0ee3ace5e5e8d9f8f88387e18caac71124b5bb2076f0220cbb073d28d6a10bfb。完整原文及原 Git 返回已保全，未据 hash 代替全文审阅。
- [d31c8b4544f71b3973540c9d5c1ea8b553de49f2](https://api.github.com/repos/TrillionniumFoundation/hepta-private-ci/git/blobs/d31c8b4544f71b3973540c9d5c1ea8b553de49f2)：8361 B；SHA256 d8708a3b2d79aa09160e163370ef8d23d2d0cf9cb4bb35fcd0f6e55f160ae7a1。完整原文及原 Git 返回已保全，未据 hash 代替全文审阅。
- [e97162c66240d1eaed6a4e4404356b9ea0a66b05](https://api.github.com/repos/TrillionniumFoundation/hepta-private-ci/git/blobs/e97162c66240d1eaed6a4e4404356b9ea0a66b05)：29419 B；SHA256 f91697a4a720263497af6212aed225d31f3437850ba92bb37e492b881c008ee1。完整原文及原 Git 返回已保全，未据 hash 代替全文审阅。
- [f17583dc15b4caa31417b4c6e1a70fad7dc7cb08](https://api.github.com/repos/TrillionniumFoundation/hepta-private-ci/git/blobs/f17583dc15b4caa31417b4c6e1a70fad7dc7cb08)：9687 B；SHA256 1b5c251fcf124b61d08bc3443c1c7ad513c34c05971b9e7f3ae7e8ecd46c7d71。完整原文及原 Git 返回已保全，未据 hash 代替全文审阅。
- [aeec4405865f9f6c4e1cdd4bb5e2dddf35b3b33b](https://api.github.com/repos/TrillionniumFoundation/hepta-private-ci/git/blobs/aeec4405865f9f6c4e1cdd4bb5e2dddf35b3b33b)：13639 B；SHA256 91139ea62134e40a4db6ce288d78b55143e646a7fb16500187763e1efe0d51b2。完整原文及原 Git 返回已保全，未据 hash 代替全文审阅。
- [b1a266e95e9fe0e24ed265e45c974185b22d80dd](https://api.github.com/repos/TrillionniumFoundation/hepta-private-ci/git/blobs/b1a266e95e9fe0e24ed265e45c974185b22d80dd)：1419 B；SHA256 81d575f460d3b59b54108eb9c88b5f1cb36752df61cf05535fe6fb84c8333edd。完整原文及原 Git 返回已保全，未据 hash 代替全文审阅。
