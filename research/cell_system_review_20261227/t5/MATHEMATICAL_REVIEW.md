# T5 归一化 NDU 方向实验：独立数学与代码审查

日期：2026-12-27。

结论：在声明的有限、已知、两状态研究模型内，当前 runner 可以冻结执行。它正确地先求训练世界上的平均方向，再按该方向的最大绝对分量归一化，保留了新种子、四臂、相同 native 调用数以及训练完成后才生成 assessment 的顺序。T5 消除的是每步投影前 **L∞ 提议尺度** 的差别；它不保证所有方法的 L2 步长、投影后位移或有限步收益相等。

本审查没有运行 T5 实验，也没有改动主线源码。检查包括源码阅读、Python AST/JSON 解析、导入 T4 文件与冻结 Git blob 的字节比较，以及下述推导。

## 1. 审查对象与来源

- T5 runner：`research/cell_system_review_20261227/t5/run_normalized_ndu.py`。
- 协议：同目录 `PROTOCOL.json`。
- 启动器：同目录 `run_bounded.py`。
- 数学与 native 包装：`research/cell_system_review_20261227/t4/source/ndu_model.py`、`native_updates.py`、`native_journal.py` 及 `native_reference/prepare.py`。
- T4 对照来源：`cell-system-20261226-3aaa@42a5717d4c79f04160998724c8efb3b3eb366475` 中的 `research/cell_system_continuation_20261227/t4/v2`。

审查时身份：

| 文件 | SHA256 |
| --- | --- |
| T5 runner | `c37226222950dadd441e394ff16d1ab7a05ae6f7f5713bde07989f1e4b8672e8` |
| T5 protocol | `fc2c7cfa0f57af43755228cf0df7e07ce486408f9110b98ce97c81527ab78992` |
| T4 ndu_model.py | `52075c9e6f0ee8e01348e46eefa0e8af8c03ec27b41731d6d081662ff5498503` |
| T4 native_updates.py | `a92fc5af87490642f224a96b3c2e1a60f4cff7e283d779d6dddb80dd441ddf7c` |
| T4 native_journal.py | `3fc731430c1d3b9cf21d89bd06d0cbbf4b4fd6619cd771f4c60655edc4c1b62e` |

后三份文件均与冻结 T4 branch 逐字节相同。若主审随后修改启动器或完成记录检查，应在最终 source lock 中记录新身份；本表不冒充后续修订的身份。

## 2. T4/T5 研究对象到底是什么

固定世界有两个状态、两个动作，参数是两个 stationary policy 坐标：

\[
\pi_\theta(1\mid s)=\frac{1+\theta_s}{2},\qquad
\pi_\theta(0\mid s)=\frac{1-\theta_s}{2}.
\]

状态转移矩阵记为

\[
P_\theta(s,n)=\sum_a\pi_\theta(a\mid s)P(n\mid s,a).
\]

固定终端值后，从后向前计算

\[
c_\theta(s)=\sum_a\pi_\theta(a\mid s)r(s,a),\quad
z_t(s)=\sum_nP_\theta(s,n)V_{t+1}(n),
\]

\[
V_t(s)=c_\theta(s)+\beta z_t(s)+\gamma z_t(s)^2,
\quad J_w(\theta)=\sum_s\mu_w(s)V_0(s).
\]

这里是 **期望 continuation 的平方**，即 \((E[V])^2\)，不是 \(E[V^2]\)。源码与这一定义一致。每次更新真正针对的是十二个已知训练世界的样本均值：

\[
J(\theta)=\frac1{12}\sum_{w\in\mathcal T}J_w(\theta).
\]

这个 J 是有限 horizon 下、两参数 stationary policy 类中的非线性目标。它不是完整生产 NDU、一般 POMDP、任意多模态 agent 的全局目标，也不是该有限 MDP 中所有 time-dependent policies 的最优值问题。

