# 全实对数 chart 的平稳 QVI 嵌入与事件统计边界

日期：2026-12-19。纯解析补充，无新科学执行。不将一族平稳问题解释为同一时变随机过程的全局最优策略。

## 1. 每个正 (s,lambda) 都有一种共同参数嵌入

固定 rho>0、sigma>0、r>0、K>0，选择 a=rho，使 a/rho=1；固定 H=c。记 q_r=exp(-rho*r)。对任意 lambda>0，选择

\[
\mu(\lambda)=\frac{\sigma^2\lambda}{2}-\frac{\rho}{\lambda}.
\]

于是 lambda 是特征方程 (sigma²/2)lambda²-mu lambda-rho=0 的正根。原平稳 reset-QVI 的边界参数

\[
\chi=1+\lambda[(1-q_r)(H-c+\mu/\rho)+\rho K/a]
\]

化为

\[
\chi=q_r+\frac{(1-q_r)\sigma^2\lambda^2}{2\rho}
+\frac{\rho K}{a}\lambda>q_r.
\]

因此每个 lambda>0 都处于正 reset-gap regime。存在唯一 y>0 满足 y+q_r exp(-y)=chi。令 b=c-y/lambda，再取当前状态 x=b+s，任意 s>0 都在主动区。

该 QVI 的 surplus 通道为

\[
C(s,\lambda)=\frac{s\lambda+\exp(-s\lambda)-1}{\lambda},
\]

定义的 SmoothRisk 为 P=(1+s lambda)exp(-s lambda)。因此任意有限实数 (u,v)=(log s,log lambda) 对应一个正 gap 平稳 reset-QVI 实例；这给出 chart 全域实数可实现性的一种具体构造。

限制：实例的漂移 mu、边界 b、当前状态 x 随坐标变化。它们不是同一固定漂移随机过程的不同读数。把神经网络每步产生的坐标当作时变策略，仍需另证状态一致性和动态最优性。极端参数也可能在有限浮点实现中被明确拒绝。

## 2. 固定 SmoothRisk 还保持一种真实命中变换

P(z)=(1+z)exp(-z) 对 z>0 严格递减，所以固定 eta=logit P 等价于固定 z=s lambda。

当前嵌入下，指定 discount rho 的首次命中变换

\[
H_\rho=\exp(-\lambda s)=\exp(-z)
\]

也被保持。这提供了明确物理解释，但不保持全部首次通过分布、其他 discount 的变换或重复 reset 计数。

## 3. 同一 SmoothRisk 的重复事件计数可以严格不同

正 gap 分支的折现事件计数是

\[
N_\rho=\frac{\exp(-z)}{D(\lambda)},\qquad
D(\lambda)=1-q_r\exp[-y(\lambda)].
\]

固定 z，只改变 lambda。边界根微分给出

\[
y'(\lambda)=
\frac{(1-q_r)\sigma^2\lambda/\rho+\rho K/a}
{1-q_r e^{-y}}>0.
\]

因此 D'=q_r exp(-y)y'>0，且

\[
\frac{dN_\rho}{d\lambda}
=-\frac{e^{-z}q_r e^{-y}y'}{D^2}<0.
\]

这构成严格反例：相同 SmoothRisk 和相同 H_rho 可以具有不同的重复事件计数。

沿风险保持编辑 xi_new=xi+delta，q=log z 固定，v_new=v-delta，因此 lambda_new=lambda exp(-delta)。delta>0 时 Call 增大，而 N_rho 也严格增大。不能把“risk 通道保持”解释成“spike activity 或 reset 动力学全部保持”。

该族有

\[
e^{-z}<N_\rho<e^{-z}/(1-q_r).
\]

两端分别是 lambda 趋于无穷与零的极限。refractory 防止瞬时 Zeno，并不使不同 lambda 的事件统计相同。

## 4. 结论可使用的范围

该归一化 chart 的全实对数域可嵌入固定 H=c、固定 rho/sigma/r/K 的一族平稳 QVI，仅漂移和状态随坐标变化。配对编辑保持 SmoothRisk，以及该构造下指定 rho 的首次命中变换。

它不保持全部事件风险、首次通过分布、renewal rate 或重复 reset 计数，也不证明时变多层因果实现。此前多层零空间定理中的“risk”同样只指网络明确选择的通道，不指所有可能的事件统计。

