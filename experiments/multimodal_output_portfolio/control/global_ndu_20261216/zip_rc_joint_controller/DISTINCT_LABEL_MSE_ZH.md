# 条件独立 label 复本与纯预测误差的 distinct-index 估计

## 1. 可用条件

本补遗是 [MSE 校准合同](CALIBRATED_PARTITION_HEAD_ZH.md) 的一个可选加强。它没有假定当前自然数据已经能提供所需复本，没有运行新实验，也不改变普通 head 训练源。

固定合法可见观察 \(\mathcal O\)、冻结预测头 \(\widehat a_i(\mathcal O)\in[A,B]\)，其中 \(0<A<B<\infty\)。候选 mask 与共同成本权重 \(w=e^{\eta C(\mathcal O)}\) 对 \(\mathcal O\) 可测。令 \(a_i=E[Y_i\mid\mathcal O]\)，\(Y_i=e^{-\eta Q_i}\in[A,B]\)。

额外假设：在**同一个** \(\mathcal O\) 下，确能取得 R≥2 份条件 IID 的完整 label 向量
\[
 {\bf Y}^{(1)},\ldots,{\bf Y}^{(R)}\mid\mathcal O .
\]
每份向量内部仍可包含任意共享 target/环境依赖；不同复本之间须对尚未揭示的完整随机世界重新取样。只对各 i 的两复本建立相应条件独立也足够下面的逐项期望，但“完整向量复本”是更清楚的工程合同。

若同一个隐藏 target 在 \(\mathcal O\) 下仍有不确定性，重复使用它生成多个输出通常不满足此条件。若原目标确已把 target 条件化为固定环境参数且剩余 generator noise 独立，可能满足，须按该原目标验证；不能为了使用公式，改变 target 的采样层级或风险目标。来自不同 \(\mathcal O\) 的两个样本也不能直接配对冒充同条件复本。

## 2. 二阶 distinct-index 恒等式

记 \(d_i^{(r)}=\widehat a_i-Y_i^{(r)}\)。对两个不同索引，
\[
 E[d_i^{(r)}d_i^{(s)}\mid\mathcal O]
 =(\widehat a_i-a_i)^2,\qquad r\ne s.
\]
因此
\[
 \widehat S_U
 =\frac{1}{R(R-1)}\sum_{r\ne s}\sum_i d_i^{(r)}d_i^{(s)}
 =\sum_i\frac{(\sum_r d_i^{(r)})^2-\sum_r(d_i^{(r)})^2}{R(R-1)}
                                                               \tag{1}
\]
满足
\[
 E[\widehat S_U\mid\mathcal O]=
 S(\mathcal O):=\sum_i(\widehat a_i-a_i)^2 .
\]
这是已有 [distinct-index polynomial mechanism](../polynomial_moments/README.md) 在每个固定观察分支的二阶情形，不是仅靠索引不同就保证独立。

对每个 i，令 \(\overline Y_i=R^{-1}\sum_rY_i^{(r)}\)。恒等式还给出
\[
 \widehat S_U
 =\sum_i\left[
 R^{-1}\sum_r(\widehat a_i-Y_i^{(r)})^2
 -\frac{\sum_r(Y_i^{(r)}-\overline Y_i)^2}{R-1}\right].          \tag{2}
\]
即普通 label MSE 减去每个候选的无偏 sample variance。

若标签、观察、费用、风险都固定且只有 head 参数可训练，(2)减去的量与 head 参数无关；两种目标在导数存在处有**完全相同的 head 梯度**：
\[
 \nabla_\theta\widehat S_U
 =2\sum_i(\widehat a_i-\overline Y_i)\nabla_\theta\widehat a_i.
\]
这条机制改善纯误差的估计/校准，不应包装成一个不同的 head 梯度优化算法。联合训练 generator/encoder 或让 label law 随参数变化时，必须重新加入相应 path/score 项，不能套这个冻结 label 梯度结论。

## 3. 有界总体校准仍按完整外层 pool 计数

