# NDU 多输出组合：仿射子问题、精确最优性与动态训练接口

本稿固定“输出组合”的随机对象，建立一个可精确验证的连续权重基准，并接回既有全局 NDU 训练和费用区间方法。所有结论均注明策略类；本稿未使用真实多模态模型的执行数据。

## 1. 同一情景内的组合

设各输出净收益为随机向量 \(R=(R_1,\ldots,R_d)\)，与随机基准 \(a\) 共同具有有限二阶矩。权重必须产生同一情景内实际可实现的净终值
\[
Y(w)=a+R^\top w,\qquad w\in A,
\]
其中 \(A\) 为非空紧凸集，例如非负 simplex 或带预算的 polytope。权重变化时 \((a,R)\) 的联合分布固定；线性计分与费用分摊需要实际任务定义支持。令
\[
a_0=E[a],\ \mu=E[R],\ \Sigma=\operatorname{Cov}(R),\
c=\operatorname{Cov}(R,a),\ v_a=\operatorname{Var}(a),
\]
\[
M(w)=a_0+\mu^\top w,\quad q(w)=v_a+2c^\top w+w^\top\Sigma w,
\quad J(w)=M(w)-\beta\delta(\sqrt{1+q(w)/\delta}-1).
\]
要求 \(\beta\ge0,\delta>0\)。共同随机费用进入 \(c,v_a\)，不能因为它对候选相同就从风险项删除。这里不需要 Gaussian 分布。

## 2. 凹性、存在性和二阶锥表示

**命题 1。** \(J\) 连续、可微且凹，在 \(A\) 上取得最大值。若 \(\beta>0\)，且对 \(A-A\) 中每个非零方向 \(u\) 都有 \(u^\top\Sigma u>0\)，最优解唯一。

**证明。** 写 \(r=\sqrt{\delta+q(w)}\)、\(d=c+\Sigma w\)。则
\[
\nabla J=\mu-\beta\sqrt\delta\,d/r,\qquad
\nabla^2J=-\beta\sqrt\delta\,[\Sigma/r-dd^\top/r^3].
\]
协方差 Cauchy–Schwarz 给出
\[
(u^\top d)^2=\operatorname{Cov}(u^\top R,Y(w))^2
\le (u^\top\Sigma u)q(w).
\]
方括号的二次型至少为 \(\delta u^\top\Sigma u/r^3\ge0\)，故凹性及所述严格性成立。紧性和连续性给出取得性。此结论不要求 \(\beta(U-L)\le1\)；该条件用于费用盒坐标单调性和既有区间 consumer 的裁剪。证毕。

令 \(\Gamma=\operatorname{Cov}((a,R^\top)^\top)=BB^\top\)、\(t(w)=(1,w^\top)^\top\)。若 \(A\) 可用线性或二阶锥约束表示，原问题等价于
\[
\max_{w\in A,s}\ a_0+\mu^\top w+\beta\delta-\beta\sqrt\delta\,s,
\qquad \|(\sqrt\delta,(B^\top t(w))^\top)^\top\|_2\le s.
\]
\(\beta>0\) 时最优 \(s\) 取该范数；\(\beta=0\) 时消去不影响目标的 \(s\)，得到均值的线性最大化。有限情景可直接使用带概率权重的中心化情景矩阵，保留模态之间的情景对应关系。

如果动作改变未来分布、decoder 质量非线性或费用非仿射，需要相应模型及误差桥接。这些前件不由一次锥求解自动成立。

## 3. 可核验的连续类最优差

凹性给出 \(J(w)-J(\bar w)\le\nabla J(\bar w)^\top(w-\bar w)\)。因此可行 \(\bar w\) 的全局最优性等价于右侧对全部 \(w\in A\) 非正。对 \(A=\{w:Fw\le g,Gw=h\}\)，充分的乘子见证为
\[
\bar w\in A,\quad\nu\ge0,\quad\nabla J(\bar w)=F^\top\nu+G^\top\eta,\quad
\nu_i(F_i\bar w-g_i)=0.
\]
此充分条件不需要 constraint qualification；主张乘子必然存在时，需另核其前件。

