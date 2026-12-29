## 7. 系数与 jet 误差如何进入局部 value / policy regret

这一节比较同一状态、同一物理控制集 Q 上的两个函数。先给严格的函数误差，再谈策略；不以“网络误差小”代替具体受控核、成本和导数误差。

### 7.1 展开系数的直接界

设 \(U_Q\ge\sup_{u\in Q}\|u\|\)，两组系数分别为
\((\kappa_0,\ell,R,a,G)\) 与带波浪的量，\(\beta\) 相同。若
\(|\delta\kappa_0|\le e_0,\|\delta\ell\|\le e_\ell,
\|\delta R\|_{\rm op}\le e_R,\|\delta a\|\le e_a,
\|\delta G\|_{\rm op}\le e_G\)，则

\[
\sup_Q|\mathcal H-\widetilde{\mathcal H}|
\le e_0+U_Qe_\ell+\tfrac12U_Q^2e_R
+\beta(e_a+U_Qe_G)=:\varepsilon_{\rm coef}.
\tag{31}
\]

使用的是 \(x\mapsto\sqrt{1+\|x\|^2}\) 的全局 1-Lipschitz 性。若 \(\beta\) 自身也有误差，须另加
\(|\beta-\widetilde\beta|\sup_Q(\sqrt{1+\|\widetilde a+\widetilde Gu\|^2}-1)\)，
或给等价的明确上界。改变真实偏好参数则是目标变化；仅作为一个已声明的近似参数误差时才属于这条估计。

曲率也须承受系数误差。例如 \(\widetilde R\succeq\widetilde m I\) 且 \(\|R-\widetilde R\|_{\rm op}\le e_R\)，只可取 \(m_H\le\widetilde m-e_R\)，并要求它严格为正。需要风险曲率补偿时，应按 (13) 对每个量作外包围，不能从某个近似 R 的正定标签推断真实强凸。

### 7.2 由真实 jet 差得到 Hamiltonian 差

现在固定同一 \(b,\sigma,c,\rho,\lambda,\beta,Q\)，仅比较 jet。定义

\[
\begin{gathered}
|v-\widetilde v|\le e_v,\quad
\|p-\widetilde p\|\le e_p,\quad
\|H-\widetilde H\|_{\rm op}\le e_H,\\
B_Q\ge\sup_Q\|b(u)\|,\quad
\Sigma_o\ge\sup_Q\|\sigma(u)\|_{\rm op},\quad
\Sigma_F\ge\sup_Q\|\sigma(u)\|_F.
\end{gathered}
\tag{32}
\]

则

\[
\sup_Q|\mathcal H[v,p,H]-\mathcal H[\widetilde v,\widetilde p,\widetilde H]|
\le (B_Q+\beta\Sigma_o)e_p
+\tfrac12\Sigma_F^2e_H+(\rho+\lambda)e_v
=:\varepsilon_{\rm jet}.
\tag{33}
\]

