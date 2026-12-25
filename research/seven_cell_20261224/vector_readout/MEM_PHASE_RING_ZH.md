# MEM 目标相位环：有限状态合同与 HIA 开发

2026-12-25。此切片把“按目标时刻读取历史”明确成有界整数状态操作，不改变冻结 R5 的状态实现、拟合规则或数据结果。当前源码已完成真实 HIA 编译、11 项原生门禁、独立审阅和有限成本测量；原始失败与修复前记录均保留。它是 MEM 的独立原语，还未接入 ordinary Agentd。

## 状态与输入

`mem_phase_step(tick, features, period, state, current, output)` 只处理一个已经编码的观测。features 在 1–64，period 为正 u64 时钟间隔；输入为 features 个 `[0,2Q]` 的 u64 little-endian word，表示偏移 Q 的 signed Q24，Q=2^24。时间用显式整数 tick；kernel 不读取系统时钟、原始浮点量或外部服务。

环容量固定为 P=168。state 恰有 `8+168*features` 个 word：

| Header 下标 | 含义 |
| --- | --- |
| 0 | magic `0x484d5031`，MEMP 协议 V1 |
| 1 | features |
| 2 | period |
| 3 | 最近一次 tick |
| 4 | 当前连续段中的有效行数，封顶 168 |
| 5 | 下一写入槽，0–167 |
| 6 | 已接受的时间缺口数 |
| 7 | reserved，必须为零 |

全零 state 是唯一未初始化编码。初始化之后，header 中 count 为 1–168；count<168 时 next=count；满环允许 next 为任一合法槽。全部历史 word 都必须处于 `[0,2Q]`，包括尚未有效的槽。初始化输入不继承旧历史。

时钟必须严格递增。相邻 tick 差等于 period 时延续；差不等于 period 时先开始新段并增加 gap_count，再加入当前行。缺口后只存在一行有效历史，旧物理槽可以保留，但不输出任何旧段值。gap_count 加一溢出、非递增 tick 或非法状态都拒绝。

output 至少有 `4+2*features` 个 word。前四项为 ready、count、next、gap_count；随后是两个滞后向量。ready=0 时两向量均为编码 Q，即数值零；它们不能被当作有效预测。ready=1 时输出本段 `t+period−168*period` 与 `t+6*period−168*period` 的已编码向量。尾部不使用的 output bytes 保持原样。

## 索引推导与不变式

设追加本次输入后的 next 为 q。满环时 q 指向最旧行，其时刻为 `t−167*period`。因此第一目标的周滞后在 q，第二目标在 `(q+5) mod 168`：

\[
  t+h\Delta-168\Delta=t-(168-h)\Delta,\qquad h\in\{1,6\}.
\]

这两个位置都先于或等于当前时刻，且属于同一连续段；未来观测不参与当前输出。追加前的 next 是本次写入槽，写入后才增加并取模，避免把第一滞后错误读取为 t−168。

归纳基础是全零状态接收第一行：有效 count=1，next=1，ready=0。归纳步中，无缺口时只覆盖 next 指向的最旧槽，count 封顶，next 前进一槽；历史顺序保持。缺口时重新从槽零追加，重新满足归纳基础。由此得到 count、next、窗口次序和目标时刻的一致性。

在正常返回成功时，此操作只复制 Q24 word，不做浮点计算、重归一化或舍入，因此在已编码输入之外增加的数值误差为零。若外部以 ties-to-even 量化未裁剪坐标，读取该坐标的误差仍不超过 `1/(2Q)`；这是编码误差，不是任务预测误差。固定归一化 N0 下，可以在写入时编码一次；动态 N1 必须保留足以按新坐标重编码的原始状态，不能直接沿用本合同。

## 拒绝与恢复

