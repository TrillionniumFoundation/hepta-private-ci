# 已注册原版本 stage-inspect：独立七项本地功能资格准备

此包当前仅为 SOURCE_ONLY，尚未执行七项测试。新的 source-only 路由包已单独保存至 Library；本包复制其中 17 件当前 source、14 件原已安装 base 与完整七项测试源码，逐字来源见 INPUT_ORIGINS.json。已经完成的原 15 / 7 / 6 项及 phase-sink 11 项均不导入、不重复。

## 生产行为与本资格边界

新增 stage_registered_runner 复用原 native release_dispatcher 的固定账户、schema-2 路由、只读账本与完整闭包验证。从原 job 的 runner SHA 选择原已注册 release，校验当前 control 与原 release 的全部源、解释器、原 account/auth/private protocol 及两种明确审阅的 adapter ABI。原 runner 仅读取，不导入或运行。原只读 observer 的全部源码保持原字节，其 runner_changed_after_submission 条件仍实际执行。

这不是对 SAME50 原 DISPATCH_LEDGER_INVALID 的自动修复或重试。原 SQLite 拒绝会原样成为明确的 stage 拒绝；不能改选 current runner、跳过校验、改账本、伪造历史 phase receipt 或重投科学。新 helper 只返回原 observer 所需的不可变只读视图，不暴露 Engine 或可构造 Ledger。普通 dispatcher 与所有原 auth / account / profile / observer 源保持原 SHA。

## 精确测试范围

1. 历史 runner 被当前 runner 严格拒绝；经原完整注册路由绑定后，原 observer 的四个只读对象检查正常完成，原账本和 config 不变。
2. 当前 runner 使用同一严格路径，只读 view 无 Engine / 可构造 Ledger，原状态不变。
3. 原 runner 不再注册时拒绝，不回退 current。
4. 原 release 中非 runner 的任意已固定源字节变化时，在 provider 前拒绝。
5. 原账户身份不符时，在 provider 前拒绝。
6. 完整注册但未审阅的 adapter ABI 仍拒绝。
7. 原 native 验证完成期间 config 字节变化时拒绝，不重试。

上述七个原测试方法与 setUp 完全保留。synthetic job 仅调用原 submit 的本地元数据路径与 claim/problem 来创建隔离 fixture；绝不调用 Engine.run。每个 synthetic job 的 code 是禁止执行的 sentinel，provider_factory 禁止初始化真实 SDK。实际只读 provider 为内存替身，仅四次 read_bytes；旧、新 runner 均仅 hash。解释器身份使用普通 synthetic 文件，只核 SHA，绝不执行。

## 执行入口与预算

请求 Root 审阅 READY.json 后，最多执行其唯一 argv 一次。run_once.py 以固定 execution 目录 create-only 取得一次性入口；存在、失败或 unknown 均不得重跑。只有一个 child，CPU soft/hard 5/6 秒、AS 256 MiB、wall 15 秒、CORE 0、单文件 8 MiB。父进程从 Popen 前计算同一个 15 秒截止，子进程额外设置 15 秒 alarm，失败保留原两流与 started 前缀；不增加预算或改变 nice/core。父进程的来源核对和收尾 CPU 单独记录。

child 在导入 target/test 前记录早期 stderr、实际资源及来源 pins。隔离审计钩子拒绝 socket、新进程、SDK/网络包导入和非 fixture SQLite。普通文件只允许读冻结准备、隔离 execution、当前 stdlib/runtime；写文件仅 execution。HOME 与 pwd 保持正常环境，TMPDIR 仅指向 execution/temporary。fixture 的 synthetic home 是显式测试参数，不改生产默认 home 策略。

原 dispatcher 用 os.open(dir_fd=...) 从根目录遍历。harness 的 os.open 包装只解析本进程 /proc/self/fd 的真实 descriptor 目标，并把原 path/flags/mode/dir_fd 原样转交；不替换 native _parent / _read_file / _ledger_runner / _verify_release。只为遍历允许只读 O_DIRECTORY 打开必要祖先；不得列出这些祖先或读取其任意文件。审计事件本身不带 dir_fd，因此通过同步 ContextVar 传递已解析绝对路径，不能误按 cwd 放行相对文件。SQLite file: URI 只按标准库解析后的真实绝对路径判断，不能把 URI 当 cwd 内普通名字。原 Ledger.claim 仅可读取本进程 PID stat。

## 耐久证据和限制

逐项先写 STARTED，结束写 TERMINAL；failfast 时未开始项如实保留。harness 不改 test body 或 setUp，通过 doCleanups 在原清理前归档每项完整 synthetic fixture；setUp 失败时亦尝试保全已创建前缀。每项 ZIP 上限 4 MiB 内容、128 件、单件 2 MiB，含逐文件 manifest。全部 stdout/stderr、固定 pins 前后对账、实际资源、RESULT、EXECUTION_RECEIPT 和原 fixture ZIP 均保存。

SQLite 只读连接可能产生其正常 WAL/SHM 缓存副作用；测试对比明确分为非辅助缓存文件和 jobs/events 全表，不声称任意 OS 层字节绝对零变化。原账本业务行、原 control/account/registry 文件不得变化。

即使七项通过，只能支持固定源码的隔离功能结论。没有真实 SDK / Colab 私有阶段成功资格，没有生产安装或 registry CAS 授权，也不修改原 unknown 科学请求。安装与真实新任务仍需独立具体发布计划。
