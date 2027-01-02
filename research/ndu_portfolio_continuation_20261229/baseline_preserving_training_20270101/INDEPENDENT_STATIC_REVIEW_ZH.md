# E_t+C 基线保留训练候选：独立静态审阅

日期：2027-01-01（America/New_York）。结论：**最终冻结版本的源码、接受路径与计费范围通过本次独立静审；未发现阻断该固定实验执行的源码问题。** 这不是模型训练、自然数据质量或生产采用通过记录。

## 1. 审阅身份与范围

- 最终 [SOURCE_FREEZE.json](SOURCE_FREEZE.json) SHA256：`fcc783be96f56f9b77e52b22c1038ecabc3aac6c3004d03a9e30ccd514223af1`；8,696 字节，34 个源码文件合计 217,834 字节。
- 原来源：固定基线 `8403ecd72bcc57559ac3b1a6cea24184d46dd1c1`，`global-ndu-training-round-v1` snapshot 提交 `82655405824dbd8bd56d55fd86ae0d11ae35d849`。独立逐文件读取全部 33 个原源并核对 [BASIS_PINS.json](BASIS_PINS.json)，201,926 字节全部相符。
- structured context：独立核对 13,564 字节及 SHA256 `0af5e31569a2201604955670763cc9d2197362270e77210195ed8cd623b9c6a3`。
- 独立逐文件核对最终 34 源的字节数与摘要，全部与冻结清单相符；相对此前 `89f7a478...` 的唯一源码变化是 `training_updates.py` 的完成事件改为引用完整 trial 记录。

审阅覆盖实际装配后的 update、runner、evaluate、model、meter、experiment、gate，以及它们调用的原数据、law、cotangent、重放、证据和模型源码。阅读了 [PROTOCOL_ZH.md](PROTOCOL_ZH.md) 和作者的 [READONLY_VERIFICATION.json](READONLY_VERIFICATION.json)：作者报告最终 34 项只读核验通过。独立审阅没有重新执行该验证器、候选入口、Torch、模型前向/反向、求根或私有 Tensor 读取；仅作源码读取、身份核验、调用路径推导及标准库 JSON 尺寸诊断。

旧 METHOD/PRE_RUN_PROTOCOL 文件是不可变历史来源。本轮的三步上限、零残差 context 和 validation 接受条件以新协议及最终冻结源码为准，不沿用旧“六步、heldout 不选步”的条款。

## 2. 逐项结论

| 检查 | 结论 | 源码依据与范围 |
| --- | --- | --- |
| 零 head 与匹配初态 | 通过静审 | ContextHead 对 weight/bias 实际 zero_；原模型来源、.5 状态、逐事件 embedding、长度与 decoder 合同保持；同架构两目标按参数/缓冲值身份匹配 |
| 完整初态输出检查 | 通过静审 | 同次已计费 initial-validation 前向保留完整输出 Tensor，对 original_mean 做固定 allclose；不新增前向。另比较 train/validation 各 128 个 continuation，明确其只是终端分数检查 |
| 完整 train law | 通过静审 | 原 128 等权原子、同代 Fence、完整 cotangent 与 16 个 B8 重放反传均保持；没有改成平均小批量 NDU |
| train 与 validation 接受 | 通过静审 | 先通过 train F 增益和两模态 train 门，再作同参数完整 validation 前向；仅全部通过才提交，validation 不产生额外 NDU 根或反向 |
| 无 test 选步数据流 | 通过静审 | update 只收 train/validation；test 前向与初态对照在该臂更新结束后，最终质量字段不反馈优化；非神经 baseline 在四臂后计算 |
| 固定容差与初始参考 | 通过静审 | ATOL=2e−12、RTOL=2e−10；train 初始参考只初始化一次；validation initial 为独立副本，current 只在接受后更新且绑定参数值身份 |
| 拒绝与异常处理 | 通过静审 | 普通拒绝逐张量恢复活动参数，再核全部参数/注册缓冲值身份；未提交异常路径再次恢复与核验；保留失败工作，无法确认恢复时不报通过 |
| 允许零次接受 | 通过静审 | 六次耗尽或零方向停止本臂；复用匹配当前值的最后 train law，仍完成最终评价；功能 passed 不再要求每臂取得更新 |
| 新增前向计费 | 通过静审 | validation 候选、最终读出、训练后初始 test 对照均经同一 Meter；拒绝不退款；计量上界与原 CAPS 对齐 |
| 完整证据与事件容量 | 修订后通过静审 | 完成事件不重复六个完整 trial；独立 trial 事件与 ARM/RESULT 保留完整记录，原 ROW_CAP 不提高 |

### 初态等价的准确含义

零线性 head 后 tanh 的输出为零，新增持久 context 在初始化时不改变输入的数学值；structured 路径继续保留原逐事件 embedding 与因果状态递推。两种实现的张量计算布局可能导致有限精度差异，因此运行时仍要求固定容差的实际输出检查。源码提供的是该固定面板上的可执行检查，尚未产生本轮新训练数据上的通过结果，也没有声称全输入或全梯度已经实测等价。

