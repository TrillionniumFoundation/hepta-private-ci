# 质量加权、信赖域与度量一致的读出 transport

## 1. 研究问题与本轮增量

[上一轮 HCSN 记录](../pft_joint_transport_20261229_9712/hcsn_transport_results.json) 表明：有限锚点的精确读出补偿可以残差很小，同时因小奇异值产生很大的更新；增加精确锚点不保证改善未见质量。[上一轮理论](../pft_joint_transport_20261229_9712/THEORY_ZH.md) 与 R16/R17 的固定特征、零空间、合并摘要工作不应重复计为新进展。

本稿把该失败转化为稳定化契约：固定目标与新表示后，在声明的质量权重、ridge、物理更新半径和参数度量内求最优近似；对观测噪声、特征扰动、数值求解和存储误差给出后验界。SVD、Tikhonov 正则化及凸二次规划是标准线性代数，不主张基础结论原创。增量在于把路径、有限锚点误差界、坐标契约和真实写回组合到同一个读出编辑问题。

这不是从输入/输出唯一恢复未知全部权重。正则化选择靠近已知 prior 的受限候选，不增加原逆问题缺少的信息。

## 2. 问题、质量权重与物理度量

旧表示 \(H_0\in\mathbb R^{n\times d_0}\)，新表示 \(H\in\mathbb R^{n\times d}\)，旧读出 \(W_0\in\mathbb R^{V\times d_0}\)。令 \(P\in\mathbb R^{d\times V}\) 为新坐标的 prior 读出转置。更新 \(D=\Delta W^T\)，最终读出为 \((P+D)^T\)。宽度改变且没有自然 prior 时，必须显式提供 \(P\)。

为保护 softmax 可观察量，令 \(C=I-\mathbf1\mathbf1^T/V\)，\(R=(H_0W_0^T-HP)C\)。实现可逐行减词表均值，不必构造 \(C\)。以下选择 \(DC=D\)。其他编辑目标可按行堆叠，但需另行声明其含义。

质量权重 \(q_i\ge0\) 固定，\(Q=\operatorname{diag}(q_i)\)。默认 \(q_i=1/n\) 表示平均锚点误差；显式权重保留原给定质量，不暗中归一。零权重行没有由该目标提供的保护；全零权重在数学上可按最小范数约定返回零更新，工程接口也可明确拒绝零观测质量输入。

设 \(M\succ0\) 是特征参数度量，\(M=LL^T\) 为下三角 Cholesky 分解。定义

\[
\|D\|_M^2=\operatorname{tr}(D^TMD),\quad
Z=L^TD,\quad A=Q^{1/2}HL^{-T},\quad Y=Q^{1/2}R.
\]

白化用线性求解实现，不需显式求逆。本文研究

\[
\tag{P}
\min_{\|Z\|_F\le\rho}
f(Z)=\tfrac12\|AZ-Y\|_F^2+\tfrac\lambda2\|Z\|_F^2,\qquad\lambda\ge0.
\]

无半径时去掉约束。欧氏 Frobenius 更新对应 \(M=I\)。中心化不增加拟合误差或特征度量，因此唯一正则解及最小范数代表均满足 \(DC=D\)。

将全部 \(q_i\) 乘 \(c>0\) 而保留 \(\lambda\)，等价于原权重下改用 \(\lambda/c\)，半径不变。仅当 \(\lambda=0\) 时整体权重缩放不改变受限最优解集合。比较时必须记录权重总质量、归一规则与半径单位。

## 3. SVD 路径、单调范数与受限最优性

### 命题 1：路径

令 \(A=U_r\Sigma_rV_r^T\) 为正奇异值部分，\(\sigma_j>0\)，\(b_j=\|u_j^TY\|_2^2\)。对 \(\alpha>0\)，

\[
\tag{1}
Z_\alpha=V_r\operatorname{diag}\!\left(\frac{\sigma_j}{\sigma_j^2+\alpha}\right)U_r^TY.
\]

\(\alpha=0\) 时取 \(Z_0=A^\dagger Y\) 为最小范数代表。于是

