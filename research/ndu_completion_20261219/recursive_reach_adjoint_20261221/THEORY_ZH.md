# 递归 NDU 的实际到达概率、效用伴随量与单路径梯度

## 范围与已有工作

本文是 SOURCE ONLY 推导。原仓库 D23–D30 已给有限递归值的伴随量及 encoder 链，R13–R16 已区分 entropic certainty equivalent 与隐式 driver；原仿射 NDU 的 F5/F6 已给折扣占用及完整路径梯度。这里不将这些结论重新命名为新定理。新增问题是：**一般递归效用的伴随量不是实际请求到达概率；如何在实际路径律下估计其导数，哪些精确系数不能直接用随机 critic 替代。**

全篇固定有限历史树及一个光滑参数邻域。合法菜单、停止规则、预算准入与离散支持在此邻域不变；不存在未建模的随机 dropout 或共享状态写入。参数记为 \(w=(\theta,\phi,\ldots)\)。连续 hidden/cache/payload 是沿历史的可微函数：\(h_\varnothing=E_w(x)\)，\(h_{na}=T_w(h_n,a)\)。取导时固定离散历史，保留这些连续链。若有参数无关的 encoder 基础噪声 \(\epsilon\)，先条件于它；交换外层期望与导数还需可积支配条件。真正参数化的随机 encoder 输出必须另建概率节点，不能条件化后漏掉它的 score。

每个内部节点有合法转移概率 \(q_{na}(w,h_n)>0\)，和递归值
\[
 V_n=A_n(w,h_n,q_n,(V_{na})_a),\qquad V_l=G_l(w,h_l).
\]
这里的 \(A_n\) 是已声明的效用 profile，不自动等于普通条件期望。所有一阶导数有限；外层随机输入存在时另要求下述估计量可积，讨论二阶矩时要求平方可积。树可展开 STOP 与强制终止：真正随机选择 STOP 有一个概率因子，强制终止叶没有虚构的额外选择因子。

## N1：局部偏导与完整状态链

在固定节点定义
\[
 \alpha_{na}=\partial_{v_a}A_n,\quad b_{na}=\partial_{q_a}A_n,\quad
 d_n=D_w^0 A_n,\quad d_l=D_wG_l.
\]
\(D_w^0\) 固定聚合器的 **q 与子值两个输入槽**，但保留显式参数、当前 \(h_n\)、偏好、时钟及局部费用的全部连续导数。与此同时
\(D_wq_n=\partial_wq_n+(D_wh_n)^\top\nabla_hq_n\)。这样既不遗漏 encoder→confidence→actor 的链，也不将 child value 的导数算两遍。概率单纯形上的 \(b_n\) 可用任一可微扩展；各分量同时加一个节点常数不影响 \(\sum_a b_{na}D_wq_{na}\)，因为 \(\sum_aD_wq_{na}=0\)。

令 \(\lambda_\varnothing=1\)，\(\lambda_{na}=\lambda_n\alpha_{na}\)。链式法则给出
\[
 D_wV_\varnothing=
 \sum_{n\text{ internal}}\lambda_n\{d_n+\sum_a b_{na}D_wq_{na}\}
 +\sum_{l\text{ leaf}}\lambda_ld_l.\tag{N1}
\]
证明：对每个 \(V_n\) 写 \(D_wV_n=d_n+\sum_ab_{na}D_wq_{na}+\sum_a\alpha_{na}D_wV_{na}\)，从根逐层展开，有限深度终止。共享参数允许出现在任意节点，局部总导数仍取同一参数向量；若实现使用 DAG，共享子值收到所有父节点的伴随贡献之和。单纯将两份有梯度的状态缓存混为一个不同历史的状态，不由此证明合法。

单调性 \(\alpha_{na}\ge0\) 保证 \(\lambda_n\ge0\)，却不保证 \(\sum_a\alpha_{na}=1\)，也不保证任何层的 \(\lambda\) 质量为1。**实际到达概率**另定义为 \(P_\varnothing=1\)，\(P_{na}=P_nq_{na}\)。物理资源的期望用 \(P_nq_{na}\) 加权；不能把效用敏感度当作 GPU 路径发生频率。

## N2：精确伴随量的实际单路径表示

记 \(W_n=\lambda_n/P_n\)，\(S_{na}=D_w\log q_{na}\)。按真实 \(q\) 抽一条完整路径 \(\tau\)，其叶为 \(L\)。若 \(c_n\) 在当前动作抽取前可测，则
\[
 \widehat g(\tau)=\sum_{n\in\tau,\,n\text{ internal}}
 W_n\{d_n+(b_{nA_n}-c_n)S_{nA_n}\}+W_Ld_L,
 \qquad E_q\widehat g=D_wV_\varnothing.\tag{N2}
\]
证明：到达 \(n\) 的概率是 \(P_n\)。条件于到达，\(E[S_{nA_n}\mid H_n]=\sum_aD_wq_{na}=0\)，且 \(E[b_{nA_n}S_{nA_n}\mid H_n]=\sum_ab_{na}D_wq_{na}\)。乘 \(P_nW_n=\lambda_n\)，再对有限节点求和就是 N1。叶同理。

