# 物理输出组合的 entropic NDU 条件最优性与可核误差界

状态：自导条件命题；没有新模型、样本、训练、数值求解或实际组合收益。
本页区分同时执行/组合的物理权重 w 与随机选择一个动作的概率 p；不假定自然任务满足线性 Gaussian law。
Merton (1971) 是连续时间组合控制的历史参照 [1]；以下有限步公式不是其连续时间定理的无条件移植。

## 1. 共同信息、真实联合 law 与可微条件

固定充分信息态 s，w 必须在尚未发生且不可观察的创新 xi 之前选择；K 非空、紧、凸且不随这次 xi 改变。
共同参考概率 P 不依赖 w。R(w,xi) 是固定评价目标下的完整净结果，包含联合生成、decoder、质量、真实费用和 continuation 的全部依赖。
质量/scorer、风险参数、费用单位与完成要求先固定；把可训练 scorer 加常数不是输出改善。
若真实 law 随 w 变化，应以共同 P 下正确的可微重参数化表示整个结果，或在导数中保留 law 的 score/边界项。
令 eta>0，且对所用 w 有 0<Z(w)=E_P exp(-eta R(w,xi))<infinity，并定义

\[
J(w)=-\eta^{-1}\log Z(w),\qquad
\frac{dQ_w}{dP}=\frac{e^{-\eta R(w,\xi)}}{Z(w)}.
\tag{1}
\]

微分结论要求 R 在 K 的邻域几乎处处 C2，并有可积共同包络控制 exp(-eta R) 及其一、二阶导数。
一个充分版本是该邻域内 e^(-eta R)(1+||grad R||^2+||Hess R||) 受同一可积随机量支配。
由支配微分和商法则，

\[
\nabla J=E_{Q_w}\nabla R,\qquad
\nabla^2J=E_{Q_w}\nabla^2R-\eta\,\operatorname{Cov}_{Q_w}(\nabla R).
\tag{2}
\]

若改用固定支持上的可微密度 p_w，Q 也改为对该 p_w 的指数倾斜；未重参数化的正确一阶式为 E_Q[grad_w R-eta^(-1)grad_w log p_w]。
此时 Hessian 还含 score 导数和交叉项；不能仍直接用(2)。移动支持也须另外处理边界。

## 2. 凹性、存在性与最优条件

若完整 R(w,xi) 对 w 逐路径凹，则(2)两个 Hessian 项均半负定，所以 J 凹。
这里需要的是完整净结果的凹性；encoder、生成核或 decoder 的非线性可能破坏它，不能只凭费用凸就下结论。
K 紧且 J 连续保证最优解存在。若任意非零可行弦方向 d 的限制函数在弦内满足 d^T Hess J d<0，则 J 在 K 上严格凹，最优解唯一。
严格条件只需在 K 的有效仿射方向上成立；不可行方向的曲率不决定唯一性。
可微凹目标的精确必要充分条件是

\[
\nabla J(w^\star)\cdot(w-w^\star)\le0
\quad\hbox{for every }w\in K.
\tag{3}
\]

充分性来自凹函数的一阶上界，必要性来自每条可行线段的右导数。一般非凹模型中的驻点不满足全局最优保证。

## 3. 线性 Gaussian 子类的精确解及约束

设 R(w,xi)=w^T Y-c(w)，Y 联合服从 N(mu,Sigma)，Sigma 为共同协方差，c 为确定凸函数。
Gaussian 指数矩给出精确值

\[
J(w)=\mu^Tw-c(w)-\frac{\eta}{2}w^T\Sigma w.
\tag{4}
\]

共享噪声的交叉协方差属于 Sigma；将其删成对角矩阵会改变问题。
若 c(w)=kappa^T w、Sigma 正定，且只考虑 1^T w=1 的仿射约束，解为

\[
w^\star=\eta^{-1}\Sigma^{-1}(\mu-\kappa-\lambda\mathbf1),\qquad
\lambda=\frac{\mathbf1^T\Sigma^{-1}(\mu-\kappa)-\eta}
{\mathbf1^T\Sigma^{-1}\mathbf1}.
\tag{5}
\]

