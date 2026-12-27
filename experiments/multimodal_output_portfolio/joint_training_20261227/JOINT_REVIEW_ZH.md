# F64 联合训练的完整梯度与独立审查

## 审查范围

只读检查 `reverse_array.py`、`joint_model.py`、`execution.py`、`train_joint.py` 和 `PROTOCOL.json`，不修改被审实现。模型数值资格由独立的 `qualify_joint.py` 执行；具体源摘要、误差与运行时间以 `JOINT_INDEPENDENT_REVIEW.json` 为准。只读取原训练数据：前四行用于有限分支与梯度资格，前 32 行用于一次 forward/backward 性能测量。另对最终 runner 执行一次故意缺失输入的失败回执核验；它在数据加载前结束。未读取历史评价数组或新 MNIST 数组。

资格 fixture 保留 checkpoint 1103 的真实生成器，将 controller 按 sorted `p/` keys 用固定 RNG 2026122703 的 `N(0, 0.005)` 系数替换。这使 soft 动作避免在旧大系数下饱和，并检查有效梯度；它是数值资格扰动，不是新增训练、候选搜索或性能改善证据。生成器 14180 个实际使用参数与 controller 4040 个参数共 18220 个标量、22 个数组块。

## 完整路径的联合训练目标与导数

令 $x_r$ 为固定训练输入，$r=1,\ldots,N$，$\omega$ 为 320 个完整离散终端分支之一。统一参数 $\theta$ 包含 encoder、两个初始输出 head、两个 refiner 与三组 controller head。$P_\theta(\omega\mid x_r)$ 是实际 soft 策略和生成器共同诱导的完整路径概率；$q_\theta(x_r,\omega)$ 是离线终端联合质量。定义净效用、root 指数矩和 CE：

$$
\begin{aligned}
R_\theta(x_r,\omega)&=q_\theta(x_r,\omega)-\lambda C(\omega),\\
M(\theta)&=\frac1N\sum_{r=1}^{N}\sum_\omega P_\theta(\omega\mid x_r)\exp[-\eta R_\theta(x_r,\omega)],\\
J(\theta)&=-\eta^{-1}\log M(\theta),\qquad \eta=2,\quad\lambda=5\times10^{-6}.
\end{aligned}
$$

模型固定 token/action 支持和架构。对每个枚举分支，token 正确性指标是常数，图像质量通过连续生成状态变化；tanh、sigmoid、softmax 和线性层对有限实数参数可微。有限求和允许逐项求导，不需要将一个采样的离散 token 当可微连续变量：

$$
\boxed{\nabla_\theta M=
\frac1N\sum_{r,\omega}e^{-\eta R_\theta}
\left[\nabla_\theta P_\theta-\eta P_\theta\nabla_\theta R_\theta\right].}
$$

第一项是完整概率律导数，包括生成器 token 概率、root/child 动作概率及它们对可见状态特征的依赖；第二项是固定分支上的连续质量导数。encoder 初始状态、文本 logits、图像及 refiner 同时可能进入两项，不能将状态或概率缓存为与参数无关的常量。`detach_law=True` 正是删除第一项的负对照，并非此目标的完整梯度。

当数学上的 $P_\theta>0$ 时，定义风险倾斜后的联合权重：

$$
\widetilde\mu_\theta(r,\omega)=
\frac{P_\theta(\omega\mid x_r)e^{-\eta R_\theta(x_r,\omega)}}{N M(\theta)}.
$$

它们之和为一，较低净效用路径获得更大的指数权重。链式法则给出：

$$
\boxed{\nabla_\theta J=
\mathbb E_{\widetilde\mu_\theta}
\left[\nabla_\theta R_\theta-\eta^{-1}\nabla_\theta\log P_\theta\right]
=-\frac{\nabla_\theta M}{\eta M}.}
$$

这不是在一个固定外生收益分布上求图像梯度：参数还在改变倾斜所依据的路径概率。实现直接对有限和求导，避免对浮点下溢为零的概率计算 `log P`。正概率条件和上述等式属于实数数学模型；F64 实现只获得已记录容差下的数值资格。

### 固定路径成本仍然影响梯度

