# Unit F64-dyadic HIA Gram：独立资格与成本协议

## 状态与执行顺序

当前仅源码生成、Python语法、自有SSA结构检查。尚无本版本official HIA verifier、compile、Gram或native执行。旧full48+4及三Gram R2的48次调用全部保留、不复跑。工具链固定Hepta4fd4ea8cb57663b5e5b43c10bc6ed4767c3fcb05的55源；main前进不改变冻结身份。

新ROG私有scope为pft-hia-unit-f64-gram9-v1-debb7f791085-20261231。使用正常h.process_start与实际host依赖、资源回执。这是同宿主成本研究，不称Colab/Kaggle admission。完整物理M云批次另行进行。无凭据、生产服务/gate或旧UNKNOWN修改。

完整源码和实际protocol/FREEZE SHA由root复核后，按prepare→build→qualify→actual各一次。下一阶段要求前阶段固定成功result、相同protocol、result SHA、OS terminal exit0、唯一reap且无清理错误。create-only输出；失败保留prefix、成本、原错误，不自动换key重跑。

## 固定身份

Core165750B：293523c2ad22ae8a197968c20dad76cc1d8829ad5cb52137ad6fa375f66a711f。
生成器19082B：fa404d638d1b8ce8a706c3289e678084fedbc55ed41bbe46151c5d8cc533720a。
原bigint reference7378B：662358537b995adbb0ccb96984d29765c39be632e09ad859bae2614ef91ca063。

原两份B JSON为40145B/6b97fda536d8995c4d98f213a082169d6dfde539a155238d2de9770d6df428b8与40151B/acd84f6a7fab8ce7bed13cb45dbae6e8098769acc828bc915334b81a46be0d9c。完整header、source pin、32×32、unit N、E124/den248、rows/cols0..31、无残差/量化逐值核对。从已hash的同一raw bytes解析。

所有源、原输入、55源、实际Python/ld/libc前后bookend。新native image以hash、ELF唯一export/imports和存活只读fd绑定，调用后重读同fd。旧SO只核历史身份，不加载、重编或调用。

## 资源与完整账目

| 阶段 | CPU soft/hard | AS | wall | 新科学工作 |
|---|---:|---:|---:|---|
| prepare | 5/6s | 512MiB | 20s | 24个合成bigint oracle；0native |
| build | 30/31s | 1GiB | 60s | 一次official build_core；0native |
| qualify | 20/21s | 512MiB | 45s | 24有效+42拒绝=66native；20纯host拒绝 |
| actual | 10/11s | 512MiB | 30s | 2父×(1warmup+4measured)=10native；20bigint Gram |

总native上限76、bigint Gram44、model/forward/training全0。CPU rlimit按进程实施，linker继承；65/69s加总不是额外进程树quota。递归reaped observer另记完整成本。child一核、nice15、FSIZE4MiB、NOFILE128、CORE0。正常H外层timeouts为40/80/65/50s、MemoryMax1.5GiB、CPUQuota100%、nice15。

所有run/observers工件总门16MiB、单4MiB、native artifact另≤1MiB。工件门是已写prefix检查并预留1MiB最终metadata，不伪称文件系统写前配额。首次phase核至少17MiB可用盘。oracle/完整allocation/journal/result/terminal/COST均flush+fsync并同步父目录。后续ZIP打包成本另计。

## 固定资格

24有效案例涵盖：最小一/零、32×33全零和最大域、shift123、odd53无shift、负cross、精确抵消、借位保号/翻号、抵消后变负、零项保留、耦合shift边界、remainder pair grid、最高product bit、32项top limb、负前缀后抵消、四份固定seed/shape，以及input/output/both三类非对齐。全部k(k+1)/2值与prepare冻结的exact oracle比较，并核全部未用slots。

42拒绝为6维度、6input长度、4output长度、8ABI、3高保留bit、3非规范零、2偶尾数、4shift124..127、3耦合界、3末项非法。8ABI包含两个extent、两个null、exact alias、partial overlap、两个address-wrap，必须精确匹配预声明高32/低32状态，不能以泛nonzero通过。

wrap使用数值pointer2^64−8；静态固定ABI先判断地址加法carry，在Core前返回3。null/wrap不声称有效pointer是存活allocation。两份backing allocations始终存活且互不重叠，另记effective pointer关系；overlap案例显式故意重叠。外部拒绝要求两份完整allocation不变。有效调用要求全input不变、output声明区外所有字节不变（包括非对齐slack）。保存完整allocation原字节供独立复核，不只hash。

20纯host拒绝覆盖源类型/range/一般124-bit超尾数域、workspace长度/可变类型/sign/signedzero/digit/top/unused/负对角，以及高32/低32status、超u64和bool。0native。内部helper不export；internal error可能partial write，与上述外部拒绝范围不同。

## 真实计时与预声明比较

每父各3算法先warmup一次，计入成本与调用数但不计4轮中位。固定4轮为：native,rowwise,columnsum；columnsum,rowwise,native；native,columnsum,rowwise；rowwise,columnsum,native。每个baseline两次先于、两次后于native，不称全部6排列counterbalance。

两种Python bigint使用原样函数体、原globals及原range验证；不把新odd53额外成本塞给baseline。每次值和相同decimal JSON bytes必须完全相等。保存全部wall/CPU样本、两基线中位、预声明较快基线中位和native比值。

native计时含原整数验证、odd+shift编码、guarded allocations、一次FFI、完整allocation检查、九limb解码和边界门。共享JSON序列化单列并计入总wall。源I/O+hash、ELF载入、durable journal/原件写入在path timer外但计入完整worker/observer。FFI窗口单列，不当端到端速度。短CPU窗口为0或量化不等于零CPU。

性能判据是每父native总wall中位/两基线较快中位；<1仅表示这份固定样本较快。即使两父都<1，不推出统计显著性、冷启动摊销、跨host/shape或训练更快。正确而较慢是有效完整结果，不能换弱baseline。新compile是独立成本，不默认摊销。旧R2的11–12倍慢结果保持。

## 生命周期、保全与非声明

11生命周期函数逐文本复用：PDEATHSIG、same-parent/starttime/PGID/session、WNOWAIT、reap前owned-group清理、唯一reap。observer不发PID/group信号。H原job回执、内部terminal、递归成本分开保存。

新源/协议/原输入/逐项工件/失败prefix封存V8/ROG、最终Library。公开白名单只有源码、合成recipe、证明/协议和聚合结果；私有B、allocation原件、账户与H回执不进Git。不声称完整物理M、Typed来源验收替代、backend refinement、self-hosted编译或去中心化训练效率已经闭合。
