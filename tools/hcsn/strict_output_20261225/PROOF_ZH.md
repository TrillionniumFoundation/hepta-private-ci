# 对输出施加约束的保护式稳健编辑

本文件区分精确实数结论与 FP64 实现。范围是固定特征、线性读出和有限 support 集；没有给出端到端训练、查询集概率、分类准确率或长期连续编辑保证。

## 1. 目标域合法不等于输出合法

记 support 特征为 \(X\in\mathbb R^{n\times d}\)，旧读出为 \(W_0\)，旧分数 \(B=XW_0\)。全部优化量使用原始类别坐标。旧模块的 paired 坐标通过同一个正交变换转换，范数和内积不变。残差目标集合 \(\mathcal C\) 是区间与概率单纯形的交；`target_domain.py` 复用冻结的 `RowWedge` 投影与线性 oracle。

设保护列 \(C\) 正交，需要直接约束

\[
K=\{\Delta:C^\top\Delta=0,\ B+X\Delta\ge0,\ (B+X\Delta)\mathbf1=\mathbf1\}.
\]

稳健问题为

\[
v_K=\max_{\Delta\in K}\min_{T\in\mathcal C}J(\Delta,T),\quad
J=2\langle T,X\Delta\rangle-\|X\Delta\|_F^2-\lambda\|\Delta\|_F^2,\quad\lambda>0.
\]

\(K\) 可能为空；\(0\in K\) 当且仅当旧 support 输出已经合法。不能无条件返回零更新，也不能把严格约束后的最优稳健值假定为非负。

## 2. 可达子空间与可行性

取保护核的正交基 \(N\)，对 \(XN=USV^\top\) 作薄 SVD，仅保留正奇异值。输出相关更新为 \(\Delta=NVZ\)。其它保护核分量不影响输出并增加 ridge 能量，因此最优解不需要它们。令 \(\widetilde V=NV\)，可达输出变化为 \(Y\in\operatorname{range}(U)\)，对应最小范数更新为

\[
\Delta(Y)=\widetilde VS^{-1}U^\top Y.
\]

令 \(r=\mathbf1-B\mathbf1\)。首先必须有 \(r\in\operatorname{range}(U)\)。满行秩时均匀输出 \(Q_{ij}=1/c\) 给出显式可行点；零秩只能保持旧输出；其余求 phase-I LP：

\[
\min_{Z,t}t,\quad B+UZ\ge-t,\quad UZ\mathbf1=r,\quad t\ge0.
\]

质量条件可行时，这个 LP 有有限可行值；最优值为零当且仅当 \(K\) 非空。实现保存 LP 的原始/对偶值及驻点残差，重新构造参数并检查实际输出与保护漂移。LP 未成功结束不等于证明无解。

质量可达只是必要条件。例如 \(X=((1,1),(1,-1))\)，保护第一维，\(W_0=((2,-1),(0,0))\)。两行旧分数均为 \((2,-1)\)，行和为一，但可编辑变化在两行反号，第二类概率不可能同时非负；phase-I 最优松弛为一。

实现用显式 QR 核基，避免 `X-XCCᵀ` 在完全冻结时把相消残差当作可编辑方向。数值截断非零奇异值会改变可达集合；报告保存阈值、保留秩及最大丢弃奇异值，结论只针对声明的保留子空间。

## 3. 固定目标的非负乘子对偶

定义

\[
L=\widetilde V\operatorname{diag}\!\left(\frac{s_i}{s_i^2+\lambda}\right)U^\top,
\quad H=XL=U\operatorname{diag}\!\left(\frac{s_i^2}{s_i^2+\lambda}\right)U^\top.
\]

类别中心化算子为 \(\Pi=I-\mathbf1\mathbf1^\top/c\)。对任意目标 \(T\)，先仅施加行质量约束：

\[
\Delta_0=LT\Pi+\Delta(r\mathbf1^\top/c),\quad
Y_0=X\Delta_0,\quad Q_0=B+Y_0,\quad V_0=J(\Delta_0,T).
\]

在此仿射空间上给 \(B+X\Delta\ge0\) 引入非负乘子 \(\mu\)。拉格朗日上界的最小化部分为

\[
D_T(\mu)=\tfrac14\langle\mu\Pi,H\mu\Pi\rangle+\langle Q_0,\mu\rangle,\quad\mu\ge0.
\]

其梯度与原始变量为

\[
\nabla D_T=Q_0+\tfrac12H\mu\Pi,\qquad
\Delta(\mu)=\Delta_0+\tfrac12L\mu\Pi.
\]

梯度恰是候选概率输出。任意非负 \(\mu\) 给固定目标最大值的上界 \(V_0+D_T(\mu)\)。只有候选更新也满足 \(K\)，它的 \(J\) 才是下界。精确差为 \(\langle\mu,B+X\Delta(\mu)\rangle\)。严格凹二次规划在非空多面体上有唯一最优更新；线性约束的正规锥条件给出乘子，不要求输出严格处于单纯形内部。

