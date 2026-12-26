# 冻结可见二叉树的递归 NDU 误差预算

状态：独立修订v2；原v1完整保留。仅补三处范围/记号澄清，数学公式不变。没有数值执行、训练或阈值修改。对象为仓内真实 visible-Bernoulli、h=1、tanh² 隐式 driver；不是条件性 Merton 类比的 quadratic-z driver。

## 1. 固定对象

固定可见树、可部署策略、节点与动作身份；eta>0，原profile取eta=4。节点概率为(q,p)=(1-p,p)，子值v=(v_-,v_+)共同位于[l,r]，R=r-l；系数ρ≥ρ_min>0、κ≥0、0≤A≤A_max且2A_max R<1。当前确定费用c在driver外扣除：
\[
m=qv_-+pv_+,\quad z=\sqrt{pq}(v_+-v_-),\quad
(1+\rho)y+\kappa y^3=m-A\tanh^2z,\quad B=y-c. \tag{1}
\]
左式严格递增且满射，故实数根唯一。比较版本及逐变量直线插值均须保持共同盒和系数域。原源的ContinuationBox(-.35,1.)与A_max=.25使2A_max R约0.675<1；实际准入以保存binary64词的Fraction作精确比较。

概率端点的缺失枝可用任意盒内值作数学延拓，不进入实际计算或控制器；本文不把该延拓的概率导数称作可观测梯度。比较策略必须在两law可能history的并集上都具备合法完整后继；nominal-zero/true-positive分支的实际部署后继不能由上述数学延拓代替。终端法则、概率与费用误差半径须另有依据，不能由本定理制造统计校准。

## 2. 子值单调性和收缩

记δ=v_+-v_-、H=1+ρ+3κy²、C=2Aδ tanhc(z)sech²(z)，其中tanhc(0)=1。隐式求导：
\[
\partial_{v_-}B=q(1+pC)/H,\qquad
\partial_{v_+}B=p(1-qC)/H. \tag{2}
\]
因|C|≤2A_max R<1，偏导非负；正质量枝严格正，和恰为1/H。因此沿共同子值盒内线段积分，
\[
|B(v)-B(w)|\le L\|v-w\|_\infty,\qquad
L=(1+\rho_{\min})^{-1}<1. \tag{3}
\]
这是实际tanh² driver在声明盒内的性质，不是任意风险近似的无条件单调性。

## 3. 概率、系数及费用

保持子值与系数固定，对p∈(0,1)：
\[
\partial_p B=
\frac{\delta-A(1-2p)\delta^2\tanhc(z)\operatorname{sech}^2z}{H}. \tag{4}
\]
右式在端点有有限连续延拓；tanh²(√{p(1-p)}δ)是p的光滑偶次组合，故该延拓给闭区间一侧差分界。于是
\[
|\Delta_p B|\le L_p|\Delta p|,\quad
L_p=L(R+A_{\max}R^2). \tag{5}
\]
不能对√p单独求导并丢掉与tanh(z)的抵消。

令M_y=max(|l-A_max|,|r|)/(1+ρ_min)。rhs∈[l-A_max,r]；定义F(y)=(1+ρ)y+κy³，则|F(y)|≥(1+ρ_min)|y|，所以整个比较域|y|≤M_y。其余导数为
\[
\partial_\rho B=-y/H,\quad \partial_\kappa B=-y^3/H,\quad
\partial_A B=-\tanh^2(z)/H,\quad\partial_c B=-1.
\]
逐变量沿凸域插值得
\[
|B-\widehat B|\le L\|v-\widehat v\|_\infty+
L_p|p-\widehat p|+
LM_y|\rho-\widehat\rho|+
LM_y^3|\kappa-\widehat\kappa|+
L|A-\widehat A|+|c-\widehat c|. \tag{6}
\]
若有实际算术图严格余项ε_num，再加ε_num。原binary64根残差门不自动等于(6)的完整outward误差，不能未证而设为零。

## 4. 根节点预算

以e_v表示节点真值与比较值误差，ε_v为(6)后五项加另证数值余项：
\[
e_v\le L_v\max(e_{v-},e_{v+})+\epsilon_v. \tag{7}
\]
对所有叶恰在深度n、共同L<1、内部ε_v≤ε、叶端误差≤e_T的树，归纳得
\[
e_{\rm root}\le L^n e_T+\epsilon(1-L^n)/(1-L). \tag{8}
\]
不等深树直接用逐节点(7)。叶端误差必须覆盖完整联合target/output奖励；模态边缘误差不会自动决定联合奖励误差。

相同节点同一有限合法动作集还满足|max_i a_i-max_i b_i|≤max_i|a_i-b_i|，因此若局部预算对全部可比较动作统一成立，可向后传递到该完整树策略类。共享神经参数类不具有任意子策略拼接闭包；逐节点max不能冒充该共享类的全局最优。

## 5. Context汇总和固定菜单

固定context概率w_i，令
\[
C_\eta(V)=-\eta^{-1}\log\sum_iw_i e^{-\eta V_i}.
\]
梯度是正归一倾斜权重，故
\[
|C_\eta(V)-C_\eta(\widehat V)|\le\max_i|V_i-\widehat V_i|. \tag{9}
\]
若context法则也改变，所有V_i∈[a,b]且概率TV≤ε_w，则
\[
|C_{\eta,w}(V)-C_{\eta,\widehat w}(V)|
\le\eta^{-1}\log[1+\epsilon_w(e^{\eta(b-a)}-1)]. \tag{10}
\]
证明：指数变量范围[e^{-ηb},e^{-ηa}]；两期望差不超过范围宽度乘概率TV，各分母至少e^{-ηb}。交换版本得到对称界。

对预先固定的可部署候选集合S，若全部|Jπ−Jhatπ|≤ε，且选择误差Jhat_selected≥max_S Jhat−δ_opt，则两次三角不等式给
\[
\max_{\pi\in S}J_\pi-J_{\rm selected}\le2\epsilon+\delta_{\rm opt}. \tag{11}
\]
实际搜索误差不能凭空设为零；完整七菜单的逐项精确评价只令菜单内δ_opt为零，不代表全神经策略类。

另有原外部CE门B时，逐候选采用CEhatπ−ε_CE,π≥B，才推出真实CEπ≥B。此时(11)只比较这个保守可行集合，不默认包含所有真可行策略。

## 6. 项目解释

本预算保留真实h=1与driver外费用合同，分别传递terminal质量、channel概率、偏好系数、费用和算术误差。既有鲁棒100行主要控制终端完整联合law的CE，不能直接代替递归driver/条件law误差。Gram在两个已暴露context只更新head、固定body/channel/driver特征；不能据此取得总体概率误差、泛化或全模态结果。

源码依据：hepta-private-ci@6b38fe7be9bba092396e97a25fc0b05dc3f0f4e6，head_gram_training_20261225/head_source/qualified_optional/qualified_observation/upstream/weighted_implicit_feedback.py中的ContinuationBox、implicit_bernoulli与driver外费用；head_source/hq_objective.py的context汇总与head_source/hq_training.py的原选择门。原源、阈值与实验均未修改。
