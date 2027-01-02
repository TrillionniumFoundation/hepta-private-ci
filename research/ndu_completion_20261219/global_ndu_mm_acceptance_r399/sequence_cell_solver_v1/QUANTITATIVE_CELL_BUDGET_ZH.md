# 全局 NDU 序列控制的定量收敛与有限预算

## 1. 结果与源码

对当前自适应二次坐标求解器，完整子单元的几何误差至多为父单元的 \(5/6\)。由此可给出目标精度所需完整单元数的显式上界；逐轴深度界进一步给出更紧的可计算预算。

对冻结的隐藏信息 H 问题，\(\varepsilon=1/20\) 时至多需要 **7 个完整单元、467 次受限算术调用**。该路径上受检的已约分 Fraction 分子、分母 bit length 至多 **26**。这些是事前数学上界；冻结 S07 的 max_cells=127、三单元/223 次检查，以及七例总计 937 次检查均保持原样。

本结论接合本目录 [sequence_cell_control.py](source/sequence_cell_control.py)、[sequence_information.py](source/sequence_information.py)、[finite_terminal_control.py](source/finite_terminal_control.py) 与 [原资源合同](METHOD_AND_RESOURCE_CONTRACT.md)。完整源码包为 Git blob e0c1364fd4faac8f61e698229c6d42def7d9a8ee。已有二次表示、序列动态规划及定性终止证明包为 41fa8d5a6f3d7cf1fdc6f11be5d6aff28e3bcc93；新增结论是收缩率、有限预算和固定 H 位宽界。

## 2. 固定全局目标

令 \(\Pi\) 为源码承认的显式有限树上的合法纯信息策略类。设净终值 \(Y_\pi\in[L,U]\)，\(D=U-L\)，\(\delta>0,\beta>0\)，并记 \(\mu_\pi=\mathbb EY_\pi,v_\pi=\operatorname{Var}(Y_\pi)\)。目标为

\[
V=\max_{\pi\in\Pi}J(\pi),\qquad
J(\pi)=\mu_\pi-\beta\delta\left(\sqrt{1+v_\pi/\delta}-1\right).
\]

取已准入的 \(\ell\ge\sqrt{1+v_\pi/\delta}\)，令 \(a=\beta/(2\ell),b=\beta/2\)。精确二次代理为

\[
F(\pi;m,\lambda)=\beta\delta+
\mathbb E[(1+2\lambda m)Y_\pi-\lambda Y_\pi^2]
-\lambda(m^2+\delta)-\frac{\beta^2\delta}{4\lambda}.
\]

写 \(\lambda_\pi^\star=\beta\sqrt\delta/(2\sqrt{\delta+v_\pi})\)，已有恒等式给出

\[
J(\pi)-F(\pi;m,\lambda)
=\lambda(m-\mu_\pi)^2+
\frac{\delta+v_\pi}{\lambda}(\lambda-\lambda_\pi^\star)^2.
\]

因此 \(F\le J\)，且 \(V=\max_{m\in[L,U],\lambda\in[a,b]}H(m,\lambda)\)，其中
\(H(m,\lambda)=\max_{\pi\in\Pi}F(\pi;m,\lambda)\)。固定坐标的内层按原完美回忆信息集做精确序列动态规划，保留完整终值风险和原策略可行性。

## 3. 完整覆盖的不变量

单元 \(c\) 的中心为 \((m_c,\lambda_c)\)，半径为 \(r_m,r_\lambda\)。令

\[
C_0=\delta+D^2/4,\quad M_c=\lambda_c r_m^2,\quad
R_c=C_0r_\lambda^2/\lambda_c,\quad E_c=M_c+R_c.
\]

利用 \(v_\pi\le D^2/4\)，最优接触点位于该单元的策略满足 \(J(\pi)\le H_c+E_c\)。源码用已完成中心值提升全局下界 \(B\)，用支持上界、父上界和 \(H_c+E_c\) 的最小值作为该单元上界 \(U_c\)。对当前完整活动划分 \(\mathcal A\)：

\[
B\le V\le Q=\max_{c\in\mathcal A}U_c.
\]

两个子单元均完成后才替换父单元。第一子单元可以提升 \(B\)，但其完成不提前删除父覆盖；局部 \(U_c<B\) 仍是合法的局部上界。

若 \(Q-B>\varepsilon\)，被选最大上界叶满足

\[
\varepsilon<U_c-B\le H_c+E_c-B\le E_c,
\]

因为每个完整叶的 \(H_c\) 已进入全局下界候选。这把几何误差连接到实际全局停止规则。

## 4. 统一收缩率

当 \(M\ge R\) 时，源码二分均值轴，子单元满足
\[
E_{\rm child}=M/4+R\le(5/8)(M+R).
\]

当 \(R>M\) 时，源码二分风险率轴。令 \(x=\lambda_{\rm child}/\lambda_c\)。父区间下端严格为正，所以 \(1/2<x<3/2\)，且
\[
E_{\rm child}=xM+R/(4x).
\]

令 \(t=M/R\in[0,1]\)。函数 \((tx+1/(4x))/(1+t)\) 关于 \(x>0\) 凸。在区间两端的值分别为 \(1/2\) 与 \((3t/2+1/6)/(1+t)\le5/6\)。故任意一次分裂都有

\[
\boxed{E_{\rm child}\le(5/6)E_{\rm parent}}.
\]

深度 \(h\) 的单元因此满足 \(E_h\le(5/6)^hE_0\)。支持上界和父上界裁剪只会进一步降低实际上界。

## 5. 两个事前单元数界

