# 冻结 Cell 特征下的在线 ridge：可证明的累计损失、真实成本与当前接口缺口

## 0. 结论与证据范围

在**固定特征定义、固定正定先验、先预测后取得标签**的协议中，无需对 encoder 反向传播，可以用递推线性代数得到相对一个固定线性比较器的对数累计平方损失界。这个结论是确定性的序列不等式，不要求样本独立同分布。但是它约束的是指定预测器实际发出的分数；不会自动变成任务效用、工具成功率、最新 checkpoint 的质量或部署许可。

本次最重要的三个接线区别是：

1. VAW 的预测使用当前输入形成的分母 \(1+x_t^\top A_{t-1}^{-1}x_t\)。现有 `CellHeadV1::evaluate` 是固定 Q24 仿射读出，没有这份矩阵状态和分母。普通 ridge head 不能仅改 profile 名称获得 VAW 的保证。
2. 普通“用过去的 ridge 解预测，再更新”可以有**另一条**保证，但这里需要真实的有界输出投影，或另行证明预测有界。下文直接给一轮不等式，不借 VAW 常数。
3. 当前有限训练 adapter 每次 training 与 retention 合计至多 32 行且两者非空；原 moments API 也只接收至多 256 行、同一个完整 parent。它们不是一个已实现的持续累计 RLS owner。32 行的小批量本身不排除未来实现累计算法，但现有状态、预算、代次和许可合同尚未实现那种累积。

本报告是**数学与源码只读研究**。`PLAN.json` 在本次原论文阅读前冻结，规定 0 次新可执行算术检查；本报告的小例子均为文中手推，没有新的 Python 数学运行、第三方运行、Rust、Cargo、模型、HIA 或性能测量。静态文件读取、SHA/Git blob 核对和文档打包不属于训练实验。

源码证据分为两个身份域，不能混称同一运行版本：

- S01–S09：固定 Neuron commit `113391e5bb2a6e11f70c9f3fd8f470ab622f3acc` 的 9 个完整文件，逐正文 Git blob 对完整 165 文件索引核定。
- S10–S11：已冻结 Q3A `prefmt-v1` 的实际 worker adapter 两文件；是候选源层，不借旧 worker 或 Neuron 的原生资格。

全部 11 个文件本次全文阅读。`SOURCE_READ_SCOPE.json` 给出路径、字节数、SHA256、Git blob、阅读范围和正文副本。未读取全仓、未把同 metadata 当编译证明。

## 1. 原始论文具体支持什么

Vovk 的原始算法明确先把本轮 \(x_tx_t^\top\) 加入矩阵，再用尚未加入本轮标签的向量预测；论文同时区分它与通常 ridge，并指出递推实现的每轮二次算术成本。其比较对象是带固定范数惩罚的线性预测器。[P1]

Azoury–Warmuth 的 §4.1.4 与 §5.4 分别写出 Incremental Off-line 和 Forward 更新；Theorem 4.6 对前者需要标签与预测有界，§5.4 的 Forward 使用当前输入且不需要同样的预测界。该文用 \(\tfrac12\) 平方损失，本报告统一用**没有 \(\tfrac12\) 的 SUM 平方损失**。官方 PDF 的文本抽取对若干公式有 OCR 缺失，故以下等式为独立代数推导，不照抄 OCR 的正负号或常数。[P2]

DAgger 的 Algorithm 3.1 在访问状态上取得专家标签并累积数据；§4 将策略序列的 no-regret 性质与访问分布、混合和验证选择相连。它没有说任意固定窗口的最后一个已接受模型自动满足该结论。[P3]

上述归纳只是来源定位。以下向量推广、固定非零先验的两个不同协议、窗口反例、成本拆分以及与当前 owner 的对应关系是本报告的独立分析。

## 2. 固定问题与一轮精确恒等式

采用列向量 \(x_t\in\mathbb R^p\)，含显式 bias 时最后一个坐标为 1。输出标签 \(y_t\in\mathbb R^k\)，权重 \(W\in\mathbb R^{p\times k}\)，分数为 \(W^\top x_t\)。固定先验 \(W_0\) 与 \(\Lambda\succ0\)。定义

\[
J_t=\min_W\left\{\sum_{s=1}^t\|y_s-W^\top x_s\|_2^2
 +\operatorname{tr}[(W-W_0)^\top\Lambda(W-W_0)]\right\}.
\]

