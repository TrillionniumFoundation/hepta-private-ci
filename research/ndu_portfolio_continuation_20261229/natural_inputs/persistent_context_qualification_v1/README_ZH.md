# 持久上下文 C：一次真实内容接线与梯度资格

本阶段唯一科学运行通过了冻结的功能、梯度、拒绝、实际计量和资源门。图像和语音各使用原来的4条训练输入、原checkpoint的CPU FP64副本以及固定随机context head，没有优化器更新。独立公共审阅完成63,669项检查，全部通过；没有重新运行模型、根或反向，也没有反序列化48个私有Tensor。

这项结果限定于本阶段的持久C架构。此前Initial54的8条语音终端弱信号、其scientific_passed=false和唯一exit1仍完整保留。本次改变了状态接线，不能用它改写旧实验、宣称训练质量改善或证明任意输入都可恢复。

## 1. 原模型如何接入持久上下文

每模态先用原input projection编码一次，再经新增的ordered flatten→32维Linear+tanh形成C。image head seed3301、speech3302固定；方向生成seed3311/3321也预先冻结。两层快态仍从.5开始。C是增广状态中保持不变的坐标，在每个真实HCSN事件继续驱动原块；不再每一步重读原媒体。decoder只接收原affine readout，未增加原输入或C的旁路。

图像每条28事件、语音每条64事件；语音无效后缀保持快态，实际块调用仍计费。完整参数数为image97,296、speech350,592，其中活动参数95,184/348,480；新增context head参数28,704/65,568。原末层gate/out四个Tensor仍inactive，其实际前向费用仍保留。

功能路径在同一个已计算C上比较逐步执行与原整段blocks参考，后者也付费；reset_fast只重置快态和slot，再走同样的C。跨GEMM布局使用原atol2e-12、rtol2e-10门，同布局reset后的终态/输出要求逐字相同。终点多余advance及poison后的重试均按原协议拒绝。这里只验证受信单线程API的冻结接线，未增加owner持久化、并发隔离或native memory能力声明。

## 2. 原始数值结果

完整结果在[QUALIFICATION.json](actual_rog_v1/results/QUALIFICATION.json)、[EPISODES.json](actual_rog_v1/results/EPISODES.json)和原PARTIAL、HOOK_ROWS、IMPLICIT_TRACE中；不是只保留摘要。科学freeze为e1d698ad475fd3d048c6ae5eba869faea4debca962fbb1bb11662ff37b8d83ca。

每模态固定19个新完整episode：AD、CHAIN、四参数组×两个h×正负端点共16个FD端点，以及RESTORE。总38次NDU forward、3,040二分迭代、2次implicit backward和2次显式chain backward。image与speech是两条独立四原子law；未将两种单位混成已标定的真实联合回报。

| 原固定门 | 实际结果 |
|---|---|
| 同C逐步/完整参考、reset、terminal guards | 通过 |
| AD与显式chain逐Tensor与逐组差异 | L2差和最大绝对差均为0 |
| 16组方向差分绝对/相对/原始信号门 | 全部通过，0弱信号 |
| 最大FD绝对误差 | 4.0658008383653854e-9 |
| 最大FD相对误差 | 2.2125173488951205e-6 |
| 最小原始正负效用差 | 2.5772126654999283e-9 |
| 最小原始信号与8e-12门的比值 | 322.15158318749104 |
| 固定接口拒绝 | image21、speech24，共45 |
| 额外终点advance守卫 | 2 |
| 完整私有Tensor文件 | 48，全部仅在ROG保留 |

AD/CHAIN六组公共梯度范数如下。它们证明此固定例子的实际路径及信号量级，不能替代质量测量。

| 组 | image AD L2 | speech AD L2 |
|---|---:|---:|
| input_encoder | 0.17011985846115163 | 0.016119717038752757 |
| context_head | 0.9493508410062472 | 0.10648927701528825 |
| recurrent_body | 0.11800799182153367 | 0.02332985735504242 |
| output_decoder | 0.05057792250047624 | 0.033763247484672965 |
| 原输入 | 0.023629161815675353 | 0.006203850247919832 |
| 实际C | 0.07468600464918154 | 0.021726896509655865 |

原报告给出speech padding输入梯度严格0、参数/flags/RNG恢复、同C重放保持。公共独审核对公开逐Tensor摘要及身份关联，不将这些记录冒称为独立读取私有Tensor重新求差。方向差分则由原始正负效用在标准库中独立重算，未重新求根或挑选方向。
## 3. 费用与失败路径均保留

