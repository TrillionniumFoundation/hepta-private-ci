# 从输入输出约束到参数场求解：理论对象、可解条件与 Cell 协作

日期：2026-12-17。

这个方向有可实现的严格版本：用输入与目标输出定义参数选择问题，在可解析或可线性化的 Cell 内求解更新，再协调各 Cell 对共同输出的影响。能否唯一恢复原始权重、能否求出一个符合约束的更新、更新能否泛化且更便宜，是三个需要分别证明的问题。本文整理既有理论与本项目的变量对应；标准逆问题、ridge、Schur 补和对偶公式不作新颖性声明。本轮新增成果限于受限原生数值 profile 下的完整整数 PSD 准入。

## 一、prompt、答案与训练状态的对应

当前 PFT 文稿把训练状态写为 \(X=(U,M,C)\)：\(U\) 是参数态，\(M\) 包含优化器记忆，\(C\) 是使动力学闭合所需的上下文。以下在有限维表示中记 \(U\equiv\theta\)，避免参数符号与 utility 混淆。

| 已知对象 | 在训练问题中的作用 | 仍需提供的对象 |
| --- | --- | --- |
| prompt \(s\) | 模型输入及损失的条件变量 | 初始参数、优化器记忆、训练上下文 |
| 目标答案 \(a\) | 定义监督损失或奖励 | 损失形式、保留任务、先验和控制限制 |
| 现有模型 \(\theta_0\) | 参数态的初值或更新先验 | 特征提取与完整训练动力学 |

推理时可以令隐藏态初值 \(h_0=\operatorname{encoder}(s)\)，最终隐藏态产生输出；训练时的参数过程 \(X_t\) 是另一组状态。知道 \(s,a\) 不等于知道 \(X_0,X_T\)。尤其答案不是“最终权重”，也不直接给出一个定义在所有训练状态上的终端函数。

例如先定义终端成本
\[
\Phi_D(X)=L_D(F_\theta)+\lambda R(\theta;\theta_0)+\rho L_{\rm retain}(\theta).
\]
输入输出数据参与 \(L_D\)，prior 与保留任务参与其余项。不同合理准则能选择不同权重，因此这些额外选择必须明确。文稿的加性 utility 约定是
\[
g=-\Phi_D,\qquad F=-r-\delta Y,\qquad V=-Y.
\]
其中 \(V\) 是成本，\(Y\) 是 utility。若改用正成本终端函数 \(g=\Phi_D\)，必须同时声明采用成本 BSDE 约定，不能继续把它称为待最大化的同一个 utility。

## 二、FBSDE 解、utility 与参数伴随量

在已声明系数和控制规则后，写
\[
dX_t=b(t,X_t)\,dt+\Sigma(t,X_t)\,dB_t,
\]
\[
dY_t=-F(t,X_t,Y_t,Z_t)\,dt+Z_t^\top dB_t,\qquad
Y_T=g(X_T).
\]
通常的适应解唯一性是“给定系数与整个终端函数，求过程”；它不蕴含“从一条答案反推出全部未知系数和参数”。

若存在足够光滑的标量 decoupling field \(u\)，Itô 公式给出
\[
Y_t=u(t,X_t),\qquad Z_t=\Sigma(t,X_t)^\top\nabla_Xu(t,X_t).
\]
所以 \(Z\) 只直接包含噪声可见方向上的导数。当 \(\Sigma^\top\) 有核时，沿该核增加梯度不会改变 \(Z\)；确定性情形 \(\Sigma=0\) 甚至总有 \(Z=0\)。即使扩散满秩并能恢复 \(\nabla_Xu\)，这也是状态价值的梯度，仍需区分参数态本身及具体训练损失的参数导数。

成本最小化的 PMP costate \(p_t\) 是另一对象，终端为 \(p_T=\nabla_X\Phi_D(X_T)\)，并与状态动力学及 Hamiltonian 的导数相耦合。加性目标且满足光滑验证条件时，它可与 \(\nabla_XV\) 建立关系；不能先验将参数 \(U\)、utility \(Y\)、噪声系数 \(Z\)、costate \(p\) 视作同一量。Deep BSDE 文献把 PDE 解或其梯度参数化后进行数值学习，也没有据此得到任意 LLM 权重的端点闭式反演。[1]