证明：漂移项 Cauchy–Schwarz；扩散项用
\(|\operatorname{tr}(\sigma\sigma^\top\delta H)|\le\|\delta H\|_{\rm op}\operatorname{tr}(\sigma\sigma^\top)\)；风险项用其对 \(\sigma^\top p\) 的 Lipschitz 常数 \(\beta\)；反应项用 \(|\mathcal A'|\le\rho+\lambda\)。若成本仅有近似，还需加 \(\sup_Q|c-\widetilde c|\)；若物理漂移、扩散本身近似，也须显式通过 (31) 或重新展开计入，不能默认固定。

可用的粗界包括 \(B_Q\le\|b_0\|+\|B\|_{\rm op}U_Q\)、
\(\Sigma_F\le\|\sigma_0\|_F+S_FU_Q\)，其中
\(S_F=(\sum_i\|S_i\|_F^2)^{1/2}\)，且 \(\Sigma_o\le\Sigma_F\)。这些常数的输入仍须真实绑定。

### 7.3 值误差与策略损失

若 \(\sup_Q|\mathcal H-\widetilde{\mathcal H}|\le\varepsilon\)，则

\[
|\max_Q\mathcal H-\max_Q\widetilde{\mathcal H}|\le\varepsilon.
\tag{34}
\]

若候选 \(\widehat u\in Q\) 对近似 Hamiltonian 满足
\(\max_Q\widetilde{\mathcal H}-\widetilde{\mathcal H}(\widehat u)\le\delta_{\rm solve}\)，则

\[
\max_Q\mathcal H-\mathcal H(\widehat u)
\le2\varepsilon+\delta_{\rm solve}.
\tag{35}
\]

证明是在真最大点和候选点各用一次函数误差，再加近似求解误差。更精细地，令 \(e(u)=\mathcal H(u)-\widetilde{\mathcal H}(u)\)，右端可改为
\(\sup_Qe-\inf_Qe+\delta_{\rm solve}\)。因此与控制无关的常数误差，例如只改变 \(-\mathcal A(v)\)，在局部动作排序中完全消掉；它仍影响完整值或 PDE residual。不能把局部排序所需误差和价值函数误差混成一个概念。

对某个实际 baseline \(u_b\in Q\)，若
\(\widetilde{\mathcal H}(\widehat u)-\widetilde{\mathcal H}(u_b)>2\varepsilon\)，则真 Hamiltonian 严格改善。该门只是充分条件；不要求也不允许查看 heldout 后调阈值。若所有比较只是网络自行输出的 jet、没有真 jet 误差，(35) 仍是条件结论，不是已观测的真实收益。

若真问题有 (12)，还得

\[
\|\widehat u-u_*\|^2
\le \frac{2(2\varepsilon+\delta_{\rm solve})}{m_H}.
\tag{36}
\]

### 7.4 梯度误差给更直接的最优策略距离

设 \(P_Q\ge\max(\|p\|,\|\widetilde p\|)\)。对固定物理输入，沿控制方向的梯度误差可取

\[
\varepsilon_g\le
\left[\|B\|_{\rm op}+\beta S_F(1+P_Q\Sigma_o)\right]e_p
+S_F\Sigma_Fe_H.
\tag{37}
\]

推导如下。\(\nabla_u\mathcal H\) 的扩散部分第 i 项为
\(\langle S_i,H\sigma(u)\rangle_F\)，H 差给 \(S_F\Sigma_Fe_H\)。风险部分是
\(-\beta G^\top\psi(x)\)，\(\psi(x)=x/\sqrt{1+\|x\|^2}\)，满足
\(\|\psi\|\le1,\|D\psi\|\le1\)。有
\(\|G-\widetilde G\|\le S_Fe_p\)、
\(\|\widetilde G\|\le S_FP_Q\)、
\(\|x-\widetilde x\|\le\Sigma_oe_p\)，代入三角不等式即得。v 不出现，因为 \(\mathcal A(v)\) 对 u 是常数；若成本梯度近似，须再加其明确误差。

若两个问题在同一 Q 上分别取到最小点 \(u_*,\widetilde u_*\)，真 F 有强凸下界 \(m_H\)，且控制梯度差在 Q 上不超过 \(\varepsilon_g\)，则两边的最优变分不等式与真梯度强单调性给

\[
\|u_*-\widetilde u_*\|\le\varepsilon_g/m_H.
\tag{38}
\]

例如令 \(d=\widetilde u_*-u_*\)。有
\(m_H\|d\|^2\le\nabla F(\widetilde u_*)\cdot d\)，而
\(\nabla\widetilde F(\widetilde u_*)\cdot d\le0\)，故只剩梯度差。没有额外因子 2。该论证不要求内点，也不提供 active-set 交界处的经典导数。

如果 Q 随状态/encoder 参数改变，(34)–(38) 不能原样使用；须绑定可行集合映射、边界与必要乘子项。即使两个目标逐点完全相同，将 \([0,1]\) 改为 \(\{0\}\) 对 \(F=u^2/2-u\) 也会改变最优值，而函数误差仍为零。当前局部方案必须先冻结同一个真实菜单。

## 8. 从局部控制缺口到 finite-T：额外条件下的推论

本节不声称已证明任意新 PDE 的存在、比较、DPP 或全局反馈最优。只给一个可直接审查的充分验证命题，和局部冻结 jet 分开。

假定：整个可达域上有同一真实模型的有界 \(C^{1,2}\) 候选 \(V\)，已满足对应 HJB 及终端条件；受控 SDE、公共可预测反馈 \(\pi\) 及成本满足原稿中的可解性/可积性条件，固定策略 BSDE 有定义；Itô 公式可用，所有下列局部化极限合法。\(\rho>\lambda\ge0,\beta\) 有界固定；为方便给确定上界，取有界终值、成本、V 及有界 Hamiltonian 残差。不能从单个状态的 (12) 或一个 SOCP 的成功标签推得这些全域前件。

在这些前件下，下面的计算先给 V 对固定策略值的验证上界。要进一步认定 V 就是控制最优值，还须有可测的最大选择器及其可解、可允许的闭环 SDE，或使缺口趋零的一列允许策略。单点唯一 argmax 不自动提供这些全域性质。本文也不通过 SOCP 改写就交换风险对偶中的全局 sup/inf；任何 Isaacs 或局部极小极大结论必须另核其前件。

### 8.1 没有 STOP，或两策略同终止面

令真控制缺口

\[
\delta_\pi(t,z)=\sup_{u\in Q(t,z)}\mathcal H[V](u)-\mathcal H[V](\pi(t,z))\ge0.
\tag{39}
\]

沿该策略的真实状态轨道，置 \(U_t=V(t,Z_t^\pi)\)、
\(Q_t^U=\sigma(\pi_t)^\top D V(t,Z_t^\pi)\)。HJB 与 Itô 给

\[
dU_t=[\mathcal A(U_t)+c(\pi_t)+f_\beta(Q_t^U)-\delta_\pi(t,Z_t^\pi)]dt+Q_t^U dW_t.
\tag{40}
\]

该策略自己的递归值 \(Y^\pi\) 满足同一终值下
\(dY^\pi=[\mathcal A(Y^\pi)+c(\pi)+f_\beta(Q^\pi)]dt+Q^\pi dW\)。
平均偏导记 \(a_t\in[\rho-\lambda,\rho+\lambda]\)、\(\|b_t\|\le\beta\)。差值 \(D_t=U_t-Y_t^\pi\) 满足

\[
dD_t=(a_tD_t+b_t\cdot(Q_t^U-Q_t^\pi)-\delta_\pi)dt
+(Q_t^U-Q_t^\pi)dW_t.
\tag{41}
\]

按父稿约定，\(dP^\nu/dP=\mathcal E(\int\nu dW)_T\)、
\(W^\nu=W-\int\nu dt\)。在这里取 **\(\nu=-b\)** 才消去交叉项。它是有界、可预测的，指数为真鞅。不能只由等价测度宣称 \(H^2(P)\subset H^2(P^{-b})\)；在当前有界数据下，按父稿用 stopped Itô 能量估计分别建立新测度下的平方可积性，再使随机积分取条件期望为零。

积分因子给

\[
D_t=E^{-b}_t\!\left[
e^{-\int_t^T a_sds}D_T+
\int_t^T e^{-\int_t^s a_rdr}\delta_\pi(s,Z_s^\pi)ds\right].
\tag{42}
\]

同终值时 \(D_T=0\)。若 \(0\le\delta_\pi(s,z)\le e(s)\) 在实际可达域上一致成立，则

\[
0\le V(t,z)-Y_t^\pi
\le\int_t^T e^{-(\rho-\lambda)(s-t)}e(s)ds.
\tag{43}
\]

若 \(e(s)\le\bar e\)，右端是
\(\bar e[1-e^{-(\rho-\lambda)(T-t)}]/(\rho-\lambda)\)。终值偏差绝对值不超过 \(e_T\) 时再加 \(e^{-(\rho-\lambda)(T-t)}e_T\)。局部 (35) 只有在真 jet 误差及求解误差对整个相关可达域、动作集及时间一致成立时，才能提供这里的 \(e(s)\)。

### 8.2 有 STOP 时还要计 stopping 错误

障碍方程采用
\(\max\{G-V,V_t+\sup_u\mathcal H[V](u)\}=0\)，故 \(V\ge G\) 且
\(V_t+\sup\mathcal H\le0\)。若策略继续运行，正确的总运行缺口是

\[
\delta_{\rm total}
=\big(\sup_u\mathcal H[V](u)-\mathcal H[V](\pi)\big)
-\big(V_t+\sup_u\mathcal H[V](u)\big)\ge0.
\tag{44}
\]

第一项是本地动作求解误差；第二项是在停止区错误继续时的障碍余项。实际选择 \(\tau\le T\) 停止时，终端项为 \(V(\tau,Z_\tau)-G(\tau,Z_\tau)\ge0\)，即错误过早停止的缺口。式 (42) 的 T 换成 \(\tau\)、\(\delta_\pi\) 换成 \(\delta_{\rm total}\)，并保留该终端项，才是完整条件界。

仅当策略在继续区运行，并在 \(V=G\) 的接触面停止（或上述两个额外误差另有界），才能只累计 (39)。局部 action KKT 再准确，也不能控制任意错误 STOP。对不光滑障碍解还须另有适用的验证/广义 Itô 结论；本文没有证明反射 BSDE 控制游戏的全局解，也不靠 smooth jet 的逐点存在跳过这个问题。

## 9. 跨模态 covariance 的严格反例及不可省略的前件

### 9.1 删除交叉项会改变最优资源配置

取两维状态、一个共同噪声、一个控制，固定

\[
p=(1,-1)^\top,\quad
H=\begin{pmatrix}-1&1\\1&-1\end{pmatrix}\preceq0,\quad
\sigma(u)=u(1,1)^\top,\quad
b(u)=(\ell_0u,0)^\top,\quad c(u)=ku^2/2,
\tag{45}
\]

其中 \(\ell_0,k,\beta>0\)，\(Q=[0,U]\)，\(0<\ell_0/k<U\)。真实 covariance 是
\(u^2\begin{pmatrix}1&1\\1&1\end{pmatrix}\)。由于 \(H(1,1)^\top=0\)、\(\sigma(u)^\top p=0\)，真实目标（忽略共同常数）恰为

\[
\mathcal H_{\rm true}(u)=\ell_0u-ku^2/2,
\qquad u_*=\ell_0/k.
\tag{46}
\]

若错误地删除 covariance 非对角项，替换成 \(u^2I\)，目标变成

\[
\mathcal H_{\rm diagonal}(u)=\ell_0u-(k/2+1)u^2
-\beta(\sqrt{1+2u^2}-1).
\tag{47}
\]

它在 0 的导数是 \(\ell_0>0\)，在 \(u_*\) 的导数是
\(-2u_*-2\beta u_*/\sqrt{1+2u_*^2}<0\)，且严格凹，所以错误最优点严格落在 \((0,u_*)\)。这不是数值精度问题，而是用另一个噪声模型替换了真实模型；即使真实 H 负半定、K 正定、费用非负，错误仍发生。

此例只要求一个可实现的局部 jet，例如局部二次函数给 (45) 的 p/H；不借它宣称某个全域有界价值函数已获解。共用噪声的抵消、完整协方差进入 Hessian 扩散项以及进入风险项，两处都不能删。

### 9.2 不可借用的捷径

1. **非凸 KKT**：第 4 节的 \(-u^2/2\) 反例说明没有凸性就不能以驻点拒绝所有其他动作。
2. **删互补余项**：第 6 节零驻点残差、正 gap 的例子说明只报 residual norm 不足。
3. **混淆菜单**：第 7 节同目标、不同 Q 的例子说明真实资源/动作边界不属于可以忽略的数值误差。
4. **只解 action，不解 STOP**：即便唯一可继续动作每次都精确最优，任意选择错误停止时刻仍会产生终端 gap；第 8 节的额外项不能删。
5. **Merton 公式**：这里既有 \(\sigma(u)\) 的控制依赖、完整 H 项、非二次风险和资源边界，又有固定费用单位。通常的驻点式是 (16) 的非线性方程。只有在另外证明 \(\beta=0\)、约束不活跃且 R 可逆等特殊条件后，才有 \(u=R^{-1}\ell\)；它仍不是把某个模态 covariance 直接代入 \(\Sigma^{-1}\mu\)。
6. **代理 jet 自我抬高**：若真实 law、真实 Y、动作轨迹、费用和时钟都固定，仅给报告头加参数 \(v_\theta=v_0+\theta\)，则真实 J 对该参数的导数为零。网络报告的 Hamiltonian/价值改变不能代替真实受控核与 reward 标定，尤其不能把可学习 z/α 自由提高称为生成质量提高。

## 10. 面向 HIA 的最小算子和数据接口

### 10.1 现有源能证明什么

本包只读继承的原件为：

| 原件 | 精确 SHA256 | 本次使用范围 |
|---|---|---|
| `authority/node_owner.py`，14975 B | `06a0c724e77d375cf6994d406bb54adab99a0e4b3706b413b0a003397997b0da` | 已有 caller meter、失败前缀、同 owner 实际记录及 native 返回后保留 |
| `authority/node_identity.py`，7230 B | `61fa33da42d139384bc694396f3a895fc75d7bb74d2ee54e85ef1ccbe38efb7e` | 原 ordered p/Y、公共 context、参数/clock/source 身份及固定域门 |

原 `NodeOwner` 接受 caller 已有的 `charge/checkpoint/reject` 端口，不创建新 EpisodeCounter；它把 actual forward 的原始输入、原生返回和保留记录形成内容身份。`PublicContext` 要求公共 history、真实 action/clock/parameter/law bytes，且明确“不在此证明上游预测等于真实环境”。新接口须继承这些语义，不能只传一个自报 fixture 名称。

原源还明确使用 host `math.sqrt` 构造风险尺度，标记 `native_transcendentals=False`；原输入有 \(10^{-8}\le\Delta\le10^6\)、\(0\le\lambda<\rho\)、\(\beta M\le1\)、非正 k、完整 p/Y 和质量门。本文的连续 Hamiltonian 不能删除这些旧入口门，也不能把单独的本地极限推导升级为该有限步接口已支持 \(\Delta\downarrow0\)。

原有限 FP64 residual/slope/scaling/division 叶与同次 forward/Torch 接线已存在其各自 actual；这些实际资格不包含本节的矩阵组装、平方根包围、凸性检查、投影或 SOCP 求解。这里不改变官方或 issued profile，不发明新 opcode/编译 API，不把 C/Python/libm 实现冒称 HIA 原生。

### 10.2 一个有内容身份的 frozen-jet packet

建议独立命名 `FrozenPortfolioJetV1`，不是覆盖 `NodeInputs`。输入至少包括：

| 类别 | 必要字段与约束 |
|---|---|
| 维数/布局 | 固定 n/r/m/k，row-major 完整矩阵；所有 shape 与长度先 checked；噪声列、动作列及资源行有稳定语义 |
| 物理上下文 | 公共状态或 belief、剩余预算、物理 clock、action menu、law/σ 的来源、固定费用与偏好 profile；预测 law 的角色单列 |
| jet | 原 v/p/H 完整 words 或精确值、实际产生者/source/parameter snapshot/同次 forward 身份；对真目标的误差界及适用状态范围单列 |
| 动力学/费用 | 原 b0/B/σ0/S/c0/dc/K，A/resource-b；实际单位；原始与对称/因子化等派生表示都保留 |
| 数值语义 | 声明 binary64 原算序或精确/区间路径、MXCSR/rounding、完整有限输入域、溢出/NaN/Inf 拒绝；原语资格来源明确 |
| 优化范围 | Q 非空紧性的依据，真实可行性、局部凸性或强凸下界的证明/包围，误差阈值，预先固定的动作维数和工作/内存/次数帽 |

若只保上述实数 scalar fields 的完整 dense 数值，其个数为

\[
n^2+m^2+nm+(m+1)nr+km+2n+m+k+5.
\tag{48}
\]

最后 5 是 v、c0、ρ、λ、β；schema、上下文、误差界和产物不在此计数内。该公式是部署前内存/扫描计费的来源，不是已批准的某个尺寸帽。未来具体入口必须先冻结这些帽；维数乘加一旦溢出就拒绝。

### 10.3 算子边界与实现次序

最小后继分三段，均用同一私有工作账户：

1. **admit/assemble**：先核来源、shape、单位、Q 与 jet；对完整扫描、拷贝和系数组装前置收费，再按 (5) 保留 M/R/ℓ/a/G/κ0 及其输入身份。每个乘加保留明确算序和非有限拒绝。对称性或因子误差要记录，不能无声“修正”。
2. **evaluate/solve**：固定 packet 后评估 F、梯度，必要时 Hessian；SOCP/投影迭代的每次调用、真实工作和未完成前缀另记。它是新求解器资格范围，不复用旧 scalar leaf 的通过标签。必须原始 primal/dual 数据齐全，不能仅输出 success。
3. **verify/publish**：独立重建可行性、曲率及 (21)/(24)/(28) 中实际用到的上界，保原始输出和首次失败后才允许发布动作。预算耗尽、非有限、未知求解状态或后置 checkpoint 失败时不发布、无 fallback，保留已发生费用和原始结果。

需要的数值原语包括 checked 矩阵/向量读写、带既定顺序的乘加、范数/平方根、正数除法、对称二次型、因子或线性系统误差界及约束支持问题。现有直接 division 叶可在其原 input/ABI/MXCSR 域内作为单个算子候选；本包未声称整个数组路径已经 qualified。风险 norm 可用稳定 `hypot`/scaled sum 设计，但那将是新算序，须另给范围及误差，不是假称既有 HIA `hypot` 支持。

\(-\mathcal A(v)\) 在 u 上恒定，动作 argmax 可携带已绑定的该常数而不重复求 logcosh；完整 Hamiltonian 值/PDE residual 仍需要它的真实值或误差包围。原 residual-first→slope/division/VJP 的调用门不得为了此优化被融合或提前调用。

实数上 (4) 与 (5)–(8) 完全相等；binary64 下“先组成 σ，再做 trace”和“先展开 M/R，再做二次型”一般不逐 word 相同。后继必须二选一声明算序并给对应误差，或保留两种原路径及差异；不能把实数展开证明冒充重排浮点运算的逐字等价。正定性、对偶球可行性、gap 下上端均按 outward 算术处理，原有 NaN/subnormal/overflow/MXCSR 边界继续生效。

本稿没有新增 executable owner，没有给任何未来求解结果预填 accepted，也没有发起上述段落的执行。完整次数字段在真实新菜单冻结前不伪造；结构单位和物理 CPU/clock 消耗仍是两个不同的量。

## 11. 最小后继范围与原结果保护

可先实现 **只评估不选动作** 的新冻结 packet→系数/目标/梯度接口，保存同次输入和误差；再做一个有限新菜单核对 β=0 QP、β>0 SOCP、边界/退化/完整 covariance 和实际 primal/dual 残差。在完成新入口的源、输入、预算及原始输出保留核验之前，所有案例仍是 SOURCE_ONLY。

后继的必要拒绝/比较设计包括：shape 或单位错配；隐藏状态冒作公共 jet；预测 σ 被标成真实 law；删除 off-diagonal 的 (45)–(47)；同输入但不同 Q；R 不凸却只检查 KKT；互补 slack 非零而误报 residual zero；rank-deficient R 的非法 inverse；SOC 球微小不可行；未包围的浮点因子误差；超过同 episode 工作帽或 callback/checkpoint 失败后发布。这些是数学与接口设计，没有新增一次已通过的测试。

历史离散 NDU、HIA 三叶/division/桥、Torch 和 shared encoder 负实验的源和 actual 全部保持原状。当前结论只是：**在固定真实 jet、物理模型、同一个紧凸资源集及明确曲率条件下，多输出瞬时控制有精确 SOCP/退化 QP 表达，并有可复核的局部误差界。** 它没有闭合真实 jet 标定、全局 PDE、反射控制游戏或端到端训练收益。

## 12. 来源与独立核对

- **[R1]** S. Boyd and L. Vandenberghe, *Convex Optimization*, Cambridge University Press, 2004，作者官方全文：<https://web.stanford.edu/~boyd/cvxbook/bv_cvxbook.pdf>。本次定向读取 §4.4.2（SOCP / QCQP 关系，书页 156，PDF 页 169）、§5.2.3（affine 约束 refined Slater，书页 226–227，PDF 页 239–240）及 §5.5.3（KKT，书页 243–244，PDF 页 256–257）。这里没有把该书的金融示例作为本模型假设；本稿的 Hamiltonian 系数、完整 covariance 反例、残差系数、jet 误差和 BSDE 缺口式均逐步在正文推导。
- **[P1]** 本项目不可变父包 `163bfb93fa524fc4bd5c47bb323ec6ebf8503a30`，146967 B，SHA256 `9521dbb45b55a5750b50063db415a48ca3df15515228ac4ae18d301e4966c2a9`。完整父件及选用的 diffusion/STOP/interface/owner 原文随本包保留。
- **[P2]** 本项目不可变父包 `8c7a6f13e6d37813b515a7e8480a8b40b5d33dae`，94475 B，SHA256 `75096c1476eae5a20f789d754a3ea60ff8a6a636c131b3106cb11db326175491`。固定策略 BSDE、风险对偶、Girsanov 约定及 measure-dependent 能量证明全文保留；Pardoux–Peng 与 El Karoui–Peng–Quenez 原始论文来源在该父包中，不把本节条件推论冒作已证明全部 PDE 条件。
- 独立窄同行只作符号核对，确认 (24)、(26)、(29) 的 m convention 与 (17) 的旋转锥系数；它未读取本稿全源、未执行任何数值或 H。原意见全文及范围在 `SYMBOLIC_PEER_NOTE_ZH.md`。

本次发生父本地目录不可用；仅从上述两件 Git immutable 原文恢复，全文与各成员 pins 核对。文本落盘时工具添加的末尾换行经原 whole hash 识别并恢复为精确原字节；这是传输落盘处理，不是旧科学源变化。具体静态核查、来源和零执行范围见本包其余文件。
