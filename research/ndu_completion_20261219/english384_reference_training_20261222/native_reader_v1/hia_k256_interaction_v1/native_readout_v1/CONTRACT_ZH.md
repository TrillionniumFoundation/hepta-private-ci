# 原 HIA K256 ELF：一次有界原生读出与参考值差分候选

**状态：完整可执行源码与固定请求，尚未执行。** 本候选只加载并调用已通过 split-carry 181 项检查的同一个 ELF；不重新生成 Core、目标文件或 ELF，不增加 SMT 查询，不运行模型、拟合、编码器、完整 actor 或 Cell。

## 1. 原件确认与尚未执行的原因

原完整证明包是 hepta-private-ci 的 blob `e0ccfc348bfa41e1c566f4bf584a50562c3a44c3`，2,512,929 B，SHA256 `1f0c27cc1d87e359dab34dcae8ab7460697f37ddbc41e550477ee5935d81df28`。其中 365 个原始输出已被 Root 独立接受，研究提交 `f4b510f67ee693141a095382cc06e0258cd01b08` 保留该接受结论。

原证明 H 为 x230 / `1a2b89adc9d-49c7-5e1`，request digest `9de0045ad21a77644c83b629aff502de318f8c4cf2084e4b5e14cb5fffd43d0b`。181 项结果是 1 SAT、180 UNSAT、0 UNKNOWN；组成仍是原四义务、三项分区条件和 174 个终端交叉 cell。

原 `BOOTSTRAP_RESULT.json` 明确记录 `target_ELF_executed=false`，而 `native_Z3_called=true`。原 `ARTIFACT_RESULT.json` 的执行授权项明确为 `serialized_receipt_authorizes_execution=false`，其 execution_authorization 是 not_granted。该阶段的范围是使用真实 Z3 本地库完成模型中的语义验证，未发起目标 ELF 调用。没有证据表明原生调用曾因 CPU 不支持而失败。本次新请求须经 Root 审阅后才执行；旧证明回执本身不会代替这个授权。

| 原件 | bytes | SHA256 |
|---|---:|---|
| ORIGINAL_CORE.json | 12,706 | 030bae1685ddd0bc51ae90938cea47f417d1fba797d632bf50ec90f7495dd5c3 |
| ORIGINAL_OBJECT.o | 2,040 | 051dd27c3f86ace5781fd8f27e9ef114f557ff37fea80a628cf8603fab323c13 |
| ORIGINAL_FINAL.elf | 13,712 | 907ac8c2e1d7fbd1faf169814cf6e87ffcab82344374e8b8ef14a7285727a2dc |
| 原 ARTIFACT_RESULT.json | 184,400 | 12732f6e11010277a9ea8fbad244735a743e739d91d11e1b8b934a698171adfc |
| 原 BOOTSTRAP_RESULT.json | 67,905 | 0ce93bf8629c33770f367494f3da258488e51807a6eb4985e24cdeb4a62a744f |
| 原 OUTPUT_MANIFEST.json | 64,085 | 9f05cef0e6d186043580db301487ae58fbe67839d9b9757f6040b090c3668c97 |

Core canonical SHA 是 `c5b74afd73dc375f3e502e786ca9dd0680eb89f222e10cb71eb69ccffa0f1539`。原 BUILD receipt 的已知 pin 是 8,319 B / `9f83fd0570acef218e5e12984e1dff55f74573dfc28e754e47688006890653b0`，发射 H 为 x230 / `1a2b73b7081-d253-3d3d9`。本候选复用了 Root 已保留的该构建来源；这次又独立读回并核对了三份实际 subject 的完整 bytes/SHA。没有重新调用 emitter、compiler 或 linker。

## 2. 确切功能及 ABI

令 \(Q=2^{24}\)。实际函数是：

\[
\texttt{uint64\_t k256\_j(uint64\_t left,\ uint64\_t right)}.
\]

其参数是两份已量化投影的**非负偏移编码**。若原投影 \(l,r\in[-8Q,8Q]\)，应传入

\[
left=l+8Q,\qquad right=r+8Q.
\]

两参数都必须在 \([0,2^{28}]\)。Core 中 cut 为 \(8Q-8192=134209536\)，因而 \((left-cut,right-cut)=(l+8192,r+8192)\)。返回的 64 位无符号字是下式有符号整数的二补码：