## 三、端点可辨识性及其有限适用条件

最小线性例子已经说明缺少什么。对于非零 \(x\in\mathbb R^d\)，约束 \(Wx=y\) 的一般解是
\[
W=\frac{yx^\top}{x^\top x}
+A\left(I-\frac{xx^\top}{x^\top x}\right),
\]
其中 \(A\) 任意。只要仍有未观测方向，答案相同而权重可以不同。多层线性网络还具有 \(W_2W_1=(W_2S^{-1})(SW_1)\) 的隐藏坐标对称性；即使知道整个输入输出函数，也未必确定其内部因子。

更一般地，令有限观测映射为
\[
\mathcal F(\theta)=(F_\theta(s_1),\ldots,F_\theta(s_n)).
\]
若其 Jacobian 在解附近具有常秩 \(r<P=\dim\theta\)，常秩定理给出维数 \(P-r\) 的局部同观测参数纤维。这里必须保留“邻域常秩”条件；单点 Jacobian 秩低不足以推出该结论。

因此应明确要恢复哪个等价类、固定什么 gauge、限制什么可写参数子空间，或选择什么 prior。正则化可给出唯一代表元，但唯一性来自新增选择准则，不是端点突然包含了所有历史参数信息。已有 PFT-09 对已知耦合线性动力学给出的可达 Gramian 与最小能量路径，正是一个具备这些额外结构的正面结果，继续保留原归属。

## 四、固定表示下的直接参数解与正确归一化

设固定特征列矩阵 \(H=[h_1,\ldots,h_n]\)、目标矩阵 \(T\)、prior \(W_0\)，考虑与原生 head 一致的均方目标
\[
\min_W\frac1{2n}\|WH-T\|_F^2+\frac\lambda2\|W-W_0\|_F^2,\quad\lambda>0.
\]
令 \(G=HH^\top,\ B=TH^\top\)，求导得
\[
W(G+n\lambda I)=B+n\lambda W_0,
\]
因此
\[
W_*=(B+n\lambda W_0)(G+n\lambda I)^{-1}.
\]
这是固定二次问题的唯一全局解。实现应求解线性方程，避免显式构造逆矩阵。bias 若追加为常数特征，是否同样正则化必须纳入目标；当前原生目标确实包括 bias 正则化。

令 \(Q=2^{24}\)、整数特征 \(a_i\)、目标 \(t_i\)、参数词 \(p\)，且 \(\lambda=\ell/Q\)。原生未归一化整数统计对应
\[
G_{\rm int}=\sum_i a_i a_i^\top,\quad b_{\rm int}=\sum_i a_i t_i,
\]
\[
(G_{\rm int}+n\ell QI)p=Qb_{\rm int}+n\ell Qp_0.
\]
这里的 \(n\) 不能遗漏。把 mean-loss 与 sum-loss 的同一数值 \(\lambda\) 混用，会改变真实优化目标。固定 \(H\) 也是关键条件；若特征随待求全模型参数改变，上式仅解一个条件子问题，仍需更新表示或重新线性化。

## 五、保护子空间与编辑容量

设 \(K\) 收集需要保持的同层输入特征，\(N\) 的正交列张成 \(\ker(K^\top)\)。令
\[
\Delta W=AN^\top,\quad Z=N^\top H,\quad R=T-W_0H.
\]
则 \(\Delta WK=0\)。对上述均方正则目标，受保护的最优更新为
\[
A_*=RZ^\top(ZZ^\top+n\lambda I)^{-1},\qquad
\Delta W_*=A_*N^\top.
\]
无正则时，精确拟合可行当且仅当
\[
R=RZ^\dagger Z
\quad\Longleftrightarrow\quad
\ker Z\subseteq\ker R.
\]
“任意目标都可达”需要 \(Z\) 满列秩；“可行时全部参数唯一”需要 \(Z\) 满行秩，两者不同。保护特征占满整个输入空间时，零空间为空，只能做零更新。相同投影特征配上冲突目标，也不能同时精确满足。

这个保护结论针对固定特征。若另一个 Cell 改变了上游表示，原来的 \(K\) 需要重新计算；有限保护集也没有自动覆盖未知输入。ROME 的局部权重编辑以及后续保留约束工作，已经研究这类表示与干扰问题。[3]

## 六、同一参数块的数据分片可以精确合并