\[
\tag{2}
\|Z_\alpha\|_F^2=\sum_j\frac{\sigma_j^2b_j}{(\sigma_j^2+\alpha)^2},\quad
\frac{d}{d\alpha}\|Z_\alpha\|_F^2=-2\sum_j\frac{\sigma_j^2b_j}{(\sigma_j^2+\alpha)^3}.
\]

若 \(A^TY\ne0\)，范数严格递减并趋于零；否则整个最小范数路径为零。残差满足

\[
\tag{3}
\|AZ_\alpha-Y\|_F^2=
\|(I-U_rU_r^T)Y\|_F^2+
\sum_j\left(\frac{\alpha}{\sigma_j^2+\alpha}\right)^2b_j,
\]

故随 \(\alpha\) 非减。减小更新范数一般需要接受更大的锚点残差。

**证明。** 在右奇异向量及其正交补中分解参数。各方向的一阶条件为 \((\sigma_j^2+\alpha)z_j=\sigma_j u_j^TY\)；核空间分量在正 ridge 或最小范数约定下为零。正交性给出式 (2)、(3)，求导得到单调性。证毕。

### 命题 2：KKT 与退化情形

当 \(0<\rho<\infty\)，必要且充分 KKT 条件为

\[
\tag{4}
A^T(AZ-Y)+(\lambda+\mu)Z=0,\quad
\mu\ge0,\quad\|Z\|_F\le\rho,\quad
\mu(\|Z\|_F^2-\rho^2)=0.
\]

若 \(\|Z_\lambda\|_F\le\rho\)，返回无约束解；否则存在唯一 \(\mu>0\) 使 \(\|Z_{\lambda+\mu}\|_F=\rho\)。求根可用上括界 \(\alpha_{\rm hi}=\|A^TY\|_F/\rho\)，因为 \(\|Z_\alpha\|_F\le\|A^TY\|_F/\alpha\)。

**证明。** 正半径时零点严格可行，凸问题满足 Slater 条件，故 KKT 必要充分。固定乘子时拉格朗日极小点为式 (1)。范数的连续性、严格单调性及零极限给出唯一正根；\(\lambda+\mu>0\) 时拉格朗日 Hessian 正定，故最优解唯一。证毕。

- \(\rho=0\)：唯一可行解为零。平方球约束的梯度此时为零；除非 \(A^TY=0\)，不存在式 (4) 的有限乘子。直接返回零，不以有限乘子伪装退化问题。
- \(\lambda=0\)、秩亏、无约束或半径足够大：所有最小二乘解为 \(Z_0+N\)，\(AN=0\)，且 \(\|Z_0+N\|_F^2=\|Z_0\|_F^2+\|N\|_F^2\)。球内者均最优；返回 \(Z_0\) 是最小范数选择，不是唯一恢复。
- \(\rho=\|Z_0\|_F\)：球内只容许该最小范数代表，虽然乘子可为零。
- 数值秩阈值不是精确秩证明。正 ridge 不应静默截去小的非零奇异方向；否则求的是另一个截断问题。阈值用于诊断或零 ridge 数值伪逆时，应记录它并在原始矩阵上重算 KKT/残差。

## 4. 固定特征下的目标噪声界

无约束解对目标扰动 \(E_Y\) 的变化为

\[
\Delta Z_\lambda
=V_r\operatorname{diag}\!\left(\frac{\sigma_j}{\sigma_j^2+\lambda}\right)U_r^TE_Y.
\]

当 \(\lambda>0\)，由 \((\sigma-\sqrt\lambda)^2\ge0\)，

\[
\tag{5}
\|\Delta Z_\lambda\|_F\le\frac{\|E_Y\|_F}{2\sqrt\lambda}.
\]

伪逆在对应方向放大 \(1/\sigma_j\)。训练预测映射的 ridge 因子为 \(\sigma_j^2/(\sigma_j^2+\lambda)\le1\)；训练预测不放大，不代表参数或未见特征预测也不放大。