令

\[
A_t=\Lambda+\sum_{s\le t}x_sx_s^\top,\quad
B_t=\Lambda W_0+\sum_{s\le t}x_sy_s^\top,\quad
W_t=A_t^{-1}B_t.
\]

每轮 \(x_t\) 在预测前可得，\(y_t\) 在预测后才取得。定义

\[
m_t=W_{t-1}^\top x_t,\qquad
h_t=x_t^\top A_{t-1}^{-1}x_t\ge0.
\]

前一轮目标可精确写成

\[
F_{t-1}(W)=J_{t-1}+
\operatorname{tr}[(W-W_{t-1})^\top A_{t-1}(W-W_{t-1})].
\]

加上本轮误差后配方，或用 Sherman–Morrison，得到

\[
W_t=W_{t-1}+{A_{t-1}^{-1}x_t(y_t-m_t)^\top\over1+h_t},
\qquad
\boxed{J_t-J_{t-1}={\|y_t-m_t\|_2^2\over1+h_t}}. \tag{1}
\]

\(J_0=0\)。式 (1) 是后文的共同依据；它没有假定 \(m_t\) 是实际发出的预测。改变实际预测规则会改变损失证明。

这里的“固定”约束包含：同一特征坐标与标签语义、同一 \(W_0,\Lambda\)、同一条计入目标的时间顺序。静态比较器可以事后选为全序列的最佳一个矩阵，但在比较中必须整条序列用同一个矩阵。允许数据或对手依赖过去历史；不允许拿事后标签选择本轮尚未发出的预测。标签可信性、工具授权和访问分布的泛化结论是额外条件。

## 3. VAW 的实际预测与对数界

### 3.1 当前输入先进入分母

选择实际分数

\[
\widehat y_t=B_{t-1}^\top A_t^{-1}x_t={m_t\over1+h_t}. \tag{2}
\]

这相当于在过去 ridge 目标上加入本轮输入、目标暂取 0 的额外平方项，再预测。它没有使用 \(y_t\)。直接展开可得

\[
\boxed{
\|y_t-\widehat y_t\|^2-(J_t-J_{t-1})
 ={h_t\over1+h_t}\|y_t\|^2-h_t\|\widehat y_t\|^2
}. \tag{3}
\]

因此若对所有轮次 \(\|y_t\|_2\le Y\)，

\[
\sum_{t\le T}\|y_t-\widehat y_t\|^2
\le J_T+Y^2\sum_{t\le T}{h_t\over1+h_t}
\le J_T+Y^2\log{\det A_T\over\det\Lambda}. \tag{4}
\]

最后一步使用 \(h/(1+h)\le\log(1+h)\) 和矩阵行列式引理。这里的 logdet 是正的行列式比；亦可写成

\[
\log\det\!\left(I+\Lambda^{-1/2}\Big(\sum_t x_tx_t^\top\Big)\Lambda^{-1/2}\right).
\]

对于任意固定比较器 \(U\)，式 (4) 蕴含

\[
\sum_t\!\left(\|y_t-\widehat y_t\|^2-\|y_t-U^\top x_t\|^2\right)
\le\|U-W_0\|_\Lambda^2+Y^2\log{\det A_T\over\det\Lambda}. \tag{5}
\]

它不要求线性比较器能完全拟合标签。如果固定 encoder 的碰撞使最优比较器仍有大量误差，右侧的 regret 小也不会消除比较器本身的误差。

若 \(\Lambda=\lambda I\)、\(\lambda>0\)、\(\|x_t\|^2\le X^2\)，由特征值的算术–几何均值界，

\[
\log{\det A_T\over\det\Lambda}
\le p\log\left(1+{TX^2\over\lambda p}\right). \tag{6}
\]

对 64 个归一化至 \([0,1]\) 的特征加 bias，\(p=65,X^2\le65\)，此上界成为 \(65\log(1+T/\lambda)\)。这是该输入域下的数学界，不能代替 generic Q24 允许到 \(\pm8\) 的其他输入域。

### 3.2 多 action 与 clipping 的常数

真实 one-hot 标签归一化后 \(\|y_t\|^2=1\)，所以向量式 (4) 的系数是 1，不必粗糙地乘 action 数 \(k\)。如果只有每坐标 \(|y_{tj}|\le Y_s\)，则可用 \(Y^2=kY_s^2\)。

