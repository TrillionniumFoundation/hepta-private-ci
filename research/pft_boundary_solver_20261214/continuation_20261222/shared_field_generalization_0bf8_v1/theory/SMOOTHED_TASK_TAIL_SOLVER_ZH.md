# 二次平滑任务尾部：可实现的共享场算法与原目标误差界

日期：2026-12-22。本篇将已有二次平滑、capped-simplex投影、包络梯度与强凸残差组合到 [TASK_TAIL_OBJECTIVE_ZH.md](TASK_TAIL_OBJECTIVE_ZH.md) 的完整softmax目标中，不声称新的一般CVaR算法。本文未执行科学检查器、拟合或模型，也没有读取新测试数据。

## 1. 固定目标和精确投影

固定父logits、表示、文章任务与父保护概率。每个文章内部先平均token交叉熵，记d_i(B)=ℓ_i(B)−ℓ_i(0)。设

\[
Q_k=\{q:0\le q_i\le1/k,\ \sum_iq_i=1\},\quad q_0=\mathbf1/n,
\]
\[
F(B)=\mu\|B\|_F^2/2+\gamma P(B)+T_k(d(B)),\quad
T_k(d)=\max_{q\in Q_k}q^\top d.
\]

μ>0、γ≥0，P为固定父分布到候选分布的KL。选择η>0，仅对任务最大化平滑：

\[
T_\eta(d)=\max_{q\in Q_k}
 \{q^\top d-\eta\|q-q_0\|_2^2/2\},\qquad
F_\eta(B)=\mu\|B\|_F^2/2+\gamma P(B)+T_\eta(d(B)).
\tag{1}
\]

对q完成平方，唯一最大化者为

\[
q_\eta(B)=\operatorname{Proj}_{Q_k}(q_0+d(B)/\eta).
\tag{2}
\]

令z=q₀+d/η、c=1/k，KKT给出

\[
q_i=\min\{c,\max\{0,z_i-\tau\}\},\qquad \sum_iq_i=1.
\tag{3}
\]

k=n时直接返回q₀。k<n时可对τ作固定预算二分；区间[min_i(z_i−c),max_i z_i]的两端质量分别为n/k与0。投影向量唯一，τ本身在某些顶点情况可能不唯一。

也可排序2n个断点z_i−c、z_i，有限扫描相邻区间。设当前上限集U和自由集J不变，J非空时候选为
τ=(Σ_{i∈J}z_i+c|U|−1)/|J|；
检查它是否落在该区间，再按式(3)构造q。J为空且c|U|=1时，该区间对应的q已经是投影。至多2n+1个区间，无需新的内层模型。

必须报告质量、cap、下界和KKT残差。实数定理要求q∈Q_k；F64容差是诊断，若要求严格数值上界，必须另包围可行性修复和计算误差。

## 2. 全局平滑偏差

因为q₀均匀且Σq=1，

\[
\|q-q_0\|^2=\|q\|^2-1/n\le1/k-1/n.
\]

任意k个坐标取1/k即可达到上界。于是对所有B，

\[
0\le F(B)-F_\eta(B)
\le\varepsilon_{\rm sm}:=\eta(1/k-1/n)/2.
\tag{4}
\]

若Bη*精确最小化Fη，则F(Bη*)−minF≤εsm：在Bη*处用F≤Fη+εsm，在原最优点用Fη≤F，再使用平滑目标最优性。k=n时偏差为0。这是训练目标差，没有提供未见任务保证。

## 3. 完整梯度与全局光滑常数

假设全部固定特征‖φ‖≤R。每个任务有

\[
\|\nabla\ell_i(B)\|_F\le G:=\sqrt2R,\qquad
\|\nabla^2\ell_i(B)\|_{\rm op}\le H:=R^2/2.
\]

这来自完整softmax概率差的范数≤√2和分类协方差Hessian≤I/2；任务内平均保持上界。P的Hessian也不超过H。

每个q对应的加权损失凸且权重非负，故Fη仍μ强凸。唯一q与包络定理给

