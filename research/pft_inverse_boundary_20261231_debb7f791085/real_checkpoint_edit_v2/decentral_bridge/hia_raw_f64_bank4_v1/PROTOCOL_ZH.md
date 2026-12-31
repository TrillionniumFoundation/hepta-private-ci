# 原始 F64 + bank4 单次有限资格与同源成本协议

本协议只用于一个新的独立 ROG scope。先冻结完整源码、Core、原始输入和正常宿主身份，由 root 审阅后才可依 prepare→build→qualify→actual 各执行一次。没有获批新资格前，只允许源码生成、语法与结构检查及只读来源绑定。任何失败保存完整失败和前缀后停止该身份，不覆盖、不自动重放，不重跑 packed-bank4 中间版本或历史科学批次。

## 固定调用账

| 阶段 | 内容 | native 上限 | 直接 bigint Gram |
|---|---|---:|---:|
| prepare | 固定26个合成有效输入的独立原大整数 oracle；生成全部72项 fixture | 0 | 26 |
| build | 一次新 Core 的官方 build_core，固定原55源编译器与 byte-wrapper owner | 0 | 0 |
| qualify | 26有效、46拒绝、另20 host拒绝 | 72 | 0 |
| actual | 两父各一次预热和4次 measured native；两个强Python各相同轮次 | 10 | 20 |
| 合计 | 一个新编译身份，0模型/forward/训练 | **82** | **46** |

有效集合为旧24个数学案例精确编码为合成 F64，加原始 ±0 组合和 E899/950/951/1022 网格边界。它们是新 ABI 上重新限定的有限资格，不借用旧通过标签。拒绝集合含24个 ABI/形状/长度项（6维度、6输入长度、4输出长度、2范围、2空指针、精确重叠、部分重叠、2地址回绕）和22个数值项（正负 qNaN/sNaN/Inf/1/最大有限值/最小与最大次正规值/最小normal/2^-125/E950奇尾数，及最大输入末项的 NaN、离网格值）。

所有 native 返回读为 u64：高32位 ABI 状态、低32位 Core 状态逐项精确核对。两个真正不重叠且存活的 allocation，前后护栏与未对齐 slack 全部核；有效输入也要求整个输入 allocation 未变。外部拒绝要求两 allocation 完整不变，内部错误不作这个保证。有效输出比较全部规范上三角、unused slots 为零、sign0 当且仅当九limbs全零、digits<2^31、最高digit<32、单位源绝对界及非负对角；scratch 不当作数学输出。

## 源、宿主和运行门

唯一 ELF export 为 pft_unit_f64_bytes_gram9，buffer extent=46656；imports 仅 abort。保持固定 compiler commit 4fd4ea8cb57663b5e5b43c10bc6ed4767c3fcb05 与55文件/748849字节原闭包，真实 ROG Python/ld/libc 身份复核。旧 SO 仅原件只读验证，不加载或重编。

每阶段 source 和 protocol 前后 bookend。build 实际观察未选中 hosted-Python reference byte-wrapper 的 dispatch owner，而不只写一个源码 hash。源作用域拒绝 HEPTA_HIA_*、LD_PRELOAD、LD_AUDIT 与优化 assertions。原11个生命周期函数正文保持，WNOWAIT 同身份观察、唯一 reap、PDEATHSIG、PGID/session/starttime 绑定和失败清理原样保留。

| 阶段 | CPU软/硬秒 | wall秒 | AS |
|---|---:|---:|---:|
| prepare | 5 / 6 | 20 | 512MiB |
| build | 30 / 31 | 60 | 1GiB |
| qualify | 20 / 21 | 45 | 512MiB |
| actual | 10 / 11 | 30 | 512MiB |

各阶段单CPU affinity、nice15、单文件 FSIZE4MiB、NOFILE128、core dump0。CPU65/69秒是每进程限额之和，不声称进程树聚合配额；linker 继承限制，实际递归 children CPU 另计。正常 H process_start 外层 timeout 为40/80/65/50秒、memory_max1.5GiB、CPU100%。这是正常 H 的指定 ROG 进程，不是 Colab admission。

run 与 observers 全阶段产物预算16MiB，首阶段前正常可用磁盘至少17MiB。每个产物≤4MiB。累计预算在写入后核前缀并预留1MiB最终元数据，不伪称文件系统 quota。82调用的双 allocation 原件约7.66MB，26 oracle约1.17MB，另含 fixture/journal/结果/编译元数据。完整原件分阶段归档，最终 V8、Library 和 ROG 多份保全，公开仅白名单源与聚合。

## 公平的实际比较

同一个父的同一 immutable 原始 F64 bytes 供三种方法；不把一方的编码/解码移出计时，不给 native 单独缓存权限。每父 warmup 为 native→rowwise→columnsum；4轮顺序固定为 N/R/C、C/R/N、N/C/R、R/C/N。完整6排列 counterbalance 未覆盖，不作显著性或普遍速度结论。

每次完整路径计入：本方法输入域验证/转换、其计算、native 分配与完整护栏检查/规范解码，并追加同一 host-wide decimal JSON 序列化。主比较是 including_serialization_wall_ns 的4样本中位数，和事前两种强Python中的较低中位数比值；CPU短样本可能分辨率为0，不能解释为零成本。每父的新输出还须与历史同源40652/40653字节规范结果的完整 SHA 一致，不能只比较三个新实现彼此相等。

实际阶段包含 source load/identity 与 byte oracle 准入、ELF load、所有原始证据写入；递归 outer CPU/wall 包含这些活动。后续 ZIP 打包另计，不冒充已在 per-call 或 outer-phase 计时中。编译成本单列，不暗中摊销。既有 CSE 完整路径约3.06/3.11倍慢于同轮Python、旧三Gram约11–12倍慢均保留；源码工作量减少不预判新速度。

## 范围

该新候选只检验两个父各前32×32的原 B 单位 Gram。未完成全部768×224物理先验，未代替 Typed 的原始来源和 PSD 验收，未证明物理分布式效率或模型训练加速。后续若提 packed 缓存或 batch 复用，必须另冻次数、首次成本和双方同权权限；本次无此摊销。
