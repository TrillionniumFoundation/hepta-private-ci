# 同 owner 的已知目标 copy 与 15 计划 catalog：源码候选 V1

状态：SOURCE_ONLY。新目录与旧十计划、旧四请求结果分开。本文不记录任何新模型、native、训练、准备、媒体解码或科学执行；函数的可执行实现并非实际通过资格。所有实际运行仍待独立源审、冻结 inputs/RUN、运输及 root 授权，由 runtime 唯一执行。

## 1. 固定任务和新身份

同一已授权 DAVIS capture，window_start=0；policy 只接过去 RGB32 的帧 0–3。image 目标仍是帧 3 按既有整数灰度公式裁中心 28×28 得到的已知视图；video 目标仍是未来帧 4–7。image 和 video 交付时间、评分权重、每步长度、8 槽时域及接收端真实 Tensor outbox 均保持。image 不是未来预测，本阶段不宣称共同语义训练或 foundation。

新 catalog 为 image_mode 按 absent、learned、copy 排序，各与 video_count=0..4 组合的 15 个计划。原十计划的 objective、task/catalog/critic target、声明和实际结果均保留，不改 SHA 冒充同任务。

新 execution_generation = digest(原 decoder-family generation、新完整源码 generation、15 计划 identity 等显式声明)。4 个 owner Binding 都使用这个新执行 generation；native query 的 model_family_generation 仍准确引用原 bank 的 decoder-family generation。新 objective 同时包含两者及真实 train-bank digest，形成显式对应，而不重标签原 bank。这个对应只覆盖未改权重、原模型函数、原 input normalization、相同 learned 输出；若后续改变任一项，必须重新收集对应 bank/atoms/moments 并形成新身份。

selector 不伪造新 critic 校准回执。当前为原经验 cell law 的新合法动作 target，true conditional/model/statistical error bound 仍 null。此前 critic version 合同是另一源码模块，尚未把其完整外部回执认证执行接入本 profile；本次不将 JSON hash 称作真实性证明。

## 2. 实际入口和名义接口

canonical 包：research/ndu_portfolio_continuation_20261229/natural_inputs/shared_capture_copy_catalog_v1。

CopyCatalogSession 使用原 ModelPool/CaptureRegistry、原 JointOwner/JointForward、原 2 个已选 checkpoint 和原 CPU float32 模型。其显式入口依次为 setup()、plan()、8 次 step()、finish()。调用者须沿原冻结布局提供 natural_inputs、forward_process_interface_v1 和 video_forward_owner_v1 的 import 路径；本候选不修改 sys.modules 或其他包的常量。

Session 建立 controller/image/video/decision 四成员，一次 setup 后支付真正 controller+decision 两 ticket 的规划批。模型载入已经发生，记录为公共前置 host/内存费用，不因之后选择 copy 而抹除。物理硬预算仍为 (2506240 MAC, 10 root calls, 476 stem events, 52288 logical output bytes)，owner 上限 32，retained storage 上限 4 MiB。原模型、Tensor 编解码、持久 SQL owner 和 all-member fencing 不修改。

image 从注册起就是一个不可替换的 ImageChoiceAdapter；其 Binding 包含 learned/copy 两内部 delegate 及原输入身份。不是先选计划后替换已登记 adapter/binding。copy delegate 的内部 legal digest 准确为 initialize/stop，outer 的三动作 union 明示为 initialize/readout/stop；内部 delegate 不另注册成免费成员。video 包装器只改变 raw 读取的准入位置，内部 VideoAdapter 的状态、own-prediction feedback、核、计量及四个输出不变。

## 3. 槽、资源、读取与接收端

learned image 在槽 0 initialize，在槽 1 readout。copy 在槽 1 用一次 initialize 完成原目标无损复制并终止；absent 无 image 神经操作，在统一 cleanup 停止。video 首次 initialize 在槽 0，readout 在 1/3/5/7，advance 在 2/4/6；选择前 k 帧只执行该前缀。其余槽必须真实 WAIT 并支付 coordinator 操作。

