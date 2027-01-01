# 共享事件预算的连续反馈、耦合 FBSDE 与条件风险鞅

状态：全文独立审阅后的修订稿；本文件不改变已经冻结的起点预算资格面板。研究对象是有限时域、完全观测、无额外动作集限制、控制与扩散匹配的 HCSN。它把已完成的静态路径倾斜推进到持续执行所需的动态状态和接口。

## 1. 固定原时域和根节点的对偶参数

固定终点 $T_*>0$。第 $i$ 个细胞的被动活跃动力学为

$$
dX_i=-\beta_i\,dt+\sqrt{2D_i}\,dW_i,\qquad D_i>0.
$$

到达零即命中，历史计数 $n_i$ 加一，进入长度 $h_i>0$ 的不应期；年龄 $z_i$ 以单位物理速度增长，到 $h_i$ 后在 $r_i>0$ 重新激活。不应期内没有该细胞的控制或扩散项。被动布朗运动相互独立。所有同时发生的状态变换按预先固定的顺序处理，每一步使用上一步更新后的状态；终点事件的计数采用同一右连续约定。

联合状态 $S=(x,z,n,b,\text{phase})$ 包含累计资源 $b$。每次第 $i$ 个细胞命中时，$b$ 增加非负整数 $w_i$。违约事件为 $A=\{b_{T_*}>B\}$。计数势和一次命中费用为

$$
F(n)=\sum_i\kappa_i n_i+\sum_{(i,j)\in E}J_{ij}n_in_j,
\qquad c_i(n)=F(n+e_i)-F(n)=\kappa_i+\sum_{j:(i,j)\in E}J_{ij}n_j.
$$

后续费用始终是 $F(n_{T_*})-F(n_t)$，避免重复收取已实现费用。令 $g$ 为固定终值常数，$\lambda>0$。起点机会约束问题求得一个有限参数 $\delta\ge0$ 后，执行期始终保留它及同一个终点 $T_*$。

定义

$$
h_\delta(t,S)=E_P\!\left[\exp\left\{-\frac{F(n_{T_*})-F(n)+\delta 1_A}{\lambda}\right\}\mid S_t=S\right],
\qquad V_\delta(t,S)=g-\lambda\log h_\delta(t,S).
\tag{1}
$$

该函数是固定参数的条件路径分区函数。到后续状态重新求一个对偶参数、再次要求条件违约概率不超过原始 $\varepsilon$，对应另一个控制问题。

## 2. 相位方程和边界费用

在没有命中或释放的相位内部，令

$$
L_P=\sum_{i\in\mathcal A}(-\beta_i\partial_{x_i}+D_i\partial_{x_ix_i})
       +\sum_{i\in\mathcal R}\partial_{z_i}.
$$

条件期望的塔式性质给出 $\partial_t h_\delta+L_Ph_\delta=0$。在命中边界，联合状态变换 $H_iS$ 同时更新相位、年龄、历史和资源，因此

$$
h_\delta(t,S_-)=e^{-c_i(n_-)/\lambda}h_\delta(t,H_iS_-),
\qquad V_\delta(t,S_-)=c_i(n_-)+V_\delta(t,H_iS_-).
\tag{2}
$$

在不应期释放边界 $R_iS$，$h_\delta$ 和 $V_\delta$ 的两侧迹相等。终值为

$$
h_\delta(T_*,S)=e^{-\delta1_{b>B}/\lambda},
\qquad V_\delta(T_*,S)=g+\delta1_{b>B}.
\tag{3}
$$

正的不应期使任意有限时域内每个细胞的命中数有确定上界，例如从根状态起不超过 $1+\lfloor T_*/h_i\rfloor$。于是根状态的整个可达计数集合有限，$F(n_{T_*})-F(n_t)$ 有确定上下界。有限 $\delta$ 下，$h_\delta$ 在这个可达状态类上有严格正的确定下界和有限上界。

下面的经典微分表达在相位内部 $C^{1,2}$ 正则、边界迹存在的区域成立；跨事件的表述使用上述迹和分段 Itô 公式。路径测度定义式 (1) 和条件风险鞅不依赖把边界误写成全空间光滑解。

## 3. 路径密度与可执行反馈

设根历史为 $n_0$，定义

$$
M_t=\frac{\exp\{-[F(n_t)-F(n_0)]/\lambda\}\,h_\delta(t,S_t)}{h_\delta(0,S_0)}.
\tag{4}
$$

将式 (1) 代入即可得到 $M_t=E_P[M_{T_*}\mid\mathcal F_t]$。命中时，指数中的费用增量恰好与式 (2) 的边界因子抵消，因而 $M$ 连续；释放时也连续。相位内部

