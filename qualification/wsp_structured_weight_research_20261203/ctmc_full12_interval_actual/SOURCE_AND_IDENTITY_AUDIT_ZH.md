# cce6 物理核到 12 张转移表：原件链审计

本记录只包含源码、原件恢复、类型与参数字身份检查。尚未运行本轮物理公式、矩阵指数、表数值扫描、神经前向或策略价值 DP。拟议表级区间验证是下一项独立研究，须完整实现和审查后才能执行。

## 1. 已闭合的原件身份

GitHub 原训练源固定于 `TrillionniumFoundation/hepta-private-ci` 的完整提交 `36e9ddd099e09688593bccf2c32d1dfabc39ac99`，路径 `tools/hcsn/digital_joint_20261102/`。发布归档索引来自后续固定提交 `5b69a046d886cf4c2a73c50e58197360ea15d8f5`，不是把最新 main 的代码倒推为旧训练代码。

按 `JOINT_TRAINING_PARTS.json` 顺序恢复的 `joint_formal_attempt2_training.tar.gz` 为 14,316,376 字节，SHA256 为 `87173e7699117f9870393832f428b9f3e0046efe7f92035be7b37f5348ad9124`。10 片各自字节数与 Git blob 身份通过；全部 3,550 个普通文件的大小、SHA256、唯一安全相对路径通过后，才恢复选定 12 个原件。原文件字节没有修改。

原 `fit_11/model_renewal/model.json` 是 384,615 字节、SHA256 `84c4386d0c8725959da10862cdfaad73b654b80e908f3de8d2383530767a38ac`。实际本研究 cce6 模型是 384,628 字节、SHA256 `cce6d9e9a1b9a2f17c2fbe3668fedccdaba6de3499d32bb3bd737c656efd9c1b`。

逐节点比较保留 JSON 类型，并将每个浮点数映射到其完整 F64 字，包括正负零。结果如下：

| 比较域 | 结果 |
|---|---|
| 整个 `core`，包括 raw、physical、3 个 generator、12 张 table | 完全相同 |
| 所有非 network 顶层内容 | 完全相同 |
| 第一层 w1、b1 | 完全相同 |
| 最后一行 B48 权重及 B 偏置 | 完全相同 |
| 三条 continuation Q 通道 | 仅此域发生变化，恰好 3×(48+1)=147 个叶节点 |

所以原 84c 和当前 cce6 是不同完整 checkpoint，但物理核及表来自同一组原字；不能把两个完整模型的头部训练结果混为一项。完整恢复结果见 `original_training_recovered_v1/IDENTITY_RESULT.json`，其 SHA256 为 `ec2d60d1b32422d1fa3d9894e4e189dae4df5111f438338ef54ff1c8dd384e47`。

## 2. 构造源及实际导出记录

以下六个完整源码/配置既与 `FORMAL_SOURCE_FREEZE_ATTEMPT2.json` 相符，又与实际 `STARTED.json`、`COMPLETE.json` 的 source 清单相符：

| 文件 | SHA256 |
|---|---|
| joint_kernel.py | `0439cf12f4519c29b1b079adb2ebc66eb86a252c59a2754770acc58ed5cff0e9` |
| joint_model.py | `250ec083ce30e11ea55c0347ed2fbc549be02a514e97c6da472699820afd3284` |
| joint_law.py | `2e7f19a2534567e31370eea24dec096a309e4db4aa42770efbf544bed84bcf65` |
| joint_protocol.json | `1c6ffc51d8d9df8f57bb350dd9d80a264b889a14882da553c63e60c547a18606` |
| joint_train.py | `d39ee3de7b459c72aa7263ed804b391b2487f1a7685a373ca478f2404a59f3f4` |
| joint_campaign.py | `5a2b07e299aeed7a5dba8ac670012c1bae6bbae19ef227e144924e43fc742e48` |

`joint_train.train` 完成最后一个训练更新后，取 train/ood duration 并集，调用 `Policy.export`。后者在 `no_grad` 中，对每个 duration 和 drive=-1,0,1 调用 `core.transition(dt, drive, reliability=1.)`，输出完整 33×33 F64 表；同时另行保存三个 generator、八个 raw 参数和 physical 字典。固定 duration 为 0.25、0.5、0.75、1.5，因此恰为 12 张表。generator 的导出和 transition 内部再次构造 generator 的源码相同；不能仅凭这点免掉表数值检查。

实际训练 `STARTED.json` 声明 Python 3.12.14、NumPy 2.3.5、Torch 2.15.0+cpu。训练源显式使用 float64 和单 CPU 线程。这个原件未保存 Torch wheel、git version、matrix-exp 内核或 BLAS 构建的逐字身份。后来独立 CI 的 Torch 2.9.1+cpu 不等于该实际导出环境。当前没有充分证据声称重新安装一个同名版本就能逐字重放原算子；下一验证拟采用独立严格区间检查最终表，不冒充原 Torch 后端重放。