在 simplex 上写 \(b=\nabla J(\bar w)\)，则
\[
0\le\max_{w\in\Delta_d}J(w)-J(\bar w)\le\max_i b_i-b^\top\bar w.
\]
若仅有向外梯度区间 \(b_i\in[\ell_i,u_i]\)，由 \(\bar w_i\ge0\) 得上界
\[
\max_i u_i-\sum_i\bar w_i\ell_i.
\]
有理根见证 \(s>0,s^2=1+q(\bar w)/\delta\) 可使梯度和 KKT 检查完全使用有理数。一般根区间可使用整数平方根；协方差分量为负时，必须比较两个除法端点后再定方向。

## 4. 连续组合严格优于离散菜单的精确例子

令 \(Z\) 等概率取 \(-1,+1\)，
\[
R_1=19/40+Z/4,\quad R_2=2/5-Z/4,\quad
a=0,\quad\beta=1,\quad\delta=1/16.
\]
令 \(w=(x,1-x),0\le x\le1\)。全部情景终值在 \([3/20,29/40]\)，故 \(\beta(U-L)=23/40\le1\)。直接计算
\[
J(x)=2/5+3x/40-(\sqrt{1+(2x-1)^2}-1)/16,
\]
\[
J'(x)=3/40-\frac{2x-1}{8\sqrt{1+(2x-1)^2}},\qquad
J''(x)=-\frac1{4(1+(2x-1)^2)^{3/2}}<0.
\]
唯一最优为
\[
\boxed{w^*=(7/8,1/8),\qquad J(w^*)=9/20.}
\]
其情景终值为 \(89/320,209/320\)，均值 \(149/320\)，方差 \(9/256\)，风险根 \(5/4\)，风险扣除 \(1/64\)。完整梯度两分量均为 \(7/16\)，simplex 最优差见证恰为零。

固定菜单 \(x\in\{0,1/2,1\}\) 中，最佳为 \(x=1\)，值为 \((43-5\sqrt2)/80\)。连续最优与菜单最优的类差为
\[
(5\sqrt2-7)/80>0,
\]
由 \(50>49\) 可精确判定；菜单内 \(x=1\) 优于 \(x=1/2\) 则由 \(64>50\) 判定。有限菜单的全局最优不自动消除连续类差。最优权重有三位二进制小数，适合验证 HIA 精确控制头；它本身不构成 HIA 实际运行或模型效果证据。


## 5. 同时输出的组合与随机挑选一个输出

上述方差是 \(w^\top\Sigma w\)。若实际流程先独立抽取 \(I\sim w\)，再只交付 \(R_I\)，则
\[
\operatorname{Var}(R_I)=\sum_iw_iE[R_i^2]-(\sum_iw_i\mu_i)^2.
\]
这与同一情景内同时组合的方差不同。例如 \(R_1=1/2+Z/2,\ R_2=1/2-Z/2\)，等权同时组合恒为 \(1/2\)，方差为零；独立随机挑选的终值等概率为零或一，方差为 \(1/4\)。

更一般地，设已固定的策略终值分布为 \(P_i\)，其均值和方差为 \(\mu_i,v_i\)。在观察收益前用与环境独立的随机数选择其中一个策略，得到分布混合 \(P=\sum_iw_iP_i\)。全方差公式给出
\[
v_P=\sum_iw_iv_i+\sum_iw_i(\mu_i-\mu_P)^2\ge\sum_iw_iv_i.
\]
风险函数 \(K(v)=\beta\delta(\sqrt{1+v/\delta}-1)\) 在非负半轴上递增且凹，因此
\[
K(v_P)\ge K(\sum_iw_iv_i)\ge\sum_iw_iK(v_i).
\]
故有
\[
\boxed{J(P)\le\sum_iw_iJ(P_i)\le\max_iJ(P_i).}
\]
这个不等式适用于所述独立策略混合，不限制使用合法新观测后采取不同动作的自适应策略。它说明：仅把“模态权重”解释成 softmax 抽签，并不能得到同情景组合的对冲收益。实际多输出系统必须明确：权重究竟控制交付量、算力分配、特征融合、编辑幅度还是随机路由；每一种解释都需要其自己的终值模型。

