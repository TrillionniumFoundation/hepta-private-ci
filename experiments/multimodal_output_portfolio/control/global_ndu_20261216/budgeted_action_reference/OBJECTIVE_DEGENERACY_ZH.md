# 冻结四神经元参考中的 STOP 优势与自评分退化

## 1. 固定对象与结论范围

本补遗直接审查 budgeted_four_neuron.py 的冻结 Git blob
39a098712a83959c9484a92588299a60b7d1aa37，SHA-256
40afaba6fc920efe85ea7682b0252a7c4f8d949425994f7f11cd4cc0c9ee2fcb。
这是四个标量通道的 CPU/F64 工程参考，不是自然文字、声音、图像或视频质量试验。

以下给出两个不同结论。第一，在默认 decoder 权重、默认费用和 gamma=0.9 下，
每个允许决策的状态，任何首先 refinement 的后续策略都严格劣于立即 learned STOP。
第二，若直接以当前内部 G 为训练目标并同时训练 decoder，抬高四个输出偏置就能
单调增加目标并令 G 趋于 1；该收益不能解释为学到了输出组合或外部任务质量。

这两个结论不需要执行 Torch、采样、反向传播或训练。它们不修改冻结源码、固定轨迹 gate、
训练参数或既有验收容限，也不说明新的外部固定评分任务一定退化。

## 2. 从冻结常数到全状态质量区间

默认参数为 theta_i = (((17 i+11) mod 53)-26)/1000。索引从 0 起。
decoder 使用 theta[127:143] 的四行、以及 theta[143:147] 的偏置：

| 通道 | encoded[0] | encoded[1] | tanh(V) | tanh(last_count) | bias |
| --- | ---: | ---: | ---: | ---: | ---: |
| TEXT | 24 | -12 | 5 | 22 | -22 |
| AUDIO | -14 | 3 | 20 | -16 | -5 |
| IMAGE | 1 | 18 | -18 | -1 | 12 |
| VIDEO | 16 | -20 | -3 | 14 | -24 |

表中全部 20 个数都除以 1000。由源码的激活和计数合同，

- 两个 encoded 坐标与 tanh(V) 均在 [-1,1]；
- last_count 为非负整数，因此 tanh(last_count) 在 [0,1]；
- 后续 reset 只改变具体状态，不改变以上范围。

设第 j 行 sigmoid 前输入为 z_j。逐行取线性式的保守上下界，得到

z_lower = (-63,-58,-26,-63)/1000，
z_upper = (41,32,49,29)/1000。

sigmoid 单调、sigmoid(0)=1/2 且导数不超过 1/4。因此，不依赖浮点指数运算的
有理区间为

h_lower = (1937,1942,1974,1937)/4000，
h_upper = (2041,2032,2049,2029)/4000。

质量函数 G(h)=(11/20) mean(h)+(9/20) product(h) 在 [0,1]^4 上逐坐标单调。
所以所有合法状态及所有 prompt 均满足 L_G <= G <= U_G，其中

L_G = 375122207148817 / 1280000000000000，
U_G = 99359693626323 / 320000000000000。

这是保守区间，不要求四个 head 的边界可以同时达到。
只要这 20 个 decoder 系数保持冻结，即使修改 encoder、初始 gap、物理参数或策略参数，
以上区间仍成立，因为它只用了那些输入的激活范围。所有状态都必须满足原实现的有限数值域；
拒绝轨迹不能通过丢弃或静默重采样改成另一分布。

## 3. 任意可决策状态上的严格 STOP 优势

使用默认 BudgetProfile：B=14，H=4，gamma=9/10。
初始化、policy、decoder 费用分别为 1/50、1/100、1/50；
四种 refinement 费用为 (1/50,3/100,3/100,1/25)。
这些是声明的逻辑费用，不是测量所得 FLOPs 或耗时。

在任意仍会调用 policy 的状态，STOP 合法。先去掉共同已付的历史奖励，并按当前
gamma^k 归一化。记 decoder 费 d=1/50、policy 费 p=1/100、最小 refinement 费 f=1/50。

立即 learned STOP 的未来净回报为

S = -p + G_current - d >= -p + L_G - d。

任何第一步选择 refinement 的完整后续轨迹至少完成一次 refinement；设总共完成 n>=1 次。
policy/refinement 费用均非负，终端质量最多 U_G。因 U_G-d>0 且 gamma^n<=gamma，
丢弃所有后续费用只会给出更宽松的上界：

C <= -p - f + gamma (U_G-d)。

因此，逐条未来轨迹都有

C-S <= gamma U_G - L_G + (1-gamma)d - f
    = -202336550470271 / 6400000000000000
    = -delta，

其中 delta>0，约为 0.03161508601097984。

这个不等式是逐路径、全状态的；它不依赖 reset 的平均数、样本数、任何控制训练结果，
也不依赖之后怎样分配四个通道。多付 policy 费、更多 refinement 或更长折扣只会降低 C 的上界。
回到 root 的金额单位时，同一历史上的差乘以正数 gamma^k。
单调的期望效用及 entropic CE 都保留该优势。

