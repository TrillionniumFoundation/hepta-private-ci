# 两层归一化与二次读出的跨后端误差：证明、条件和参考接口

本稿给出有限面板上的条件误差链，分别约束两层标准化后的二次特征、ridge 权重、分数、Brier/NLL 与有界动作效用。参考程序只做精确有理数算术和向上包围；它不产生模型、不拟合自然数据、不认证输入界，也不放宽缓存身份门。

**当前实际证据只足以计算隐藏矩阵差异的上界。实际共同 normalizer、二次 head 和正规方程误差证书尚缺，不能给真实 ridge/效用差的数值保证。** 小误差、严格 hash 不同、是否保持预测质量是三个不同命题。

## 1. 冻结来源和真实计算语义

来源均按固定 commit 读取，未用浮动 main 替代：

- quadratic_readout.py：commit 06e933869d4a2e0323e6959dbc0013595f159525，blob 8c6d1790fd2d29be388a673269692b44a90effb6。
- ridge_readout.py：同 commit，blob 08166c6d0816f3173f70a9b1b07554f3e7b21de8。
- PROTOCOL.json：同 commit，blob 41356ed33a071846fb5d77591efdb2f5fceda903。
- 实际 COMPARISON.json：commit 748eedbc5a47ae640fc84c212842c2188a591cb0，blob 67a242cd29bc958f7e12c88fb44824316605dca5，SHA256 43497af057b9e4c7830069c8cfd93d9e585c0e2c33417961689550d5af562fc9。本目录输入复用同一原 blob。

实际 feature map 是
\[
z=S^{-1}(h-\mu),\quad q(z)=\operatorname{upper}(zz^T),\quad
\phi(h)=\begin{bmatrix}z\\T^{-1}(q(z)-\nu)\end{bmatrix}. \tag{1}
\]
这里 \(d=32\)，\(m=d(d+1)/2=528\)，最终宽度 560；上三角按先 \(i\) 后 \(j\ge i\) 排列，交叉项**没有** \(\sqrt2\) 倍率。\(S,T\) 是不同的正对角尺度矩阵。不能忽略第二层尺度。

实际 quadratic head 的偏置是固定训练 label mean，不是同次正规方程中新解的自由截距。全部 560×256 权重受 ridge 惩罚。原损失是“逐目标平均、逐类别求和的 raw SSE + \(\lambda\|W\|_F^2\)”，没有 \(1/2\)；名义 \(\lambda=10^{-6}\)。实际浮点常量应按存储字节解释。

概率 map 是欧氏 simplex projection 后的 uniform mix：
\[
p(s)=(1-\eta)\Pi_\Delta(s)+\eta\mathbf1/C,\quad
\eta=10^{-6},\ C=256. \tag{2}
\]
它不是 softmax。原实现还有浮点归一化和 mixture 算术，后文单列。

原程序在拟合前要求原始 moments 逐字节复现；不同缓存不能自动进入旧 fit。本文“B 设计矩阵/ridge 系统”是条件数学对象，不表示已执行或允许新 B 拟合。旧协议历史资源提案也不用于本稿执行预算。

## 2. 已观察隐藏差异能给什么界

报告有相同 100 个批次，每批 512×32，共 51,200 行、1,638,400 个 F32 word。A cache 是
5d97e29d1a974e0e9ac5284cd5b91c46070e25a6832f03e49dc897e52347faa3；
B DEFAULT 是
b5f9b45c47f18d03e6183326a56fbda1d11ae464837e19aa18ae4ed48bfbc92d。
A 复现 r3；B 不等于历史缓存。642,030 个 word 改变，最大报告绝对差 \(2^{-21}\)。

首个**已记录站点**差异是 blocks.0.out.input；此前 embedding/drive/time/gate 站点相同。原记录只有 15 个模块站点，并非所有基本运算，不能证明某条指令是因果根源，也不能证明历史运行的后端。