## 6. 接回全局动态训练：固定接触参数后的二次子问题

对 \(\beta>0\)，既有全局辅助表示可以写为
\[
J(\pi)=\sup_{\lambda>0,m\in\mathbb R}F(\pi;m,\lambda),
\]
\[
F=(1+2\lambda m)E[Y^\pi]-\lambda E[(Y^\pi)^2]
-\lambda m^2+\beta\delta-\delta\lambda-\frac{\beta^2\delta}{4\lambda}.
\]
接触参数为
\[
m_\pi=E[Y^\pi],\qquad
\lambda_\pi=\frac{\beta}{2\sqrt{1+\operatorname{Var}(Y^\pi)/\delta}}.
\]
证明可直接配方：对固定 \(\pi\)，先在 \(m\) 上最大化得到 \(-\lambda\operatorname{Var}(Y^\pi)\)，再对正 \(\lambda\) 使用二次项的算术—几何均值等式。若 \(\beta=0\)，使用均值目标，不能把 \(\lambda=0\) 直接代入含倒数的表示。

训练时在旧策略接触点 \((m_0,\lambda_0)\) 求改进，则
\[
F(\pi_1;m_0,\lambda_0)\ge F(\pi_0;m_0,\lambda_0)
\Longrightarrow J(\pi_1)\ge J(\pi_0).
\]
这是由 \(J(\pi_1)\ge F(\pi_1;m_0,\lambda_0)\) 及旧策略接触等式得到的充分条件。若接触点或求解仅近似成立，应扣除已有的接触差和求解误差界，不能把经验增长直接写成总体增长。

在本固定参数辅助控制问题中，推理沿整条轨迹使用初始全局目标的 \(m,\lambda\)。给定合法观测历史 \(h\)，若实际剩余终值模型确为
\[
Y=a_h+R_h^\top w,
\]
且 \((a_h,R_h)\mid h\) 的联合分布在本子问题中固定，则条件辅助目标中与 \(w\) 有关的部分为
\[
\left[(1+2\lambda m)E[R_h\mid h]
-2\lambda E[a_hR_h\mid h]\right]^\top w
-\lambda w^\top E[R_hR_h^\top\mid h]w.
\]
这是凸约束上的凹二次最大化。这里使用**原始二阶矩** \(E[R_hR_h^\top\mid h]\)，不是协方差；已经发生且与最终收益相关的费用和前缀收益须进入 \(a_h\)。每个时刻重算一个新的条件 NDU 并独立最大化，一般会改变原来的全局预承诺目标。

如果当前动作还改变未来状态转移、后续解码策略或可用信息，上式只在已说明的局部模型中成立，整体仍需既有的状态扩充和动态控制方程。可把这个二次子问题或第 2 节的锥问题用于产生控制头目标、筛选 WSP 权重编辑候选和验证局部求解器；它不构成任意非线性大模型全局权重的闭式解。

## 7. 无预算时的精确边界

取确定性 \(a\)、正定 \(\Sigma\)、\(\beta>0\)，暂令 \(w\in\mathbb R^d\)。定义 \(S=\mu^\top\Sigma^{-1}\mu\)。固定 \(z=\sqrt{w^\top\Sigma w}\) 时，Cauchy–Schwarz 给出 \(\mu^\top w\le\sqrt S\,z\)，非零 \(\mu\) 时在 \(w\) 沿 \(\Sigma^{-1}\mu\) 取等。因此只需求解
\[
a+\beta\delta+\sup_{z\ge0}
\{\sqrt S\,z-\beta\sqrt\delta\sqrt{\delta+z^2}\}.
\]

