# 独立审查：Torch 风险目标训练 pilot

审查日期：2026-12-21。范围：torch_objective.py、train_pilot.py、test_torch_objective.py、TRAINING_PROTOCOL.md、package_pilot.py。仅新增本文；未修改现有源码、执行资格测试或启动训练。以下文件行号对应本次冻结快照。

## 结论与证据状态

在所审 v2 中，未发现阻断当前 K4 pilot 的共享 p/R 梯度、符号、critic 串梯度或 LOO 实现错误。需要限定的是目标比较、随机种子、greedy 含义和 optimizer 证据。源码审查不替代运行产物验证。

用户最新运行回报：v2 已完成 9 fits × 60 = 540 updates，3 项 Torch 测试通过；v1 因 K1 接口冲突在训练前失败，其记录保留。本文采纳这些信息作为“用户提供的运行回报”，未独立读取 ROG 的完整 RESULT、QUALIFICATION、journal 和 checkpoint 结果包，因此不将它们写成独立复验通过。

## 已独立核对的冻结身份

- 本地 cloud_pilot_v2.py 的 SHA-256 与指定值完全一致：876ddfae5deb74de53b654dfa72af900595c5c752d78c36893151bd2eeb828fa。
- 仅在内存中读取内嵌 ZIP；逐成员验证 INPUT_MANIFEST 的长度和 SHA-256。包内 torch_objective.py、train_pilot.py、test_torch_objective.py、risk.py 与当前文件逐字相同；当前协议 hash 与包内记录相同；当前 package_pilot.py 的 RUNNER 模板重建出相同冻结 source。
- 为核对真实梯度与初始化，额外只读包内固定 model.py，SHA-256 为 a03e34fd752d09268cf530a80f60b82b0b8708f0c124023fa389468254cd8891。未执行该模块，也未解压写入新文件。
- 冻结数据含 512 个唯一 id，x 为 [512,128]，target 为 [512,64] 且范围 [0,1]，label 范围 0…9；均有限。“原始 1078 行中的前 512 行”由打包代码的切片及原始文件摘要说明，未另取原始 1078 行文件逐项对比。
- v1→v2 包内只改变 torch_objective.py 及成员清单：允许 K1，并在 K1 使用零 LOO baseline。K4 分支、训练循环、测试文件、输入和初始权重未改变。
- 当前 candidate 未提供可用 Git 元数据；未独立验证 manifest 中的 Git 提交链。这里核验的是冻结字节身份，不是 ROG 执行进程身份。

## 核心实现：已确认事项

| 检查 | 代码证据与结论 |
| --- | --- |
| 共享 p/R 梯度 | torch_objective.py:42、:43、:49：selected_reward 与 selected_log_mass 都保留梯度。:44 的 reward/critic detach 只切断权重计算路径；没有切断 actor 的两项梯度。全枚举目标也直接使用可微 mass/reward。固定 model.py:89、:109、:138 显示 encoder 同时影响概率、controller 特征和图像 reward，不能漏掉任一路径。 |
| Critic 隔离与更新顺序 | Critic 只读原始 observed x；权重/score/LOO 系数由 detached exponent 构成，critic loss 的 reward 已 detach。train_pilot.py:78、:84、:88 在同一参数快照计算两项梯度，再一次 optimizer.step；没有先用同批数据更新 critic 再重算 actor 权重。两个负号符合最小化负目标。 |
| 抽样及 K1 | torch_objective.py:41 有放回独立抽样，baseline 在单个输入的 K 个样本内计算；K1 取零 baseline。test_torch_objective.py:36 的测试用同一参数生成 p 和 R，对 K1/K2/K4 穷举抽样期望并比较 actor/critic 梯度；这是合适的局部回归覆盖，但测试结果依赖实际资格记录。 |
| CPU 重置与批次配对 | 固定 model.py:35 明确复制 NumPy 初始数组，因此 CPU 参数更新不会污染下一 fit 的保留初值。train_pilot.py:58 为每个 seed 预生成 60×32 批次，并在三臂复用；轨迹采样使用独立 generator。固定模型没有 Dropout/BatchNorm。 |
| 概率与 payoff 范围 | 固定 model.py:128 的终端质量由归一化 token 概率和合法 controller 概率组合，总质量守恒。结合已读 target 范围、sigmoid 图像和最大路径成本 14496，净 reward 位于 [-0.07248,1]，critic 的输出范围与本 pilot 相容。helper 本身不校验任意外部 mass；此结论依赖当前固定模型。 |