copy 和 learned 的 image emission 同为 CPU float32 [1,28,28]、3136 逻辑字节，均通过原 JointForward 的事务完成、outbox、read_committed、ack 流程在槽 1 提供。copy 的方法名 initialize 不改变交付时点。copy 的 output_bytes 实际扣一次；重放、ack 和序列化存储另列，不算新生成。external delivery acknowledgment 不由此自动成立。

| 操作 | MAC | 神经 root | stem events | 新逻辑输出 B |
|---|---:|---:|---:|---:|
| learned image initialize |254464|1|28|0|
| learned image readout |58368|1|0|3136|
| copy image initialize |0|0|0|3136|
| video initialize |729088|1|256|0|
| video readout |229376|1|0|12288|
| video advance |182272|1|64|0|
| cleanup/stop |0|0|0|0|

copy 读取既有 IMAGE.<split>.u8 当前 slice，按原 uint8→float32 /255 归一化，校验原 typed digest。无 image HCSN encoder 要求，不从 image learned hidden 状态取得原图；数据准备早已固定。决策特征从过去 RGB 字节取得，不访问任何当前 future。PolicyInputs 为校 SHA 实际读取整个对应过去文件的行为保留在 read_log，不能说只产生 slice I/O。

新 deferred-input 合同只接受 None 占位，不接受调用者 Tensor；具体 bound raw_provider 只在真正整批 pending 后执行，再用原 adapter 验证 Tensor。错误输入、I/O 或核失败已预扣，不退款不自动重试。copy 的两个显式输出 clone 共 6272 字节，加上 normalization、hash、bridge clone/序列化及 outer/inner history 的额外保存，均有 host/state 分项；不能把零 dense MAC 称为零总 CPU、零 I/O 或零内存。当前四轴没有把 CPU 指令数假装 MAC，其未逐指令计费边界必须在结果中保留。

## 4. 计价和同 owner 对比

原 profile 为 Delta=1, rho=.02, lambda=.005, beta=.1, M=4, rate bound=.03125，scale=10^10。四轴单价保持 [10,1000000,10000,10] ticks，owner operation=100000，固定 selector=1000000，每个原生 completed_work=1 tick。setup 1 coordinator + decision batch 2 操作共 3；每槽支付 1 coordinator+实际 model actions。cleanup 支付 coordinator、decision stop 及未完成 image/video stop，之后另付 close；费用在最后槽 rate 中计，执行时仍为真实两个批。

全 video 的 learned 需要 24 owner 操作，copy 和 absent 各 23；video0 的 learned 17，copy/absent 16，均包含 setup/cleanup/close。完整 learned 物理总量 (2506240,10,476,52288)；copy+video 为 (2193408,8,448,52288)。这是从源码动作表推导的预声明，不冒充实测 hook。

在本新同 owner、共同已付 setup 的 learned_video4 与 copy_video4 中，槽 0/1 的 declared fee 减少 3924640/1583680 ticks，其他槽包含最终 cleanup/close 的费用相同。不得借用旧外部 copy 基线最后槽少 100000 的费用关系作为本新同 owner 数据。所有同计划比较仍须实际核同 video 状态/输出、资源与交付时点。

## 5. 新图、三组原生调用和保存

保留全部 15 计划，不使用支配剪枝。原 paid-query 名义类型、CellLaw、FrozenGroup 和严格 parse_group/GroupValue/select_values 原字节复用。每组至多 5 计划、每 cell 至多 21 原 train capture，故每组 terminal width≤105、states≤141、layers=9、action count≤40；具体 counts 最终从完整 TSV 留存。

旧 native_runner 的 host 包装确实限制最多 2 组，不能直接复用并假称可跑 15 计划。copy_native 是新显式三组 host profile，固定原 stochastic ELF identity 和每调用 30s/10^7 native 门、45s host 门不变，总最多 3 次。已保留相对旧源 diff，原 2 组版本不改。新增包装还保留 kill 异常为 secondary，避免掩盖 primary。它不是扩大原 native 数值核门。

