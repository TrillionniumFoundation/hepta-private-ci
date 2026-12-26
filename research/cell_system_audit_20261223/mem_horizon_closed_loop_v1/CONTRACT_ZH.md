# H12 → CJ04 first/latest：冻结前有限闭环合同

状态：**源码与协议候选，尚未执行 Rust、native 或 VM 资格**。本片只新增普通研究 host example、独立 IPC helper 和有限验收；现有 H12、MEM、CJ04、Agentd、组合 read-set 与 CJ05 源码均不修改。Rust 基线固定为 `ef28ec33229ae57aeae60a04e986197756711277`。

## 实际链路和信息集

Rust example 持有原 `CellOwnerJournalV1<FileAnchorWitnessStore>` 的一个 MEM partition。先以真实 HOLD 的两次 READ 建立空 checkpoint；后续每次读取 `witnessed_mem_checkpoint`，由真实寄存器形成 H12 actual 输入。独立七矩过滤器只接收当前 `(observation,payload)`，保留两标签；它不读取实际未来观察或评价真事件。完整任务的三个可见包固定为 `(0,2048),(0,2048),(1,-2048)`，规划 horizon 为 `2,1,0`。

公开 HIA service 的真实 slot 返回动作后，host 再读取并逐字段比较原完整 witnessed checkpoint，包括共享 anchor、header、原 receipt、scope、writer epoch、frontier 与全部 pair bytes。这个动作直接成为 `CellMemStepInputV1`，进入原 `prepare_mem → admit_mem → run_cell_mem`。成功返回的原材料先 create-only 保存、fsync，再调用原 commit，并做一次只读 exact readback。下一次 H12 actual 只从此 receipt 对应的当前 witnessed checkpoint 得到；不会从预计动作效果更新 shadow state。

H12 调用前会存入完整 source、可见 prefix、模型矩、旧 witnessed state、原 deadline 和 clock epoch；操作 ID 绑定此记录。该关联是可信研究 host 的记录，不是签名、生产 scoring commitment 或效果授权。公开 consumer 与原 MEM port 仍有各自的可信执行边界。

控制器只读取 `PUBLIC_EPISODE.json`。`PRIVATE_EVALUATION.json` 包含预先固定的评价真事件和预期正向动作，只在正向 `ACTIONS_SEALED.json` 已持久化之后由独立评价器解析。执行前可以对其原字节作来源哈希；这不把其语义内容交给 observer、H12 或 owner。程序能访问的可见包文件包含三包，但 observer/H12 的函数入参只含当前包和过去 prefix；模型自己的未来可见支持不是未来实际观察。

## 精确数值域

`L=2048,Q=2,G=1,R=2,p=1,v=100`。MEM 写值严格为 `x*8192`，因此 `x/2048 = value_q24/2^24`；反向转换要求整除且范围、paired validity 和 invalid-zero 全部成立。不做量化后近似相等。

初始理想 belief 是 tag 0 的空状态质量 1。四条非零转移边为 `(source,target,event,visible,weight)`：`(0,0,WRITE,0,1)`、`(0,1,RESET,1,1)`、`(1,0,WRITE,0,1)`、`(1,1,HOLD,1,1)`。每个 source 行和为 2。当前可见分支的整数测度按原 `J_z` 更新，不除以分支概率，也不丢 tag。最多三次观察，粗上界质量为 `2^3=8`；本正向轨迹实际是质量 1。旧 H12 的整数 hull、域、denominator 与选择语义继续适用；数值资格的 1,531 个原案例不重跑。

正向预计选择 `WRITE,HOLD,RESET` 是预登记的连接验收断言，不能作为控制器的输入或 fallback。第一步写入可把当前 error 从 0.4 降为 0，而剩余两步任一零误差策略的最大折扣调用成本仅 0.0075，故该步选择不会被未来调用费反转；第二步 HOLD 与重复 WRITE 产生同一实际值，HOLD 少两次调用；最后一步已知 RESET，使理想状态为空。此例验证真实因果消费，不证明不确定 belief 下 H2 一般优于 H0。

每阶段评分为两槽归一化数值平方误差与两项 validity 平方误差之和除以 10，再加 `(1/100)*实际 MEM calls/5`；三步按 `1,1/2,1/4` 折扣。H12 的 `F/(D*W)` 是条件模型期望，本轨迹 realized loss 不要求与它相等。setup、slot 激活、故障组、H12 本身、IPC 与 fsync 成本另列；不把微调用成本当端到端时延，也不称此值为生产总 NDU。

## ABI、编译器和来源

H12 使用已发表的公开 `HiaMomentHorizonConsumer` 与独立 task-owned service/state；实际 buffer extent 为 `432/96/0`，public wrapper 处理完整 packed u64，再交付 Core status。新 slot 按真实 `context/verify/emit/evaluate/adopt` 建立，只有一个旧代表案、两个 identity arms，各一次，零 warmup。必须逐字相等于旧 object/ELF，才复用旧数值资格。此研究 profile 本来允许 unchanged 且不要求 net benefit；结论为零优化，不改默认 scalar manifest 或 production policy。

MEM 仍调用库 `22eb4b16…` 和原桥 `7f7e756e…` 的 `68/88/68`、`ctypes.c_uint32` ABI，不借 H12 profile 代替它。原 B3 构建来源现已由 `ROOT_RETAINED_BUILD_REVIEW_V2.json` 对接：B3 image `8aeb7481…`、恢复回执 `785f230c…`、原 object/library/raw input/output 及九源均有原始记录。H12 是 ef784 公开 direct emitter；旧 MEM 是原 B3 路径。二者同源仓库不等于同一 backend/ABI。

