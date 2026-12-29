## 7. 换测度：合法密度、Brownian 表示与空间问题

令允许的失真类为所有 G_t-可预测的
\[
\mathcal N_\beta=\{\nu:\|\nu_t\|\le\beta\quad dt\otimes P\text{ 几乎处处}\}.
\tag{30}
\]
这不是预先限制为确定常向量的集合。每个 ν 的内容只可依赖当时公共信息。按可预测版本处理零测集，且取
\[
D_t^\nu=\exp\left\{\int_0^t\nu_s\cdot dW_s
-\frac12\int_0^t\|\nu_s\|^2ds\right\},\quad
\frac{dP^\nu}{dP}\bigg|_{G_T}=D_T^\nu .
\tag{31}
\]
有界性给 Novikov 条件
\(E\exp(\frac12\int_0^T\|\nu\|^2dt)\le e^{\beta^2T/2}\)。
所以 Dν 是严格正的真鞅，EDT=1，Pν 与 P 等价。更具体地，对 p>1，
\[
E[(D_T^\nu)^p]\le
\exp\{\tfrac12p(p-1)\beta^2T\},
\tag{32}
\]
因为有恒等式
\((D_T^\nu)^p=\mathcal E(\int p\nu\,dW)_T
\exp\{\tfrac12p(p-1)\int_0^T\|\nu_s\|^2ds\}\)。
这里 \(\mathcal E\) 专指随机指数，不是期望；pν 仍有确定界，所以该随机指数是真鞅。pν 只用于这个矩证明，不扩大原允许失真球。Girsanov 给
\[
W_t^\nu=W_t-\int_0^t\nu_sds
\quad\text{在 }P^\nu\text{ 下为 Brownian motion}.
\tag{33}
\]
有非平凡 G0 时，E[DT|G0]=1，故两测度在 G0 一致。换测度不增加新的公共观测，也不改变哪些事件在每个时点可测。

### 7.1 表示性质在这里确实保留

令 N 是 Pν 下的平方可积鞅。Bayes 公式说明 DνN 是 P 下的可积鞅。先对其可积终值作有界截断：对应的条件期望由 B1 有连续版本；Doob 弱 L¹ 不等式给截断鞅到原鞅的 supremum 概率收敛，取子列可得一致几乎处处收敛，因此 DνN 也有连续版本。再局部化（包括可能非平凡的 G0 初值），停止于有界水平后是平方可积鞅，B1 的表示可按唯一性拼接。因此局部有 d(DN)=K·dW。对 N=(DN)/D 使用 Itô 商公式，
\[
dN_t=L_t\cdot dW_t^\nu,\qquad
L_t=K_t/D_t-N_t\nu_t .
\tag{34}
\]
由于 N 是 Pν 下平方可积鞅，定位和 Itô 等距进一步给 L∈H²(Pν)。所以 §5 的构造可在 Pν 下使用；不是把原 P 下的积分空间直接沿用。

### 7.2 等价测度不保 L²：明确反例

取标量 Brownian、T>0、0<a≤β 和常失真 ν=a。令
\[
\xi=\exp\{W_T^2/(4T)-aW_T/4\}\,1_{\{W_T\ge0\}}.
\tag{35}
\]
乘上 P 下 Gaussian 密度后，Eξ² 与
\(\int_0^\infty e^{-aw/2}dw\) 成正比，有限。再乘密度 DT=e^{aW_T-a²T/2} 后，Eνξ² 与
\(\int_0^\infty e^{aw/2}dw\) 成正比，发散。
故 ξ∈L²(P) 不能推出 ξ∈L²(Pν)。H²(P) 也没有这种自动转换。

本文对 B3 的 L² 数据只主张 §5–6 的原测度适定性；完整鲁棒表示采用(27)。若要把表示扩展到无界数据，须另外证明所有所用换测度空间和比较的可积性，而不能只写“测度等价”。式(35)是解析反例，没有执行样本或数值积分。

## 8. 关键可积性补口：在每个 Pν 下直接证明 Q∈H²

