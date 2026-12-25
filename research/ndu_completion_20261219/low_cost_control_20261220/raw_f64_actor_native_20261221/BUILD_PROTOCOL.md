# Raw-F64 actor：C2 组身份闭包与 ROG 新环境构建候选

本组仅新增 `vector_identity.py` 与 `build_vector.py`。当前只写源／AST／静态身份；未导入本组、读实际 profile 参数、调用 collect、生成 Core 或 fixture、构建或加载 native。A/B 已封存源不变。D/E/F 的 loader、worker、逐阶段 owner、driver 与最外层尚未完成；不能把本组内层成功条件当作最终资格。

## 固定身份与前置

最终 freeze 明确列出本研究 18 份源／协议、两个固定 helper、linker 和实际 Python 二进制、八份固定 compiler 源、全部十八 profile 及 preparation 的 MANIFEST/STARTED；还包含 v2 borrowed ABI、原 scalar raw/execution/独立审计、原十八 actor raw/execution/独立审计及 ROG 只读环境预检的完整原始文件集合。各前置 manifest SHA 在源内固定，逐成员哈希与目录集合相等，额外文件、缺失文件或任何字节变化都拒绝。

collect 只读文件身份和已保存 JSON 终态，不导入生成器／oracle、不执行旧案例或旧审计。scalar 前置要求总体 exit0、ECHILD/observed=[]、84035，并绑定真实 Popen.wait 与已保存工具最终回包；旧十八 actor 前置要求其总体 exit0、4104 integer/792 paths 和原真实父进程 wait 收据，不虚构旧未单独保存的工具回包。v2 使用原已资格身份 helper 核整体终态；不能用其中 inner pass 代替 outer。

参数文件在 collect 中只哈希；只有正式 target 构建才解析完整 profile JSON，含整数数组和原 F64 hex 字符串。后者保持字符串，不转成 F64 数值，不读 NPZ／数据／目标。完整 JSON 的解码范围会如实记录。原 prepared MANIFEST `2f55ad79…` 固定全部十八 profile，不能替换为新训练权重。目标顺序固定六个 diag（三 arm、每 arm s20/s24），再 raw/pre × 1103/2207/3301 × 三 arm 的十八 actor。

最终 create-only freeze 只有在 18 份文件全部落盘、审阅完成后才可运行；其前后 collect 必须相同。当前尚不存在这份完整 SOURCE_FREEZE，也未运行 collect。每个实际阶段前后 verify 都重核该闭包；after 验证自身不创建子进程，供最外层最终 ECHILD 后使用。

## 构建与实际接线

每目标仍调用固定 a2bc7 commit/tree；C2 预先声明 ROG 的 CPython 3.12.3 与 GNU ld 2.46，精确 resolved path、字节数和 SHA 见源内 RUNTIME，uname 五字段也固定为本次真实预检。原 C1 三源及 manifest 已逐字节留在 source review 的 `stage_c1_original/`，旧规范未覆盖。CPython 必须为 `/usr/bin/python3.12`（8020928B，SHA e50d468e8b0adfb05733f5b87b3cff34829c4a8c1aea50c865aa8bdfe4bb150f）；ld 必须为 `/usr/bin/x86_64-linux-gnu-ld.bfd`（1890472B，SHA 0dcc0b9181fe2263dc83173d516728c3894eab796e32c498539dcb778ecfe6ad）。HEPTA_HIA_* 环境不得选其它 owner。每次构建前后查询完整 git HEAD/tree/clean 状态并核固定 compiler 文件；任何失败不通过改 compiler、改 lowering 或替换实现消除。

C2 的原因是唯一只读 job `1a298540590-d253-344e` 已实际 exit0：限定 PATH／常见安装位置的发现没有找到 C1 的 3.12.16，并实测 linker 为 2.46；不宣称穷尽整台主机。预检完整 manifest 固定为 ca1d0a12f34ebf621a5513bbd2ba19a18e6aef353a82bc41ebd1542320d016c5。本修订发生在任何新 Core／fixture／编译／FFI 执行之前。A/B 数学、错误优先级、32236 计划与原 18 profile 完全不变；旧 helper 的 LINKER_SHA 仍保留 2.44，本组仅调用其固定 compiler 记录和旧资格回执检查，不用它选择当前 linker。