式 (5) 也适用于同一固定球约束的两个 ridge 最优解。**证明：** 将两个变分最优性不等式相加，令 \(E=Z_1-Z_2\)，得

\[
\|AE\|_F^2+\lambda\|E\|_F^2
\le\langle AE,Y_1-Y_2\rangle
\le\|AE\|_F\|Y_1-Y_2\|_F.
\]

对 \(x=\|AE\|_F\) 完成平方，右侧减去 \(x^2\) 不超过目标扰动平方范数的 \(1/4\)。证毕。

这里要求固定 \(A\)、metric 与约束集；不包含特征变化。不能把一个候选的自适应 \(\lambda+\mu\) 当作全部扰动问题共同的固定 ridge。噪声敏感性受控也不保证标签质量改善：目标偏差、定义错误和表示错配仍可能主导。

## 5. 观测噪声、特征扰动与 KKT 后验界

### 5.1 从数据误差到梯度误差

真实白化数据为 \(A,Y\)，观测数据为 \(\widehat A,\widehat Y\)。假设有效界

\[
\|A-\widehat A\|_2\le\varepsilon_A,\qquad
\|Y-\widehat Y\|_F\le\varepsilon_Y.
\]

二者可相关，不要求独立。对任意候选 \(\widehat Z\)，令
\(\widehat r=\widehat A\widehat Z-\widehat Y\)，
\(\nu=\varepsilon_A\|\widehat Z\|_F+\varepsilon_Y\)。则

\[
\tag{6}
\|A\widehat Z-Y\|_F\le\|\widehat r\|_F+\nu.
\]

真实与观测目标梯度之差有后验上界

\[
\tag{7}
\delta_g=\varepsilon_A\|\widehat r\|_F+
(\|\widehat A\|_2+\varepsilon_A)
(\varepsilon_A\|\widehat Z\|_F+\varepsilon_Y).
\]

**证明。** 令 \(E=A-\widehat A,F=Y-\widehat Y\)。真实残差为 \(\widehat r+E\widehat Z-F\)，梯度差恰为 \(E^T\widehat r+A^T(E\widehat Z-F)\)。三角不等式及谱范数乘积界给出两式；ridge 项抵消。证毕。

本 transport 的右端含 \(-HP\)。若旧目标加权误差为 \(\varepsilon_T\)，相同新特征误差同时进入矩阵和右端，可用
\(\varepsilon_Y\le\varepsilon_T+\varepsilon_A\|L^TP\|_F\)。
这是确定性联合界，不应把两部分错误地视为独立噪声。质量权重也不确定时，其影响须包含进白化后的两个误差预算。

### 5.2 可行候选的 gap 与距离上界

候选 \(\widehat Z\) 须对声明半径实际可行。任取 \(\widehat\mu\ge0\)，定义

\[
\widehat k=\widehat A^T(\widehat A\widehat Z-\widehat Y)
+(\lambda+\widehat\mu)\widehat Z,\qquad
\eta=\|\widehat k\|_F+\delta_g.
\]

令 \(m\ge0\) 为真实 Hessian \(A^TA+\lambda I\) 的有效下界。总可取 \(m=\lambda\)，也可用

\[
m=\lambda+
\left[\max(0,\sigma_{\min}^{\rm col}(\widehat A)-\varepsilon_A)\right]^2,
\]

其中 \(\sigma_{\min}^{\rm col}(A)=\sqrt{\lambda_{\min}(A^TA)}\)，列秩亏或行数少于列数时为零，不能误用正奇异值的最小值。设

\[
s=\frac{\widehat\mu}{2}(\rho^2-\|\widehat Z\|_F^2)\ge0,\qquad
\kappa=m+\widehat\mu.
\]

若 \(\kappa>0\)，真实受限最优值 \(f_*\) 满足

\[
\tag{8}
0\le f(\widehat Z)-f_*
\le s+\frac{\eta^2}{2\kappa}.
\]

