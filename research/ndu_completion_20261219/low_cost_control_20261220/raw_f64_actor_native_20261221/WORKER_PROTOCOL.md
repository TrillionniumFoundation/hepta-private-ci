# Raw96：D 组真实加载、自有缓冲与单目标 worker 候选

当前仅写 source、AST 与静态身份，未 import、枚举 fixture、运行 Fraction reference、生成 Core、compile、dlopen、FFI 或模型。C2 固定新 ROG 环境；A/B 规则和原 profile 不变。E/F 的 fresh owned-stage、串行 driver 与最终外层尚待实现、独立审阅、完整 freeze、发布和唯一运行授权。

## 构建真正退出后才消费

worker 的 build 必须是 `run/stages/build_<target>/inner`。先核 `run/completions/build_<target>.json` 精确 SHA，要求 caller 实际 wait 到 wrapper exit0、未 timeout、完整命令、target、source freeze、stage/child 路径以及 stdout/stderr 字节身份相符。对应 wrapper 自身还必须整体 passed/output_complete/exit0、child_exit0、最后 ECHILD 且 observed=[]，前后 source identity 相同。两层目录的完整成员集合／manifest/result 身份都检查；只读 inner RESULT0 不构成可加载资格。

完整 build receipt 进一步绑定 compiler commit/tree/clean、C2 linker、Core/object/shared 原件、两次 build API 回执、仅一个声明的 buffer export，以及完整原 profile 身份。只有这些门通过才用 `CDLL(RTLD_LOCAL | RTLD_NOW)` 加载本次新 `.so`。旧 .so 不加载，不重新生成 Core 充当 loader 校验。`library` 与函数对象由同一 NativeVector 强引用，直到 worker 完成；末尾重新检查完整 build、wrapper、caller 回执与日志字节未变。

E 组须按本源已经声明的命令顺序和 schema 产生 caller/owner 收据。caller 在 wrapper 真正 exit0 后创建且位于封存 stage 目录之外；child 输出和 child stdout/stderr 在 stage 以内。最外层最终整体通过仍须由其父 collector 保存实际 Popen.wait 和真实工具最终回包，D 不提前宣称。

## 自有范围与整块字节

每调用新分配一或两个 ctypes 2048B 对象，填充 A5；严格按 B 的 layout 写入 768B 原始 u64 little-endian 输入后保存每个分配的完整 before。调用只使用这些活对象内的地址，或 fixture 明示的 null；claimed 769B 也确实在活分配范围内。保留非对齐、前后邻接、同区间和两个一字节重叠方向。没有虚构地址、任意内存读取或不拥有的输出对象。

FFI 参数为 `(void*, u64, void*, u64)`，return 为完整 u64，不截断为 Core u32。调用返回后保存完整 after 和 nominal 输出视图。成功要求整块分配只在指定 768B／24B 输出区域变为精确参考字节；输入、padding、其它对象全部不变。任何 ABI 或 Core 拒绝要求全部分配逐字节不变。原始输入在调用期间不由并发线程修改；本 worker 串行，未对共享可变输入作保证。

每个 attempted 行在进入 native 前直接写入并 flush gzip，含完整 bits、Fraction 参考结果、布局和每个 before；返回行含完整 u64/high/low、所有 after、输出视图和实际 FFI 窗口。没有未压缩中间 JSONL。gzip level1、mtime0；每行完成压缩流 flush 与文件 flush，但不把它称为每行 fsync 或断电持久性保证。若进程异常终止，已有压缩前缀保留，缺 footer／未返回行是失败证据，不能伪造完整 trace。正常资格 32236 calls 对应 64472 行。

## 固定计数、费用、空间与失败

worker 执行 B 的独立 Fraction/reference，完整遍历该 target 的有限 fixture，逐项对 native 所有 owned bytes。结束同时核固定 groups、各完整 u64 status 和 attempted=returned=verified；诊断三 arm 每 scale 分别 1353/1353/1319，actor 每 family/seed 分别 1355/1355/1321。24 target 汇总仍为 8496 成功／23740 预声明拒绝；原计划状态数量未更改。profile JSON 在 actor worker 全量解析，含未转成 F64 数值的原参数 hex 字符串；不只宣称读取用到的整数列。

`verified_actor_linear_macs` 只统计通过逐字节校验的 actor 成功调用，各为 288；全部 6372 成功 actor 调用计划为 1835136。诊断与拒绝没有本计数的 Linear dot，但仍执行验证、转换、ABI、FFI 等非 Linear 工作；这不是完整硬件成本或部署节省。未来调用者的 576 预留／6368 admission、fallback、STOP 责任均未被本组件资格替代。

独立记录 reference、buffer preparation、每个 FFI 调用和整 worker wall/CPU/RSS；FFI 窗口包括 ctypes 参数转换／调用／u64 返回转 Python int，不含输入准备、参考计算、所有 after 的读取和 JSON/gzip。worker 完整时间包含上述工作、source/build 哈希和统计，窗口有包含关系，不求和、不作速度对照或模型推理结论。

每 target 开始与结束及每 64 调用检查 C2 同一 run 的真实磁盘余量／产物阈值；不跳过源哈希或 trace 来省空间。RLIMIT_CORE=0、CPU=120s、AS=768MiB，外部 wait180s 属 E gate。任何参考、status、字节、计数、身份、空间、FFI／信号失败均保留并停止，后继不得重试该 target 或继续其它 target；实际 wall/数量由保存原件决定。当前这些限额与调用均未执行。
