# 固定双 bias 的鲁棒像素 PSD 主化

## 0. 状态与结论边界

本稿是新的证明及后继方法合同，未执行新模型、AD、LP/QCQP、SMT、H 或 Git，未生成新方向、半径或候选。固定原训练 512 IDs、96 维顺序、r=1/16、η=5、ε=1/512、八个 t_k=2^{-k}。原目标仍是 uniform-root 参考目标；原五门和同权重四项鲁棒门分别保留。新的约束不能追认为历史实验已测的门。

已完成的保存值独审针对旧选点 7103/k2、8207/k3、9301/k2。其 27 个鲁棒像素违约顶点都有 Δ−Q 的严格负上端；图像线性项 L、剩余 X 均为负。这个观察支持显式控制 Q，但不识别参数 Hessian、AD 错误或新点的全段余项。确切证据是独审 actual_v1 的 EXACT_CHECKS.json，见 SOURCE_BINDINGS.json。后来 k4/k6/k4 的结果不在本次数值复核中。

本稿证明：固定真实上游质量后，可从原 64×32 第二层权重 W、目标和固定质量构造一个对角 PSD 矩阵 T_x，使指定实数图像映射的像素增量不超过 a_x·s+sᵀT_xs/2。T_x 不需要新的 Jacobian 或 AD。把该界转为实际机器/q+ 的保证，仍须认证参考梯度差和机器有限差界；未知者保持 unknown，不能置零。

## 1. 固定质量必须由依赖图证明

原模型参数顺序为 d∈R^64（image_refiner.2.bias）随后 u∈R^32（image_refiner.0.bias）。W=image_refiner.2.weight、V=image_refiner.0.weight 和另十九个参数/缓冲角色保持原 STEP600 身份。[S1,S9,S11] E96BiasEdit 每次核 other(current)==other(original)、两完整 copy 及全21角色；部分失败会 poison，不允许继续候选。源和运行库、teacher、输入、线程、hook、RNG/可观察状态还必须维持原准入合同；两个端点的字节巧合本身不构成全段依赖证明。

|节点或字段|从实际源码得到的依赖|固定双 bias 下的结论|
|---|---|---|
|draft：h、tl、il、image0、p0|encoder、text_head、image_head|均不依赖两个 image-refiner bias|
|ctx0、actor0|h、token0、image0、p0、固定 actor|均固定|
|T 的 pt 和 ctx_t|固定 text_refiner、ctx0；h、token1、image0|均固定|
|T 后 actor1|固定 ctx_t、pt、token1、used/spent、actor|均固定|
|I/TI 图像|固定上下文输入 image_refiner，再加固定 il|随 d,u 改变|
|I 后 actor2、pit|含新 I 图像|可以变化，不能假设其律固定|

这些箭头来自 model.tree/draft/context/features、row_ops.advance_row 和 endpoint_row 的逐历史调用，不从两次保存值反推。[S1,S2,S5] T 更新只改 text_logits/probability/token，不改 state.image；endpoint_row 对 I 与全部 IT 叶要求同一 image_index，并逐次验证相同返回图像字节。TI 的100个实际槽独立保留，不能把批处理代数上的重复上下文当作已证相同的机器输出。

令 Q0=2^52。按初始 p_i、actor0 a_i、T-token t_ij、actor1 c_ij 的实际整数节点计数，定义
\[
 \kappa_{I,i}={p_i a_{i,I}\over Q0^2},\qquad
 \kappa_{TI,ij}={p_i a_{i,T}t_{ij}c_{ij,I}\over Q0^4}.                 \tag{1}
\]
它们非负，M_x=Σ_bκ_xb≤1，b 遍历10个 I 与100个 TI。完整320叶与节点总质量证明 Istop+ΣIT 的像素质量恰为 κ_I，因为 actor2 的合法计数和为 Q0、pit 的计数和也为 Q0。[S6,S7] 该消去无除零问题，零质量分支仍成立。

对任何保持这些固定依赖与完整叶语义的有限机器参数字，(1)完全不变；不是只在已观察两点成立。对应连续映射把这些已核实际 q+ 数作为常系数。actor2/pit 的不连续跳变仍可存在，但其对像素期望的直接分流贡献严格消去。quality、MAC、root CE 的 payoff 不同，不能作同样删项。paired 门逐字核 h/draft、feature0/1、p0/pt/actor0/1、叶表与初始图像，是实际端点的必要交叉核，不替代上述结构与纯执行前提。[S8]

## 2. 一个明确的连续扩展

