# 可学习递归 NDU critic：确定误差传播与一步改进条件

状态：SOURCE ONLY 候选，2026-12-21。没有运行资格、训练 critic、读取新数据或执行模型。结论是带明确前提的确定性不等式，不声称学得 critic 无偏，也不声称这些一般分析方法具有新颖性。

## 1. 已有研究与本稿范围

[离散递归 D23–D30](../conditional_bridge_20261219/discrete_recursive_20261220/THEORY_ZH.md) 已给有限树伴随梯度和 encoder/状态链；[续接复核 R10–R12、R13–R16](../continuation_theory/RECURSIVE_PORTFOLIO_REVIEW_20261220_ZH.md) 已给值误差传播及熵型、隐式算子导数。[模型与状态误差 M15–M17](../conditional_bridge_20261219/MODEL_AND_STATE_ERROR_ZH.md) 已区分 critic、模型和信息损失，并给统一覆盖下的值与政策损失界。[条件矩 critic](../generative_controller/CONDITIONAL_MOMENT_CRITIC_ZH.md) 的强凸优化残差界针对它自己的拟合问题。

这里补足的接口是：任意近似递归值及参数梯度的局部残差，如何控制根值与根梯度；这些界真实成立时，何时可接受一个参数更新。[实际到达概率与伴随量 N6](../recursive_reach_adjoint_20261221/THEORY_ZH.md) 对随机 critic 替换的限制继续适用。本稿不把确定误差界改称单轨迹无偏估计器。

## 2. 固定模型、支持和完整导数

取有限有根树。内部节点 n 的子节点集合 I(n) 在参数邻域 U 内固定；合法菜单、完成责任和预算分支不在 U 内切换。公开状态 h_n(w)、分支概率 q_n(w)、终端值 G_n(w) 可微。概率在已声明支持内为正且和为一。零概率分支若需删除，先固定删除后的模型；穿过支持、argmax、STOP 或预算阈值的更新不在此光滑合同内。

参数 w∈R^d 的梯度用 Euclidean 范数，子值向量用 ∞ 范数。把显式参数、真实 encoder/状态链与概率链合入

\[
F_n(w,v)=A_n(w,h_n(w),q_n(w),v),\qquad
V_n(w)=F_n(w,(V_i(w))_{i\in I(n)}).
\]

叶为 V_n=G_n。保持子值槽 v 不变时，

\[
\alpha_{ni}(v)=\partial_{v_i}F_n(w,v),\qquad
k_n(v)=D_wF_n(w,v)=d_n(v)+\sum_i b_{ni}(v)D_wq_{ni},
\]
\[
d_n=A_w+(D_wh_n)^\top A_h,\qquad b_{ni}=A_{q_i}.
\tag{C1}
\]

可微时长、价格和其他公开变量同样进入 d。h 的偏导在 q 槽固定时取得，q 的全导数已含 h 链，避免重复记账。在单纯形上，b 的公共常数不影响概率链，因为 Σ_iD_wq_i=0。于是 g_n=D_wV_n 满足

\[
g_n=k_n(v_n)+\sum_i\alpha_{ni}(v_n)g_i.
\tag{C2}
\]

这是已有有限树链式规则的局部形式；它使用同一目标和当前参数版本，不能替换成旧 checkpoint 的价值而仍称精确。

## 3. 任意 critic 的两本残差账

给任意标量预测 \(\widehat V_n\) 和向量预测 \(\widehat g_n\)。它们可由两个头输出，也可令 \(\widehat g=D_w\widehat V\)。critic 参数 ψ 的取法必须声明；本文分析固定 ψ 快照。ψ 随 w 重新训练时的超梯度属于另外的目标。

内部节点定义

\[
r_n=\widehat V_n-F_n(w,\widehat v_n),\qquad
\rho_n=\widehat g_n-
 \left[k_n(\widehat v_n)+\sum_i\alpha_{ni}(\widehat v_n)\widehat g_i\right].
\tag{C3}
\]

叶定义 \(r_n=\widehat V_n-G_n,\ \rho_n=\widehat g_n-D_wG_n\)。
记 \(e_n=|\widehat V_n-V_n|\)、\(E_n=\|\widehat g_n-g_n\|_2\)。
若 \(\widehat g=D_w\widehat V\) 且全部链一致，则 \(\rho_n=D_wr_n\)；小 r 并不自动导致小 ρ。

每个内部节点取包含真实、近似子值及两者连线的凸域 \(\mathcal D_n\)，并假设其中

\[
\|\alpha_n(v)\|_1\le\kappa_n,\quad
\|k_n(v)-k_n(u)\|_2\le L_{k,n}\|v-u\|_\infty,\quad
\|\alpha_n(v)-\alpha_n(u)\|_1\le L_{\alpha,n}\|v-u\|_\infty.
\tag{C4}
\]