若标签都在某闭凸集合 \(K\)，再把式 (2) 投影到 \(K\) 只会减小平方误差，因此同一上界仍成立。必须在实际输出协议中执行该投影；原始 head 拒绝超范围与输出 clip 是不同操作。

### 3.3 非零 parent：两个不同的 forward 协议

式 (2) 与式 (3) 对本节定义的任意固定 \(W_0\) 仍成立，但它把**整个** \(m_t\) 除以 \(1+h_t\)。第一轮也会把 parent 的分数向零收缩。

若希望未见标签时严格保留 parent 分数，可改用残差目标

\[
r_t=y_t-W_0^\top x_t,\qquad
\widetilde y_t=W_0^\top x_t+{m_t-W_0^\top x_t\over1+h_t}.
\]

同一证明现在需要 \(\|r_t\|\le R\)，系数变成 \(R^2\)。例如可保守取 \(R=Y+\|W_0\|_F X\)。One-hot 标签的范数是 1，不代表相对任意 parent 的残差也小于 1。Azoury–Warmuth 的非零初始预测写法提供了这种区分的来源；这里不得把两个公式混成同一个实现。[P2]

## 4. 普通 clipped ridge：另一条可逐轮核验的界

普通 FTRL / incremental ridge 的预测使用 \(m_t=W_{t-1}^\top x_t\)，之后才把本轮样本加入累计目标。设标签 \(y_t\in K\)，实际输出

\[
q_t=\operatorname{Proj}_K(m_t),\qquad
\ell_t=\|y_t-q_t\|^2.
\]

投影性质给出 \(\ell_t\le\|y_t-m_t\|^2\)。结合式 (1)，有

\[
\boxed{
\ell_t-(J_t-J_{t-1})
\le {h_t\over1+h_t}\ell_t
\le D_K^2{h_t\over1+h_t}
}, \tag{7}
\]

其中 \(D_K\) 是有限直径。于是

\[
\sum_t\ell_t\le J_T+D_K^2\log{\det A_T\over\det\Lambda}. \tag{8}
\]

这个证明既给常数，也给前提：

| 真实标签与输出集合 | 可用 \(D_K^2\) | 与实际实现的区别 |
|---|---:|---|
| 标量 \([-Y,Y]\) | \(4Y^2\) | 必须真实 clip 或另证原预测在区间内 |
| 标量 \([0,1]\) | 1 | 不是所有 ridge 情形都必然多一个 4 |
| \(k\) 维坐标 clip 到 \([0,1]^k\) | \(k\) | 不是 simplex 投影 |
| one-hot 标签，欧氏投影到概率 simplex | 2 | 这是另一项明确输出算子 |

式 (8) 的比较器是原线性参数的正则化平方损失。它不自动成为相对所有“先线性后 clip”的非线性比较器的最小损失界。也不保证实际 action 选择或 abstention 与原 raw logits 完全一致。

### 4.1 不 clipping 的普通 ridge 不能借式 (4)

手算二维时间序列、标量参数：\(\lambda=1/100\)、\((x_1,y_1)=(1/10,1)\)、\((x_2,y_2)=(1,0)\)、\(W_0=0\)。所有标签与输入都在 \([0,1]\)。普通预测为 \(0,5\)，累计损失 26；最终 ridge 目标最优值为 \(J_2=101/102\)，其差是 \(2551/102>25\)。而 logdet 比是 \(\log102<5\)，故系数 \(Y^2=1\) 的 VAW 界在此被违反。

VAW 第二次预测为 \(5/51\)；普通 clip 到 \([0,1]\) 则第二次输出 1。这是三条不同算法。反例只否定对 raw ordinary ridge 直接套该常数，不声称所有普通 ridge 都没有任何保证。未运行这个例子。

## 5. 真正每轮递推需要什么计算与状态

令 \(P_{t-1}=A_{t-1}^{-1}\)。一个精确实数实现可按以下顺序执行：

\[
v=P_{t-1}x_t,\quad h=x_t^\top v,\quad m=W_{t-1}^\top x_t;
\]

先按选定协议发出 \(m\)、其投影、或 \(m/(1+h)\)。取得标签后才更新