$$
\frac{dM_t}{M_t}=\sum_{i\in\mathcal A_t}\theta_i(t,S_t)\,dW_i^P,
\qquad\theta_i=\sqrt{2D_i}\,\partial_{x_i}\log h_\delta.
\tag{5}
$$

终值密度的确定正上下界使 $M$ 成为一致可积的正鞅。令 $dQ_\delta=M_{T_*}dP$。局部化后对 $\log M$ 使用换测度公式，结合 $M$ 的上下界与 Fatou 引理，先得到 $E_{Q_\delta}\int\|\theta\|^2dt<\infty$，再去掉局部化，得到

$$
\operatorname{KL}(Q_\delta\Vert P)=\frac12 E_{Q_\delta}\int_0^{T_*}\|\theta_t\|^2dt.
\tag{6}
$$

这里没有把尚未核验的指数可积条件当作前提。相位内部的漂移修正是

$$
u_i^\delta=2D_i\partial_{x_i}\log h_\delta
          =-\frac{2D_i}{\lambda}\partial_{x_i}V_\delta.
\tag{7}
$$

因此与路径相对熵匹配的运行费用是 $\sum_{i\in\mathcal A}\lambda(u_i)^2/(4D_i)$。式 (7) 通过联合分区函数耦合所有细胞，即使被动噪声独立，最优反馈通常也不独立。

## 4. 带命中跳跃的耦合 FBSDE

令 $Y_t=V_\delta(t,S_t)$，$Z_{i,t}=1_{i\in\mathcal A_t}\sqrt{2D_i}\partial_{x_i}V_\delta(t,S_t)$。在 $Q_\delta$ 下，各活跃细胞满足

$$
dX_i=\left(-\beta_i-\frac{\sqrt{2D_i}}{\lambda}Z_i\right)dt
       +\sqrt{2D_i}\,dW_i^{Q_\delta},
\tag{8}
$$

并按原命中、重置、不应期及释放规则转移。对数变换后

$$
\partial_tV_\delta+L_PV_\delta
 -\sum_{i\in\mathcal A}\frac{D_i}{\lambda}(\partial_{x_i}V_\delta)^2=0.
$$

将反馈漂移代入 Itô 公式，得到

$$
dY_t=-\frac{\|Z_t\|^2}{2\lambda}\,dt+Z_t\cdot dW_t^{Q_\delta}
       -dF(n_t),
\quad Y_{T_*}=g+\delta1_A.
\tag{9}
$$

式 (9) 的 $dF(n_t)$ 是计数势的纯有限变差跳跃项，其同刻总增量为 $F(n_t)-F(n_{t-})$，释放没有价值跳跃。若同一时刻存在多次预定变换，逐项使用中间状态的势差会望远镜相消为这个总增量；不能把所有费用都在共同的事件前历史上计算。例如 $J_{12}=1$、其他费用为零、从历史 $(0,0)$ 同刻各命中一次，总费用为 1，而共同前态上的两个局部费用都为零。式 (8) 的前向漂移依赖 $Z$，后向终值和跳跃费用依赖前向资源及联合历史，这就是共享预算下的混合相位耦合 FBSDE。

原始、未加惩罚的实际执行目标为

$$
J(Q_\delta)=V_\delta(0,S_0)-\delta Q_\delta(A).
\tag{10}
$$

只有当实际实现的 $Q_\delta(A)=\varepsilon$ 时，才能把最后一项写成 $\delta\varepsilon$。浮点写回后的参数必须使用它实际产生的违约概率。

## 5. 条件风险是状态的一部分

把未加预算惩罚的条件分区函数分为

$$
h_G=E_P[e^{-\Delta F/\lambda}1_{A^c}\mid S_t],\qquad
h_B=E_P[e^{-\Delta F/\lambda}1_A\mid S_t],\qquad
h_\delta=h_G+e^{-\delta/\lambda}h_B.
$$

由条件换测度公式，

$$
q_t=\frac{e^{-\delta/\lambda}h_B(t,S_t)}{h_\delta(t,S_t)}
    =Q_\delta(A\mid\mathcal F_t).
\tag{11}
$$

所以 $q$ 是有界 $Q_\delta$ 鞅，$q_{T_*}=1_A$，且 $E_{Q_\delta}q_t=q_0$。在正则相位内部，商法则和变换后的生成元给出

$$
dq_t=\sum_{i\in\mathcal A_t}\sqrt{2D_i}\,\partial_{x_i}q(t,S_t)\,dW_i^{Q_\delta}.
\tag{12}
$$

