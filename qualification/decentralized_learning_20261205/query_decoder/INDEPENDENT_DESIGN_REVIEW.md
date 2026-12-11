# Query decoder 独立设计与实际代码审查

审查范围：独立 query decoder 新实验的同一组封存源码。首次完整读取来自 ROG 的
`/home/qian-qi/hepta-circuit-continuation-67ad8f/query_decoder`，最终执行位置可为本地
`/tmp/hepta-continuation-67ad8f/query_decoder`；实际执行目录必须匹配本文审读 SHA、独立 review 和完整固定输入。
本审查在 fit 和新评估之前完成，未运行训练或评估，未修改实验源码。

## 审核结论

**在本文限定的范围内，实际代码具备执行条件，未发现影响目标函数、数据流或候选选择正确性的阻塞级错误。** 本实验检验固定随机 HCSN 的 sink 表征能否受益于显式 query 和 query 交互读出；它不检验学习隐藏权重、学习拓扑、多用户扩展或 foundation model。

先前 Circuit B 图选择实验已执行，但尚未发布的源码与 NPZ 在平台运行环境重建时丢失。当前不能对其逐候选损失、封印或 fresh prediction 作独立重放。本次是新的可审查实验，不恢复、伪造或继承第一轮封印。本审查依据本次真实文件，不把第一轮主执行者报告的汇总值当作已独立验证的证据。

## 审读身份

初始代码、协议、wrapper 与输入 manifest 已从远端完整读取并保存审读快照；读取不是多文件原子快照。主脚本最终版本又在本地完整读取并核验 SHA-256，与已审远端版本 669e7305 的差异仅为导入 platform 并保存 platform/machine 两项。协议最终版本也经本地完整核对，唯一新增改动是按实际 receipt 记录执行 host/runtime，不预断与前轮的关系。未重新启动状态未知的远端同步任务。fit 必须在匹配下表 SHA、本审查和全部输入摘要的实际执行目录进行，无需等待另一台主机同步。执行前后源摘要检查负责检测运行期间的变化。

| 文件 | 审读 SHA-256 |
|---|---|
| query_decoder.py | 94686d588feb9f282f5f1501d890bd3e5aae4bc75a5425722f73ce94cf8ea565 |
| PROTOCOL.md | 2486fddeb281fbb0c2a0448fa40fb848358fe3d5ca14ed6a753473f82ecabf76 |
| run_bounded.py | 47db78ad2a7910d1882ba7a6b3b93341f9823e8d235c241a19f6221e5f7ee522 |
| UPSTREAM_INPUTS.json | d6ffac8c169b627f3190f0ac8185749ccf70a4c3ccd10cfab119472ba52c054d |

上游固定提交为 `951e6f06b6b5a0595a3714df7767426f8e71c546`。实际代码对 manifest 的 Git blob 身份 `2c1622fd47a905f406c5dc0ab8422bfb805ddcdb`、提交号及 120 个文件计数显式断言，然后校验全部声明 SHA-256。fit 和 evaluate 均先检查研究源/输入源，再导入后端。此前“先导入后检查”和未断言 manifest 身份的草稿问题已改正。

已完整读取并核对 manifest 中以下七个实际导入的本地 Python 文件；没有发现未入 manifest 的本地源码依赖：

- deployment_precision/backend.py；
- dynamic_network/model.py 与 experiment.py；
- dynamic_flux_qualification/study.py；
- hx_reset_bridge/study.py；
- native_source/contract-edit/contract_edit.py；
- native_source/theory/he_xiong_reference.py。

导入链最终构造固定解析算子几何，其中包含固定参数的数值求根；它不使用任务训练标签，不是隐藏权重训练。NumPy、SciPy 和 Python 属于记录版本的外部运行库，并非七个固定源码的组成部分。

## 输入、状态与通信隔离

实际 `forward` 先复制参数，再逐元素置零外部输入权重：仅 Cell 0 接收 A/其脉冲 mask，Cell 1 接收 B/其脉冲 mask，Cell 7 接收 Q。其它 Cell 没有外部输入。矩阵约定是 `mask[receiver, sender]`，用 `np.repeat(mask, 3, axis=1)` 对 recurrent 的发送者三列分组，方向正确。

