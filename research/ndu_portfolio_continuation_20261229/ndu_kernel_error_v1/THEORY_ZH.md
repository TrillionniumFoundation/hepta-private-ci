# 联合分布误差到全局 NDU 与完整策略损失

状态：独立推导候选，等待第二位审阅者复核。本文处理当前有限 count-law NDU 的模型误差，和原生核的数值舍入界分别记录；没有新增模型、native、拟合或质量测量。

## 1. 对象与假设

固定有限时域、状态和每个状态的非空合法动作集。真实与拟合模型使用同一状态坐标、动作集、后继标签及偏好参数。动作后继分布是完整联合分布。所有相关真实和拟合最优、固定策略继续值均在已验证不变域 \([-M,0]\) 内。这些条件不能由文件摘要、训练损失或单一模态分数推出。

设 \(\Delta>0,\rho>\lambda\ge0,\beta\ge0,\beta M\le1,M>0\)。定义
\[
H(u)=(1+\Delta\rho)u+\Delta\lambda\log\cosh u,\quad g=H^{-1},
\]
\[
m_p(y)=\sum_i p_i y_i,\quad v_p(y)=\sum_i p_i(y_i-m_p(y))^2,
\]
\[
\Phi_p(y)=m_p(y)-\beta\Delta(\sqrt{1+v_p(y)/\Delta}-1),\quad
T_{p,r}(y)=g(\Phi_p(y)+\Delta r).
\]
费用作为负 rate \(r\) 输入；\(\Delta\) 只乘一次。本研究针对这个有限递推，不从中推断连续时间 BSDE 的收敛率。递归偏好背景见 Duffie–Epstein (1992)；以下特定常数及传播界为本文推导。

## 2. 继续值的单调性与收缩

**命题1。** 固定 \(p\) 时，\(\Phi_p\) 在 \([-M,0]^K\) 上逐坐标非减，且对上确界范数是1-Lipschitz。\(g\) 严格递增，Lipschitz常数可取
\[
C=[1+\Delta(\rho-\lambda)]^{-1}<1.
\]