所有形状、extent、输入域、完整已有状态域、header、时序及 gap 溢出检查必须在首次 state/output 写入前完成。合法尺寸上界保证内部索引乘加不会溢出。拒绝时两个可写 buffer 都保持原字节；读取输入和外部 guard 始终不变。foreign wrapper 还须拒绝 writable buffer 的别名、无效指针和超限 extent。

持久恢复保存完整 state bytes、features、period、profile/image 身份。在同一语义版本和相同后续输入下，确定性单步函数归纳保证所有后续状态和输出相同；这仍需要原 journal/owner 对“哪个快照获准”作决定。单独的快照或摘要不发放 source/CURRENT/FinalUse 权限。

时相归纳的起点是零态合法演化，或原 owner 认可的可信恢复状态。仅通过 header、完整 word 域与摘要校验的外来状态，不能证明其中的历史实际发生。kernel 读取过去槽位，不计算说明式中的未来 `t+6*period`，因此没有引入未来时间乘加溢出的执行路径。

## 费用与角色范围

完整状态验证需要 O(168d)，复制与读取需要 O(d)，状态空间 O(168d)。这项代价必须列入单事件 native 测量；不能只报两个滞后 load 的成本，也不能把离线 batch 吞吐当作在线延迟。Python 包装、buffer 复制和主映像 bootstrap 另列并纳入完整调用费用。

本切片属于 MEM 的确定性快状态原语。它不学习写入/遗忘策略，不证明预测收益，不代替慢记忆或 durable owner，不把 168 小时假设推广成生物神经元通用时常，也不自动接入 R5 或 ordinary 产品路径。

## 本轮实际执行与独立发现

[构建记录](results/mem_phase_build_v1.json)来自固定、干净的 Hepta
`62649f3b05e84ef1309837de52958ca6df8fb923`。HIA 源码为
`c4d9418ceb7820d3971bf9f8a46189e214d29b79560c692a31abea5657b52816`，
主 ELF 为 `11478bb4b93ea8f4632d94e9fa96fc4a4f69c9e583c72f6f78a2235d30f797ae`，
31,848 bytes；首次编译 exit 0，外层计时 0.357146 秒。实际镜像身份见
[mem_phase_image_v1.json](results/mem_phase_image_v1.json)。

首轮 [10 项门禁](results/mem_phase_tests_v1.json)通过后，独立审阅注入了原生调用成功返回之后的
解码 `MemoryError`。旧包装先发布新状态、后解码，异常未使 owner 失效：调用者没有获得结果，
owner 却允许 snapshot 和下一步。这是实际的状态发布缺陷，不能由数值核正确性排除。
[原始失败记录](results/mem_phase_post_native_failure_v1.json)包含执行脚本、原输出及两次确定性调用；
[旧 adapter 全文](results/mem_phase_adapter_source_v1.txt)和[旧测试全文](results/test_mem_phase_source_v1.txt)保留。

修后 `PhaseRing.step` 先完成解码，再发布状态；原生返回、状态处理、解码与发布位于同一异常保护内。
仅对 `call_raw` 已验证两个可写 buffer 原字节不变的原子拒绝保留可继续使用的状态；
其它不确定异常使 owner 失效，拒绝 snapshot 与后续调用，交回原恢复层处理。
同一 owner 的并发进入显式拒绝，不能依赖 ctypes 调用期间仍持有 Python GIL。

当前 [V2 原始门禁](results/mem_phase_tests_v2.json)为 **11/11、exit 0**，
2026-12-25 16:18:22.766323–16:18:23.547225 UTC，外层 0.781009 秒。
测试包装源码 `7be4be538f1cf0e904c5748a7dafb79839b9d3851925528a9ae7ba0e5d45fdc3`，
测试源码 `c91f63288f4db81836b1ea6283dc6b1be9a64a276c5f62098165c96ba6ff3e7c`。
HIA 源码与主 ELF 未因该修复改变。