在声明的实数模型中，\(|r|,|V_H|\le0.2\)、\(\beta=0.6\)、\(|\gamma|=0.15\) 与概率转移给出：若 \(|V_{t+1}|\le1\)，则 \(|z_t|\le1\)、\(|V_t|\le0.95\)，从而 \(|V_t|\le1\) 对所有有限 horizon 成立。于是

\[
0.3\le k_t(s):=\beta+2\gamma z_t(s)\le0.9.
\]

这是原协议采用的保守界。实数算术下还能取较紧不变界 \(|V_t|\le2/3\)、\(k_t\in[0.4,0.8]\)，但 T5 不需要为此更改已声明 guard。浮点执行仍应保留有限性与独立敏感度比较；实数界本身不等于逐指令浮点误差分析。

## 3. recursive 梯度为何正确

定义局部直接导数

\[
b_t(s)=\frac{r(s,1)-r(s,0)}2
 +\frac{k_t(s)}2\sum_n
 [P(n\mid s,1)-P(n\mid s,0)]V_{t+1}(n).
\]

对参数坐标 j，链式法则给出

\[
\partial_jV_t(s)
=\mathbf1_{s=j}b_t(s)
 +k_t(s)\sum_nP_\theta(s,n)\partial_jV_{t+1}(n).
\]

令行向量 \(\alpha_0=\mu\)，并递推

\[
\alpha_{t+1}(n)=\sum_s\alpha_t(s)k_t(s)P_\theta(s,n).
\]

展开上述敏感度递推即得

\[
\partial_jJ_w(\theta)=\sum_{t=0}^{H-1}\alpha_t(j)b_t(j).
\]

这与 `credit_gradient(..., "recursive")` 的运算结构一致。`bellman_sensitivity` 则在每个 Bellman 标量表达式中分别携带两个参数导数，从终端向前计算，提供不同组织方式的参考实现。当前世界与 policy 随时间不变，所以其按剩余 horizon 循环的实现与 `evaluate` 的时间索引相容。

其他控制保留同一 V 和局部 b：`fixed_discount` 只把 alpha 的传播系数换成 beta；`unit` 只换成一。因此它们是对同一目标的 credit-direction 消融，一般不能自动称为另一个明确 Bellman 目标的精确梯度。它们的结果优于递归梯度也不构成链式法则错误的证据。

在有限训练集上，求导和有限求和可交换：\(\nabla J=\operatorname{mean}_w\nabla J_w\)。**必须先平均再归一化**；平均各世界已经归一化的方向通常不是 \(\nabla J\) 的缩放。T5 当前代码的顺序正确。

## 4. 归一化保留什么，不能保证什么

对非零精确梯度 \(g=\nabla J(\theta)\)，令 \(m=\|g\|_\infty\) 与

\[
d=\frac{g}{m}.
\]

则

\[
g^\top d=\frac{\|g\|_2^2}{m}>0.
\]

所以 d 是严格的一阶上升方向：在没有约束阻挡时，存在足够小的正步长使目标增加。若 g=0，协议定义 d=0，与驻点行为一致。

**固定步长 \(\eta=1/32\) 不因此获得每步单调上升保证。** 即使对光滑标量函数 \(J(x)=-x^2\)，若 \(0<x<\eta/2\)，精确归一化梯度为 -1，而一步到 \(x-\eta\) 会降低目标。这个例子说明一般逻辑，不声称本次有限 NDU 已观察到该情况。T5 新增的 `ndu_after_update` 和 `observed_training_change` 正是需要的实测诊断。

对任何非零方法方向 h，\(h/\|h\|_\infty\) 的 L∞ 范数都为一，因而未投影的理想步幅 L∞ 范数都为 η。但其 L2 范数在二维介于 η 与 \(\sqrt2\eta\)；不同方向仍可能有不同 L2 长度、曲率代价和约束活跃情况。