\[
J=-\operatorname{RNE}\left(\frac{7(l+8192)(r+8192)}{131072}\right).
\]

RNE 是有符号最近偶数舍入。原 Core 先取绝对值、执行 checked unsigned multiply、固定右移 17 位及余数/奇偶处理，再按乘积符号生成返回字。合法域中 \(|7(l+8192)(r+8192)|<2^{57}\)，且 \(|J|\le962190118400\)。超出原无符号范围的参数走 bounds trap；原 native ABI 将 trap 实现为非返回的 libc `abort`。

这不是 F32→Q24 原语。ELF 不加载八个 HEAD，不计算 Sequence Reader 投影、control 第三次 RNE、四槽 clip 或 tie selector。此函数只计算在后续聚合中加到 slot 1、减到 slot 2 的那个 K256 交叉项。

静态 ELF 读取已确认：

| 项目 | 实际值 |
|---|---|
| 文件类型、字节序、ISA | ELF64 little-endian，ET_DYN=3，EM_X86_64=62 |
| 进程入口 e_entry | 0；该文件不是普通 execve 程序 |
| 唯一公开函数 | `k256_j`，动态符号虚拟地址 5319 / 0x14c7，67 bytes |
| .text | 文件偏移及虚拟地址均为 4128 / 0x1020 |
| 公开函数在 .text 内偏移 | 1191 |
| 隐藏函数 | `__hia_native_fn_0`，地址 4128，1191 bytes |
| 系统调用约定 | Linux SysV AMD64；参数 RDI/RSI，返回 RAX |
| 动态依赖 | libc.so.6；唯一未定义函数 abort@GLIBC_2.2.5 |
| 绑定策略 | NOW；无初始化钩子、TLS、解释器或可写可执行段 |

67-byte 导出包装把 RDI/RSI 两个 64 位字写到自己的栈帧，将该局部参数块和局部返回位置交给隐藏函数，再从局部返回位置读出 RAX。它不是六个业务参数的接口；原 profile 中的六参数上限只是验证器的通用上界。

新 child 通过 `ctypes.CDLL`、RTLD_NOW|RTLD_LOCAL 加载一个保持打开的、已完整核 SHA 的只读文件描述符。它从 `/proc/self/fd/N` 加载新私有目录内的**同字节副本**，不重新编译。运行时还要求解析到的函数指针落在该 inode/device 的 r-xp 映射中，并精确对应虚拟地址 5319。返回值由 c_uint64 接收，再在比较端按二补码解释。

## 3. 可用入口与完整依赖

固定 host 为原构建和证明所在的 `x230`。本次源审期间该 host 的定向文件读取成功；这只说明已知文件入口可读，不是 CPU、内存或磁盘资源的预留。

固定解释器为：

`/home/qian/hepta-hia-release-321daf28-6d5c/venv/bin/python`

它是原已观察的 Python 3.12.3，8,020,928 B / `e50d468e8b0adfb05733f5b87b3cff34829c4a8c1aea50c865aa8bdfe4bb150f`。pyvenv.cfg 为 195 B / `15b2f58eef91ff5e364548385ab8d7c7e0e756e7a3ca02eab477ca9f8e7c1105`。新入口使用 -I -S -B -u。

三份原 ELF 绑定模块全文保持不变：

- hepta/__init__.py：93 B / 43cd8172431b605cf0dde08fded7f88fce808aab7018b2b0158334c114ff7fec。
- hepta/elf_shared_abi.py：11,420 B / f9afbaa95a3aa5a9163546da42b601d3ac98648d8da68e6122008e381177ed02。
- hepta/hia_safe_core_elf.py：23,510 B / f3388eb091a0d8bc15caac3eed450d4aa57dc787c04dae6d0119662124b5f257。

这些模块的实际本地 import 闭包只有原 __init__、ELF 两模块及 stdlib；不导入 Safe Core 求解器，不修改或截短它的 source identity 清单。原 181 项证明文件仍完整保留。新父进程只调用原 `bind_final_artifact` 一次，要求返回的 image_binding 与已接受证明原字段完全相同。

