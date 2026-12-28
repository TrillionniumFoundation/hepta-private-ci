# B49 原生规划：有限对偶坐标更新与外域下界

2026-12-20。数学推导与实现合同；未开始新的求解器、候选、模型或训练，不改变已执行 Protected2271 QP。

## 原生更新公式

原问题有49变量、4542带RN32储存余量的logit行、98盒行：

\[
\min_{Ax\le b}f(x)=\tfrac12\|x+d_0\|^2,\qquad v=-d_0.
\]

精确 A 来自保存 H49 及其相反数和坐标向量。精确 b 与供数值规划的 F64 投影分开保存。对 λ≥0，拉格朗日函数对 x 的最小点与对偶值为

\[
x(\lambda)=v-A^T\lambda,\quad
g(\lambda)=\lambda^T(Av-b)-\tfrac12\|A^T\lambda\|^2\le f^*.
\]

固定第i行，令 qᵢ=‖aᵢ‖²、rᵢ=aᵢᵀx−bᵢ，有

\[
g(\lambda+te_i)-g(\lambda)=tr_i-\tfrac12q_it^2,\quad t\ge-\lambda_i.
\]

因此单坐标闭式更新为

\[
t=\max(-\lambda_i,r_i/q_i),\quad
\lambda_i\gets\lambda_i+t,\quad x\gets x-ta_i.
\]

0是允许增量，故精确算术下对偶值不降。只需一个49维点积和更新，不需4640×4640 Gram矩阵。正负logit行共享H49和范数；bias=1保证qᵢ≥1，盒行qᵢ=1。通用接口对零行须单独处理：bᵢ<0则该行矛盾，bᵢ≥0则冗余，不能除零。

这是经典对偶坐标投影结构，不是新的学习定理。Hildreth原论文的1957年出版信息已核对，全文未取得，以上代数在此独立展开。[1] OSQP采用另一种分裂和线性系统路线；其公开性能不能转述成尚未运行的HIA速度。[2]

## 浮点和有限停止

首版冻结行序、轮数K和λ=0起点，最多4640K次更新意图。有限K不保证可行或最优；不能据结果追加轮数或选择最好历史候选。浮点维护的x会偏离v−Aᵀλ，因此精确单调性不能直接当运行结论。

现有RNE加乘和[1,2]倒数助手可服务于新入口，但`RN(r·RN(1/q))`一般不等于`RN(r/q)`。必须固定一个表达式，另行实现和资格化；本稿没有运行该入口。

末点独立从保存的非负λ原字重新构造原精确Aᵀλ和g。即使x不可行，这个弱对偶下界仍有效。非有限值拒绝；任何确定性截负必须明确记录。展开平方得到

\[
f(x)-g(\lambda)=\tfrac12\|x-v+A^T\lambda\|^2+\lambda^T(b-Ax).
\]

若独立核对Ax≤b，则0≤f(x)−f*≤f(x)−g。闭凸非空可行域上的严格凸目标有唯一最小点x*；一阶变分不等式进一步给出

\[
\|x-x^*\|\le\sqrt{2[f(x)-g(\lambda)]}.
\]

这个界只针对可行连续末点。RN32后的实际权重仍须通过原196参数球、盒、非B字节及实际head质量门。

## 同一乘子的更宽外域

固定Q成本C_Q下，C_Q+2g>16排除原连续内域在R4内可行。根独立核对本轮全部4640乘子，g≈10001.820795234566，可用B49平方半径≈15.997145039851459；差2g−半径≈19987.64444542928。精确有理数在`ROOT_EXACT_SAVED_DUAL_REVIEW.json`；记录441185，CPU0.349411634秒，0求解器/模型/候选调用。

上述排除仅限原MU及储存余量域。若另行证明必要外域为Ax≤b+e，则同一非负λ直接给出

\[
g_{outer}(\lambda)=g_{inner}(\lambda)-\lambda^Te.
\]

不需要再次求解。去掉储存余量、去掉正MU、从理想sigmoid转到实际浮点动作，是三个不同的扩大；必须分别证明必要性和绑定e。只有非零乘子行影响下界，但要保留完整映射。原生head误差界可用于必要条件推导；不能为NumPy exp假定未证明的全域界。本稿没有进行新外域数值计算。

## NDU与编辑接口

该QP最小化参数距离。全局NDU仍须由实际价值分析确定目标动作，再核共享权重可实现性，最后评价真实新策略。不可达状态修复不能提高目标根；存在负优势时不能只累计正贡献。recursive Belief、Reset或NDU算子变化时，旧H、到达质量和缓存须重新绑定。

原生入口输出完整末点、乘子、计数和失败状态，参数写入走既有所有者编辑和条件逆向恢复。首版顺序更新；并发更新共享x会改变算法，不能继承单坐标证明。独立问题可并行。下一步是原生规划与实际接受/拒绝/回滚贯通，再比较编辑与训练的总成本和质量；当前不宣称原生自主规划或全局最优已完成。

## 资料

[1] Clifford Hildreth. A quadratic programming procedure. Naval Research Logistics Quarterly 4(1):79–85, 1957. https://doi.org/10.1002/nav.3800040113 。出版商页面2026-12-20读取：turn625683303view0。

[2] B. Stellato, G. Banjac, P. Goulart, A. Bemporad, S. Boyd. OSQP: An Operator Splitting Solver for Quadratic Programs. Mathematical Programming Computation 12(4):637–672, 2020. https://web.stanford.edu/~boyd/papers/osqp.html 。作者页面2026-12-20读取：turn625683303view1。