\[
P_t=P_{t-1}-{vv^\top\over1+h},\qquad
W_t=W_{t-1}+{v(y_t-m)^\top\over1+h}. \tag{9}
\]

矩阵核心每轮为 \(O(p^2+pk)\) 算术，矩阵/权重数值存储为 \(O(p^2+pk)\)。这避免每轮从全部历史重新形成 Gram，也避免从头分解；**不是**无计算、没有除法、没有状态或自动比一次小批量批求解更快。

仅存一个对称 \(P\) 的三角元素加 \(W\)，不含临时量、配置、标签、审计与历史，FP64 payload 如下：

| 示例 | \(P\) 独立标量 | \(W\) 标量 | 合计字节 |
|---|---:|---:|---:|
| \(p=65,k=2\) | 2,145 | 130 | 18,200 |
| \(p=65,k=16\) | 2,145 | 1,040 | 25,480 |

若存完整 \(P\)，相应为 34,840 与 42,120 字节。若还保留精确 Gram/RHS、Cholesky、目标常数、数值残差证书和两个 checkpoint 槽，必须另加。使用 i128 moments 而不是 FP64，也不能沿用每标量 8 字节的数。

原论文明确二次递推成本，并不声称其每轮比 \(O(p)\) 的一阶更新更便宜。[P1] 项目可获得的确定性算法优势是：**固定低维 readout 无需求 encoder 梯度，且累计线性子问题可用有界维矩阵更新**。相对于端到端 BP 的实际总训练时间仍取决于 encoder、标签、工具执行、同步与资格门，未实测。

### 5.1 现有 solver 不等于式 (9)

S02 `fit_with_objective` 从本次样本构造 Gram/RHS，加入一次 parent prior，再调用 S04 `solve`。S04 一次 Cholesky供所有输出使用，并额外求 \(p\) 个逆列，计算完整 inverse residual 和 infinity-norm condition 诊断；它没有“每个 action 重复分解”这个问题。

现有预算项明确为

\[
np(p+k)+kp+{p^3-p\over6}+(p+k)p(2p-1),
\]

以及 payload \(8(2p^2+2kp+4p)\)。S02 注释明确它们是部分乘加项/数值 payload，不是全部 FLOPs、CPU 时间、RSS 或计费。

若把每轮更新改成式 (9)，却每轮重新执行同一完整 \(\|I-AP\|\) 矩阵乘积检查，最坏仍有 \(O(p^3)\) 工作。不能只报 rank-one 核心而继承旧完整诊断的资格。稳定 Cholesky 更新、周期复核或增量误差证书都需要独立数值协议和预算；本报告没有给当前 solver 降级。

### 5.2 完整每轮成本不能藏在矩阵符号里

对一个实际获准观察并训练的轮次，至少分别记

\[
\begin{aligned}
C_t={}&C_{\rm permission}+C_{\rm input/feature}+C_{\rm prediction}
 +C_{\rm tool/label}\\
&+C_{\rm current\ recheck}+C_{\rm numeric\ update}+C_{\rm diagnostics}
 +C_{\rm retention}\\
&+C_{\rm quantize/encode}+C_{\rm durable\ write/readback}+C_{\rm review}.
\end{aligned}
\]

其中工具/标签取得可包括教师调用和失败尝试；没有发生某项才可记其实际为零。S08 的 attempt 时间从 propose 起，含 preflight、fit、cold decode、retention，排除更早的 encoder/dataset 构造；S05–S07 的 moments 积累/合并明确不在后续 fit 的计时/预算内。S10 的 Memory 当前读取与 S11 的独立 reader/blocking worker、两次许可读取、取消后的真实收尾也都不在裸 \(O(p^2+pk)\) 中。

多 Cell 只有在**相同已承认输入序列、相同权重规则、同一特征坐标与先验矩阵**时，数学上才可共享一个 \(A/P\)，让 RHS/权重按 Cell 分开。不同标签允许共用 Gram；不同取样、撤回、先验或统计截止点通常不允许。共享算术不授予其他 Cell 的数据使用许可。

## 6. 32 行和 256 行：数学可压缩，不等于已有持续 owner

S10 `prepare_finite_material` 要求 training、retention 均非空、总数至多 32，并绑定此 owner 的真实 pre-send rows、当前 Replay、完整 source cut、固定 parent/profile 和 target 语义。因此当前单次训练至多 31 行。它不是一个“只保留最后 31 行”的实现；下面的窗口反例不归咎于当前代码。

