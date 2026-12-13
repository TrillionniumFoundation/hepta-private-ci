# 固定必要系统的最小 L2 修改范数：一次稀疏凸 QP 提案与精确证书

状态：完整执行前方法，尚未运行。只有一个固定数值轨迹、一个终点乘子方向和一次完整精确检查；没有新训练、模型参数写入、RN 重算、DP 或新世界。原目标、原 Q147 范数球、H49/B49、M134/0cc floor、必要动作集合及目标条件 WAIT7 切削均不变。

## 1. 已知实际缺口与本次能回答的问题

前一只读诊断已固定保存：执行结果 SHA `122274ebf819d1a5d175fa65419d415e6a8f4fa7816c5dea481c7de4252d2115`，完整 owner 成本 `88dc89c7e7a6cfe310a72c7a4d2ec581a95ae05e21f0b63f5f9a54f3c97f3cd0`。同一个 B epsilon0 数值点有：

| 缺口 | 已有精确诊断，数值为近似显示 |
|---|---|
| 权重球 | delta 平方范数 / R0² = 4.0162171267 |
| 动作选择 | 4882 个 selector 中，2378 个位于预声明的显著分数区间 |
| 乘积包络 | 1169 个真实 product 中 658 个非零残差，最大约 0.096051 |
| 数值行与盒 | 2501 个精确负 slack，最差约 -9.365e-10；144 个盒越界，最大约 4.441e-15 |

这些结果只说明该保存点同时存在多种缺口，不能证明任何单项松弛是可行性的唯一原因，也不能证明另一个原球内点不存在。

本方法将 **原 L2 范数** 放入凸优化目标，保留原有分数 selector、McCormick 和必要 score 松弛。它检验：即使保留这些动作/乘积松弛，是否已可用严格下界排除原球目标。若获得严格证书，其效力覆盖整个已声明必要系统，而不只某个固定 INNER witness。若没有严格证书，仍须报告未定；有限数值轨迹不证明数学目标可行或不可行。

这一臂使用不同的数值算法和目标，且取原 B 零 elastic 的必要系统。它不是两个求解器之间的成本匹配训练对照，也不把终点差异归因于唯一一个实现因素。数学证书本身的有效性不依赖这种数值比较。

## 2. 固定凸问题及原球关系

原完整有理必要系统写为

\[
G\delta+Bw\ge d,\qquad \ell\le w\le u.
\]

delta 为相对原 cce6 fit11 的 147 维 Q 参数差，w 为 8487 个有限辅助坐标。原 U、C、L、Ucut 是保存并逐项验证的 exact Fraction Bellman 值，不能用 F64 DP 存值替代。原行共 24891，原变量共 8634；没有丢弃多动作析取所产生的分数变量。

提案问题为

\[
\min_{\delta,w}\;f(\delta,w)=\tfrac12\|\delta\|_2^2+I_{[\ell,u]}(w)
\quad\text{s.t.}\quad G\delta+Bw\ge d.
\]

所有原 L1 辅助行保留。因 t_j>=delta_j、t_j>=-delta_j 且 t_j<=Rhat，原 delta 坐标盒是冗余的；本次数值 proximal 对 delta 不另加盒或球投影，对 w 仍投影到原向外舍入的数值辅助盒。因此没有用一次球投影伪装已经满足全部约束。

这个固定有理多面体是闭且有界的：w 有有限盒，delta 由 t 限制。若它非空，二次目标能取得最小值 P*。于是对该必要松弛，存在原球内点等价于 P*<=R0²/2。这是严格凸范数测试的数学对象，不代表原神经策略的充分可行域。

若实际原球内模型满足原 floor，它必能嵌入该必要系统，因此任何证实 P*>R0²/2 的下界都能排除该原球目标。R0 始终来自原 cce6；当前0cc不是新中心，初始数值点也不是模型父节点。

## 3. 数值矩阵与精确证书分开

B 已保存的 CSR 使用 -s_i*[G B]、-s_i*d 和最后一列 -epsilon。本次逐行重新构建全部原 exact recipe，核对 recipe、精确 RHS、缩放指数、非零数、每个数值系数字及索引、RHS 字和唯一 elastic 列。12780 个消元常量仍须为精确恒等式；2730 个 singleton score 系统另与 A 的 exact RHS/H 行及矩阵 SHA 绑定。

之后仅删除最后的 elastic 列并取负号，得到数值 A、b。其维度为24891×8634，共723758个非零系数。原 numeric bound pairs 仍逐项证明向外覆盖精确辅助盒。每一原系数和 R0 的精确权威仍为原输入与既有 source49 模型；优化阶段的 A、b 是 F64 近似提案。