结论仅适用于上述固定费用/折扣和 decoder。改用外部固定任务评分、新 decoder 权重、
新的费用或折扣，需要重新证明或在独立预声明数据上验收可达收益，不能沿用此结论或反向保证。

## 4. learned STOP、static STOP 和受限策略类不同

默认 B/H 保证 root 首次调用 policy。learned [STOP] 因此确实花费 policy 工作和 1/100 费用。
static_stop 则直接初始化、解码，既没有 policy 调用，也没有选中 STOP 的 log-density。

令 R_static 为同一 theta/prompt 的 static_stop 净回报。由上节，
任何 learned-policy 完整轨迹都满足

R_learned <= R_static - 1/100 - delta * 1_{first_action_is_refinement}。

所以“训练后更常选择 STOP”即使提高本内部目标，也不能胜过同参数的便宜 static STOP。

源码还限制 logits=1.5*tanh(raw)。若有 K 个合法动作，任一动作的概率至多
e^3/(e^3+K-1)；有限 raw 时实际上达不到该上确界。默认 root 有五个合法动作，
故 refinement 概率至少 alpha=4/(e^3+4)>0。该受限随机策略类不能表示确定 STOP。

对 eta=0，static 与 learned 的期望净回报差至少

1/100 + alpha * delta。

对 eta>0，按 CE_eta(R)=-log E exp(-eta R)/eta，

R_static - CE_eta(R_learned)
>= 1/100 + log(1+alpha*(exp(eta*delta)-1))/eta。

这是策略类与调用费用造成的正差距，不是已测训练 regret。
H=0 或预算只够 init+decoder 的特殊 profile 根本不调用 policy，不适用本节的 1/100 或五动作下界。

## 5. 同时学习当前内部评分会出现直接退化方向

当前 G 不是外部固定的任务评分。它由可学习的四个 sigmoid head 直接组成；
theta[143:147] 是四个 decoder 偏置，且不会反馈到 policy、reset law 或预算。

写 h_j=sigmoid(z_j)。在其他参数固定时，

dG/d(theta[143+j])
= (11/80 + (9/20)*product_{l!=j} h_l) * h_j*(1-h_j) > 0。

此处严格不等号和后述一致极限属于实数 sigmoid 的数学模型。实际 F64 执行可能因饱和舍入提前得到 head=1 和 autograd 导数 0；数值溢出仍按冻结数值域合同拒绝。因此不主张每个 F64 参数点都严格增加，自评分可由偏置抬升并饱和的退化判断不变。

在该实数模型中，对每条既定轨迹，净回报的对应偏导再乘 gamma^tau，仍严格为正。
提高这些偏置不改变动作或 reset 分布；因此这不是一个需要探索后才能发现的控制收益。
四个偏置一同趋于正无穷时，所有 head 一致趋于 1，G 一致趋于 1。
一致性来自其余 decoder 输入已被 tanh 限定，并且其余 decoder 权重保持有限。

对 eta>=0，根部固定-center 变换 J_eta 的回报导数为正；entropic CE 也随同一逐路径增加而增加。
故单纯抬偏置就能提高该训练目标，无需改进 encoder、物理状态、四通道分配或自然输出。
这描述的是目标存在的退化方向，不声称某个未运行的优化器已经找到它。

最小训练研究应分开报告：

1. 原初始化/default profile 作为已证明的 STOP 退化负对照。
2. 冻结 encoder、物理过程和 decoder，仅训练 42:127 的 85 个 policy 参数；
   若要研究非平凡 refinement 收益，须另冻结一个独立可达收益不退化的环境/评分合同。
3. 如训练全 147 维，用独立固定 target/score 从实际输出重算外部回报；
   当前 G 只能作为诊断，不能同时充当可学习输出和独立质量依据。
   四个 head bias-only 与便宜 static STOP 必须保留为对照。

完整训练还需独立的新样本、未见验证集、预声明优化步数及资源预算。
现有固定 action/N/U 轨迹上的 LR 有限差分 gate 只验一阶接线，不能替代这些条件。

## 6. 精确算术复核片段

以下只计算有理上下界，不导入或运行 actor、Torch、RNG 或训练。
本文数值使用整数有理数算术独立求得；这段 Python 是可复算表达，不是另一次训练回执。

```python
from fractions import Fraction as F

def quality(numerators):
    h = [F(n, 4000) for n in numerators]
    product = F(1)
    for value in h:
        product *= value
    return F(11, 80) * sum(h) + F(9, 20) * product

lower = quality([1937, 1942, 1974, 1937])
upper = quality([2041, 2032, 2049, 2029])
difference = F(9, 10) * upper - lower + F(1, 10) * F(1, 50) - F(1, 50)
assert lower == F(375122207148817, 1280000000000000)
assert upper == F(99359693626323, 320000000000000)
assert difference == -F(202336550470271, 6400000000000000)
assert upper > F(1, 50) and difference < 0
```
