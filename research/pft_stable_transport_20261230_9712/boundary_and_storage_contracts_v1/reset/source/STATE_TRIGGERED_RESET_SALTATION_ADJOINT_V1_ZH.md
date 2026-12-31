# HeptaCell 状态触发 Reset：事件时间变分、伴随与随机边界合同 V1

状态：纯推导与原始来源的限定阅读；0 模型、数组、solver、随机模拟、资格、Core 或云执行。本文不修改原 RKHS 稿、任何冻结实验、旧 UNKNOWN 请求或 Git ref。

## 0. 本次填补的精确接口缺口

已全文阅读原 RKHS 稿，blob 6fe4a9e74410c51c59195ed4615bb997b69b30dc；主线程给出的发布提交为 d6c4531657916daa6ba48b634e247041fe3d911f。原稿 §6 正确给出固定时刻、固定 reset 的

p^- = R_qᵀp^+ − ℓ_q，

并明确未覆盖状态触发事件的完整横截条件。本稿只补这一层，不把已知混合动力学变成未知模型权重识别。

采用与原稿相同的最大化 Hamiltonian：

H(t,q,p,u)=pᵀf(t,q,u)−L(t,q,u)，    p(T)=−∇Ψ(q(T))。

下文先直接推导连续变分和事件边界，再与原始研究文献限定核对。特别保留 R_t、ℓ_t、guard 时间导数和两侧 running cost；没有以引用代替符号证明。

## 1. 冻结的问题与局部有效性条件

考虑两个已知模式，事件前 q^-∈R^{n_-}、事件后 q^+∈R^{n_+}，允许维数不同。在固定终点时间 T 内，名义轨迹仅有一次事件 τ∈(t0,T)：

dot q=f^-(t,q,u^-)，t<τ；
dot q=f^+(t,q,u^+)，t>τ；
g(τ,q(τ^-))=0；
q(τ^+)=R(τ,q(τ^-))。

费用为

J=∫_{t0}^{τ}L^-(t,q,u^-)dt
  +ℓ(τ,q(τ^-))
  +∫_{τ}^{T}L^+(t,q,u^+)dt
  +Ψ(q(T))。                                             (1)

guard g:R×R^{n_-}→R、reset R:R×R^{n_-}→R^{n_+} 和 junction cost ℓ 是预先固定的 C¹ 函数。两侧动力学、running cost 对所需变量 C¹，局部解及其一阶变分存在。名义控制在事件两侧有确定的一侧值；用于经典灵敏度推导的控制/参数扰动须足以保证局部 C¹ 流和事件导数。任意 L² 控制并不自动给事件处的一侧值或 C¹ event-time map。 两个模式的控制应有各自的局部延拓；若另有一个独立固定时钟的控制不连续恰与 guard 事件重合，则需要包含该额外事件的合同，不能仍称为本节的单一光滑事件。

以下所有局部量均在事件名义点和对应一侧控制处求值：

n=∇_q g(τ,q^-)，
γ=g_t+nᵀf^-，
A=R_q(τ,q^-)，    r_t=R_t(τ,q^-)，
l_q=∇_qℓ(τ,q^-)，    l_t=ℓ_t(τ,q^-)。

核心横截假设为

γ≠0。                                                     (2)

不能把它缩成 nᵀf^-≠0：移动 guard 的 g_t 也是同阶项。γ 可以为负，不要求任意固定的 guard 朝向。条件 (2) 同时保证时空 guard 梯度 (g_t,n) 非零。

还须要求：

- 本次事件是孤立的；扰动邻域内保留同一模式顺序、同一 guard 分支和一次事件，且事件仍在 (t0,T)。
- 不出现竞争 guard、同时事件、grazing、滑模、reset 后立刻重触发或 Zeno 聚集。
- 对有限多次事件，只能在每个事件都满足这些条件且序列稳定时逐次组合；一次局部证明不是无限事件的保证。
- g、R、ℓ 本次不依赖待优化的离散 reset 选择或控制参数。若增加这种依赖，必须显式增加对应变分项。

孤立的横截根与局部流光滑给出隐函数定理所需的可微事件分支；“它仍是系统选中的首次事件”还依赖上述模式/guard 稳定性，不能仅凭一个非零分母替代。

## 2. 事件时刻与状态变分：真正的 Saltation

