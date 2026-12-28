# Belief 保护对状态表示编辑的约束与可执行余量

## 结论和对象

在固定输入坐标、固定隐藏宽度的单隐藏层 tanh 网络中，若 Belief 的标量实数 logit 不可约，并要求在非空开集上精确保留这个函数，共享表示只能发生隐藏单元置换和符号翻转。原来全零的输入列仍然全零。因此，在这些条件下，不能一边精确保留整个 Belief 函数，一边只靠同宽参数修改让其他输出获得这个被忽略坐标的信息。

该结论不能直接推广到有限测试集、离散可达状态、浮点程序、截断 sigmoid 或允许 Belief 改变的任务。以下 E6 应用以冻结检查的实数解释为条件，不是当前 Pocket4 模型的机器级不可能性结论。

设 h_j(x)=tanh(w_jᵀx+b_j)，f_B(x)=Σ_j v_j h_j(x)+d_B。其余三个 Q 输出共享这些隐藏函数。原 E6 为 85→48→4。已发布检查报告显示，48 个 Belief 读出都非零，48 个输入行均非常量，1,128 对输入行与偏置没有相同或相反的仿射对，费用输入列为零。来源是 `literature/fixed_representation_bound/run_once/RESULT.json`，SHA256 `bd00d82c0289a53b39ba2c29ce2f6e35a1018f03f3a28f081947dafd9ece7fef`。这里不重读 checkpoint，不新增 Actor 调用。

## 同宽精确保护命题

假设每个 w_j 非零、每个 v_j 非零，且 (w_i,b_i)≠±(w_j,b_j)。若另一同宽实数 tanh 标量网络在非空开集上与 f_B 相同，则存在置换 π 与符号 ε_j∈{−1,1}，使

\[
(\widetilde w_j,\widetilde b_j,\widetilde v_j)
=\varepsilon_j(w_{\pi(j)},b_{\pi(j)},v_{\pi(j)}),
\qquad \widetilde d_B=d_B.
\]

证明：两边是实解析函数，开集上的恒等可延拓。不可约的浅层 tanh 表示具有最小宽度，以及置换、符号之外的唯一性。若同宽候选可约，可删除零贡献单元、吸收常量或合并相同、相反单元，得到更窄的相同函数，与原表示最小性矛盾。因此候选也不可约，应用唯一性。经典依据是 Sussmann (1992)；NeurIPS 2023 给出相应最小性与可约结构，2026 年 11 月预印本在开集上明确给出识别和微分结果。

若 w_{j,c}=0 对所有 j 成立，所有 \widetilde w_{j,c} 仍为零。任意新的三个线性读出仍只能组合不依赖 x_c 的隐藏函数，因此只改头部不能恢复该坐标。这不要求三个 Q 头自身不可约。

Belief 参数数为 48×85+48+48+1=4,177，其余三个头为 3×49=147，总共4,324。2026 预印本的微分注入性只适用于4,177维 Belief 子模型。整个网络的 Belief 导数具有另147个头部方向的零空间，不能称整个网络导数注入。有限置换、符号群也不增加连续切空间自由度。这解释了 v6 固定共享层、只比较147坐标的语义；这种比较仍不能冒称完整网络表示学习比较。

## 有限锚点和近似保护

令 δz_j=δw_jᵀx+δb_j。允许 Belief 读出同时改变时，一阶项为

\[
L(x)=\delta d_B+\sum_j\delta v_jh_j(x)
+\sum_jv_j(1-h_j(x)^2)\delta z_j.
\]

利用 |tanh′|≤1 与 |tanh″|≤4/(3√3)<4/5，精确分解差值可得

\[
|\Delta f_B(x)-L(x)|\le
\frac25\sum_j|v_j|\delta z_j^2
+\sum_j|\delta v_j||\delta z_j|=:B(x).
\]

有理数2/5便于精确算术验证。第一项约束旧读出的非线性余项；第二项是读出和表示一起修改时的交叉项，不能遗漏。若有效区间证明 |L(x)|≤ℓ(x)，sigmoid 的1/4 Lipschitz性给出

