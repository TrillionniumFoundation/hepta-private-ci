# Unit9 block-local CSE：独立正常ROG资格与真实成本协议

## 待运行状态与唯一目标

本协议只针对已审新Core 408018B / 2e8d026d9c01e6b6f9a2328ff1d5bd4a1960623b4fbc5498bab310cc4b4ef089。独立scope为pft-hia-unit9-cse-native-v1-debb7f791085-20261231；candidate ID为pft-hia-unit9-cse-native-v1-20261231。metadata冻结不表示官方验证/build/native已经发生，必须待root核实际protocol/FREEZE身份。

原Unit9 Core、SO、66项资格、10次真实调用、所有negative性能与旧full48+4、trigram R2保持。此链不重新调用这些旧SO。已审driver逐字节复用，固定编译器4fd4ea8cb57663b5e5b43c10bc6ed4767c3fcb05与55源、Python/linker/lib依赖源bookend均保留。

## 顺序与精确科学计数

prepare→build→qualify→actual，各一次。每阶段必须同时通过结果status、固定协议SHA、源身份、OS明确终态和清理回执，才自动进入后续阶段。未知不视为失败重试；写失败/资格失败保存原错误与前缀，停止该版本，不自动改key重跑。

| 阶段 | 新native | 新Python bigint Gram | 核心职责 |
|---|---:|---:|---|
| prepare | 0 | 24 | 原固定synthetic fixtures与精确oracle、输入界 |
| build | 0 | 0 | 官方build_core先验证新Core，再产生新的native SO |
| qualify | 66 | 0 | 24有效、42拒绝及20个纯host拒绝 |
| actual | 10 | 20 | 两原父前缀，各1warmup+4measured；同轮两强Python |
| 合计 | 76 | 44 | 1个新HIA build；0模型/forward/training |

没有额外trap见证模块。22个checked-mul复用的失败等价由首trap证明、逐节点映射与实际地址域界覆盖；66主入口有限case不宣称触发了合法路径不可达的地址乘法溢出。详见CHECKED_MUL_FAILURE_SEMANTICS_ZH.md与对应JSON。

唯一export仍pft_unit_f64_gram9；内部helper不export。packed高32 ABI/低32 Core、两个存活disjoint allocation、input整个allocation不变与output宣告extent外全部字节不变、unaligned/partial-overlap/address-wrap及canonical门完整保留。

## 新Core的实际消费

新candidate/unit_f64_gram9.core.json按2e8d026d…固定。build读同一字节交hepta.hia_core_api.build_core；不会重新运行原make_f64_unit_gram9.py覆盖CSE。原IR、逐节点mapping、独立checker结果与源码一并作为输入pins。原driver的11个生命周期函数与已审版本逐字一致。

旧55源manifest、依赖二进制、原fullGram历史身份及原Unit9完成结果/SO均只读核验。新build有自己的artifact与result，不继承旧资格标签。官方内部验证次数不以未观测的细粒度调用计数冒报；明确一次build_core invocation及其正常source验证路径。

## 原计时口径与强基线

原桥、两个bigint baseline、fixture recipe、driver/observer字节保持，输入B两JSON原SHA不变。每次native timed path仍包括原integer rows校验、odd53编码、两份新guarded allocation、payload写入、FFI、全allocation快照/guard、canonical解码、host宽整数和共同序列化。没有新增packed cache、allocation复用或结果cache；两种Python也没有额外缓存权限。

完整in-process时间包含共同wide JSON；源文件I/O、SHA/bookend、ELF载入、journal/raw artifacts在原外层成本内，编译成本单列。它不是冷进程部署总延迟。原4轮预声明顺序、同一序列化字节、全部warmup调用单列；每父仅4measured，不声称统计显著或一般速度提升。

## 资源合同

保持原每阶段limits：prepare CPU5/6s、wall20s、AS512MiB；build30/31s、wall60s、AS1GiB；qualify20/21s、wall45s、AS512MiB；actual10/11s、wall30s、AS512MiB。均FSIZE4MiB、NOFILE128、CORE0、单核affinity、nice15。CPU是每进程rlimit，linker继承；65/69秒不是伪称整个进程树CPU quota。

正常H process_start外层timeout40/80/65/50s、MemMax1.5GiB、CPUQuota100、nice15。所有run/observer产物合计16MiB门加最终1MiB metadata保留。新metadata冻结前、阶段入口正常空间门须通过；当前文件系统空闲量仅瞬时观测，不代表user quota或跨任务预留。若写入ENOSPC/EDQUOT，保留真实失败并不启动后续科学阶段。

正常H准入与内部OS成本分别记录；没有宣称Colab/Kaggle准入。执行结束按source/terminal/SHA全量封存，V8与Library/Git按可公开白名单分离。当前协议准备不构成任何新性能结论。
