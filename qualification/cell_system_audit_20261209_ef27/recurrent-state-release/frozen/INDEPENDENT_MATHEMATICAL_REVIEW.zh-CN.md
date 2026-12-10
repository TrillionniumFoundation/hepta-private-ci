# CD=0 recurrent 克隆释放：独立数学与源码审阅

审阅对象：DERIVATION.zh-CN.md，读取版本 SHA-256 为 fe6cd1cc59999d1913222fb633b45b28da684809d1ee6b970f7305d87e05b677，17,781 字节。该文件仍是可修改的纯推导，没有被冻结为实验协议。以下属于独立推导审阅，不是一次新实验。

补充审阅：作者随后将共同零初态条件、fresh-zero 状态差下界和 active D 的 rank-one 限定补入同一推导，形成 19,314 字节、SHA-256 为 67087d0e3a040102a9a1401d7c9fb1a8f5929f977a68b5fb59215a34df3f539d 的版本；旧主干保存在 derivation_revisions/before_full_peer_review-DERIVATION.zh-CN.md。本审阅已逐项读取两版文本差异，确认新增三核状态差下界与下文冷 Adam 推导一致，且第6节初态限定已经补全。没有新增模型执行或修改实验门。

## 结论

**未发现主代数、三核单步偏置更新或所列 drift 上界中的计算错误。** 推导能支持的最小肯定命题是：在明确声明的人工冷初始化、共同零输入和单步原 Adam 下，head 输入的零空间扰动可保持更新前的实数前向函数，同时向 recurrent 克隆施加异号伴随量，使特定 bias 与下一零输入状态分化。

它不证明温热优化器继承、任意 parent 的无损继续学习、有限精度逐位前向保持、新增任务信息或有效函数维数、旧能力保留、生产 CellSplit 或 RSI。active D 的构造本身是 rank-one；四对状态的不同梯度也不是四个独立教学信号。

本次只读取固定 Git 源码、解析 AST 与核对 SHA，没有导入模型、生成参数、求新 forward/tanh/BPTT/Adam 或运行任何远端任务。新增模型执行、优化步骤和独立科学样本均为 0。

## 1. 源码对应

独立从 Git ref 60f4d38498221be8083edd5e7ab19b8c7fcc8de8 读取三个真实 blob，核对长度、Git SHA-1 和 SHA-256，均与 SOURCE_CORRESPONDENCE.json 相符：

| 源码 | SHA-256 |
|---|---|
| scripts/hepta_pred1/models.py | cc0ede61a20e7b37cfa45ce375068395670da2166c8a3aec7a3a9a27dbf993aa |
| scripts/hepta_cells/cfc.py | 30ca5ef36cfdde4cd14f764bd04519127f4870d3f3eec0fb7c2f9f99afba5c84 |
| scripts/hepta_cells/temporal.py | 188e148257ffd83c7c844fba4cd80b6e2b511cada904834947944129fd09ddf9 |

[固定 models.py](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/60f4d38498221be8083edd5e7ab19b8c7fcc8de8/scripts/hepta_pred1/models.py)、[固定 cfc.py](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/60f4d38498221be8083edd5e7ab19b8c7fcc8de8/scripts/hepta_cells/cfc.py)、[固定 temporal.py](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/60f4d38498221be8083edd5e7ab19b8c7fcc8de8/scripts/hepta_cells/temporal.py)。

尤其核实了以下容易混淆的细节：

- GRU 的初始 bz=-1，所以零输入的 z=σ(-1)，不是 1/2；r=1/2、n=0。
- diagonal-SSM 的 alpha 来自旧宽度的 linspace rate，经 decay 映射后复制。不能让新的宽构造器重新生成另一组 rate。
- CfC 直接取输入末列 dt，拒绝负值或非有限值，确实允许 raw kernel 的 dt=0。其零时间并不代表恒等 transition。
- 原 fit_step 是完整 loss_and_grads、全局 L2 clip、逐坐标 Adam，epsilon=1e-8；只有整个梯度 norm 为零时才跳过 optimizer step。
- TemporalKernel 会拒绝 owner/config/weights/episode 不匹配的 state；本推导没有提供合法线上 adoption API。

## 2. 初始函数保持及其适用域

C、J 的每列 one-hot 且每行非空，保证 R=CCᵀ、Q=JJᵀ 可逆，CA=I、JB=I。对任意实数 s 和相同 action a，

\[
sC(AUJ+D)+aVJ+bJ=(sU+aV+b)J
\]

