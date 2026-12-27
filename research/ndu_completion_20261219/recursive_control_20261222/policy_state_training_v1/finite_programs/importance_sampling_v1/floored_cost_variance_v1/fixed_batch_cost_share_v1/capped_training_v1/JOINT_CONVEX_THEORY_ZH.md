# 全局 NDU 训练：保守采样与受限步长的联合凸化

## 1. 当前问题

TRAINING_OBJECTIVE_ALIGNMENT_ZH.md 已给出固定批量 n 的成本—二阶矩准则 C[S+(n−1)M]。
实际训练还需要当前统计量的有效界，以及参数更新的步长上限。
先求该准则的最优分布、再截断步长，可能严格次优。
这里把“采样分布＋受限步长”共同化为凸优化，并给出精确全局反例。

这里的 q 是训练计算采样分布。
部署时完整生成程序的组合 w、各时刻的生成动作 a，
仍由原 NDU 风险与共同历史问题确定。
不能仅因三个对象都可用概率表示就混用。
本文件创建时完成推导，相应继任实现和真实训练收益另行记录。

## 2. 完整梯度与固定批量

冻结训练历史 F、当前参数 theta、目标 f 及完整梯度 g。
可以取 f=−J，J 为风险约束正确的全局 NDU 价值。
要求 f 在此次全部可达更新上 L-smooth，L>0。
设有限分解
\[
 g=\sum_i p_i\mathbb E[H_i\mid F],\quad p_i>0,\quad\sum_i p_i=1.
\]
H_i 必须包含完整目标导数。
例如稳定最优基内的模型训练，需要包括原概率风险导数与对应乘子项。
移动支持、硬事件边界或最优基切换不自动满足此可微分解。

q 在本批随机样本产生前确定，I~q，Y=p_I H_I/q_I。
定义
\[
 A_i=p_i^2\mathbb E[\|H_i\|^2\mid F],\quad
 c_i=\mathbb E[K_i\mid F]>0,\quad M=\|g\|^2,\quad
 S(q)=\sum_i A_i/q_i.
\]
则 E[Y|F]=g，E[||Y||²|F]=S(q)。
H_i 与耗费 K_i 可以相关；下文使用两个条件期望的比值，
不是实现收益/实现耗时之比的期望。

取 n 个条件 iid 样本，批内冻结 theta、q、p 与 law。
对于平均量 barY，
\[
 \mathbb E\|\bar Y\|^2=\frac{S(q)+(n-1)M}{n}.
 \tag{1}
\]
此式使用固定 n，不能用随机停止的样本数直接替换。

## 3. 当前状态的保守系数

假设当前有有效界
\[
 0\le A_i\le\bar A_i,\quad 0<c_i\le\bar c_i,\quad
 0\le m_-\le M\le m_+.
 \tag{2}
\]
每批额外开销的条件期望若不超过 k_0，可吸收为
\[
 \tilde c_i=\bar c_i+k_0/n,\quad
 \bar C(q)=\sum_i\tilde c_iq_i,\quad
 D=(n-1)m_+,\quad \bar B(q)=\sum_i\bar A_i/q_i+D.
\]
于是 E[K_batch|F]<=n barC(q)。
求解器、估计、回滚开销仅在被 k_0 实际覆盖时才能归入。
并行设备 wall time 不必等于 nC，需要使用实际成本模型。

对 theta^+=theta−eta barY，平滑性给出
\[
 \mathbb E[f(\theta)-f(\theta^+)\mid F]
 \ge\eta m_--\frac{L\eta^2}{2n}\bar B(q)=:\Delta(q,\eta).
 \tag{3}
\]
当 Delta>=0 且实际批量预期成本为正时，
\[
 \frac{\mathbb E[f(\theta)-f(\theta^+)\mid F]}
 {\mathbb E[K_{\rm batch}\mid F]}
 \ge\frac{\eta m_--L\eta^2\bar B(q)/(2n)}
 {n\bar C(q)}.
 \tag{4}
\]
非负前件必要：负分子下界不能借上界分母取得同向比值下界。