设 \(\Delta=B-A\)，候选数不超过 \(M_{\max}\)。在任一固定 head 值 h∈[A,B] 下，
\[
 -\Delta^2/4\le(h-Y)(h-Y')\le\Delta^2.
\]
下界来自 \((h-B)(h-A)=-(h-A)(B-h)\ge-\Delta^2/4\)；上界来自两因子的绝对值不超过 \(\Delta\)。因此 pair 平均和候选求和后
\[
 -M_{\max}\Delta^2/4\le\widehat S_U\le M_{\max}\Delta^2.       \tag{3}
\]
若 \(0<w\le w_+\)，则 \(w^t\widehat S_U\) 的幅宽至多
\(\frac54w_+^tM_{\max}\Delta^2\)，t=0,1,2。

对 n 个 fresh IID 外层完整 pool，每个含上述 R 个条件复本，单侧 Hoeffding 给
\[
 E[w^tS]\le U_t^{\rm cross}:=
 \min\!\left(w_+^tM_{\max}\Delta^2,\;
 \max\!\left(0,\;
 \overline{w^t\widehat S_U}
 +\frac54w_+^tM_{\max}\Delta^2
      \sqrt{\frac{\log(1/\delta_t)}{2n}}
 +e_{t,\rm num}\right)\right) .                            \tag{4}
\]
事件概率至少为 \(1-\delta_t\)，仍须实际证明平均数值误差包络 \(e_{t,\rm num}\)。只有最终 confidence upper 利用非负真值截到0；原始负值 \(\widehat S_U\) 应保留，不应先截掉后仍声称原无偏恒等式。

将(4)替代 MSE 补遗中的 \(U_t\)，即可接同一 partition/CE regret 公式。多个 t、成本矩和近似 solver 仍需联合 alpha。若使用 TV shift，\(\rho\) 必须约束完整 \((\mathcal O,{\bf Y}^{(1)},\ldots,{\bf Y}^{(R)})\) 复本 law，而且部署 law 也须满足条件独立身份；cross 项需扩大 \(\frac54w_+^tM_{\max}\Delta^2\rho\)，不能沿用普通非负 MSE 的较小幅宽。成本矩及 solver 项另按各自范围扩大。单份 label law 的 shift 界不自动等于整个复本 tuple 的 shift 界。

R(R−1) 个 pair 彼此共享样本，不能当成 R(R−1) 个独立校准单位。这里 Hoeffding 的 n 是独立外层 pool 数；没有借增加 pair 数伪造样本量或缩短目标数据采集成本。

## 4. 条件独立缺失时会发生什么

若两复本具有同一条件均值但相关，
\[
 E[(\widehat a_i-Y_i)(\widehat a_i-Y_i')\mid\mathcal O]
 =(\widehat a_i-a_i)^2+
   \operatorname{Cov}(Y_i,Y_i'\mid\mathcal O).              \tag{5}
\]
不同 seed、不同文件名或 different-index 本身都不能删除这个 covariance。

一个纯解析例：\(\eta=\log2\)，二值质量0/1使 label 为1或1/2，各以1/2发生；取 head=7/8，则 a=3/4，真实平方误差为1/64。

| 两复本关系 | cross-product 期望 |
|---|---:|
| 条件独立 | 1/64 |
| 复用同一个 label | 5/64 |
| 两个 label 反向配对 | −3/64 |

共享 latent 后独立剩余噪声、且条件均值函数相同时，covariance 等于共享条件均值的方差，非负；这种额外可证结构可以给保守 upper，但仍没有消去共享 latent 的 aleatoric 项。一般耦合的 covariance 可负，不能当纯误差上界。此表只说明估计身份，不是一次策略训练或自然质量结果。

## 5. 自然任务准入边界

要使用这项加强，必须记录：观察 \(\mathcal O\) 究竟包含什么、哪一层 target/环境被条件化、复本如何在该条件下独立、整个池内哪些 label 仍相关、每份复本的真实生成/评分成本。不能把已有 caption–target 数据中反复读取同一图片或同一 deterministic FINISH 输出，描述为新的独立未知 target 观测。

若没有这些复本，继续使用原有 total-label-MSE 上界及 fresh actual-law 候选接受，保留其 aleatoric 松弛。没有必要为追求更小的理论数字改动任务目标、丢弃困难 pool 或把同源相关样本重新命名。