这一路径仍是 E_t+C 的持续输入驱动。它没有把模型改成“仅将输入编码为初值、此后完全无外部输入”的自治生成过程。

### 参考值为何不会逐步抬高初始容许损失

每一模态、每一受约束 split 的门为

\[
L_{k+1}\le T(\min\{L_k,L_0\}),\qquad
T(x)=x+2\times10^{-12}+2\times10^{-10}x,\quad x\ge0.
\]

因为 T 递增，任一次接受均满足 \(L_{k+1}\le T(L_0)\)。固定初始参考不会被前次接受值替代，因而不能通过重复加容差逐步突破这个初始上限。门仍允许容差内的小幅增加，不能把它描述为实数意义下逐步严格下降；实际比较是 binary64 诊断，不是向外舍入证书。

validation 的当前参考还绑定当前全部参数/注册缓冲值身份。开始下一步前必须匹配；只有候选真正提交后才替换 current，拒绝后保持原 current 和 accepted-step 计数。

### 回滚范围与 test 时序

原方向算法是无动量的按参数组归一化梯度上升，没有 Adam 等持久优化器张量。`restore` 对参数逐个复制并用 torch.equal 核验；当前源模型没有需继续更新的注册统计缓冲，此外仍核对全部参数/注册缓冲值身份。临时 ContextStream 每次预测新建，不能把这里的回滚结论扩展为任意 Cell/owner 的持久运行状态恢复。

统一装载阶段会读取和验明 test 的输入字节；这里的隔离结论指 test 不进入梯度、方向、步长、接受或停止计算。每个臂的 test 模型前向在本臂全部优化尝试结束后进行。训练后测初态 test 时，临时恢复初始参数，并在 finally 中精确恢复最终参数，前后核验值身份。前一臂的 test 读数不放入后续臂使用的初态缓存；跨臂共享的仅是固定参数身份及 train/validation 初态检查资料。所有 split 原已曝光，最终 test 不具首次开放确认集的资格。

## 3. 独立计费推导

每次完整分布有图像/语音各 64 例，共 16 个 B8 预测。每臂最多四次评估前向，加三步中的首遍、重放、六个 train 候选及六个 validation 候选：

\[
4+3(1+1+6+6)=46,
\qquad4\times46\times16=2944.
\]

原架构两臂、structured 两臂分别使用其冻结的逐例成本；dense MAC 包括实际执行的无效终层矩阵乘法和语音全部帧。独立求和如下：

| 项目 | 本轮最坏值 | 原上限 |
| --- | ---: | ---: |
| B8 预测尝试/完成 | 2,944 | 3,328 |
| dense forward MAC | 15,139,602,432 | 17,114,333,184 |
| block events | 2,166,784 | 2,449,408 |
| decoder output bytes | 459,735,040 | 519,700,480 |
| 模型 backward 尝试/完成 | 192 | 384 |
| 标量求根 | 123 | 207 |
| 标量 backward | 16 | 28 |

标量根为 `4+7+24+2+2+12*(1+6)=123`：分别为 preflight、非神经 baseline、四臂初末评价、mean 臂初态 train common、mean 臂终态 train common、每步 law 与六候选。标量 backward 为 `4+12=16`。validation 接受门只取前向实际 MSE，额外求根数为 0。

这些是完整合法路径的工作上界，不是执行结果或耗时保证。新 context 的残差加法、保留 embedding 和失败流另有记录；dense MAC 不覆盖非线性、反向、内存、I/O 与完整机器成本。450 秒科学活动和原资源/证据容量仍保留，实际时间、峰值内存与任何失败只能由真实运行报告。

## 4. 本次审阅促成的容量修订

此前 `89f7a478...` 完成事件重复包含六个完整 train+validation trial 及全部方向摘要。以既有公开梯度摘要和合法 gate 字段作标准库 JSON 静态尺寸诊断，示例已达到 16,212 字节，接近原 16,384 字节 ROW_CAP；它是容量风险诊断，不是实际候选训练失败，也不是所有记录大小的穷尽证明。

作者随后独立冻结最终版本，只有 `training_updates.py` 改为：完成事件记录 trial_count、`optimizer.trial_decision` 的 label/索引引用；独立 trial 事件及 ARM/RESULT 中的完整 trial 数组不删除。独立逐字 diff 已确认此单一修改，容量上限、科学目标、步长、门和原始来源均未改变。此前版本未派发，最终审阅仅绑定本报告开头的 fcc783be 冻结。

## 5. 执行后才能回答的问题

源码静审不预填接受次数、NDU/MSE 改善、初态面板通过、CPU 耗时或质量门。即使四臂都得到零次接受，也应保留为这一固定搜索与约束下的实际结果；不能推断没有任何可行改进，更不能放松阈值、扩步长或自动重跑以取得成功。

本轮同时改变 context 初态构造、接受约束与更新上限，不能与历史六步实验作单因素因果归因。最终逐模态门是描述性质量比较，不授权生产采用。通过本次执行也不会自动证明全模态 foundation model 的优势、动态多时段 NDU 最优控制、同一语义 context 的联合风险校准或全网络全局最优。
