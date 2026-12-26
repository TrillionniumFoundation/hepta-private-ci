# Agentd 只读 observation v1 独立源码审阅

## 结论与状态

限定本报告所列的源码、元数据、原失败记录字段范围，发现一项明确的晚期失败记账缺口 F1。原包应保留为未执行前身；修订后的源码、freeze/map/AUTH/request 身份尚需独立补核。本审阅没有执行任何候选 Python、AST/import、模型、编译器、H、HIA、宿主文件操作或 Git ref 写入。

受审最终 index：4f877bf35b3966d31b3a0ecf8581314c0a5eee84，8,770 B，SHA256 6622c64b5d8f5d35651babdeb75bf4d787a1c70456c58feb61c5887abd74e0f4。
受审 MF：225c3964253919418466ad8064e8fc4bd2262de6，3,441 B，SHA256 370a87bd4a37014109854553ae23835d3d51e823125d7a387973f5767a1e4b2b。
准确数量是 15 payload / 93,780 B，另加 index 与 MF 共 17 个交付对象 / 105,991 B；不是 17 payload。

本轮完整读取并首末逐字核对 26 个 Git 对象 / 5,295,061 B。三新模块共 1,043 行均全文静审。原 producer 仅核相应准备、输入/输出 schema 和生命周期字段，不扩称旧库全审。91 项静态身份、原件字段和预算算术检查全成立；这不是候选程序或故障注入资格。

## F1：输出阶段新增 close 错误可遗漏并仍返回成功

位置：
- observe_io.py（046870569d25e5e828123382861c8acda1c793ac）101–105：close(fd) 捕获所有异常并追加全局 CLEANUP，不抛出。
- observe_agentd.py（e9d42b891927b38902a721a1a67de90f5fdd6a50）511–514：只在输出保存前，将当时已有 CLEANUP 复制进 RESULT 并置失败。
- 同文件 530–540：随后才执行所有 snapshot、INPUTS、RESULT、OUTPUT_MANIFEST 的 put。
- observe_io.py 296–314：put 的创建、写入 fd 收尾、目录收尾、全量读回均继续使用上述 close；没有拒绝本次新增 CLEANUP 的条件。
- observe_agentd.py 541–544：末端只根据先前 observation_complete 打印和返回，不再读取 CLEANUP。

静态可达反例：原读取工作完成，511 处 CLEANUP 为空；某次最终 put 的 fd close 抛出 OSError，被 close 吞下并追加 CLEANUP；后续 fsync/readback 成功。put 仍登记输出并正常返回，主入口仍可 exit 0，已序列化的 RESULT.cleanup_errors 为空。原件的内容读回通过不能代替这一失败事实的记录。

这不是已观察到的宿主错误，也不证明数据已丢失；确定缺口是“新增收尾错误被忽略且可保持成功”的控制流。Root 已确认此源级问题，作者已接受最小修订方向：put 入口记录 cleanup 长度，完整收尾及成功输出 pin 登记后若增加则抛出；终末 stdout/exit 前再检查 cleanup；外层失败优先保留原 first_error，其次真实最早 cleanup，并保留已写输出前缀。不应自动重试或改写旧结果。本报告不预填该修订已完成。

## 只读范围与路径边界

observe_agentd.py 14–36 固定新观察根与唯一旧 Agentd 根；202–352 从已固定旧 RESULT、Root 所填完整 MF、原 freeze/plan 接出原件、九个 source payload 和十一个 external 文件。source/目标路径由原固定字节与显式路径比较共同约束，不接受现场自由选择其他工程目录。

observe_io.py 118–184 使用逐级 O_DIRECTORY/O_NOFOLLOW 目录 fd，普通文件只 O_RDONLY，核 fd/路径九字段身份、完整 SHA 和 EOF。源根与 cache 原有文件没有写、rename、unlink、chmod、signal、子进程或 Cargo 路径。只有新根下 create-only run_v1、O_EXCL 普通证据文件与 fsync。-I/-S/-B 限定入口，并避免候选 pycache 写入。读取可能改变 atime，原九字段 stamp 明确不含 atime；“只读”不被扩成文件系统所有元数据绝不变化。

source_snapshot 127–150：10492 个原 workspace 成员逐字核两遍，总 110705193 B；源码唯一 LICENSE 符号链接仍为原 COPYING 文本规则。模式和普通文件单链接要求沿原 prepare；原 prepare 246–259 实际确实创建这个链接，没有把链接内容文件冒充原符号链接。

cache_snapshot 153–189：2268 个固定 primary 两遍核完整内容，总 343508292 B。原十对 primary 若当前 nlink=2，必须原 alias 同完整 metadata、内容 pin；否则 primary 必须 nlink=1。非 pair 仍与原 private_cache_after metadata 比较；没有将未知链接数放宽。指定 nucleo LICENSE 链接只读其既定目标 pin。新生成 cache 其他成员仅做全量元数据清单，明确列为 unhashed_generated_names。root credentials/config 四名只检查存在即拒绝，不读取内容。

target/tmp 只调用 inventory，不读其文件内容；特殊文件和未声明符号链接拒绝。全量元数据稳定不证明 target 全内容、无打开 fd 或未来不发生写入。旧 run 顶层集合必须恰好为原 MF 成员、MF 自身和四个生成目录。

## /proc 与当前 unit 的限定语义

