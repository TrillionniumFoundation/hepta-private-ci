# M02：固定特征下单一 tanh 头的四来源共同参数方向

日期：2027-01-02。状态：完整条件推导已独立复核，并补明统一部署误差的量词；没有读取新的特征数值、求秩、求解、拟合或调用模型。本稿不改变已冻结的单候选 OOF 映射实验。

## 1. 要解决的映射问题

既有四来源共同输出方案对保存的折外输出做线性混合。一般有 tanh(u)+tanh(v) 无法表示为 tanh(aᵀh+b)，因此输出空间的正收益不能直接授予单一模型头。本稿直接在一个共享头的参数中构造方向，并为整段非线性路径给出显式曲率界。

固定来源为 g=1,…,G，本项目 G=4。来源 g 的样本集合 I_g、内部概率均固定；当前每组16条、组内均匀。各行有效输出坐标集合 J_i 和长度 n_i>0 固定，所有目标满足 |t_ij|≤1。不得把掩码外坐标当成零标签加入目标。

特征 φ_i∈Rᵈ 固定，已包含最后一个值为1的偏置坐标。头参数为 C∈Rᵈˣᴹ，r_ij=φ_iᵀC_:j。沿参数路径使用

\[
p_{ij}(\alpha)=\tanh(\alpha r_{ij}),\qquad
Y_i(\alpha)=-\frac14-\frac1{2n_i}\sum_{j\in J_i}(t_{ij}-p_{ij}(\alpha))^2.
\]

基线 α=0 是零输出／零头。对所有实数 α，Y_i(α)∈[-9/4,-1/4]⊂[-4,0]。固定特征提取器不随 C 改变；完整部署模型若改变特征或旧端，须另计相应误差。

语音总质量 m∈(0,1] 固定，组间比例 π 可任取概率单纯形。其余质量为1−m，输出沿 α 不变，可取任何质量值落在[-4,0]的固定分布。F_π 的下标还隐含这一固定分布。定义

\[
F(Y)=\mathbb EY-\beta\bigl(\sqrt{1+\operatorname{Var}Y}-1\bigr),
\qquad 0\le\beta\le\frac14,\qquad K=1+4\beta.
\]

项目中的 β 是保存的 binary64 0.1 对应的精确值，满足以上区间。m=0 时此参数编辑没有任何目标质量，增益为0，不进入正方向结论。

## 2. 将全部来源比例压缩为有限个线性条件

记零头质量 Y_i^0=−1/4−mean_j(t_ij²)/2，S_g=E_gY_i^0。任意 π 和允许的固定其余模态分布，基线均值 μ 与 θ 满足

\[
\mu\in I_\mu=
[m\min_gS_g-4(1-m),\,m\max_gS_g],
\qquad
\theta=\frac{\beta}{\sqrt{1+\operatorname{Var}Y^0}}
\in I_\theta=[4\beta/9,\beta].
\]

质量宽度为4给出 Var(Y⁰)≤4；sqrt(5)<9/4，所以有上述有理外包区间。这里 θ、μ 实际上有关联，使用整个矩形是一个充分条件的外包。

令 v_i∈Rᴹ 的有效坐标为 t_ij/n_i，其余坐标为0。定义矩阵

\[
V_{g,\mu,\theta}
=m\,\mathbb E_g\bigl[(1+\theta\mu-\theta Y_i^0)\,
\phi_i v_i^\top\bigr].
\]

因为 p′_ij(0)=r_ij，有

\[
Y_i'(0)=\frac1{n_i}\sum_{j\in J_i}t_{ij}r_{ij}
=\langle\phi_i v_i^\top,C\rangle_F,
\]

\[
F_\pi'(0)=\sum_g\pi_g\langle V_{g,\mu,\theta},C\rangle_F.
\]

对给定 g,C，右侧关于 μ、θ 双线性；矩形内的值是四个角点值的凸组合。将每个 g 的四角点矩阵列为 V₁,…,V₄G，定义

\[
\gamma(C)=\min_{1\le k\le4G}\langle V_k,C\rangle_F.
\]

于是对所有 π 及每一个允许的固定其余模态分布，同时有 F′_π(0)≥γ(C)。本项目只需16个角点线性条件。这是同一参数方向对全部混合的条件，不是把四个分别挑选的方向平均。

## 3. 共同正方向的几何判据与构造

设 \(\mathcal V=\operatorname{conv}\{V_1,\ldots,V_{4G}\}\)，并令

\[
V_*=\mathop{\arg\min}_{V\in\mathcal V}\frac12\|V\|_F^2.
\]

有限凸包紧，故最小值存在；严格凸范数平方给出 V_* 唯一。权重表示本身可以不唯一。对所有 V∈𝒱，线段最小值的一阶条件为