`REFERENCE_PINS.json` 固定本片依赖字节及两条来源。原设计和旧 SOURCE_PINS 保持不动；本片的历史修正另列于 `DESIGN_AMENDMENTS_V1.md`。所有非空 `HEPTA_HIA_*` 选择都使运行停止，不清除、替换或绕过它们。

## 一个 episode 只有一个 deadline

在第一次 clock IPC 前取 Rust `t0: Instant`。同一冻结 Python helper 在 `t1` 读取 `c1=time.monotonic_ns()`，并报告 `CLOCK_MONOTONIC + boot_id + time_namespace`；Rust 收到并等待 clock 子进程结束后，在 `t2` 读取整数 ns 的 `Δ=t2−t0`。若 `Δ≥B` 即拒绝，否则用 checked 算术派生 `D=c1+B−Δ`。因为 `t0≤t1≤t2` 且两端采用已声明的同一 Linux CLOCK_MONOTONIC，`D≤C(t0)+B`。这里没有 elapsed 向下取整到微秒的延期，也没有 BOOTTIME/Instant suspend 差异。

setup 和三个 stage 全部共用原 `Instant+B`、同一个保守 D 和 epoch；阶段、IPC、库加载、slot release 都不得续期。D 是子进程的保守截止，Rust 最终交付仍以最初的 `Instant+B` 为权威；派生过程不能增加该预算。clock probe 是真实 IPC 成本，native 次数为 0。Python 在调用前后核对 epoch/currentness；Rust 在规划返回、消费前、每个 MEM 微调用及提交完成后检查原期限。普通文件 fsync 不是可中断的硬实时动作；超时检查和外层限制不构成通用实时系统证明。

每个 IPC 使用新的 task-owned 子进程组。原 Rust host 监视截止与 stdout/stderr 上界；到期只停止该组，保存实际终止事实。任何未知响应都不允许 HOLD fallback、再 acquire、重派发或另一枚 admission。若非预声明阶段的未知结果、group termination 或 public lease release 未确认，资格 roster 立即停止。对已确认原返回的预声明“扣住回复”诊断，只能由事后原件确认物理调用数；这不会让过期父进程获得一个正常返回。

若 native 失败或超时，CJ04 pending 留存。若原完整 proposal 已经形成，材料在 commit 前保存；原 completion→material fsync 的损失窗口仍存在，本片没有解决控制器记录与 owner journal 的跨域事务。后置到期可以发生在真实 commit 之后：必须保留该 commit 和成本，但拒绝及时成功声明。

## 预声明资格及成本

| 新独立 episode | H12 lease f0 | MEM 原始返回 | MEM 父进程正常收到 | 完成的决策 macro | 最终 pending |
|---|---:|---:|---:|---:|---|
| 正向三步 | 3 | 13，含 setup 2 | 13 | 3 | 否 |
| planner 后 owner reset | 1 | 2 | 2 | 0 | 否 |
| 第一个 MEM 原返回保存后改 host copy | 1 | 3 | 3 | 0 | 是 |
| 第一个 MEM 原返回保存后扣住回复 | 1 | 3 | 2 | 0 | 是 |
| H12 完整返回/release 后扣住回复 | 1 | 2 | 2 | 0 | 否 |
| 第一决策 commit 后等待原期限到期 | 1 | 7 | 7 | 1 | 否 |

上述数值是成功资格的预定断言，**不是已经测到的结果**。另有 slot 激活 2 次 H12 native 与 2 次 Core VM；因此总成功计划为 40 f0、2 VM。六个真实 clock probe 加 8 planner IPC 和 30 MEM IPC，共 44 个 episode 子调用。两个父进程 unknown 分别属于 MEM 与 planner；独立原件能确认本次诊断的物理结果，但不能把它们计成父进程正常收到的响应。

每个 episode 后另启真实 cold 进程，executor 路径故意指定为不存在；要求全部 owner state、pending、历史完整 receipt 相等，journal/witness 字节不变，0 新 native。四项 Rust unit tests只验 host grid/visible 拒绝、复制后 return 绑定拒绝和期限映射；其中 wire fixture 明确是 unit 数据，不冒充 HIA 结果。坏 grid 与零可见质量的拒绝在本片属于纯 gate 验证，不宣称另做了一次坏状态真实 owner episode。

独立 Python checker 不导入被测 Rust、HIA 或 kernel，只读完整原返回：字面逐微步核对 first/latest 的 source/command/output，核对原 material 的完整输入 digest、原 CommitV1 payload、journal frame chain、整个 receipt 及下步 actual。它不重做 H12 数值求解；该部分只复用逐字相同映像的既有资格。`witnessed_mem_checkpoint` 的边界仍是可信 live owner 与独立 witness，并不在每次读时扫描整个磁盘 journal；明确的 cold reopen 才做原完整重放。

## 执行与提交门

所有源码和协议先冻结，再由 root 静审。获准后在独立固定 base checkout 用 Rust 1.96 执行 `just test -p codex-hepta-neuron --example mem_horizon_loop`（4 项），并构建同一普通 example；真实 build receipt 必须绑定 source manifest、base、rustc release、binary SHA 与测试回执。资格运行器没有伪造该回执的默认值。native qualification 在 ROG 的已固定公开安装及新独占目录完成；不用默认服务，也不占用别人的 Rust 构建目录。

真实科学资格只执行一次；任何首次失败保留，必要修订另冻结版本。完成测试/native 后按 AGENTS 做 scoped fix 与实际 just fmt，保存范围外脏状态、原资格源、格式 diff 和 AST/字节关系，格式后不重跑资格。建议按可审阅范围拆分：协议/单元门；有界 IPC 与独立 ABI bridge；真实 owner driver；只读核查；运行协议和来源。没有任何默认 provider、scorer/Observer/Generator 新签发、训练、生产 effect admission 或 RSI 闭合声明。
