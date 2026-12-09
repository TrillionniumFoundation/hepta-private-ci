# 可扩展接口：把预注册数值拒绝作为吸收失败输出

此附录只定义一个后续独立 profile。当前 prefix reader 和 ROOT 首版 driver 仍在异常处 abort、保留全部 prefix，并把 total bounded kernel 明示为假设。这里没有修改旧 v4/v5 源、没有将任何已失败样本补成成功，也没有执行这个失败 profile。

## 完整随机核的定义

固定初态、参数、偏好及创新法则。令实现一步时已注册的数值拒绝集合为 R，例如明确对应首次通过概率或条件传输数值域的特定 guard。定义一个新状态 perpendicular，表示不可交付的失败结果。若一步正常完成，则沿原核继续；若且仅若触发 R 中明确列出的拒绝，就转移到该状态。以后保持吸收，不尝试其它种子，不改用祖先模型，不生成虚假媒体。

IO、源/模型身份不匹配、资源执行失败、证据损坏、未知异常和未注册程序错误不属于 R。它们仍终止实验，使资格不完整；不能用一个 catch-all 把这些错误当成数学上的同一种输出。

于是新的终端 law 是

\[
P^{total}(dy)=P(Y\in dy,\text{成功})+p_{fail}\,\delta_{\perp}(dy).
\]

成功部分是未归一化的 subprobability measure。把它除以 1-p_fail 会得到条件成功 law，是另一个目标。所有分母和风险计数必须保留失败质量。

## 正 payoff 与固定时域

对当前拟议固定三层 qualification，可定义成功输出 G(Y,T)=1+k(Y,T)，失败输出 G(perpendicular,T)=1，目标 Q(perpendicular)=0。终端逆值均在 [1/2,1]，失败精确为 1。

偏好时钟始终只有预注册的三层 i=1/16、beta=1。失败后的生成状态是吸收态，余下固定偏好层仍按同一递推解释；它们是定义的时间偏好，不记作实际执行了 core 或交付。这样一个在时刻 t 已失败的 continuation 是 F_{(3-t)/16}(1)，在同一剩余时域的所有允许成功 continuation 中最差。它不能通过增加层数获取额外收入；也不是一般带随机 STOP 的偏好时钟规则。若希望失败后立即停止全部 running utility，应登记另一个 state-dependent profile，并重新给出范围及置信界。

费用保留实际已尝试操作和已发生收费。吸收后的不存在操作不能计为执行；计划 core 上界、逻辑树节点数、实际 core 尝试数及成功数应分别记录。

## 完整 joint 风险中的失败质量

将原 PSD joint kernel 扩展为

\[
k'(y,y')=k(y,y'),\quad k'(\perp,y)=0,\quad k'(\perp,\perp)=1.
\]

这是把失败映射到与原 RKHS 正交的单位坐标，故保持 PSD。若原核可辨识成功字母表，扩展核也可辨识包含失败的完整字母表。其 MMD 风险有一个独立的 p_fail² 项，所以 R(Ptotal,Q)>=p_fail²，失败质量不会被成功样本中的好媒体从统计分母删除。

显式的失败率 cap 可以进一步加入控制约束。不能把失败率和终端质量只在成功子集上分别报告后宣称总目标已优化。

## 对 prefix 资格接口的影响

未来版本须为失败叶单列 `status=registered_numeric_failure`、原 guard 身份、原错误和 prefix receipt，使用精确 inverse interval [1,1]。它不应拥有成功媒体的四个 hash，也不应进入 `delivered` 计数。早期失败的后续逻辑节点为吸收，不需要真实模型调用；创新表可以保留固定地址但应明示未消费。reader 必须显式支持这种状态，不能用当前只收完整交付叶的接口硬填。

在新完整核确实为定义完整的有界随机映射、创新独立、状态克隆正确的前提下，现有 nested bias、conditional Hoeffding 和 bounded-differences 证明仍适用。加入数值拒绝吸收语义消除了该注册拒绝集造成的未定义输出，但不证明未注册错误从此不可能发生。

## 不能随之宣称梯度已正确

本补充首先闭合固定参数的 forward law 和 value 资格。数值拒绝区域可能依赖连续参数；改变参数会改变失败概率及接受区边界。原理想 kernel 的 score/transport 梯度并不自动包含这一新 law 的边界或失败质量导数。训练若采用该新目标，必须另行推导完整失败扩展 law 的梯度或使用其他可验证更新方法，不能在 successful draw 上继续用原梯度就称之为无偏。