| 实际核对 | 结果与范围 |
| --- | --- |
| 独立 deque 参考与绝对时相 | d=1/4/64，多轮回绕、167/168 就绪边界、缺口重暖及 word 两端值逐位一致 |
| 拒绝原子性 | 错误 shape、长度、任一历史或当前 word、header、clock、gap 溢出均在写前拒绝；两个可写 buffer 不变 |
| 真实 foreign ABI | writable alias、null、extent 超限实际拒绝；input 与 guard、未用输出尾部保持 |
| 最大时钟 | u64 边界、非递增拒绝及最大 gap_count 的连续步均按合同执行 |
| 冷恢复 | 新 Python 进程重放 338 步；逐步输出和完整最终状态字节相同 |
| owner 异常与并发 | 实际忙状态拒绝；原生后解码异常不发布状态、使 owner 失效，随后不再调用 kernel |
| 主映像身份 | 错误 pin 拒绝；路径替换或删除后仍使用已经持有的 sealed 原字节 |

V2 共记录 parent guarded 调用 4,016 次、直接 ABI 拒绝 9 次、恢复子进程调用 338 次；
这些是数值、生命周期与恢复检查的调用数，不是训练迭代或独立任务数。
最大合法 state/current/有效 output 分别为 86,080/512/1,056 bytes。
独立审阅核对了首次写入后的索引与算术界、时相、恢复范围及修复源码，未重跑完整随机资格或真实数据。

## 固定成本基准：保留较慢结果

[基准源码](benchmark_mem_phase.py)固定每维 2,048 个事件，period=3,600，第 1,024 个零基事件出现
7,200 的时钟差。每条路径先作一次正确性检查、一次预热，再作五次计时；方法顺序轮换，
完整输出和末态在计时后再次核对。[V2 原始记录](results/mem_phase_benchmark_v2.json)保存全部墙钟与 CPU 样本，
[可读表](results/mem_phase_benchmark_v2.md)列出五次样本。修复前 V1 原记录和对应脚本全文另存，没有挑选较快一次替代 V2。

| d | 预分配 foreign ABI，ms/2,048 事件 | 完整 PhaseRing，ms/2,048 事件 | deque 参考，ms/2,048 事件 |
| ---: | ---: | ---: | ---: |
| 4 | 19.002906 | 48.410732 | 2.693591 |
| 64 | 281.361932 | 364.151480 | 20.214627 |

上述均为五次中位数。完整包装为 23.638053 µs/事件（d=4）与 177.808340 µs/事件（d=64），
包含打包、分配/复制、guard 检查、owner 锁、真实调用、解码、全部输出收集和最终 snapshot。
预分配 ABI 没有逐事件 Python 打包与 guard 扫描。原生 kernel 仍在每个事件重验全部 168d 历史，
deque 只验证新输入和时钟、信任私有历史；三路的校验边界不同，不能将这里的差值全部归因于语言。
在已测路径中 HIA 没有快于 deque，不能声称在线加速。

首次 sealed image bootstrap 22.029315 ms、依赖导入 24.596061 ms，完整新子进程 6,439.443903 ms。
外层残差 81.970299 ms 混合启动、输出传输、退出和调度，不是纯启动耗时。
原生调用总数 57,344（两条原生路径各 28,672），均为合成状态成本与一致性测量。
13 份依赖/资格文件与主 ELF 在测量前后摘要一致。

## 接入下一步

首先由现有 MEM owner 持有状态和版本，在真实源权限有效区间内完成读入，再经原 journal/witness
提交结果与新状态。原子拒绝和不确定异常须走不同恢复分支。所有权已建立后，才研究在可信私有状态内
以局部校验替代逐事件完整扫描的独立 profile；旧严格入口保留，不能仅为加速静默删掉已有验证。
动态归一化、任意 horizon/period 配置和长期写入策略需要各自的新合同与同信息对照。
本切片提供的是可运行、可恢复、明确计费的状态原语；R5 的预测收益仍来自其冻结的 Python 状态路径。