批 \(k\) 的 changed-word 数为 \(c_k\)，报告最大值为 \(\widehat m_k\)。生产比较器把有限 F32 精确转为 binary64 再相减。若减法是 round-to-nearest，取 \(u=2^{-53}\)。非零有限 F32 差至少 \(2^{-149}\)、至多约 \(2^{129}\)，不会在 binary64 下溢或溢出。相对舍入界给
\[
|a-b|\le|\mathrm{fl}(a-b)|/(1-u),\qquad m_k^+=\widehat m_k/(1-u).
\]
因此保留微小外包，不把报告浮点结果未经说明当实数精确上界：
\[
\|H_B-H_A\|_F^2\le\sum_k c_k(m_k^+)^2=:E_H^2,\quad
\|H_B-H_A\|_2\le E_H, \tag{3}
\]
\[
\max_i\|h_{B,i}-h_{A,i}\|_2\le\sqrt d\max_k m_k^+,\qquad
\operatorname{RMS}_{\rm row}\le E_H/\sqrt{51200}. \tag{4}
\]
未改 word 差为零；signed-zero 的 changed 计数只令此界保守。批内差值集中在哪些行未知，不能把 RMS 当每行界。

observed_hidden_bound.py 核原 SHA、两 cache、完整 batch/shape/count 后，用 Fraction 和向上平方根计算 (3)–(4)。它不读 ROG 原数组、不产生额外 forward、不从摘要反推历史误差。生产运算或报告浮点往返不满足条件时，应拒绝本界，不调整旧身份门。

## 3. 共同固定 normalizer 的精确实数界

先把存储参数当精确实数，不混入实现舍入。假设
\[
\min_i S_{ii}\ge s_*>0,\quad\min_j T_{jj}\ge t_*>0,\quad
\|z_A\|_2\le r_A,\quad\|z_B\|_2\le r_B,\quad\|h_B-h_A\|_2\le e_h.
\]
由共同 \(\mu,S\) 得 \(e_z:=\|z_B-z_A\|_2\le e_h/s_*\)。精确恒等式
\[
z_Bz_B^T-z_Az_A^T=(z_B-z_A)z_B^T+z_A(z_B-z_A)^T
\]
及 \(\|xy^T\|_F=\|x\|_2\|y\|_2\)，给出
\(\|q_B-q_A\|_2\le(r_A+r_B)e_z\)，因为上三角选取范数不超过完整 Frobenius 范数。
共同 \(\nu\) 在差中消去，再经 \(T^{-1}\)：
\[
\boxed{\|\phi_B-\phi_A\|_2\le
{e_h\over s_*}\sqrt{1+\left({r_A+r_B\over t_*}\right)^2}.} \tag{5}
\]
shared_lift_bound 实现此式；不需要二次项独立，也不对对角项另乘 2。

对矩阵逐行应用，若标准化隐藏范数有统一上包，
\[
\|X_B-X_A\|_2\le\|X_B-X_A\|_F
\le{E_H\over s_*}\sqrt{1+\left({r_A+r_B\over t_*}\right)^2}. \tag{6}
\]
逐行平方上界之和可更紧。

原代码由浮点 variance floor 生成尺度。文本中的 \(10^{-6}\) 不能直接当所有存储尺度的精确有理数下界；应读取真实尺度字节、精确转为有理数后取最小值，或给经证明的向下包围。缺 \(\nu,T,r_A,r_B\) 时只能保留条件公式。

## 4. 浮点实现误差另列

设基本 binary64 RN 运算满足
\[
|\mathrm{fl}(x)-x|\le u|x|+\tau,\quad u=2^{-53},\quad\tau=2^{-1075}, \tag{7}
\]
无 overflow、使用 gradual underflow、无未建模的 FTZ/DAZ，并执行所声明的分开乘/减/除顺序。这是充分操作假设，不是全部硬件认证。