这是新环境上的新资格，不能从旧机器码／旧 Python／旧 linker 资格推断兼容。新 24 个目标的构建和完整拒绝／成功字节资格均须在 C2 实际通过；旧产物仅作为历史已闭合前置，不加载其 .so。Python ELF 与 linker ELF 的身份不等于整个动态依赖／操作系统逐字节封闭；本次仍记录实际 libc、uname 和每阶段环境，不声称跨机器或所有 Python 版本成立。

每目标只执行两次 hosted-direct build_core（object/shared），输出均位于新的 run 目录、编译器 checkout 以外。保存完整 Core、两次命令／耗时／receipt、object/shared 字节身份及 actor 原 profile 字节。两 receipt 的 object SHA 必须等于实际 .o，artifact SHA 必须分别等于 .o/.so；backend 必须 direct machine code、非 self-hosted。实际 exports 必须只有声明的新 buffer 入口，不能把内部 RNE helper 暴露成 scalar C 入口。

构建源没有 CDLL/FFI。24 目标计划合计 48 个 API build 调用，真实执行尚未发生。helper 的资源参数内部 call、IR node/frame、原生代码大小都必须由本次实际构建及后继逐字段／score资格验证，当前不把静态估计写成实测。

构建内层 RESULT 与 MANIFEST 仅记录自身；后继消费者还须收到外侧 fresh owned-stage wrapper 的真实子进程 exit0 和最终 ECHILD/observed=[]，以及 driver 真正 wait 到 wrapper exit0 后保存的闭合回执。此连接在下一小组实现。首次失败保存 traceback、stdout/stderr、已有产物、after 身份和实际退出，停止，不自动重试或继续加载。

## 迁移、磁盘及时间范围

实际资格规划 ROG 新隔离目录 `/home/qian-qi/hepta-raw96-282018167c22`，预检时不存在；迁移前必须先记录明确 source/target 与 SHA，若目录已被占用则停止核对，不覆盖。迁移前后逐字节验证源、原件和工具，重新采集运行时 uname/libc、Python 版本／二进制、ld 字节／版本及 compiler HEAD/tree/clean。完整 freeze 在实际执行环境生成并重新发布；不得把 ROG 描述成与旧本地环境相同。若实际 Python、ld、平台或固定源不能满足 C2 门，保留实质失败并停止，不在执行后放宽。迁移不触碰其它项目或旧缓存。

完整 32236 次调用若展开 before/after owned bytes，原始文本预计为数百 MiB 量级；不创建这份展开中间文件。后继 worker 直接流式 gzip JSONL，保留每个 attempted/returned 的完整分配与状态。压缩比未知，不能先声称实际包大小或空间足够。

候选门为新 run 启动时实际可用至少 512 MiB；阶段／每 64 调用检查时至少留 128 MiB，且新 run 现有产物不超过 256 MiB 检查点阈值。日志和构建产物全部纳入。门未通过则停止并保留，不删旧缓存／源／其它任务文件。这些是进程检查点，不是文件系统配额或对并发占盘的保证；检查间仍可能发生写失败，必须如实保留非零/不完整状态。执行前读取当时的真实空间，不能复用聊天约数。

每个 build/worker 的外部 wait 上限各 180 秒；driver wait 上限 3600 秒，worker CPU 上限 120 秒／地址空间 768 MiB。它们不是完整 I/O 的绝对全程上限；source preflight、持久化、after 核验及 owner drain 各自记录。未加固定 sleep 延长实验。ctypes 窗口、worker 完整窗口与 owner 生命周期窗口后续分开，不能相加或作为原生加速比较。

原 576 决策预留／6368 admission／回退责任仍属于后继 caller 门，本组件构建不降低任何费用或菜单标准。本阶段科学 execution 为零。
