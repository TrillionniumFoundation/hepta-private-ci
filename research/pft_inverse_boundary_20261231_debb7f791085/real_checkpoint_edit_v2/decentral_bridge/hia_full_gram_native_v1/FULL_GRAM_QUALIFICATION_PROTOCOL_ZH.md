# 完整六 limb Gram：冻结资格协议

## 状态与目的

本目录为完整 Gram 内核的新有限资格，不复用原组件的成功结论。冻结时只进行 Python 源码语法编译和文件身份核对；没有运行合成 oracle、HIA verifier、HIA 编译或 native 程序。既有 144 项 primitive 资格只作为只读前置材料。

正式执行须先审阅本协议、四份新 Python 源和固定 Core。执行顺序为 prepare → build → qualify → actual，各目录 create-only；fixture/workspace/result/terminal/COST 关闭后或关闭前 flush+fsync，并同步目录；失败保留结果、stderr、逐调用进度和 OS 终态，不能覆盖或自动再试。q224 的本地恢复批次继续暂停；独立云 q224 正常 execute，旧云 UNKNOWN 请求不改。

## 固定来源

| 材料 | 字节 | SHA-256 |
|---|---:|---|
| 完整 Core | 70,224 | 586c302a215169e6d7b895be4a557361c5fbcd83a25686a170287f58cd926fd0 |
| 既有 lifted payload | 111,267 | 7850c3846593ea1512b0412c5e928be88abe64a156dbab521df105a2fd276e3b |
| 55 文件编译闭包 manifest | 16,100 | dbeec747ad32590b41b41a631aad0efdb1600601b50feabd862eccf5ccd537b2 |
| 原完整控制器 | 19,834 | 9cd4cd9f373425cd18c014c2d479bea979d21683ffeaddcf3825278049302a6b |
| 原外层 observer | 4,109 | 90360f17cad6d19042d7c337ef62c796cac601bdbfe31a23b1856b59ee27283a |

编译器来自 TrillionniumFoundation/Hepta 固定 commit 4fd4ea8cb57663b5e5b43c10bc6ed4767c3fcb05，闭包总 748,849 B。生产者为 hosted-python，目标为 direct Linux x86-64 native。冻结程序对 55 文件及宿主 Python、linker、libc 链逐字节 hash；不导入 HIA 进行准入。原本地历史 Python 为 13,363,368 B。本新 ROG profile 独立固定实际 Python 3.14.4（7,477,160 B）及新的 linker/libc 身份，详见 ROG_HOST_BINDING_DELTA_ZH.md；宿主只读上限仍为 16 MiB。相同 Core/55 源不意味着新 Python 行为已验证。

新控制器逐源码保留原 read、digest、write_new、PDEATHSIG/resource/owned-child/WNOWAIT/唯一 reap 等 11 个函数。freezer 通过 AST 提取原函数文本并要求相同，不把“类似逻辑”当原回执。新函数负责完整核 ABI、夹具来源和四阶段关联；单独受审。

## 输入域和规范输出

输入是 LE64 的 m、k、N[m]、Z[m×k]。要求 1≤m≤32、1≤k≤33、0≤N<2^52、−2^62<Z<2^62。Z 用 i64 补码传递。输入精确字节 8(2+m+mk)，最大 8,720 B。

工作区固定 33,680 B，即 4,210 words。前 561 words 为符号，再 3,366 words 为六个 base-2^31 limbs，组成 3,927 words 的规范输出。最后 283 words 是 scratch，不能要求运行后全零，也不能计入 Gram 数值等价判断。k<33 时未用规范槽必须为零。

单项部分和严格小于 2^181，六 limbs 的容量为 2^186。digit 乘法、旧值和 carry 临时和至多 2^62−1。静态算术论证已由独立 peer 阅读；尚不能替代完整 Core verifier 或 native 运行。

## 唯一 native ABI 与真实 owner

编译参数必须精确为 foreign_buffer_exports=(("pft_gram6",33680),)。ELF 对外导出仅 pft_gram6，未定义 import 仅 abort。函数签名为四个 pointer/u64-length 参数；返回 ctypes.c_uint64，高 32 位为 ABI 状态，低 32 位为 Core 状态，两层分别核对。不能将 ABI_ALIAS=4 等高位错误截成低位零。

每次调用保留两个同时存活、实际不重叠的 allocation，每块 33,728 B：16 B 首 guard、33,696 B body、16 B 尾 guard。无效 alias 用输入 allocation 的真实指针构造，第二块 allocation 仍存活；不制造无效地址假装有效内存。unaligned valid 分别用输入 +1、输出 +3。最大测试 extent 33,681 B 仍位于真实 body 容量内，但必须由 ABI 拒绝。

有效调用检查整个 input allocation 不变；输出 workspace 之前及之后全部字节不变；规范输出所有符号、limb、zero canonicalization、unused slots 和 oracle 相等。外部拒绝必须让两个完整 allocation 原样。内部错误可留部分 workspace，但绝不进入成功路径。

新进程拒绝 HEPTA_HIA_*、LD_PRELOAD、LD_AUDIT。编译时核 selected owner=None、active owner=None、native implementation identity=b""。只引用 reference 源码 SHA 不足：build 使用非修改的 Python call profiler，观察 normalize_exports、emit_wrapper 及两个 reference 函数的真实调用，每次核 owner 与实际函数 code/source 身份；记录前后状态及四个计数。编译后关闭 profiler。不修改编译器函数或选择器。