此节保留(27)。先由原 P 下的 §6.3 得到确定界 |V|≤M。对任意 ν∈Nβ，Pν 等价于 P，故 \(\int_0^T\|Q_t\|^2dt<\infty\) 仍逐路径成立；但其 Pν 期望还未得到。局部化后，(4)和(33)给
\[
dV_t=\{A(V_t)+c_t+f_\beta(Q_t)+\nu_t\cdot Q_t\}dt
+Q_t\cdot dW_t^\nu .
\tag{36}
\]
仅局部平方可积已足以进行这一步换写；\(\int|\nu\cdot Q|dt\) 逐路径有限。设
\(\tau_n=\inf\{t:\int_0^t\|Q_s\|^2ds\ge n\}\wedge T\)。
在 τn 前，Itô V² 的随机积分是 Pν 下真 L² 鞅，因为 |V|≤M 且停止后的 Q² 积分≤n。于是
\[
E^\nu\int_0^{\tau_n}\|Q_t\|^2dt
=E^\nu[V_{\tau_n}^2-V_0^2]
-2E^\nu\int_0^{\tau_n}
 V_t\{A(V_t)+c_t+f_\beta(Q_t)+\nu_t\cdot Q_t\}dt .
\]
使用 |A(V)|≤LyM、fβ(Q)≤β||Q|| 和 ||ν||≤β，
\[
E^\nu\int_0^{\tau_n}\|Q_t\|^2dt
\le M^2+2M(L_yM+C)T
+4M\beta E^\nu\int_0^{\tau_n}\|Q_t\|dt .
\]
Young 不等式 \(4M\beta x\le x^2/2+8M^2\beta^2\) 给
\[
\boxed{\displaystyle
E^\nu\int_0^T\|Q_t\|^2dt
\le2M^2+4M(L_yM+C)T+16M^2\beta^2T<\infty.}
\tag{37}
\]
最后一步对 τn 用单调收敛；右侧独立于 n 和 ν。故原解实际属于
\(\mathcal S^2(P^\nu)\times\mathcal H^2(P^\nu)\)
对每个允许 ν 都成立。推导顺序是：原测度适定性 → 比较得有界 V → 任意 Pν 下局部 Itô + Young → 换测度积分空间；没有循环地预设待证结论。

## 9. 鲁棒递归表示：比较、随机最小化子与等号

### 9.1 每个固定 ν 的辅助方程

在 Pν 下定义
\[
dV_t^\nu=\{A(V_t^\nu)+c_t-k_\beta(\nu_t)\}dt
+Q_t^\nu\cdot dW_t^\nu,\qquad V_T^\nu=\xi .
\tag{38}
\]
这里 c、ξ 仍是原策略在同一可测路径空间上的函数，费用/terminal 没有换名称；k 是数学风险对偶的罚项，不是把物理服务费撤销。辅助 driver 为
\[
g^\nu(t,v,q)=-A(v)-c_t+k_\beta(\nu_t).
\tag{39}
\]
由 §7.1、|kβ|≤β 及(27)，§5 在 Pν 下给唯一 S²(Pν)×H²(Pν) 解；这里不要求 kβ 在球边界对 ν 的导数有界，因为固定的 kβ(ν_t) 只是有界可预测数据。§6.3 给统一界
\(|V_t^\nu|\le m_t(C+\beta)\)。
这些值可当成同一公共过滤中的连续过程，因为 Pν 与 P 等价；不能把其 Q 的积分空间省略不写。

原 V 在 Pν 下的标准 backward driver 是
\(\widetilde g^\nu(t,v,q)=-A(v)-c_t-f_\beta(q)-\nu_t\cdot q\)，
其 Lipschitz 常数至多 Ly、2β。Fenchel 不等式给全 (v,q) 上
\[
\widetilde g^\nu(t,v,q)\le g^\nu(t,v,q).
\tag{40}
\]
由(37)原解已在此测度的正确空间内。因此可合法使用 §6.1 的比较，而不只是形式对比漂移：
\[
V_t\le V_t^\nu\quad\text{所有 }t,\ P^\nu\text{ 不可区分地};
\quad\text{也即 }P\text{ 不可区分地}.
\tag{41}
\]
正向漂移的不等号与 backward value 的方向相反，这是本次符号核对的关键。

### 9.2 最小失真是公共可预测且可准入的

取原解的可预测 Q 版本，定义
\[
\nu_t^*=-\frac{\beta Q_t}{\sqrt{1+\|Q_t\|^2}}
\quad(\beta>0),\qquad
\nu_t^*=0\quad(\beta=0).
\tag{42}
\]
可在 dt⊗P 零集上把未定义代表值置0。Q 可预测且映射连续，所以 ν* 可预测；其范数≤β，故属于 Nβ，密度满足同一 Novikov 界。它不是事后利用未来 Brownian 路径或隐藏标签选的过程。它由固定策略的完整递归问题决定，数学上的适应性不等于实际网络已经知道或会计算它。