对 \(\varepsilon>0\)，令
\[
d=\min\{j\in\mathbb N_0:(5/6)^jE_0\le\varepsilon\}.
\]
深度 \(d\) 的单元不再满足继续被选分裂的必要条件 \(E>\varepsilon\)，故完整单元总数——包括根、已退休父节点和每次两名子节点——至多
\[
\boxed{P_{\rm contraction}\le2^{d+1}-1}.
\]

还可定义 \(W=b-a\) 以及
\[
A_m=bD^2/4,\qquad A_\lambda=C_0W^2/(4a).
\]
沿路径分别经过 \(h,r\) 次均值与风险率二分后，
\(M\le A_m4^{-h},R\le A_\lambda4^{-r}\)。

令 \(k_m,k_\lambda\) 分别为使 \(A_i4^{-k_i}\le\varepsilon/2\) 的最小非负整数；\(A_i=0\) 时取零。继续分裂时被选轴的误差项严格大于 \(\varepsilon/2\)，因此该轴深度达到 \(k_i\) 后不会再被分裂，得
\[
\boxed{P_{\rm axes}\le2^{k_m+k_\lambda+1}-1}.
\]

可以取两个有效上界的较小者。最小整数均可用有理数乘法或除以 4 确定，无须增加平方根或策略枚举。保证达到精度要求固定策略类、完整精确内层及足够的单元、算术和物理资源。实现的 127 单元上限可直接与上述充分界比较；当资源先耗尽时，原 CELL_BUDGET_LIMIT 及粗上下界语义继续有效。零容差无一般有限终止保证；\(\beta=0\) 和退化支持使用原独立分支。

## 6. H 问题的具体预算

H 树的根以 \(1/3,2/3\) 到两个共享信息标签的节点；左分支的 left/right 终值为 \(0,-2\)，右分支按 right/left 存储的终值为 \(0,-1\)。该问题有 7 个节点、4 个终端、6 条边、2 个信息类和 4 个序列；恢复任一合法纯策略时有 3 个非零 realization。

固定参数为
\[
[L,U]=[-2,0],\quad\beta=1/4,\quad\delta=1,\quad\ell=3/2,
\quad a=1/12,\quad b=1/8,\quad W=1/24.
\]
取 \(\varepsilon=1/20\)，得到 \(A_m=1/8,A_\lambda=1/96\)。因为
\[
1/32>1/40,\qquad1/128\le1/40,\qquad1/96<1/40,
\]
所以 \(k_m=2,k_\lambda=0\)，从而 \(P\le7\)。风险率区间保持原区间，其中心始终为 \(5/48\)。

原资源公式
\[
18+T+3E_{\rm edges}+P(32+6T+G)+\sum_{j=1}^P R_j
\]
在此取 \(T=4,E_{\rm edges}=6,G=2,R_j=3\)，化为
\[
\boxed{\text{checked calls}=40+61P\le467}.
\]
其中 \(R_j\) 计数策略恢复时的三个非零 realization 加法。该统计针对 Arithmetic.checked，排序、比较、Python 分配、序列化与系统 I/O 仍按各自实际运行观测处理。

根误差 \(E_0=9/80\) 的统一收缩界给 \(d=5,P\le63\)，逐轴界将这一事前预算改进为 7。冻结 S07 的三单元结论与 \(11/320<1/20\) 的 gap 保持不变；更早停止与七单元最坏界完全一致。

## 7. H 专用位宽界

均值深度 \(h\le2\)，风险率恒 \(5/48\)。取
\[
Q_h=64\cdot3\cdot48\cdot5\cdot4^h,\qquad Q_{\max}=737280.
\]

逐算术核查覆盖准入、chance 传播、坐标、代理值、序列系数、策略恢复、几何界和全局 snapshot。所有普通已约分结果的分母整除相应 \(Q_h\)。其中必须保留的中间量包括
\(r_\lambda^2=1/2304\)、\(C_0/\lambda_c=96/5\)、\(R_c=1/120\)；它们同样在该共同分母界内。

在 \(m\in[-2,0]\) 下，
\[
1+2\lambda m\in[7/12,1],\quad
(1+2\lambda m)y-\lambda y^2\in[-29/12,0].
\]
普通受检值的绝对值统一不超过 32，snapshot 差值可保守界为 64。不同深度的分母均整除同一个 \(Q_{\max}\)，因此相减后无需乘积分母界：

\[
|\mathrm{numerator}|\le64Q_{\max}=47185920<2^{26},
\quad \mathrm{denominator}\le737280<2^{20}.
\]

故本固定 H 路径的受检 Fraction 分子、分母 bit length 至多 26，严格位于原 256-bit 门内。该命题指约分后的受检结果；Fraction 临时整数、比较交叉乘积和对象内存不由这条结果位宽界代替。完整逐算术分母表见[独立审稿](QUANTITATIVE_CONVERGENCE_PEER_ZH.md)和原字包。

## 8. 接入训练、推理与 HIA

本补充为全局 NDU 输出控制提供可预估的求解预算。encoder 的状态、允许的生成/继续/停止动作、观察信息和真实净终值先固定为同一个控制问题，内层保持信息一致的序列动态规划，外层保持全局终值 NDU 的预承诺目标。求解 gap 可作为已有训练/推理合同中的明确优化误差项。

权重或 encoder 更新导致分布、状态或成本变化时，应重新接合模型误差和终值标定。这里的有限控制误差、实际模型误差与费用误差分别有可检查的对象，便于定位下一步需要改进的训练或推理环节。

HIA 可以实现相同的序列归约、受限算术、单元管理与可恢复执行接口。显式的单元数、调用数和位宽界提供了原生后端的具体目标；原生程序对同一冻结输入的输出与完整终态仍需实际对照。本文未修改七例源码或其冻结运行计划。