23,742条原hook、81个episode、174条partial已由独立审阅逐项对账。原model.forward/stem.forward入口均为0，实际调用发生在投影、head、blocks和decoder接口，不能把入口名为0误写为没有模型计算。

| 实际工作 | image | speech | 合计 |
|---|---:|---:|---:|
| input projection入口/完成 | 28 | 28 | 56 |
| context head入口/完成 | 27 | 27 | 54 |
| 原block入口/完成 | 1,179 | 2,691 | 3,870 |
| decoder入口/完成 | 24 | 24 | 48 |
| block events | 4,932 | 11,268 | 16,200 |
| 已完成dense forward MAC | 31,711,232 | 93,863,936 | 125,575,168 |
| decoder输出Tensor字节 | 602,112 | 3,145,728 | 3,747,840 |
| 拒绝套件实际接口尝试 | 302 | 308 | 610 |

拒绝例包括真实projection完成后故障、真实首block完成后故障、trace容量耗尽和poison重试。已经完成的hook费用全部保留；失败调用尚未完成的总体工作未知，不填0、不当免费，也没有自动重试。dense MAC不含非线性、反向、根、hash、复制、Python或I/O，不能当完整物理成本。

原科学段4.398614491001354秒；supervisor所记录科学子进程时间5.868476965秒、含清理监督5.937221068秒；driver从run入口至归档完成约7.186423879秒。外层H的创建到终态记录约7.882秒，包含启动及终态记录，不是纯kernel时间。源中各范围重叠的host计时不能相加。原最大self RSS为302,372 KiB；公开报告的逻辑Tensor字节不等同唯一storage或全部autograd图驻留。

## 4. 唯一执行和真实资源

唯一科学H为1a2c4b3f107-49c7-1c058，权威状态succeeded、exit0，无超时；唯一收取H为1a2c4b69380-49c7-1c0a0。原运行包和源未变。环境为Torch2.9.1+cpu、Python3.12.3、单CPU affinity、Torch1/interop1、每进程AS16GiB。

本阶段协议明确要求整树cgroup2GiB，driver、child和科学入口均读取同一实际memory.max和自身PID成员；这个观察属于本次运行，不能从其他阶段的请求值或AS推断。原AS-only云合同不能证明本次必须的aggregate限制，因此使用已批准ROG隔离。原始资源字段、逐字来源、调用和正式终态均保留。

V1运输稿没有执行科学；作者发现计时字段未覆盖解包和输入复制，保留V1后另出V2明确阶段计时。此项修订未改变21个科学源、14个实际输入、ff8d独立subreaper或任何数值门。运行只发生一次。监督先确认所有owned后代静止/ECHILD，再读取、哈希、归档；未用父leader退出代替整树停止。
## 5. 公开原件与私有边界

本目录逐字保留原公开ZIP的50个成员，科学源码只有一份固定快照；不以摘要替代完整结果。publication manifest列出原公共归档SHA、全部成员到Git文件的映射，以及历史/依赖的逐字别名。原公共ZIP、打包source和全部私人原件继续留在ROG，以身份索引关联，不重复加入Git。

48个私有Tensor、原checkpoint、媒体、实际输入和私人ZIP均不在发布白名单。它们由原归档及收取回执记录字节数、SHA和CRC。实际归档共9个原ZIP；交付目录含artifact manifest共12件、26,120,517字节，原大参数ZIP按固定字节parts交付并保留原包。这个ROG归档结果不能冒称正式云准入。

V1/V2/V3资格源码和V1/V2运输的差异及原候选保留；相同历史字节在清单中明确映射到唯一副本。已有Initial54失败仍可在相邻已发表的initial_state_content_qualification_v1目录查到，未因本次通过而改写。

## 6. 独立审阅与结论范围

[独立公共审阅](independent_review/results/REVIEW.json)及其[SUMMARY](independent_review/SUMMARY.json)、审计源和权威执行回执一并保留。审阅核全部公开身份、38个NDU episode、16组FD、调用和费用、45拒绝、2终点守卫及资源/归档关联，共63,669项。原输入、flags和恢复等Tensor属性依据公开原件逐项核对；没有另外反序列化私有Tensor，也没有新增模型、根、反向或训练调用。

本次证明固定两模态内容样例下，持久C能接入已选模型并通过声明的函数与梯度门。它没有测得训练后的保真度、跨模态语义对齐、任意任务质量、长期存储安全或端到端部署优势。原语音/视频质量负结果与完整setup费用不利结果继续有效；后续任何真实训练、版本迁移或共同任务实验需使用自己的新协议和独立结果。
