# 从 Hepta encoder 到全模态 NDU 控制：明确原目标和可实现对象

## 研究结论

把多模态输入映射成生成过程的初态，再以递归 NDU 优化生成、精炼、停止和资源分配，在数学上可以构成一致的随机控制问题。其价值在于把整个生成过程的后果和计算费用放入同一动态目标。它不自动提供 Merton 问题的解析投资比例，也不自动成为比现有生成训练更强的基础模型。

当前已有真实 encoder、400 维 Hepta 状态、实际四种硬输出、固定收益的 CE 梯度链、native C0 的独立连续诊断梯度资格和若干精确支配证明。它们使实现可以逐段连接，但不能把“两种物理驱动”“四种输出头”“四种独立资源控制”当作同一对象。

本文是设计与数学语义，不报告新的生成或训练实验。实际数据结论来自已保存的独立结果。

## 一、初态必须保存哪些信息

输入为 \(o=(o_T,o_I,o_A,o_V)\)，附带模态缺失 mask、用户请求、输出格式和预算。encoder 可以定义

\[
s_0=I_\phi(E_\phi(o),\mathrm{mask},\mathrm{request},b_0).
\]

这里的 \(s_0\) 不能只是一份用于评分的固定向量。若后续控制会改变输出，它必须包含生成器实际使用的 latent、Hepta 完整状态、解码阶段、已生成的内容、剩余预算和影响后续信息的 memory/belief。针对同一个输入，两个具有相同控制状态的历史必须有相同的合法未来控制集合及条件生成律，才可以对这个状态应用 Bellman 递推。

现有 400 维状态与 learned initial mixture/readout 是这一接口的一部分。编码器输出不能替代所有 carry；只在若干隐藏状态同值的输入上通过测试，也不证明状态压缩对自然任务充分。

## 二、控制变量是实际生成操作

定义动作 \(a\) 时应指明它实际改变什么：文字 token 的生成或修订、图像 latent 的步数或分辨率、音频声学状态、视频帧与时间一致性状态、跨模态融合、以及 Emit/Stop。每个动作必须进入真实 forward operator，而不是只在候选输出的分数上改变权重。

一种一般连续模型为

\[
ds_t=b_\theta(s_t,a_t)dt+\Sigma_\theta(s_t,a_t)dW_t,
\qquad db_t^{\rm budget}=-c(s_t,a_t)dt.
\]

Hepta 的 first-passage/reset 还需要其真实跳变或边界条件。强制 reset 应按原物理算子给定状态转移；可选择的 reset/修复则是 impulse action。不能把连续扩散方程写在文档中，却只在执行时计算固定一次的解码向量。

对本任务最自然的 portfolio 是生成与计算资源组合：\(a\in\mathbb R_+^4\) 或离散模态操作表，另有跨模态动作与停止。其预算可以是测得的时间、能耗、显存或稳定的操作单位。所有费用应有唯一计费位置；原硬收益已经包含的路径费用，不能在后向值中重复扣除。

### 当前仓库中应区分的三层

| 已读实现 | 实际对象 | 尚不能由它推出的能力 |
|---|---|---|
| `continuous_allocation_20261225/allocation_study.py` | 两段各 16 tick，在两个 held-input actuator 间选连续份额；另有五种固定份额训练臂 | 四种自然模态的独立物理资源分配 |
| 已执行的 actor72 硬生成 | 同一输入的真实状态树产生文字、图片、声音、视频；控制为 Emit 和两种既定物理分支 | 四模态连续预算控制已完成 |
| 主仓 `modality_portfolio.rs` | 接收外部值、扣预设 MAC、等待 refinement/emission 确认 | 模块自身求解 Bellman 或执行神经生成器 |

此前连续份额实验已经有两 seed 的完整研究，不能通过再造同一个小实验把它计成新的全模态能力。此次重新读取的三份原源码与说明，均按固定提交的原 Git blob 和源码清单逐字核对。

## 三、NDU 的后向定义与训练目标

在停止时刻 \(\tau\) 输出实际内容 \(y_\tau=D_\theta(s_\tau)\)。给定用户偏好 \(p\)，终值是可观察、可校准的联合质量 \(g(y_\tau,p)\)。递归效用可写为

\[
Y_t=g(y_\tau,p)+\int_t^\tau
 f_\psi(r,s_r,a_r,Y_r,Z_r)dr-\int_t^\tau Z_r\,dW_r.
\]