\[
\nabla F_\eta(B)=\mu B+\gamma\nabla P(B)
+\sum_iq_{\eta,i}(B)\nabla\ell_i(B).
\tag{5}
\]

令J(B)各行为vec(∇ℓ_i(B))ᵀ，则‖J‖op≤√nG。投影非扩张性给
‖qη(B)−qη(C)‖≤√nG‖B−C‖/η。
将式(5)的差分为固定q下的梯度差与q的变化，分别界为H‖B−C‖和nG²‖B−C‖/η，因此

\[
L_\eta=\mu+(1+\gamma)R^2/2+2nR^2/\eta
\tag{6}
\]

是全梯度的安全全局Lipschitz上界。投影活动集合切换不影响连续梯度和此界。它可能很松，不是实测条件数或速度。

## 4. 近似内层、梯度误差与原始非光滑误差界

对可行q̂定义
a_B(q)=qᵀd−η‖q−q₀‖²/2，
δ_q=Tη(d)−a_B(q̂)。
η强凹性给‖q̂−qη‖≤√(2δ_q/η)。

一个只需排序n个数的可计算上界是

\[
s=d-\eta(\widehat q-q_0),\quad
E_q=T_k(s)-s^\top\widehat q\ge0,\qquad \delta_q\le E_q.
\tag{7}
\]

证明是凹函数一阶上界a_B(v)≤a_B(q̂)+sᵀ(v−q̂)，再对v最大化。若使用准确投影残差

\[
R_q=\eta\{\widehat q-
 \operatorname{Proj}_{Q_k}(\widehat q+\nabla_q a_B(\widehat q)/\eta)\},
\]

其中投影恰为式(2)，所以‖q̂−qη‖=‖R_q‖/η。

记ĝ=μB+γ∇P(B)+Σq̂_i∇ℓ_i(B)、r̂=‖ĝ‖。由J的范数界，

\[
\|\widehat g-\nabla F_\eta(B)\|
\le\sqrt nG\sqrt{2E_q/\eta}.
\tag{8}
\]

这给原目标上界

\[
F(B)-\min F\le\varepsilon_{\rm sm}+
\frac{(\widehat r+\sqrt nG\sqrt{2E_q/\eta})^2}{2\mu}.
\tag{9}
\]

但最终应直接核对基础尾部理论的更直接误差界：

\[
\zeta=T_k(d(B))-\widehat q^\top d(B)\ge0,\qquad
F(B)-\min F\le\zeta+\widehat r^2/(2\mu).
\tag{10}
\]

它对任意可行q̂成立，不要求先把q内层求到机器精度。证明：h_q=μ‖B‖²/2+γP+qᵀd为μ强凸，F≥h_q、F(B)=h_q(B)+ζ，对h_q在B处作强凸下界并完成平方即可。参数距离不超过√(2ζ/μ+r̂²/μ²)。

两种缺口的关系是

\[
\zeta\le\varepsilon_{\rm sm}+\delta_q
-\eta\|\widehat q-q_0\|^2/2
\le\varepsilon_{\rm sm}+E_q.
\tag{11}
\]

小E_q不代表B已求好，小r̂不替代ζ。普通F64算得的三个量必须标作数值诊断；没有计算误差包围时，不能把它们当严格向外舍入证明。

## 5. 父模型零点：优化条件与选择规则分开

F(0)=Fη(0)=0，qη(0)=q₀、∇P(0)=0，所以

\[
B_\eta^*=0\ \Longleftrightarrow\
n^{-1}\sum_i\nabla\ell_i(0)=0.
\tag{12}
\]

原非光滑问题则是存在某个q∈Q_k使Σq_i∇ℓ_i(0)=0。两条件不等价：某些冲突任务使原问题最优为parent，但均值梯度非零，平滑问题仍会给出非零解，甚至出现Fη<0而F>0。

因此应保留父模型作为候选，并比较原目标F。一个明确、可预先冻结的规则是：候选不合格或F(B)≥0时保留parent，F严格小于0且数值误差界合格才选候选，平局优先parent。所有原候选和失败照常保存。选择parent作为基线不证明原目标已求到规定最优精度，需单独报告候选的求解资格。新任务质量门槛仍另行验收。