对输入 x、图像槽 b，取固定物理上下文 c_xb∈R^90、固定 il=ℓ_x、原 bias v0∈R^32 和 d0∈R^64，定义 z_xb=V c_xb+v0。所有保存 F64 字在该定义中按其精确实数值解释。定义
\[
 h_{xb}(\tau)=\tanh(z_{xb}+\tau u),\quad
 y_{xb,j}(\tau)=\sigma\!\left(\ell_{xj}+d_{0j}+\tau d_j+
                    \sum_k W_{jk}h_{xb,k}(\tau)\right),\quad0≤\tau≤1. \tag{2}
\]
这是与逐节点架构相符的指定实数扩展；它不是声明 Torch/NumPy 的返回字等于理想 tanh、sigmoid 或精确仿射运算。可把固定物理上下文锚定为原实际返回字，避免把未改变的 upstream 浮点误差再次计算成参数扰动。该扩展也不等同于原 batched、floating-normalized E96 AD 图。[S1,S2,S4,S12,S13]

令 t_xj 为原 f32 目标精确升值，ω_xj=1+3t_xj、Ω_x=Σ_jω_xj>0，且0≤t≤1。设
\[
 a_{xbj}^{w}={\kappa_{xb}\omega_{xj}\over\Omega_x},\quad
 b_{xj}=\sum_b a_{xbj}^{w}={M_x\omega_{xj}\over\Omega_x},\quad
 \Phi_x(s)=\sum_{bj}a_{xbj}^{w}(y_{xb,j}(1)-t_{xj})^2.                \tag{3}
\]
上标 w 仅标明非负权重，不是参考梯度。以下 a_x=∇Φ_x(0) 才是96维实数导数。STOP/T 的固定贡献在增量中消失。所有 κ、t、V、W、ℓ、z 在整个参数段保持固定，任何模型、输入、teacher、信息或执行 epoch 变化都要求重新建立绑定。

## 3. 显式全段曲率上界与 PSD 二次形式