实际生成存在跳变时，还应加入相应的补偿跳过程及效用参数。这里的 \(f\) 决定风险、延续和偏好，而不是任意把一个局部分数命名为 NDU。费用可以写入 \(f\) 或预算状态/终值，但必须与执行账本一致。

若状态模型适定、控制紧、驱动在所用可达域满足适当的连续性、Lipschitz/单调性条件，并且具备比较与动态规划条件，则平滑情形的继续区域方程为

\[
\partial_t V+\sup_{a\in A(s)}\left\{
b_\theta\!\cdot\!\nabla V+
\tfrac12\operatorname{tr}(\Sigma_\theta\Sigma_\theta^\top\nabla^2V)
+f_\psi(t,s,a,V,\Sigma_\theta^\top\nabla V)
\right\}=0.
\]

有停止与自主 impulse 时，加上 \(g-V\) 和 \(\mathcal MV-V\) 的 obstacle；没有足够光滑性时，应使用相应的弱/viscosity 语义。这里只说明满足这些前提时的结构，不把尚未验证的全规模网络与数值器列作该定理的实例。

跨输入的整体训练可以再用明确的单调聚合 \(\mathcal A\) 定义 \(J=\mathcal A_o(Y_0(o))\)，并加入条件生成分布的拟合与一致性项。内层生成风险、外层输入群体风险、训练样本损失是三个不同对象。尤其是逐模态质量或 worst-modality 项，不能单独保证语义分布覆盖、条件保真和多样性；需要相应训练信号与未见输入评估。

## 四、何时真正出现 Merton 式内部最优份额

关键不在于给四个权重起投资组合的名字，而在于 Hamiltonian 随实际控制的结构。

**命题：若控制单纯形上的 Hamiltonian 对份额是仿射的，则至少存在一个顶点最优解。**

证明：若 \(a=\sum_m a_m e_m\)，\(\sum a_m=1\)，则 \(H(a)=\sum_m a_m H(e_m)\le\max_mH(e_m)\)。所以某个顶点达到最大值。存在并列最优时可混合，但没有得到独特的内部组合。

这直接适用于一种常见误设：若各模态按独立 clock 运行，漂移和二次变差均随 clock rate 线性增长，运行成本也线性，且驱动的控制依赖保持这一结构，则 Bellman 控制常退化为选择单个模态。仅添加 softmax 或人为 floor 会强制混合，不能证明这种混合有物理收益。本次实际 oracle 已量化固定 floor 的额外费用。

要得到有意义的内部资源组合，需要可测的收益递减、并行成本曲率、共享随机驱动的协方差、跨模态互补或明确的服务约束。例如局部 Hamiltonian 确实具有

\[
H(a)=g^\top a-\tfrac12a^\top K a,
\quad a\ge0,\quad w^\top a\le B,
\]

且 \(K\) 在可行方向上正定时，KKT 条件在正份额坐标上为

\[
(Ka)_m=g_m-\lambda w_m,
\]

在零份额坐标上为 \(g_m-(Ka)_m\le\lambda w_m\)。这才具有 Merton 式边际收益/风险平衡。这里的 \(g,K\) 必须来自实际 forward 模型、后向值导数与成本，而不是用几个固定候选评分的相关系数冒充生成过程的协方差。

### 一个能严格导出该形式的局部模型

设控制在当前状态的漂移为 \(b_0+\sum_m a_m b_m\)，随机项为 \(\Sigma(a)=\sum_m a_m B_m\)，运行成本为 \(c_0+c_1^\top a+\tfrac12a^\top C a\)，递归驱动中的风险项为 \(-\tfrac\gamma2\|Z\|^2\)。所有矩阵在该状态固定，\(C\) 对称半正定、\(\gamma\ge0\)。将它们代入上述 HJB，去掉与控制无关的项后，确实得到二次 Hamiltonian，其中

\[
g_m=b_m^\top\nabla V-(c_1)_m,
\qquad
K_{mn}=C_{mn}+\gamma(B_m^\top\nabla V)^\top(B_n^\top\nabla V)
-\operatorname{tr}(B_mB_n^\top\nabla^2V).
\]

若 \(V\) 在所用状态方向上凹，则最后一项形成半正定矩阵：对任意 \(u\)，令 \(B_u=\sum_m u_mB_m\)，有 \(-\operatorname{tr}(B_uB_u^\top\nabla^2V)\ge0\)。因此在额外满足可行方向上严格正定的条件时，受约束 KKT 解唯一；边界零份额仍由不等式决定。此处只是给出一个可验证的结构条件，尚未证明自然生成模型的价值函数凹。

