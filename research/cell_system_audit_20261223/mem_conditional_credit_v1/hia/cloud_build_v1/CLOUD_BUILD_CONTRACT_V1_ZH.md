# MEM direct-quarter：Colab 唯一构建合同 V1

本合同只把已实际完成的 R1 文本产物编译为新的 x86_64 ELF。Root 是唯一阶段授权者和派发者；本次冻结没有执行 cloud plan、资源分配、B3、应用 f0、Reader、Cargo、数据或训练。后续33个应用调用与6个host拒绝需要独立的实际ELF/栈帧准入和执行GO，不能由本合同自动启动。

## 1. 固定来源

新23源 manifest 为 25326d9b008939fc615848ed321fe169b742fe6d87c823da6bd82beda255c51e。Root 的唯一 R1 job 为1a2a6e7ef0f-d253-19547，已权威exit0；原render结果5e8769b8729dbd8707cb2f020e6705b01637175187e1abcf0e404cde59604ad4记录238 SSA、238指令、9块，B3/应用均0。

实际raw HIA为10000B/8c49366597deba1353e5199f325a081e2bd7d7c3a98f9fc0b50d5024b4d064e8，prepared为9982B/f90bda06e2956520699ba27b90486bd5b0e8a96c495cb754094c522b1fada0d8，program为79758B/63a91f2c3ccc03de14f008190b11100180b68ac2acfa5d762cb0b97cb5e405ec。本wrapper禁止重新render。旧B3 image679927B/8aeb7481ff89ac73e4ba9fa6fb276302a967895d9d9528d456c1f541382caf0a、原254编译器源及recovery785f230c6c259db086d93242549bb21e2658496413d4fd770e9995e80e6f1fda保持原字节。

三个私有包由唯一metadata作业1a2a6eac059-d253-195a7建立或原字节搬运，成员逐字回验及30原文件前后身份一致。候选包40118B/24成员，B3导出1300028B/256成员，render包20108B/5成员，总1360254B；精确SHA见同目录pending输入清单。另保留16384B root GO空间，最大总1376638B，低于SDK私有8MiB。B3导出未重封。输入包无pyc或__pycache__，不读取旧cache；builder使用一个预先不存在的私有pycache_prefix，-I -S -B，不删除历史cache。

R1旧request中的ns字段曾经由JS Number投影圆整。该原件不改写；时间权威仅原METADATA UTF8，执行身份始终采用精确path/bytes/SHA。本冻结的文件时间由远端Python保留整数或字符串，不从圆整值生成新的identity。

## 2. 资源与实际可用性

固定provider=colab、account=qiqian、accelerator=cpu、profile=private-ml-cpu600-as16g-art96m-v1；不切账号、fallback或隐式重试。实际只读evaluate job1a2a6e3739c-d253-194a9记录ready/authenticated/profile_binding_ready=true、active_runtime_count=0；其692B原stdout SHA6040c743c324705b282a993db276dfad7661294f67645cbd5410e8126b659f3e。它只是那个时点的观测，不是分配或今后可用保证。唯一正常plan必须重新经过SDK当前资源准入。

SDK outer600s、artifact96MiB、stdout8MiB、单文件4MiB；私有最多16文件、每文件4MiB、总8MiB、bundle9MiB。CPU600 child原合同为CPU soft550/hard560s、AS16GiB、FSIZE4MiB、NOFILE64、CORE0、nice15、单CPU affinity；不是cgroup总树CPU/RSS限制。wrapper先保留实际Python/ld/readelf/objdump绝对路径、SHA、版本信息、rlimits及覆盖变量键；仅记录键名，不读凭据、不打印变量值。未审Rust/Cargo/loader/compiler覆盖键非空即拒绝。

wrapper期限300s，build命令120s；内部B3 wall20s/CPU10s、linker-version10s、ld30s，两个只读readelf/objdump各15s。每次command扣同一原期限并留30s收尾空间，不重置起点。继承FSIZE必须是4MiB；B3原child只降低或保持CPU/AS/STACK/FSIZE/NOFILE/CORE，绝不提高SDK限制。实际条件不同则留失败，不为了跑通改限制。所有后代继承原平台进程组，不创建逃逸session。

## 3. GO、唯一构建和机器码边界

root GO必须绑定本wrapper SHA、原source/render身份、request_id=cell-fcf2-mem-direct-quarter-build-v1、stage=build、compiler_f0_max=1、application_f0_max=0，且≤16384B。实际GO字节的SHA还由正式私有input manifest和正常SDK plan固定。本地自填schema不代表授权；ROOT_BUILD_GO_TEMPLATE_V1.json明确没有GO效力。

三个包和GO是完整的四私有输入。解包逐成员检查数量、展开界、相对路径、普通文件、无重名/链接/缓存，再调用冻结build_direct.py的build阶段一次。候选自己在前后核23源、254编译器源、B3及render，完整u64 compiler返回不得混作应用u32。没有返回时不使用输出猜调用次数。

BUILD尝试前设attempt标志。尝试后即使marker还不存在也保守记录compiler interval=[0,1]；完整实际u64、prepared/B3/整1MiB输出绑定核验后才为[1,1]，但原失败仍失败。仅从未尝试且无marker可为[0,0]。超时后不声称孙进程已静止；取消/kill不保证最终包存在，不以缺记录记0，不自动重发。未知时由root按原request/job继续对账。

成功B3返回后，原object检查和ld生成新libmem_direct_quarter.so。readelf必须显示ELF64 x86_64共享库且无DT_NEEDED；objdump原object用于下一步实际frame/callee-save/ABI只读审阅。FRAME_REVIEW_INPUT状态明确PENDING，本构建不会dlopen应用库，也不触旧MEM/trace库、33+6案例或生产默认安装。

## 4. 证据、计时和终态

保留原inputs、wrapper、candidate23源、compiler254源、render、完整BUILD/COMPILER/LINK stdout/stderr、完整1MiB output、object/library及各阶段BEGIN/RETURN。evidence普通文件≤4096、逻辑总≤32MiB；gzip逻辑包≤32MiB。按连续字节分成固定8个非空part000–007，每片≤4MiB；全包及每片/成员SHA都保留，不能把单片称全包。另输出ARCHIVE、RESULT、TERMINAL，共11个请求artifact，SDK自身attestation另计。

正常已结束构建才标完整原件；异常包只称观测失败前缀，仍待后代状态外部确认。超容量、打包失败或原期限失败都保留FAIL，不删除原件换PASS。存储上限是逻辑字节门，不是物理磁盘预留。

先形成archive/result，再取一次observed样本决定TERMINAL状态和字段；末端写出、print/exit尾部必须同时有真实provider及原h权威终态。wrapper自身CPU、waited children CPU、wall、两种独立RSS峰值分列；不是同时整个进程树峰值，也不把CLI exit0覆盖provider失败。collect后逐成员原字节核对与明确runtime release由root处理，不重新科学执行。

## 5. 当前可审状态

冻结源和本wrapper静态就绪；原text render已完成1次，新增B3=0、application=0、模型/训练/数据=0。待root全文审包装、签实际buildGO、固定其私有FilePin、normal plan通过，再由root唯一execute。构建PASS仍不能声明新核数值/零写合同已通过；它只解锁实际ELF与栈的只读审查及另行33+6应用阶段。