命中与释放时两个分区函数满足相同的边界因子，因而风险的两侧迹相等。某些已观察历史下 $q_t$ 可以大于起点上限 $\varepsilon$；起点约束控制的是 $q_0$。要求所有历史都再次满足 $q_t\le\varepsilon$，会附加更强的逐历史约束。

两个执行分支必须显式处理。若当前 $b>B$，非负资源增量使 $A$ 已经确定：$h_G=0$、$q=1$、$h_\delta=e^{-\delta/\lambda}h_0$、$V_\delta=V_0+\delta$，而 $u^\delta=u^0$。违约罚金已成为常数，执行应继续。起点求解器拒绝不可行的初始 $b>B$ 是正确的，但不能把同一拒绝条件复制给允许正违约概率的执行器。若 $B-b\ge\sum_iw_iK_i(t,S)$，所有未来命中都不会违约，则 $h_B=0$、$q=0$、$V_\delta=V_0$，无需创建资源卷积槽。

## 6. 从树消元提取连续反馈

固定其他细胞的状态、历史、资源和根参数 $\delta$，令 $p_i(k)$ 为第 $i$ 个细胞在剩余时域的被动未来计数分布。含资源槽的腔消息把联合和写为

$$
h_\delta=\sum_{k=0}^{K_i}p_i(k)C_{i,k}^{\delta}.
$$

系数 $C_{i,k}^{\delta}$ 不依赖当前细胞的连续坐标。令 $G_{i,k}=P(N_i^{\rm future}\ge k)$，则对活跃坐标或不应期年龄 $\xi$，

$$
\partial_\xi h_\delta
=\sum_{k=1}^{K_i}(C_{i,k}^{\delta}-C_{i,k-1}^{\delta})\partial_\xi G_{i,k}.
\tag{13}
$$

这是有限求和的分部求和恒等式，不需要除以可能极小或为零的 $p_i(k)$。在恒定活动时钟下，令 $H=T_*-t$，活跃状态使用 $G_k=F_{\rm hit}(x+(k-1)r,H-(k-1)h)$；不应期状态使用 $G_k=F_{\rm hit}(kr,H-(h-z)-(k-1)h)$。所有剩余时间先按已存二进制输入的精确有理数形成，再进入数值核。多层尾概率导数、带符号加权求和和最终反馈的可表示性仍需独立数值门。

计算式 (13) 时 $\delta$ 必须固定；把每个状态重新优化得到的 $\delta(S)$ 一同求导，求得的是另一个函数的导数。共同绝对时间导数改变所有细胞的剩余分布，须累加各细胞的贡献。在层数变化处，可使用根状态的统一有限上界并保留真实零层，再检查进入层的边界迹；不能让局部维度变化遗漏一项导数。

## 7. 执行接口与尚需验证的内容

新增固定参数入口应接收根终点、当前联合相位、当前历史和资源、固定 $\delta$ 及温度，返回 $h_\delta,V_\delta,q,u,Z$ 和相位导数。起点预算求解与固定参数推进分别保留输入契约。

当前树与计数势实现将初始历史限定为 $0\le n_i\le64$，但从 $n_i=64$ 出发发生一次命中就到达 65。连续执行接口必须覆盖根状态的整个可达历史范围，或者保留根历史并用有界增量表示后续状态；不能在第一步合法执行后因复用初始上限而中断。这个要求来自现有源码的明确边界。

后续资格应独立验证固定参数条件分布、式 (13) 导数、式 (8)–(9) 的相位残差、命中与释放迹、越过资源上限后的继续执行、历史 64 后的可达状态，以及条件风险的塔式一致性。固定案例通过后，再将局部残差送入既有统一残差性能界；有限点上的残差不能替代全可达域的界。

本推导不要求放弃现有解析首达、重置和树消元算子。耦合 FBSDE 为它们补上同一条路径上的状态、价值、反馈及风险关系；任意真实任务是否满足完全观测、匹配控制费用和可辨识状态，仍须由任务接口及原始执行证据确定。

## 来源与衔接

本推导接续 [共享事件预算与残差性能界的已审阅提交](https://github.com/TrillionniumFoundation/hepta-private-ci/commit/35557f98c778825b6b3ecf74f8550bf2b68fc919)。树源身份为 `9240b5fa2505a6a46fb407424569dd86aa21ecf9eaadf0fae4fd24570acb2c2b`，计数势源身份为 `57887b5d5ddcb8d1883021ad6c45e7f41c926f52314c6f4b2156a6acd7bb9e66`。推导不继承这些源码尚未完成的连续反馈资格。