## 6. 选定的可实现路线和接口

采用解析完整softmax梯度、32维投影和有预算的SciPy L-BFGS-B；复用已有B=0初值、F64、固定表示求解管线。每个目标调用先算全部任务d，求q，再构造同一个目标的梯度。以最终式(7)、式(10)验收，不把库的success字段替代误差界。

    prepare_tail_problem(train, protection, config) -> problem
    project_capped_simplex(z, k) -> q, projection_diagnostics
    value_gradient_tail(B, problem) -> F_eta, gradient, diagnostics
    diagnose_original_tail(B, q, problem) -> gap_diagnostics

训练token权重为q_i/(任务i行数)，没有额外1/n。保护仍使用原来的任务归一化权重并乘γ，μB只计一次。d_i的父损失常数不能丢掉，否则q会挑绝对困难任务而非相对恶化任务。

精确内层下，包络梯度不需要dq/dB。近似内层下得到ĝ，必须同时报告E_q与ζ。诊断至少保留原F、Fη、d、q、T_k、r、E_q、ζ、质量/cap/KKT残差、数据/表示身份和全部调用次数。最终任务均值与目标应另行复核。当前拟实现的独立检查使用另一种投影、另一种 logsumexp 路径，以及两个固定方向的有限差分；这只核对所选方向，不等同于逐元素重建完整梯度。若以后声称独立完整梯度误差界，须另行保存相应计算和成本。

本轮固定方案是n=32、k=8、μ=.1、γ=1、η=.01、q₀均匀、R≤1。因此εsm=0.00046875，Lη上界6401.1。不做η网格。根代理确定的F64诊断阈值为可行性/E_q 1e−12、r≤1e−6、原gap≤.001；原F须严格小于0、保护KL≤.02才选择非父候选，平局优先parent。full与bias各使用同一μ=.1、γ=1、η=.01、零初值及同预算的一次拟合；仅两臂同时达到资格时解释特征差异。完整优化器预算须在运行前由根代理协议冻结。达到预算但未合格时保存不合格终点，不自动增加预算、缩小η或更换数据。

每步仍计算64训练行和32保护行的完整50304词表概率。训练概率可缓存，避免求q后重复softmax。96×50304个F64数约38.6MB；此外还有父logits、保护概率、工作数组和优化器历史，历史长度10的两组452736维F64向量另约72.4MB。所有初始化、模型观测、目标/梯度调用、投影和最终验证成本均须报告。此阶段可以只复用已保存训练/保护数组；它不会由此产生新的测试质量证据。

## 7. 当前bias模型中的一个必要解释

若φ第一列恒为1/√2、词表bias自由，训练标签集合A严格小于全部词表，则任意未出现词v的初始加权bias梯度为
(1/√2)Σ_iq_i mean_j p₀,ij(v)>0。
所以任何q∈Q_k都不能使完整初始梯度为零。64个训练token不可能覆盖50304个词，因而这一结论适用于当前rank8+bias合同。

显式地令v=1_A−(|A|/m)1，并加入bias logit变化tv。对每个训练token，

\[
\Delta{\rm NLL}=\log[p_0(A)+(1-p_0(A))e^{-t}]<0,\quad t>0.
\]

正则与固定父保护KL在0处以二阶起步，故足够小t使F_k<0，仅bias即可产生共同训练改进。对标签不在A的未来token，同一变化却为
log[p₀(A)e^t+1−p₀(A)]>0。
因此仍须保留bias消融和新的任务验收，训练最差任务下降不单独证明可迁移特征已学得。这个推论不自动适用于无bias或精确保护子空间的另一种head构造。

## 8. 与已有验证的关系

已有共享场数学4331项检查与有限任务尾部2335项检查各自保留原范围；本文不重跑它们，也不把它们作为尚未执行平滑实现的通过记录。下一实现需要核对投影、Fη/原F、包络梯度、E_q与ζ；源和预算冻结后才能执行。k、η、停止标准或选择规则不能根据后续测试结果调整。