对 \(\mathrm{fl}(\mathrm{fl}(h-\mu)/s)\)，若
\(\|h-\mu\|_2\le a,\ s_i\ge s_*\)，第一次误差范数不超过
\(ua+\sqrt d\,\tau\)。再除并计第二次误差，得到
\[
N(a,s_*,d)=(2u+u^2)a/s_*+
\sqrt d\,\tau[(1+u)/s_*+1]. \tag{8}
\]
故实际存储 \(\widehat z\) 的差为
\[
\|\widehat z_B-\widehat z_A\|_2
\le e_h/s_*+N(a_A,s_*,d)+N(a_B,s_*,d)=:\widehat e_z. \tag{9}
\]

\(r\) 上包**实际存储** \(\widehat z\) 范数，\(v_\nu\ge\|\nu\|_2\)。
乘法误差范数不超过 \(P(r)=ur^2+\sqrt m\,\tau\)，因为
\(\|q(\widehat z)\|_2\le r^2\)。再减均值除尺度的二次块总误差：
\[
Q(r)=P(r)/t_*+N(r^2+v_\nu+P(r),t_*,m). \tag{10}
\]
于是
\[
\widehat e_q={(r_A+r_B)\widehat e_z\over t_*}+Q(r_A)+Q(r_B),\quad
\|\widehat\phi_B-\widehat\phi_A\|_2\le\sqrt{\widehat e_z^2+\widehat e_q^2}. \tag{11}
\]
shared_lift_fp64_bound 实现它；拼接本身无新数值运算。

这没有包含 BLAS、累计 moments、covariance 减法抵消、eigvalsh、solve 或分数矩阵乘误差，不能代替整个系统误差。运行时不满足 (7) 也不能沿用。


## 5. Ridge 的精确扰动恒等式

设同一 \(n\) 行、同一居中目标 \(Y_c\)、同一固定偏置、同一 \(\lambda>0\) 和同一 prior \(P\)。原协议为 \(P=0\)，这里保留一般共同 prior 以说明其取消条件：
\[
L_i(W)=n^{-1}\|X_iW-Y_c\|_F^2+\lambda\|W-P\|_F^2,\quad
A_i=n^{-1}X_i^TX_i+\lambda I,\quad
B_i=n^{-1}X_i^TY_c+\lambda P. \tag{12}
\]
把实际或理想权重均作为精确存储矩阵解释，定义
\(g_i=A_iW_i-B_i\)。精确 solve 的 \(g_i=0\)，实现权重不应默认如此。
令 \(E=X_B-X_A,\ \Delta W=W_B-W_A,\ R_A=Y_c-X_AW_A\)。
直接展开给
\[
\boxed{A_B\Delta W
 =n^{-1}E^TR_A-n^{-1}X_B^TEW_A+g_B-g_A.} \tag{13}
\]
证明：由 \(A_BW_B=B_B+g_B\)、\(A_AW_A=B_A+g_A\)，
\(A_B\Delta W=(B_B-B_A)-(A_B-A_A)W_A+g_B-g_A\)。
又
\(B_B-B_A=E^TY_c/n\)，
\(A_B-A_A=(E^TX_A+X_B^TE)/n\)，即得 (13)。

若
\[
\lambda_{\min}(A_B)\ge\alpha_B>0,\quad
\|E\|_2\le e,\ \|X_B\|_2\le x_B,\
\|R_A\|_F\le r_A^{\rm data},\ \|W_A\|_F\le w_A,\
\|g_i\|_F\le\gamma_i ,
\]
则
\[
\boxed{\|\Delta W\|_F\le
{e(r_A^{\rm data}+x_Bw_A)/n+\gamma_A+\gamma_B\over\alpha_B}
=:D_W.} \tag{14}
\]
这正是 ridge_displacement_bound。注意常数 \(1/n\)，不能把总平方损失的正规方程误当原均值损失。

对**定义在 (12) 中的精确设计矩阵系统**，恒有
\(\alpha_B\ge\lambda\)，因为 \(v^TA_Bv=\|X_Bv\|_2^2/n+\lambda\|v\|_2^2\)。
但要把此界用于计算所得 \(W_i\)，必须给它相对 (12) 的真实残差 \(\gamma_i\)，不能用名义正则化替代该项。

