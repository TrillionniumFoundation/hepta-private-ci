# 两步正即时效用 harmonic NDU：下一独立候选草案

状态：数学及实现设计，尚未封存、尚未执行。本文件不改变正在执行的
harmonic-root-qualification-v1，不读取新的 TRAIN、DEV 或 TEST，不授权额外训练。
下一次实际资格必须有独立源码、协议、运行身份及完整失败保留。

## 1. 已有内容与本次增量

仓库已有正值递归形式 i + beta H(K,V)，有限状态的 Bellman/政策枚举、正值域、
梯度和信息时机反例。它们见
[f3a1725 的递归规范](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/f3a172526a895a1d87f50a9832be9932b1d88458/experiments/multimodal_output_portfolio/recursive_ndu_20261208/portfolio_math/NON_ENTROPIC_RECURSIVE_NDU_SPEC.zh-CN.md)
（Git blob 0dc8fbeb0e02c8a558d6838af45bbb2b3fcf8924）。本草案不把该 profile、
随机截断方法或有限 Bellman 参考当作新发明。

当前已封存候选则针对一个固定终值 G=1+joint_kernel：完整 text law 的 reciprocal
Rao–Blackwell、真实量化媒体 payoff、global-H score、conditional-survivor transport、
同一 raw Gaussian 的控制变量，以及独立 root normalizer。其源码发布在
[b5f15e2 的资格目录](https://github.com/TrillionniumFoundation/hepta-private-ci/tree/b5f15e2ef3cc69ecd74337216ecae568c2e5d0b1/experiments/multimodal_output_portfolio/harmonic_root_qualification_20261208)。
完整五部分已经在单一 ai395 profile 实际通过：原始 QUALIFIED receipt SHA
fbe10c53e6ff90b58beff92ee93cb93a595283be3f2b40f1d710e4ae6f3b6a31，
136粒子/272次core推进/544个媒体文件、0 optimizer。完整1702文件共511173876字节
已在原宿主逐字节验收，scratch保留原始JSON子集；不声称全部二进制已复制到scratch。
这关闭该有限资格，不能代替下一套递归接口资格，也不把 Colab UNKNOWN 拼入结果。

本次唯一拟议增量是：在真实 sampled Hepta 共享前缀上，实现有正即时效用的
两步递归条件值及其整个生成图的一阶梯度。先固定两个动作、冻结 actor/learned
critic、不调用 optimizer。它不宣称已经实现动态最优 portfolio、控制器训练、
真实语义偏好、连续时间 Merton 解或全模态大模型。

## 2. 精确目标及不能折叠的原因

给定固定公开输入、不可变参数 theta 和两个合法生成动作 a0、a1，原生模型先
生成完整 S1，再从 S1 生成终态及真实四模态文件 Y2。S1 含完整 sampled core、
context、shared、slots、feedback、修订计数和公开输入身份。条件核保持原生
dt=0.5、slot gain=0.25 与 interval-event 语义；不加入时钟极限声明。

固定外部离线评分

\[
G(Y_2)=1+k(Y_2,y_*)\in[1,2],\quad X=G^{-1}\in[1/2,1].
\]

首次资格取预先规定的正即时效用和折扣

\[
i_0=i_1=\beta_0=\beta_1=1/2.
\]

这些常数是明确的合成偏好单位。它们不等于物理费用，不从训练结果调参，也不是
为了把已有负 service return 事后平移成正数。真实费用首先完整计量，并进入独立
硬资源准入。若未来将费用直接放入 utility，必须重新固定联合分布、偏好和正值域。

目标为

\[
q_1(S_1)=E[X\mid S_1],\qquad
U_1(S_1)=\frac12+\frac1{2q_1(S_1)},
\]
\[
C_1(S_1)=U_1(S_1)^{-1}=\frac{2q_1(S_1)}{1+q_1(S_1)},\quad
q_0=E[C_1(S_1)],\quad U_0=\frac12+\frac1{2q_0}.
\]

因此 q1 属于 [1/2,1]，U1 属于 [1,3/2]，C1 和 q0 属于 [2/3,1]，
U0 属于 [1,5/4]。不需要 clipping 或 projection。

没有即时效用时，反复使用 H_t=(E[1/H_{t+1}|F_t])^-1 会因 tower property
退化为单个终值 harmonic；这里的非线性 C1(q)=2q/(1+q) 阻止该折叠。
例如终值 G=1、2 各一半：若在 S1 完全揭示 G，则 U0=11/10；若到终点才揭示，
则 U0=13/12。相同终值边际 law 的差为 1/60。这是代数例子，不是媒体实验结果。

该小试验只有固定外部偏好。一般的随机偏好 P_t、额外流式输入及可选择信息获取
仍需显式状态和可见性规则，不能因这里有两个时刻就宣称已经解决。

## 3. 精确条件 reciprocal 的随机级数接口

固定一个已经实现的 S1，从完全相同的 S1 与 theta 独立重启后续生成，得到
条件 iid 的 C_j。每个 C_j 是完整 63×17 文本 law 的 E_text[1/G | raw media]；
它仍在 [1/2,1]，其条件均值就是 q1。它不是 1/E_text[G]。

令 N 与前缀、所有叶子、其他根粒子独立，且

\[
P(N\ge n)=2^{-(n-1)},\quad n\ge1,\qquad E[N]=2.
\]

记 P_n=product_{j=1..n}(1-C_j)。定义

\[
\widehat C_1=1-\frac12\sum_{n=1}^N P_n.
\]

因为 0<=P_n<=2^-n，样本始终属于 [1/2,1]。非负级数允许交换求和与期望，且

\[
E[\widehat C_1\mid S_1]
=1-\sum_{n\ge1}\left(\frac{1-q_1}{2}\right)^n
=\frac{2q_1}{1+q_1}.
\]

同一前缀的叶子不能沿一条链接着生成，也不能从有限缓存无放回取样；两者都会
破坏乘积的条件 iid 身份。每个 root-normalizer 粒子又必须独立生成自己的 S1，
不能与 D 或其他 root-normalizer 共用同一随机前缀。

精确 N 几乎处处有限、均值为2，并不提供确定的模型调用数或 wall-time 上界。
不能为了 deadline 截断 N、重抽 N、丢弃慢轨迹后仍声称此精确期望。若采用该模式，
未完成的原请求属于保留的失败，不能只平均完成子集来维持无偏声明。

## 4. 固定 J、capped roulette 与错误的固定 N

三种有限实现必须使用不同身份，不能只统称为“截断到 J”。设 r=(1-q1)/2。

| 实现 | 单个样本 | 叶子调用数 | 条件均值 |
|---|---|---:|---|
| 确定的 J 项多项式 | 1−sum_{n<=J} 2^-n P_n | J | C_J=1−sum_{n<=J} r^n |
| capped roulette | 1−(1/2)sum_{n<=min(N,J)} P_n | min(N,J) | 同一个 C_J |
| 错误替换：直接令 N 恒等于 J 而保留 1/2 系数 | 1−(1/2)sum_{n<=J} P_n | J | 1−(1/2)sum_{n<=J}(1−q1)^n，通常不是 C_J |

capped roulette 的等式来自 E[1_{N>=n}]=2^{-(n-1)}。确定 J 多项式可看作
对额外 N 随机性做 Rao–Blackwell 的版本；两者均值相同，但样本 law、方差、
梯度方差和实际费用不同。前者每次都生成 J 叶；后者平均

\[
E[\min(N,J)]=2(1-2^{-J})
\]

叶，最多 J 叶。确定 J 多项式样本在 [2/3+1/(3·4^J),1]，capped roulette
样本只保证 [1/2+2^{-(J+1)},1]。不能把前一种样本界赋给后一种。

有限近似的均值误差与一维导数尾分别为

\[
0\le C_J(q)-C(q)=\frac{r^{J+1}}{1-r}\le\frac1{3\,4^J},
\]
\[
0\le1-\frac{C'_J(q)}{C'(q)}
=r^J[(J+1)-Jr]\le\frac{3J+4}{4^{J+1}}.
\]

J=12 时分别为 1/50331648 和 40/67108864。这是 ideal arithmetic 下
条件均值及 scalar-q 导数的证书，不是完整 encoder/core/decoder 梯度误差界。
前缀 law 与 state Jacobian 也会随 theta 变化；其误差还需要可积的 score、
transport 及 C1 控制，不能由 value calibration 自动推出。

若 q0,J=E[C_J(q1(S1))]，则 q0,J>=q0，U0,J<=U0，而且

\[
0\le U_0-U_{0,J}
=\frac{q_{0,J}-q_0}{2q_0q_{0,J}}
\le\frac98\frac1{3\,4^J}.
\]

这给出有限近似的值方向与绝对误差；它不等于精确递归 profile。

**建议首个真实资格使用 capped J=12。** 它固定最多12叶的资源界，平均约2叶，
并把精确目标、所用近似及偏差一起记录。精确 N 版本保留为数学接口，不能在同一
人口中混入无限支持样本后比较吞吐。最终选择仍须在下一协议封存前确定。

## 5. 共享前缀的完整一阶梯度

对于精确或 capped roulette 的已实现 N，令

\[
w_j=\frac12\sum_{n=j}^N\prod_{\ell\le n,\ell\ne j}(1-C_\ell).
\]

w_j 不含自己的 C_j，且 0<=w_j<=2^{1-j}、sum_j w_j<=2。
确定 J 多项式则把求和中的 1/2 换成各项 2^-n。

令 S_j 是当前已审的叶子 reciprocal surrogate，保留 canonical-text direct
gradient、同 raw Gaussian 的 smooth-proxy CV、叶子独有的 native-H score 和
conditional-survivor transport。S_j **只包含从 S1 往后的 hit log-mass**。
令 L_prefix 是第一步的完整 native-H log-mass。正确的共享图 surrogate 是

\[
S_{tree}=\widehat C_1+
\sum_j\operatorname{stopgrad}(w_j)(S_j-C_j)
+\operatorname{stopgrad}(\widehat C_1)L_{prefix}.
\]

其一阶导数在适当可积性条件下表示 grad(q0)，或 capped 模式下 grad(q0,J)。
理由分三部分：多项式本身贡献 path/direct-text 导数；每个叶子的 correction
补全其条件 law 的 score/CV；完整前缀 score 由整个递归回报加权一次。
由于 w_j 不含自己的叶子，可在条件于前缀和其余叶子时应用原叶子估计恒等式。

必须保持以下实现约束：

- 所有叶子保留同一 S1 的 autograd 图；不能先保存/加载、detach 或重建数值张量
  再声称 encoder 与第一步 core 的梯度完整。审计文件可 detach 保存，live graph 不可。
- 叶子只取得 suffix 的 H 项；prefix H 不得在每个 S_j 内重复。
- 本候选的 prefix 系数是完整 Ĉ1，不能未经证明换成 sum_j w_j C_j，也不能对每叶
  各加一次 Ĉ1。J=1 时两者之差恰是合法常数 baseline；一般 J>=2 不再如此。
  独立有限树反例须使用能区分它们的 J，而不是声称每个 J 都必然有偏。
- 对所有 w_j、score 系数使用 stopgrad；不要给有非零数值的 surrogate-score
  项额外乘上来自权重本身的二阶式乘积导数。
- N/coin stream 与 theta 无关，不产生额外 score。完整离线 target 只在评分中使用。
- 没有 learned critic 的 state Jacobian，没有 pure survivor-density LR 替代，
  没有 quantized straight-through，也没有“先 average kernel 再 reciprocal”。

这是一阶表示；finite PRNG、binary64 尾概率与全域二阶矩不因此自动得到证书。
权重和有界有利于在额外条件下控制叶子二阶矩，但不能替代实际 native score/
transport 的可积性。有限梯度通过只说明登记案例可计算。

## 6. 根部独立 normalizer 与不能复用的旧身份

取 D0 为若干独立 tree surrogate 梯度的均值。以另一组完全独立的12个 tree
样本 Ĉ0,j 构造

\[
A_{12}=\sum_{n=0}^{12}(n+1)\prod_{j=1}^n(1-\widehat C_{0,j}),\qquad
G_{12}=-\tfrac12\operatorname{stopgrad}(A_{12})D_0.
\]

D 与 A 不共享前缀、叶子、coin stream 或任何按回报选择的样本。A 是正常数
随机系数；不能在根据 A 选择动作后，再把被选择的 A 当作独立无偏归一化。

由于 q0（或 q0,J）至少为2/3，ideal relative coefficient tail 可收紧为

\[
(1-q)^{13}[14-13(1-q)]\le29/3^{14}=29/4782969.
\]

具体地，在 D0,J 有效且 A 独立的理想条件下，G12 无偏地表示

\[
\nabla U_{0,J,K},\qquad
U_{0,J,K}=\tfrac12+\tfrac12\sum_{n=0}^{13}(1-q_{0,J})^n.
\]

精确目标 U0、只截断内部的 U0,J、有限根部 primitive U0,J,K 必须分别命名。
该根部截断仍有明确偏差，且它与上一节 inner C_J 偏差是两层不同的近似。
不能把它们合并成一个未经证明的“全图相对误差”。对应多项式 primitive 不保持
certainty-equivalent 的常数，不能把它在内部逐层代换后称原递归目标。

旧 multiply_fixed12 及 check_independent_packets 的身份和 V_definition 固定为
单终值 reciprocal。下一候选不能伪造旧 receipt 使其通过。应另建 tree packet
准入与递归 multiplier，复用可审的算术和字节验证原则；额外 1/2 因子必须保留。

## 7. 最小代码边界

不修改冻结源；新模块导入已冻结的环境独立 model/kernel/codec 与 text-RB/CV
函数。旧完整 _draw 从 public 重新 encode，不能直接当作条件于 S1 的 leaf。
新增接口建议为：

- draw_prefix(model, public, prefix_stream)：只 encode 一次并执行 a0；返回 live
  S1、prefix log-mass、完整 trace、RNG 身份和前缀计费。
- draw_leaf_from_prefix(model, live_S1, public, target, a1, leaf_stream)：原生
  advance 一次、四 decoder、registered emission、实际文件及 reciprocal surrogate。
- draw_recursive_tree(role, tree_index, condition)：先冻结 coin plan，生成一次
  prefix，再依次独立 fork 每个 leaf；校验每次前后 S1 字节/计数不变，形成完整树。
- estimate_recursive_q：只平均预登记 D tree；保存真实 None 与全图 D，不写参数 grad。
- admit_and_multiply_recursive12：完整树准入、独立性身份、真实 normalizer 项和
  G12 归档；不生成新样本、不读取或调用 actor/critic。

同一个 live S1 可被原生 functional advance 重复读取；不得使用会复制/截断图的
通用 deep-copy。源码审计与资格均须检查 prefix 无 in-place 修改。

完整 condition 绑定 theta、原始输入、target、偏好、精确/近似级数、根部 K、两步
schedule、codec、数值环境、所有 source pin。独立 generation-stream binding
排除 target 和纯评分字段；role、tree index、node address、core/emission/coin
分别派生独立 owned streams。target-only replay 保持这些字段完全相同。

## 8. 尚未封存的具体资格人口

建议保留四个原始 ancestor bytes，使用一个新的合成 qualification namespace，
每个 ancestor 使用一个固定公开输入 source0/mask9。每例 a0=a1=shared，不做反馈动作
选择。TRAIN、DEV、TEST 均不开。选择一个已实际 probe 的18字段环境后，整套
components+四 ancestors 必须各自完成，不能跨 Colab/ai395 拼接。

每例主人口为4个 D tree、12个独立 normalizer tree；另重放第一个 D tree，只改变
离线 target，核对相同前缀、每个叶子、coin plan、raw media、owned RNG 终态及
实际文件。重放不加入 D 或 A 均值。所有模型字节不变、global RNG 不污染、
owned RNG 正确消费、None 不补零，optimizer 恒为0。

capped J12 时四 ancestors 合计64个主 tree +4个 target replay=68个 prefix。
令 L 是全部实际叶子数（含重放）：必须逐树登记，68<=L<=816；真实 core 调用
为68+L，实际媒体文件数为4L。以理想 coin law 计算，E[L]=68·2(1−2^-12)，
但该期望不能充当实际计费、固定人口或硬 wall-time 保证。每个 provider job
只放一个 ancestor；真实 archive 大小必须测量、完整分包，不删科学文件。

组件资格只测试本次新接口：有限 prefix/leaf law 的精确递归值与所有参数梯度、
prefix reward 一次性系数、leaf weight 的 own-leaf 独立性、J 与 capped 的等式、
新目标 pin/stream/完整树的负向准入。使用小 J 的有限穷举和 J12 解析多项式 oracle，
不把 Monte Carlo per-seed finite difference 当分布梯度真值，也不为凑数量重复
所有原项目测试。故意重复 prefix H、遗漏 prefix H、把目标用于 seeds、混用 D/A
前缀等改坏版本必须被针对性 oracle 或准入拒绝。

该资格通过只关闭“实际量化生成器上的两步递归梯度接口可执行”这一层。
至少仍缺：全参数训练稳定性、有效 critic 校准及 C1 条件、真正多步反馈 action
choice、完整实际费用约束、同 compute 最强基线、独立任务评价和语义扩展。
后续政策比较应包括已选择的最强固定/初始输入条件 schedule 与同预算反馈基线，
所有搜索、verification、codec、分支和 STOP 费用计入；本草案不预报收益。

## 9. 执行前依赖与失败判据

1. 当前冻结根部资格已完整收取同一 ai395 profile 的5部分，原 Colab UNKNOWN 保留。
   下一递归资格仍须自己完成 components 与全部四 ancestors，不继承为自动通过。
2. 新共享-prefix模块由至少两个审阅者确认上述 score/path 归属，源与协议重新
   封存。旧失败、旧模型和旧环境身份全部保留；不继承尚未完成的资格。
3. protocol 在首个神经调用之前固定 capped/exact 选择、J/K、namespace、输入、
   祖先、seed 地址规则、环境、所有人口和实际 archive 计数方法。
4. 任何非有限梯度、越界 reciprocal、prefix 被修改、丢失叶子、target 改变轨迹、
   源/参数/环境改变、D/A 共享随机地址、原始媒体读回不符均失败，不 clip、不重抽、
   不只留通过样本。计数由实际 trace 和媒体文件核对，不由权重项数量推算。
5. 资格结束后先完整解释原始梯度、触达的 native 分支与成本，再考虑训练或 policy。
   不把本草案、静态证明、发布源码或 provider exit0 写成完整科学资格通过。