对任意 s=(d,u)，设
\[
 D_j(s)=|d_j|+\sum_k|W_{jk}||u_k|,\qquad H_j(s)=2\sum_k|W_{jk}|u_k^2.
\]
由 |tanh′|≤1、|tanh″|≤2、0<σ<1、|σ′|≤1/4、|σ″|≤1/4，逐段有
\[
 |v'_j|\le D_j,\quad |v''_j|\le H_j,\quad
 |y'_j|\le D_j/4,\quad |y''_j|\le(D_j^2+H_j)/4.                    \tag{4}
\]
由于 |y−t|≤1，
\[
 \left|{d^2\over d\tau^2}(y_j-t_j)^2\right|
 \le 2(y'_j)^2+2|y_j-t_j||y''_j|
 \le {5\over8}D_j^2+{1\over2}H_j.                                 \tag{5}
\]
这里 Φ_x''(τ) 表示沿 τ↦Φ_x(τs) 的二阶导数。因此全段
\[
 |\Phi_x''(\tau)|\le K_x(s)
 =\sum_j b_{xj}\left({5\over8}D_j(s)^2+
                         \sum_k|W_{jk}|u_k^2\right).               \tag{6}
\]
K_x 是方向二阶导数的上界；Taylor 增量余项是 K_x/2，不能漏掉或重复该1/2。这里没有把观测 Q 当成参数 Hessian。

K_x 非负、凸、二次齐次。D_j 是非负凸函数，平方在非负轴单调凸；也可用 q≥|s| 的线性辅助变量构造同一凸上包。q 只是逐坐标绝对值的上包，不是新的 l1 预算。原可行框仍为∞盒。

为得到单个 PSD 二次形式，令 S_j=1+Σ_k|W_jk|。加权 Cauchy 给出
\[
 D_j^2\le S_j\left(d_j^2+\sum_k|W_{jk}|u_k^2\right).
\]
定义对角96×96矩阵
\[
 (T_x)_{d_jd_j}={5\over8}b_{xj}S_j,\qquad
 (T_x)_{u_ku_k}=\sum_jb_{xj}\left({5\over8}S_j+1\right)|W_{jk}|,
 \qquad (T_x)_{ab}=0\ (a\ne b).                                    \tag{7}
\]
所有对角项非负，因此 T_x PSD，且 K_x(s)≤sᵀT_xs。积分 Taylor 公式立即得到
\[
 \Phi_x(s)-\Phi_x(0)\le a_x\cdot s+\tfrac12K_x(s)
                       \le a_x\cdot s+\tfrac12s^\top T_xs.          \tag{8}
\]
(6)通常比(7)紧；(7)优点是只需96个非负系数。两者均全段有效，不需要从历史失败点估计曲率。该结论针对(2)，不自动消除机器桥。

参数 Hessian 本身可以非PSD：单一 output bias、t=1、y(0)=1/4 时，d²(y−t)²/dv²=−9/128，而输出平方项的局部系数 (y′)^2=9/256>0。T 是 Hessian 二次型的上包，不是 Hessian 本身。

## 4. 同权重512顶点与原参考梯度

定义 ε=1/512、v_i=(511/512)u_uniform+(1/512)e_i。令
\[
 \Phi^{(i)}=v_i\cdot\Phi,\quad T^{(i)}=v_i\cdot T,\quad
 \widehat a^{(i)}=v_i\cdot\widehat a .
\]
T^{(i)}仍PSD；所有分量必须使用同一 i。原 \widehat a_x 取 E96 gradients[x,2,:]、顺序 d64/u32，非负号翻转。[S12,S13] 其图中 probabilities=mass/mass.sum，batched reference 与实际 rowwise、q+、ideal Φ 不是同一函数，故不能直接置 a_x=\widehat a_x。

若已经在整个声明域证明
\[
 \|a_x-\widehat a_x\|_1\le\delta_x,\qquad
 \Delta P_x^{actual}(s)-[\Phi_x(s)-\Phi_x(0)]\le B_x(s),              \tag{9}
\]
其中 δ≥0、B 是实际有限差的单侧界，则
\[
 \Delta P^{actual,(i)}(s)\le
 \widehat a^{(i)}\cdot s+\tfrac12s^\top T^{(i)}s+
                  \delta^{(i)}\|s\|_\infty+B^{(i)}(s).             \tag{10}
\]
这里 δ^{(i)}=v_i·δ、B^{(i)}=v_i·B。若每个 i 的右端≤0，固定 ε 鲁棒像素门在数学意义上成立。δ 的范数是与∞步范数配对的1范数，不是改成l1参数约束。实际 s 必须是最终 F64 proposed−original 的精确96差；已用它重算时不再另扣同一个参考 a·舍入差。

一种充分但可能很松的 B：若所有相关槽有 |actual_y_j(s)−y_j^*(s)|≤e_bj(s)，scorer 相对精确加权平方的单端误差≤ζ_b(s)，两种 y 和 target 都在[0,1]，则
\[
 B_x(s)=\sum_b\kappa_{xb}\left[
 {2\over\Omega_x}\sum_j\omega_{xj}(e_{bj}(s)+e_{bj}(0))
                         +\zeta_b(s)+\zeta_b(0)\right]             \tag{11}
\]
是有效绝对有限差界。它不要求两个 baseline 定义相等。e 必须覆盖仿射/tanh/sigmoid 的实际机器误差；ζ 必须覆盖原 scorer。只观察一个已完成端点的 Rscore 或 X 不给这些全段上界。

若只求一个粗但可验证的数学界，(2)还给 |a_dj|≤b_xj/2、|a_uk|≤Σ_jb_xj|W_jk|/2；和原 \widehat a 逐项作三角上包可得δ。对所有成功返回、像素分值在[0,1]的端点，两个增量各在[−M_x,M_x]，也有 B_x≤2M_x 的粗全域界。这些只说明存在有限上包，通常过松到无法认证任何严格改善，不能把它们当成本次已经得到实用余项。更紧δ/B仍需另外认证并实际形成数值。

若只有端点统一误差常数 ε_m，(11)可能留下2ε_m型常数，在 s=0 也使(10)右端为正。故保守子问题可能空；不能借“零方向总可行”证明它非空。真正 no-update 的实际增量是精确零，应作为独立选项，且不满足严格 root 改善。若能够认证 B(0)=0 且步相关的更紧界，可另记录，但不得假设它已知。

## 5. 更紧的输出 Jacobian 形式

若另外有固定的 dyadic Jacobian 近似 Jhat_x（110×64 输出坐标对96参数），定义对角 D_x=diag(a_xbj^w)、基线实际输出误差 E0_x=Y0_x−target。令
\[
 \delta Y^{actual}_x(s)=Jhat_xs+r_x(s),\quad
 \|D_x^{1/2}r_x(s)\|_2\le e_x(s).
\]
则 a_img=2JhatᵀD E0、H=JhatᵀD Jhat PSD，精确展开及 Cauchy 给
\[
 \Delta P_x^{actual}(s)\le a_{img,x}\cdot s+s^\top H_xs+
 2(\|E0_x\|_{D_x}+\sqrt{s^\top H_xs})e_x(s)+e_x(s)^2+B_{score,x}(s). \tag{12}
\]
对任意事先固定 τ>0，可进一步用
\[
 a_{img,x}\cdot s+(1+\tau)s^\top H_xs+
 2\|E0_x\|_{D_x}e_x(s)+(1+1/\tau)e_x(s)^2+B_{score,x}(s).            \tag{13}
\]
若使用原 \widehat a，则再加 \|a_img−\widehat a\|_1\|s\|∞；这只界定这两个明确线性项的差，不宣称其全部就是 AD 错误。e 已包含 Jhat 误差、非线性与机器差分，不重复另收同一项。

理想(2)的单槽 Jacobian 是 diag(y(1−y))[I64, W diag(1−h²)]。但现有 E96 source 仅保存10个 I 的 batched hidden，明确不是实际100个 TI rowwise hidden；不能把它移作全部110个槽的机器 Jacobian。[S12,S13] 现有固定上下文、W/V/bias可支持另一个有界的解析区间构造，仍须显式计入 tanh/sigmoid/仿射的认证计算与误差，不能称证据已经保存。方案(7)的粗 T 不需要这些 hidden；方案(12)更紧但证据需求更高。 若真实基线 J 可认证，(4)另给逐坐标理想输出 Taylor 余项≤(D_j²+H_j)/8；再叠加已界 Jhat−J 与机器有限差，可形成 e_x(s)。这仍需要这些实际桥输入，不是从两个保存输出自动得来的界。H 的 PSD 必须由 Gram 因子或已证 Loewner 上包保持；逐元素向上舍入一般 dense H 不保证 PSD 或二次型上包，不能套用对角 T 的简单上取整规则。

## 6. 后继可执行子问题与九门

最小数值提案保持原 \widehat g·z 目标、\|z\|∞≤1，选择一个新96维 z；八个名义步仍为 s_k=2^{-4-k}z，同样 k-major/first-feasible。保留全部2048个原参考行，并额外加入(10)的512个凸像素约束，使像素控制不再只有一阶预测。若 B 有已证凸上包，可形成凸 QCQP/SOCP；若没有这样的上包，不能仅凭写成 B(s) 称子问题凸。

只使用 \widehat a+T/2 而 δ/B 未认证时，得到的是明确标为 nominal 的 proposal，不是实际可行证书。新像素约束可更保守；它不可行不证明原真实问题不可行。也不能用增加像素罚项替换原 uniform-root 主目标而仍称同一个问题。新方法不要求旧 sparse Bz=0，不把一个历史构造策略当用户必须的额外等式。

连续求解器输出不等于可实现最优：原一次 RN-even、至多一次 inward nextafter 后，实际字位移会变化。新 caller 必须独立读取原字、形成最终 proposed、重算实际96差、∞盒、全部2048原参考行、p=\widehat g·s>0 与p/4，以及新像素上界；不满足则该槽拒绝或未决。不能拿名义 QCQP 点替代这些字格检查。完整物理端点和父端仍消费原全512、320叶、21角色与九门。

(10)只证明像素硬门，不证明另外八门。若要从证书直接推出其数学部分，还须分别提供真实 quality/MAC 有限差上界以及同权重 moment 差上界。具体地，若实际 M0_i,M1_i>0、保存 L0_i>0、M0_i≤U0_i 且 ΔM_i≤−D_i<0，则真实 root gain≥D_i/(5U0_i)。为了有限区间判定，还要 D_i 大于 U1_i−L0_i 相对真实 ΔM_i 的向外误差，使保存 U1_i<L0_i。uniform 旧 Armijo 还要求 D_0/(5U0_0)−ω_gain≥p/4，其中 ω_gain 是最终保存 gain 下端相对真实 gain 的总损失。这里的 i 是同权重顶点；不得把条件 CE 的平均或不同顶点分子分母混入。quality/MAC 的鲁棒≤0也分别要求它们的上界≤0，不能借像素式自动得到。

最后仍要完整执行状态、来源、预算、输出/恢复与外部 H 终态。原 cheap=false 时 CE 为 None；保守式未决、缺系数、读失败或超限不是可行。八槽有限，即使连续小步存在，也不保证其中一个可用；B的常数底、极薄裕量与字舍入均可使有限网格无成功。原失败与未运行记录保持原义。

## 7. 最低新增证据与实施顺序

第一步只需原模型 checkpoint 中 W、原保存 baseline 的上游 q+ 计数、目标及完整 ID，便可构造(7)；这些原件已有固定来源，但本稿未重新打开 NPZ 或计算其系数。以原有 bounded reader 建一个小的只读 coefficient 后处理即可，不需要新 model/AD。应逐输入构造，再将非负 T 对角上取整到共同160位网格；向上增大对角仍PSD，之后均值/顶点用整数线性聚合，避免512个不同 Ω 的巨大共分母。

第二步二选一：认证(9)的 δ/B 后求保守方向；或明确用 nominal 二次 proposal，再用原实际字格+九门证伪，不能宣传事前保证。后者可以推进实验而不伪填未知常数。获得(12)的更紧模型则需另行认证110个上下文的 hidden/Jacobian 与全段残差，没有现成完整证据就标 null。

第三步保留原固定半径/八步，并从 actual s 逐槽验算。零更新单独记录；只有新完整实际结果才可能证明新点通过。改变参数块、W、actor、输入/teacher、物理 law、观测信息、原费用或执行 epoch 时，本证明的来源前提都须重新建立，不能跨三个不同模型直接混合列或平均参数来绕过门。