此外，\(g/\|g\|_\infty\) 不是 L∞ 球内线性模型的最优方向。最大化 \(g^\top u\)、约束 \(\|u\|_\infty\le1\) 的解是逐坐标 sign(g)。T5 选择的是保留原欧氏梯度方向并匹配最大坐标步幅，不是由这个归一化自动得到最优控制或自然梯度。

## 5. shared_broadcast 的正确解释

令真实二维梯度为 \(g=(g_1,g_2)\)。该臂生成

\[
h=P g,\qquad
P=\frac12\begin{pmatrix}1&1\\1&1\end{pmatrix}.
\]

因此

\[
g^\top h=\frac{(g_1+g_2)^2}{2}\ge0.
\]

当 \(g_1+g_2\ne0\) 时，L∞ 归一化后

\[
d=\operatorname{sign}(g_1+g_2)(1,1),\qquad
g^\top d=|g_1+g_2|>0.
\]

零初值、两坐标相同的 native delta、相同的对称 box 投影，保证该臂始终满足 \(\theta_1=\theta_2\)。它是一个**参数绑定、容量受限的上升控制**，不是任意错误方向的 placebo。若 \(g_1=-g_2\ne0\)，它会停滞，而允许状态特异参数的模型仍有一阶改进空间。

因此 shared_broadcast 表现较差可以支持“绑定限制妨碍状态特异适应”的解释；不能仅凭低分宣称它的一阶方向必然错误。计算误差与有限步过冲仍需单独记录。

## 6. 该 native 合约的精确 Q32 误差

令

\[
S=2^{32},\quad h_q=1/S,\quad
\eta=1/32,\quad K=S/32=134217728.
\]

本节以**实际传入的 binary64 归一化方向** d 为目标；不把“浮点计算所得方向”偷换成未经误差分析的实数梯度。

包装器输入 -d，先按 ties-to-even 得到整数 `round(-S*d)`；native 随后乘 -S、乘 K、再乘 S，每步是 signed Q32 的 toward-zero 乘法。第一和第三个乘法在这里精确。借助 round 的奇对称性，最终每个坐标严格化简为

\[
\widehat\delta_i
=\frac1S\operatorname{trunc}\left(\frac{\operatorname{RN}(S d_i)}{32}\right).
\]

因为 \(|d_i|\le1\)，native delta cap \(\pm K\) 不进一步改变该值；所有实际返回量都在该范围。

对 \(d_i\ge0\)，写

\[
x=S d_i,\quad n=\operatorname{RN}(x)=32k+j,\quad
0\le j\le31,\quad e=x-n\in[-1/2,1/2].
\]

则

\[
\frac{\widehat\delta_i-\eta d_i}{h_q}
=-\frac{j+e}{32}\in[-63/64,1/64].
\]

负坐标由奇对称性得到同样的绝对界：

\[
\boxed{\quad
|\widehat\delta_i-\eta d_i|\le\frac{63}{64S}<\frac1S.
\quad}
\]

这个小于一 LSB 的结论依赖当前准确的 eta=1/32、单位 modulator/scale 和实际顺序，不能直接推广到任意三个 Q32 乘法。一般逐段舍入误差相加只会得到更松的界；这里利用了整数除以 32 的余数结构。

### 量化为零不是该界的例外

若 \(|\operatorname{RN}(S d_i)|<32\)，该坐标 delta 为零；例如 \(|d_i|<31.5/S\) 时会出现这种情况。以上误差界仍然成立，不需要假设“没有小坐标 underflow”。它也没有保证每个非零分量都保留下来。

不过任一非零向量按自身 maxabs 归一化后，至少一个分量严格是 +1 或 -1。该坐标量化和 native 乘法均精确，因此

\[
\|\widehat\delta\|_\infty=1/32
\]

在**参数投影之前**成立。也就是说，在当前合约下，native 量化以后各非零臂的最大坐标提议步幅仍然精确匹配。若最大坐标恰被约束挡住，剩余小坐标又全部量化为零，则实际 step 可能为零，即使真正的约束梯度还非零。

