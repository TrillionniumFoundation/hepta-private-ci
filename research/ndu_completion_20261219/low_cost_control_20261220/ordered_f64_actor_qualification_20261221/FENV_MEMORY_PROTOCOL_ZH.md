# 自有内存与浮点环境捕获（仅源码候选）

本组只有 owned_buffers.py、fenv_capture.c、capture.py 和本协议；未导入、编译、加载 ELF、创建 mmap 或执行 native。未来正式执行必须先绑定实际 C 编译器/头文件/libc/libm/链接器与 HIA 52 源快照身份，并由 root 冻结、发布和授权。当前本地 bits/fenv.h 的只读来源为 3,370 B、SHA256 66736e50e7e29aca7293e465d7fbe0d3042d4b714987d6e86f8bcbcb4a95e823；它是设计依据，不可假设 ROG 头文件相同。

## 一次 C 调用内完成捕获

C 包装只接受整数/指针，调用固定已验证 ELF 的 hia_ordered_f64_actor96_v1 符号。一次包装对应一次 actor 调用；不会为测量环境额外调用 actor。C 源限定 Linux x86_64 glibc、小端、8 B 指针、32 B fenv_t、MXCSR 偏移 28，以及四种舍入常量/FE_ALL_EXCEPT。编译时静态断言必须实际通过；候选阶段不能称其已通过。

四份 fenv_t 在 fegetenv 前均整块 memset 为零，保留字段和 padding 的存储有定义。先保存原环境，只允许原 x87/MXCSR 异常全部屏蔽；装入 A 组指定 mode/sticky 后，记录 before，直接调用一次 actor，立即记录 after，再恢复原环境并记录 restored。中间无 Python、日志、时钟、oracle 或浮点参数转换。分别要求全 32 B before==after、original==restored，并独立解析控制字、状态字、整个 MXCSR、实际安装的舍入与 sticky。保留 raw 256 B report、helper status 和完整 actor u64 返回值。

C 包装未执行任何浮点算术；计划使用 C11、-fPIC、-shared、-frounding-math、-fno-fast-math、-ffp-contract=off 并正常链接 libm，保存全部实际 argv/工具身份/stdout/stderr/exit。一个新 HIA ELF 和一个 C capture ELF 是两项独立构建；不把 C 包装当 HIA 自举编译或模型算子。确切构建流程在后继源组中审核。

A 组 232 次覆盖四种已声明舍入/sticky 组合；B 组 300 次使用 nearest_clear。DAZ/FTZ 记录观测值并纳入完整 MXCSR 比较，不声称遍历全部 DAZ/FTZ 组合或非屏蔽异常。信号/硬件故障不能作为普通成功返回：当前 worker 失败，外层保存真实退出与最后 before-call 记录。C 的 restore 失败单列并使资格失败。

## 每个地址都有实际自有映射

每个映射为本 worker 的匿名 MAP_PRIVATE mmap，前后各一整页 PROT_NONE，中间页先用 0xa5 填充。所有 nominal payload 和传入长度都由实际活内存覆盖，包括故意超过 export 4096 的 4097 B；没有捏造地址、越界指针、地址回绕或非自有内存探查。

输入和参数页在初始化后设为 PROT_READ，输出页保持 READ|WRITE。独立布局使用分离映射；unaligned 保持有效内存；readonly_overlap 的两个只读参数共享同一一致字节区域。可写输出与只读输入/参数重叠的两例须由 ABI 在写入前拒绝，页保护仍有效。两种 adjacent 布局将边界恰放在页边：只读输入页与可写输出页分别设权限，不在同页上同时宣称互相冲突的权限。

NULL 且长度零是空范围；NULL 非空、4097 B、mutable overlap 等只作已声明 ABI 拒绝例。独立范围参照不构造高位无效地址，未覆盖虚构地址溢出。ABI 的完整 u64 高 32 位与 Core 低 32 位都保存，不能只检查低位。

每次保存全部可读页 before/after（不读 PROT_NONE 页）、角色偏移、长度、实际指针和页权限。成功时只有 output 的 32 B 可变化，且须逐字等于独立顺序 RNE 结果；任何普通拒绝要求整个自有可读区域完全不变。这同时检查输入、参数及全部可读 canary，不能替代对任意程序内存写入的证明。所有 mmap 由 finally 关闭，关闭异常/未关闭均为失败；原件中的地址仅用于私有审计，公开结果只投影逻辑布局及计数。

本组保持固定 532 次 actor 调用，不添加新真实输入、生成路径、旧 NumPy 调用、训练或整路径性能试验。参数/输入/输出 ABI 仍为 768/2328/32 B，export extent 4096，原编译器正常 1 MiB 上限不改。

