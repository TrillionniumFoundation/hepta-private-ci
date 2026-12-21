# 风险一致 critic 预训练方案：独立审阅

审阅日期：2026-12-21。范围仅限有限轨迹 entropic/OCE 目标与实验可比性；未运行训练，未修改代码或原 review。
**结论：所提目标符号正确，且精确等于冻结模型的 population OCE gap；可以作为事后提出、执行前独立冻结的机制对照。它不保证 200 步优化成功，也不保证后续 CE5 改善。**
本次读取现有 MSE follow-up、原 selected-OCE helper 与训练入口；新 gap 实现及其运行结果尚未核验。下文的实验参数来自待冻结方案，不能写成已完成结果。

## 1. 与固定模型 population OCE 的精确关系

固定输入 \(x\)，令完整有限 law \(p(\cdot\mid x)\) 归一化，净奖励 \(R\) 有限，模型及成本定义均冻结，\(\gamma=5\)。
定义 \(V=-\log\mathbb E_p e^{-5R}/5\)，\(L(c)=c+(1-\mathbb E_p e^{-5(R-c)})/5\)，\(\delta=c-V\)。则
\[
\mathbb E_p e^{-5(R-c)}=e^{5(c-V)},\qquad V-L(c)=\frac{e^{5\delta}-1-5\delta}{5}=g(\delta).
\]
所以固定 \(V\) 时，最小化 \(g(c-V)\) 与最大化 population OCE 的 critic 目标完全一致，二者仅差与 critic 无关的常数。
\[
\partial_c g=e^{5(c-V)}-1,\qquad \partial_c^2g=5e^{5(c-V)}>0,\qquad
\nabla_\psi g=(e^{5(c_\psi-V)}-1)\nabla_\psi c_\psi=-\nabla_\psi L.
\]
标量 \(c\) 上严格凸、非负，唯一极小值为 \(c=V\)、gap 为零；高估时下降方向降低 \(c\)，低估时提高 \(c\)。
网络参数 \(\psi\) 上一般非凸；参数对称、受限函数类及饱和均可能影响优化。严格凸性不推出唯一参数解、200 步收敛或所有输入标签可同时拟合。
MSE 与 gap 在可实现的逐输入理想情形下都以 \(c=V\) 为最优值；改变目标是对齐有限训练下的误差度量，不能说 MSE 的理想点态最优值错误。
实际均匀输入 mini-batch 的均值梯度无偏估计这 512 条输入的经验平均 gap 梯度；轨迹期望是 exact 的，输入抽样仍有噪声。
这里是每个输入先求条件 CE5，再平均 gap；先混合输入 law 再求一次 CE5 不等价。对训练输入的精确性不代表对外部输入分布的保证。
实现应最小化 mean((expm1(5*delta)-5*delta)/5)，delta=c-V，V 为冻结数值标签；不要换符号、漏线性项或 detach 整个 delta。

## 2. MSE 降低而 OCE gap 升高的具体反例

令 \(R=V=0.5\) 确定，\(\gamma=5\)。下表为同一个目标、同一个输入上的精确计算：

| critic \(c\) | \(\delta\) | MSE \(\delta^2\) | \(g(\delta)=V-L(c)\) | \(L(c)\) |
| --- | ---: | ---: | ---: | ---: |
| 0.1 | -0.4 | 0.16 | \((e^{-2}+1)/5=0.2270670566\) | 0.2729329434 |
| 0.8 | 0.3 | 0.09 | \((e^{1.5}-2.5)/5=0.3963378141\) | 0.1036621859 |

MSE 从 0.16 降至 0.09，但 gap 上升约 0.1692707574；指数目标对高估和低估不对称。
此例否定“MSE 下降必然使 gap 下降”，并不证明任何给定 MSE 优化轨迹一定失败，也不证明 gap 预训练必定改善模型训练。

## 3. 与原 MSE warmup 配对的必要条件

现有 [followup_pilot.py][S1] 的 calibrate 已使用 no_grad 下的完整随机 law CE5 标签、seed+20000 的 200×32 批次及 Adam 1e-3；run 在预训练后新建联合 Adam，未沿用 warmup 的 moments。
同文件 run 使用 seed 的 60×32 主批次，并以 seed+10000 单独初始化 K4 sampling RNG；这与拟议配对方式一致。
新方案若要称“仅改变预训练目标”，须逐 seed 保留以下量：

- 相同 first512 输入及顺序、生成/控制初始权重、critic 全部初始参数、原奖励及成本定义、exact CE5 标签；仅相同初始 critic 输出不够，隐藏层参数也须相同。
- 三 seed 固定为 4103/5207/6301；warmup 批次完整匹配 seed+20000、200 步、batch32；Adam lr1e-3、其他超参及数值精度一致。
- 标签由冻结初始模型的随机完整 law 得到并 detach；不能换成 greedy law、K4 标签或随 critic 更新重算的其他目标。
- 丢弃 warmup Adam，后续恢复原联合 Adam 的全新状态及原学习率、60 步、K4、有放回抽样、相同主批次和独立 sampling RNG；warmup 不消耗主训练 RNG。
- 同 sampling RNG 种子匹配的是随机流设计；模型 law 一旦分歧，不保证实际抽中的轨迹索引一直相同。