\[
\langle V-V_*,V_*\rangle_F\ge0.
\]

因此当 V_*≠0，选择 C=V_* 给出

\[
\gamma(C)=\|V_*\|_F^2>0.
\]

证明等号：上式对每个 V_k 给出下界；再对任一实现 V_* 的凸组合取加权平均，平均内积恰为 ||V_*||²，故最小值不能更大。

还可得归一化形式

\[
\max_{\|C\|_F\le1}\min_k\langle V_k,C\rangle_F
=\|V_*\|_F.
\]

上界来自 \(\min_k\langle V_k,C\rangle_F
\le\langle V_*,C\rangle_F\le\|V_*\|_F\)；
V_*≠0 时取 C=V_*/||V_*|| 达到；V_*=0 时 C=0 达到0。

所以，“存在 C 使全部16个角点内积严格为正”等价于 0∉𝒱。如果0属于凸包，只能说明该外包矩形的严格共同一阶条件不可满足；不能据此判定真实耦合的 μ、θ 条件不可满足，更不能排除其他有限步长或非零基线。

实际计算无需声称得到精确投影最优解才能验收方向。任意保存的有限参数矩阵，只要随后以明确误差界核得 γ_lower>0，就足以使用下面的有限步长命题。投影只是一种确定性的候选构造。它使用固定特征和目标，是数据拟合；导数是显式的头部导数，没有反向穿过特征提取器。本稿没有执行该拟合。