ctypes/libffi/libc 的实际加载属于本次新运行时证据，不能继承为原 Z3 三文件观察已覆盖。每个 child 在加载目标后、调用前保存自己的 sys.modules origins 和 /proc/self/maps 文件集合、全文件 SHA 与九字段 metadata；正常 child 在调用后再完整核一次。六个 abort child 无法执行自己的收尾，其调用前观察的全部文件由父进程在七个 child 终态后重新核对。七份实际文件与模块集合必须一致；文件内容、metadata 和映射权限/offset/inode不能暗中改变。存在 libz3/z3 映射则拒绝。

## 4. 固定数据与实际调用数

真实数值来源是已接受的 `FIXED88_K256.json`：

- blob d8eb9f77e9967d230325a4baee9d118884acb1dd；
- 552,838 B / 0a957ce9220a4b69a9a98fb6f4e37505fe4c25d1389a043753ea0d63737646ba；
- 正常发表 993d4125ac9d6a07903980597e603ff946c31649。

只提取每行原 `expected.projections_q24[1]` 的两个实际投影，以及原 `expected.interaction_q24` 作为已有读出断言。其余 800 输入、八个 HEAD、control、clip/tie 仍保留在完整原 fixture 中，但这次不重新执行它们。旧 fixture scope 的有效期不是本次执行授权，本次只把原 fixture 用作不可变数值语料。

固定 151 次目标函数尝试：

| 类别 | 次数 | 固定内容 |
|---|---:|---|
| 保存的实际投影 | 88 | 每行一次；先核独立整数参考与原保存 J 相同 |
| 原无符号域网格 | 25 | left/right 各取 0、cut−1、cut、cut+1、2^28 |
| 有符号舍入边界 | 32 | a=±1，b=±65535/±65536/±65537/±196608，另交换两个参数 |
| bounds 终止 | 6 | 单边/双边 cap+1 及 2^64−1，详见固定源码 |

前 145 次在一个 child 中正常调用。后六次分别在六个独立 child 中只调用一次，要求真实退出状态为 SIGABRT。任何其他信号、超时、意外正常返回、解析不完整都失败。不得用普通 Python 预拒绝代替六次 native bounds 调用。

边界组中，当 a=1 时，b=65535/65536/65537/196608 的 RNE 幅度分别是 3/4/4/10；J 分别是 −3/−4/−4/−10，单次符号翻转改变 J 符号。该组包括半值两侧、奇数向上 tie、偶数保持 tie、对称性及四种符号。网格再覆盖完整域边端和零乘积。

父进程用 `divmod(abs(7ab),2^17)` 和余数/奇偶生成独立参考。child 只接收固定参数，不接收 expected J，不在 child 内替换或计算 native 输出。所有 u64 参数和返回字在调用日志中使用规范十进制字符串，避免后续 JSON 消费者损失 64 位整数精度。

成功时计数应为 7 个 child、7 次目标加载、151 个调用前标记、145 个真实返回、6 个预期 SIGABRT。这些计数不包括 CPython、动态 loader、libffi/libc 或文件哈希自己的本地指令。每个 child 另有两次主机 libc prctl 调用，仅将自身设置并核为 non-dumpable；同时 RLIMIT_CORE=0，以避免 abort 触发 core 文件/外部 core handler。它们不被冒记为目标函数调用。

## 5. 单次执行布局与源边界

固定新目录：

`/home/qian/.cache/ndu-hia-k256-native-readout-282018-v1`

单个固定 H 请求先完成 create-only 材料化，再执行原生核对。目录若已存在即拒绝；未知 H 响应必须沿完全相同请求和 key 对账，不能换 key 重投。

- source_v1：六份 Python 与 SOURCE_FREEZE.json。
- inputs_v1：完整原 fixture，以及从已知原路径读取、完整核 pin 后复制的 Core/object/ELF。
- transport_v1：MATERIALIZATION.json。
- run_v1：科学读出原件；commands 子目录留每个 child 的 argv、stdout、stderr、receipt。

材料化只有 11 个 source/input 文件；六份 Python 在任何文件写入前 compile-only。launcher 对已 whole-pinned stdin 中的 materializer 另编译一次，因此明确是六个 source compile-only 加一次 launcher materializer compile。它没有凭伪 __file__ 冒充从磁盘加载：执行来源记录为已核的 stdin 原字。之后的 native_run/模块从真实新 source_v1 文件加载。

所有目录 mode 700，文件 mode 600，逐层 no-follow 打开；新文件 O_EXCL。材料化完整读回两遍并比 SHA、metadata、集合。原三个 subject 的 metadata 与内容须与既有实际完全一致；从原路径读两遍，不删除或覆写失败前缀。