这里的历史信息 \(H_n\) 包含该固定实例的参数、输入、已知 encoder 基础噪声以及当前离散历史。**精确的完整子树值和伴随函数是当前选择之前确定的数学量**，即使它们为计算而需要查看未选的分支；它们不是当前选择之后取得的随机标签。祖先的 \(\alpha\) 可依赖当前子树值，因此 \(W_n\) 可依赖所有这些确定的函数。有限树证明不声称运行时无需求子树，也不允许将一个依赖当前 sampled action 的 critic 输出冒称此类可预测量。

N2 已把祖先概率的导数放在祖先自己的 \(b\,Dq\) 中。不得再向 N2 添加一次“整个终端回报×所有祖先 score”，否则通常重复计数。N2 的证明只在固定参数点求期望；它不是让自动微分再对 \(W_n\) 求导的公式。

## N3：可用于自动微分的一阶 surrogate

令 \(\operatorname{sg}\) 表示 stop-gradient，沿已抽路径构造
\[
 \mathcal S_\tau=\sum_{n\in\tau\text{ internal}}\operatorname{sg}(W_n)
 \left[A_n(w,h_n,\operatorname{sg}(q_n),\operatorname{sg}(V_{n\cdot}))
 +\operatorname{sg}(b_{nA_n}-c_n)\log q_{nA_n}(w,h_n)\right]
 +\operatorname{sg}(W_L)G_L(w,h_L).\tag{N3}
\]
它的一阶导数是 N2。q/child values 在第一个局部槽中 detach，而 log-prob 中的 q 与 hidden 链保持 live；\(W,b,c\) 均作为已经计算的系数 detach。此 surrogate 的标量值一般不等于目标，它的再次微分也不自动给正确 Hessian。若实现用 log-softmax 和数值采样概率，必须另行绑定稳定语义及正支持条件，不能以 floor 偷改目标。

## N4：与原仿射目标退化一致

原仿射 profile 可写为
\[
 A_n=\sum_aq_{na}(r_{na}+\beta_{na}V_{na}),\quad
 \alpha_{na}=q_{na}\beta_{na},\quad b_{na}=r_{na}+\beta_{na}V_{na},\quad
 d_n=\sum_aq_{na}(D_wr_{na}+V_{na}D_w\beta_{na}).
\]
因此 \(\lambda_n=P_n\Gamma_n\)，\(W_n=\Gamma_n\)，其中 \(\Gamma_n\) 是到达该节点前的折扣乘积。局部 direct 项也可按同一事件抽样为 \(D_wr_{nA_n}+V_{nA_n}D_w\beta_{nA_n}\)，条件期望不变。展开精确 continuation 后得到既有 F5/F6 的完整回报 direct+score 形式；形成损失、actor/观察/选择费用和停止费用仍必须在原 r、terminal 账本中计入。一般 nonlinear profile 的 \(W_n\) 则不等于折扣乘积，不能沿用原 terminal F 假装目标未变。

## N5：两个独立 profile 的系数

**Entropic profile。** 固定 \(\kappa>0\)，\(A=-\kappa^{-1}\log Z\)，\(Z=\sum_aq_ae^{-\kappa v_a}\)。有
\(\alpha_a=q_ae^{-\kappa v_a}/Z\)，\(b_a=-e^{-\kappa v_a}/(\kappa Z)\)。它的 child sensitivity 是倾斜概率，实际抽样仍是 q。若所有节点同一 \(\kappa\)、无额外局部奖励或折扣，嵌套 CE 可塌缩为终端 CE；终端 CE 仍不是普通 \(EF\)。改变时钟、折扣或 driver 时不可据此塌缩。本资格只用 \(\kappa=1\)、正有理 \(t_l\) 与 \(v_l=-\log t_l\)，在指数值空间做精确有理计算；不执行浮点 log，也不据此资格覆盖一般参数化 \(\kappa\)。

**隐式 profile。** 若 \(R(y,w,h,q,v)=0\) 有指定唯一光滑根且 \(R_y\ne0\)，则 \(\alpha_a=-R_{v_a}/R_y\)，\(b_a=-R_{q_a}/R_y\)，\(d=-D_w^0R/R_y\)。单调性仍须逐项核 \(\alpha_a\ge0\)；不能由“隐式”二字推出。资格另选明确的新有限 profile：
\[
 y=a+\sum_aq_a(v_a+\gamma v_a^2-fc_a)+ky,
 \quad 0\le k<1,\;\gamma\ge0,\;v_a\ge0.
\]
故 \(\alpha_a=q_a(1+2\gamma v_a)/(1-k)\)，\(b_a=(v_a+\gamma v_a^2-fc_a)/(1-k)\)，\(d=(Da+\sum_aq_av_a^2D\gamma+yDk)/(1-k)\)。这只验证关于当前 y 线性、对子值非线性的特例；并未实现原仓库一般非线性根求解器的新资格。

