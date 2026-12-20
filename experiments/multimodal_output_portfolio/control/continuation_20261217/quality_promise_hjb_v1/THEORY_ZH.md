# 全局递归 NDU 的质量承诺与 Merton 子问题

## 1. 原问题与固定策略等价性

每个请求 x 有四模态底线 kappa(x)。策略 pi 产生终值 Phi 和质量 Q∈[0,1]^4，目标是最大化请求条件下的递归 NDU U_0(pi)，约束 E_pi[Q_m|x]≥kappa_m(x)。训练集平均作用于各请求已计算的 U_0，不额外增加非线性风险层。

固定公开过滤 F_t，先假设 Q 在 F_T 可测，且固定请求后 F_0 平凡（本构造亦只需较弱条件 E[Q|F_0]=E[Q|x]）。固定策略满足 E Q≥kappa，当且仅当存在适应、可积的 B_t∈[0,1]^4，满足 B_0=kappa、E[B_{t+1}|F_t]≥B_t、B_T≤Q。

充分性由塔式期望：kappa≤E B_T≤E Q。必要性令 q_m=E Q_m；q_m>0时取 B_t,m=(kappa_m/q_m)E[Q_m|F_t]，否则 kappa_m=0且取B_t,m=0。比例在[0,1]，所以B有界、为martingale、终端≤Q。这个缩放构造不会像直接减去常数那样产生负promise。另一种合法选择是B_t=E[Q|F_t]，此时B_0≥kappa、B_T=Q。若F_0比请求信息更细，而原约束仍只按请求条件化，则使用E[B_0|x]≥kappa而不是额外要求每个F_0状态都达到同一kappa；同一比例构造满足该初始均值。

**终端信息条件：** 若Q不在执行者F_T可测，应将终端约束改为B_T≤E[Q|F_T]，或明确在所有动作后加入评价披露。私有审计不等于actor已经观察到Q，不能提前公开target、私有J、误差状态或票字。若J均匀取0/1、Q=J，公开根promise为1/2；把私有条件质量J塞入公开根就泄露了J。

当前桥的准确含义因此是：public_view给完整公开事件条件下的期望/区间；private monitor可以另核E[Q|公开历史,J]和DONE后的真实Q，不能把私有值回写actor或新增风险层。未知错误率时，公开精确point与continuation不应被伪造。

## 2. 有限 Bellman 与拼接条件

对完整公开状态h、合法动作a、物理转移P_a和单调递归算子R_h^a，在可行域内写

V_n(h,b)=sup_{a,b'(·)} R_h^a((V_{n+1}(h',b'(h')))_h'),