现有 calibrate 的 initial_batch_mse 与 final_full_subset_mse 对应不同评估集合，不能直接据此判断全 512 条 MSE 降低。
新实验应分 seed 报告 warmup 前后同 512 条、同一冻结标签下的 mean gap 与 MSE；最终联合阶段再用当时模型的 exact CE5 计算 gap。
网络输出范围和有限优化使“换目标”与“达到正确 critic”不同；warmup 后模型开始更新，标签随之漂移，初始 gap 改善不保证最终 gap 改善。
按输入变化的 critic 误差会改变 actor 梯度权重；Adam 不保证抵消这些变化，也不会消除 K4 噪声。相同学习率不是相同有效步幅。

## 4. 同批 actor/critic 联合求导的前提

[torch_objective.py][S2] 的 selected_oce_losses 与 [train_pilot.py][S3]、现有 follow-up 的联合循环满足下列结构；新方案应保持：

- 同一步使用更新前同一 \((\theta_t,\psi_t)\)；K4 样本来自该时刻的 p.detach()，且条件于当前输入和参数有放回独立抽样。
- actor 的指数权重、score 权重和 leave-one-out baseline 全部停止梯度；所选 reward 与 log p 保留对模型参数的梯度，包括 p/R 共享参数的两条路径。
- critic 分支仅通过 \(c_\psi(x)\) 求导，reward.detach()；独立 critic 不共享模型参数或可求导模型编码路径。
- 两侧梯度全部计算完成后才 step；现有合并 loss、一次 backward、一次 joint Adam step 满足要求，两个 optimizer 也须先完成全部反向再更新。
- 允许同一个 batch、同一组 K4 样本训练两侧；两侧梯度可相关。不能先用这组样本更新 critic，再重算 actor 权重并套用固定 critic 的无偏性论证。
- warmup 的梯度、Adam moments 不可混入联合首步；现有联合入口 zero_grad(set_to_none=True) 和新建 optimizer 已提供相应参照。

## 5. 证据口径与成本

这是看到 v2、oracle 和 MSE follow-up 结果后提出的新假设；可称“事后提出、执行前冻结的独立 follow-up”，不能称原实验预注册；同 512 条训练输入也没有提供独立验证数据。
冻结应在本轮执行前完成并保留版本身份、全部 seed 和历史结果；本轮失败也须报告，不能替换旧 MSE 结果或挑最好 seed。
每 seed 为 60 次联合更新，另有 200 次 critic-only、512 条完整 law 标签计算及 6400 次 critic 回归输入处理；三 seed 计划共 180 次联合更新加 600 次 critic-only。
与无 warmup 的 v2 或 oracle 对照，只匹配 model 更新数，不匹配总训练成本；还需计入标签生成、诊断和实际耗时。与旧 MSE 对照匹配更新/输入次数，但平方与指数损失的实际成本也不必完全相同。
全流程仍完整枚举 graph，全部训练分支使用 BP；仅支持小模型、这 512 个训练输入上的机制诊断，不支持稀疏执行、部署加速、泛化或全局最优性结论。
已有 oracle 资格测试针对 selected-OCE 的期望梯度，并未自动覆盖本轮 gap warmup 实现；本审阅也未执行新的测试或训练。

## 6. 高风险点及审阅边界

目标的数学定义没有发现关键错误；最需防止的是 delta/损失符号错误、V 或 actor 系数错误穿透梯度、先 step 后用同样本重算权重，以及把点态凸性当作网络收敛保证。
解释风险是把初始校准成功当作最终 CE5 保证、把匹配 model 更新数写成同总成本，以及把事后冻结写成原始预注册。
新实现、冻结包身份和运行结果仍待主工作区核验；本次仅完成数学与现有参照源码的独立审阅，不为尚未执行的结果背书。
并发边界：写后检查发现 package_followup.py 哈希在审阅期间改变；本次未写该文件，未核验新版本打包行为。训练入口、OCE helper 与原 review 仍与读取快照一致；冻结包身份以主工作区最终 manifest 为准。

### 本次源码证据

[S1]: sandbox:/workspace/scratch/988f44533aa1/candidate/research/ndu_portfolio_risk_20261221/followup_pilot.py
[S2]: sandbox:/workspace/scratch/988f44533aa1/candidate/research/ndu_portfolio_risk_20261221/torch_objective.py
[S3]: sandbox:/workspace/scratch/988f44533aa1/candidate/research/ndu_portfolio_risk_20261221/train_pilot.py

读取快照：followup_pilot.py SHA256 ef91fd10cff6d7907145104779e9dae5aa63e912ce0a857df3d3d16ad497411f；torch_objective.py SHA256 8b9facae8f6240f2e8ecd1deb56c5db6a86041dc7893e89fad8a9d4453e46849。