### 5.1 浮点 covariance 与真实设计系统不同

实际源码按浮点 moments 构造 covariance/cross，再 symmetrize、加 ridge。设
\[
\widehat A_i=A_i+\Gamma_i,\quad
\widehat B_i=B_i+\Xi_i,\quad
d_i=\widehat A_iW_i-\widehat B_i.
\]
于是
\[
g_i=d_i-\Gamma_iW_i+\Xi_i,\quad
\|g_i\|_F\le\|d_i\|_F+\|\Gamma_i\|_2\|W_i\|_F+\|\Xi_i\|_F. \tag{15}
\]
true_normal_residual_bound 实现右侧。这里的 \(\|d_i\|\) 自身也要可靠包围；原 relative residual \(\le10^{-8}\) 是数值检查，不自动证明残差计算没有舍入误差。

原理想 centering 在精确均值下令特征均值为零；若共同固定 A 的 normalizer 用于 B，B 的特征均值未必为零。不能未经证明把“重新计算的 covariance”当 \(X_B^TX_B/n\)，也不能省略 centered target 的 cross 修正。对应差必须进入 \(\Gamma,\Xi\)，或直接从声明的设计矩阵建立系统。

浮点 covariance 可因抵消变成不定；\(\widehat A=\widehat G+\lambda I\) 的最小特征值不必至少 \(\lambda\)。一次浮点 eigvalsh 的正值也不是严格谱下界。原常数特征置零规则、原始 moment replay 和正常数值检查均保留；本文不绕过它们。

### 5.2 只比较已存储系统的另一条界

若无法给 (15) 的设计误差，但能证实两个存储系统、右端及其严格谱界，则直接使用
\[
\widehat A_B\Delta W
 =(\widehat B_B-\widehat B_A)
 -(\widehat A_B-\widehat A_A)W_A+d_B-d_A,
\]
\[
\|\Delta W\|_F\le
{\|\widehat B_B-\widehat B_A\|_F+
 \|\widehat A_B-\widehat A_A\|_2\|W_A\|_F+
 \|d_A\|_F+\|d_B\|_F\over\widehat\alpha_B}. \tag{16}
\]
stored_system_displacement_bound 实现 (16)，但不声称拟合的是原真实 raw objective。

symmetric_gershgorin_lower 对精确有理数对称存储矩阵返回
\[
\min_i\left(\widehat A_{ii}-\sum_{j\ne i}|\widehat A_{ij}|\right). \tag{17}
\]
对任意向量，用 \(2|v_iv_j|\le v_i^2+v_j^2\) 直接证明这是最小特征值下界。它为正时足够；非正可能只是保守，**不等于矩阵不正定**。接口没有把失败悄悄替换成 \(\lambda\) 的 fallback。

### 5.3 对同一个原目标的差值

把 \(W_B\) 代入 A 的同一目标，精确展开：
\[
L_A(W_B)-L_A(W_A)
 =2\langle g_A,\Delta W\rangle+
 n^{-1}\|X_A\Delta W\|_F^2+\lambda\|\Delta W\|_F^2.
\]
因此
\[
L_A(W_B)-L_A(W_A)
 \le 2\gamma_A D_W+(x_A^2/n+\lambda)D_W^2. \tag{18}
\]
若 \(g_A=0\)，差值非负；若 \(W_A\) 只是近似解，不能断言非负。该式控制重新使用一个 head 的代价，不证明 B 优于 A，更不证明 BP 劣势。

没有条件数信息就不能把“输入小差”说成“权重小差”。例如中心目标 \((-1,1)\)、两设计 \((-e,e)\)、\((-2e,2e)\)，取 \(\lambda=e^2\)，精确权重分别为 \(1/(2e)\)、\(2/(5e)\)；设计差趋零而权重差 \(1/(10e)\) 发散。这是随正则化变化的数学族，不是原固定 \(\lambda=10^{-6}\) 实验结果。

