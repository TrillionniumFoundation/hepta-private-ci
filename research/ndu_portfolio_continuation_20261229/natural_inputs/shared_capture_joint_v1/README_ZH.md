# 同一捕获序列派生图像和视频视图：实际功能与恢复资格

本阶段在固定的 DAVIS train/bear frames 0–3 上完成一次实际资格：41 个冻结科学源、既有图像和视频模型、一个共同来源请求，以及正常执行、提交后崩溃和 fresh 进程恢复。唯一科学作业 `1a2c4f5c71a-49c7-1c890` 权威状态为 succeeded / exit 0。完整公开证据通过独立的 **1,869 / 1,869 项核对**，没有重跑模型、求根或训练。

**功能通过；图像质量对照不利。** 当前 OOD 图像重建 MSE 为 **0.033012849243057585**，直接复制输入的 MSE 为 **0**。未来视频没有目标评分。本阶段支持共同来源派生视图的功能和恢复接线；共同语义训练、四模态语义对齐、NDU 最优性和生成质量提升均未在此建立。

## 固定输入和范围

图像输入由 frame 3 按冻结的整数灰度规则转换并作 28×28 中心裁剪，图像输出对应 time 3。视频输入为同一 capture 的四帧，预测输出对应 times 4–7。两者共享来源与时间索引；text/speech 在该请求中仍为 unavailable。没有新增独立传感器配对，也没有把图像模型的原 Fashion 权重改成视频专用权重。

11 件正式准备输入共 **346,030 B**，来自原输入的纯标准库变换；其准备源、实际回执和身份均保存。固定数据许可与原来源记录继续生效。私有媒体、权重和派生像素留在 ROG，Git 仅保存身份和来源元数据。

## 实际工作与费用

| 实际路径 | 神经前向调用 | Dense MAC | HCSN 事件 | Owner 操作 |
|---|---:|---:|---:|---:|
| 直接原模型参考 | 10 | 2,506,240 | 476 | 0 |
| 正常 joint 执行 | 10 | 2,506,240 | 476 | 20 |
| 已提交崩溃前缀 | 4 | 1,271,296 | 284 | 7 |
| fresh 恢复后缀 | 6 | 1,234,944 | 192 | 13 |
| 总计 | **30** | **7,518,720** | **1,428** | **40** |

逻辑输出共 **156,864 B**。原协议和同行 readout 中的“NN 根调用”指模型前向；本阶段实际 **0 NDU 标量根、0 native 调用、0 训练更新**。独立审阅同样没有新增这些调用。

正常路径在 8 个协调 round 内完成 10 个模型动作、20 个 owner 操作。正常与崩溃/恢复的 20 次前向具有逐次 pending 成员、整批预扣和准确余额证据；直接参考的 10 次前向不经过 owner。一个 round 可以包含多个模型动作，不能把它转述成 H36 单动作 NDU 的八个时隙。

## 提交后的真实崩溃和 fresh 恢复

固定故障发生在 `capture-round-01` 的 `complete_batch` 已提交、bridge 尚未返回时，真实退出码 **76**。数据库已到 round 2、progress=[2,2]，原进程本地 controller 仍是 round 1 / pending=true；没有外部 Tensor snapshot。崩溃子模式缺少正常完成时的 SOURCE_AFTER / ENTRY 回执是已声明行为，原件保持该事实。

正常、崩溃、恢复进程 PID 分别为 3022043、3022050、3022057。恢复进程仅接收已提交 DB 和九个非 raw 文件；图像、视频 raw 输入确实不存在，raw loader attempts / returns 均为 0。controller/image/video 一次恢复全部 epoch 0→1；已提交 revision、state 摘要和预算保持，随后新增 13 次 owner 操作。

两份 outbox 重读不新增模型或预算费用；本地 ack 首次成功、再次不修改。已回收 **18,578 B** 序列化 outbox，**67,543 B** snapshot 保持。本地 ack 不能作为外部送达确认。