实现先用 L-BFGS-B，再在同一迭代预算内用固定步长投影梯度修整。后者检查仿射梯度残差，避免线搜索因函数值变化低于精度而在负概率处停止。预算耗尽仍可能未收敛；优化器成功标志不替代输出检查或 gap。

## 4. 外层及可核查界

去掉无效核方向后，\(Y\) 落在概率单纯形的平移内，\(K\) 的有效部分紧凸。连续凸凹 minimax 给出

\[
v_K=\min_{T\in\mathcal C}\phi(T),\quad
\phi(T)=\max_{\Delta\in K}J(\Delta,T),\quad
\nabla\phi(T)=2X\widehat\Delta(T).
\]

两个内层目标的最优性不等式给出
\(\|Y_1-Y_2\|^2+\lambda\|\Delta_1-\Delta_2\|^2\le\langle T_1-T_2,Y_1-Y_2\rangle\)，故 \(\nabla(\phi/2)\) 的 Lipschitz 常数不超过一。实现据此加速投影，但没有把有限精度内层当作无误差梯度。

最终判据来自独立的界。任意 \(T\in\mathcal C,\mu\ge0\) 给上界；任意已核查可行的 \(\Delta\) 给下界

\[
\operatorname{LB}(\Delta)=2\min_{T\in\mathcal C}\langle T,X\Delta\rangle
-\|X\Delta\|^2-\lambda\|\Delta\|^2.
\]

保留最大可行下界与最小对偶上界。它们可以来自不同迭代；返回 target 是最小上界的见证。外层 gap 计入内层误差。默认未收敛抛错；显式诊断可返回已有可行点，但保留未收敛、真实 gap 和可能为负的下界。没有零更新回退。

FP64 可行性采用固定绝对容差；数值界没有区间算术外包络，报告明确此限制。实际输出、质量或保护漂移未通过时不能称可行。数学严格等式与数值验收不能混写为同一保证。

### 仅输出质量约束的对照推论

目标集合中所有残差都有同一行和 \(T\mathbf1=r\)。类别公共方向与对比方向在 Frobenius 内积、预测平方项及 ridge 项下正交，所以原 target-only 问题按这两部分分离。若只加输出行和等于一、不加非负，则最优编辑为

\[
\Delta_{\mathrm{mass}}=\Delta_{\mathrm{target-only}}\Pi+\Delta(r\mathbf1^\top/c).
\]

第二项是同一可达子空间内的最小范数质量修复。它与原最优编辑之差在所有类别上相同；对任意 query 特征，全部类别分数只增加同一个数，精确 argmax 和 tie 顺序不变。这个结论要求质量可达、同一目标集合与完全求解；数值实现还要检查舍入。严格非负约束进一步限制类别对比方向，才可能改变本轮分类决策。这个推论没有通过增加 query 输入或改变已冻结主面板获得。

## 5. 解析反例与独立核查

一个样本、一个特征、两个类别，在 paired 坐标取 \(X=1,B=(s,2),s=1/\sqrt2\)，目标域为全部二类概率。严格输出迫使 \(\Delta_d\le s-2<0\)。最优解为 \(\Delta_a=0,\Delta_d=s-2\)，稳健值

\[
v_K=(1-\lambda)(2-s)^2.
\]

\(\lambda=.25\) 时为 \(1.2536796564403576\)；\(\lambda=2\) 时为 \(-1.6715728752538102\)。零更新均不可行。`analytic_fixture.json` 保存第一种情形完整输入、参数前后和界，只能用作合成来源/消费测试。

`check.py` 将固定目标内层和小型稳健外层转成独立的原始变量 epigraph 约束，以 SLSQP 对照，不复用非负乘子对偶；二类外层枚举全部区间端点顶点。种子为 20261225，结果为 `cpu_checks.json`。这些核查不包含 SHD，不构成真实分类质量或训练速度证据。

## 6. 保证边界

输出约束只覆盖传入的有限 support 行；保护键只保护其张成空间中的线性分数。未见查询特征的合法概率、旧任务准确率、因果编码和持续编辑保留均不能自动推出。将未标注 query 特征加入 K 会成为另一个 transductive 协议，当前编辑器不接收它们。分类准确率不能由平方损失最坏值替代。

无偏置的线性读出不能在整个实向量空间上全局满足概率行和：输入零会得到行和零；即使只考虑同时含 x 和 −x 的特征域，两者也不可能同时有行和一。当前均值中心化固定键没有给出概率单纯形特征的全域结构，因此不能把有限 K 外推为整个网络的概率保证。一个不同模型可以要求特征非负且和为一、读出每行非负且和为一，此时输出是概率向量的凸组合；但那改变了冻结模型，需要单独验证，不是本轮结果。