**证明。** 真实拉格朗日函数
\(\mathcal L(Z)=f(Z)+\widehat\mu(\|Z\|_F^2-\rho^2)/2\)
为 \(\kappa\)-强凸，候选处梯度范数不超过 \(\eta\)。完成平方得
\(\inf\mathcal L\ge\mathcal L(\widehat Z)-\eta^2/(2\kappa)\)。
弱对偶 \(f_*\ge\inf\mathcal L\)，而 \(f(\widehat Z)-\mathcal L(\widehat Z)=s\)，故得结论。证毕。

该上界允许求解与互补均不精确，不要求原目标严格凸；\(\lambda=0\) 而 \(\widehat\mu>0\) 时仍可有有限 gap。

令 \(a=m+\widehat\mu/2>0\)。对任意真实最优解 \(Z_*\)，还有

\[
\tag{9}
\|\widehat Z-Z_*\|_F
\le\frac{\eta+\sqrt{\eta^2+4as}}{2a}.
\]

**证明。** 真实目标梯度强单调，最优点满足变分不等式。令 \(E=\widehat Z-Z_*\)，可得
\(m\|E\|_F^2\le\eta\|E\|_F-\widehat\mu\langle\widehat Z,E\rangle\)。
由两点可行，
\(\widehat\mu\langle\widehat Z,E\rangle\ge\widehat\mu\|E\|_F^2/2-s\)。
求解二次不等式即得。证毕。

互补精确时 \(s=0\)，距离界为 \(\eta/(m+\widehat\mu/2)\)。若 \(m=\widehat\mu=0\)，不得使用正分母或宣称参数唯一性；有限球上仍有
\(f(\widehat Z)-f_*\le(\rho+\|\widehat Z\|_F)\eta\)。
无约束时取 \(\widehat\mu=s=0\)，强凸后验界需要 \(m>0\)。零半径可行集为单点，单独返回零 gap，不虚构有限乘子。

这些界只认证声明的有限数据二次目标，不认证交叉熵、总体风险或 NDU 最优性。普通浮点估计的范数若要充当有效上界，还需数值外包误差；NumPy 检查不是区间算术证明。

**公共 logit 分量的曲率边界。** 上述用列最小奇异值增强 \(m\) 的公式针对中心化参数子空间。若存储舍入使 \(\widehat ZC\ne\widehat Z\)，而真实数据项仍是 \(\| (AZ-Y)C\|_F^2/2\)，则完整参数空间的公共 logit 方向没有数据曲率。此时统一使用 \(m=\lambda\)，梯度与残差使用中心化数据项；不能仍用 \(m=\lambda+\sigma_{\min}^{\rm col}(A)^2\)。式 (7) 的同一范数上界继续成立，式 (8)、(9) 的证明对该 Hessian 仍有效。公共分量的实际范数不能从参数预算中删除。

## 6. 已知坐标变换必须同时变换度量

