# 初次门控失败与整段共同干扰下的记忆保持

日期：2026-12-21。本篇补足已有保持模型的两个边界：初次 WRITE 由学习门控判断，可能失败；整段共享干扰使各次错误在边际上相关。推导、有限精确检查与学习实验结果分别记录。

## 1. 完整初始条件

目标是初始线索 Y0。之后 T 次真事件均为 HOLD，每次带有独立无关 payload。payload 独立同分布，均值 μ、方差 σ²，与门控观测、动作及潜变量 Z 独立。空槽读出 0；first 槽在空时允许 WRITE，latest 槽每次 WRITE 覆盖；RESET 同时清空两槽。线索身份与数值偶然相等分开评价。

给定整段共享潜变量 Z=z，初次正确识别 WRITE 并写入两槽的概率为 p(z)，初次预测 HOLD/RESET 都使两槽为空。初次判定与后续各次动作，给定 z 后相互独立；后续误 WRITE 概率 q(z)，误 RESET 概率 r(z)，h(z)=1−q(z)−r(z)。要求 0≤p,q,r≤1、q+r≤1。T 不含初次事件，总事件数 N=T+1。固定已训练 gate、观测机制及共享干扰可以条件化；若 gate 读取 payload、历史或记忆，或给定 Z 后仍有未建模依赖，这个模型不充分。

## 2. 不排除初次失败的精确结果

暂省略 z，s=q+r。cF、cL 为保留原线索身份的概率，e 为空概率。对 T≥0，

\[
c_F(T)=p(1-r)^T,\qquad c_L(T)=p h^T.
\]

两槽的空事件逐路径相同，e(0)=1−p，e(t+1)=r+h e(t)。所以 s>0 时

\[
e(T)=h^T(1-p)+\frac r s(1-h^T).
\]

s=0 时 e(T)=1−p、cF=cL=p。T=0 直接返回原始状态，不使用 0/0，也不强制正确初始化。

**证明。** 原线索只能在第一事件写入。first 正确后仅因 RESET 丢失，每步正确概率乘 1−r；latest 正确后仅由 HOLD 保留，每步乘 h。WRITE 使两槽非空，RESET 使两槽为空，由此得 e 的递推。任一槽的正确、空、错误线索概率为 c、e、1−c−e。空输出的平方误差期望为 σ²+μ²；错误线索与 Y0 独立，差值平方期望为 2σ²。因此

\[
\operatorname{MSE}_k=\sigma^2[2(1-c_k)-e]+\mu^2e,\quad k\in\{F,L\}.
\]

该式也允许 σ²=0；归一化才要求 σ²>0。两槽之差满足

\[
\operatorname{MSE}_L-\operatorname{MSE}_F
=2\sigma^2p[(1-r)^T-h^T]\ge0.
\]

不等式只针对“初始线索 + 后续全 HOLD”目标，不是 mixed WRITE/RESET 的普遍排序。p=1 退化为已有模型；初次写入失败保留在主要评价中。

## 3. 共享干扰应先条件化再积分

未条件化结果是各量对 Z 的期望：

\[
C_F=\mathbb E[p(Z)(1-r(Z))^T],\quad C_L=\mathbb E[p(Z)h(Z)^T],\quad E=\mathbb E[e(T;Z)].
\]

MSE 由同一线性恒等式得到。一般 E[h(Z)^T]≠(E[h(Z)])^T，E[p(Z)h(Z)^T] 也不等于 E[p(Z)]E[h(Z)^T]，不能代入平均 confusion rate 后取幂。

若另行报告初次正确的诊断子群，令 a=E[p(Z)]，a>0 时

\[
dP(z\mid C_0)=\frac{p(z)}a dP(z),\qquad P(C_L(T)\mid C_0)=\frac{\mathbb E[p(Z)h(Z)^T]}a.
\]

a=0 时子群不存在，不能把条件成功率填为 0 或 1。应保留分母；不同政策各自初次成功的子群不同，不可充当共同随机样本上的主要因果比较。

当 p 不依赖 Z 且 T≥1，x^T 在 [0,1] 上凸且 x^T≤x，故

\[
(\mathbb E h)^T\le\mathbb E[h^T]\le\mathbb E h.
\]

例如初次总正确，99% episode 的 q=r=0，1% episode 的 q=1,r=0。边际误写率为 1%，共享环境的 latest 保持率对任何 T≥1 都为 99%；每步独立重抽相同边际误差则是 0.99^T。其最差 episode 风险不同，不能只比较均值。

若 p 与后续风险相关，上述未加权 Jensen 方向不能直接套到 C。取等权两环境：(p,q,r)=(1,0,1) 与 (0,0,0)。初次正确者全来自必定清空的环境；T≥1 时 C_F=C_L=0，而把平均 p=1/2,r=1/2 代入得到严格正数。初始成功条件化改变了环境构成。

## 4. 条件独立但非平稳的扩展

允许各步 q_t,r_t 不同，h_t=1−q_t−r_t，则

\[
c_F=p\prod_{t=1}^T(1-r_t),\qquad c_L=p\prod_{t=1}^T h_t,
\]

\[
e(T)=(1-p)\prod_{t=1}^T h_t+\sum_{k=1}^T r_k\prod_{t=k+1}^T h_t.
\]

空乘积为 1，T=0 时第二项为空和，MSE 分解不变。若动作依赖记忆状态，应建模真实联合状态转移；边际错误率相乘仍不成立。

## 5. 与学习门控的连接及核验范围

本轮 learned_q24 与 fixed_centroid 在全部 episode 上比较，初次写入不强制正确；hold_suffix_iid/shared 分别保留，N512 对应 T511。推导说明为何保留两个条件、原线索身份与初始成功分母。mixed/noise_shift 的目标会随真实 WRITE/RESET 改变，不套用本篇固定 Y0 结果。

`shared_exact.py` 实现公式，`check_shared.py` 用独立逐事件 payload 枚举及 C/E/W 转移矩阵核验。固定有理概率、±1 payload 及平移到 {1,3} 的非零均值检查不产生学习数据、训练或 HIA 调用。不能从 p 单独推出初次成本：误 HOLD/RESET 状态相同但成本不同；成本取完整动作轨迹。

经验 confusion rate 只是数据描述，不自动给出真实 p(z),q(z),r(z)，也不能证明条件独立。有限检查不替代任意 T 的代数证明。成功、失败和原源码身份分开留存。
