# 概率单调扩展的有限更新界与完整名义law一阶项

状态：SOURCE_ONLY；以下是对已审有限优化公式的新增条件推导，没有候选、求根、native或模型执行。名义p_i>0、sum p_i=1固定，beta>0、Delta>0固定；零质量原子预先删除。beta=0按线性期望另列。

## 1. 扩展一般C1而非C2

取p=(1/4,3/4)、beta=Delta=1、Y=(M,0)、M>=0。原最优第一权重
q_1=(1/4)[1-(3M/4)/sqrt(1+3M^2/16)]
在M_*=sqrt(8/3)恰为0。

M<=M_*时扩展等于原公式
F_tilde(M,0)=M/4-sqrt(1+3M^2/16)+1；
M>=M_*时最优概率为(0,1)，故
F_tilde(M,0)=1-sqrt(2/3)。

两侧值和一阶导数拼合，但二阶左极限为
-(3/16)/(3/2)^(3/2)=-1/(4sqrt(6))，
右二阶为0。因此不能把唯一标量根或唯一最优概率当作全局C2证明。后续S23可以使用下一节直接给出的二次下界，无需把该函数伪装成C2。

## 2. 惩罚的强凸性与全域二次下界

在H0={w:E_p w=0}上令
\[
\mathcal W=\{w\in H_0:w_i\le1,\ \|w\|_p\le\beta\sqrt\Delta\},
\]
\[
P(w)=\beta\Delta\left[1-\sqrt{1-\|w\|_p^2/(\beta^2\Delta)}\right],
\quad
C(w)=P(w)+I_{\mathcal W}(w).
\tag{D1}
\]
I为凸指标函数，域外为正无穷。球内任意方向u满足
\[
D^2P(w)[u,u]
=
\frac{\|u\|_p^2}{\beta\sqrt{1-\|w\|_p^2/(\beta^2\Delta)}}
+
\frac{\langle w,u\rangle_p^2}
{\beta^3\Delta[1-\|w\|_p^2/(\beta^2\Delta)]^{3/2}}
\ge\frac{\|u\|_p^2}{\beta}.
\tag{D2}
\]
沿线积分并对球面取连续极限，得到P在闭球上1/beta强凸；加上凸域约束保留此强凸性。这里的范数是加权p范数，不是把坐标因子p_i省掉的欧氏范数。

令X=Y-E_pY，w_0为C(w)-<X,w>_p的唯一最小点。强凸性与最优性给任意w：
\[
C(w)\ge C(w_0)+\langle X,w-w_0\rangle_p
+\frac{\|w-w_0\|_p^2}{2\beta}.
\tag{D3}
\]
这也可直接由强凸插值式及最小性、令插值比例趋0得到，不要求w_0在w_i<1的内部。

对d任意，记d_c=d-E_pd。取共轭上确界并用
sup_h{<d_c,h>_p-||h||_p^2/(2beta)}=beta||d_c||_p^2/2，
得到
\[
C^*(X+d_c)\le C^*(X)+\langle w_0,d_c\rangle_p
+\frac{\beta}{2}\|d_c\|_p^2.
\tag{D4}
\]
由于F_tilde(Y)=E_pY-C^*(X)、q_{0,i}=p_i(1-w_{0,i})，最终为
\[
\boxed{\quad
\widetilde F_\Delta(Y+d)-\widetilde F_\Delta(Y)
\ge \sum_i q_{0,i}d_i-\frac{\beta}{2}\operatorname{Var}_p(d).
\quad}
\tag{D5}
\]
该不等式全域有效，不需要整段保持同一活跃集合，也不需要Delta的全空间单调阈值。它针对新的概率约束扩展；若原风险在所比较点不相等，不转成原风险的改善证书。

强单调性还给
||w^*(X_1)-w^*(X_0)||_p<=beta||X_1-X_0||_p。
用两端最优点夹逼差商即可推出F_tilde的连续一阶梯度为q*，故(D5)没有使用未证的C2性。beta=0时q=p、(D5)退化成精确的线性等式。

## 3. 固定joint payoff的配置更新

