# 常量 u64 右移 32：一次新符号单元资格协议

## 当前状态与输入身份

本协议待 root 最终审阅后执行。阶段 A 已成功结束，源码和九项结果保持原字节，不重跑。新资格没有 build、HIA 服务调用、native 镜像装载或执行；只允许 Python/Z3 对源码模型和人工字节做符号解释。

原私有链的 build 回执明确记录一个专用解释器。它最初只是同链 build 的解释器线索，旧 proof 未直接记录 `sys.executable`。随后一次正常只读 runtime 核对已在该路径观察到 Z3 4.15.4，Python binding SHA `47a3218e5e032a0d5b3ea0fdd581a721d1cb64f2ab7b7320549a8e2f41c86f61`，native solver library SHA `56d9977b9276bcb8cda9973a14058fcaa9f3bfee14ed57408b9faacd76d4d8f3`，两者与旧 native proof 完全相同。具体解释器/运行时回执只放私有传输计划中。

因此本阶段不安装任何依赖。复用已核验环境的解释器仅用于只读导入其 Z3；新源码、查询、结果均在独立任务目录，不修改该环境、live worker、发行 profile、权限或资源配置。

实际 Core 源 SHA `04721073e033eb47e4f40b8b0ad7ab7de7e9493053b43008028eadbdfe2e42eb`；实际机器源 SHA `8566837f0221779b6ccede9d04c85fe7e6cf193818923d8783080ec679bb35d4`。它们直接复制已完成阶段 A 的冻结新源，未再修改。原源码 Hepta@809f3523…、旧发行 resource、统一 diff 与阶段 A freeze 的身份均保留在 `SOURCE_BINDING_V1.json`。

## 证明对象

测试从精确 Core 源 AST 载入 `_Theory`、所需常量和 `_solver_identity`，并载入完整独立 x64 decoder/Executor。输入程序只提供内部模型形状，机器侧使用人工原始字节。明确不执行 whole-checker import、canonical admission、ELF binder，也不签发能被 HIA evaluate 消费的 proof receipt。

源语义 oracle 为 `Concat(0_32, Extract(63,32,x))`。机器 flag oracle 为 CF=原 bit31、ZF=高32位是否零。边界样例的 expected 独立采用 Python 整数除法/余数。所有正确性 SMT 查询中的 x 仍是完整 unsigned64 符号值；有限样例不代替全输入查询。

## 固定正向检查

1. 一项 Core 逻辑右移结果与返回覆盖的 UNSAT 查询。
2. 机器计数 32、96、160 各自检查结果、CF、ZF，共九项 UNSAT。有效硬件计数均为 32；源 Core 的计数范围不扩大。
3. RCX 由任意第二输入经 `AND -64; OR 32` 构造，再分别检查结果和两个 flags，共三项 UNSAT。此时全部高位仍可任意变化。
4. 每项机器违反式同时包含返回值差异、返回路径缺失、memory fault 与 SysV restore fault，仅针对该人工字节单元的独立模型。
5. 每个正向模型在 0、1、2^31−1、2^31、2^32−1、2^32、2^63、2^64−1 上核对具体值，预期 104 项。SETcc 紧接 SHR 观察 flags，后续 mask 只保留返回低字节，没有先用 CMP 重建 flags。

## 拒绝与变异

Core 对计数 31、33 或窄输入类型拒绝。机器对可达计数 0、1、31、33、63、64、2^64−1 和未约束的符号计数拒绝。错误 opcode、宽度、默认 profile 与未建模 flags 已由阶段 A 覆盖，不再重复。

仅在内存中的 AST 副本实施两个精确单点变异：逻辑右移改为算术右移；删除 SHR flags 更新。前者预期一项 SAT 反例，后者对 CF 和 ZF 各预期一项 SAT 反例。保存 x、错误值与 expected；原文件不变。这三个 SAT 表示测试检出了错误模型，不是正确实现失败，也不是 caller nonvacuity 查询。

## 计数、预算和终态

预期六个 unittest 方法；13 UNSAT + 3 变异 SAT，合计 16 份 SMT2。Core 4 次模型调用（1 完成、3 拒绝）；机器 23 次（15 完成、8 拒绝），其中3次完成来自两个变异模型。全部实际计数由运行产生，预期值不写成结果。

硬上限 32 queries，每项 timeout=1000 ms。每项在 solver.check 前写 SMT2 并 fsync 一条 trace；结束后追加结果/反例/耗时，保留失败时已发生的工作。测试 fail-fast；unknown、非预期、missing 或错误源码/依赖身份均使整个资格失败，不自动换 key 重跑。

一个新 operator、一个测试子进程。子进程 CPU affinity=1，RLIMIT_AS=512 MiB，RLIMIT_CPU soft/hard=60/61 秒，文件上限16 MiB，core dump关闭。operator 等待60秒；超时对独立子进程组 SIGKILL，最多再等5秒收集输出、2秒 reap；意外异常另有一次2秒最终 reap。所有等待有界，无不带 timeout 的 communicate/wait。外层 runtime 请求1CPU、512MiB、90秒。

operator 同时核对实际 affinity、RLIMIT_AS/CPU、解释器一致性，以及 Z3 version/binding/library 三项身份。冻结列表包括测试、两个模型源、operator、协议、来源绑定；执行前后逐 SHA。任何 source 变化失败。查询/进程用时分别记录，嵌套项不重复加总。

如果未能确认子进程终止，operator 状态必须失败，CPU/RSS 完整值保持未知；已落盘 trace/SMT2 仍保留。runtime unknown 时只按原 job/key 查原结果，不提交替代 key。

## 后续完整程序路线

本阶段通过只能闭合受限右移语义的符号单元。下一步可单独冻结原完整 wide64 Core 的符号模型与128位整数乘积比较 oracle，对四个任意 u64 输入做有界全程序 source-model 查询；该查询可能 timeout/unknown，须照实记录。它依然不能替代 canonical admission 或最终 object/ELF refinement。

正式宽64完整链还需要完整 Core admission、最终工件与全部原生 refinement 义务、正式发行能力及 evaluate。上述不在本次请求中，不以已有 u32 证明冒充，也不部署当前补丁。此处的 Z3 native library 正常加载与 HIA native 镜像执行明确分开计量。