S05–S07 的 moments 是 unit-weight SUM，含完整 parent 和逐行 ID/content commitment。`merge` 要求同 parent/context、无重复 ID，合并后不超过 256；`subtract` 要求精确已承认子集，全部移除返回 None。该数值对象没有序列化、许可颁发、任意权重、衰减或持续跨代次 owner。S09 的原 cold material 另外验证每组 1..256 的训练/保持观察，不能把它与 worker 的总 32 上限混为一条门。

于是应区分三个命题：

- 每轮只接收至多 31 个新训练观察，**仍可能**在新协议中把充分统计量累计到任意有限 \(T\)。小批量接收上限本身不否定在线学习。
- 只在每次最多 31/256 行的局部数据上重拟合、重置 prior 或丢弃旧信息，**不能**继承上文全历史目标的证明。
- 固定维矩阵的数学存储不随 \(T\) 增长，不代表许可、来源去重、撤回索引、崩溃恢复证据也能无条件丢弃。当前真实 stats 还保留逐行身份，且有显式总行数限制。

### 6.1 固定窗口可有线性 regret：一个手推反例

取标量 \(x_t=1\)、固定 \(\lambda>0,W_0=0\)。标签周期性地连续 \(m\) 次为 \(+1\)，再连续 \(m\) 次为 \(-1\)。某假设算法每轮只用前 \(m\) 个标签拟合，而不是累计全历史。

忽略有限 warm-up 后，在一个正块的第 \(j\) 步，\(j=0,\dots,m-1\)，预测为

\[
q_j={-m+2j\over m+\lambda}.
\]

负块对称。它的平均损失恰为

\[
1+{2\over m+\lambda}+{m^2+2\over3(m+\lambda)^2}>1,
\]

而固定比较器 0 每轮损失为 1。\(m=31,\lambda=1\) 的每轮差为 \(385/1024\)，所以 regret 随 \(T\) 线性增长。这些预测原本就在 \([-1,1]\)，额外 clip 不能修复被丢弃历史导致的问题。

若需要 one-hot 版本，把标签映成 \((1,0),(0,1)\)，使用固定 prior \((1/2,1/2)\)，每个残差为原标量的 \(\pm1/2\)。预测仍在 simplex 内，固定比较器为均匀向量；每轮差变为 \(385/2048>0\)。这是**手算的假设窗口算法**，没有当作项目 fixture 或已观测原生失败。

### 6.2 分 epoch 重新开始也要付费

若每个 epoch 独立重置，最多只能把每段界相加，包括每段自己的先验代价和 logdet。固定长度 epoch 的数量随 \(T\) 线性增长，这样得到的上界一般不再是 \(o(T)\)。不能只展示一段的小 regret，随后把所有 epoch 的行数相加宣布全程 no-regret。

有界整数也不能被称为无限历史。原 i128 Gram 的每项在最坏 generic Q24 域至多 \(2^{54}\)，256 项的原界为 \(2^{62}\)。把行上限改大必须重核所有矩阵、证书、长度、历史与序列化范围；单个 Gram 的理论余量不证明整个旧 profile 可安全无界扩展。

## 7. 为什么仍不能直接接成 DAgger 的保证

DAgger 的 reduction 需要在实际学生/混合策略访问的状态上取得指定专家标签，并由相应损失序列上的 no-regret 学习器产生策略序列；最终保证涉及选出的策略或特定混合，不是最后一次接受的 artifact。有限样本还涉及采样误差。固定 31 行选择不自动等于全部访问数据的聚合。[P3]

还有一个容易遗漏的轮次差异：单样本 VAW 在看到 \(x_t\) 后调整预测，且逐标签更新。把它直接插入一个多步 rollout，策略可能在 rollout 内改变；原 DAgger 以一批轨迹作为一个在线轮次时，策略/数据分布和归一化必须重新对应。不能只因为两者都有“online”一词就连接定理。

一个有建设性的数学接口是：第 \(i\) 个 rollout 固定旧参数/预测规则，取得 \(m_i\) 个已授权标签后才一次更新。令每轮损失为该批的**平均**平方损失。用

\[
X_i={1\over\sqrt{m_i}}[x_{i1}^\top;\ldots;x_{im_i}^\top],\quad
Y_i={1\over\sqrt{m_i}}[y_{i1}^\top;\ldots;y_{im_i}^\top]
\]