不同节点若共享同一模型版本、坐标、目标单位、prior 与样本语义，可分别提交
\[
G_i=H_iH_i^\top,\quad B_i=T_iH_i^\top,\quad n_i.
\]
令 \(n=\sum_i n_i\)，则
\[
W_*=\left(\sum_i B_i+n\lambda W_0\right)
\left(\sum_iG_i+n\lambda I\right)^{-1}.
\]
它与集中后的固定表示目标完全相同，不要求各分片 IID。约定各节点的 \(G_i,B_i\) 不含正则项，可避免重复加入 prior；重复样本、不同归一化或陈旧表示则会改变这个等式所代表的目标。

平均各节点已经拟合好的权重通常不同于此解。例如 prior 为零、\(\lambda=1\)，两个单样本节点分别为 \((h,t)=(1,1),(3,0)\)，本地解为 \(1/2,0\)，平均为 \(1/4\)，集中均方目标的解却是 \(1/12\)。FedAvg 的迭代模型平均适用于更一般的非线性训练范式；这里的单轮精确等价来自固定二次结构，不能仅凭“聚合”一词互换结论。[2]

统计量传输也不自动提供隐私或数据真实性。单样本 \(G=x^2,B=xy\) 已可能泄露数据；相同哈希只能绑定内容。真实协议仍需来源、挑战验算、版本、样本覆盖和实际通信成本。

## 七、不同 Cell 的参数更新必须协调共同残差

数据分片与网络参数分块是两种分解。对不同 Cell，令 \(a_c\) 是参数更新、\(J_c\) 是它对共同端点的局部 Jacobian、\(r=y-F_{\theta_0}(s)\)。正确的耦合二次问题是
\[
\min_{\{a_c\}}\frac12\left\|\sum_cJ_ca_c-r\right\|^2
+\frac12\sum_c\lambda_c\|a_c\|^2,\quad\lambda_c>0.
\]
定义共享对偶残差向量 \(u_{\rm d}\)，它与第二节的函数 \(u(t,x)\) 不是同一对象。驻点方程给出
\[
a_c=\lambda_c^{-1}J_c^\top u_{\rm d},\qquad
u_{\rm d}=r-\sum_cJ_ca_c,
\]
所以
\[
u_{\rm d}=
\left(I+\sum_c\lambda_c^{-1}J_cJ_c^\top\right)^{-1}r.
\]
严格凸性保证这个解唯一。各 Cell 可贡献自己的对偶 Gram，再从同一个 \(u_{\rm d}\) 恢复局部更新。这是标准 ridge/Woodbury 对偶的 Cell 化，不是独立 Cell 都拟合整个残差。后者会重复补偿：无正则且输出为 \(a_1+a_2\)、目标为 1 时，每个 Cell 各自写入 1，合起来就得到 2。

对偶矩阵的维度等于当前标量端点约束数。小批受限编辑可以有优势；完整词表乘大批量输出时，它也可能很大。矩阵自由迭代或压缩能改变内存与通信需求，但必须计入额外轮次和误差。

## 八、非线性有效性与完整成本

若真实端点映射的 Jacobian 在更新线段上是 \(L\)-Lipschitz，
\[
F(\theta+\Delta)=F(\theta)+J\Delta+e,\qquad
\|e\|\le\frac L2\|\Delta\|^2.
\]
因此局部二次解的端点误差还要加上非线性余项。没有可用的严格 \(L\) 时，需要在真实模型上重跑前向，检查编辑目标、保留任务及冻结验证集，并根据实际下降决定接受、缩步或回滚。阈值/reset Cell 还需处理事件切换，不能跨越不光滑点继续套同一个 Taylor 界。

\(J_c\) 的计算可能依赖 JVP、VJP、unroll 或 adjoint；这些操作可能仍含反向传播等价成本。固定表示的闭式编辑减少了特定子问题的迭代，不等于完整训练已经免除 BP。公平比较必须包含表示生成、目标构造、敏感度、矩统计、求解、验算、传输、重试、加载和真实质量达标时间。

当前正式文献已包括一次性与累计约束序列编辑的等价分析、固定低秩空间的多模态递推编辑，以及软约束的递归最小二乘编辑。[4–6] 它们应成为同信息、同预算比较的基线。速度优势需要在匹配任务质量后度量，不能用一次小矩阵求解时间替代整个训练成本。