固定架构下，给定 $\omega$ 后 $C(\omega)$ 是常数，所以 $\nabla R_\theta=\nabla q_\theta$。这不意味着费用无梯度效应：它保留在 $e^{-\eta R_\theta}$ 中，并随 $\nabla P_\theta$ 改变策略选择。对于 RN 对照：

$$
\nabla\mathbb E[R_\theta]
=\frac1N\sum_{r,\omega}
\left[P_\theta\nabla q_\theta+(q_\theta-\lambda C)\nabla P_\theta\right].
$$

其中成本贡献为 $-\lambda\sum C\nabla P/N$。只因固定分支上的 $\nabla C=0$ 就丢弃成本，是错误的。改变网络宽度、refiner 数量或硬件成本模型不属于此固定架构导数，需要另行定义可行控制与成本合同。

### Minibatch 估计与训练选择

令 $m_\theta(x)=\sum_\omega P_\theta e^{-\eta R_\theta}$。对固定的 $\theta$，如果从训练总体独立于参数选择地均匀抽取大小 $b$ 的 minibatch，则 $\widehat M=b^{-1}\sum_{x\in B}m_\theta(x)$ 满足 $\mathbb E[\widehat M]=M$，其解析梯度亦为 $\nabla M$ 的无偏估计。每个输入的有限分支在这里完整求和，输入抽样仍然存在。

一般 $\mathbb E[-\log\widehat M/\eta]\ne-\log M/\eta$；由 $-\log$ 的凸性，左边不小于右边。相应的随机梯度比值 $-\nabla\widehat M/(\eta\widehat M)$ 也通常有偏。因此 runner 优化 minibatch 的 **平均 moment**，并在 epoch 结束后对全部 1078 输入求同一个总体 moment，再计算 root CE 和选择候选；没有把 minibatch CE 或逐输入 CE 平均当作全局 CE。

上述无偏命题有条件：runner 实际采用每 epoch 随机排列、批间持续更新参数的 random reshuffling。某个固定参数下的均匀批次具有无偏性，但后续当前参数依赖此前已见批次，不能进一步声称每一步在给定优化历史后仍是完整总体梯度的条件无偏估计。Adam 也是自适应非线性更新；这些事实不阻止其作为预注册优化器使用，但不提供全局收敛或风险最优保证。

两个 arm 分别最小化 $M$ 与 $-\mathbb E[R]$。最小化完整训练 $M$ 与最大化完整训练 $J$ 的最优解集合相同；梯度尺度不同，采用 Adam、裁剪和有限步数后不能把两者训练轨迹视为等价。每个 arm 从初值及八个 epoch 端点中按自身完整训练目标选候选；这保证相应的经验目标不会因候选选择而劣于初值，不保证 RN arm 的 root CE 不下降，也不保证新输入改善。

### Reverse 模式仍然是反向传播

`reverse_array.py` 构造 DAG，再按反向拓扑次序累加 Jacobian 转置与上游梯度，这是普通 reverse-mode 自动微分，也是本前馈网络的反向传播。此研究改变的是目标、完整分支边缘化和可执行的控制/费用定义，没有替代反向传播，没有证明新的信用分配算法复杂度优势。完整枚举在 320 叶可行，长文本或多模态长轨迹的分支数会迅速增长；本实现没有解决该扩展问题。

## 代码与数学结论

完整终端律有 STOP 10 叶、T 100 叶、TI 100 叶、I 10 叶、IT 100 叶，总计 320。每条概率乘积包含初始 token 概率、root 动作概率、适用的后继 token 条件概率以及 child 动作概率。五条路线的概率和在实数算术中为一；没有将 token 和图像边缘分布独立相乘。

after-T 的状态轴明确为 `[input, old_token_i, new_token_j, feature]`。`root_context[:,None,:,:]` 广播使特征中的 one-hot 指向 **j**，而 `pt[:,:,None,:]` 保留给定初始 **i** 的新 text 分布；`banked` 使用倒数第二轴 j 的系数。TI 的 I-refiner 只见 h、j、原图像，因而复用 `image_i[j]` 合法。IT 使用初始 i 所决定的改进图像和之后采样的最终 token j；质量中的图像误差依 i、token 正确性依 j。三种索引不能互换。