形成累计平均损失目标。\(H_i=X_iP_{i-1}X_i^\top\)、\(E_i=Y_i-X_iW_{i-1}\)，则

\[
\Delta J_i=\operatorname{tr}[E_i^\top(I+H_i)^{-1}E_i].
\]

若每个真实输出投影到同一有限直径 \(K\)，本轮平均损失 \(L_i\le D_K^2\)。令 \(r_i=\operatorname{tr}H_i\)，则

\[
\Delta J_i\ge {\|E_i\|_F^2\over1+r_i}\ge {L_i\over1+r_i},\quad
L_i-\Delta J_i\le D_K^2{r_i\over1+r_i}
\le D_K^2\log\det(I+H_i).
\]

这给一个严格的**固定特征、批平均损失、线性比较器**的累计界，兼容每个 rollout 结束后再学习的时序。每批 \(m_i\le31\) 不妨碍数学上持续累积。但当前 unit-weight API 没有任意 \(1/m_i\) 权重协议，也没有这份累计 owner。将它提升成 DAgger 还必须核同一个策略类/比较器、执行策略与评分函数、专家/状态访问、混合及采样条件；本段没有声称所有这些条件已满足。

One-hot 平方损失也不是工具任务效用。若实际决策严格是同一分数向量的 argmax，预测错误至少需对正确 one-hot 有 \(1/2\) 的平方误差，因此可用“错误数至多二倍平方损失”的局部 surrogate 上界；abstention、工具失败、权限拒绝和其他 utility 仍须单独定义。该换算不产生相对最佳任务策略的 regret。

## 8. 特征变换、函数空间正则与持续生长

### 8.1 可逆坐标变换能够精确搬运，不能重置为另一 prior

本报告的方向约定是 \(x'=T^\top x\)、\(W'=T^{-1}W\)，其中 \(T\) 固定且可逆。要保持目标、预测和 leverage，必须同时搬运

\[
\Lambda'=T^\top\Lambda T,\quad A'=T^\top A T,\quad
B'=T^\top B,\quad P'=T^{-1}PT^{-\top},\quad W_0'=T^{-1}W_0.
\]

