# PERF-01 可单独构建的调度器对照

**已生成独立试验树和可重放的离线恢复程序，未取得这棵树上的整包或 Agentd 实测结论。** 试验固定在 [PLAN.md](PLAN.md)，SHA-256 为 acf24e0be0c4ea86533643c7d4325921411fa362c762c72732546ce059b154ac。旧树与 REG130 的空库交付实验仍单独保留。这一轮只研究工作进程的调度器和 39 个标记之间的真实进程 CPU。

## 为什么单测这一项

16 个工作进程共用一个逻辑核。旧入口中每个写者先开两个 Tokio 调度线程。候选让每个工作进程在当前线程驱动异步任务，仍然保留阻塞池和 SQLx 线程，不声称整个工作进程变成单线程。所有签名、控制、提交、恢复、真实 B1、B2、C、独立目录、标签隔离和进程数量都保留。等待外部应答时阻塞当前线程可能使某些异步任务无法运行，内部路径也可能显式依赖多线程运行时。任一故障都保留。

两组都在批次输入落盘后，从同一测试程序新建和封存一次性空库。R 使用两个 Tokio 调度线程，T 使用当前线程。模板生成进程不接触选择开关。每个测试进程在开始前声明实际分支。独立冷读沿用先前的同步路径。常规无开关包测仍走两个线程，不能用整包成功代替当前线程的技术预跑。

[生成清单](assembly.json)核对了公开树 ab87d5f02570dba8c1ce3901ff7e3648a93699dc、上个候选 2dc22900727997967d89dcae010c09b70a6dfd0b 和本次 009285b0f5556390ca0af799e5dd701fb5a9384f。相对公开树新增或改变的 Rust 内容只有三个测试文件。相对上个候选变化的是 objective_published_commit_tests.rs 和 objective_published_sample_tests.rs。两个[根目录编译输入](../hcsn_perfops_20261229/README.md)也按原文件摘要纳入独立的 981,704 字节恢复脚本。以下命令仅写入新目录。

## 可直接辨认的成本

在 Linux 的每次原 ACCOUNT 标记前先读一次 ClockId::ProcessCPUTime，在原标记后紧接写 CPUPOINT。记各路第 j 次累计读数之和为 \(L_j\)。第一段从进程 CPU 零点起算，其余段取 \(L_j-L_{j-1}\)。每一批只在自身内部相加。各路的 B、B2、C 外部读取值都必须被对应请求点和下一点严格按先后包住，允许计数相等。与原始 100 Hz 格点相比，进程 CPU 读数可直接用于分段，不再由格数分配猜测每段余数。

- 每段含所有线程、相邻日志、记账本身、并发活动和运行时开销。加入时钟和输出两组都要付费，不能推断旧版未插桩时开销。
- CPUPOINT 不含已等待后代，使用单独的等待总量减最后进程钟保留有符号差。这个差额还含退出和接口差异，不解释为独立读者的耗时。
- 组用量减掉准备、四次夹具和四次记忆对应的父进程 CPU，可以核对这三类之后还剩多少。即使有了实测分段，也无法把这个算术值直接当作删减后的程序速度。
- 主控主窗口仍从双 ready 到双 end。首次 B 的中转墙钟和运行端组 CPU 分别取值。结果只允许同机双服务诊断。生成器关闭了其他启动入口，不能把本轮响应写成正式 REG130 交付。

[静态和解析检查](checks.json)从实际生成包中抽取 29 项协议文件，在独立目录完成导入，检查了共用模板分支、禁用的原远程路径、调度器和时钟函数是否与独立组件逐字相同。使用[单进程时钟样本](../hcsn_perfcharge_20261229/clock.json)测试日志解析和求和，十项变更全部拒绝。没有用这些数字生成交付结果、签名或 Agentd 时延。

## 生成和核对

RESTORE 为[上一阶段](../hcsn_perfpath_20261229/README.md)生成的原恢复程序，ROBUST 为 f564ad396e3142fa306b6a40305c6c24b33f539d 对应检出目录，需能离线读取完整的 Rust 树对象。G 必须是未创建的新子目录。Python 3.11 或以上。生成器以树摘要复核 10,633 个文件的路径、模式与对象，输入不一致则拒绝。

~~~bash
set -euo pipefail
T="$PWD/tools/hcsn/perfruntime_20261229"
D="$PWD/research/hcsn_perfruntime_20261229"
OUT="$(mktemp -d)"
G="$OUT/runner"
python3 -BS "$T/generate.py" "$RESTORE" "$ROBUST" "$G" | cmp - "$D/assembly.json"
python3 -BS "$T/check.py" check "$G" "$D" research/hcsn_perfcharge_20261229/clock.json | cmp - "$D/checks.json"
~~~

独立 Rust 组件在另一个空目录运行。只需本机已有离线 Cargo 依赖，不需要 CLI 或数据仓。它生成一个最小测试程序，并在同一二进制中执行两个调度器、异步和阻塞池交换及三次停等。它不访问 Agentd。实际重跑必然产生新的计时。

~~~bash
mkdir "$OUT/component"
(cd "$OUT/component" && python3 -BS "$T/component.py") > "$OUT/component.json"
python3 -BS "$T/check.py" component "$OUT/component.json"
~~~

## 单独的真实程序执行入口

以下步骤供具备构建和试验条件的独立环境使用。本目录没有用组件耗时填充这些步骤。SRC 仅需提供已核验的起点 Rust 树对象。NEW 与 J 必须使用全新目录，不能指向先前的实验或用户工作副本。恢复和生成的脚本放在 NEW 之外。

~~~bash
NEW="$OUT/trial"
J="$OUT/runtime-records"
python3 -BS "$G/restore.py" restore "$SRC" "$NEW"
python3 -BS "$G/restore.py" probe "$NEW"
python3 -BS "$G/build.py" "$NEW" profile
python3 -BS "$G/build.py" "$NEW" cli a
python3 -BS "$G/build.py" "$NEW" suite a
python3 -BS "$G/seal.py" "$NEW" a a
~~~

PIN 取本次封存器返回的 pin。每次显式给出唯一位置 N，从 0 至 9 依次执行，先两次技术预跑，再四对十六路。任何失败须原样保留。下一位置依赖先前完整核对的结果。十个位置均完成后再运行 summary.py，逐一复核程序、批号、模板唯一性、时钟和原协议、每批 23 项变更拒绝、四对差值及最慢值。是否建议扩大诊断仅按预先规定的条件判断，输出始终为 qualification=false。

~~~bash
python3 -BS "$G/diagnostic.py" local "$NEW" "$J" "$PIN" "$N"
python3 -BS "$T/summary.py" "$G" "$D/assembly.json" "$NEW" "$J" "$PIN"
~~~