## 四阶段及资格矩阵

| 阶段 | 工作 | 通过门 |
|---|---|---|
| prepare | 生成一次合成 Python 整数 oracle，封存 48 case | 20 有效、28 外部拒绝，原 payload SHA 相同，0 native |
| build | 原 HIA verifier、direct native emitter 和 linker | emitted-not-executed、唯一 export/import、真实 wrapper owner、固定产物 SHA |
| qualify | 48 次独立 native 调用，每例一次 | 全部状态、规范值、canary 和 source/image bookend 通过 |
| actual | 两父各 28 行及补 4 个零权行的 32 行，共 4 次 | 每次 561 项全部相等，同父 28/32 规范前缀完全相等 |

prepare 的生成文件由对应 result 的 bytes/SHA 绑定。新 supervisor 终态绑定 result 的 bytes/SHA 和 protocol SHA；依赖阶段核 phase、成功状态、协议身份、result 身份、OS exit 0、terminal_confirmed、无 timeout/cleanup/supervisor error。native 产物使用持有的文件描述符完成 dlopen，调用前后核原 bytes；实际阶段须使用与资格阶段同一产物 SHA。

20 个有效合成案例：

- 最小 1×1；最大 32×33 的域边界；32×33 全零权重；32×33 全零 source。
- 负 cross；大数 cross 完全相消；2^171−1 的跨六 limb borrow；1−2^171 的负号翻转。
- 零项保持、相消后负值、1×33 宽行、32×1 高列。
- 六组固定 seed 随机形状：(1,2)、(2,3)、(7,16)、(16,17)、(28,33)、(32,32)。
- unaligned input、unaligned output 各一例。

28 个拒绝案例：6 个维度、2 个权重、4 个 source 界、6 个 input length、4 个 output length、4 个 ABI extent/null/null/alias、2 个末尾非法值。末尾非法案例验证先完整检查输入再清工作区。ABI 地址 wrap 与 partial-overlap（非 exact alias）不是本有限案例集中的测试；本 harness 不传伪造悬空地址，不能将 48 例泛化为完整 backend refinement 证明。

真实资料始终只有两条既有 lifted 记录，每条 28×33。actual 从原 payload 解析规范 decimal strings、原 exponent/source pins 和已有 upper_triangle，不用 Python 再算真实 Gram。每次都把该固定 561 项编码为规范 3,927 words 对照。补零行是同一记录的边界等价检查，不是新独立样本。

## 资源与成本

| 阶段 | CPU soft/hard 秒 | AS | alarm wall 秒 |
|---|---:|---:|---:|
| prepare | 3 / 4 | 256 MiB | 10 |
| build | 30 / 35 | 512 MiB | 45 |
| qualify | 10 / 12 | 512 MiB | 20 |
| actual | 5 / 7 | 512 MiB | 15 |

每阶段单 CPU affinity、nice 15、FSIZE 8 MiB、NOFILE 128、CORE 0。4 个 leader 的 hard 上限相加为 58 CPU 秒，但 RLIMIT_CPU 是每进程门，不能宣称它是 linker/所有后代的全局 CPU cgroup 配额。observer 记录 recursively reaped descendants CPU；supervisor 的 owned group wall/cleanup 边界单独存在。每调用 perf_counter_ns 只给一次 wall 观察，不作稳态 benchmark 或端到端加速结论。

每个 m=28,k=33 调用静态 digit multiplies 129,360、row-end carries 64,680；m=32 时分别 147,840、73,920。四次实际调用合计 554,400 / 277,200。这些是 loop 静态次数，未包含地址、符号加减、清零、验证、ABI、Python、编译或存储成本，不是实测硬件指令数。

source/fixture/result reader 单件 4 MiB；host 16 MiB；retained artifact 预计不足 16 MiB，实际归档逐件报告。20 个有效 synthetic workspace 和 4 个 actual workspace 单件 33,680 B。失败至少保留逐调用 BEFORE/PASSED 前缀、异常及终态；进度文件 flush+fsync。若 executor 丢失又无终态，保留 UNKNOWN，不从进度推导完成。

## 结论范围

成功也只闭合本本次 ROG 实际宿主、固定完整整数 Gram 内核、有限输入案例和两份既有 lifted 记录的 native 对照。源/context/exponent 的 Typed 准入仍沿用独立已有链条，没有被整数核替代。没有 self-hosting、native Typed 全流程、物理分布式节点、Colab/Kaggle 准入、q224 完整840块组成、训练或模型部署结论。固定 Core 和 55 文件编译器未更改；0 新模型加载、0 forward。

完整原件与失败回执为私有，尤其 reference payload 和工作区不能进入公开 Git。可公开材料限源码、协议说明、去数据化计数/成本/身份和独立 peer。每次执行前先把源码和输入归档到 Library/V8；执行返回后同样保存完整结果。暂无任何全核执行成功声明。

本 profile 计划使用正常 HeptaRuntime h.process_start 执行每阶段；是否实际准入由该阶段正常 RPC 回执证明，协议本身不是准入回执。不得将它写成 Colab/Kaggle 运行；也不得把已发生的正常 H 宿主执行写成“没有 HeptaRuntime 准入”。原 local draft 的五个 Git blobs 完整保留。