凸投影和分离的几何属于标准凸分析；本节给出完整所需证明。可参阅 Boyd 与 Vandenberghe，Convex Optimization，§2.5、§8.1，作者提供的[原书](https://web.stanford.edu/~boyd/cvxbook/bv_cvxbook.pdf)。本稿不把该几何事实列为新研究发现。

## 4. 整段 tanh 路径的显式曲率界

定义每行和每组的非负二阶量

\[
Q_i=\frac1{n_i}\sum_{j\in J_i}r_{ij}^2,\qquad
q_{\max}=\max_g\mathbb E_gQ_i.
\]

对标量 p=tanh(αr)，p′=r(1−p²)，p″=−2r²p(1−p²)。对任意 |t|≤1、s=|p|≤1，

\[
|(t-p)(1-p^2)|\le(1+s)(1-s^2)
=(1-s)(1+s)^2\le\frac{32}{27}.
\]

最后一个上界在 s=1/3 取得，端点也满足。因此 Cauchy 给出

\[
(Y_i')^2\le\frac{1024}{729}Q_i.
\]

逐坐标二阶质量导数为

\[
(t-p)p''-(p')^2
=r^2(1-p^2)(3p^2-2pt-1).
\]

配方得到 \(3p^2-2pt-1=3(p-t/3)^2-1-t^2/3\ge-4/3\)。
又 \(0\le1-p^2\le1\)，所以

\[
Y_i''(\alpha)\ge-\frac43Q_i.
\]

这两个界均对整条实数 α 路径成立。由质量范围与 β≤1/4，

\[
a(Y)=1-\beta\frac{Y-\mathbb EY}{\sqrt{1+\operatorname{Var}Y}}
\in[0,K].
\]

F 对质量扰动 h 的二阶变分为

\[
D^2F_Y[h,h]
=-\beta\left[
\frac{\operatorname{Var}h}{\sqrt{1+\operatorname{Var}Y}}
-\frac{\operatorname{Cov}(Y,h)^2}
{(1+\operatorname{Var}Y)^{3/2}}\right].
\]

方括号由 Cauchy 非负，且不超过 Var(h)，故
\(-\beta\mathbb Eh^2\le D^2F_Y[h,h]\le0\)。
沿本路径按链式法则，

\[
F_\pi''(\alpha)
=\mathbb E[a(Y)Y'']+D^2F_Y[Y',Y']
\ge-\left(\frac{4K}{3}+\frac{1024\beta}{729}\right)
m\sum_g\pi_g\mathbb E_gQ_i
\ge-L,
\]

\[
\boxed{L=\left(\frac{4(1+4\beta)}3+
\frac{1024\beta}{729}\right)m q_{\max}.}
\]

有限样本和固定有限参数保证上述求导与加权求和交换合法。其余模态沿路径不变，Y′=Y″=0，但它们仍在 μ、Var 与 a(Y) 中正常参与。

## 5. 明确有限步长和统一正收益

若已核得 γ=γ(C)>0，则 q_max>0；否则所有有效 r 都为0，全部内积和 γ 都为0。因为 m>0，L>0。两次积分给出对任意 α≥0：

\[
F_\pi(\alpha)-F_\pi(0)\ge\alpha\gamma-\frac12L\alpha^2.
\]

取 α_*=γ/L，得到

\[
\boxed{
F_\pi(\alpha_*)-F_\pi(0)\ge
\frac{\gamma^2}{2L}>0
}
\]

并同时覆盖全部 π 和允许的固定其余模态分布。若实现预先规定采用满足 0<α≤γ/L 的二进制有理步长，也有增益≥αγ/2。α 不需要人为截断到1，因为 tanh 已保证整条路径的输出范围。

实际审核可使用 γ_lower>0、L_upper≥L，而不依赖浮点显示值恢复严格阈值。取 α≤γ_lower/L_upper 即得至少 αγ_lower/2。若 γ_lower≤0，本门保持未通过；不能把非正值改记为“数值噪声”。

参数整体缩放不会凭空扩大该下界：C→sC、s>0 时 γ→sγ，L→s²L，推荐 α→α/s，实际参数编辑 αC 不变。报告方向范数而忽略步长会误导比较。

该结论控制 F 目标；它不自动保证每个来源平均 MSE 单独下降。若还需要该指标，应把相应显式线性条件及其有限步长界纳入独立验收，不能从风险调整目标的正号替代推断。

## 6. 从实数头到量化与实际消费

以上路径是数学上的共享头。将 αC 保存为 F32、重新加载、采用实际矩阵乘和 tanh 的部署结果，须控制质量差。每项比较使用同一输入、目标、有效掩码及概率权重，实际额外成本 c≥0。沿用已经推送的双端误差转移命题：若参考理想增益为 B>0，部署与参考的旧、新端质量加权绝对差分别不超过 D₀,D₁，且 E[c]≤C_cost，所有比较及扣费质量仍在[-4,0]，则

\[
\Delta F_{\rm deployed,net}
\ge B-K(D_0+D_1+C_{\rm cost}).
\]

要使该部署结论对全部 π 和允许的其余模态分布统一成立，D₀、D₁、C_cost 必须是对这一整个分布集合的统一上界。可以按来源取 max_g，并加上其余模态在对应端的质量差；仅在一个 π 上测得的误差或费用只支持那个 π 的条件结论。

必须使右侧严格为正。完整旧 checkpoint 与参考零头不相同时，D₀不得删除。未知费用、量化、tanh 或特征变化误差不得赋零。用同一实际预测字计算精确内积与平方，另扣实际质量求值误差，是一种可以独立执行的验收方式；它并不要求假设某个 libm tanh 的未验证 ulp 上界。

若采用固定特征内存表评估，结论仅覆盖该表及对应头运算，尚未覆盖特征提取器、真实整模推理、加载协议或消费结算。将两个头张量打包也不等于保存并验证了完整 checkpoint。

## 7. 当前执行边界及下一步衔接

本稿完成了有限维条件、显式参数构造、全路径非线性曲率、有限正步长和部署误差衔接。没有给任何真实 H 矩阵的秩、凸包位置、γ、q_max 或量化收益赋数值。

已冻结的 OOF→单头实验继续使用原 gelsd、预定条件数阈值、F32保存及读回、一个候选和原A/B评价。它的结果不得被本稿悄悄改名为这个新参数构造的结果。后续若采用本稿，须另行冻结原始输入、唯一构造规则、精度、资源和验收量，再取得实际回执。

跨新来源与新类别、未接触验证集、真实运营商权重保管、消费费用、授权撤销和结算均继续使用原验收要求。当前六项总 blocker 不因此关闭。

## 8. 项目来源

- 共享头结构和零头对照：固定源码 3f5d53f69a584709cfc268a554e249d1ee4c7c1c 的映射审阅，[M02_OOF_to_Single_Head_Mapping_Audit_3f5d53f6_20270102_ZH.md](https://chatgpt.com/library?file_id=libfile_fde3_f-6b7d6372de248191a4ef418f8b281b12_8da960a3c0b48191a74898256d846263&account_id=personal)。
- 原四来源共同输出及其保留失败：[M02_Common_Output_Four_Source_Actual_20270102_446d_ZH.md](https://chatgpt.com/library?file_id=libfile_fde3_f-75d5e50882b48191b2d4dcbb08e1023a_8da960a3c0b48191a74898256d846263&account_id=personal)。
- 双端误差转移：固定提交 6a518cbcea99311e01755e595b20a1d337ab9dd7，[PR #8963](https://github.com/TrillionniumFoundation/hepta-private-ci/pull/8963)，以及[M02_Deployment_Error_Transfer_20270102_446d_ZH.md](https://chatgpt.com/library?file_id=libfile_fde3_f-5f04d0e475a0819190e82f90ec3bfd0d_8da960a3c0b48191a74898256d846263&account_id=personal)。

