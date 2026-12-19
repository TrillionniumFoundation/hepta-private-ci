# 固定 teacher 控制任务的严格非平凡性与停止结构

日期：2026-12-17。状态：基于冻结源码和前瞻方案的解析推导；没有新增 rollout、训练、模型 forward 或抽样。本文不修改已冻结的一步训练计划及其接受规则。

## 1. 固定对象与结论范围

原 actor 为 Git blob 39a098712a83959c9484a92588299a60b7d1aa37，原 initial-gap kernel 为 607ec103d97a4abb6fa4805a658b5abbfb5fc996；参数、teacher、费用和两个 prompt 集合来自 [ONE_ROUND_PLAN_ZH.md](ONE_ROUND_PLAN_ZH.md)，blob d8ea2c973d72c2362a78d46c56ec4dc8f3cc894c。

这一新任务固定 encoder 矩阵为 identity，但实际编码仍是逐坐标 tanh(x)。四个 decoder 为
\[
o_j(n_j)=\operatorname{sigmoid}(4\tanh n_j-2),
\quad Q(o,e_j)=1-\tfrac14\sum_i(o_i-1_{\{i=j\}})^2.
\]
其中 n_j 是该通道**最近一次**推进的 count，源码不会把它累加到此前 count。初值全部为零。风险参数 eta=7/10，gamma=1；init、decoder 各收费 0.02，每次 policy 收费 0.01，四通道 refinement 分别收费 0.02/0.03/0.03/0.04。

以下存在性结论针对具有相同状态、转移规律、预算与收费的可测动作控制类，采用理想连续 Brownian/instantaneous-reset law。当前有界 softmax 的有限 85 参数类不能精确表示确定动作；因此本结论不证明该参数类的最优值，也不证明一次 SGD 能取得该改善。有限精度采样、极端值拒绝和 count cap 仍需其独立的数值合同。

**结论。** 对两个已冻结 prompt 集合，甚至对整个 [-7/8,7/8]^2，存在一个符合预算的确定动作控制，其 entropic CE 相对真正 static STOP 的改善严格大于
\[
\frac{397712507}{32000000000}=0.01242851584375.
\]
这个余量来自解析下界，不是实验均值、置信下界或已取得的策略收益。

## 2. 初始命中概率的统一下界

令 a=sigmoid(-2)，初始 gap、barrier、voltage 分别为
\[
g=\log(1+e^{-7/10}),\quad b=39/40,\quad v=b-g.
\]
有 g<101/250=0.404，因此 v>571/1000。此处可以仅用有理 Taylor 界核实：
e^{-7/10} 的六阶交错上界为 357552229/720000000<497/1000；
e^{101/250} 的四阶正项下界为 46803370467/31250000000>1497/1000。

设编码 z=tanh(x)，则 z_0>=-7/8。原物理参数函数给出
\[
\mu=0.3\tanh(0.05v+0.03z_0)>0,\quad
\sigma=0.65+0.03\operatorname{sigmoid}(0.1z_1)>13/20,
\]
\[
D=0.8+0.05\operatorname{sigmoid}(0.05v)>4/5.
\]
漂移的 tanh 输入有严格下界
\[
\tfrac1{20}\tfrac{571}{1000}-\tfrac3{100}\tfrac78
=\tfrac{23}{10000}>0.
\]
且
\[
(101/250)^2 < (7/10)^2(13/20)^2(4/5),
\]
所以 g/(\sigma\sqrt D)<7/10。

在理想瞬时 reset law 中，N>=1 当且仅当初次越过 gap g。正漂移增加这项命中概率；由零漂移 Brownian reflection principle，
\[
p=\Pr(N\ge1)>
2\{1-\Phi(7/10)\}.
\]
利用 \(\Phi(t)\le 1/2+t/\sqrt{2\pi}\) 及 \(\sqrt{2\pi}>5/2\)，得到
\[
p>1-\frac{2(7/10)}{5/2}=\frac{11}{25}=0.44.
\]
这只用首次命中事件，不把 N>=2 的可能结果错误地丢弃或改成 Bernoulli sampler。

## 3. 一次有效推进的质量余量

由 e^2>331/45>22/3，有 a<3/25=0.12。
又因为 e^2>7，tanh(1)>3/4；由 e>163/60>73/27，
\[
o_j(1)>\operatorname{sigmoid}(1)>73/100=0.73.
\]
对任意 N>=1，单调性给出 o_j(N)>=o_j(1)。其他三个通道未推进，输出仍为 a。