## 必须限定的比较与报告结论

### 1. Selected OCE 不是有限 critic 下的“同一 CE 仅换采样器”

train_pilot.py:77、:81 分别优化 selected OCE、精确 CE5、精确 affine。有限 critic 引入逐输入、随训练变化的 CE 梯度缩放，同时还有 K4 方差和 critic 联合优化。因此 selected OCE 与 exact CE 的差异不能只归因于 Monte Carlo 噪声，也不能据此判定 OCE 梯度实现错误。

用户报告 critic_gap≈0.27159；evaluate 在 train_pilot.py:37、:38 确实按完整 law 计算 CE5 减 OCE 下界。该 gap 不接近零，不能将本次 OCE 视为已校准的 CE 实现。平均 gap 无法恢复各输入的 critic 高估/低估方向或梯度尺度分布；后续诊断应区分 critic−CE 的符号、每输入 gap 和梯度尺度。

Adam 的尺度适应不消除这个问题。它至多在严格条件下抵消统一、固定的整体缩放；这里缩放随输入和时间改变，会改变批次梯度方向与历史矩。即使 oracle critic 使抽样梯度对 CE 无偏，随机梯度经 Adam 的非线性变换后，也不等于精确 CE 梯度的 Adam 更新。这是优化器与估计器的比较边界，不是新证明或运行失败结论。

### 2. Journal 的 loss 不可跨臂直接比较

train_pilot.py:79、:92：OCE 记录 actor surrogate 加 critic loss；另两臂记录负精确效用。OCE actor surrogate 的数值不是 OCE 下界值。这三种 loss 不能放在同一标尺排名，也不能把 OCE journal 曲线称为 CE 学习曲线。可共同比较的是 evaluate 输出的同一训练集 CE0/CE5；当前代码只提供 initial/final 共同指标，没有逐步共同 CE 或 critic-gap 曲线。

### 3. Seed 口径需要限定 critic 初始化

TRAINING_PROTOCOL.md:5 中“seeds 不改变 initialization”仅适用于保留的 generator/controller。train_pilot.py:60、:63 每个 seed 新建 critic，torch_objective.py:30 的第一层沿用随机初始化；只把最后一层权重置零、bias 固定。初始 critic 输出虽然相同，隐藏表示并不相同。OCE 的 seed 变化同时包含批次、路径抽样和 critic 隐藏层初始化；三 seed 不能当成独立数据集，也不是三个独立 generator 初值实验。

### 4. Greedy 指 controller，不是整条生成轨迹确定化

固定 model.py:117 只把 controller 动作改为 argmax；draft 的 p0、text refinement 的 pt/pit 仍是概率分布，terminal_mass 继续对生成 token 求和。因此 greedy_ce0 与 greedy_ce5 可以不同，不能将其不相等作为 bug。报告应写“greedy-controller law”，不得套用完全确定轨迹下 CE 与 gamma 无关的结论。

### 5. Optimizer 证据不足以支持逐步恢复或分组更新声明

train_pilot.py:68、:84、:88 明确配置 Adam、执行 backward 和 step，并检查梯度/参数有限。但 :86 允许零梯度；parameter_digest(:15) 是整体模型参数摘要，不包含 critic。:97 至 :100 导出参数数组，没有 optimizer.state_dict、Adam moments/step 状态、RNG state、批次序列或逐组梯度/更新范数。