原资格在真实 Tensor 上断言两个 model payload 和恢复后 emission 的 bitwise 相等，五项直接参考误差全为 0；同行独审核对其公开证据及冻结断言，没有第二次加载私有 PT 复算。规范化公开 controller 字段相等；原始 controller 序列化字节因运行记录差异，没有相同字节的主张。20 个固定拒绝例、完整 partial 和每案 before/after 观测全部保留。

## 资源和时间

执行使用已审只读 Python / Torch 2.9.1+cpu 环境。当前正式云观察为 Torch 2.14.1+cpu，与本固定环境不一致；真实观察、兼容性说明和公开生命周期记录随源归档，未在本任务中替换冻结环境。

实际 affinity 为 1 CPU，Torch threads / interop 为 1 / 1，逐进程 AS 为 16 GiB。H 请求 2 GiB 与实际 cgroup memory.max=2 GiB、own PID 的观察分别保存。原 entry 的 `aggregate_enforcement_established=false` 原样保留，不能把请求或单进程地址空间限制改写为完整树的额外证明。

科学 entry **2.9714972249930725 s**、supervisor **4.430474264008808 s**、driver 到 manifest 前 **4.758346028989763 s** 各有独立范围；这些字段不冒充完整端到端墙钟时间。资源上限维持内部 180 s、整棵科学树 240 s、外任务 600 s。监督器确认 ECHILD 与树静止后才读取日志、计算 hash 和归档。

## 不利对照和未完成的范围

直接复制输入无需新增神经调用或 Dense MAC，且图像重建误差为 0；原模型的执行费用仍完整计入。未来视频像素没有读取或评分，也没有语义对齐分数。共同来源的两个派生视图、同请求的功能状态及恢复一致性，不提供四模态共同语义效用、任意硬杀时未记录物理工作的恢复，或外部 exactly-once 交付的证明。

先前模型质量负结果、Initial54 弱信号及其它历史资格全部保持原件。本包没有用新数据、阈值或重复运行替换旧结果。

## 原件、失败历史与发布映射

- `sources/science_repo/` 按原相对路径保存 41 件冻结科学源，仅一份；source freeze 为 `71fdcdf9fd2271e6bd8c0810cb8403aa2dc44fef4bf56eb6bf3cd552eea63ec9`。完整原公开包有 56 个来源成员，重复的源/元数据位置以逐字 aliases 映射。
- `actual/` 与上述唯一源副本一起映射全部 **93 个原公开 ZIP 成员**：完整结果、partial、日志及运输证据均保留原字节。完整 QUALIFICATION 为 424,534 B，SHA256 `9fc64f56373a96540e4202776e989d2a16d8584abe337aa664df9e2f17c7bf7d`。
- `actual_resources/` 保存原权威运行、归档核验、实际摘要与完整交付 manifest。四个原 ZIP 加 manifest 共 **1,481,700 B**；93 public / 4 新 Tensor / 2 owner DB / 20 输入成员的 CRC 和字节身份均已核。
- `independent_review/` 保存完整 1,869 项审计、报告和原审阅源码。V1 的 terminal 应为 stopped 而非 succeeded 的误报，以及不存在 provided_input_before 的 KeyError，和 V2 精确修订一并保留。
- 首次 collector 把 fresh 输入内两份旧 checkpoint 算成新结果 Tensor，分类断言失败；更正只修分类，四个新结果 Tensor、两份 fresh checkpoint 和其余原字节全保留。前置只读核对也保留原错误文件名与修订。
- 原 collector / preflight 工具历史含私有 launch 元信息，公开的是安全投影及原身份；未经投影的原工具回执仍保留在 ROG 私有位置。Tensor、DB、媒体、权重和四个原 ZIP 均不作为 Git 文件发布。

本目录的 PUBLICATION_MANIFEST_V1.json 列出每个公开路径的原件、bytes、SHA256、Git blob、分组、原 ZIP member 映射与身份 alias。归档和 publication 只做字节核对与正常 fast-forward 提交；科学调用数保持本轮唯一的 30 次模型前向。