因此 target 通道的一次命中带来的外部质量增益严格大于
\[
\Delta=\tfrac14\{(1-3/25)^2-(1-73/100)^2\}
=\frac{1403}{8000}=0.175375.
\]
没有命中时，最近 count 仍为零，四个 decoder 输出与初始状态相同；gap/voltage 的变化在本冻结 decoder 中没有读出系数。

## 4. 计入全部费用后的 CE 改善

定义控制：从 x 的符号确定 j，第一次 paid policy 选择通道 j 推进；第二次 paid policy 明确 STOP，随后支付原 decoder。此 j 是输入的固定函数，不是读取生成结果后再挑 target。

预算可行性是逐路径的：初始化及 decoder reserve 之后剩余10单位，第一次 policy/refine 最多消耗5，仍有至少5；第二次付1单位 policy 并 STOP 可行。这个控制始终恰有一次 refinement、两次 policy。相对真正 static STOP，其额外费用
\[
d_j=0.02+c_j\le0.06.
\]
没有把第二次 STOP 的 policy fee 省略，也没有把 static STOP 虚构成一次 policy 调用。

令 R_0 为 static STOP 的终端净回报。一次控制的净回报 R 满足
\[
R-R_0\ge -d_j+\Delta\,1_{\{N\ge1\}}.
\]
对 \(\rho_\eta(R)=-\eta^{-1}\log E[e^{-\eta R}]\)，单调性给出
\[
\rho_\eta(R)-R_0
\ge -d_j-\eta^{-1}\log\{1-p(1-e^{-\eta\Delta})\}.
\]
用 \(-\log(1-y)\ge y\) 及 \(1-e^{-x}\ge x-x^2/2\)，并取已经证明的统一下界，
\[
\rho_\eta(R)-R_0
>-\frac3{50}+\frac{11}{25}
\left(\Delta-\frac7{20}\Delta^2\right)
=\frac{397712507}{32000000000}>0.
\]
各 prompt 的初始 a 相同，one-hot 的位置不改变 R_0；上面的统一指数矩上界也可直接在固定 prompt 混合上取平均。因此该下界适用于计划中的 joint-root 目标，不依赖把平均 conditional CE 偷换成 pooled CE。

## 5. 命中之后为何应该停止

考虑只推进过 target 通道、其他通道最近 count 仍为0的可达状态，且 target 的当前最近 count>=1。此时 target output>0.73。即使允许后续 target output 达到1、其他通道保持最低输出，最佳可能质量增益仍严格小于
\[
(1-0.73)^2/4=729/40000=0.018225.
\]

以下比较只针对尚未触发预算或 horizon 强制终止、仍存在合法 refinement 的 paid decision。已强制终止的状态没有新的 policy 调用，也没有需要比较的 refinement。比较当前明确 learned STOP 与任何以 refinement 开始的后续策略，二者当前 policy fee 相同；refinement 至少额外支付0.02，未来收费非负，gamma=1，decoder fee 相同。因此该后续策略的逐路径净回报严格低于立即 learned STOP，至少相差
\[
1/50-729/40000=71/40000=0.001775.
\]
实际再次推进还可能把最近 count 从正数覆盖成0；这不会突破上述最佳可能质量上界。

这条结论只覆盖所述状态与本冻结外部任务。其他通道若已有错误命中，修复其最近 count 的价值需要重新计算，不能把这里的停止结构扩展到所有四通道状态。该证明也不适用于原 gamma=.9、自评分 decoder 或随后改变的物理/评分参数。

## 6. 对实际训练和推理的意义

新任务不再具有“在所有允许控制中 refinement 必然劣于 STOP”的退化性质。需要实测的剩余问题是：有限有界 softmax 类是否能得到足够好的动作分布；一次固定更新的方向和幅度；新环境噪声下相对 incumbent/static STOP 的收益；采样与数值误差；完整计算费用。接受规则保持原计划，未知数值误差不取零。

确定 first-max 控制的“同一动作区域内价值恒定”不能直接用于随机 softmax。以回报0和1两动作为例，令好动作概率 p(phi)；只要 p'(phi)>0，
\[
\frac{d}{d\phi}\rho_\eta
=\frac{p'(\phi)(1-e^{-\eta})}{\eta(1-p(\phi)+p(\phi)e^{-\eta})}>0.
\]
即使 argmax 始终不变，随机控制的风险价值仍可变化。训练按随机策略、推理改为 argmax 是两套控制算法，必须分别评价，而不是直接搬用同一 heldout 结论。

本次另以 functions.exec 的 JavaScript BigInt 对上述九条有理不等式做精确交叉相乘，原记录为 teacher_control_rational_bounds.json；它只有有理常数运算，0 RNG/rollout/训练，不声称验证了浮点 sampler。