## 7. 参数投影不会放大同一 box 下的量化误差

实际 box 是

\[
C_Q=[-B/S,B/S]^2,\qquad B=3865470566,
\]

即 Q32 可表示的约 ±0.9。当前参数本来就在该整数网格内；加 delta 和夹取整数 B 不产生额外舍入。

令

\[
p^*=\Pi_{C_Q}(\theta+\eta d),\quad
\widehat p=\Pi_{C_Q}(\theta+\widehat\delta).
\]

逐坐标 clip 为 1-Lipschitz，故

\[
\|\widehat p-p^*\|_\infty
\le\|\widehat\delta-\eta d\|_\infty
\le\frac{63}{64S}.
\]

这是**同一当前状态、同一方向的一步对照界**，不是 48 步最终轨迹与无限精度训练轨迹相差不到一 LSB 的保证。方向会随参数变化，近驻点的归一化尤其可能放大小差异。

若展示时把 box 写成实数 ±0.9，应另说明实际 B/S。两者半径之差为 \(0.4/S\)。当前目标若仍从同一 theta 比较，一维 clip 对输入及上下边界的联合最大范数也是 1-Lipschitz，所以更细的联合界取两种误差的最大值；不必把它们机械相加。最清晰的交付仍是直接对实际 C_Q 陈述上面的结果。

## 8. 带误差 r 的投影上升界

设 J 在实际 box 的邻域具有 L-Lipschitz 梯度；有限 horizon、有限状态、polynomial recursion 与紧 box 保证存在有限 L，但本次没有把某个经验估计当作已证明的统一 L。

在当前点令 \(g=\nabla J(\theta)\ne0\)、\(m=\|g\|_\infty\)、\(\alpha=\eta/m\)。假设实际投影前的提议可以写成

\[
\alpha g+e,\qquad\|e\|_2\le r,
\]

并定义实际可行位移

\[
s=\Pi_{C_Q}(\theta+\alpha g+e)-\theta.
\]

投影的最优性条件（用旧点 theta 作为可行比较点）给出

\[
\alpha g^\top s\ge\|s\|_2^2-e^\top s,
\]

从而

\[
g^\top s\ge\frac1\alpha\bigl(\|s\|_2^2-r\|s\|_2\bigr).
\]

结合光滑性下界：

\[
\boxed{\quad
J(\theta+s)-J(\theta)
\ge\left(\frac1\alpha-\frac L2\right)\|s\|_2^2
-\frac r\alpha\|s\|_2.
\quad}
\]

若 \(\alpha L<2\) 且

\[
\|s\|_2>\frac{r}{1-\alpha L/2},
\]

则得到严格正的目标增益下界。只有 native 量化误差、方向本身精确时，可取

\[
r\le\sqrt2\,\frac{63}{64S}.
\]

这解释了为什么“精确梯度”仍不足以保证所有有限步改进：\(\alpha=\eta/\|g\|_\infty\) 会在梯度趋小时变大；同一个固定归一化步幅可能不满足曲率条件。

### 若梯度也是近似量

更接近实际代码的表述是：计算方向基于 \(\widehat g\)，令 \(\widehat m=\|\widehat g\|_\infty\)、\(\widehat\alpha=\eta/\widehat m\)，原始梯度误差满足 \(\|g-\widehat g\|_2\le r_g\)，native 提议误差满足 \(\|q\|_2\le r_q\)。同样的投影推导得到

\[
J(\theta+s)-J(\theta)
\ge\left(\frac1{\widehat\alpha}-\frac L2\right)\|s\|_2^2
-\left(r_g+\frac{r_q}{\widehat\alpha}\right)\|s\|_2.
\]

代码中两种 binary64 梯度实现的差异是重要诊断，但它本身不是对共同浮点误差的严格上界 r_g。训练均值梯度与总体/assessment 梯度之间的差异又是另一件事；上述保证仅针对指定训练 J，不能直接延伸到新世界平均分。