反向图同时保留三条梯度路径：生成概率随参数的变化、controller 特征随生成器的变化、连续图像质量随参数的变化。token 正确性是固定枚举分支上的指标，类别概率的导数通过完整分布进入，无须也没有对 sampled token 作虚构的 pathwise 微分。`detach_law=True` 是显式负对照；正常默认不 detach。参数初始化未纳入原 checkpoint 中未用于此生成前向的旧 actor 两层，这符合声明的 14180 个生成参数范围，不应称原文件全部 15735 个参数都被训练。

`negative_net` 通过 `quality - fee * expected_macs` 保留动作分布变化产生的成本梯度；`moment` 在每个终端分支先对含全部费用的效用取指数再求期望。五条路径成本分别为 5992、9292、14220、11020、14220，包含每次实际访问的 root/child head；预算 18000。未发现漏计 child STOP 或 root STOP 的 head 费用。

部署实现按相同温度 0.05 **随机执行** root/child 动作，因此这里没有将 soft 训练策略直接变成 hard argmax 的语义替换。真实 rollout 只执行选中的 refiner，接口不接收 target/label；离线完整树不能算作推理时免费 oracle。F64 参数运算与原 F32 输入边界明确分开，这不是原 F32 ABI 的逐位复现。

`Array` 的广播、归约、共享 bank、共享线性层与 DAG 反向累加规则在本模型所用形状下符合链式法则。资格不证明这些原语对其所有可能 API 参数组合都正确。特别是这里不求浮点舍入函数或离散 sampler 的导数，而是求以 F64 数值实现的实数公式导数。

## 独立资格设计

参考前向使用固定原 `numpy_model.py` 的逐状态生成原语和独立标量 `math.fsum` head/质量聚合，不调用 `joint_model.forward_graph`、`terminal_law` 或反向 tape 来构造期望答案。逐行比较全部 320 叶的概率与质量，再强制真实 rollout 执行每一条路线和 token 序列，共 1280 条路径，比较终端像素、token、route、累计概率及 MAC。

两个目标各对 22 个参数数组执行一个固定 Rademacher 方向差分和一个最大梯度坐标差分，共 88 项。有限差分使用独立标量前向，步长固定 `1e-5`，并记录逐项解析值、差分值和误差。方向核验覆盖全部参数块，不是对全部 18220 个标量的穷举证明。另运行一次 detach-law 负对照，确认其遗漏的梯度可观测且 controller 梯度归零。

路径数值容差 `2e-12`，导数容差 `3e-7 + 3e-5 * max(abs(numeric), abs(analytic))`。batched BLAS/einsum 与单状态运算可能存在舍入差异，所有结果只声称指定容差下的有限资格，不声称逐位等价。脚本在开始与结束检查被审源码摘要一致；输出目标若已存在则拒绝覆盖。

此次执行全部通过，耗时 78.59 秒（本地单线程 NumPy 2.3.5）。完整图与独立枚举的最大概率误差为 `8.33e-17`，质量和 moment 误差为 `1.11e-16`；1280 条实际路径的像素误差为零、路径概率最大误差为 `2.78e-17`，token、route 与 MAC 全部匹配。88 项导数核验的最大绝对误差为 `1.93e-10`；detach-law 梯度差的 L2 范数为 `1.973724986`。一次 batch32 的完整前向加反向用时 `0.1103` 秒；它是分片规划参考，不是云机器延迟保证或训练完成证明。

独立审查未发现当前声明模型中的阻断缺陷，可进入冻结后的真实训练实验。该结论只绑定 JSON 中列出的三个源码 SHA256；后续源码或数值 profile 改变时应重新判断资格范围。

## 训练 runner 与预注册协议审查

本节静态审查绑定 `train_joint.py` SHA256 `fa1b1b25960b7b3a95a700b899c1fd2cdebbe83b096871ce9da15a6258eecdaa` 与 `PROTOCOL.json` SHA256 `798b6d4e1b11dc8a128a1157c136cb95a4ba31718a447a741955416a90a41a8b`。本审查没有在预注册发布前启动真实权重训练。

