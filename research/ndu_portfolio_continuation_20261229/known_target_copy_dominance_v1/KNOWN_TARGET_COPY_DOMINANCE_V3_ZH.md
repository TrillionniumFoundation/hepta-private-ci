# 已知目标复制、有限动作扩充与规划成本 V3

SOURCE_ONLY。本稿为冻结的共享 capture 像素任务推导动作遗漏及后继设计条件，不修改原实验。

## 1. 复制的合法性来自任务定义

当前 image 目标为已可见的第3帧重建，video 为同 capture 未来第4至7帧。若接口允许无损传递已知图像，copy 是非预见的合法动作，图像 MSE 为0。未来图像预测、文本条件生图或有损压缩不自动具备这个性质。

原十计划 catalog 只有 learned image 的0/1份与 video 的0至4份，copy 是外部基线。四请求均选 image1_video4，却在完整净效用上输给 copy+video；这与原有限catalog数值最优性并不矛盾，因为比较集合不同。

## 2. 支路替换的支配条件

固定步长 \(\delta>0\)，考虑
\[
\mathcal T(Y;r)=h^{-1}\{\mathbb EY-\beta\delta(\sqrt{1+\operatorname{Var}(Y)/\delta}-1)+\delta r\},\quad
h(u)=(1+\rho\delta)u+\lambda\delta\log\cosh u .
\]
设 \(M>0,\ \beta\ge0,\ \rho>\lambda\ge0\)，所有可达 continuation 与备份根满足 \(Y,u\in[-M,0]\)、\(\beta M\le1\)，并已按实际费用位置逐层核实闭域。聚合器对 continuation payoff 单调，逆函数导数至少 \(d=(1+\rho\delta)^{-1}>0\)。

这里 N 是从终端原 payoff 到所比较 generation value 经过的全部 \(h^{-1}\) 层数，不是单独的服务槽数。将这些层从 generation 根向终端原 payoff 编号 \(k=0,\ldots,N-1\)；\(\kappa_k\) 是该层聚合器自变量中的费用改善，若费用以 \(\delta r\) 进入则已含 \(\delta\)，不能把费用率差直接当它。当前冻结实现的图从 layer0 到 terminal layer8，最后一槽将终端随机 law 与该槽费用合在一次备份中，再向前经过七次备份；因此当前 generation 的 \(N=8\)，费用改善对应 \(k=0,\ldots,7\)。独立参考 fixed_value 同样先备份 terminals 与 rates[-1]，再遍历其余七槽；不能因终端 law 随机再额外计一次反演。setup 的一次外层反演另计，当前每个完整值共九层。本稿不把新的数值下界套到原四例。

**命题。** 两策略具有同一随机源耦合、观察信息、递归时域和偏好；替换不改变其他支路状态与未来可行动作。若终端收益逐路径至少增加 \(\epsilon\ge0\)，第k步费用在聚合器自变量中至少减少 \(\kappa_k\ge0\)，则 generation value 至少提高
\[
d^N\epsilon+\sum_{k=0}^{N-1}d^{k+1}\kappa_k .
\]

**证明。** 记风险调整项为 F(Y)。常数平移不变方差，故 \(F(Y+c)=F(Y)+c\)，仅在两侧仍在允许域时使用。若下一步值差至少 e，单调性给 \(F(Y')-F(Y)\ge e\)；加费用改善后，逆函数导数界给当前差至少 \(d(e+\kappa_k)\)。从终端反向归纳即得。任一严格正项给出严格改善。证毕。

单调性的有界方向导数为
\[
D F(Y)[Z]=\mathbb E[(1-\beta(Y-\mathbb EY)/\sqrt{1+\operatorname{Var}(Y)/\delta})Z].
\]
对 \(Z\ge0\)，由 \(Y-\mathbb EY\le M\) 与 \(\beta M\le1\) 知系数非负；沿有界插值路径积分得到比较结论。

因此，copy 若不影响 video、顺序、信息、评分或资源可行性，且损失和费用均不增，就满足支配条件。共享 backbone、主动观测或计算对其他支路产生有用状态时，这个条件可能失效，必须另证。

## 3. 原结果中的费用关系

原四个 NDU 轨迹的八槽费用相同，单位为原固定整数 tick：
[14975520,5331680,3662720,3616640,3662720,3616640,3662720,3916640]。
copy+video 的费用为
[11050880,3748000,3662720,3616640,3662720,3616640,3662720,3816640]。
逐槽差为 [3924640,1583680,0,0,0,0,0,100000]，均非负；原 scale=10^10。NDU 额外 setup 还包含实际 native work。这些是原记录的差值。用于任意请求的支配证明仍须核复制准确、video 状态和可行性条件。

## 4. 规划收益必须覆盖规划成本

以同一初始 outer \(h^{-1}\) 比较，generation value 为 V、setup 费用为 c，完整值为 \(h^{-1}(V-c)\)。由 h 严格递增，
\[
U_p>U_b\quad\Longleftrightarrow\quad V_p-V_b>c_p-c_b .
\]
若候选的可信 generation 下界为 \(L_p\)，基线上界为 \(U_b^{gen}\)，则
\[
L_p-U_b^{gen}>c_p-c_b
\]
是净改进的充分条件。正余量为 m 且两值处于原允许域时，完整值差至少 dm。计时、递归时域及实际 setup 费用必须相同口径；已花规划费不能被移出账面。

当前误差界未知，预测值不能当可信区间。Decimal 审计在选择封存后进行，其真实 future 分数不能反向送入 policy，亦不能当执行时已知 law。

## 5. 新动作集合与元决策

下一版应将合法 copy 放入同一可执行集合，保留少输出、停止及 learned 路径。输入读取、输出字节、owner 操作、失败和恢复都须有真实报价。支配条件成立时可以裁剪被支配路径以减少 native 搜索，并保存裁剪证明的依赖。

扩充 catalog 改变合法动作集和 critic target，应建立新版本，保留原十计划。共同原动作的评分、信息、时域和费用保持一致时，可以证明嵌套集合的 generation 最大值不降，但新 catalog 摘要不能冒充原 same-task 摘要。

是否规划也应成为计费决策：直接执行廉价合法基线，或支付额外估计/搜索费用后再选择。集合包含基线并不保证实际规划器的完整净效用更高，因为它可能支付更多 setup。

四请求均选同一完整计划，后继宜覆盖不同可用预算、请求输出要求与真实任务条件；这些是另行冻结的新设计，不修改原价格、门限或 holdout 身份。若研究新内容生成，需要另建相应预测或条件生成目标，已知图像重建不能代表语义生成。

依据：原 selector actual H1a2c5eb28cc-49c7-1eeca；TERMINAL_AUDIT.json SHA256 3470eb2bcace1656e6a41865801fb213c88f91f7704bc2dd4fae219df06bf46a；ROOT_ACTUAL_GATE_V1.json SHA256 98524331249e07aef4e9a166f291275b96dc8b1ebb3d5d752a00dd2e0230fca7。独立真实条件误差界仍为 null。本文无模型、native、求根、provider 或训练执行。