完整 journal、前后摘要和 checkpoint 可以支持计数及整体参数变化；若需确认 generator/controller 各自改变，可对现有初末数组逐组比较。不能仅凭整体摘要证明每组均发生非零更新，也不能把权重 checkpoint 宣称为可恢复 Adam 的训练 checkpoint。缺失的历史 optimizer state 不能由终点权重补造。这不否定用户报告的 540 次更新，但限制其独立审计与恢复范围。

package_pilot.py:132 的结果包携带训练产物与 JSON，不含完整冻结源码或协议正文；需在同一证据记录保留/引用冻结 v2 source、outer manifest 和原协议。协议首尝 Colab，实际 ROG CPU 的环境转移应另作运行说明，保留原冻结协议与 v1 失败身份。

## 用户提供的 v2 汇总：允许的读法

以下数值未由本审查独立读取结果包；均为同一 512 训练输入上的汇总，不是验证/测试表现。

| 臂 | mean CE5 | 相对 affine 的 CE5 差值 |
| --- | ---: | ---: |
| affine | 0.6271447107 | 0 |
| exact entropic | 0.6349833518 | +0.0078386411 |
| selected OCE | 0.6238263755 | -0.0033183352 |

在所报告汇总下 exact 的 CE5 最高，OCE 未超过 affine；不能隐去该不利结果。用户另报 exact 的 CE0 差值 -0.0021352，最终表须明确差值基准；本文不补造 CE0 绝对值、逐 seed 差值或显著性结论。CE5 改善伴随所报告 CE0 下降，不构成全面占优。

## 独立冻结 follow-up 的解释条件（不实现）

1. **Oracle c=exactCE.detach、K4。** 每个当前模型/输入的 oracle 值应来自同一完整 law、同一 reward/cost 和 gamma5，并在 selected draw 前确定。它可去除 critic 逼近误差，用于观察采样估计器与 Adam 的影响；不能要求其有限步参数轨迹等于 exact CE arm。依然枚举完整图，不能据此声称稀疏执行或加速。
2. **先 200 步 critic MSE 校准，再 K4 OCE。** 应冻结 generator/controller，仅用原训练子集的 exact CE 监督 critic，并明确随后是否继续训练 critic，以及 MSE→OCE 时是否保留 critic 的 Adam moments。Generator/controller 的初值和 optimizer 初态须保持原对照口径。校准只针对初始模型，不能保证模型更新后 critic 仍准确。
3. **额外成本单列。** MSE 臂增加 exact-CE 标签计算/缓存及 200 次 critic 更新；oracle 臂使用完整 law 的额外信息。分别记录预计算、warm-up、60 步主训练和诊断评估的成本。可按相同 generator/controller 更新数比较，不能称相同总训练预算，不能从路径 MAC 收费推断训练开销。
4. **保持配对但分开 RNG。** 后续仍使用预先确定的三套主训练批次；warm-up 不应消耗或改动主训练 batch/trajectory RNG。critic 初始化与 warm-up RNG 的设定单独记录。新运行预先约定 optimizer/RNG 证据导出，不能追补为 v2 已有证据。
5. **研究身份分开。** 这是观察 v2 gap 后提出、随后独立冻结的机制消融。保留全部 v2 和 follow-up 结果、身份与不利 trade-off；不得挑新结果替换 v2 或将后续假设追写成 v2 预注册内容。

## 交付前尚需主 agent 绑定的运行证据

- 将同一 v2 source 身份关联到实际 ROG 运行记录、3 项成功资格结果、9 个唯一 seed/arm、每 fit 60 条成功 step 记录，以及合计 540 的 RESULT/journal 对账。
- 核对 9 份 generator、9 份 actor、3 份 critic 导出与 initial/final 指标、参数摘要一致，并记录实际 device/Torch 版本；未保存 Adam state 的限制须保留。
- 结论限于训练子集上的有限机制 pilot：全部三臂使用 BP；没有验证/测试泛化证据，没有稀疏 forward 或速度优势证据。上述限制不构成当前已报告完成的 v2 目标实现错误。

唯一新增路径：research/ndu_portfolio_risk_20261221/REVIEW_TRAINING_ZH.md。