只需要 CD=0；逐元素 tanh 与复制 J 交换，之后 JB=I 恢复原 logits。这个证明对**全部嵌入状态**成立，不只对训练 fixture 的零态成立。

三个 recurrent 参数映射分别与 GRU 的乘法门、diagonal 的逐元素衰减及 CfC 的拼接/逐元素门交换。因此，由匹配的初始状态（特别是原 Model 的零态）开始，在没有更新参数时，对同一个合法原数值 kernel 历史作归纳可得 s′_t=s_t C。结合上式，得到所有这些历史与候选 action 的初始实数 logits 保持。

“合法历史”必须保持实际数值接口的维度、有限输入和 CfC 非负 dt 等条件；外部流程的授权/时间/cursor 合同另行负责。任意非嵌入 wide hidden 不在结论内。不同矩阵归约顺序的 IEEE 浮点轨迹也不由该实数恒等式保证逐位一致。

## 3. 伴随差、pullback 与信息量

同一损失的 logits cotangent 为 δ，初始函数相同意味着它们比较的是相同 δ。宽 head 的 preactivation cotangent 满足

\[
q'=qQ^{-1}J,
\qquad
\lambda_D'=qU^TA^T+q'D^T.
\]

同一旧 state 坐标的 clone 对共享 A 的对应行，故差为 q′(D_j-D_j′)ᵀ。另一方面 CD=0 给出

\[
\lambda_D'C^T=qU^T.
\]

这正确区分了嵌入空间上的原 cotangent 与其法向分量。末状态伴随不同，并不单独保证每个 recurrent 参数梯度不同；必须继续乘实际 recurrent Jacobian，并考虑 batch/时间相消。第4节的零输入构造正是为这一步补全了条件。

DJᵀ=0 使 q′Dᵀ 对全部初始嵌入状态及 cotangent 为零。左右零空间的自由维数为 (H-h)(M-m)，因为 C、J 均满行秩。这类非零 D 是有信息量的负控。

固定激活时 softmax 有效 cotangent 位于 1 的正交补，其任务方向秩不超过 min(m,k-1)；这是条件线性映射的秩，不是模型全部时间轨迹的智能容量。active D=ρu1ᵀ 只引入一个固定反对称空间模式，不能从四对分化读出四个独立 credit 通道。

## 4. 单步构造确实穿过 BPTT 与冷 Adam

三种 kernel 的零 observation、零 action、零初态给 final state=0、head activation=0、logits=0。标签集合为 {0} 时，理想实数 coarsened NLL 为 log 3，δ=(-2/3,1/3,1/3)。受控 Wy 给出 q′_j=κ/6，S=Σq′=1/6。

ρ=1+max|AUJ| 保证每个 top clone 的 λ≥S、bottom clone 的 λ≤-S。因为所有 q′_j>0，这一结论也可直接由 AUJ 每个元素的绝对值严格小于 ρ 得出，不依赖只检查一个平均 clone 差。

真实 BPTT 对应如下：

| Kernel | 唯一非零的 recurrent 参数梯度 | 其它 recurrent 参数为何为零 |
|---|---|---|
| GRU | bn：zλ，z=σ(-1)>0 | x、previous 均为零；n−previous=0 |
| diagonal-SSM | bx：(1−alpha)λ | x=0；previous−n=0 |
| CfC | bf1、bf2：分别 λ/2 | 拼接输入为零；f2−f1=0；gate=1/2 |

“唯一”只指 recurrent 参数。head bh 与 by 仍有真实梯度；Wh 因 features=0、Wy 因 activation=0 而不更新。

在 m=v=0、step=0、共同正 clip 比例 c 的实数 Adam 方程下，单个零 bias 的后态是

\[
b^+=-\eta cg/(|cg|+\varepsilon).
\]

这不是 sign-SGD 近似。异号梯度产生异号更新；同对比例因子 ν 相等，得到原文的正 gap 下界。warm m/v、非零 step、weight decay 或不同 optimizer 都不在这个证明中。

额外可用于下一次机制门的纯符号下界为：令

\[
b_*=\eta c\nu S/(c\nu S+\varepsilon)>0.
\]

从相同零 state 再做一次零输入时，

\[
\begin{aligned}
\text{GRU gap}&\ge2z\tanh b_*,\\
\text{diag gap}&\ge2(1-\alpha)\tanh b_*,\\
\text{CfC gap}&\ge2\tanh b_* \quad(\nu=1/2).
\end{aligned}
\]

CfC 两个 branch bias 的更新相同，所以其两个相同 tanh 分支合成一个 tanh；不再多乘一次 1/2。上述为数学边界，没有执行新的激活函数求值。