常数可依赖固定节点、参数点。若要覆盖更新路径或多个输入，则须在完整相关集合上统一成立；单个访问点的数值 Jacobian 不是这个统一界。

## 4. 局部与有限深度传播

**命题 C1。** 在上述条件下，

\[
e_n\le|r_n|+\kappa_n\max_i e_i,
\tag{C5}
\]
\[
E_n\le\|\rho_n\|_2+\kappa_n\max_iE_i+
 \left(L_{k,n}+L_{\alpha,n}\max_i\|\widehat g_i\|_2\right)\max_i e_i.
\tag{C6}
\]

叶分别为 \(e_n=|r_n|\)、\(E_n=\|\rho_n\|_2\)。

**证明。** 值误差拆成 r_n 与 \(F_n(\widehat v_n)-F_n(v_n)\)，沿线段积分，再用 ∞/1 对偶不等式。梯度使用精确拆分

\[
\widehat g_n-g_n=\rho_n+[k_n(\widehat v_n)-k_n(v_n)]
 +\sum_i\alpha_{ni}(v_n)(\widehat g_i-g_i)
 +\sum_i[\alpha_{ni}(\widehat v_n)-\alpha_{ni}(v_n)]\widehat g_i.
\]

应用三角不等式与 (C4) 即得 (C6)。最后一项及 k 的变化不可丢：子值错误会改变直接概率链与伴随系数。证毕。

因此可从叶到根计算

\[
\bar e_n=R_n+\kappa_n\max_i\bar e_i,\qquad
\bar E_n=S_n+\kappa_n\max_i\bar E_i+B_n\max_i\bar e_i,
\tag{C7}
\]

其中 \(R_n\ge|r_n|,\ S_n\ge\|\rho_n\|_2\)，
\(B_n=L_{k,n}+L_{\alpha,n}\max_i\|\widehat g_i\|_2\)；
叶置 \(\bar e_n=R_n,\bar E_n=S_n\)。
不等深树按实际节点递推。值账本也是根到叶路径中
\(\sum_jR_{n_j}\prod_{\ell<j}\kappa_{n_\ell}\) 的最大值。
不能把短叶误差统一乘最大深度的 \(\kappa^H\)。

**命题 C2。** 最大高度为 H 条边。所有节点包括叶满足
\(R_n\le\bar r,\ S_n\le\bar s\)；内部节点满足
\(\kappa_n\le\kappa,\ B_n\le B\)，均非负。定义
\(S_m(\kappa)=\sum_{j=0}^{m-1}\kappa^j\)、
\(T_H(\kappa)=\sum_{j=0}^{H-1}(j+1)\kappa^j\)，空和为零。则

\[
e_{\rm root}\le\bar r S_{H+1}(\kappa),\qquad
E_{\rm root}\le\bar s S_{H+1}(\kappa)+B\bar r T_H(\kappa).
\tag{C8}
\]

**证明。** 高度 h 的子树有
\(e_h\le\bar r+\kappa e_{h-1}\)、
\(E_h\le\bar s+\kappa E_{h-1}+B e_{h-1}\)，叶以 \(\bar r,\bar s\) 为界。
代入值界后，梯度附加项为
\(B\bar r\sum_{j=0}^{h-1}\kappa^jS_{h-j}(\kappa)\)。
按总幂次合并，\(\kappa^m\) 恰有 m+1 项，故为 T_h。
短子树的非负有限和不超过高度 H 的界。证毕。

若 \(0\le\kappa<1\)，则

\[
e_{\rm root}\le\frac{\bar r}{1-\kappa},\qquad
E_{\rm root}\le\frac{\bar s}{1-\kappa}+
 \frac{B\bar r}{(1-\kappa)^2}.
\tag{C9}
\]

κ=1 时分别为 \((H+1)\bar r\)、
\((H+1)\bar s+B\bar r H(H+1)/2\)；κ>1 保留有限和。
熵型一般 κ=1，隐式反馈可有 κ>1，“递归 NDU”不自动收缩。
B=0 时，这个局部界中的值误差与梯度误差解耦。

## 5. 近似局部求解与有限精度

使用 \(\widetilde F,\widetilde k,\widetilde\alpha\) 时，须另有
\(|\widetilde F-F|\le\epsilon_F\)、
\(\|\widetilde k-k\|_2\le\epsilon_k\)、
\(\|\widetilde\alpha-\alpha\|_1\le\epsilon_\alpha\)，才能取

\[
R_n=|\widehat V_n-\widetilde F_n|+\epsilon_{F,n},
\]
\[
S_n=\left\|\widehat g_n-
 [\widetilde k_n+\sum_i\widetilde\alpha_{ni}\widehat g_i]\right\|_2+
 \epsilon_{k,n}+\epsilon_{\alpha,n}\max_i\|\widehat g_i\|_2.
\tag{C10}
\]