按(9)，
\(f_\beta(Q_t)+\nu_t^*\cdot Q_t+k_\beta(\nu_t^*)=0\)。
于是原 (V,Q) 在 Pν* 下恰解(38)。由(37)的空间归属及唯一性，
\[
(V,Q)=(V^{\nu^*},Q^{\nu^*})
\quad\text{在各自过程/积分的等价意义下}.
\tag{43}
\]
结合(41)，对每个 t 以及每个有界公共停止时间 τ 都有
\[
\boxed{\displaystyle
V_t=\operatorname*{ess\,inf}_{\nu\in\mathcal N_\beta}V_t^\nu
=V_t^{\nu^*},\qquad
V_\tau=\operatorname*{ess\,inf}_{\nu\in\mathcal N_\beta}V_\tau^\nu.}
\tag{44}
\]
本质下确界在公共概率空间上理解。每个 ν 的过程比较成立，且同一个可准入 ν* 达到等号；因此不需要把不可数多个零测集直接合成一个集合。若把 Nβ 人为缩成仅常向量或无法包含 ν* 的 class，(41)仍是逐项下界，但(44)的等号一般不能继承。

### 9.3 仍是递归 BSDE，通常不是线性期望

由(38)可写
\[
V_t^\nu=E^\nu\left[
\xi-\int_t^T\{A(V_s^\nu)+c_s-k_\beta(\nu_s)\}ds
\ \middle|\ G_t\right].
\tag{45}
\]
右侧还包含未知的 Vν；这是隐式递归表达式，不是一个已知随机 cashflow 的线性期望。只有在 λ=0、A(v)=ρv 的额外线性情形，才可化成
\[
V_t^\nu=E^\nu\left[
e^{-\rho(T-t)}\xi
-\int_t^T e^{-\rho(s-t)}\{c_s-k_\beta(\nu_s)\}ds
\ \middle|\ G_t\right].
\tag{46}
\]
λ>0 时删掉 logcosh 或直接照抄(46)会改变原目标。

即使 ξ=0、c=0，辅助 Vν 也不必非正：取 λ=0、常数非零 ν，(46)给
\(V_t^\nu=k_\beta(\nu)(1-e^{-\rho(T-t)})/\rho>0\)，而原 V=0，由 ν*=0 取得。故鲁棒表示必须使用 A 的全局定义，不能要求所有辅助方程都自动通过原 [−B,0] 机器根域。

对 Markov 光滑的固定策略价值，沿(10)用 Itô 公式时 Q=σᵀDV，(36)同时把 Z 的漂移改为 b+σν。这与(11)逐字一致。一般路径依赖数据的 S² 解无须有空间导数；本稿不把 Q 普遍写成已知 DV，也不把 Brownian Q 当作 θ 参数梯度。

## 10. 有限时域递归一致性与 STOP 的准确边界

### 10.1 固定策略的条件拼接

对 σ≤τ≤T 的有界公共停止时间，固定同一全局策略 u 及其 driver，记其条件 BSDE 求值为 E^u_{σ,τ}。若终值 ξτ∈L²(Gτ)，在 [0,T] 上用 driver 1{t≤τ}g、终值 ξτ 应用 §5。停止后解保持 ξτ，Q=0；因此这也严格定义了随机终点的固定策略值。指标 1{t≤τ} 可取左连续适应版本，是可预测的。

把一个完整解限制到 [σ,τ]，其终值是 Vτ，属于 L²。它满足同一限制后的方程；唯一性于是给
\[
\boxed{\displaystyle
\mathcal E^u_{\sigma,T}(\xi)
=\mathcal E^u_{\sigma,\tau}
 \bigl(\mathcal E^u_{\tau,T}(\xi)\bigr).}
\tag{47}
\]
该结论来自已定义的连续 BSDE，不需要假设尚未完成的 PDE 收敛。比较和(25)同时给此固定策略递归求值的序保持与 L² 稳定性。若 G0 非平凡，初值仍是条件随机变量。

原离散(2)没有因此变成半群。取 λ=β=c=0、常量 continuation v≠0：
\[
Q_h(v)=\frac{v}{1+\rho h},\quad
Q_kQ_h(v)=\frac{v}{(1+\rho h)(1+\rho k)}
\ne Q_{h+k}(v)\quad(h,k>0).
\tag{48}
\]
连续方程、有限步隐式离散化与实际数值算法是三个不同层次。随机完成时长/公共新披露也不能通过取平均 h 获得(47)。