**证明。** 包括 \(p_i=0\) 在内，直接微分得
\[
\partial_{y_i}\Phi_p(y)=p_i\left(1-\frac{\beta(y_i-m_p(y))}
 {\sqrt{1+v_p(y)/\Delta}}\right)\ge0.
\]
不等式使用 \(y_i-m_p(y)\le M,\beta M\le1\) 和分母至少1。所有偏导之和为1。沿域内两向量之间的线段积分即得单调性和1-Lipschitz性。又
\(H'(u)=1+\Delta\rho+\Delta\lambda\tanh u\ge1+\Delta(\rho-\lambda)>1\)；
\(H\) 连续严格递增并覆盖实数轴，逆函数导数给出 \(C\)。证毕。

\(M\) 在此是值域长度。若改成 \([-M,M]\)，长度是 \(2M\)，不能原样沿用 \(\beta M\le1\) 这个充分条件。

## 3. 联合分布的显式误差常数

采用 \(d_{\rm TV}(p,q)=\frac12\sum_i|p_i-q_i|\)，令 \(L_P=M+\beta M^2/2\)。

**命题2。** 对任意固定 \(y\in[-M,0]^K\)，
\[
|\Phi_p(y)-\Phi_q(y)|\le L_P d_{\rm TV}(p,q).
\]
这个常数在所有有限支持分布的一致界中不能减小。

**证明。** 令 \(p_t=(1-t)p+tq,d=q-p,m_t=m_{p_t}(y),v_t=v_{p_t}(y)\)。
因 \(\sum_i d_i=0\)，
\[
v_t'=\sum_i d_i(y_i-m_t)^2,\qquad
(\Phi_{p_t}(y))'=\sum_i d_i f_t(y_i),
\]
\[
f_t(x)=x-\frac{\beta(x-m_t)^2}{2\sqrt{1+v_t/\Delta}}.
\]
在 \([-M,0]\) 上，\(f_t'(x)=1-\beta(x-m_t)/\sqrt{1+v_t/\Delta}\ge0\)。
因此振幅不超过
\[
f_t(0)-f_t(-M)
=M+\frac{\beta M(M+2m_t)}{2\sqrt{1+v_t/\Delta}}
\le M+\frac{\beta M^2}{2}.
\]
对质量为零的有号向量 \(d\)，将正负部分分别归一化得
\(|\sum_i d_i f_i|\le\frac12\sum_i|d_i|(\max f-\min f)\)。
沿 \(t\in[0,1]\) 积分即得所需界。

为证常数紧性，令 \(p\) 全部质量在值0，令 \(q_\varepsilon\) 在值 \(-M\) 上放 \(\varepsilon\)，其余在0。
总变差为 \(\varepsilon\)，均值为 \(-M\varepsilon\)，方差为 \(M^2\varepsilon(1-\varepsilon)\)。
用 \(\sqrt{1+x}-1=x/(\sqrt{1+x}+1)\)，得到
\[
\lim_{\varepsilon\downarrow0}
\frac{|\Phi_{q_\varepsilon}(y)-\Phi_p(y)|}{\varepsilon}
=M+\frac{\beta M^2}{2}.
\]
证毕。零概率后继仍是合法标签，不能因某一批未观测到就从真实支持中删去。

**推论。** 若 \(\|y-\widehat y\|_\infty\le e\)，
\(d_{\rm TV}(p,\widehat p)\le\eta\)，\(|r-\widehat r|\le\varepsilon_r\)，则
\[
|T_{p,r}(y)-T_{\widehat p,\widehat r}(\widehat y)|
\le C(e+L_P\eta+\Delta\varepsilon_r).
\]
先固定分布比较继续值，再固定继续值比较分布，最后比较rate并使用 \(g\) 的界。

## 4. 最优值与实际完整反馈策略

假设时刻 \(t\) 的全部合法状态动作联合分布误差至多 \(\eta_t\)，rate误差至多 \(\varepsilon_{r,t}\)，终端误差至多 \(\varepsilon_T\)。令
\[
E_H=\varepsilon_T,\qquad E_t=C(E_{t+1}+L_P\eta_t+\Delta\varepsilon_{r,t}).
\]

**定理3。** \(\|V_t^*-\widehat V_t^*\|_\infty\le E_t\)；
任意同一可行确定性Markov反馈策略 \(\pi\) 也满足
\(\|J_t^\pi-\widehat J_t^\pi\|_\infty\le E_t\)。

**证明。** 从终端后向归纳。固定动作使用上一节推论；固定策略选择该动作即可。
最优值再使用 \(|\max_a x_a-\max_a z_a|\le\max_a|x_a-z_a|\)。证毕。
两模型必须有相同合法动作；真实owner准入仍是上层责任。

固定参数下，
\[
E_0=C^H\varepsilon_T+\sum_{t=0}^{H-1}C^{t+1}
 (L_P\eta_t+\Delta\varepsilon_{r,t}).
\]
若原生核给出的拟合模型**完整已选策略**满足
\(\widehat V_0^*-\widehat J_0^{\widehat\pi}\le\gamma\)，则
\[
0\le V_0^*-J_0^{\widehat\pi}\le\min\{M,\gamma+2E_0\}.
\]
加减 \(\widehat V_0^*,\widehat J_0^{\widehat\pi}\) 即得。逐动作greedy误差不能替代完整策略的 \(\gamma\)。
若模型误差事件对全部条目同时成立，\(\widehat\pi\) 可以依赖这批拟合数据。

若双方有相同固定setup步骤 \(g(J-c_0-c_{\rm plan})\) 和完全相同收费，生成值差再乘以至多 \(C\)。
不同求解器有不同实际setup费时，须单独比较费用，不能套这个同费结论。
规划work、host时间和全局训练成本不会自动包含在该生成策略界中。

## 5. 固定独立采样的有限支持半径

采样前声明一个含 \(J\ge1\) 个时刻—状态—动作条目的有限表。
条目 \(j\) 有已知完整有限支持 \(K_j\)，固定 \(n_j\ge1\) 个同一条件分布的独立同分布样本。
条目之间不要求相互独立；每条目内部须满足这里的固定计数和独立抽样条件。

对固定后继集合 \(A\)，命中指示是Bernoulli变量。
Hoeffding (1963, Theorem1, (2.3))分别用于上下尾，得
\(\Pr(|\widehat p_j(A)-p_j(A)|>u)\le2e^{-2n_j u^2}\)。
有限支持总变差等于所有子集的最大概率差。对至多 \(2^{K_j}\) 子集和 \(J\) 条目取并集界；
任意预先固定 \(0<\alpha<1\)，可取
\[
\eta_j=\min\left\{1,\sqrt{\frac{(K_j+1)\log2+\log(J/\alpha)}{2n_j}}\right\}.
\]
至少以 \(1-\alpha\) 概率，全部 \(d_{\rm TV}(p_j,\widehat p_j)\le\eta_j\) 同时成立。
半径截到1的条目使用确定性 \(d_{\rm TV}\le1\)，不声称截断后的指数概率仍小于 \(\alpha/J\)。
每层取最大半径再用定理3。

这个保守界不覆盖未声明的无限支持、事后选择的状态划分、任意自适应停止计数或未处理的相关轨迹。
需要这些能力时应另证一致界，或按固定独立协议重新采集。缺少真实抽样证据时应标记UNIDENTIFIED，不能填造较小的 \(\eta\)。

## 6. 边际正确不等于联合风险正确

令 \(p\) 在 \((0,0),(1,1)\) 各放一半，\(q\) 在 \((0,1),(1,0)\) 各放一半。
边际完全相同，而联合总变差为1。取 \(y(x_1,x_2)=-M(x_1+x_2)/2\)；
均值都为 \(-M/2\)，方差分别为 \(M^2/4\) 和0。
当 \(\beta>0\) 时，
\[
\Phi_q(y)-\Phi_p(y)=
\beta\Delta(\sqrt{1+M^2/(4\Delta)}-1)>0.
\]
相同rate下，严格递增的 \(g\) 保留排序。
四模态portfolio需识别共同事件、质量和失败的联合关系；各decoder边际分数准确不足以标定联合风险。
只有另行建立并验证乘积分布等结构假设后，才能用对应的分量组合界。

## 7. 实现接线与当前证据范围

已资格随机核处理caller声明的有限count law，原生区间覆盖这个方程的数值误差。
接入学得的law时，应绑定状态动作标签、完整支持、count、固定样本数、数据模型版本、偏好尺度、抽样协议和置信预算。
全局报告分别列 \(\gamma\)、联合分布误差、rate/终端误差和未识别项。

当前推导解决已定义有限模型类中的误差传播。
encoder是否形成充分状态、质量偏好是否代表用户目标、HCSN参数学习是否全局最优、真实失败和物理时间是否满足统计模型，仍须各自证明或数据。
手工完成偏好、digest一致性和零条件方差计划不能改称已学习的全模态效用。

## 原始文献

1. Hoeffding, W. (1963). Probability Inequalities for Sums of Bounded Random Variables. *Journal of the American Statistical Association*, 58(301),13–30. [DOI](https://doi.org/10.1080/01621459.1963.10500830)。[所核原文副本](https://userpages.cs.umbc.edu/lomonaco/f08/643/hwk643/Hoeffding.pdf)，原印第15页Theorem1/(2.3)。
2. Duffie, D., and Epstein, L. G. (1992). Stochastic Differential Utility. *Econometrica*,60(2),353–394. [DOI](https://doi.org/10.2307/2951600)。[作者原文](https://www.darrellduffie.com/uploads/1/4/8/0/148007615/duffieepstein1992.pdf)。用于递归效用背景，不将本文特定常数归于该文。
