# 固定线性读出的 Schur 吸收

来源定位：[NeuroCRISPR v2](https://arxiv.org/html/2612.29914v2)，Proposition 3.1 与附录 A.1/A.2。以下使用行特征记法，独立推导带样本权重的线性代数版本，并明确与整个深层系统的区别。

## 1. 模型与目标

保留特征为 \(H_S\in\mathbb R^{n\times s}\)，腾空特征为 \(H_R\in\mathbb R^{n\times r}\)。对应读出为 \(B_S\in\mathbb R^{s\times q}\)、\(B_R\in\mathbb R^{r\times q}\)。原输出是

\[
Y=H_SB_S+H_RB_R+b.
\]

保持上游特征和 bias 不变，将腾空列的读出置零，把补偿 \(U\) 加到保留读出。令 \(\Omega=\operatorname{diag}(\omega_i)\)，其中 \(\omega_i\ge0\)、\(\sum_i\omega_i=1\)。目标为

\[
\min_U L(U),\qquad L(U)=\|\Omega^{1/2}(H_SU-H_RB_R)\|_F^2.
\]

这是复现原输出贡献的线性问题；不需要目标任务标签、反向传播或教师轨迹蒸馏，但一般需要代表保护域的特征响应。

## 2. 投影给出全部最优解

令 \(X=\Omega^{1/2}H_S\)、\(T=\Omega^{1/2}H_RB_R\)、\(P=XX^\dagger\)。正交分解直接给出

\[
\|XU-T\|_F^2=\|XU-PT\|_F^2+\|(I-P)T\|_F^2.
\]

因此最小范数补偿为 \(U_*=X^\dagger T\)，最小残差为 \(\|(I-P)T\|_F^2\)。全部最优解写成

\[
U=X^\dagger T+(I-X^\dagger X)Z.
\]

两项在参数空间正交，所以第一项具有最小 Frobenius 范数。精确吸收的必要且充分条件是 \((I-P)T=0\)。注意它针对 \(H_RB_R\)：特征本身不可重建时，输出投影仍可能相互抵消。

若部分 \(\omega_i=0\)，结论不保护那些行。本轮合成主例全部正权重；真实规划器不能因 learned 概率为零而擅自删掉协议要求保护的形式支持状态。

## 3. Schur 残差公式

定义未中心化的块二阶矩

\[
G_{SS}=H_S^T\Omega H_S,\quad G_{SR}=H_S^T\Omega H_R,\quad G_{RR}=H_R^T\Omega H_R.
\]

满列秩时，正规方程为 \(G_{SS}U=G_{SR}B_R\)，所以

\[
U_*=G_{SS}^{-1}G_{SR}B_R,
\qquad E_*=\operatorname{tr}\bigl[B_R^T(G_{RR}-G_{RS}G_{SS}^{-1}G_{SR})B_R\bigr].
\]

奇异时用 Moore–Penrose 逆替换；证明仍来自上一节投影。Schur 项是投影残差的 Gram 矩阵，在精确算术中半正定。多个通道必须联合计算：输出抵消与保留空间改变使联合代价通常不能由固定的单通道分数相加获得。

实现采用加权设计矩阵的 SVD 计算补偿，用同一保留奇异子空间形成 Gram 广义逆，再与 `numpy.linalg.lstsq` 交叉检查。满秩例另用正规方程及已知正交残差验证。没有通过向奇异系统悄悄加 ridge 来声称原问题已解。

数值阈值会改变有效秩。若被截断的奇异值并非精确零，解的是所选数值子空间问题；不能不报告阈值就宣称任意病态输入的精确最小值。合成例的真实秩为明确的 5 或 3，未覆盖所有病态情形。

## 4. Bias 与 ridge 是不同合同

固定 bias 必须使用未中心化二阶矩。允许修改 bias 时，可用加权均值 \(\mu_S,\mu_R\) 中心化特征，解中心化补偿后设置

\[
\delta b=\mu_RB_R-\mu_SU.
\]

它等价于给保留特征增加常数列，并允许那一列的系数变化。不能在没有 bias 写权限时使用这个更宽松问题替代固定 bias 问题。

加入 \(\lambda\|U\|_F^2\) 后，令 \(K=G_{SS}+\lambda I\)，有

\[
U_\lambda=K^{-1}G_{SR}B_R,
\]

\[
L(U_\lambda)+\lambda\|U_\lambda\|_F^2
=\operatorname{tr}\bigl[B_R^T(G_{RR}-G_{RS}K^{-1}G_{SR})B_R\bigr].
\]

右侧是正则化目标；原始输出残差还要减去惩罚。即便原问题可以零误差吸收，ridge 也可能主动留下残差以降低参数改变量。合成测试分别记录三者。

## 5. 参数半径、动作与深层网络的边界

在当前参数坐标中，读出改变量为 \([U;-B_R]\)，因此

\[
\|\Delta B\|_F^2=\|U\|_F^2+\|B_R\|_F^2.
\]

零功能误差不意味着零参数代价。将新 detector 写入入边还会增加改变量。保持原固定特征、原参数坐标与原半径不变时，Schur 吸收不能推翻已有必要范数下界。新能力来自被重新编程槽位产生的新响应，而非吸收公式本身。

平均平方误差也不直接保证逐状态动作。若某个状态所有合法 action score 的改变量绝对值都不超过 \(\epsilon_i\)，且原赢家相对所有竞争者的间隔严格大于 \(2\epsilon_i\)，该状态 argmax 才得到这个充分保证。原 tie、固定 terminal、合法 mask 和 first-index 规则仍需单独核验。对于正权重，平均误差只能给出粗界 \(\|e_i\|_2\le\sqrt{E/\omega_i}\)；小权重行可能没有实用保护。

最后一个线性读出的固定输入满足上述精确模型。中间层被修改后，后续特征、归一化和共享消费者可能变化；局部 Schur 代价不再自动等于端到端误差。原文的 downstream Jacobian 度量与顺序 refit 正是额外层次。校准集上的精确冗余也不保证新输入仍有同样依赖关系，合成分布改变负控制已展示这一点。

## 6. 保护条件下的可写容量

假设后续原生槽位在保护域和目标域的响应分别为 \(\Phi_C\)、\(\Phi_T\)。若保护读出必须严格不变，允许的系数满足 \(\Phi_CB=0\)。令 \(Z\) 的列张成 \(\ker\Phi_C\)，则目标域可达输出位于 \(\operatorname{col}(\Phi_TZ)\)，维数为

\[
\operatorname{rank}\begin{bmatrix}\Phi_C\\\Phi_T\end{bmatrix}-\operatorname{rank}(\Phi_C).
\]

这是下一步规划器应报告的容量；腾空若干槽位并不保证该数大于零。此处只给出线性代数判据，没有拟合 detector、执行 hinge 优化或操作任何真实 Hepta 参数。原文对应附录 C.4；本轮数值复现范围限于前五节的固定读出核心。