对精确 g 和这个逐坐标保号的 native 量化，box 投影还保留每个实际分量与 g 的符号，因此 \(g^\top s\ge0\)。这是一阶结论；有限目标仍可能因曲率降低。

## 9. 对 T5 当前代码的逐项判断

| 项目 | 审查结论 |
| --- | --- |
| Mean-before-normalization | 正确，先对 12 个梯度取均值再按其 maxabs 归一化 |
| 零方向 | 保留零；没有除零，也没有为了等步幅编造方向 |
| ascent 符号 | 正确，向 minimization wrapper 传负方向，native modulator=-1 恢复正方向 |
| 原始与归一化方向 | 均写入每步曲线，可检查标量缩放和方向变化 |
| 实际投影与目标变化 | 记录 native delta、next parameters、reference dot actual update、after-update J；没有把一阶 dot 当实际收益 |
| 方法/数据固定 | 四臂、24 个新种子 275001–275024、12 训练世界、48 步、H=10 |
| native 次数 | 正常完成时 24×4×48×2=9216；零方向也执行标量调用 |
| after-update 诊断成本 | 四臂都新增每 fit 12×48 次 world score，并记录逻辑计数 |
| assessment 时序 | 所有 fits、receipt 保存并关闭 native 后，才生成每 family 32 个 assessment worlds |
| 结果保留 | 完整初始/最终得分、负差、方法间差、方向与真实训练下降均保留 |
| 启动器 | 本地 Linux 子进程 CPU/地址空间/文件限制与 wall timeout；部分输出在失败后保留；不是生产 provider |

冻结前没有发现阻塞这个有限研究试验的数学或代码问题。建议最终收集器验证调用数恰为 9216、所有 intent 有对应 validated return、最终 source lock/protocol 字节仍与冻结值一致。启动器初稿中的 `protocol_modified_after_start=False` 是预填字段，不是事后测量；若保留此断言，应由真实结束核查支撑，或改成声明性的预期字段。

## 10. 如何解释 T4 与 T5

主审报告 T4 中 unit 在 24 个配对 family 均高于 recursive；初始化的 unit L2 梯度范数约为 recursive 的 3.38–4.72 倍、cosine 约 0.9855–1。这说明相同 raw learning rate 不等于相近的初始提议步幅，值得进行 T5。它尚不能单独证明 T4 的胜负完全由尺度导致；48 步中方向、投影与样本泛化仍会变化。

T5 的均值方向、每步 L∞ 尺度匹配、固定 η、新种子与预先声明规则可以检验：在这个新设计中，不同 credit directions 的结果是否仍有系统差别。T4→T5 同时改变了归一化、learning rate 和 family seeds，因此跨实验平均分不能当成只改变一个变量的严格因果估计。应保留 T4 的负结果，完整报告 T5，并把它称为受 T4 启发、明确披露的后续尺度诊断。

若 T5 recursive 获胜，合理结论是这个有限实验支持在匹配最大提议步幅时使用真实 continuation derivative；若仍落后，合理结论是精确局部梯度在该固定训练预算/步长/投影/新样本设置中未占优。两种结果都不推翻链式法则，也不证明任一方向全局最优。

当前方案没有 learning-rate search；这有利于避免用结果选择胜者，却也意味着比较并未给每种方法各自最优的优化配置。正常目标评估和 native 更新调用次数匹配不等于 FLOPs、显存、能耗、云生命周期或总成本匹配。

这些新 assessment 世界来自训练时已经确定的同一 family 分布，并非新 family 零样本测试；种子和生成器可由操作者看到，故应继续使用 development assessment 而非独立托管确认。该试验可以推进差异化 credit 与可复现 native 更新的研究，不能据此宣布七类细胞开发、通用 NDU 接入、去中心化训练或 RSI 的 blocker 全部关闭。