由此 \(W'^\top x'=W^\top x\)、\(h'=h\)，行列式比也相同。非正交变换后仍强行用旧 \(\lambda I\) 一般改变比较器惩罚。这里是精确实数命题；Q24 编码、范围和舍入不保证可精确搬运。

### 8.2 函数空间惩罚并非同一个固定 ridge prior

前份函数空间生长报告使用 \(\|D-G\|^2+\lambda\|G\|^2\)、\(G=ZW\)。在参数坐标中惩罚矩阵是 \(\lambda Z^\top Z\)，随所用数据和子空间变化，并可能奇异。它不是此处预先固定的正定 \(\Lambda\)。其重复特征不获额外训练目标收益的性质，不能让其直接继承式 (5)；反过来也不能用参数 ridge 的坐标敏感性否定那个不同目标。

### 8.3 增列需要旧样本上的新信息

新增特征 \(u\) 后，需要历史交叉项 \(Z^\top u\)、\(u^\top u\)、\(u^\top Y\)。旧 \(Z^\top Z,Z^\top Y\) 通常不能决定它们。新特征若依赖原文本/工具状态，必须保有可合法重读的真实输入并重新计算；旧 digest 不可逆，不是新增特征的数值来源。

可以另立一个有限最大维 \(P\) 的协议：特征出生之前该坐标明确记 0、出生后才有值，固定 prior 从开始就在这 \(P\) 维定义。上面的 pathwise 证明可以用于这条**出生时间掩码后的特征序列**。比较器因此不是“新特征从过去一直可用”的函数，不能用该界给回溯收益背书。当前固定宽度/encoder digest 的 ABI 也不允许默默采用这种掩码语义。

### 8.4 删除、遗忘与撤回改变比较问题

对保留的完整 moments，删除已知样本贡献在数学上可做，但删除后的目标不再是式 (1) 的“只增加一个样本”序列。过去已经产生的预测损失不会被删除操作抹掉。变化后的 regret 需要指定新的比较序列/迁移代价，或者结束旧 epoch。

删除特征也不是简单省掉一个参数就保持旧目标：老的交叉矩阵仍影响其余参数；舍弃整个历史坐标会改变比较类。若只在未来把该特征置零，保留旧完整状态，又是不同于删除历史列的协议。持续生长/剪枝可以有用，但必须声明比较器和历史处理，不可把固定维定理当万能证书。

S07 的 `subtract` 已明确：数值减法不等于撤回授权、持久化删除或已发布模型失效。真实撤回后必须经过现有许可与采用门；回写一个新的 Gram hash 不足以完成它。[S05–S07]

## 9. Q24 与安全拒绝对 regret 的影响

上述等式按精确实数计算。原 S01 推理在 i128 中累积整数乘积，整体除 \(2^{24}\) 向零截断，随后做输出范围/不确定度检查；S02 的求解是 FP64，之后系数 round 到 Q24、检查参数/改变量并新建 generation。原 S04 的 residual/condition 是数值诊断，不是逐位实数等式。

若理想输出为 \(q_t\)，真实已发输出为 \(q_t+e_t\)，则精确损失差为

\[
\|y_t-q_t-e_t\|^2-\|y_t-q_t\|^2
=2e_t^\top(q_t-y_t)+\|e_t\|^2.
\]

若另证 \(\|q_t-y_t\|\le D\)、\(\|e_t\|\le\varepsilon_t\)，可在累计界上加

\[
\sum_t(2D\varepsilon_t+\varepsilon_t^2). \tag{10}
\]

固定非零误差上限只给 \(O(T\varepsilon)\)，不是同一实数 \(O(\log T)\) 界。原 solver 的一次拟合残差、最终目标差证书也不自动证明持续递推误差的可加界。

一个有限条件性例子：若真实特征在 \([0,1]\)、同一个理想仿射参数仅发生不超过半 tick 的系数舍入且没有参数/输出拒绝，\(p=65\) 时每输出的系数量化误差至多 \(65/(2Q)\)，最后一次 Q24 向零截断另小于 \(1/Q\)，合为 \(33.5/Q\)，\(Q=2^{24}\)。这**不包含** FP64 求解/递推误差、特征变化和 VAW 分母误差，也不保证原参数门可通过；不是当前 worker 的全字节误差证书。

此外，S08 retention 可拒绝候选、保留原 artifact；S11 权限变化或执行未知也可停止。若实际仍用旧模型预测，必须按那个模型的真实分数计损失。不得把理论上想更新的分数计入 regret、把失败轮次从分母中消失，或者把 Unknown 当成“没有执行”。这些拒绝是正确的安全行为，但数学协议必须承认由此与理想更新序列产生的差异。

## 10. 可实施的最小闭环与验收项目

不建议在没有真实 caller 时新增一个“online certificate” JSON facade。应先选一个完整协议，再接现有真实边界。

| 实际边界 | 可复用部分 | 必须新增/明确的内容 |
|---|---|---|
| S10 `prepare_finite_material` / `read_current_sources` | 私有 pre-target rows、真实 target、Replay/source/current cut、完整 profile | 一轮/一批的确定次序；标签取得之前的预测 identity；持续统计与来源集合如何绑定 |
| S11 `prepare` / `start` | 同 journal/witness、bounded slot、独立 reader、真实 ModelUpdate verifier | 新累计状态的 durable owner 和 CAS 前驱；状态与已发预测的共同序号；未知执行只原 key 对账 |
| S05–S07 moments | 精确 Q48 数据代数、无重复行的内容绑定、一次加 prior 思路 | 独立累计 profile；固定先验与部署 generation 分开；行数、撤回、数值范围、恢复的预算合同 |
| S01 `CellHeadV1::evaluate` | 现有仿射 Q24 行内核与实际输出拒绝 | 若选 VAW，须真实持有 \(P\) 的读出 caller；若选 clipped ridge，须显式投影与 action/abstain 语义，不能只变 tags |
| S08 retention / candidate | 对真实量化 candidate 的保持门、失败历史不重 fit | 接受/拒绝造成的实际预测偏差如何计入理论账；不能为了 regret 删除保持门 |
| 实际工具与监督 owner | 现有权限、typed 执行结果和教师来源界 | local task 保留/Unknown 与真实 exit 判定必须沿实际 owner；不从 generic success 或模型输出推成功 |

一次最小可审实现应具有以下验收，而不是只展示矩阵更新函数：

1. **固定协议身份**：明确 encoder/特征坐标、标签来源及 action 次序、损失缩放、\(W_0,\Lambda\)、VAW 或 ordinary-projection、数值舍入和拒绝规则。两者不得共享同一个旧 profile 名字。
2. **真实预测先于标签**：实际 caller 保存第 \(t\) 个输入、统计前驱、发出分数/决策、执行/标签结果。输出历史不能后补成看过标签的预测。
3. **累计更新原子边界**：当前 source/model 权限重读、去重、一次状态推进与 journal 绑定；失败和 Unknown 保留原请求，重开不从观测 JSON 铸造新 feature capability 或新许可。
4. **成本覆盖完整链**：分别记录编码、教师/工具、矩阵、诊断、保持、序列化与恢复，既给数值 payload 也给 retained provenance 预算。不把矩阵的常量空间当系统总常量空间。
5. **数学 oracle 独立**：未来原生对照应比较实际逐轮分数、累计损失、完整目标和 logdet；应包含 raw-ridge 反例、窗口反例、量化/拒绝、重复/撤回、崩溃后同一序号。这里只是验收建议，未新增或运行这些测试。
6. **策略收益另验**：固定训练标签上的 regret 与独立 paired utility/保持/采用是不同门。仍通过既有 evaluator、source authority 和采用合同；不改变经济、共识、奖励或签发者。

若选择最接近当前仿射 artifact 的方向，可先做**固定 encoder、固定先验、明确投影、累计批平均平方损失**的独立在线 owner；它有上文可审的目标和时序。VAW 则需要额外的实际 matrix readout 协议。两条路线均是可落实的候选设计，本报告未选择性地把 source-only 的接口草图称为已经运行。

## 11. 结果可说到哪里

这里得到的是一条明确的正面能力：低维固定 readout 可在不用 encoder BP 的条件下，按每轮 \(O(p^2+pk)\) 核心更新，与指定固定线性比较器建立累计损失关系。它也精确指出了不能省掉的工作：实际预测协议、累计状态 owner、数值误差、来源与当前许可、保持拒绝，以及学生访问状态上的真实标签。

它没有证明：当前 32 行 adapter 已经 no-regret；Cell 自主增生/删除保持同一定理；量化实现与实数递推逐字等价；teacher 行为就是任务效用；最后一次模型必然更好；总训练时间胜过 BP；或这些更新已获得 Chain/生产采用权。

## 来源与精确阅读范围

- **P1** Vladimir Vovk, *Competitive On-line Linear Regression*, NeurIPS 1997 proceedings，官方 [PDF](https://papers.nips.cc/paper_files/paper/1997/file/30c8e1ca872524fbf7ea5c519ca397ee-Paper.pdf)。本次读算法、比较器与 ridge 区别的正文；PDF 公式抽取部分缺失，截图只返回占位结果，未据此声称图像全文阅读。详见 `PRIMARY_READ_SCOPE.json`。
- **P2** Katy S. Azoury, Manfred K. Warmuth, *Relative Loss Bounds for On-line Density Estimation with the Exponential Family of Distributions*, Machine Learning 43 (2001)，作者保全 [PDF](https://mwarmuth.bitbucket.io/pubs/J47.pdf)。本次具体读 §4.1.4 / Theorem 4.6，§5.4 / Theorem 5.6 及相关更新推导；未声称全文 36 页逐段审完。
- **P3** Stéphane Ross, Geoffrey Gordon, Drew Bagnell, *A Reduction of Imitation Learning and Structured Prediction to No-Regret Online Learning*, AISTATS 2011，PMLR 官方 [PDF](https://proceedings.mlr.press/v15/ross11a/ross11a.pdf)。本次重读 Algorithm 3.1、§3 与 §4.1–4.2 所需条件；不重跑旧实验。
- **S01–S11**：`SOURCE_READ_SCOPE.json` 与 `source-readback/` 的本轮逐字文件。本报告中的源码结论只覆盖该明确集合。
- 相关数学前件：同任务下 `function-space-circuit-growth-v1/FUNCTION_SPACE_GROWTH_V2.zh-CN.md` 与独立 V2 审查；`passive-to-online-policy-identifiability-v1/PASSIVE_TO_ONLINE_POLICY.zh-CN.md`。本次不改变原结果，不重复原有限检查。