若名义p和情景收益向量R_i固定，
Y_i(a)=a^T R_i-c(a)，则实际更新d_a给
\[
\widetilde F(Y(a+d_a))-\widetilde F(Y(a))
\ge
(E_{q^*(a)}R)^\top d_a
-[c(a+d_a)-c(a)]
-\frac{\beta}{2}d_a^\top\operatorname{Cov}_p(R)d_a.
\tag{D6}
\]
证明直接令(D5)的d_i=R_i^T d_a-Delta_c。共同成本差不改变名义方差，因而产生完整joint covariance。边缘收益方差不足以替代该矩阵。

若c可微且有可靠的
c(a+d_a)-c(a)<=grad c(a)^T d_a+L_c||d_a||^2/2，
则(D6)变为可计算的二次更新证书，曲率矩阵为beta Cov_p(R)+L_c I。若梯度只有坐标误差界e，线性项还须减sum_j e_j |d_{a,j}|；二进制写入后必须使用真实d_a。

这是固定law、固定joint payoff的配置子问题。若a改变名义law、R_i、编码器、费用之外的生成状态或可行集，须加入所有对应项。外层h逆的导数/曲率和递归continuation也不被(D6)吸收。

### 3.1 内层近似概率的可计算误差项

若实际可行w_hat（对应q_hat）在基点Y的内层目标次优差有可靠上界epsilon>=0，则(D3)给
||w_hat-w^*||_p^2<=2 beta epsilon。
因此对任意真实d，
\[
\widetilde F(Y+d)-\widetilde F(Y)
\ge q_{\rm hat}^{\top}d
-\sqrt{2\beta\varepsilon\,\operatorname{Var}_p(d)}
-\frac{\beta}{2}\operatorname{Var}_p(d).
\tag{D6a}
\]
这区分内层优化残差与外部critic误差。epsilon必须有真实最优值区间、原始/对偶证书或其他可靠来源；打印一个“收敛”标志不产生此界。没有epsilon证书时不填0。

## 4. 名义law改变时的一阶项

原文已警示不能只取q·Y'；这里给出对应明确表达式。设p_i(t)>0在同一有限支持上C1、sum p_i(t)=1，Y_i(t)为C1，beta和Delta固定。有限Y的最优球约束严格不活动。记
\[
\kappa=\beta\sqrt{1-D_{\chi^2}(q^*\|p)/(\beta^2\Delta)}
=1/H_1(t_*)>0.
\tag{D7}
\]
为避免混淆，参数曲线的时钟与阈值根t_*是不同变量。

约束q>=0及sum q=1独立于p；球约束在最优点邻域有严格margin。唯一最优点及固定支持给局部包络导数
\[
\frac{d}{dt}\widetilde F_\Delta(Y(t);p(t))
=
\sum_i q_i^*Y_i'
+\frac1{2\kappa}
\sum_i\left[1-\left(\frac{q_i^*}{p_i}\right)^2\right]p_i'.
\tag{D8}
\]
推导用D_chi2=sum q_i^2/p_i-2sum q_i+sum p_i，因此固定q时p导数为sum[1-(q_i/p_i)^2]p_i'，惩罚对D导数为1/(2kappa)。sum p_i'=0时常数1项可去掉。不能把1/(2kappa)误写成beta/2。

在原解可行的区域，q_i/p_i=1-kappa(Y_i-mu)，kappa=beta/sqrt(1+v/Delta)。代入(D8)准确还原原风险的mean/variance score项，这是一个代数一致性核对。

(D8)仅是一阶公式。支持切换、p_i=0、beta/Delta变化，或需要完整二阶训练界时，必须另给前件和项；不能把它当作全路径二阶证书。

## 5. 新增结论的边界

(D5)是固定名义law下对新扩展的全局有限差分下界，(D8)是固定支持的一阶law导数。无floor条件收敛另见独立 THEOREM_C_MONOTONE_EXTENSION_CONVERGENCE_ZH.md；这些结论均没有填补真实全模态语义质量、joint law识别、参数可行域、reset/first-passage或部署数值误差。

q*是给定名义生成law的风险倾斜/continuation反传权重，不自动是已部署的decoder采样law。若直接用q*采样，必须重述生成过程及费用合同。若要求保持原NDU，必须证明原q*在相关完整域始终非负，或明确记录不同目标的比较。