\[
|\Delta p_B(x)|\le\min\{1,(\ell(x)+B(x))/4\}.
\]

固定区间截断的 sigmoid 也满足这个前向误差界。反过来，从概率相等推出 logit 相等，则要求未截断且可逆的实数 sigmoid；饱和浮点输出不满足这一推断。

若全部待保护输入上 |δz_j|≤t_j、|L|≤ℓ，将 t_j 代入可得统一上界。锚点 Jacobian 的零空间只保证锚点处的一阶项为零，不自动消掉 B，也不覆盖其他输入。解析导数约束可以不调用框架 backward，但仍使用了导数信息，应准确描述方法与成本。

反例：原 f(x,c)=tanh(x)+2tanh(2x)，改为 tanh(x+εc)+2tanh(2x−εc/2)。在 x=0,c=1 上一阶变化为 ε−ε=0，真实变化却为

\[
\tanh(\varepsilon)-2\tanh(\varepsilon/2)
=-\frac{2t^3}{1+t^2}\ne0,
\quad t=\tanh(\varepsilon/2),\quad\varepsilon\ne0.
\]

在 c=0 的任意锚点，两函数完全相同。所以固定费用样本的精确一致和锚点的一阶零空间，都不足以证明其他费用状态下的 Belief 保护。

## 对 Weight-Space Programming 的实现决策

1. 保持原147坐标合同，并计算该表示中的可达能力上界。上界接近已达到值时，同支持搜索空间已受限；它不是全模型或市场最优值。
2. 允许 Belief 改变时，单独建立完整网络编辑和反向传播的同支持、同预算比较，记录校准、Call/Put、尾部风险与新可达状态。固定读出行并不等于固定 Belief 函数。
3. 若要保留原 Belief，可增加独立 Q 特征 g(x)=tanh(uᵀx+a)，仅向三个 Q 加 c_k g(x)。一个新特征可以产生费用敏感性，不保证最优策略可表达。这属于新增结构实验臂，不能计为原147坐标编辑成功。

数学上，新单元的 Belief 读出设零就能保留该函数。机器实现应显式复用原 Belief 子图与调用顺序。简单扩大 BLAS 矩阵，即使新系数为零，也可能改变归约顺序，不能因此声称逐位一致。原生 F64 加乘是基础之一；tanh、sigmoid、归约顺序和状态传播仍须各自验证。

新特征改变动作后，必须覆盖候选新可达状态和 First-Passage/Reset 路径，不能只查旧轨迹。新增推理成本进入账本；本保护推导不替代 NDU 收益评价。

## 验证范围

`belief_edit_bounds.py` 提供精确有理数余量和结构条件检查。固定资格核算式、反例与有理区间，不新增真实模型、世界、拟合或部署。真实浮点 Actor 还须加入两次前向各自的数值误差界；此处未给 libm/BLAS 提供该界。必须从实际实现核对输入预处理、可达集合和输出截断，再选择适用命题。

## 一手文献

- H. J. Sussmann, *Uniqueness of the weights for minimal feedforward nets with a given input-output map*, Neural Networks 5(4), 589–593, 1992. https://doi.org/10.1016/S0893-6080(05)80037-1
- M. Farrugia-Roberts, *Functional Equivalence and Path Connectivity of Reducible Hyperbolic Tangent Networks*, NeurIPS 2023. https://papers.neurips.cc/paper_files/paper/2023/file/fb64a43508e0cfe53ee6179ff31ea900-Paper-Conference.pdf
- I. Bioli, I. C. Gonnella, C. Marcati and F. Pichi, *Irreducible shallow tanh neural networks are a manifold*, arXiv:2611.30553v1, 23 November 2026, preprint; Lemma2.4, Corollary2.6, Lemma4.2. https://arxiv.org/html/2611.30553v1

同宽 Belief 保护、费用列和编辑余量的应用是本任务的推论，所引论文没有报告 E6、Hepta 或当前 Pocket4 实验。