无步长约束时，固定 q 的最优步长与下界为
\[
 \eta^*(q)=\frac{n m_-}{L\bar B(q)},\qquad
 {\cal E}(q)\ge\frac{m_-^2}{2L\bar C(q)\bar B(q)}.
 \tag{5}
\]
原 D>=0 求解器可直接使用(barA,tilde c,l,D)，
前提是该更新处于有效平滑区域。
m_-=0 时这套信息只能保证零步长的零下降界。

barC barB 对 A、D、c 逐坐标单调，上端系数给整个矩形盒的最坏上界。
真实联合可达的 A、M、成本可能另有关联；不声称盒角必由同一模型达到。

## 4. 联合变换与凹性

给定抽样前固定的上限0<=eta<=eta_max，令
\[
 t_i=\tilde c_iq_i/\bar C(q),\quad
 d_i=1/\tilde c_i,\quad H=d^\top t=1/\bar C(q),\quad
 z=\eta H,\quad B_i=\bar A_i\tilde c_i.
\]
逆变换为 q_i=d_it_i/H、eta=z/H。
原概率域 q>=l>0、sum q=1、sum l<1 的像为
\[
 P=\{t:\mathbf1^\top t=1,\ t_i\ge l_i\tilde c_iH\}.
\]
沿用成本份额证明，P内H>0且各t_i>0。
联合可行域是紧凸多面体
\[
 {\cal P}_\eta=\{(t,z):t\in P,\ 0\le z\le\eta_{\max}H\}.
 \tag{6}
\]
式(4)右端恰好等于
\[
 \boxed{\Psi(t,z)=\frac{m_-}{n}z-
 \frac{L}{2n^2}\left(\sum_i B_i\frac{z^2}{t_i}
 +D\frac{z^2}{H}\right).}
 \tag{7}
\]

对x>0，z²/x的Hessian对任意增量(u,v)的二次型为
\(2(zu-xv)^2/x^3\ge0\)，所以z²/x联合凸。
把x分别取t_i和线性正函数H，再乘非负B_i、D，保持凸性。
负值加线性项得到联合凹的Psi。
因此最大化(7) subject to(6)是凸优化问题。
零A_i、D=0、eta_max=0都包括在内；不无条件声称严格凹或唯一解。

令F(t)=sum_i B_i/t_i+D/H。
m_->0、F(t)>0且上限不激活时，
\[
 z^*(t)=\frac{nm_-}{LF(t)},\qquad
 \max_z\Psi(t,z)=\frac{m_-^2}{2LF(t)},\quad
 F(t)=\bar C(q)\bar B(q).
 \tag{8}
\]
无上限版本因此精确退化到此前的成本份额最小化。

## 5. 2N个显式顶点与实际误差界

令R=1−sum l，q^j=l+Re_j，C_j=tilde c^Tq^j，
v_i^j=tilde c_iq_i^j/C_j，H_j=1/C_j。
P=conv{v^1,...,v^N}。
联合域(6)是下列2N点的凸包：
\[
 (v^j,0),\quad(v^j,\eta_{\max}H_j),\qquad j=1,\ldots,N.
 \tag{9}
\]
证明：若t=sum lambda_jv^j，则H=sum lambda_jH_j。
eta_max>0时，取rho=z/(eta_maxH)∈[0,1]，
给上下顶点分别权重rho lambda_j、(1−rho)lambda_j，即重构(t,z)。
eta_max=0时上下顶点重合。反向包含由凸性成立。

对实际可行x=(t,z)，只需枚举2N点计算
\[
 G(x)=\max_v\nabla\Psi(x)^\top(v-x)\ge0.
\]
由凹性，
\[
 \Psi(x)\le\Psi^*\le\Psi(x)+G(x).
 \tag{10}
\]
z=0给出可行值0。
最大已完成可行值与最小已完成上界提供实际全局误差，
不能用渐近次数代替达标判断。

梯度为
\[
 \partial_{t_i}\Psi=\frac{Lz^2}{2n^2}
 \left(\frac{B_i}{t_i^2}+\frac{Dd_i}{H^2}\right),\quad
 \partial_z\Psi=\frac{m_-}{n}-\frac{Lz}{n^2}F(t).
 \tag{11}
\]
有理输入和有理可行点的全部量可精确有理计算。
有界凹线搜索保留当前点及标准步长作候选，
可保证实际可行下界非负且不下降。
这里尚未声称该继任算法已经执行。