令 ε 为扰动参数，事件时刻 τ_ε=τ+εδτ+o(ε)。记 z^-、z^+ 为名义时间 τ 上、事件前和事件后光滑延拓分支的垂直变分。它们不是把两个在不同时间跳跃的实际轨迹在 τ 处直接相减：那样可能得到 O(1) 的跳跃差，根本没有所需导数。

实际事件点的变分为

δy^- = z^-+f^-δτ，
δy^+ = z^++f^+δτ。                                      (3)

guard 微分给

nᵀδy^-+g_tδτ=0，
即
δτ=−nᵀz^-/γ。                                           (4)

reset 微分给

δy^+=Aδy^-+r_tδτ。

代入 (3)–(4)，定义

v=f^+−Af^-−r_t，

得到

z^+=Sz^-，
S=A+v nᵀ/γ。                                            (5)

S∈R^{n_+×n_-} 是共同参考时间下的 saltation 矩阵。它可以矩形、奇异，无须可逆。成本的反传使用 Sᵀ，不需要假设 reset 可以逆转。

推导中的三部分有不同来源：A 是瞬时状态映射；−Af^-−r_t 扣除事件点随事件时间移动引起的 reset 变化；f^+ 修正事件后在共同参考时刻比较时多走/少走的时间。

在连续段，若改变控制，z 满足通常的 dot z=f_q z+f_uδu；若控制固定，仅有齐次项。事件局部式 (5) 接在对应的连续变分之间。它是给定模式分支的线性化，不保证该分支最优。

若把 g 换成 h(t,q)g，且事件处 h≠0，则 n、g_t、γ 同乘 h，S 不变。guard 的任意非零尺度不应改变实现出来的灵敏度。

## 3. 加入 running / junction cost 后的完整伴随跳跃

连续区间采用

dot p=−f_qᵀp+L_q，    p(T)=−∇Ψ(q(T))。                  (6)

这里对 f_q、L_q 的控制变量固定。若只研究已固定的光滑 Markov policy，可以把 policy 代入为已知闭环场与费用，再取对应总状态导数；不能混用这两种导数合同。

定义一个保留费用和事件时间项的标量

b_ℓ = L^-−L^+ + l_t + l_qᵀf^-。                         (7)

完整跳跃为

p^- = Sᵀp^+ − l_q + (b_ℓ/γ)n。                         (8)

注意：没有 junction cost（ℓ=0）仍可能有

p^- = Sᵀp^+ + [(L^-−L^+)/γ]n。

只有两侧 running cost 在事件处相同，或本问题本来仅有终端成本时，才进一步化为 p^-=Sᵀp^+。把“无 junction cost”误写成总是纯 Sᵀ，也会漏项。

### 3.1 用费用增广给出独立推导

增加累计成本坐标 c，连续段 dot c=L，reset c^+=c^-+ℓ(t,q^-)。增广 reset 和向量场为

R_aug(t,q,c)=(R(t,q),c+ℓ(t,q))，
f_aug^±=(f^±,L^±)。

guard 不依赖 c。对增广系统直接使用 (5) 得

S_aug =
[[ S,                         0 ],
 [ l_qᵀ−b_ℓ nᵀ/γ,            1 ]]。                     (9)

总终端费用是 c(T)+Ψ(q(T))，故最大化符号下 p_c(T)=−1，且整条轨迹 p_c≡−1。沿无额外 junction cost 的增广状态，伴随反传为 S_augᵀ；其 q 分量恰是 (8)。

这说明 l_qᵀf^- 不是可任意省掉的附加修正：事件点本身随 δτ 移动，所以 junction cost 的全事件变分为 l_qᵀz^-+(l_t+l_qᵀf^-)δτ。两段积分上下限的变化再贡献 (L^-−L^+)δτ。

### 3.2 完整边界变分与事件时间横截条件

对作用量

∫[L+pᵀ(dot q−f)]dt + ℓ(τ,y^-) + Ψ(q(T))

分别在两侧积分分部。连续段和终端项给出 (6)，事件留下

δB =
[p^-−Aᵀp^++l_q]ᵀδy^-
+[−H^-+H^+−(p^+)ᵀr_t+l_t]δτ。                         (10)

可行事件变分满足 nᵀδy^-+g_tδτ=0。因时空 guard 正则，存在一个标量 μ，使 (10) 是该线性约束的 μ 倍。于是完整的事件横截关系为

p^- = Aᵀp^+−l_q+μn，                                    (11)

H^- = H^+−(p^+)ᵀr_t+l_t−μg_t。                         (12)