observe_process.py 54–170：最初枚举有限数目的 numeric PID，只读 stat 身份与 cwd 链接；只有 cwd 位于固定旧任务根的种子、本次观测的同组进程及可见后代会进入详细检查。该详细检查读取 cgroup、fd 链接、任务路径 fdinfo access flags，以及 maps 中属于任务根的投影。不读 /proc argv、environ、内存、凭据或通过 fd 引用的文件内容；旧构建自身 argv/stdin 原件是另一个显式的历史输出准入角色，不能和 /proc 敏感字段混为一谈。

历史 receipt 没有 PID/PGID，代码不补造，也不猜 cgroup。两次当前进程样本之间有空隙；不可读 cwd 的 PID、改组/改 cwd 和新进程保持未解决相关性。bounded_scope_clear 的含义仅限可读匹配范围，scope_limits 同时保留此限制。即使该字段为 true，warm_permission 仍为 false。

UNIT_OBSERVATION 是 Root 对三个完整原工具结果的显式标准化输入，而非候选自行证明任意 MCP schema。代码核完整 packet pin、精确 unit/job/host、时间非空、三份 raw 非空和固定投影；raw→projection 的语义责任明确留给 Root。当前 raw 记录缺 ControlGroup，标准化为 null，未合成路径。需要 Root 后续填真实 observed_at 和原始 packet；本审不将空模板当当前实际。

## 原失败证据绑定：已独立读取的实际

正常 ref 4f9d3ab5a93027bcc8c20094d8726b2d13cd2ba8：
research/ndu_completion_20261219/agentd_neuron_install_qualification_20261222/failed_actual_v1/。

本审完整读取 RESULT 1301346 B、原 command receipt 35263 B、PREPARATION 3784185 B、OUTPUT_MANIFEST 1466 B 和 ROOT_REVIEW 7097 B，均 SHA 与声明相同。其余大源树/日志未重复全文运输；它们的完整捕获与 SHA 采用 Root 已接受原件记录，候选真正观察时仍须全部读取，不能用本审报告替代。

已核原主记录：
- schema 正确，passed=false、passed_cases=0、admission/prepare completed、rust incomplete，8 个测试全部 not_run。
- 只有 compile_real_agentd_lib 一条命令；returncode=-9、first_error=absolute_deadline、elapsed_ns_before_receipt=1519977242440。
- started/wait_returned/waitpid_ECHILD/双 EOF=true，cleanup_error=null；process_group_absent=false 原样保留。
- receipt 与 RESULT 嵌入对象相同，原两流完整 bytes/SHA 与 MF 和 observed/retained 字段接合。
- 原 inputs_before/after 22 个角色全部相同，完整 pin 与固定九源、十一外源、freeze、AUTH 接合。大于 2^53 的 JSON 整数另做保留原十进制字面的比较，没有用 JavaScript Number 舍入掩盖 metadata 差异。
- prepare 已完成 10492/110705193 source 和 2268/343508292 cache；private_cache_after.complete=true。原 old_tree_before/after 为同一 10494 项 digest 813136da7bff2972b551606aa060504d086e9c514d9bc9755d80e7ff0cdbf90c。
- 原 manifest 是 10 个输出成员；加 MF 本身共 8754289 B。新程序 top membership 要求 10 成员+MF+4 目录，共 15 项，处于 69 上限内。
- Root H status 原 job 1a2b0e9a25c-d253-2cbe5 已 failed/exit1、完整持久终态、双 EOF。Root 当前 system/user exact unit 均 not-found/inactive/dead/MainPID0；该事实与原 group_absent=false 分开。

本审没有重新观察宿主当前状态，也未声明现今 cache/source metadata 必然仍满足历史门。

## 预算核算与失败范围

源/plan/freeze/AUTH/request 的路径、limits 对象和全部固定字节一致；新 native 固定 5 文件 / 63717 B，再加 Root 填 AUTH 与 UNIT packet。模板仍 approved=false，实际 publication/MF/unit/H/RESULT 槽保持 null；warm_compile_authorized=false。

完整成功读取上界逐项相加是 1925385728 B，低于 2 GiB=2147483648 B，差额 222097920 B。已独立核 workspace 2×110705193、cache 2×343508292、全部十 alias 2×77310790、原源/外源/AUTH 双读、MF/原 evidence 上限、unit 双读、bootstrap、新输出全读回。两次 /proc stat 采用 2×(16384+1+2×256)×4096；cgroup/fdinfo/maps 分别为 2×256×4096、2×32768×4096、2×256×262144。每个实际 read 请求前核剩余字节空间，实际返回字节和 EOF 调用计入；短读不会得到免费额外 calls。

H/work/final=180/150/170；1 GiB 是请求 MemoryMax，CPU100。200000 read、1000000 metadata、600000 opens、96 MiB 输出、512 write、128 fsync 保留；各独立最大值不保证能同时在共享 calls/time/memory 上限内完成。scandir(fd) 也预留 duplicated handle。隐式解释器/import/page-fault I/O 不冒充已逐系统调用计量。未测 RSS、运行时和全工作集不预称可完成。

只读主体首错会保存 partial snapshots；原固定输入最终回读受 170 秒和原共享帽约束。late put/serialization/fsync/readback 抛错会在 stdout 保留 first_error、late_error、已登记输出 pins；F1 恰是其中被吞下的 close 异常尚未升为 late failure。原包在 F1 修复及其所有身份补核前，不应被本报告标为可执行通过。

## 后续补审边界

仅补新 close/末端错误选择差分和相关 freeze/map/AUTH/request/index 身份；原 15 payload 前身不改，原 Agentd deadline 失败不改。本报告不提供 warm 构建许可。新的 warm runner 仍须独立审 source/cache/current compiler、当前 target 复用和原 Owner/资源门。