## 6. 分数、simplex 与效用

对一个配对查询行，固定或显式计入偏置差：
\[
s_B-s_A=x_B\Delta W+(x_B-x_A)W_A+(b_B-b_A).
\]
若分数实现另有两臂矩阵乘/加法误差界 \(\sigma_A,\sigma_B\)，则
\[
D_s=\|x_B\|_2D_W+\|x_B-x_A\|_2w_A+
 \|b_B-b_A\|_2+\sigma_A+\sigma_B \tag{19}
\]
上包实际分数差。训练面板的平均界不能自动用于新查询；必须另证查询所在域的行范数和差。

### 6.1 投影非扩张的证明

对 \(p=\Pi_\Delta(s)\)，最优性给
\(\langle s-p,z-p\rangle\le0\) 对全部 \(z\in\Delta\) 成立。
分别令另一臂投影为 \(z\)，相加得
\(\|p_B-p_A\|_2^2\le\langle s_B-s_A,p_B-p_A\rangle\)，
Cauchy–Schwarz 得 \(\|p_B-p_A\|_2\le\|s_B-s_A\|_2\)。
共同 mixture 后：
\[
\|p(s_B)-p(s_A)\|_2\le(1-\eta)D_s. \tag{20}
\]
这是精确 map 的结论；原浮点排序、threshold、除总和、再 mixture 不由此自动变成精确投影。

令实际 final vector 相对理想 mixed projection 的误差界为
\(\epsilon_A,\epsilon_B\)。三角不等式给
\[
D_p=(1-\eta)D_s+\epsilon_A+\epsilon_B. \tag{21}
\]
simplex_metric_bounds 要求显式传入两误差；填 0 只代表已明确使用理想算术或另证零误差。

### 6.2 可复核的投影误差证书

对实际中间向量 \(\widehat p\ge0\)、正总和，精确规范化
\(v=\widehat p/\sum_i\widehat p_i\in\Delta\)，令
\[
G(v;s)=\langle v-s,v\rangle-\min_i(v_i-s_i).
\]
设 \(p^*=\Pi_\Delta(s)\)。simplex 上线性泛函的极值在顶点，故
\[
G(v;s)\ge\langle v-s,v-p^*\rangle
 =\|v-p^*\|_2^2+\langle p^*-s,v-p^*\rangle
 \ge\|v-p^*\|_2^2.
\]
所以
\[
\|\widehat p-p^*\|_2\le\|\widehat p-v\|_2+\sqrt{G(v;s)}. \tag{22}
\]
projection_gap_certificate 用全部 score 与 output 的精确有理数值计算它。
“sum 接近 1”本身不是投影证书：在 score \((0,2)\) 下，\((1,0)\) 总和恰为 1，却与正确投影 \((0,1)\) 完全相反。

若实际 final vector 为 \(\widehat f\)，直接与
\(m(v)=(1-\eta)v+\eta\mathbf1/C\) 比：
\[
\|\widehat f-p(s)\|_2
 \le\|\widehat f-m(v)\|_2+(1-\eta)\sqrt{G(v;s)}. \tag{23}
\]
final_probability_error_bound 实现 (23)。它包括实际后续归一化/mixture 的偏差，而不是假定它们精确。没有保留这些向量时不能凭空生成证书。

### 6.3 Brier、NLL、动作效用和 accuracy

对 one-hot 真值 \(y\)，理想概率 \(\|p-y\|_2\le\sqrt2\)。
即使实际向量总和并非精确 1，由 (21) 和各自 residual：
\[
|\|\widehat p_B-y\|_2^2-\|\widehat p_A-y\|_2^2|
 \le D_p(2\sqrt2+\epsilon_A+\epsilon_B). \tag{24}
\]
这是原“逐类别求和 Brier”的约定，不是除以 \(C\) 的另一种定义。