计划按固定顺序分成 3 组，实际 query 可行集过滤后为 ceil(n/5) 组；本固定 full hard limits 支持全部 15。三个完成 work 全计入共同 setup，调用失败时完整 W 或 full U 仍 unknown，不凭已完成部分填零。INPUT/OUTPUT/RECEIPT/VALIDATION 原件由同一 runner 留存，严格 parser 校全 4 BIND、profile、INPUT SHA、每 STATE/ACTION/terminal、authority 与工作。copy terminal image loss=精确 0；absent=1；learned=原 cell mean 点估计，不把跨 capture image 方差计为未来风险。四个 video loss 按同一 capture 成组，经验条件只给固定过去 cell；当前请求 capture 从 bank 排除。

保存完整一次规划的有限 JSON、query、计划/费用表、三组证据、实际 W、model/任务身份及 slot。恢复从同一 owner DB 取四个状态，在一个事务中递增四 epoch，不再读取 bank、binary、过去像素或调用 planner。若在所有需初始化分支完成前恢复，raw-free 包会诚实拒绝 initializer；后续资格应选择槽 1 完成后的 crash 边界覆盖不再读 raw 的继续，而不夸大任意时点零 raw 恢复。

## 6. 授权、失败与恢复

copy_admission 在 quote 及 execute_admitted 检查真实 owner 全四成员 binding/epoch/revision/state/status；执行前必须匹配整个 pending ticket 列表、action 顺序、每份保守成本和 coordinator action。它把实际 pending reservations 加回只用于核对“本槽前”的计划余额，并不退款或修改 ledger。随后校 saved slot/progress/cumulative cost/owner count。已完成计划外动作、slot1前copy、额外readout、旧epoch和raw覆盖均应拒绝。

模型和 controller 在原 complete_batch 同一事务落地；commit 后 caller 返回前崩溃时，只按 DB 恢复，不能重跑已交付 copy 或 video kernel。cleanup、close 分为两个持久阶段，finish() 允许从已 CLEANED 状态只执行尚未支付的 close。普通异常留 host/native 记录，真实统计由后继资格 evidence 逐项持久化；hard kill 的未完成物理量仍可能 unknown，不能宣称 exact-once 外部网络交付。

## 7. 支配条件与下一资格门

依据 ROOT 的 KNOWN_TARGET_COPY_DOMINANCE_V1_ZH.md。只有同一信息/未来随机耦合、同 video 状态、相同时域与可行后续动作、同已付 setup，且 copy terminal 收益不降、逐槽费用不增，才有 generation 支配。这里的源码结构给这些条件一个可检查实现，实际位级输出/计量未运行前不称已实证。将已付规划费算入 outer h 后，最优 catalog 包含 copy 仍不保证比“不规划直接 copy+video”的完整净值更高。

下一独立资格必须冻结 actual bank/source/model/input identity，保留旧十计划负结果；覆盖真实 native 3 组、normal 与槽1原 complete_batch 后真实 crash/fresh4epoch、copy读回及神经零调用、原 video 各 prefix 同输出、旧约束拒绝、所有计划/resource/rate/cleanup/accounting、不可读 raw fresh 和已付失败。强制 learned/absent 路径若用于独立 adapter 功能资格，必须另标 fixed functional 任务，不篡改真实最优表冒充选中。当前尚未编写或授权这些科学入口。

拟资源门保持固定解释器 Python3.12.3/Torch2.9.1+cpu/CPU float32、1 CPU/threads1/interop1、逐进程 AS16GiB、内部180s/整树240s/外600s；aggregate H2GiB 仅实际观察后记录，cloud 是否兼容另由 runtime 当前准入核验。此处是候选协议，不是 RUN。无训练、参数更新、未来 oracle 指导、阈值重挑或 benchmark 优势声明。
