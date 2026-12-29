# 显式 mixed-Hessian / encoder-envelope 界独立审阅

原件：Git blob `9e69e4a8bda0e92c11cb4f41256d011af9e2250a`，10,345 B，SHA256 `b180086b8fcc3802b26cba59b399b8f0b07de068acc3b34627a1716a1501c033`，222 行。已通过官方 Git connector 全文读取并核 pin；没有修改原稿。

结论：在稿件声明的固定 law/fee/clock/targets/L、同一 20D 可行集、非正值域、严格风险单调门和 exact-real 运算条件下，未发现确定数学错误。原 boxed L 与 mu_F 是有效且较保守的可计算常数；最后的 L*sqrt(Gamma/mu_F) 界成立。本审阅不是对实际 308-check 原件或新 alpha 接口的数值再资格。

本审阅没有任何数值参考、模型、solver、H、编译或测试入口；只读原文与符号推导。没有普通 ref 改写。

## 1. 曲线二阶导数与 covariance

令 Z(alpha)=integral_0^L exp(-alpha t)dt，密度 f=exp(-alpha t)/Z，m=E[T]。有

    partial_alpha f = f*(m-t),
    partial_alpha m = -Var(T),
    partial_alpha_alpha f = f*((t-m)^2-Var(T)).

对 I=1_{T<=s} 积分，正好得到 h_alpha=Cov(I,-T) 和 h_alphaalpha=Cov(I,(T-m)^2)。后一个式子没有漏掉均值 m 的 alpha 导数；-Var(T) 就是这项的贡献。

I 的 range length<=1，T 的 range length=L，(T-m)^2 的 range length<=L^2。因此用 covariance 的 range-product/4 上界，|h_alpha|<=L/4、|h_alphaalpha|<=L^2/4 有效。后者可保守，无需假称精确最大值。hs_alpha=f(s)*(m-s) 的绝对值 <=(exp(kappa)/L)*L=exp(kappa)，hss=-alpha*f 的界也正确。

四坐标 g 的梯度和 Hessian 是互相独立的 (s_i,alpha_i) 2x2 块。以 |h-tau|<=1 得到 u/v/w 的绝对条目上界，再用对称矩阵的最大绝对行和界 operator norm，G/B 的式子成立。没有隐去 alpha 的分母路径，也没有依赖 alpha 的正下界。

## 2. 28 维完整 pullback

w=(q20,z4,alpha4)。deadline map 的 s_i=x_i+z_i、late map 的 s_i=x_i+y_ji+z_i，另四个 alpha 恒等坐标；两线性映射的 operator norm 分别确为 sqrt(2)、sqrt(3)，没有把 alpha 的那四维漏算。

late 的固定线性费用 -d.y_j 只向梯度加一个范数 D=||d|| 的向量，Hessian 为 0。因此 J=sqrt(3)*G+D，G_L=J/c，B_L=3B/c+bJ^2/c^3 是直接链式上界。

H'=a+b*tanh(v)>0。非正 v 上 H'<=a，故 K'>=1/a；全域 H'>=c 给 K'<=1/c。K''=-b*sech(v)^2/H'(v)^3<=0，绝对值<=b/c^3。所有 g、late RHS、事件值和根 RHS 均非正（非负费用、beta>=0），所以强凹推导中使用 1/a 的下界确实处在其工作域。

风险 Hessian 的第二项分母 Delta*S^3 正确。对 C 半内积用 Cauchy-Schwarz，可直接得 -F_YY>=0；丢去非负秩一项并用 S>=1，得 -F_YY<=beta*C。J_Y^T C J_Y 是加权梯度 covariance，受 sum p_e gradY_e gradY_e^T 支配。故其项的 operator norm 受 beta*(P_D*G_D^2+P_L*G_L^2) 控制。

严格 m_e>0 保证 F_e>0，且 sum F_e=1。这样 event Hessian 项才能按真正非负权重平均，用 max(B_D,B_L)；若门失败，不能仍援用此步骤。再加固定 early fee 后，梯度 P 和 Hessian Q2 都是合法 triangle/convex-combination 界。外层 K 给出的 L 完整包含内部 late K 与最外 K 的曲率；mixed eta-q block 的 operator norm <=完整 Hessian norm，成立。