| 项目 | 审查结果 |
| --- | --- |
| 初始参数 | 两 arm 分别复制同一 `initial_parameters`，各自将 Adam 一、二阶状态置零；不会接着另一 arm 的权重训练 |
| 输入顺序 | 各 arm 重建相同 `SeedSequence([2026122704, seed])`，每 epoch 同一排列；结束时比较全部八个 order identity |
| 更新预算 | 固定 1078 行、batch32、末批22行，每 epoch34次更新，共8epoch、272次更新与8624次训练输入访问/arm |
| Adam | `beta1=.9,beta2=.999,epsilon=1e-8`，正确一、二阶 bias correction；generator LR `.001`、controller LR `.0002`；weight decay 为零 |
| 裁剪 | 同一全参数梯度 L2 上限5；两目标导致不同梯度大小及裁剪频次是实验结果，逐 batch 保留，不能称两者实际轨迹相同 |
| 候选与选择 | 初始化为 epoch0 最优候选，之后仅八个 epoch 端点；moment arm 最小化全训练 moment，RN arm 最小化全训练 negative net；差值未超过 `1e-12` 保留较早候选 |
| 选择总体 | `evaluate_training` 逐批计算完整叶律，再拼接全部行后平均；不按 batch 数等权平均，不用 minibatch loss 选候选 |
| 数据边界 | 只读取原 train NPZ、指定 checkpoint 和原 policy JSON，先验证全部文件摘要；源码没有 validation/test/MNIST 数组读取或下载路径 |
| 失败与增量证据 | 创建全新输出目录后，身份/协议/输入加载/初始评价/训练/seal/manifest 位于异常处理内；每完成 batch、epoch 即追加并关闭 progress JSONL；失败回执含 phase、completed_arms 与源摘要 |
| 候选封存 | 成功 seal 记录源码、训练数组身份、初始/两训练候选文件摘要、环境与更新数量；`new_dataset_read_authorized=False`，不能据此自动打开新数据门槛 |
| 计时 | arm 计时从函数入口开始，包含其初始全训练评价；seal 的整体时间记录到 seal 写入前。文件写入/manifest 后续时间不包含在该字段，不能把它当完整作业结束时间 |

本轮确实发现并关闭过一个实现缺口：早版 runner 将身份、输入加载和初始全训练评价放在 `try` 之外，且失败前已完成的 batch/epoch 历史仅在内存中。主审修正为上述覆盖范围和增量日志。随后又把计时移到入口，避免遗漏初始评价；算法与更新预算未改。

对最终 SHA 的独立缺失输入调用已确认：`FileNotFoundError` 在 `load_training` 阶段被记录，`completed_arms=[]`、`new_dataset_parsed=false`；没有执行数据加载或训练。回执保存在审查交付目录 `qualification_missing_input_final/FAILED_RUN.json`，包含与本节相同的最终源码摘要。它只验证这一失败分支；输出目录无法创建、进程被 SIGKILL 或底层存储无法写入等情形不能由 Python 异常回执作普遍保证，仍依赖执行平台的作业记录。若任务存在 `FAILED_RUN.json`，应按失败任务保留，不能仅凭残留的部分候选文件将其记为成功。

协议预先固定三个 checkpoint、全部两 arm 和新数据的完整10000行评价；共同比较族总计21项，其中联合训练9项、R2十二项。两个 arm 的新 F64/soft profile 相同，直接比较支持此实例内的目标实验。与 `original_RN_dynamic_F32` 的比较同时涉及精度、soft/hard 语义和权重变化，只能作为整体系统比较。协议明确 Hoeffding 推断需要额外 IID 图像行假设，并没有宣称 handwriting writer 独立或无条件95%覆盖。

最终 runner/protocol 静态审查通过，已发现的失败记录缺口完成修复。此结论不表示三 seed 训练已经运行、完成或提高了新数据质量；这些只能由冻结后的真实作业回执、候选 seal 与评价产物确认。

## 对后续训练结论的限制

这份审查验证实现中的联合分布、成本、梯度与有限路径语义，不证明优化器必然改进新数据，也不产生训练候选。moment 与 negative_net 两 arm 必须保持相同初始参数、批次、更新次数、学习率和停止规则，才能将观察到的差异解释为该实验内的目标差异。旧 F32/hard 策略与新 F64/soft 策略同时改变数值和动作语义，应另列对比，不能仅归因于 NDU。

新参数还需在训练完成后封存，并对最终候选执行实际路径资格与有限值/概率/成本检查。训练超时、数值失败、缺少 seed 或评价分片必须保留并报告。自然四模态、一般递归 NDU、encoder 状态充分性和 HIA 编译语义均不由本小型 F64 资格自动闭合。