它是非负 simplex 的解仅当所得坐标非负；称 interior 解还要求全正。有额外预算时还须检验可行性；此仿射最优点若可行，仍为该子集最优，若不可行则使用(6)。
不能将负坐标直接截零再归一化并声称仍为最优。
对 K={w>=0,1^T w=1,b_cost^T w<=B}，正确 KKT 形式为

\[
\nabla J(w^\star)-\lambda\mathbf1-\rho b_{\rm cost}+\nu=0,\quad
\rho\ge0,\ \nu\ge0,\quad
\rho(b_{\rm cost}^Tw^\star-B)=0,\quad \nu_iw_i^\star=0.
\tag{6}
\]

同时要求原始可行性；该非空多面体的法锥表述与(3)等价。一般非多面体约束应另核相应约束资格条件。
效用费用 c 与资源预算 b_cost 的单位和系数分别声明，不能因为二者都叫 cost 就替代。

## 4. 非 Gaussian 情况下的统一均值—方差余项

仍设 R=w^T Y-c(w)，但不假定 Gaussian。要求每个真实 Y_i 几乎处处 |Y_i|<=M，且 w 在非负 simplex 中。
于是 X=w^T Y 在[-M,M]。令 f_w(t)=log E exp(tX)，有
f'_w(0)=E X、f''_w(0)=Var X，且 f'''_w(t)=E_t[(X-E_t X)^3]。
倾斜后 X 仍在同一区间，所以 |f'''_w(t)|<=8M^3，对全部 w 和实数 t 一致。
在 t=0 展开到二阶、代入 t=-eta，再除以 eta，得到

\[
\left|J(w)-\left(\mu^Tw-c(w)-\frac{\eta}{2}w^T\Sigma w\right)\right|
\le\delta:=\frac43\eta^2M^3.
\tag{7}
\]

这是保守统一界，不宣称常数最优；当 eta M 大时可完全无信息。
有限样本的最大值不是总体几乎处处 M。没有有效总体范围或其它指数矩余项界，就不能把(7)当真实误差界。
本节与第3节是不同子类；非退化 Gaussian 无有界支持，第3节用的是精确指数矩，不需要(7)。

## 5. 估计误差和内层优化误差的分离

在同一 K（为 simplex 的闭凸子集）与同一冻结评价目标上，假设真实均值/协方差/费用满足
||mu_hat-mu||_infinity<=e_mu、||Sigma_hat-Sigma||_op<=e_Sigma、sup_K|c_hat-c|<=e_c。
定义估计代理 J_hat(w)=mu_hat^T w-c_hat(w)-(eta/2)w^T Sigma_hat w。
因为 ||w||_1=1、||w||_2<=1，(7)及三角不等式给

\[
\sup_{w\in K}|J(w)-\widehat J(w)|
\le e:=\delta+e_\mu+\frac{\eta}{2}e_\Sigma+e_c.
\tag{8}
\]

若真实子类为第3节 Gaussian，可在(8)取 delta=0。
若 w_hat 属于 K 且真正满足 sup_K J_hat-J_hat(w_hat)<=epsilon_opt，则

\[
0\le\sup_{w\in K}J(w)-J(\widehat w)\le2e+\epsilon_{\rm opt}.
\tag{9}
\]

证明在真最优点与 w_hat 各付一次(8)，中间付一次代理的全局次优界。
若真实 sup 未达到也可用趋近序列；本页紧性/连续性已经保证达到。
Sigma_hat 半正定且 c_hat 凸会保留代理凹性；若作 PSD 投影，其相对真实 Sigma 的误差必须计入 e_Sigma。
非凸代理也可用(9)，但需确实给出全局 epsilon_opt；一次梯度、局部驻点或训练 loss 下降不能替代它。
统计上界必须对冻结候选所需全域有效，并合并为同一置信事件；不能把自适应挑选后单点误差当 uniform e。
若新特征或组合机制增加真实费用，应重算 c 与 K，不能免费沿用原可行类包含结论。

## 6. 动态 entropic 备份与一般 NDU 的边界

在共同充分信息态、固定 eta、现金可加的 entropic 子类，给定真实 continuation V_next，
令 R(w,xi)=r(s,w,xi)+V_next(S'(s,w,xi))，则(1)恰是该动作的条件一步备份。
该现金分解须与信息时序相容：已累计净收益当前可测；隐藏过去收益与未来相关时，先构造正确风险加权信息态并重新证明备份，不能直接删去过去权重。
现在(2)的梯度包含 r、S'、V_next 以及其重参数化 law 的全部依赖。
使用(2)(3)宣称该步凸优化仍须整个 R 逐路径凹；只证明 r 凹或只拟合 V 的梯度不够。
若 V_next 是 critic，必须另外给 continuation/operator 误差；旧 critic 下的最优不自动是真 Bellman 最优。
将逐步最优提升为有限预算反馈最优，还需单调、充分状态、合法 STOP/completion、有限层或 non-Zeno 尾控制，以及按状态可拼接的反馈类。
共享85/90或一般神经参数类通常不具这种拼接性；逐状态解未必可同时表示，不等于网络训练全局最优。
STOP 若尚需 decoder/输出完成，必须先纳入其随机质量和实际收费；reserve 只保证资源可行，不再重复减费。
固定根单位的折现应一致并入 r、V；改变风险参数或时间单位时重新核递推。
一般含 g_y/g_z 的递归 NDU 及其 implicit scheme 使用其真实算子、Jacobian 与比较条件，不因记号相似就满足(1)。
它的误差传播接《NDU_CLOSED_LOOP_ERROR_BUDGET_ZH.md》，不能直接代入本页 CE 的 Hessian 或均值—方差式。

## 7. 同时组合与动作彩票

若尚未观察未来结果时随机选择一个动作 A，P(A=a|s)=p_a，则其 entropic partition 为 sum_a p_a E exp(-eta R_a)。
在整个 simplex 上 min_p sum_a p_a U_a=min_a U_a；有赔率、共享网络或其它耦合约束时不再能任取 Dirac。
只执行所选动作不会自动获得未执行输出之间反相关的对冲收益。
反例取共同 Z=+/-1 各半，两个可同时组合的结果 Y_1=Z、Y_2=-Z：物理 w=(1/2,1/2) 给确定0，CE=0。
在看见 Z 前独立公平选一个输出，则结果仍为+/-1各半，CE=-log(cosh eta)/eta<0。
若允许先观察 Z 再选，是另一信息时序；若同时执行两个输出增加费用，也须在 R 与预算中计入。
因此真实多输出物理动作 w 应先定义联合执行和评价；policy p 是选这些动作的另一层变量。

## 8. 文献与本页结论的适用范围

[1] Robert C. Merton, “Optimum Consumption and Portfolio Rules in a Continuous-Time Model,” Journal of Economic Theory 3(4), 373–413 (1971).
正式书目与 DOI：[出版社](https://www.sciencedirect.com/science/article/pii/002205317190038X)，[DOI](https://doi.org/10.1016/0022-0531(71)90038-X)。
官方开放全文：[MIT 工作论文版（1970，no.58）](https://dspace.mit.edu/bitstreams/62450091-e2fd-4838-86e3-b049a0993ae4/download)，[馆藏与版本信息](https://dspace.mit.edu/entities/publication/45b93de3-551e-475d-9d42-4724ecd84484)。
本轮核对出版社书目和 MIT 版本/全文链接；未重新审阅该论文连续时间证明，MIT 版也不冒称1971期刊版逐字相同。
(1)–(9)由本页明确假设直接推导；没有把任何自然生成模型声明为 Gaussian、线性、凹或已完成真实闭环改善。
全部已有 teacher/Natural36/四态机制的正负结果不变；本页新增的是条件最优性、误差拆分和实施前必须核验的接口。