这些符号与 H=p·f−L、p(T)=−∇Ψ 一致。μ 的方向由 (11) 定义，不可从使用相反 Hamiltonian 符号的文献直接复制。

把 (11) 代入 (12) 得

μγ = (p^+)ᵀ(f^+−Af^-−r_t)
      +L^-−L^++l_t+l_qᵀf^-，

因此

μ = [(p^+)ᵀv+b_ℓ]/γ。                                  (13)

将 (13) 代回 (11) 正是 (8)。这同时验证了 saltation 费用增广与约束作用量两条独立推导的符号一致性。

在光滑已固定 policy 下，以上同样是目标函数链式微分的反向传播公式；并不需要先声称 policy 最优。若用于优化控制，则再加每段正常 Pontryagin 条件，例如无控制约束的 H_u=0，或允许集合上的 Hamiltonian 最大化。它们是必要条件，不提供一般混合非线性问题的全局充分性、最优轨迹唯一性或 hard-endpoint 乘子正常性。

若有硬终端约束，p(T) 应由对应乘子确定；原任务中的 −∇Ψ 属于光滑软终端费用。异常极值、状态约束、不可微费用或不可微 policy 必须另立合同。

## 4. 必须区分的四种时序

| 合同 | 状态/伴随边界 | 时间条件的含义 |
|---|---|---|
| 外部固定 τ | z^+=Az^-；p^-=Aᵀp^+−l_q | δτ=0，不另要求 H 连续 |
| 状态/时间 guard，γ≠0 | (5)、(8)，或 (11)–(13) | μ 来自 guard；不是独立可随意选的跳时 |
| 无 guard、τ 是内部自由决策 | p^-=Aᵀp^+−l_q | μ=0，H^-=H^+−p^+·R_t+ℓ_t |
| 自治 guard、R 与 ℓ 无显式时间 | 仍须 μn 或完整 saltation | g_t=R_t=ℓ_t=0，故 H^-=H^+ |

最后一行即使 H 连续，也不能删除伴随的 guard-normal 修正。第一行若用人工 guard g=t−τ0 表示，n=0，式 (8) 确实恢复原固定时刻公式；时间式只决定该人工约束的乘子，不产生额外最优性限制。

若 g 的定义乘一个事件处非零函数，μ 反向缩放，μn 和 μg_t 保持不变。因此数值接口应报告完整组合或同一明确的 guard 归一化。

## 5. 手算反例与逐项符号核对

本节只是封闭代数推导，没有执行模拟或测试。

### 5.1 漏事件时间，恒等 reset 也会得到错梯度

取 t0=0，初值 x∈(0,1)，guard q−1=0，
f^-=1，f^+=2，R(q)=q，L^±=ℓ=0，固定 T>1−x，
Ψ(q)=q²/2。

τ=1−x，
q(T)=1+2(T−τ)=2T−1+2x，
dJ/dx=2q(T)。

γ=1、A=1、v=1，故 S=2。p^+=−q(T)，正确 p^-=2p^+=−2q(T)，初值梯度 −p(t0)=2q(T)。

若误用固定时刻式 p^-=Aᵀp^+，只得到 q(T)，恰好少一半。模式之间仅速度变化、reset 本身为恒等，已足以揭示问题。

把同一例改成 R(q)=0，则 q(T)=2(T−1+x)，仍有导数 2；此时 A=0 但 S=2。即使 reset 合并了事件时的状态，剩余运行时间仍可携带初值信息，不能把 DR=0 当作终端梯度必为零。

### 5.2 显式时间 reset 的 R_t 不能省

取初值 x<0、f^-=1、guard q=0，τ=−x；reset R(t,q)=t，事件后 f^+=0，L=ℓ=0、Ψ(q)=q。

q(T)=τ=−x，所以 dJ/dx=−1。

A=0、R_t=1、γ=1，故 S=−1，p^+=−1、p^-=1，正确给初值梯度 −1。省 R_t 会错误给 S=0、梯度 0。

### 5.3 running cost 与 junction cost 的对流项

取 §5.1 的 guard 和两侧常速，但 Ψ=0，
L^-=a、L^+=b、ℓ(t,q)=c t+h q。

在 guard 上 q^-=1，实际费用

J=bT+(a−b+c)(1−x)+h，

因此 dJ/dx=−(a−b+c)，与 h 无关。

p^+=0，l_q=h，b_ℓ=a−b+c+h，所以 (8) 得 p^-=−h+b_ℓ=a−b+c，恰好正确。若删去 l_q f^-，会制造本不应存在的 h 梯度。