四个图的跨 Cell 边数分别为 0、56、16、49；所有对角反馈保留。cut_b 清除的是 B 发送者的整列并恢复其自身反馈，因此不存在经其它 Cell 传播的 B 信息。局部状态更新和批次前向没有跨 episode 混合，backend 每次前向从固定初始状态开始。

后端确实计算全部 Cell 的特征，但研究函数只返回 `features[:,21:24]`。原全局 readout 被设置为零，其结果没有进入递归或新读出；不存在通过全局 head 获取 A/B 的旁路。训练与评估都调用同一原始 FP32 后端，而不是只在输出端做 FP32 cast。

Q 取自 `x[:,-1,4]`，也就是 sink 在第 39 步当前收到的本地 query。它并非目标的符号，也不是输出来源标签。生成器在步骤 30--39 持续提供 Q，因此不需要额外跨时记忆。协议如实声明 query-aware 解码器增加一个局部输入接口。

五次八样本干预检查要求 cut_b/no_cross 对 B 翻转保持 sink bits 不变，no_cross 对 A 翻转也不变。这是实现的回归诊断。不存在路径的结论还由输入 mask、发送者列 mask 和局部状态更新的结构共同保证；不能只凭这八个样本宣布普遍独立。

## 四种读出的数学关系

令原始 sink 三特征为 h，训练集统计得到 z=(h-c)/s，其中 s 每维至少为 1e-6，c/s 存 FP32。令 Q 取 -1 或 +1。

| 读出 | 设计列 | 受惩罚系数 |
|---|---|---|
| affine4 | z 的三列，常数 1 | 三个 signal slopes |
| query5 | z 的三列，Q，1 | 三个 signal slopes |
| gated8 | z 的三列，Qz 的三列，Q，1 | 六个 signal slopes |
| gated8_centered | Q 选择的四列 affine block，共八列 | 两组各三个 signal slopes |

在实数精确算术中，affine4 的函数族包含于 query5，后者包含于 gated8。gated8 可写成
`f(z,Q)=phi(z)^T u + Q*phi(z)^T v`，其中 `phi=(z0,z1,z2,1)`。
这等价于两个 query 条件 affine heads。按 branch 做中心化的 gated8_centered 具有相同的实数 affine-per-query 函数族，因为每个 branch 的尺度均非零。

两个八参数版本没有相同的正则化几何：变换 u/v 为 branch 系数会改变平方范数；另加 branch normalization 后还会进一步改变系数尺度。即便使用相同 lambda，也不能将它们的差异仅归因于数值条件数。Q 为正负的两个截距均不受惩罚，这与实际 penalty 数组和协议一致。

四个 family 的每个 lambda 都使用同一个明确目标：
`(1/n)||D w-y||^2 + lambda * sum_j(penalty_j*w_j^2)`。
n=128。代码追加 `sqrt(n*lambda*penalty)` 对角矩阵及零目标；所以该 FP64 增广最小二乘与声明目标等价。intercept/Q-intercept 的 penalty 为零，正确。非零 lambda 下零惩罚行的存在不改变目标。

求解使用 FP64 GELSD、相对 cutoff 为 FP64 epsilon，然后保存 w64 和部署 w32。SVD 给出对应有限维线性目标的数值解；FP32 投影与舍入后的部署 head 不应被称为精确实数最优解。lambda=0 时的函数族嵌套只保证精确最小训练投影损失不增，不保证有限精度验证或 fresh MSE 不增。

每种 decoder 都恰好八次全局拟合，按整体验证 MSE 选第一个最小值。并没有对两个 branch 各选独立 lambda；因此不会把 16 次 branch 搜索误算成 8 次。branch-normalizer 只用该 branch 的训练行，query 属于已给定输入，未使用验证或 fresh 统计。

## 信息下界

令 A、B 独立均匀分布于 [-1,1]，Q 独立且两个符号等概率，Y 在 Q<0 时为 A、Q>0 时为 B。固定模型、图、拟合 head 可以依赖旧训练/验证数据，但必须与当前 fresh episode 独立。

对 cut_b，扩大 sink 的可用信息，甚至给予精确的 A、Q 与所有独立随机量，仍无法看到当前 B。平方损失的条件方差分解给出：
`E[(Y-f)^2] >= P(Q>0)*Var(B) = (1/2)*(1/3) = 1/6`。