实际范数、求和与上界运算的舍入也必须向外包住。F64 差值或有限差分一致性本身不是实数上界。可核查算子常数及隐式根分支要求见 [PROFILE_CONSTANTS_ZH.md](PROFILE_CONSTANTS_ZH.md)。

## 6. 两个不可省略的反例

令 \(\widehat J=J+\varepsilon\sin(w/\varepsilon^2)\)。全域值误差至多 ε，w=0 的梯度误差却为 \(1/\varepsilon\)。
更取 \(J(w)=w,\ \widehat J(w)=w-\varepsilon\sin(w/\varepsilon^2)\)、0<ε<1，则
\(\widehat J'(0)=1-1/\varepsilon<0\)；沿此近似上升方向走任意正步长会降低真实线性目标。均方值损失趋零不因此控制导数。

另取风险 τ=1、真实二子终值均为0、\(q(w)=(w,1-w)\)。
近似子值固定为 \(0,-\log2\)，梯度均0；父 critic 恰满足自己的递归关系：
\(\widehat V=-\log(2-w)\)、\(\widehat g=1/(2-w)\)。
父的值和梯度残差都为0，叶梯度残差也为0，但 w=1/2 时根梯度误差为2/3。
叶值误差通过 k 变化进入根梯度；只保留梯度残差与子梯度误差会给错误的零界。

## 7. 一步参数改进

同一固定目标 \(J=V_{\rm root}\) 在所需凸域内 L-smooth，当前点已证明
\(\|\widehat g-\nabla J(w)\|_2\le E\)。
L 是完整根目标对参数的梯度 Lipschitz 常数，不能以子值 Hessian 的 τ 替代。
更新线段须保持相同支持、菜单、资源/完成合同及偏好定义。

任意可行位移 d 满足

\[
J(w+d)-J(w)\ge\widehat g^\top d-E\|d\|_2-\frac L2\|d\|_2^2
=:\mathcal B(d).
\tag{C11}
\]

证明：\(\nabla J(w)^\top d\ge\widehat g^\top d-E\|d\|_2\)，再用沿线积分的光滑余项界。
\(\mathcal B(d)\ge0\) 是充分不下降条件；严格大于0给严格改进。
门未通过不等于实际一定下降。

无约束 \(d=\eta\widehat g,\eta>0\) 时，

\[
\Delta J\ge\eta[(1-L\eta/2)\|\widehat g\|_2^2-E\|\widehat g\|_2].
\tag{C12}
\]

\(0<\eta<2/L\) 且 \(\|\widehat g\|_2>E/(1-L\eta/2)\) 足以严格改进。
L=0 直接使用 (C11)/(C12)，不做除零运算。

闭凸集 C、w∈C，取 \(d=\Pi_C(w+\eta\widehat g)-w\)。
投影最优性给 \(\widehat g^\top d\ge\|d\|_2^2/\eta\)，于是

\[
\Delta J\ge(1/\eta-L/2)\|d\|_2^2-E\|d\|_2.
\tag{C13}
\]

在 \(0<\eta<2/L\) 下，非零 d 若满足
\(\|d\|_2>E/(1/\eta-L/2)\)，则严格改进。d=0 时目标不变。
实际接受门可用更紧的 (C11)，无需放松成 (C13)。
C 必须包含所需硬约束；非凸菜单不能未经证明使用凸投影结论。

另一值比较门是
\(J(w')-J(w)\ge\widehat J(w')-\widehat J(w)-\bar e(w')-\bar e(w)\)。
两点须各有有效值界，候选计算费用须如实记录。
上述都是一步条件，不证明全局最优、神经训练收敛率或全部后续迭代安全。

## 8. 覆盖、统计与资源边界

只有有限全集、固定权重 ν_n≥ν_min>0，且确有
\(\sum_n\nu_nr_n^2\le\ell\)，才推出
\(\max_n|r_n|\le\sqrt{\ell/\nu_{\min}}\)；梯度残差另需自己的界。
有限样本均方损失、未访问节点的零权重、单条真实路径或旧政策局部日志不足以验证这些前提。

模型核、encoder 信息损失、局部数值误差另列账；critic 对错误模型很准确时，本稿仍只控制该模型内的值/梯度。随机替换仍需 [N6 的联合条件矩](../recursive_reach_adjoint_20261221/THEORY_ZH.md)，本稿不提供无偏性保证或随机多层去偏方法。

critic 前向、状态导数、残差计算、未选子树访问、求根、上界验证、回退及再训练都消耗资源。若 J 未包含新增费用，不能用 (C11) 宣称部署净收益改善。硬预算准入、STOP 责任与载荷提交仍须执行合同保证，误差小不能豁免。

[预声明有限资格](QUALIFICATION_PROTOCOL.md) 仅检验有理实例与算术账本；不训练 critic，也不建立自然输入或大模型的统一残差覆盖。