PFT 当前文稿已包含 Pythia-14M、Pythia-70M、GPT-2 等全 backbone 实验，不能把全仓工作概括成仅做线性头。本轮归档激活 PSD 诊断则只验证已存量化特征的数值准入，没有新增模型前向或泛化收益测量；此前负结果和完整成本差距继续保留。

## 九、HIA 的作用与本轮新增结果

HIA 适合承接固定布局 Cell 算子、明确内存与别名规则、版本绑定、确定性归约和可复核整数计算。它能帮助把上述数学边界落实成执行契约；缺少的观测、不可辨识方向、Cell 耦合和模型误差仍需相应数学与实验解决。语言与编译器不能从相同端点创造额外信息。

本轮新 PSD 入口的实现为 Rust；其有界算法能为后续 HIA 后端实现提供明确目标，不能据此声称该模块已经完成 HIA 重写或获得全训练加速。

具体新增是：对 \(d\le65,\ |G_{ij}|\le2^{70}\) 范围内的整数对称 PSD 矩阵，精确 LDL 自动构造整数下三角 \(C\) 与非负对角 \(D\)，满足 \(CGC^\top=D\)。已给出 \(C\) 和 \(D\) 的完整高度界，新 5120/10240 bit profile 足以容纳所有此范围内 PSD 矩阵的证明对象。固定互异素数及严格整数残差界使原生模运算核验成为确定性精确等式检查。新增入口保留原 \(G\)、RHS、prior 和原求解核心。

这个结果解除旧小词合同族的不完备数值门槛。它不证明任意声明都来自指定数量的有界整数样本行，不证明来源真实，也不替代真实大模型任务质量、跨节点采用和同质量总成本实验。原生编译与运行是否成功，以相应执行回执为准；数学证明、静态审阅和实际执行分别记账。

因此可实施的研究路线是：固定可写参数空间与共同表示，明确损失和先验，生成可核验的全局二次候选，再用真实模型检验它是否值得采用。具备额外结构时可以直接求解；结构与成本不足时，保留相应开放问题，继续推进有明确可证伪目标的实验。

## 正式文献与项目来源

以下理论公式已在文中给出推导；引用用于说明方法背景和应比较的现有工作，不把论文中的特定假设自动转移到 Hepta。

1. Han, J., Jentzen, A., and E, W. (2018). [Solving high-dimensional partial differential equations using deep learning](https://pmc.ncbi.nlm.nih.gov/articles/PMC6112690/). PNAS 115(34):8505–8510. DOI: 10.1073/pnas.1718942115.
2. McMahan, B. et al. (2017). [Communication-Efficient Learning of Deep Networks from Decentralized Data](https://proceedings.mlr.press/v54/mcmahan17a.html). AISTATS, PMLR 54:1273–1282.
3. Meng, K. et al. (2022). [Locating and Editing Factual Associations in GPT](https://proceedings.neurips.cc/paper_files/paper/2022/hash/6f1d43d5a82a37e89b0665b33bf3a182-Abstract-Conference.html). NeurIPS 35.
4. Wang, Z. et al. (2026). [The Labyrinth and the Thread: Rethinking Regularizations in Sequential Knowledge Editing for Large Language Models](https://proceedings.mlr.press/v306/wang26ki.html). ICML, PMLR 306:132184–132214.
5. Li, S., Zhang, Y., Liu, F., and Li, J. (2026). [Modality-Decoupled Online Recursive Editing](https://proceedings.mlr.press/v306/li26ji.html). ICML, PMLR 306:72428–72455.
6. Wang, X. et al. (2026). [Beyond Hard Writes and Rigid Preservation: Soft Recursive Least-Squares for Lifelong LLM Editing](https://ijcai.org/proceedings/2026/265). IJCAI, pp. 2382–2390. DOI: 10.24963/ijcai.2026/265.
7. 项目定义与历史状态：[PFT 当前修订源](https://github.com/TrillionniumFoundation/hepta-papers/blob/eb75772c05bad353a55996588692651ffc946d01/papers/LLM_theory/source/JMLR.tex)，以及本研究目录的[既有报告](../REPORT.zh-CN.md)。本轮进展与科学状态以本轮源码、冻结协议及实际验收记录为准。