设 \(a_*=\eta/C-\max(\epsilon_A,\epsilon_B)>0\)。
两个真实类别分量均至少 \(a_*\)，且差不超过 \(D_p\)，所以
\[
|\log\widehat p_{B,y}-\log\widehat p_{A,y}|
 \le\log(1+D_p/a_*). \tag{25}
\]
若 \(a_*\le0\)，参考接口返回 NLL bound=None，不补一个虚假的有限值。
对 \(x\ge1\)，程序用
\[
\log x\le\min\{x-1,\tfrac7{10}\lceil\log_2x\rceil\}
\]
计算有理上包。第二项由 \(\log2<7/10\)；例如
\(1+0.7+0.7^2/2+0.7^3/6>2\)，所以 \(e^{0.7}>2\)。
原极小 mix floor 会使 NLL 界很保守，这是结果，不是忽略 floor 的理由。

**若比较的两向量确是同一动作集上的概率分布**，才有
\[
\operatorname{TV}\le\min(1,\sqrt C D_p/2),\quad
|\mathbb E_B U-\mathbb E_A U|\le
(\max U-\min U)\operatorname{TV}. \tag{26}
\]
第二式可减去 \(U\) 的下界，用零总质量差的正负部证明。原 metric 函数只检查 sum tolerance；不能不经处理把未精确归一化的 floating vector 直接当概率律来使用 (26)。接口字段明确带 if_both_are_distributions。

对 argmax，只有原向量 margin 严格大于两倍 \(L_\infty\) 扰动上界才保证标签不变。等号可能打平；任意小的 score 扰动可交换两个近乎并列标签。若 actual argmax 使用概率，就应检查实际概率 margin，不能把不同向量的 margin 代入。


## 7. 各自重新估计 normalizer：不能沿用共同参数的取消

设两臂均值/尺度分别为 \(\mu_A,S_A,\nu_A,T_A\) 与 B 的对应量。
有精确恒等式
\[
z_B-z_A=S_B^{-1}(h_B-h_A)
 +(S_B^{-1}-S_A^{-1})(h_A-\mu_A)-S_B^{-1}(\mu_B-\mu_A). \tag{27}
\]
因此若 B 尺度下界为 \(s_{B,*}\)，
\[
e_z\le (e_h+\|\mu_B-\mu_A\|_2)/s_{B,*}
 +\|S_B^{-1}-S_A^{-1}\|_2\|h_A-\mu_A\|_2. \tag{28}
\]
对二次块 \(u=T^{-1}(q-\nu)\)，同理
\[
u_B-u_A=T_B^{-1}(q_B-q_A)
 +(T_B^{-1}-T_A^{-1})(q_A-\nu_A)-T_B^{-1}(\nu_B-\nu_A),
\]
\[
e_u\le[(r_A+r_B)e_z+\|\nu_B-\nu_A\|_2]/t_{B,*}
 +\|T_B^{-1}-T_A^{-1}\|_2\|q_A-\nu_A\|_2. \tag{29}
\]
最后取 \(\sqrt{e_z^2+e_u^2}\)。reestimated_lift_bound 实现 (28)–(29) 的精确映射版本；若两臂 normalizer 的生成或特征运算有误差，仍须显式加项。

这些差量可以在有真实数据时计算，也可在额外精确经验统计假设下上包。例如同 \(n\) 个配对样本，均值差
\(\|\mu_B-\mu_A\|_2\le\|H_B-H_A\|_F/\sqrt n\)。
对某一列的真实样本标准差
\(s(h)=\|C_nh\|_2/\sqrt n\)，\(C_n=I-\mathbf1\mathbf1^T/n\) 为正交投影，所以
\[
|s(h_B)-s(h_A)|\le\|h_B-h_A\|_2/\sqrt n.
\]
共同实数 floor \(a>0\) 下 \(\max(a,s)\) 仍满足此 Lipschitz 界，且
\[
|S_{B,ii}^{-1}-S_{A,ii}^{-1}|
 \le |S_{B,ii}-S_{A,ii}|/(s_{A,*}s_{B,*}).
\]
对真实二次行可重复此论证。它不假设均值、方差、样本之间独立。

