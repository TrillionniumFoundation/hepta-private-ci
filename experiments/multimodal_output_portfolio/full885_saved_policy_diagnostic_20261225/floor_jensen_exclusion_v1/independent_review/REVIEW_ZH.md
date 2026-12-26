# 固定 full885 叶表的 floor 费用上界：独立只读复核

## 结论

在下述明确的声明实数语义下，根端费用/Jensen 上界成立。
独立 BigInt 读回逐一核对了 84 个保存的 gross terminal CE 字、对应 84 个 terminal
log-moment 字和 1 个固定 baseline 字。全部四个 context 树各为 21 个合法终止历史，
费用为 \(W(h)=4+18|h|\)，所有相应 log-moment 均精确满足 \(\ell_h=-4G_h\)。

两份冻结生成器快照分别得到外部 CE 上界
\[
C_{\rm initial}^{\rm dyn}\le
\frac{1155910890520926237}{2251799813685248000}
\approx0.5133275540285204,
\]
\[
C_{\rm final}^{\rm dyn}\le
\frac{1159193012002896987}{2251799813685248000}
\approx0.5147851087640807.
\]
原 baseline 词为
\[
B=\frac{289963620324721}{562949953421312}
\approx0.5150788601410756.
\]
终态严格间隔为
\[
B-C_{\rm final}^{\rm upper}
=\frac{661469295987013}{2251799813685248000}>0.
\]
初态严格间隔为同分母下 \(3943590777957763\)。
因此，这两份固定叶表各自的原 floor 动态路由类均不能满足 \(C\ge B\)。
为判定这个特定外部 CE 可行性问题，不需要再调用 C0 或枚举 10,520 次隐式备份。

## 1. 输入和范围

完整读取的不可变原件：

| 原件 | Git blob | 字节 | SHA256 |
|---|---|---:|---|
| initial | 6e5b6e2aae421c73e9a9cc185df2b501337ea799 | 879205 | e52188dcf3bf29dc5a80491a2b267f6055290d299871520996534d675613348b |
| final | a62432da49b6290844686a8bb169c50a9fc9ea68 | 879145 | 2e2689b3c40c242bec944960730a7bd3dc33f91c1cd557be34f96302372bad18 |
| fixed baseline | 3c42766adc625a9ef7511cb39731bba2c1699d97 | 1075 | 7ec8d29730476d2736e4468a5862c7078a52d423caa791c096dee744e521528e |

根端待核结果为 blob `3ecdab5a775be64dede35990a077039517acda5f`。
本独审不把该结果作为 84 个 G 字的输入；先从原 initial/final 解码，再比其最终分数。

另全文只读核对原 weighted_objective.py，blob `fe2858e7834bccdca8fff6a1f4bff2f792c48400`：
`leaves[path].value` 进入 `physical_values=leaf.value-PRICE*work(depth)`；
`log_mass=log_reach+log_policy[:,0]`；两次 entropic 合成使用同一 eta，context 先验为 `-log(n)`。
它还明确 `physical_reach_is_not_training_credit`，与本审阅只使用物理路径 law 一致。
该文件的 C0 分支本次只读，不执行；全部原参数/core/terminal 依赖没有在本片重新执行资格。

声明实数对象取保存 binary64 的 84 个数作为精确 dyadic 叶 CE，
context 先验固定为 \((1/2,1/2)\)，单位价格为精确 \(P=1/2000\)，
风险参数为 \(\eta=4>0\)。每份快照的生成器、目标信息合同、路径状态与叶条件评分固定。
策略可以改变合法可见历史上的 action 概率，但不能据未观察的目标改写后验评分表。
每个深度 0 或 1 的合法 action 为 Emit/A/B，三项概率各至少 \(1/16\)；
深度 2 强制 Emit。创新分支只要求其合法归一化概率，不需要新的 C0 值。

这里排除的是上述动态类，分别固定 initial 和 final 参数；
没有排除所有 885 参数的生成器类、无 floor 的 19 策略放宽、其它初始 context 先验、
新目标 law 或自然样本外总体。把 baseline 作为另一个显式 bypass 并入候选菜单后，
菜单当然仍有 baseline 可行；本结论不能被改写为这个并集整体不可行。

## 2. 为什么条件 terminal CE 可以用于 Jensen