约束 sum_h' P_a(h'|h)b'(h')≥b，且每个正概率后继(h',b'(h'))可行。终端V_T(h,b)=Phi(h)当b≤Q(h)，域外不可行；Q未公开时使用上一节的正确条件终值。约束使用普通物理期望，不能换成NDU的边际风险权重。

等价动态规划额外要求：状态/动作/承诺遵守原过滤；策略族对条件化、停止和可观察分支拼接封闭；局部选到的后继能组成原策略族中的同一策略；可测近似选择以及R对后继值的连续性/从下连续性成立，或后继最优实际达到。有限树中上界来自后继值不超过V；epsilon近优拼接、单调性及从下连续性给下界，实际达到时无需近似极限。仅单调不足：后继可取1−1/n而R(y)=1{y≥1}时，真实根sup为0而R(sup)为1。共享NN的逐分支最优参数一般不能拼成同一theta，故不自动满足这些条件；不满足时，放松后的Bellman可只是更大策略族的上界。

隐藏私有记忆J还要求真实belief或处方控制表示。相同embedding、相同一阶矩或相同某时刻值均不足以合并不同后验/未来承诺。不得把原隐藏列直接改成公开Markov动作。

例：两分支各概率1/2，终端Q为0或1，根底线1/2。原问题可行，分支promise为0和1；每次观察后重设floor=1/2会错误排除Q=0分支。只约束数据集平均则又放松逐请求质量目标。

## 3. NDU与Lagrangian不能交换

训练的根Lagrangian是
L(pi,lambda)=U_0(pi)+sum_m lambda_m(E_pi Q_m−kappa_m), lambda≥0。
参数上升、乘子下降，在违反floor时增大惩罚；非凸共享网络不因此获得强对偶或全局最优。

一般不等于 U_0(Phi+sum lambda Q)−sum lambda kappa。单层R(X)=E X−alpha Var X即有

R(X+lambda Q)−R(X)−lambda E Q
=−alpha(2lambda Cov(X,Q)+lambda²Var Q)。

取X=Q∈{0,1/2}等概率、alpha=1/4、lambda=1/2，输入都仍在[0,1]。前者分开计算为23/64=92/256，合进风险终值为87/256，差−5/256。后者额外惩罚质量波动和协方差，改变原问题。多层递归还会继续传播差异。因此实际接口分别传播NDU值与普通条件质量；其他增广对偶递推须另证。

## 4. 连续时间扩状态

额外假设公开过滤有适当Brownian martingale表示、完整Markov状态满足dS=b(S,a)dt+Sigma(S,a)dW、终端质量可评价、所用过程为真martingale且可积。固定策略的有界promise可表示为

dB=K dW, B_0=kappa, B_T≤Q(S_T), B_t∈[0,1]^4。

K每行平方可积，受同一过滤和可行域限制。若有未由W生成的随机性，需正交martingale项；跳过程需相应补偿随机测度。不可省略这些信息。

令递归BSDE为dU=−f(t,S,a,U,Z)dt+Z dW。增广X=(S,B)、Gamma=[Sigma;K]。在可行域内部、V足够光滑且动态规划/验证条件成立时，形式HJB是

0=V_t+sup_{a,K admissible}{
 b·V_S +1/2 tr(Sigma Sigma^T V_SS)
 +tr(Sigma^T V_SB K)+1/2 tr(K^T V_BB K)
 +f(t,S,a,V,Sigma^T V_S+K^T V_B)}。

因此Z还包含K^T V_B，不能只用Sigma^T V_S。K是质量承诺的辅助控制，不是新增媒体噪声。终端域为b≤Q(s)；域外不可行。边界处需保持可达性，不能任意套内部无约束sup。无界K、退化扩散和不连续终端会影响粘性边界和终端极限；本稿不宣称一般Hepta神经过程已有经典解、唯一性或平滑性。

期望约束的扩状态方法有已发表文献[1–3]依据。本节四质量与递归生成元的组合是在本稿条件下推导；不把文献各自模型的定理直接移作本项目完整验证。

## 5. 对 Merton 型局部求解的实际修改

考虑特例dS_i=u_i mu_i dt+sqrt(u_i)sigma_i·dW，u_i≥0、sum u_i≤1，令v_i=sqrt(u_i)。风险项为−gamma||Z||²/2，成本u_i c_i只扣一次。先固定K与critic全部导数，令z_B=K^T V_B，则相关Hamiltonian为

H(v;K)=v^T Mv+ell(K)^T v+C_0(K),

M_ij=1/2(sigma_i·sigma_j)(V_{S_iS_j}−gamma V_{S_i}V_{S_j})
 +1{i=j}(mu_i V_{S_i}−c_i),

ell_i(K)=sigma_i·(K^T V_{S_iB}−gamma V_{S_i}z_B),

C_0(K)=1/2 tr(K^T V_BB K)−gamma||z_B||²/2。

可行集v≥0、||v||≤1，再加真实动作与可达性约束。其他f项若依赖v/K，还需原样加入。**即使没有物理未受控噪声，promise扩散也通常产生线性项。** 未证明ell=0时，不能继续用只看最大特征向量的纯二次规则。

一个可解析的内部消元特例：定义

A=V_SS−gamma V_S V_S^T，
C=V_SB−gamma V_S V_B^T，
D=V_BB−gamma V_B V_B^T。

固定a，暂不限制K时，噪声/风险项为
1/2 tr(Sigma^T A Sigma)+tr(Sigma^T C K)+1/2 tr(K^T D K)。

若D严格负定，唯一有限极大点
K*=−D^{-1}C^T Sigma，
代回得到
1/2 tr(Sigma^T(A−C D^{-1}C^T)Sigma)。

证明：原式减去代回值为
1/2 tr((K−K*)^T D(K−K*))≤0。
只有K*满足当前全部真实可行条件时才可使用此Schur补；否则求受约束问题。D有正方向会使无约束sup无穷；D半负定时还需C^T Sigma落在D值域并处理零空间。无穷或不适配K不能视为合法promise。

该消元不是全局训练解析解：V、状态充分性和可行域仍需学习/求解。它给出可实施顺序：识别质量可达域，判断K能否合法消元，再解模态份额。金融资产比例没有直接替代这些对象。

## 6. 本仓接入

当前固定真实树先构造条件质量与递归值、验证塔等式，actor仅接公开view。这是固定策略监控，不等于已优化所有promise分配。adjoint提供固定可微图导数，普通质量与NDU伴随分开；hidden-J后验及父reach都需微分。学习critic时需同时报告条件law、值、可达性和quality margin；近似分数没有误差界时不宜当作硬可行判决。

HIA可先实现状态、事件顺序、整数选择、预算和promise监控，再接局部求解与数值契约；语言本身不证明V或可行域正确。现有固定小模型和两列族结果保持，全参数空间与自然任务仍需新实际验证。本稿无新模型训练或科学执行。

## 已核验的发表文献

[1] Bouchard, Elie, Touzi (2009). Stochastic Target Problems with Controlled Loss. SIAM J. Control Optim.48(5):3123–3150. https://doi.org/10.1137/08073593X 。作者正式论文https://www.cmap.polytechnique.fr/~touzi/bet08-SIAM.pdf 。本次搜索取得摘要/出版信息，直接open该PDF失败，不冒称本次通读。

[2] Bouchard, Elie, Imbert (2010). Optimal Control under Stochastic Target Constraints. SIAM J. Control Optim.48(5):3501–3531. https://doi.org/10.1137/090757629 。作者版本https://www.ceremade.dauphine.fr/~bouchard/pdf/BEI09.pdf 。本次核对出版信息与作者PDF中的可行域、扩状态和边界讨论；作者稿日期March2009、正式发表2010。

[3] Bouchard, Nutz (2012). Weak Dynamic Programming for Generalized State Constraints. SIAM J. Control Optim.50(6):3344–3373. https://doi.org/10.1137/110852942 。本次核对正式摘要与出版元数据。

文献仅支持相关方法背景，本文具体四质量/NDU公式与反例按上述假设自行推导。