## 6. 步长上限激活的精确全局反例

真实有限模型取
\[
 p_1=p_2=1/2,\quad H_1=2,\quad
 P(H_2=-4)=2/5,\quad P(H_2=6)=3/5.
\]
于是E H_1=E H_2=2，g=2，M=4，A=(1,7)。
取c=(1,4)，l=(1/10,1/10)，n=2，L=1，k_0=0，
使用精确界m_-=m_+=4。
可取全局目标f(theta)=theta²/2+2theta，在theta=0抽样；
此时平滑下降式是精确等式。

无上限问题C(S+4)的最优q=(1/2,1/2)，值50，最优eta=2/5。
改为eta_max=108/659后，联合全局最优是
\[
 q^*=(3/4,1/4),\ C^*=7/4,\ S^*=88/3,\ \eta^*=\eta_{\max},
\]
\[
 t^*=(3/7,4/7),\ H^*=4/7,\ z^*=432/4613,\quad
 \Psi^*=53568/434281.
 \tag{12}
\]
无需数值求解即可验证全局性。
在该点，g_z=2926/4613>0，并且
\[
 g_{t_1}+\eta_{\max}g_zd_1
 =g_{t_2}+\eta_{\max}g_zd_2=53568/434281.
\]
所有上顶点的梯度线性值相同，每个下顶点因g_z>0而严格更小。
Psi对(t,z)一阶齐次，因此gradPsi(x*)·x*=Psi(x*)，
从而G(x*)=0；(10)给出全局最优性。

继续使用旧q=(1/2,1/2)、只截断eta，下降/预期成本为226368/2171405，
比(12)严格少41472/2171405。
这说明受限步长需要与采样分布共同优化。

## 7. 均值平方代替二阶矩会使目标上升

同一模型若误用p_i²||E H_i||²，A会被错误写成(1,1)。
q=(1/2,1/2)、n=2时，错误估计E||barY||²=4，选eta=1。
真实E||barY||²=10，真实期望下降是4−5=−1，
即目标期望增加1。
使用真实二阶矩时eta=2/5，期望下降为4/5。
两次抽样只有9种联合结果，后续可逐项精确枚举。

## 8. 覆盖性、版本与可达区域

数据产生的界必须覆盖自适应选择的当前theta/law。
逐点置信区间不能直接作为跨参数选择或跨时间有效的界。
若已有有效逐次覆盖概率1−delta_t，
有限T次的联合覆盖至少1−sum delta_t。
这是同时成立的条件期望界，不保证每条随机轨迹都下降；
实现轨迹还需要鞅偏差控制。

批间可用历史更新q。批内q在当前随机样本前确定。
更新encoder、风险模型、生成器或目标后，
旧A/c/M界须重验或经已证明漂移界运输；hash不替代覆盖性。

若平滑性只在半径r的球内成立，且||H_i||<=G_i确定成立，
则q_i>=l_i给出||Y||<=max_i p_iG_i/l_i=:Y_max。
任一批平均同样满足该界，eta_max<=r/Y_max可保证可达性。
Y_max=0时梯度为零，采用零步长。
只有二阶矩而没有确定范数界时，不能保证每个随机更新留在该球内。

应记录目标/风险导数版本、A二阶矩口径、成本开销、n、L、
m_-/m_+、概率下界、eta_max依据、实际q/eta、
联合值上下界和完整预算前缀。
推理端仍执行原w/a的NDU风险与共同状态控制；
本采样优化不替代真实decoder、联合law或模型质量验收。

## 9. 本仓依据

- TRAINING_OBJECTIVE_ALIGNMENT_ZH.md：24eb85663d680058eb8383c9b6e6e0c555f5f456。
- fixed_batch_cost_share_v1/CONVEX_THEORY_ZH.md：80d71054f6bab087360228e08f6dc0aadfe16918。
- OPTIMAL_PORTFOLIO_MODEL_RISK_GRADIENT_ZH.md：
  blob357616b6546cc68477fde438b81058e71bf6f064，提供完整模型/风险导数的前件。

本稿创建时完成数学推导；联合受限求解器与9路径实际枚举尚未执行。