设已知可逆 \(T\) 满足 \(H'=HT\)。同一物理 prior 和更新对应

\[
P'=T^{-1}P,\qquad D'=T^{-1}D,\qquad M'=T^TMT.
\]

于是预测 \(H'(P'+D')=H(P+D)\)，且 \(\|D'\|_{M'}=\|D\|_M\)。两问题的可行集、目标值和最优解集合一一对应；唯一解或最小度量范数代表对应。

**证明。** 直接相乘得预测恒等式；范数恒等式来自
\(\operatorname{tr}(D'^TM'D')=\operatorname{tr}(D^TMD)\)。
若 \(S^TS=M,S'^TS'=M'\)，则 \(O=ST(S')^{-1}\) 正交，白化矩阵为 \(A'=AO\)、参数为 \(Z'=O^TZ\)，奇异值及白化范数不变。证毕。

欧氏 ridge 自动不变只涵盖正交变换。一般缩放后沿用 \(M'=I\) 会改变物理惩罚和信赖域；参数可以等价表达相同预测，不代表优化问题仍相同。这里要求变换已知且可逆，不能代替未知表示漂移或宽度变化的识别。

## 7. 有限锚点与未见泛化的额外条件

加权残差小只控制正权重的有限行。行 \(i\) 的中心化 logit 误差至多为全局加权残差除以 \(\sqrt{q_i}\)；零权重行没有此界。中心化 logit 误差 \(e_i\) 给出
\(|\Delta{\rm CE}_y|\le\sqrt2\|e_i\|_2\)，前向 KL 不超过 \(\|e_i\|_2^2/4\)：前者用交叉熵梯度范数至多 \(\sqrt2\)，后者用 log-sum-exp Hessian 谱范数至多 \(1/2\) 的 Taylor 积分余项。这些绝对误差界不保证标签损失改善。

### 确定性覆盖条件

令未见白化特征 \(a(x)=h(x)L^{-T}\)，另行假设目标残差具有表示

\[
r(x)=a(x)Z_*+\xi(x),\qquad\|Z_*\|_F\le R_*.
\]

锚点有 \(Y=AZ_*+\Xi\)。令 \(\Pi=A^\dagger A\)，
\(\ell(x)=\|a(x)A^\dagger\|_2\)。对 \(\|\widehat Z\|_F\le\rho\)，

\[
\tag{10}
\|a(x)\widehat Z-r(x)\|_2
\le \ell(x)(\|A\widehat Z-Y\|_F+\|\Xi\|_F)
+\|a(x)(I-\Pi)\|_2(\rho+R_*)+\|\xi(x)\|_2.
\]

**证明。** 分解 \(a=a\Pi+a(I-\Pi)\)，并使用
\(A(\widehat Z-Z_*)=(A\widehat Z-Y)+\Xi\)。
第一部分用 \(aA^\dagger\)，第二部分用范数预算，再加表示误差。证毕。

未见特征可能含锚点完全未观测的方向；即使位于同一行空间，病态方向也可能具有很大 leverage。缺少 \(R_*\)、表示误差或覆盖界时，不能从锚点精确推出未见误差很小。
没有显式半径时，可在式 (10)、(11) 中用已计算的 \(\|\widehat Z\|_F\) 替代 \(\rho\)，但这不补足未知 \(R_*\) 或覆盖条件。

### 总体覆盖条件

若另有有效的

\[
\Sigma=\mathbb E[a(x)^Ta(x)]\preceq cA^TA+\delta I,\qquad c,\delta\ge0,
\]

则矩阵迹与 Minkowski 不等式给出

\[
\tag{11}
\sqrt{\mathbb E\|a(x)\widehat Z-r(x)\|_2^2}
\le\sqrt{c(\|A\widehat Z-Y\|_F+\|\Xi\|_F)^2
+\delta(\rho+R_*)^2}
+\sqrt{\mathbb E\|\xi(x)\|_2^2}.
\]

该覆盖条件不是有限锚点自动证明的。另一条路径是候选、质量权重与超参数先冻结，再使用真正独立的评估数据；有效有界损失和独立同分布假设下才可应用相应浓缩界。反复按最终 test 选择权重、ridge 或半径后，不能继续把它作为独立评估。这里没有证明尾部质量改善或分布转移鲁棒性。

## 8. 存储舍入与实际写回

最终存储权重 \(W_{\rm store}\) 定义实际更新

\[
D_{\rm store}=W_{\rm store}^T-P,\qquad
E_s=L^T(D_{\rm store}-D).
\]

于是

\[
\|D_{\rm store}\|_M\le\|Z\|_F+\|E_s\|_F,\qquad
\|Q^{1/2}(HD_{\rm store}-R)\|_F
\le\|AZ-Y\|_F+\|A\|_2\|E_s\|_F.
\]

名义上恰好到边界的解可能在存储后越界。式 (8)、(9) 的可行性必须对存储后的实际更新重新检查；不能把 nominal multiplier/gap 直接当作 stored 后验界。可以预留有效的舍入余量，或写回后拒绝/恢复，不应不经声明就放大半径。
若接口明确允许 \(\rho+\mathrm{atol}+\mathrm{rtol}\rho\)，这是容差内准入，不是严格的 \(\rho\) 可行性。容差内但越过 \(\rho\) 的点可能出现负的原半径 primal-minus-dual；该数只是诊断，不能当作式 (8) 的非负 gap。

若最终一次按最近舍入存储 \(P+D\)、无溢出，单位舍入为 \(u\)、最小次正规间隔为 \(\eta_{\min}\)，保守界为

\[
\|E_s\|_F\le\|L^T\|_2
\left[u(\|P\|_F+\|L^{-T}\|_2\rho)
+\tfrac{\eta_{\min}}2\sqrt{dV}\right].
\]

上游求和、分解与运算误差须另外包含。实际字节读回的差值通常更紧，但普通浮点差值不是区间认证。存储误差还可能产生公共 logit 分量：其 softmax 影响为零，却仍占完整参数半径，应分别报告。

零半径时，名义 \(D=0\) 不代表把 F64 prior 转成 F32 后仍是零更新。实际零更新需要保留原字节不写回，或明确报告存储半径未通过。native dtype 矩阵乘法误差又是不同问题，F64 重放不能冒充 native F32/F16 重放。

## 9. 独立验证与范围

[independent_theory_checks.py](independent_theory_checks.py) 只依赖 Python 3 标准库和 NumPy，不导入根实现、不下载模型或数据、不重放上一轮实验。固定种子为 202612309712，检查范围在运行前固定：

- SVD 与独立正规方程、受限 KKT、二维边界目标枚举、范数和残差路径。
- 质量权重及总量、秩亏、零半径和零信息。
- 固定矩阵的目标噪声界，以及另有特征扰动时的真实残差、梯度误差、后验 gap 与参数距离。
- 正确度量下的一般坐标变换，以及欧氏 ridge/半径在缩放下不变性的反例。
- 精确锚点导致的病态放大、未观测方向的不确定性、有限/总体覆盖条件、存储半径越界。

实际结果保存在 [independent_theory_checks_results.json](independent_theory_checks_results.json)。这些数值检查仅检验所列条件与构造，不是形式化证明、真实任务收益或总体能力证据。普通浮点不等式核验允许明确数值容差，不宣称 interval rounding 已验证。

## 10. 本次实际数值结果与最小反例

Python 3.12.16、NumPy 2.3.5 下，独立数学检查 **79/79 通过**。脚本不导入生产 solver，使用小型稠密 KKT 正规方程作独立 oracle，并以 32,768 个二维球面点核对一个受限最优值；SVD 公式只是被核对对象之一。运行记录含脚本 SHA-256、固定种子、全部检查与误差。实测约 0.073 秒仅是这组小矩阵资格时间。

### 精确锚点与病态噪声

取 \(A=\operatorname{diag}(1,2^{-20})\)，真实目标为零，观测目标仅第二行为 \(2^{-10}\)。伪逆精确拟合观测目标，但参数范数为 \(2^{-10}/2^{-20}=1024\)，未见特征 \((0,1)\) 的输出也为 1024。

取 \(\lambda=2^{-20}\)，更新范数约为 0.00097656157；取半径 \(1/8\)，受限更新范数为 0.125，观测锚点残差约为 0.00097644329。该反例只证明精确拟合可放大微小目标噪声，以及稳定化确实付出残差代价；不证明任一正则选择适合真实任务。

### 参数缩放改变欧氏目标

单输出可视为一个归一化的中心化 logit 对比方向，从而嵌入 softmax 商空间。取 \(H=(1,1)\)、目标 1、\(\lambda=1\)，欧氏 ridge 的预测为 \(2/3\)。坐标改为 \(T=\operatorname{diag}(2,1)\) 而仍用欧氏 ridge，预测变成 \(5/6\)；使用正确 \(M'=T^TT\) 后恢复 \(2/3\)。

另用 \(T=\operatorname{diag}(10,1)\)、半径 0.5、零 ridge，错误坐标球所得物理更新范数约为 0.99014851，正确度量的物理范数为 0.5。一般三维非正交变换的正确度量预测差仅约 \(3.68\times10^{-16}\)。

### 带观测与特征误差的后验界

三组均含实际特征扰动、与特征相关的右端误差及不精确求解。有限半径例还保留非零互补松弛；最末组原 Hessian 下界 \(m=0\)，依靠正乘子取得后验界。

| ridge / 半径 | 实际二次目标 gap | 式 (8) 上界 | 实际参数距离 | 式 (9) 上界 |
|---|---:|---:|---:|---:|
| 0.08 / 无 | 0.00239585 | 0.16005556 | 0.03392178 | 0.43797101 |
| 0.08 / 0.25 | 0.02976501 | 0.03596863 | 0.00728445 | 0.06711614 |
| 0 / 0.3 | 0.01850127 | 0.02188464 | 0.01394539 | 0.11725506 |

宽上界必须如实保留，不能只报告紧的案例；它们只相对同一真实有限二次问题的最优解。

### 存储与公共 logit 曲率反例

名义更新 \((1/3,-1/3)\) 的半径为 0.4714045207910317。F32 存储后范数为 0.4714045348399812，超过约 \(1.4049\times10^{-8}\)。把该 F64 向量作为零半径 prior 再转 F32，同样产生非零更新。

对 \(A=(1)\)、\(\lambda=0.2\)、目标零、公共分量 \(Z=(0.001,0.001)\)，中心化数据项为零，真实 gap 为 \(2\times10^{-7}\)。错误地增加数据曲率得到上界 \(3.3333\times10^{-8}\)，低于真实 gap；仅用 ridge 曲率的正确上界为 \(2\times10^{-7}\)。因此存储后保留公共分量时，不能沿用中心化子空间的增强曲率。

## 11. 根实现的定向独立审查

[独立审查脚本](independent_implementation_review.py) 每次只读取一次根 solver 源码字节，在独立模块中编译该不可变快照；不修改根文件，不保存整份重复源码。[审查记录](implementation_review_results.json) 保留初版失败输入、源码摘要与输出，以及修复后的定向控制。

初版 SHA-256 为 2d48617ef5d0af351addd056b2214133e79356c47ed0cf0832d832cf59cea0a4。严格重复列 \(H=((1,1),(2,2),(3,3))\)、目标 \(((1,-1),(0,0),(0,0))\)、零 prior、零 ridge、无半径时，将 SVD 舍入产生的约 \(1.46\times10^{-16}\) 当作可逆方向。更新范数约 \(5.2661\times10^{15}\)，解析最小范数仅为 \(1/14\)；实际残差 3.31662，高于解析最小残差 1.36277。

已执行复核的修复版 SHA-256 为 4d52273cbbc975c4dd79fa6fa5ad41407e5b87140fe9dd29035a606369b64011。未解析的零 ridge、无半径分支明确拒绝；有限半径进入正阻尼路径；正 damping 保留全部奇异方向。**16/16 定向控制通过**，覆盖原反例、合法正 ridge/有界解、确切零 computed singular、宽度变化与质量权重、一般坐标度量、存储零半径/严格越界和容差语义。它不是完整根测试套件重跑，也不自动认证后续不同源码版本。

真实宽度变化、非均匀质量权重和非对角 metric 的根实现与独立 KKT oracle 相差约 \(1.71\times10^{-16}\)，已知坐标变换后的对应误差约 \(3.49\times10^{-16}\)。另一个控制在声明容差内接受了比原半径大约 \(1.37\times10^{-11}\) 的 F32 更新，原半径 primal-minus-dual 为约 \(-1.26\times10^{-14}\)：这是记录清楚的容差现象，不能称作严格可行性证明。

交付前根实现仅修订 docstring，源码摘要变为 c56efc8fd32870f5a113a4f6b58fe8e30385832d46b7b236ef8c2e4c7f120dcd。静态读取两个版本、去除模块/类/函数 docstring 后的完整 AST 相同；其规范化摘要为 da757553dd198374fb276eb9d00b37bd9ec23dab4b47317e1f4369411913d4cd。没有对该文档修订版重复运行 16 项，也没有将一次运行记成两次独立验证。