原源码以累计浮点 moments 再相减取得 variance，不能未经误差分析把它替换成上面的精确 centered norm。方差抵消、存储常量、常数列 mask 与 floor 的影响须保留。不同 normalizer 也改变权重坐标和 L2 正则化的实际几何；即使每臂都使用同一个数字 \(\lambda\)，不能称为同一物理函数空间惩罚，更不能据两臂各自损失下降推出跨代原目标单调。

## 8. 有限策略和递归 NDU 还需要哪些前提

(26) 只是一处共同条件下的动作分布界。要扩展到一个有限 \(D\) 步过程，需要对**全部可能访问、语义相同的条件行**提供核 TV 界 \(\epsilon_\ell\)，并提供初始共同状态分布差 \(\epsilon_0\)。只要两条历史仍相同，就用该行的最大耦合；第一次失配的并集给
\[
\operatorname{TV}(\text{完整路径律}_A,\text{完整路径律}_B)
 \le\delta=\min(1,\epsilon_0+\textstyle\sum_{\ell=1}^D\epsilon_\ell). \tag{30}
\]
自适应策略可依相同可见历史决定动作，但评分、状态/记忆语义和条件核必须共同定义；未覆盖或未访问的行不能补零。

若整个路径回报是取值范围宽 \(R_{\rm path}\) 的同一函数，期望差不超过 \(R_{\rm path}\delta\)。真实费用有差时额外扣一次有效费用界；已经纳入共同路径回报的费用不可再重复扣。

非线性递归 NDU 并非普通期望。只有在现有已证明的有限盒、共同策略/目标/费用语义及 NDU 参数前提下，并已提供合法 forest 稳定常数 \(L_D\)，才可接用
\(\min(M,2L_D\delta)\) 一类既有值界。相关版本的条件包括 \(\rho>\lambda_{\rm NDU}\ge0\)、\(\beta M\le1\) 与盒不变性；这里的 \(\lambda_{\rm NDU}\) 与 ridge 正则化不是同一变量。模型偏差、输入分布漂移、数字评价误差和未知费用还要单列。

本稿不重新证明该整套 NDU forest 定理，也不把它的符号 \(L_D\) 当已量测常数。来源是固定 main63013 的 adaptive/controlled-drift 数学及其显式依赖；本稿独立审阅说明另存。当前单个 51,200 行缓存面板不覆盖所有新上下文或未来用户，不能自动产生 (30) 所需 uniform row certificate。

若要接受两个评价结果的“新版本真实改善”，必须在相同目标与环境下，用报告增益减去两侧完整误差界及尚未包含的真实成本。误差界有限或变小，本身不是正收益证据。

## 9. 参考接口、外包与拒绝语义

backend_perturbation.py 不隐式接受 float、complex、bool、字符串或带 __float__ 的对象，只接受精确 int/Fraction。浮点源值若要使用，调用方须显式按实际存储值转为 Fraction，并独立证实它是上界还是下界。

平方根对 \(x=a/b\ge0\) 使用 integer isqrt，返回 \(r=k2^{-p}\)：
先取 \(k=\lfloor\sqrt{\lfloor a2^{2p}/b\rfloor}\rfloor\)，若
\(k^2b<a2^{2p}\) 则加一。于是 \(r^2\ge x\)；若 \(k>0\)，前一格平方严格小于 \(x\)。
默认 \(p=64\)，允许 8..128。对极小量，绝对网格会保守变宽，不能把显示小数拿来替代有理结果。输入分子/分母各限 16,384 bit，维度/行数也有明确界；这是参考算术范围，不是硬实时认证。