### 5.4 移动 guard 必须使用 g_t

取 g(t,q)=q−a0−v0 t，f^-=f^+=1，R 为恒等，L=Ψ=0，ℓ(t,q)=c t。假定 1−v0≠0 且事件在区间内。

τ=(a0−x)/(1−v0)，所以 dJ/dx=−c/(1−v0)。

γ=1−v0，p^+=0、l_q=0，(8) 给 p^-=c/(1−v0)，正确。以 n f^-=1 代替 γ 会得到错误梯度。这也为时间横截式的符号提供直接核对。

## 6. Brownian 首达时刻：不能把 ODE 分母当作随机接线公式

考虑已知 Markov policy 下的 Itô 系统

dQ_t=f^m(t,Q_t)dt+σ^m(t,Q_t)dW_t，

模式 m 在首次触及已知 guard 时立即按固定 R reset，发生成本 ℓ。令 a^m=σ^m(σ^m)ᵀ。假设相关扩散/重置过程定义良好、无爆炸、无 Zeno，费用可积；本节没有证明这些条件对任何 Hepta 实现自动成立。

Itô 公式给

dg(t,Q_t)
=[g_t+nᵀf+(1/2)a:D_q²g]dt+nᵀσ dW_t。                   (14)

当法向扩散 nᵀσ 不为零时，最后一项是随机的一阶主导波动；不能把它写成一个普通时间导数，再使用隐函数定理得到 (4)。即使 g_t+nᵀf≠0，也不因此获得 ODE 的路径级 event-time 导数。法向扩散退化时也需另行验证可微性、Itô 修正和 hitting regularity，本文没有把它自动归入 ODE 情形。

所以本稿不把 S 或 (13) 宣布为一般 Brownian 首达 reset 的随机伴随跳跃，也不删除可能需要的鞅、局部时或边界分析。正确的较窄结论是下面的 Markov value 接线。

## 7. 已知 Markov 控制、强制 reset 的 Value Matching

设 V^m(t,x) 是从模式 m、时间 t、状态 x 出发的期望剩余费用，包含未来 running / junction / terminal cost。reset 是强制且瞬时的、目标模式与 R 已固定，不允许在 guard 上等待、选择另一 reset 或选择不跳。

若边界 trace 存在且该边界对扩散是正则的，则在时空 guard

Σ={(t,x):g(t,x)=0}

满足

V^-(t,x)=ℓ(t,x)+V^+(t,R(t,x))。                         (15)

它来自强 Markov 性和即时 reset 的成本分解，没有 ODE event-time 微分。若起点本来就在 guard 且合同规定立即跳，(15) 首先是其边界值定义；把它认作内部极限还须边界正则性与相应可积性。

固定 Markov policy 时，内部经典 backward equation 为

V_t^m+f^m·∇V^m+(1/2)a^m:D²V^m+L^m=0，                  (16)
V^m(T,x)=Ψ^m(x)

（terminal/guard 相交处另需兼容合同）。若改为优化 Markov 控制，则内部对应 HJB 的 inf_u；这不把当前推导变成一般控制问题的充分性或解存在定理。

### 7.1 切向边界关系

进一步假设两侧 V 有所需 C¹ 边界 trace；g、R、ℓ 可微且 Σ 正则。对任意时空切向量 (s,w)，满足 g_t s+nᵀw=0，对 (15) 沿 Σ 求导得到

[V_t^-−l_t−V_t^+−(∇V^+)ᵀR_t]s
+[∇V^-−l_q−Aᵀ∇V^+]ᵀw=0。                             (17)

这里 V^+ 及其导数在 (t,R(t,x)) 求值。等价地，存在一个标量 λ 使

∇V^- = l_q+Aᵀ∇V^+ +λn，
V_t^- = l_t+V_t^++(∇V^+)ᵀR_t+λg_t。                    (18)

以 p=-∇V、μ=-λ 写出时，

p^- = Aᵀp^+−l_q+μn，
V_t^- = V_t^+−(p^+)ᵀR_t+l_t−μg_t。                    (19)

这只是 value 的时空切向微分关系。μ 包含未由 boundary value 单独确定的法向导数，不能用 ODE 公式 (13) 免费读出。

若 V 还有 C² 空间 trace，代入 (16)，设 H^m=p^m·f^m−L^m，得到