- 若 \(S<\beta^2\delta\)，唯一最优为
  \[
  w^*=\frac{\Sigma^{-1}\mu}{\sqrt{\beta^2-S/\delta}},\qquad
  J(w^*)=a+\beta\delta-\sqrt\delta\sqrt{\beta^2\delta-S}.
  \]
- 若 \(S=\beta^2\delta\)，上确界为 \(a+\beta\delta\)，有限权重不能取得。
- 若 \(S>\beta^2\delta\)，目标沿上述方向无界。

第一种情形的 \(\mu=0\) 给出 \(w^*=0\)，同一公式仍成立。这里允许无界权重，因此没有假设在整个策略类上存在统一有界终值支持。本节揭示了实际算力、输出数量、延迟、非负性与费用预算约束的数学作用；不能凭风险项存在就推断所有开放控制问题都有最优策略。

## 8. 从这个基准进入真实多模态系统

实现时应固定情景配对与终值含义：encoder 的输出决定可观测初始状态，控制头读取当前状态、剩余预算和全局辅助参数，选择可执行动作；decoder 和 Hepta cell 执行动作，记录所有尝试的终值质量与实际费用。只有计分和费用在同一情景内确实符合仿射结构时，才直接调用本稿的连续组合 oracle。非仿射残差应进入模型误差界或真实比较。

对仿射子问题，可用浮点求解器提出候选，再独立核对可行性与第 3 节向外舍入的最优差。第 4 节提供一个无需浮点容差的有理数真值。HIA 可以实现情景归约、矩阵运算、预算约束和最优差检查；是否提升性能，需要同语义 Rust/CPU 参考结果和实际原生编译、链接、执行数据。

真实 NDU 改进还需要独立的评价层。先冻结候选策略类及评价设计，再使用满足既有条件的新评价样本，保留失败、取消和 UNKNOWN 尝试的原始分母及费用区间。在同一有效覆盖事件内，若新策略总体 NDU 的下界大于旧策略上界，则可推出严格改进；第 2 节凹性本身不要求 \(\beta(U-L)\le1\)，但既有费用区间 consumer 的坐标单调性路线要求该条件。连续类的总体最优差另需统一控制估计误差或覆盖误差，有限候选统计界不能自动覆盖全部权重。

当前新增的结果是：仿射连续输出组合的存在性、严格性、锥表示和可核验最优差；随机独立混合的上界；与固定全局接触参数相容的条件二次子问题；以及一个连续类严格优于固定菜单的精确算例。实际 encoder、decoder、费用数据和原生执行资格仍由各自的集成与实验记录决定。

## 9. 仓库依据与关联交付

本稿的命题及算例均在上文给出证明。以下是接入目标的已发布项目材料：

- [训练、权重编辑与推理契约（固定提交）](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/c30bd0e6cf4ad09688f916a958c3dcc8cee41a0e/research/ndu_completion_20261219/global_ndu_mm_acceptance_r399/training_inference_contract_v1/TRAINING_WEIGHT_EDITING_INFERENCE_ZH.md)。
- [矩、费用和求解误差桥接提交](https://github.com/TrillionniumFoundation/hepta-private-ci/commit/872b871757c5e0f5925d24f9c7c82ffb38fa71e7)。
- [经验费用区间包络证明提交](https://github.com/TrillionniumFoundation/hepta-private-ci/commit/349c0b0c3f8c546af41467682e71f7f7fcc6fb5b)。
- [精确有理数费用包络 consumer 与 13 项功能测试提交](https://github.com/TrillionniumFoundation/hepta-private-ci/commit/0672ff4b5b9d425dc7f3e202e8397a7da0e16b7d)。

本稿不改变已经冻结的 7 个 Colab sequence-cell 用例和既有 UNKNOWN 请求；新增算例与上述原始实验分别保留身份。