新 main 在调用前后读取并核对 11 个固定原输入（原三 subject、原三 ELF 绑定源码、解释器和 cfg、原三 proof 结果/manifest）。原 metadata 中的 ns 字段均为十进制字符串。新副本的 inode/时间当然不同，只要求它们与原 bytes/SHA 相同，然后用本次自己的首末 metadata 校验。没有把旧 inode 硬套到新副本。

## 6. 固定预算

原资源上限保留为 H 120 秒、512 MiB、CPU 100%、nice 10。工作 deadline 是从 launcher 开始的同一 monotonic 60 秒，材料化/原输入核验/原生调用/比较/成功收尾共享，不能逐 child 重置。失败前缀和最后 manifest 收尾最多到第 105 秒，留 H 终结余量。达到工作 deadline 后不再发起目标调用。

正常 child 独立 wall 上限为剩余总时间与 8 秒中的较小者；每个 bounds child 为剩余时间与 3 秒中的较小者。每 child 的 CPU 上限 4 秒、stdout/stderr 各受 RLIMIT_FSIZE=1 MiB 约束。父进程超时只终止该新 child 进程组，并保留失败，不重试；正常收尾核 wait、ECHILD 与进程组消失。

| 资源 | 固定上界与口径 |
|---|---|
| H stdin | <1 MiB，具体 whole pin 在 REQUEST |
| 新 target / solver / compiler | 151 target 尝试；0 solver、0 compiler、0 emitter |
| runtime 快照 | 8 次 child 完整快照，单次 ≤160 文件、≤48 MiB；父进程另作一次共同文件集合的完整收尾核对 |
| 显式管理的文件读取 | 保守总上界 520 MiB；不把它当 OS page-cache/dlopen 物理 IO 计数 |
| 每进程显式读计数 | 128 MiB；快照在读取下一文件前限制剩余 48 MiB |
| 原总输出上界 | 92 MiB 保留；每普通文件 ≤1 MiB |
| 成功 run 输出 | 36 个成员加 manifest，共 37 文件 |
| 全新 root 成功文件数 | 11 source/input + 1 materialization receipt + 37 run = 49 |

读取上界按八个 48 MiB 快照、七个 child 额外固定小文件、父进程 128 MiB 上限和材料化/输入预留推导。未知运行时闭包过大必须失败，不扩帽。文件总数和单文件上界给出的保守新 root 输出量也小于保留的 92 MiB 总帽。

## 7. 成功判定与失败前缀

成功必须同时满足：

1. H0、完整 durable stdout/stderr 双 EOF，固定请求身份相符；
2. 材料化完整通过，六源/输入/原 subject 首末一致；
3. 已接受的同一证明原件准入、原 ELF binder 的 image_binding 完全一致；
4. 七个 child 完整终态，145 个返回逐字相等，88 个原记录 J 也相等，六个真实 SIGABRT；
5. 同次运行时/全部来源首末完整核对；
6. RESULT passed=true、37 个输出的完整 manifest/原字全回收。

每个 child 的日志在库加载成功、运行时观察完成后先写 ready，再写 call_attempt，正常返回后写 call_return；这些是不同证据阶段。发生失败时，原始 stdout/stderr/receipt 优先；计数只描述已经解析到的 prefix，不把缺失 return 伪装成零次调用。已启动却无法确认入口执行时，`target_ELF_executed` 保持 null，而不是 false。进程超时、OOM、流不完整、manifest 不全都不能被局部 RESULT passed 覆盖。

本次只获得有限输入上真实加载/调用的差分证据。原 all-input 模型证明与其 trust assumptions 原样保留；没有升级为 Python/ISA/loader 的完整形式化正确性，也没有证明完整 actor 的费用/clock、新模型收益、Rust/Cell 集成或 F32→Q24 等价。新运行中的 wall time只作此次资源记录，不作性能比较。

## 8. 本次未执行事项

本包没有运行 Python compile、target ELF、solver、encoder、训练或任何新科学 H。源码自审只使用已保存原字、静态 ELF/符号解析、pin/模板联接与有限边界的符号核对。actual H、执行输出、差分通过数全部仍为 null。完整 REQUEST 是给 Root 审阅后使用的唯一执行候选。