浮点实现仍需核实 norm 有限、clip 未下溢、偏置和状态 gap 可辨认，并为常数、归约和 Adam bias correction 的舍入留出明确误差范围。不能把实数式子直接宣称为每一步 IEEE 精确恒等式。

## 5. 负控不是“没有学习信号”

零 D 与 D_null 的单标签 fixture 均有 log 3 损失，by 梯度非零，必须消耗一个真实 Adam step。D_null 的无效性来自 DJᵀ=0，而非零 loss、全未知标签或提前跳过。

batch 负控的三个相同输入分别标为 [0,0,2]。第2类 cotangent 的和为 1/3+1/3−2/3=0，所以这个受控 Wy 下的平均 q′ 与 recurrent 梯度相消；平均 by 梯度为 (-1/3,1/3,0)，仍非零。该对照应产生真实 optimizer step，但不应把 recurrent bias 推离 clone 对称。

D_null 的多步不释放归纳也成立，但需要原文列出的对称初态、相同输入、固定 D、clone-symmetric optimizer、无额外随机或正则项。ordinary wide Adam 可改变折叠后的学习过程，这不等于它与原 narrow Adam 逐步相同。IEEE 下微小归约残量不应被判为有效 release。

## 6. Drift 界及需要明确写出的初态条件

head 差的两行不等式正确：采用行向量无穷范数时，矩阵的相应算子范数是最大绝对列和。零 D 参照的 state 仍在嵌入空间，所以 s_0D=0；将差项写成 Δs(AUJ+D) 是合法的。

一次冷步仅改 bias，Wy 保持不变；||BW||₁=1/2。由 tanh 范围得到 1.006 的两学习臂 logit 宽界，及 1.003 的有效臂与冻结 parent 宽界。它们主要是 bounded-output 的保守界，远不足以证明 retention。

GRU 的关键估计为

\[
\|\Delta(r\odot h)\|_\infty\le d_{t-1}+d_r,
\]

它要求参照 hidden 的绝对值不超过 1；从共同零 initial_state 出发，这由 GRU 的凸组合递推成立。随后用 candidate 的 1-Lipschitz tanh 和门凸组合得到 max(d_prev,d_n)+2d_z，正确。

**建议在原文 §6 显式补上：比较两模型均从同一零 initial_state 重放同一外部历史。** 原文第4节已有零态、§6也设 d0=0，但只写 d0=0 并不排除“两个相同却范数大于1的任意手工 hidden”；后一情况不能直接沿用 dr 系数1及 2d_z 的常数。

diagonal-SSM 的

\[
d_{t,j}\le(1-\alpha_j^t)\min(2,|\Delta bx_j|)
\]

是相同 Wx/alpha 下从零差递推的几何和，原文无缺失的 1−alpha 分母。CfC 的 branch 差与 gate 差含 |dt|·||Wta,hidden||₁+||Wtb,hidden||₁，再由两个 tanh 分支凸组合得到 max(df1,df2)+2dg，也正确。其 future evaluation 历史可以含任意双方相同的合法 dt；若比较双方输入不同，或训练构造使其它 gate/weights 也改变，则需要增加相应项。

这些都是共同外部给定历史上的开环比较，不是 action 改变环境后的闭环误差保证。

## 7. 下一次冻结机制研究的最小问题

建议把问题限定为：

> 实际固定 Python kernel、原 clip/Adam 与 IEEE 运算，是否在不改更新前嵌入函数的条件下，按预测释放 recurrent bias 与下一零输入 state，而零 D、非零无效 D 及 batch 相消对照不释放？

若同时验证三个 kernel，3 kernels × 4 arms × 1 cold update 已足以覆盖该问题，即最多 **12 次 Adam**；一个事前选定 seed、同一个受控 parent 即可作为首轮机制资格。每次显式存一次 source gradient、再调用原 fit_step 内部重新求导，则至少 **24 次实际 BPTT**，额外 observation/prediction 必须另外逐项计数，不能记成独立任务样本。此处只是建议，没有创建新协议或执行包。

应归档每臂真实 p/m/v/step、完整梯度、global norm/clip、初始输出、后态 bias、fresh-zero state 与各负控；门须在读结果前明确区分理论数量级与浮点噪声。反向归档核验与真实 source 调用数需要分别记账。

这可以闭合一个非常具体的实现机制缺口。它仍不回答一般 warm parent 的迁移、有效可达函数维数、独立任务用途、旧能力保留或多代 RSI。继续到那些问题需要新数据和另一个问题定义，不能把本轮受控正例放大成它们的证据。