记原始终端随机质量为 \(Q\)，给定 context \(i\) 与终止历史 \(h\) 的条件指数矩为
\[
m_{i,h}=E[e^{-\eta Q}\mid i,h],
\qquad G_{i,h}=-\eta^{-1}\log m_{i,h}.
\]
给定路径后费用 \(PW(h)\) 已知，且合法可见策略继承同一条件目标/输出法则。
因此完整外部指数矩的塔式分解是
\[
E_\pi e^{-\eta(Q-PW)}
=\frac12\sum_{i=0}^1\sum_h
p_\pi(h\mid i)e^{-\eta(G_{i,h}-PW(h))}.
\]
这一步并没有把条件 CE 误当作条件平均质量。
它把原完整指数矩等价地表示成路径变量
\(X=G_{i,H}-PW(H)\) 的指数矩。现在对这个有限路径变量使用 Jensen：
\[
-\eta^{-1}\log E_\pi e^{-\eta X}
\le E_\pi X.
\]
费用方向依赖 \(P\ge0\)，此处 \(P=1/2000>0\)。
不需要隐式 NDU 的线性、平移不变性或风险中性假设；
这个不等式仅用于外部熵 CE 约束。

若 G 本身只是原数值 terminal CE 的近似，那么上述等价式严格指本文声明的实数叶表。
对原机器全过程的结论还需要目标 law、概率归一化、terminal exp/log 与费用运算的误差桥。
本审阅没有提供或暗示该误差桥。

## 3. 最少继续层数与费用

令 \(D\in\{0,1,2\}\) 为实际继续次数，\(\alpha=1/8\)。
根处 A+B 的条件概率至少 \(\alpha\)，故
\[
P(D\ge1)\ge\alpha.
\]
在每个已到达的深度 1 历史，A+B 仍至少 \(\alpha\)。对到达事件取期望，
\[
P(D\ge2)\ge\alpha P(D\ge1)\ge\alpha^2.
\]
因此
\[
E D=P(D\ge1)+P(D\ge2)\ge\alpha+\alpha^2=9/64,
\]
\[
E W=4+18E D\ge4+18\cdot9/64=209/32.
\]
这是每个 context 都成立的必要下界，故固定先验混合后也成立。
即使实际有限 softmax 参数只能取严格大于 floor 的概率，非严格下界仍然成立；
这里不宣称其边界值一定由有限参数达到。

## 4. 全 actor 路由类的统一上界

设 \(g_i^{\max}=\max_{h\in\mathcal H_i}G_{i,h}\)，其中全部 21 个终止历史均已保存。
无论合法路由如何分配路径质量，
\[
E_\pi G_{i,H}\le g_i^{\max}.
\]
结合前两节得到
\[
C_\pi
\le \tfrac12(g_0^{\max}+g_1^{\max})
-\frac1{2000}\frac{209}{32}.
\]
这个界不要求共享神经 actor 能实现任意独立历史分配；
它先放宽到全部满足 floor 的合法可见分配，因此也覆盖其任何共享 actor 子类。
它没有借目标知情路由改变叶条件目标分布。

独立读取的最大值是：

| 快照/context | 最大值的原 hexfloat | 最大路径 |
|---|---|---|
| initial/0 | 0x1.08812fbe4961cp-1 | ((1,-1),(1,-1)) |
| initial/1 | 0x1.087c9da6c5205p-1 | root Emit |
| final/0 | 0x1.093e435e1c9d4p-1 | root Emit |
| final/1 | 0x1.093da0dea15e3p-1 | root Emit |

84 个原字、精确分数、路径和源数组标识全部保存在 READBACK_RESULT.json。
原数组内容标识来自已发表只读提取；本次没有重新打开 NPY 或重跑其生成器。

## 5. 实际完成的独立检查

检查器用两条独立表示解码每个数：IEEE754 little-endian 位域与 hexfloat 文本。
它们在精确 BigInt 分数上逐个相等；非有限数、错误 shape/dtype/context、
重复/缺失历史和错误 work 都会拒绝。它还逐个核
\(\ell_h=-4G_h\)，但没有执行 exp 或 log。

实际检查源、完整返回和本说明一并保全。只有 JSON/字节解析和精确有理数算术；
0 新模型、0 新 C0、0 新隐式反解、0 新 exp/log、0 新数据、0 policy science replay。
保存的展示小数只供阅读，所有严格符号判断和与根结果的比较均来自分数。

## 6. 方法含义

对于当前两份冻结生成器和原 floor 外部约束，继续调 actor 无法跨过这个上界。
这支持把后续工作转向会真正改变可达叶质量或明确改变控制合同的研究。
它不证明新的生成器、输出头、信息获取或取消 floor 没有改进空间；
也不替代真实 NDU 的优化或全局神经最优证明。