## 3. 强凹常数和四个共享分支

hs-alpha*(h-tau)=(2exp(-alpha*s)-1)/Z+alpha*tau。由 tau>=0、alpha*s<=kappa<log2、Z<=L，稿件的逐坐标 -gss>=2k_i 正确且严格为正。

late 内层 K'' 项、风险 F 的凹性项、外层 K'' 项在 -D_q^2 V 中均非负；丢弃它们只使下界更弱。用两层 K'>=1/a 和 F_e>=p_e*m_e，得到

    -D_q^2 V[dq,dq] >= (2k/a)*(A||dx||^2 + sum_j B_j||dx+dy_j||^2).

令 E=A||X||^2+sum B_j||Z_j||^2。每个 ||Z_j-X||^2 <=(1/A+1/B_j)*E，再加 ||X||^2<=E/A，得到 ||dq||^2<=(5/A+sum 1/B_j)*E。系数 5 来自四个 y_j 和单独 x，不是 4，也没有假定 B_j 相同。

因此 mu_F=k/(aR) 对应 Hessian<=-2*mu_F*I；强凹函数不等式中的二次项为 -mu_F*||dq||^2。稿件已经明确这个约定，后面 value-gap 的系数与其一致。

## 4. Full20 support、控制距离及 envelope

固定 s=sum x 时，每个 late 行独立剩余预算 1-s。将其全部分给正的最大梯度坐标（或不花费），得 late 支持 (1-s)*sum_j max(0,max_i g_yji)；early 在 sum x=s 上支持 s*max_i g_xi。再对 s in [0,1] 取最大，正是稿件 full20 支持式。第二项已非负，因此无需在最外面另加一个 0。它不是仅对消元后的 early 梯度验收。

强凹和最优点的可行一阶不等式给 mu_F*dist^2<=V*-Vhat；凹性给 V*-Vhat<=Gamma。由此得到稿件的距离 sqrt(Gamma/mu_F)，继而沿同 eta 的可行 q 段积分 mixed Hessian，得到 L*sqrt(Gamma/mu_F)。唯一最优点与固定 Q 使 same-objective envelope 适用。L_i=1 时 z_i 固定为 0，原稿明确只沿合法参数方向解释，合理。

可选收紧（不是必须修改，也不影响原界正确性）：因这里 Hessian<=-2*mu_F*I，强反单调加最优 KKT 还给 Gamma>=2*mu_F*dist^2，故可以把该距离替换成 sqrt(Gamma/(2*mu_F))。原稿沿 value gap 使用了较弱的界，因此原 boxed 式不会少一个因子；它只是保守。

共享 encoder 结论须使用同一 forward 的真实 Jacobian，并且 theta 的全部目标依赖确实只有 z/alpha 这两路。仅屏蔽某个输出头的反传而共享 trunk 继续更新，不能推断该输出值保持不变。若 theta 另改 law、price、clock、targets、L 或约束，就不属于本定理，须增加额外直接/移动约束项。

## 5. 建议把机器应用条件再写明两句

这不是数学反例，但避免读者把 observed F64 常数冒作严格证书：

1. 机器式应使用 outward 上包围 L_plus 和严格正下包围 mu_minus（还包括 kappa/profile 的有效上界、c/m_e 的正余量），而不是直接把普通浮点算出的 L/mu 当作已证明值。以 L_plus*sqrt(Gamma_upper/mu_minus)+epsilon_num 代入；encoder 侧若 Jacobian 也浮点计算，同样需其 operator norm 的上界及该 pullback 的额外数值误差。
2. epsilon_num 要覆盖在实际可行 qhat 上的完整偏导数值误差，包括曲线分母/抵消、已保存隐式根的误差、斜率、risk partials、累加和种子传播；仅 root residual 或有限差分吻合不自动提供这项。观察到的 Gamma 应以同一真实目标的严格上包围替换。

原稿已明确 exact-real、observed Gamma 不够、same-objective 和 learned forecast law 的边界。以上是可直接增加的数值合同清晰化，不要求改变已封资格源或新增任何实验。