对 no_cross，当前 A 和 B 都不可见，即使知道 Q，也有总体风险至少 1/3。显式 query 和门控不会改变这两个下界，因为证明中的 oracle 已拥有 Q。幅值乘 1.5 后风险下界乘 2.25，分别为 3/8 和 3/4。

这些是总体期望，不是有限 1024 行样本的拒绝阈值。条件切片应同时检查 Q<0 与 Q>0；只报告总体平均可能掩盖其中一类任务退化。没有路径是信息必要条件；有路径本身不保证固定随机状态和三维 sink 表征保存了可用信息，也不保证该信息在线性或门控读出空间内。

## 候选、fresh 与可复核性

原始 NPZ 只解码 train/validation 数组；整个文件被散列不等于使用其中 test labels。旧 validation 是开发集，不能另称为独立新样本。

所有 48 个最终组合（3 seed × 4 graph × 4 decoder）的八组权重、奇异值/rank、验证预测与损失都保存。每个 graph 的训练/验证 sink 特征、Q 和 y 独立保存。normalizer 不随 lambda 改变，因此每个 candidate 中保存一组 normalizer 足以重算全部网格。无需重新拟合即可核验 384 个 candidate 的 FP32 验证 MSE、48 个 argmin 和最终 head 的训练 MSE。

fit 输出以 CANDIDATES_SEAL 绑定，包括 SOURCE_SEAL。evaluate 在独立进程校验源和候选摘要后，先写 fresh-access marker，再产生新 ID/OOD 数据。新 seeds 为 131601/131603/131609 和 141601/141603/141609，每个 split 1024 行。图没有数据依赖的再次选择，评估路径没有调用 fit_head。

每个 fresh 组合保存 sink、Q、目标、FP32 预测、逐行平方误差，并额外保存基于相同 FP32 design 的 precast FP64 head 诊断。后者不是另选出的部署模型。整体/条件 MSE 与 decoder-minus-affine 的配对差可以独立从保存数组重算。三 template 的结果不代表大量独立训练复现；区间仅按协议解释为 template 内描述性正态近似。

执行日志和 EXECUTION_RECEIPT 在候选封印后才最终完成，不属于其原始文件集合；发布时应另为包含日志/收据/fresh 的完整交付物生成摘要或 Git 身份。不要事后修改原 SOURCE_SEAL、候选或协议。

## 资源与解释边界

按实际循环，fit 应记录 39 次前向、2424 个 forward episodes、384 次 task head fits：

`3 * (5*8 + 4*(128+64)) = 2424`；
`3 * 4 * 4 * 8 = 384`。

fresh 应记录 24 次前向、24576 个 forward episodes、零 task head fits。每个进程还有一个固定 4×4 数值库初始化 SVD；它不读取任务数据，应理解为 warmup，而非任务 head fit。整体进程计时包括该 warmup 和源/输入散列；外层还包括 Python imports。

线程环境与两个数值库初始化后的 Linux thread count 均有检查。150 秒内部墙钟、180 秒 CPU 与外层 180 秒墙钟约束适合这个小规模工作。源码未调用 GPU、付费 API、外部训练进程或修改隐藏权重。普通 graph mask 仍使用相同形状的 dense GEMM，不构成真实稀疏网络吞吐测试。

本实验没有 BP 训练对照，不能从“梯度调用为零”推出优于 BP 的全流程训练时间。它也不测试自动形成组织、跨用户训练、teacher trajectory 学习、PoUW 验证或多模型能力融合。若 gated8 改善 fresh 风险，只能说明所测固定表征在扩大 query 条件读出后更可用；不能自动推断隐藏表征本身学习成功或拓扑自发形成。

## 独立后验审查计划

运行后读取封存原始数组，不重新拟合。逐项复算 384 个网格验证损失、48 个选择、48 个训练损失、96 个 fresh 条件、72 组配对差；校验文件摘要、dtype、normalizer、Q 来源和原图 mask。必要时只对少量 episode 独立重放前向以排除保存特征与实际部署脱节。结果审查另写文件，不修改本预执行审查。