| 接口 | 所需额外事实 | 失败/范围 |
| --- | --- | --- |
| shared_lift_bound | 同一两层 normalizer、尺度正下界、两 z 范数 | 不适用于重新估计参数 |
| shared_lift_fp64_bound | 上述加 RN/gradual-underflow/操作序列和实际 stored-z 范数 | 不覆盖 BLAS/moments |
| reestimated_lift_bound | 每层均值与 reciprocal-scale 的真实差 | 不推定这些来自可靠 moments |
| ridge_displacement_bound | 同 targets/bias/prior/λ、真实正规方程 residual、正谱下界 | 不把 reported residual 当严格 certificate |
| stored_system_displacement_bound | 实际两系统差及真实 residual/谱界 | 不证明原 raw objective |
| projection_gap_certificate / final_probability_error_bound | 实际全部 score/intermediate/final 值 | 不能用 missing data 合成证书 |
| simplex_metric_bounds | 两侧 final residual；TV 还需合法概率律 | positive floor 不可证时 NLL=None |
| observed_hidden_bound | 原 report 完整身份及 producer 舍入前提 | downstream numeric guarantee 明确为 false |

所有函数都不能证明外部 bounds 的真实性、数据权限、teacher 合法性、独立统计样本、在线 current owner、proof-of-useful-work 或支付。接口没有签发成功训练收据。

## 10. 有限验证计划和不能外推的部分

预先固定 11 项控制：输入/平方根外包、32→560 两层直接有理数 oracle、显式 elementwise RN 序列及下溢、不同 normalizer、六组 2×2 正规方程的精确恒等式与原目标因子、存储矩阵 residual/谱、预测与 simplex/Brier/NLL/动作效用、投影 gap、非精确 mass 的概率 residual、conditioning/argmax 反例、实际 report 的只读派生与旧 SHA 拒绝。

六组系统各有 A/B 两个封闭 2×2 逆式计算，共 12 次固定代数计算；这不是 12 次自然数据训练、不是原 quadratic fit，也没有调用模型或 NumPy solver。11 是测试函数数，不能把内部循环、样本行、批次数再累计成额外测试通过数。NLL 的算术 oracle 使用独立 atanh 级数和有理 remainder 上包，不依赖一个浮点 log 近似作证明。

有限控制只能检出本实现中相应错误，不能替代上述全域数学证明，也不认证一整套硬件舍入。执行源、解释器、命令、stdout/stderr 和终态另存；在原件未产生前状态为 NOT_RUN。just fmt 通道也须单独记录，格式化后不重复同批测试。原科学精确 hash 门始终没有改成 allclose。

## 11. 原理出处与原源码链接

推导使用标准范数恒等式、凸投影最优性和显式舍入假设；不是新的集中不等式或全局神经训练理论。

1. N. J. Higham, *Accuracy and Stability of Numerical Algorithms*, 2nd ed., SIAM, 2002。浮点误差背景；本稿 (8)–(11) 已独立展开。
   https://epubs.siam.org/doi/10.1137/1.9780898718027
2. J. Duchi, S. Shalev-Shwartz, Y. Singer, T. Chandra, *Efficient Projections onto the l1-Ball for Learning in High Dimensions*, ICML 2008。原投影算法背景；本稿的非扩张和 gap 界给出独立证明。
   https://icml.cc/Conferences/2008/papers/361.pdf
3. 冻结 quadratic 实现：
   https://github.com/TrillionniumFoundation/hepta-private-ci/blob/06e933869d4a2e0323e6959dbc0013595f159525/research/decentralized_cell_continual_20261229_b949/diagnostics/quadratic_lift_protocol/quadratic_readout.py
4. 冻结 probability/metrics 实现：
   https://github.com/TrillionniumFoundation/hepta-private-ci/blob/06e933869d4a2e0323e6959dbc0013595f159525/research/decentralized_cell_20261229/natural_text_zero_bp/ridge_readout.py
5. 实际 comparison：
   https://github.com/TrillionniumFoundation/hepta-private-ci/blob/748eedbc5a47ae640fc84c212842c2188a591cb0/research/decentralized_cell_continual_20261229_b949/integration/quadratic_new_object_preflight_20261230/rog_cache_backend_diagnostic_r1/actual_run/COMPARISON.json