H^-−(1/2)a^-:D²V^-
=H^+−(1/2)a^+:D²V^+−(p^+)ᵀR_t+l_t−μg_t。             (20)

这与确定性 Hamiltonian 横截条件相差真正的二阶扩散项。它是 PDE trace 恒等式，不是一般随机最大值原理的完整 jump theorem。

强制 reset 只有 (15) 这种 value matching；通常没有额外的“法向 smooth fit”。后者若出现，需要另外的最优停止/自由边界或其他可验证结构。若 V 不可微，只能在相应 DPP/viscosity/trace 框架谈边界值，不能继续使用 (17)–(20)。

若 reset 或目标模式在 guard 上可以选择，应改成相应的最小化或 quasi-variational inequality。把这种选择偷偷加入 (15)，已经改变了本次固定 reset 合同。

### 7.2 一个有限时域的随机反例：ODE 分母非零仍不够

在区间 q∈(0,1) 内取

dQ=dt+dW，
L(t,q)=q(1−q)+2q(T−t)，
Ψ=0。

首次碰到 0 或 1 就 reset 到已固定的零费用吸收模式，ℓ=0。两个边界不同时命中，且一次 reset 后不再发生事件；这是给定 Markov 模型，不含控制选择。

其 value 精确为

V^-(t,q)=(T−t)q(1−q)，    V^+=0。                      (21)

验证：V 在 t=T 及两个边界为零，而且
V_t+V_q+(1/2)V_qq+L=0。
在停止时间 τ∧T 上用 Itô 公式，局部有界的导数与费用使随机积分期望为零，直接得到 (21) 的期望费用表示；没有模拟。

在上边界 q=1，取 guard g=q−1，则 g_t+n f^-=1≠0。固定 reset 是常量，所以 A=R_t=0，post drift 与 value 均为零。ODE 状态 saltation 给 S=0，ODE 完整费用跳跃会给

p^-_ODE = (L^--L^+)n/γ = 2(T−t)。

但实际 value 梯度为

p^-=-V_q(t,1)=T−t。

二者不相等。缺的恰是扩散二阶作用，且 (20) 自洽：
H^-=p^-−L^-=−(T−t)，
(1/2)V_qq=−(T−t)，
所以 H^--(1/2)V_qq=0，与 post side 相等。

这证明“漂移横截分母非零”并不允许把 Brownian 首达事件当光滑 ODE reset 处理。下边界法向导数同样非零，而 value 本身仍严格 matching；boundary value 不等于法向 smooth fit。

### 7.3 对随机 hard endpoint 的保留边界

(15)–(20) 没有证明随机终端状态可在有限能量下被精确固定、没有证明所需 value 光滑，也没有给出一般 FBSDE 的存在、唯一或全局最优性。若硬终端约束使 value 无穷或不连续，以上光滑导数前提本身就需要重建。

Brownian 的首次 passage 是停止时间；既定 guard 不意味着其时刻是已知常量，也不意味着控制可以预先知道该时刻。不能通过 reset 接口假设未来噪声已经可见。

## 8. HeptaCell 接线应保留的最小边界记录

这是下一实现所需的数学合同，不是新执行框架或已验证 API。

### 确定性分支

- 同一事件的 mode-before/mode-after、真实一侧状态 q^-/q^+、参考时刻 τ、guard 标识与定义版本；完整状态应包含影响触发/动力学的 cache、Cell ID 或计时器。
- 绑定已知 f^±、L^±、R、ℓ、g 及所用控制一侧值；导数 A、R_t、n、g_t、l_q、l_t 必须属于同一来源与坐标顺序。
- 分别核 g(τ,q^-)=0、q^+=R(τ,q^-)、γ≠0；数值实现若只能给 γ 的区间，区间必须排除零，否则不能使用本式。
- 明确返回的是共同参考时间的 S，而不是仅 DR；如反传成本，使用 (8) 或绑定一致的 μ 与 (11)–(12)。
- 显式报告模式顺序/事件个数稳定的范围；近 grazing 可能导致巨大灵敏度，不能静默截断 1/γ 后仍宣称同一精确变分。
- 非单射 reset、异维 reset 可以使用矩形 S 与其转置，但不能构造不存在的逆。多次有限事件按真实顺序组合，不能跨 mode 混用。
- 触发扫描、根定位、所有一侧取值、导数、costate、来源校验及失败都需要计费；本稿没有测这些成本或证明分布式效率。

### 随机分支

