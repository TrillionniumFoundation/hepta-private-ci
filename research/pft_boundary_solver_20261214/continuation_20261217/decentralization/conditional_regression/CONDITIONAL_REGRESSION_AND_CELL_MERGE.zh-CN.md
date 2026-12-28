# 条件协方差求解、可识别子空间与 Cell 合并

## 当前来源

[当前 NDU 规范](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/1c9bba2f4add855f5f47bde99d340bad3b7ab731/docs/learning/NDU_FBSDE_SPEC.md)明确采用中心化条件回归 `Z Sigma=B`，Z是效用的噪声敏感度，并非参数梯度。来源完整SHA256为199c18d5cbee45434128b0511e4f5a1de103a85e39d1ada44849f920621d9c17。以下证明其可识别范围与可合并统计量；不修改原full-rank pilot，原pilot仍拒绝奇异协方差。

## 一、唯一预测与非唯一系数

固定条件信息集F，令m属于R^d、u属于R^q，条件二阶矩有限。写m_c=m-E[m|F]、u_c=u-E[u|F]，Sigma=E[m_c m_c^T|F]，B=E[u_c m_c^T|F]。

最小化L(Z)=E[||u_c-Zm_c||²|F]，展开Z相关部分得到tr(Z Sigma Z^T)-2tr(Z B^T)，故正规方程为Z Sigma=B。

若v属于ker(Sigma)，则E[(v^T m_c)²|F]=0，故v^T m_c=0条件几乎处处，继而Bv=0。因此真条件矩满足相容性B ker(Sigma)=0。以Sigma^+记Moore-Penrose逆，全部最优系数恰为

`Z=B Sigma^+ + K(I-Sigma Sigma^+)`，K为任意q×d矩阵。

证明：B Sigma^+ Sigma=B，第二项乘Sigma为0，故所列矩阵均为解；任一解与B Sigma^+之差右乘Sigma为0，恰是所列形式。全部解的预测Zm_c相同。

Sigma正定时Z唯一。奇异时B Sigma^+为唯一最小Frobenius范数解，但只是规范化选择，不能识别历史系数的零空间分量。正规方程消去交叉项，还给出精确超额损失

`L(Z0)-L(Z*)=||(Z0-Z*) Sigma^(1/2)||_F²`。

该损失无法识别零空间方向。加入tau>0的ridge后，唯一系数为B(Sigma+tau I)^(-1)，应以稳定线性求解实现；正则化一般改变最优预测，不会恢复未观察到的信息。

## 二、Cell合并必须保留均值

同一条件域、同一坐标和数值约定的有限样本中，每个Cell返回未中心化和

`n_i, s_mi=sum m, s_ui=sum u, S_mmi=sum m m^T, S_umi=sum u m^T`。

先合并N、s_m、s_u、S_mm、S_um，再中心化：

`Sigma_hat=S_mm/N-(s_m/N)(s_m/N)^T`，

`B_hat=S_um/N-(s_u/N)(s_m/N)^T`。

精确算术下这等于拼接全部样本再一次中心化。这里统一使用1/N约定；不能混用无偏协方差分母。局部空分片只贡献零计数/零和，全局N必须正。

令w_i=n_i/N，则等价表达为

`Sigma_hat=sum_i w_i[Sigma_i+(mu_mi-mu_m)(mu_mi-mu_m)^T]`，

`B_hat=sum_i w_i[B_i+(mu_ui-mu_u)(mu_mi-mu_m)^T]`。

直接平均局部中心化协方差会遗漏组间项。线性Z回归因此有一次可加统计量协议；一般softmax CE没有这种固定Gram/RHS充分性，不能推广。

## 三、可精确复算的反例

- m取1、3，u=3m+2。中心化Sigma=1、B=3给出Z=3；不中心化给出19/5。
- Cell1为(m,u)=(-1,-1),(1,1)；Cell2为(9,-1),(11,1)。两组局部Sigma=B=1、局部Z=1；全局均值为(5,0)，Sigma=26、B=1、Z=1/26。遗漏的组间方差为25。
- m=(s,2s)，s等概率取±1，u=3s。Sigma=[[1,2],[2,4]]、B=[3,6]。全部解为(3/5,6/5)+a(-2,1)，预测恒为3s；观察数据无法识别a。

附带精确有理数检查还复核Sigma=[[2,1],[1,2]],B=[5,1]得到Z=[3,-1]，以及Sigma=2dt时不能直接除以dt。这些是代数检查，不是新的模型训练或有效训练样本。

## 四、对参数反演与HIA的含义

单个input/output通常没有提供条件增量分布，既未确定Sigma，也未确定B。即使Z唯一，它只识别固定表示及条件域下的噪声投影。转为参数梯度仍需可微模型、伴随或适用的似然比估计；从低维field恢复全部权重仍需额外可观测性与约束。

跨Cell必须绑定相同conditioning定义；将不同状态、时间或策略直接混合后得到的是混合分布回归。连续状态下分箱、基函数或条件回归器都是额外估计设计。有限数据误差、漂移和贡献真实性须另审。原始大数相减有消减误差，可用稳定的pairwise/Welford合并；FP64仍需误差与条件数检查。

HIA可承载有界计数、维度/版本检查、确定统计量合并及明确数值profile的求解接口。它不自动证明u/m为真实条件样本，也不把原pilot未准入的伪逆路线变成生产能力。本文只证明限定边界系数子问题；完整FBSDE解、未知全模型权重及开放网络同质量收益不由这组代数推出。