## N6：不能直接用带噪 critic 替代的原因

无偏子值不保证 nonlinear aggregator 无偏：\(\widehat v\in\{1/2,3/2\}\) 等概率时 \(E\widehat v=1\)，却 \(E\widehat v^2=5/4\)。无偏的分子/分母也不保证比率无偏：\(X=1\)、同样的 Y 有 \(EX=EY=1\)，但 \(E[X/Y]=4/3\)。相关的两个无偏因子均取上述 \(\widehat v\)，乘积期望仍为5/4。这些分别阻断“无偏V→无偏A”“无偏normalizer→无偏tilt”“逐层无偏adjoint→无偏乘积”的推断。

更具体地，\(A\sim\operatorname{Bernoulli}(\theta)\)，\(S=(A-\theta)/(\theta(1-\theta))\)。令 \(\widehat W=1+(A-\theta)\)，虽 \(E\widehat W=1\)，但 \(E[\widehat W S]=1\)。将它乘常数 baseline 当成零均值控制变量，会给正确估计器平添偏差−1。令 baseline=A 也有 \(E[AS]=1\)。共享 critic 只要使用了当前采样动作/后代随机数，就不能仅凭“网络在别处训练”或“预测均值正确”宣称可预测。

可以接受的随机替代必须另证所需 **联合条件矩**：例如随机局部贡献 \(\widehat C_n\) 须满足 \(E[1_{n\in\tau}\widehat C_n]=\lambda_n(d_n+\sum_ab_{na}Dq_{na})\)。独立交叉采样能消除某些乘积相关项，却不能消除 nonlinear Jensen 或随机倒数偏差。学习 critic 的一致性、有限样本偏差界、随机化去偏方案和成本不在本资格内。

## N7：边界、停止与资源

- 非单调 \(A(v_0,v_1)=v_0-v_1\) 仍满足带符号的 N1/N2，但提高第二子值反而降低根值。不得用正测度或单调 Bellman 语言解释它。
- 当 \(P_n=0\)，N1 的无除法有限求和仍可讨论，N2 的比率则没有定义。例 \(q_1=\theta\ge0\)、叶值(0,1)在边界 \(\theta=0\) 的右导数为1，物理样本只见0，不能由支持内 score 得到该导数。在开邻域内非负可微 q 的内部零点有 \(Dq=0\)，但这不替代对可达子值、连续延拓及支持条件的核查。
- 参数使 hard argmax、top-k、预算 mask 或停止阈值切换时，固定树公式只能用于不切换的局部域；跨边界值可不连续。沿当前访问路径有 margin 不足以证明全部可能历史的菜单固定。
- 对每条部署路径，实际费用为一次真实前缀、所有实际分支、观察/actor/选择与终止费用之和，必须逐路径不超预算。精确子树/伴随计算是训练估计器的额外计算，须另记；不能因只抽一条输出路径便声称训练只花该路径的 MAC。
- 随机 encoder 若是离散 Z，其初始分布可加一个普通期望根 \(A_0=\sum_zq_zV_z\)，于是自动恢复 \(V_Z\nabla\log q_Z\)。对该初始 score 使用的 baseline 必须在抽 Z 前可测。一般递归外层则按其真实 aggregator 求导。

## 精确有限资格与来源

候选计划为3个明确 profile ×9组(θ,φ)，每组一棵7节点、4终止路径树；另12个解析反例。固定39 records、130 atoms、294个数学断言，均为标准库 Fraction；尚未执行。它核验有限实例，不替代上述证明，也不提供真实预训练模型的 critic、质量或计算加速结论。参见 PROTOCOL.md 与 IMPLEMENTATION_CONTRACT_ZH.md。

仓内基线：`conditional_bridge_20261219/discrete_recursive_20261220/THEORY_ZH.md` D23–D30；`conditional_bridge_20261219/AFFINE_NDU_FORMATION_ZH.md` F5/F6；`continuation_theory/RECURSIVE_PORTFOLIO_REVIEW_20261220_ZH.md` R13–R16。随机计算图的一阶 score/pathwise 与可预测 baseline 基础见 Schulman 等正式 NeurIPS 2015 论文：https://proceedings.neurips.cc/paper_files/paper/2015/file/de03beffeed9da5f3639a621bcab5dd4-Paper.pdf 。本文的 λ/P 适用范围和带噪替代限制在以上有限树定义内单独证明，不将其归因于论文中的同名既有定理。