此外，(47)只限制同一既定 u。若一个全局共享 θ 的策略族不允许逐状态/停止时间自由拼接，就不能把逐状态最优动作粘在一起仍称属于该 θ 族。本文没有证明 unrestricted control supremum 的存在、最优策略可达性或其 HJB 表示。

### 10.2 STOP：已证明的部分与另外需要的反射问题

对每个事先选定的有界公共停止时间 τ，§10.1 已使其递归评价有定义；(27)下的风险对偶亦可应用于 stopped driver，并令失真在 τ 后为0。这不等于已经证明“优化所有 τ 与 u”的反射控制游戏。

若下一步研究固定 u 的连续下障碍 G，一个明确的目标至少应完整指定：

- G 连续、适应，且 \(E\sup_{t\le T}|G_t|^2<\infty\)；若还使用本稿的 bounded robust 表示，则要求所用 G、ξ 有统一确定界。
- ξ∈L²(GT)，GT≤ξ；若 T 强制按同一个 G 结算，则 ξ=GT。真实终端/STOP assessor 和结算费用在这两个字段中必须一致。
- driver 使用(16)的同一可预测全局 Lipschitz 数据；预算耗尽/退出/截止时的状态边界与 STOP 权利另明确，不能无声改变。
- 所求反射三元组须有 V∈S²、Q∈H²，以及连续非减 K，K0=0、KT∈L²，并满足
  \[
  V_t=\xi+\int_t^Tg(s,V_s,Q_s)ds+K_T-K_t-\int_t^TQ_sdW_s,
  \quad V\ge G,\quad \int_0^T(V_t-G_t)dK_t=0.
  \tag{49}
  \]

在正向符号下，(49)是 \(dV=(A+c+f_\beta)dt-dK+QdW\)；−dK 的符号与下障碍一致。本文没有构造这个反射三元组，也没有把其存在、最优 hitting time 或控制/失真/停止的 minimax 交换列为本稿定理。非连续障碍、跳跃观察或费用跳变需要不同的正则性和可能的跳跃/正交鞅项，不能直接搬用连续版本。

原真正纯 idle 的条件也原样保留：当没有新信息、状态/合法菜单/terminal 变化、Γ=0 时，所有 v∈[−B,0] 都不因 idle 上升的条件是
\[
c\ge\rho B-\lambda\log\cosh B.
\tag{50}
\]
风险对偶在 q=0 取 ν*=0、k=0，故没有改变该阈值或费用单位。真实等待若改善生成结果、披露信息或改变后继菜单，便不属于此纯 idle 前件。

## 11. 哪些看似较弱的前件确实不够

### 11.1 usual filtration 不等于 Brownian 表示

令 W、B 为独立 Brownian motion，公共过滤包含两者，但方程只允许相对 W 的 QdW；取 λ=β=c=0、ρ>0、ξ=BT。若(4)在声明的 S²×H² 中存在，则
\[
e^{-\rho t}V_t=V_0+\int_0^t e^{-\rho s}Q_s\,dW_s,
\quad e^{-\rho T}V_T=e^{-\rho T}B_T.
\tag{51}
\]
G0 平凡时 V0=0。右侧 W 积分与 BT 的期望乘积为零，因为 [W,B]=0；左侧终值与 BT 的期望乘积为 e^{−ρT}T>0，矛盾。过滤满足 usual conditions 也不能补这个缺口。需要把相应 Brownian 驱动纳入表示，或在更一般过滤中另加正交鞅；不能只略去它。

若物理隐藏状态未被公共信息揭示，反过来把其全部噪声加入 actor 的过滤也不合法。正确做法是建立实际公共创新/信念模型及其表示性质，而不是通过扩充隐藏观测改变控制问题。

### 11.2 另外四条不能省略的边界

1. (35)已证明 L²(P) 不自动给所有 L²(Pν)；本稿采用有界数据和(37)，不是靠一句“等价”。
2. (14)是当前具体风险的 sup/inf 严格反例；没有 Isaacs 证明便交换会改变数值目标。
3. (45)保留未知 Vν。λ>0 时把它换成线性 discounted expectation，会遗漏真实 A(V)。
4. 如果从风险模型删除共同噪声协方差，(11)便不再等价于原 Hamiltonian。原稿的 dZ1=dW、dZ2=dW、φ=−B/2+εtanh(z1−z2) 例中，真实 q=0；错分独立噪声会凭空产生非零风险。

这些都是确定的数学反例/定义差异，没有为其执行模型或批量数值试验。

## 12. 与真实模型、已有接口及历史结果的接合

### 12.1 数据与控制目标不因对偶而被认证