全部实际使用矩阵字、预条件字、轨迹点和归一化乘子都保存。原行乘子的唯一映射是

\[
\lambda_i^{\mathrm{orig}}=\operatorname{Fraction}(\widehat\lambda_i)\,2^{-e_i},
\]

其中 e_i 是原行的固定 normalization power。所有乘子必须有限非负；不存在额外的符号猜测、挑选 active rows、末尾试多个方向或忽略原 box 的步骤。最终证书不使用数值 CSR 来计算原 G、B、d。

## 4. 一条对角预条件 PDHG 轨迹

这里采用已知 primal-dual proximal 算法的固定实例。基础算法与对角预条件研究见 Chambolle–Pock 的[作者预印本](https://www.cmap.polytechnique.fr/preprint/repository/685.pdf)及 Pock–Chambolle 的 [ICCV 2011 原论文](https://ieeexplore.ieee.org/abstract/document/6126441)，DOI `10.1109/ICCV.2011.6126441`。本项目的新问题结构与精确验收由上述原 Hepta 输入决定；不把这个通用数值算法当作新的 Weight-Space Programming 成果。

令 x=(delta,w)，数值约束 Ax>=b；拉格朗日式为 f(x)+lambdaᵀ(b-Ax)，lambda>=0。每步固定执行

\[
\begin{aligned}
\lambda^+&=\max\{0,\lambda+\Sigma(b-A\bar x)\},\\
t&=x+\mathcal T A^\top\lambda^+,\\
\delta^+_j&=t_j/(1+\tau_j),\\
w^+&=\operatorname{clip}(t_w,\widehat\ell,\widehat u),\\
\bar x^+&=2x^+-x.
\end{aligned}
\]

符号来自约束为“>=”：dual 上升方向是 b-Ax，primal proximal 的方向是正 Aᵀlambda。二次目标只覆盖147维 delta；不对辅助变量加未声明的正则项。

初值固定为原 B 的保存 primal 去掉 epsilon，逐字保留，dual 初值全为正零。它只是数学优化的 warm start，不是新的 checkpoint、参数修改或安全采纳。全域有限性检查在每一个完整更新后进行。非有限值导致本次计算失败并保留前缀，不能换初值或改数值方法。

固定最多8192次更新，数值 phase 上限检查为20 CPU秒或30墙钟秒，在两个完整更新之间检查；还受完整60CPU/90wall上限约束。到达phase限额时只保留最后一个完整有限迭代，随后对它做预先声明的唯一精确检查。这不是更换方向或继续一次失败运行。若整个执行预算或证据链失败，则该执行整体失败。

只在迭代0、256、1024、4096、8192及未重合的终点记录描述性快照；不按 objective、残差或证书好坏挑快照。只有终点lambda进入精确反证。每次更新恰有2次稀疏矩阵向量乘法，快照另有1次；每一步 quadratic prox、box投影和dual非负投影都计数。

本方法有真实的数学优化更新与隐式二次目标导数工作，不能称“全程零梯度”。它有0神经反向传播、0神经优化器训练、0新模型/隐层前向、0RN、0DP和0checkpoint序列化。

## 5. 无浮点求和依赖的步长上界

这段步长证明针对**实际保存的数值矩阵 A 的精确实数解释**，不能偷换成舍入前的原 G/B。

对每个有限F64系数a，取最小2幂b_a>=|a|。零映为0。用2^-1074作共同单位，以整数累加这些b_a，分别得到每行和每列的上界。再取不小于该和、且至少为1的2幂D_r,i和D_c,j。零行/列也得到D=1，绝不出现零分母。

规范化原系数字的幅度已逐字检查<=1，总非零数小于2^20，因此所有D的指数在0到20之间。固定rho=15/16，令

\[
\sigma_i=\rho/D_{r,i},\qquad \tau_j=\rho/D_{c,j}.
\]

这些步长均为严格正、有限且可精确表示的dyadic；代码还把实际保存F64步长解码回Fraction，逐项核对这个公式。normal/subnormal的ceil2只用原字指数与尾数，不调用浮点log或做不受控舍入的累计。

设r_i=Σ_j|A_ij|、c_j=Σ_i|A_ij|。因为D_r,i>=r_i、D_c,j>=c_j，对任意z逐行Cauchy有

\[
\begin{aligned}
\sum_i\left(\sum_j\frac{A_{ij}z_j}{\sqrt{D_{r,i}D_{c,j}}}\right)^2
&\le\sum_i\frac{r_i}{D_{r,i}}\sum_j\frac{|A_{ij}|z_j^2}{D_{c,j}}\\
&\le\sum_j\frac{c_j}{D_{c,j}}z_j^2\le\|z\|^2.
\end{aligned}
\]

所以 ||Sigma^(1/2) A T^(1/2)||<=15/16<1。这给出理想精确算术下的合适预条件范围；还需存在鞍点等通常前件才能引用收敛结论。本方法不预设原松弛可行，不证明实际F64轨迹收敛，更不声称8192次足以到最优。最终精确证书对一个未收敛但有限非负的lambda同样有效。

## 6. 唯一终点的严格 exact certificate

对映回原行的lambda>=0，重建

\[
g=G^\top\lambda,\;h=B^\top\lambda,\;
\beta=d^\top\lambda,\;
S=\sum_j\max(h_j\ell_j,h_ju_j),\;
T=\beta-S.
\]

原行与有限盒必然推出gᵀdelta>=T，原球则有gᵀdelta<=R0||g||。因此唯一严格排除门为

\[
T>0\quad\text{且}\quad T^2>R_0^2\|g\|^2.
\]

所有量均为原Fraction，不使用数值stationarity、容差或solver success。g=0且T>0直接是Farkas矛盾；T<=0或相等均不能排除。

同一方向的凸QP弱对偶界为D(lambda)=T-||g||²/2。若T>0且g非零，沿正比例缩放alpha=T/||g||²得到D(alpha lambda)=T²/(2||g||²)。这只是同一已固定方向的闭式恒等式，不是第二条数值搜索。它与现有Cauchy门完全等价。原始方向、原尺度lambda、g/h、support和闭式系数全部保留。

同时在**终点这个数学变量向量**检查全部原exact rows、8634盒、147维范数、4882 selector、1169真实product及2130残差分解。它们只用于解释数值点。只有当原有理行和盒均精确满足时，才可把其目标当作此松弛的primal upper bound并报告合法dual gap；否则objective-minus-dual不称gap。

## 7. 解释边界

- 严格证书成功：排除本固定原R0球、H/B和floor目标，即便保留了分数selector与McCormick外包。该证书不是逐个witness分支的INNER失败。
- 证书不严格：保持未定。即使终点数值范数低于R0，也不能推出真正模型可达，更不能从近似可行点消去2500类小残差。
- 终点仍分数或product残差非零：说明这个点尚不能实现目标策略；并不证明这些松弛单独是全域失败的原因。
- 若终点恰为原有理松弛的精确球内可行点：仅能证明该必要松弛可行，仍不能证明RN winner或原神经策略可行。

所有BigM/源49误差域均按原R0固定。即使代数系统得到较大范数下界，也不能自动外推真实模型在更大球中的必要距离。先前W5单位域延伸不自动移植至这个含R0 BigM的系统。原16是已见开发图；fresh128不参与本次方法/输入选择。

## 8. 有界执行与可复核成本

固定原矩阵24891×8634、723758非零，最多16384次optimizer稀疏乘法，加最多6次快照乘法。预条件只做一次723758字的整数上包络累计。精确输入绑定和终点原行累计各完整一遍；没有按成功信号追加迭代、第二求解器、证书方向或branch。

总预算60CPU/90wall。child软59CPU/硬60CPU、88秒alarm，合作式保留门wholeCPU<58、phasewall<87；数值phase启动前须wholeCPU<30、phasewall<50，留出唯一终点精确检查余量。预算估计依据原B15.54CPU及后续完整只读诊断12.19CPU，另加最多20CPU的稀疏提案阶段；这些是执行前上限规划，不是性能保证。

owner采用已经通过独立peer的固定source-audited单child可移植范围，不依赖本地缺失的procfs children接口，不枚举或signal启动前子进程；只对实际Popen返回的进程组kill+wait。所有成本、异常、未reap、证据/receipt失败完整保留；任一未满足门都不能PASS，也不能因此重跑。

手检边界设计（未执行）：delta>=2,R0=1的原行、s=1/2、归一化lambda=4，映回lambda=2，应严格排除；delta>=1,R0=1、lambda=1是相等边界不能排除。辅助w[0,1]且w>=2给g=0,T>0。全零lambda必须未定，NaN/Inf或负lambda拒绝。ceil2应对±0、1、3/4、最小subnormal与3倍最小subnormal分别给0、1、1、1单位与4单位。所有例子只用于说明合同，没有启动额外求解器或执行科学控制。