- 明确 Itô/Stratonovich 合同、σ、边界首次命中/正则性、reset 后模式和 no-Zeno 条件。
- 固定 policy 的 value 接线使用 (15)；导数只在已证明的 trace 正则性下使用切向式 (17)。
- 不把 ODE γ、S、μ 当作 Brownian 的通用路径导数，不把未知法向导数设零，也不把 PDE 条件写成已解的 stochastic hard endpoint。
- 若需要原生 F32/离散 HCSN 接口，还须单独解释数值 event detection、舍入、guard 误判与真实执行语义。数学连续时间 reset 不自动等价于程序的比较/分支。

## 9. 原始来源、版本差异与实际阅读范围

本文使用的是混合系统的一阶变分和 DPP 的既有基本结构；贡献是把当前 H=p·f−L 的符号、事件时间、所有成本项与 Hepta 的边界字段放在同一可核合同内，不宣称发明 saltation 或 hybrid maximum principle。

### [S1] Saccon, van de Wouw, Nijmeijer (CDC 2014)

Sensitivity analysis of hybrid systems with state jumps with application to trajectory tracking.
作者托管原论文：
https://vandewouw.dc.tue.nl/CDC2014_Saccon.pdf
arXiv 原记录：
https://arxiv.org/abs/1406.2811

实际阅读标题/摘要及 §II 的 Assumption 2.1、Theorem 2.1、式 (20)–(42) 的相关推导，特别是 (27)、(32)、(40)；没有声称完成全文所有跟踪控制分析。其 additive jump Δ 对应本稿 R=q+Δ，因而 I+其 jump gain 对应本稿 S。原文明确包含 g_t 的横截率和延拓前后轨迹比较。

### [S2] Pakniyat and Caines (MCSS 2024)

The minimum principle of hybrid optimal control theory,
Mathematics of Control, Signals, and Systems 36, 21–70.
DOI: https://doi.org/10.1007/s00498-023-00374-1
作者托管原文：
https://pakniyat.github.io/Publications/Pakniyat-MCSS2024.pdf

实际阅读模型/时变 jump 定义、固定 mode 序列的 Theorem 2 陈述，重点式 (13)、(19)–(22)；未审完 50 页证明。原文使用最小化 H_min=λ·f+L。用 λ=-p、其 guard multiplier=-μ 转换后，其 (20)–(21) 与本文 (11)–(12) 一致，包含 reset 的显式时间导数。

版本核对：还读取了 arXiv:1710.05521v2（2018）的 §V、式 (102)–(108)，并截图确认其 (108) 的显示表达。该旧版时间边界式与上面的 2024 公式并非可直接逐字互换；本稿采用完整变分、自身反例与 2024 式 (21) 交叉核对，没有用旧 (108) 替代时变 reset 的完整合同，也不据此声称作者发布了未查到的勘误。
旧版：https://arxiv.org/pdf/1710.05521

### [S3] Bect, Baili, Fleury (2005 preprint)

Fokker-Planck-Kolmogorov equation for stochastic differential equations with boundary hitting resets.
https://arxiv.org/html/math/0504583v1
https://arxiv.org/abs/math/0504583

PDF 入口本次返回不可访问，随后取得作者 arXiv HTML。实际阅读 §1 的模型、§2.1 Definition 1 与 Proposition 2 的相应构造/生命周期段落、§2.2 的 no-explosion/no-Zeno 假设和 Proposition 3 的 jump chain-rule/期望公式。没有审其完整 forward-density 定理，也不把它当作本文 value 最优性定理。本文 (15)–(20) 直接在已声明 Markov/DPP/trace 条件下推导。

该来源的 Stratonovich 表示与本稿 Itô 表示有不同 generator 写法，不能不转换而复制漂移。本文已显式保留 Itô 二阶项。

## 10. 完成状态

已闭合：在固定、孤立、横截、模式序列稳定的光滑确定性分支上，事件时间灵敏度、矩形 saltation、包含 running/junction/time-dependent-reset 的完整伴随跳跃及事件横截条件；并给出漏项反例。

已限定：Brownian 首达 reset 仅得到给定 Markov/DPP 与正则性下的 value matching 和切向边界；没有迁移 ODE event-time 导数，没有声称随机 hard endpoint 普遍可解。

本稿新增科学执行为零，旧 RKHS 稿与任何实际产物保持原字节。准备、运行和验证真实 HeptaCell 接口仍须依据它本身的完整来源与数值合同。