对偶类 Pν 是式(3)所声明偏好的数学表示，不证明真实环境位于这个失真集合，更不认证 σ、joint law、encoder 或 terminal assessor 已校准。换测度保留路径空间上的同一物理函数和信息结构，只改变概率权重；不得在每个 ν 下重定义费用、clock、terminal 或删除不利的完整协方差。

实际 encoder/decoder 若要承接此模型，仍须逐 action 保持同一公共 state/belief、预算、真实时钟、生成状态、合法动作、完整 next-state/费用/terminal 联合核。预测 law 的哈希或保存 forward ID 只绑定内容，不代替统计来源与真实公开性。Brownian Q 是价值鞅的系数，不能直接当成神经参数梯度。

当 θ 只改变 z/α 报告头，而真实 rollout/law、公共过滤、action、费用、clock、偏好和 Y 全部固定时，真实 J 仍不变，true J 的 θ 导数为零。对 proxy 的 BSDE/HIA/Torch 导数即便完全正确，也不排除这种自报提升。本文不改变两种子旧负排名，也不据本数学对偶重新解释其训练因果关系。

### 12.2 有限步与计算资格保持原范围

当前 NodeInputs 的 delta≥1e−8、有限 atom 上限、有限根域、既定 residual/工作预算都保持不变。没有用本稿的 h→0 理论自动放松这些门，也没有把原固定两期八事件模型改成 diffusion。连续 BSDE 的适定性不会给 binary64 迭代、P160 包围或 finite native 菜单增加未经执行的资格。

同样，本稿的连续比较允许任意固定有限 β，因为(8)给全局 Lipschitz 性；它不证明原有限步 F_h 在全部 continuation 域序单调。后者仍须逐域核其边际权重，例如原稿 βB≤1 的充分门。不能把连续定理倒用成离散数值门已通过。

未来若实现本对偶，至少须单独冻结：β=0 分支、闭球准入、原共同 σ/噪声维度、公共可预测 ν 的来源、与原物理成本区别的 k 罚项、时间归一化和有限 horizon、终值/driver 的真实输入身份。若使用计算近似，还需相同目标上的数值误差及统计误差界；不能把数学 Novikov/比较证明冒充机器执行或模型校准结果。

### 12.3 本稿实际新增的闭合范围

本稿填补的是原扩散稿 §6.1 中“固定策略连续递归候选”的数学定义缺口：B1–B4 下唯一 S²×H² 解，以及 bounded 数据下(44)的完整风险对偶表示。它不填补受控状态充分性、实际 law 学习、全局模型训练、无限 horizon、PDE 全局收敛、反射控制游戏或旧 finite-step 半群缺口。

## 13. Primary 文献核对与本稿独立证明的范围

**[PP90]** E. Pardoux and S. G. Peng, “Adapted solution of a backward stochastic differential equation”, Systems & Control Letters 14(1), 55–61 (1990), DOI <https://doi.org/10.1016/0167-6911(90)90082-6>。从 Pardoux 本人出版目录进入其原始 7 页 PDF：<https://www.i2m.univ-amu.fr/perso/etienne.pardoux/_media/papeng1.pdf>。全文 7 页已查看，重点核对 Theorem 3.1 及证明。其附加扩散偏移取0、正向漂移取 A+c+fβ 后与本问题对应；本稿另以(18)–(21)给有限 T 的专门构造。

**[EKPQ97]** N. El Karoui, S. Peng and M. C. Quenez, “Backward stochastic differential equations in finance”, Mathematical Finance 7(1), 1–71 (1997), DOI <https://doi.org/10.1111/1467-9965.00022>；原文 PDF 阅读副本 <https://idengyf.github.io/teaching/KPQ.pdf>。已核对 §2.1 的标准数据、Theorem 2.1/估计/不动点证明，§2.2 的 Theorem 2.2 比较证明，Proposition 2.5 的停止时间 flow，以及 Proposition 3.1 的取得型优化原理。没有把整个 71 页或其中控制游戏扩展声称为本稿已完成的证明。

本稿(21)、(25)、(37)的常数和过程空间逐步给出；外文资料仅核对一般理论接口，不替本具体目标承担未列出的前件。文献 PDF/截图不复制进交付包，包中只保存链接、书目信息、读取范围与简短核对说明。

SYMBOLIC_PEER_NOTE_ZH.md 保留 initial_actual_peer 的窄符号意见：仅核换测度符号、(35)的尾积分及 bounded V 能量思路，0新读取/数值/H；它不是对本完整正文的独立审阅或任何执行资格。