原 `COMPLETE.json` 记录 829 个训练更新、256 次采集 episode、1,396 次采集访问，选择最后一个完整 optimizer update，未按 validation 选模。原外部 budget receipt 记录 worker CPU 54.019601 秒、standalone CPU 59.260257 秒且 admissible=true。这里是恢复的历史事实，不计为本轮新训练。本轮只读恢复成功的 self CPU 快照为 0.675625 秒；尾部收据写入和打印不在该快照内。首次严格 base64 解码遇到 GitHub 60 字符换行，在任何输出或科学计算之前失败，成本未知；原失败与仅移除 LF 的格式修补均保留。

## 3. raw 到有限 CTMC 的实际数学含义

模型有 31 个内部有限体积格点，以及 lower/upper 两个 refractory 状态。内部归一坐标为 -15/16 至 +15/16，两个 refractory 坐标为 -1 和 +1。raw 的八个分量分别控制边界、扩散、drive gain、drift bias、两侧 reset 均值、恢复率和 reset 标准差。

对 drive d，导出使用 reliability=1，因此漂移为 `drift_bias + gain*d`。设边界为 b、扩散为 sigma、格距为 dx=b/16，内部跳率为

\[
r_+=\frac{\sigma^2}{2dx^2}+\frac{\mu}{2dx},\qquad
r_-=\frac{\sigma^2}{2dx^2}-\frac{\mu}{2dx}.
\]

内部每行向相邻格点跳转；两端出格分别进入 lower/upper refractory，内部对角为 -(r_++r_-)。refractory 的恢复等待时间是参数 gamma 的指数分布。恢复后按照截断在 [-b,b] 的高斯分布，在内部格点的 Voronoi bins 上重新注入质量。lower 使用 reset_minus，upper 使用 reset_plus；恢复行对角为 -gamma，向 31 个内部格点分配 gamma 乘归一化 bin 质量。

源码 `normal_interval` 以 log-CDF/expm1 稳定计算正态区间质量；理想实数表达式是标准正态 CDF 的差。完整覆盖的 bins 使理想 reset 质量严格求和为一。正跳率和恢复率使理想 generator 为 Metzler、每行和为零。因此理想 `exp(dt Q)` 非负且行和一。这是有限 CTMC 的定理。实际已存 F64 的 generator、table 不会因为源码具备该结构就自动变成精确随机矩阵，必须分别检查舍入后字值。

这是学习得到的模型物理核。`nominal_raw`、训练用环境 truth raw、训练后 `core.raw` 是三个不同对象；本次验证的目标是当前 `core.raw` 定义的有限模型，不证明它等于真实市场或环境生成真值。

## 4. First-Passage、reset 和端点表不可混淆

active 子生成矩阵及其向两个边界的出流描述首次进入 refractory 的有限 CTMC 首达问题。一旦边界行具有恢复和再注入，完整 `exp(dt Q)` 则允许同一个外部时间间隔内任意多次触边、恢复、再次触边。

因此，表中时刻 dt 处于 refractory 的概率不是“截至 dt 曾首次触边”的 CDF：早先触边的质量可以已经恢复并返回内部。也不能以一轮 reset 截断替代完整矩阵指数。正率路径 `active_edge → refractory → active_edge → refractory → active_edge` 已给出两个完整恢复周期的正概率路径；uniformization 的无限级数包含这类路径及更多周期。下一验证以明确尾界包围整个指数，不把有限截断当作物理上最多发生固定次 reset。

以上物理 reset 与研究图外层 `REPAIR` 动作完全不同。外层动作处理 broken/费用/预算状态；不能据其名称声称它修改 raw、refractory mass 或物理 reset 参数。研究图的固定终止通道 action 5 也不是这里物理边界的金融 Put 定义。

## 5. 已有证据与仍待验证项

历史独立 `joint_independent_audit_weightlaw` 使用另一份 NumPy/SciPy 公式检查五个 fit 的 raw→generator，fit11 旧报告最大元素差为 1.3877787807814457e-16。原 raw 和当前 core 已通过身份桥，因此该旧证据可以明确标为历史 generator 交叉实现结果。它没有验证本轮 12 张表，也不是严格向外舍入的区间证书。

下一拟议任务独立验证全部八个 raw 的实数公式、三个已存 generator 和十二张已存 table；不新建模型、不改任何表、不做 NN 或策略 DP。严格区间将区分：

1. 实数有限 CTMC 的守恒/非负定理；
2. raw 实式与实际 generator 的舍入误差界；
3. 实际 table 与 generator 指数的误差界；
4. table 与理想 raw CTMC 指数的组合误差界。

即使该验证成功，也不证明连续空间 Brownian 首达精度、任意年龄依赖的恢复 law、参数可辨识性、真实市场充分状态，或一般递归 ratio NDU。更换 table 后还会改变模型输入和离散动作；本任务没有授权或准备更换 table，也不会从小表误差直接推断策略收益不变。