这个推导也说明，采用独立模态时钟 \(\sqrt{a_m}\,B_m dW_m\) 会改变结论：独立增量的二次变差对 \(a_m\) 线性；若其余控制依赖也线性，就回到上面的顶点命题。应当从实际生成随机律选择模型，不能为了获得漂亮的内部比例而把两种不同的随机律混用。

## 五、硬输出训练需要明确优化的函数

真实文本 argmax、量化和 codec 常使输出分数对连续参数分段常数。对其连续前激活求出非零梯度，不等于对硬输出质量求出了有效改进方向。

可以采用以下有清晰对象的路线：训练条件生成分布并用 likelihood/score-function 传播终值；对完整效用函数做声明的平滑期望优化；或者在固定可行集内直接构造能跨越硬分类边界的共享参数更新。当前正在实现最后一条中的有界文字头提案，再通过真实硬输出与 fresh C0 验收。

若采用参数扰动，必须区分

\[
J_\sigma(v)=\mathbb E_\epsilon[J(\theta(v+\sigma\epsilon))]
\]

和“先把输出分布混合、再计算递归效用”。NDU 非线性使二者通常不同。对于有界可测的完整 \(J\)、高斯扰动和合法全域参数化，score 公式给出平滑目标的梯度；但有限样本 CE 比率、嵌套 BSDE 近似和数据依赖采样会增加各自的偏差或误差，不能一概称为原硬目标的无偏梯度。盒约束也必须通过合法参数化或正确的截断律处理。

共享 encoder、Hepta dynamics、readout、head、actor 和 NDU 驱动同时可训练时，完整导数要覆盖所有依赖。当前 actor72 消费链刻意固定物理状态和生成头，证明的是该条件子问题的梯度接口；它不代替全参数硬训练。

## 六、HIA 的具体作用

HIA 有用的地方是把固定算子、状态布局、ABI、预算和实际执行接起来，使已验证的优化行为能被 Runtime 调用。它不能仅凭语言形式证明效用定义正确、生成能力提高、数值误差合格或全程序更快。

目前可实际推进的接入顺序为：真实类型合同和 artifact 解析；精确区分 TIAV 与 MP1 的 TAIV 顺序；调用已限定的数值入口并保留原返回；再逐个把热点数值算子移到 HIA，并对同语义输入、输出、导数和费用作比较。整数控制路径通过，不等于 400 维浮点动力学、四模态生成头或 GPU 训练已经全部 HIA 原生。

代码优化应保留观察到的硬输出、NDU 与预算语义。对不改变这些语义的机器计划做比较，才能把 HIA 性能改善与模型方法改善分开测量。

## 七、下一步的原目标验收

最近的实验已经把主要风险从“actor 能否反传”转移到“生成器能否产生值得付费的内容改善”。先完成共享文字头跨硬边界和 fresh NDU 的闭环；随后扩展真实模态操作，使用全部成本的强静态对照、固定部署控制和未参与提案选择的输入。只有这些结果支持时，才应扩大模型和训练预算。

要宣布全模态最优 portfolio 的原目标闭合，至少要同时有：充分的合法控制状态；可执行的四模态/跨模态生成动作；同一个声明的递归效用；明确的全参数训练和推理策略；在所声明策略类中的数值求解保证；以及对强静态的同预算未见输入收益。当前结果没有把这些未完成项合并成“全部完成”。

## 固定源码与本轮证据

- [连续物理份额源码](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/a1c91a2a82cdc5f0dd1a816dab9b10aba1303f4c/experiments/multimodal_output_portfolio/continuous_allocation_20261225/allocation_study.py)
- [连续份额研究数学说明](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/a1c91a2a82cdc5f0dd1a816dab9b10aba1303f4c/experiments/multimodal_output_portfolio/continuous_allocation_20261225/PROJECTED_STUDY_ZH.md)
- [固定 main 的 MP1 owner](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/26eb2d635916be55600fdd1c47cc4d07d24e2805/codex-rs/hepta-ndu/src/modality_portfolio.rs)
- [本轮实际进度与原件](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/a1c91a2a82cdc5f0dd1a816dab9b10aba1303f4c/experiments/multimodal_output_portfolio/PROGRESS_449_ZH.md)

本文的仿射顶点命题与 KKT 推导为直接数学推导；硬输出上界与实际执行结论由对应保全原件支持。最新 main `e97eadd...` 的单提交信息已观察到，尚未把这一次单提交读取冒称为对所有中间提交的重新全仓审计。
