# 定理C：概率单纯形扩展的无floor条件收敛

状态：新条件定理，SOURCE_ONLY；0模型、native、采样、求根、训练或provider执行。原两路线证明不改，采用其完整前件与证明接点，并明确本定理的有限步目标。

## 1. 固定的引用和差异

原A/B主文：FINITE_PERIODIC_NDU_CONVERGENCE_ZH.md，
Git blob a7b9696b556dcc1248360d6716ad649162961296，
27,045 B / SHA256 360a6072ebcc0fefe0497566ea828776089e1edbb1ce59cfa5e3a26d7e1c313f，385行。

概率约束扩展的原推导：Git blob 6fbbcdc52e249609cb6fd290b651247ef7dc4cca，式(4)及命题3；本次独立审阅已核其核心公式。该稿配置段的固定p/成本正则性修正不影响本定理逐状态固定law的单调性。

保留A/B主文§1的全部条件：周期紧空间、固定theta和固定物理T；同一非空紧致动作集；连续有界系数、空间一致Lipschitz的b/sigma；连续STOP与兼容终端g=G(T)；固定beta>=0、rho>=|lambda|；正的局部常数保持插值；核最大跳长趋零及全动作一致的(C5)矩/余项；光滑测试动作一步sup误差o(Delta)。

只取消路线A的K及2beta K限制、路线B的统一概率floor及(C11)。有限步风险改为概率约束扩展F_tilde；不是声称未经修改的原风险在这些弱前件下全局单调。

每个状态/动作/网格仍有有限非负概率，和1；删除零概率原子后定义加权距离。不要求所有网格正概率有共同下界。名义p、位移和可行动作独立于待求价值数组。内层最优倾斜概率q*可以依价值：它来自同一固定可行概率集合上的变分最小化，此依赖已有单调证明，不能与额外改变名义p(U)混同。

## 2. 新scheme与定理陈述

对固定名义p，令
\[
\widetilde F_\Delta(Y)=
\min_{\substack{q\ge0,\ \sum q=1\\D_{\chi^2}(q\|p)\le\beta^2\Delta}}
\left\{\sum_iq_iY_i+
\beta\Delta\left(1-\sqrt{1-\frac{D_{\chi^2}(q\|p)}{\beta^2\Delta}}\right)\right\}.
\tag{TC1}
\]
beta=0直接定义为E_pY。每个噪声分支先以正插值产生Y_i，再计算(TC1)，不展开插值节点为另一随机law。

继续值为h_Delta^{-1}[Delta r+F_tilde(Y)]，再与G作max并对既定动作取sup。从终端g反向递推。

**定理C。** 在§1所列条件下，该扩展scheme的正插值/时间常值延拓一致收敛到A/B主文(C2)–(C3)唯一连续粘性解。beta任意固定非负，不需要概率floor，也不要求2beta(G0+TR0)<1。若使用近似实现，还必须满足主文(C25)的全步真实残差和e_T+sum epsilon_n趋零。

## 3. 全局单调、稳定与局部精确相等

(TC1)是非负归一概率线性函数加独立于Y惩罚的最小值，所以对所有Y全局单调、常值保持、平移等变，因而为无穷范数1-Lipschitz。外层h逆、sup及STOP max保持单调与非扩张。

因此主文§4的常值反向比较无需K或floor即可给
||U^n||_infty<=G0+(T-t_n)R0。

对任意固定C^{1,2}测试phi，在一步全部分支上，正插值只使用下一时刻、距基点至多max|eta_i|+Ch的节点。取时间空间联合的统一连续模omega_phi，则
\[
\operatorname{osc}(Y)\le
2\omega_\phi(\Delta+\max_i|\eta_i|+Ch)\longrightarrow0
\tag{TC2}
\]
一致于state及全部动作。若在半松弛证明中加入常数m_Delta，其平移不改变此跨度。

原无非负约束对偶的唯一最优概率为
\[
q_i^{\rm orig}
=p_i\left[1-\frac{\beta(Y_i-\mu)}
{\sqrt{1+\operatorname{Var}_p(Y)/\Delta}}\right].
\tag{TC3}
\]
固定beta下，足够小Delta时beta osc(Y)<1，故(TC3)在每一正原子均非负。由两域最优点的等值判据，这一步测试上F_tilde=F**精确相等**。不论p_i多小，都没有除以p_i的估计。beta=0时恒等。

## 4. 一致性、障碍、边界与比较的继承

局部精确相等使主文(C16)–(C17)的均值、方差、隐式逆展开及常值扰动接合全部适用；全动作一致性容许取sup。因此极限风险仍为
-beta[sqrt(1+||sigma^T Dphi||^2)-1]，
不是固定delta时钟的二次driver。

上半松弛极限在严格继续区使用全局单调取得(C19)，STOP接触处由障碍分量完成子解；下半松弛极限无论STOP与否都保留继续不等式(C20)，因此为proper超解。原主文§6的远处测试修改不影响局部所有分支，因为(TC2)的前件是全分支局部性。

主文§7.1的平滑终端屏障在扩展上也具有局部精确相等；无需额外K区间，固定有界屏障即可。g=G(T)的兼容仍不可省略。

比较原理是同一极限PDE的比较，直接复用主文§7.2已经给出的时间jet处理和矩阵结构估计；它不依赖p_min或K。原t=0端点仍按§7.3冻结t=0的核、系数和STOP作证明性短负时间延拓，保持局部矩合同；无需K的margin限制。上下半松弛相等及紧致性按§7.4给出一致收敛和存在唯一性。

## 5. 数值误差和有限目标边界

全步算子仍1-Lipschitz，所以可靠Bellman残差给
||U_tilde^n-U^n||_infty<=e_T+sum_{k>=n} epsilon_k。
内层(TC1)须另有可靠最优值误差eta_F，可来自根区间、凸原始/对偶或其他实际证书。活动扩展不能把原风险按mu/v直接计算的(C28)–(C30)无修改套用。外层h真残差到值误差的(C27)仍可用。

相同的是连续极限方程。有限Delta的一般价值向量上，F_tilde可能严格大于原F；本定理没有证明无floor原非单调scheme也收敛。若要求有限过程与原NDU相同，须额外证明原最优(TC3)在该完整域非负，不能只检查访问轨迹。

小概率本身不是本路线障碍；真实非局部jump、预算/reset/first-passage边界、value-dependent名义law、未一致的矩余项、连续动作误差或训练参数变化仍不由本定理覆盖。这里没有实际执行新scheme、root或数值菜单。
