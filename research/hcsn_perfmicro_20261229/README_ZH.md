# PERF-01 的 131 个进程计时点与记忆库查询试验

[早期同机 16 路实测](../hcsn_perf_actual_20261229/README_ZH.md)中，模板组 T 每批平均消耗 2.383455 秒运行端 CPU，比四秒窗口约 1.025 秒的理想配额多 1.358455 秒。即使把第一次 B 请求之前工作进程的全部 1.136910 秒算作免费，仍剩 1.246545 秒。这个算术试验保留其他实测用量，不能用作改动程序后的耗时预测。

## 为什么细分第一次请求之后

[复算输入](../hcsn_perf_actual_20261229/CAPTURE.txt)包含三次各路停等时的父进程 CPU 读数和整批等待用量。下表取四批 T 的均值，单位为 CPU 秒。后两项可能混合不同计量口径，保留差额的正负号。

|阶段|均值|
|---|---:|
|累计到首次 B|1.136910|
|B 到 B2|0.194948|
|B2 到实际 C|0.567882|
|等待回收总量减 C 时累计量|0.428385|
|驱动进程|0.017309|
|模板进程|0.034969|
|限制组扣除已核算进程后的差额|0.003053|

[PRIOR.json](PRIOR.json)还保留每秒 100 格的辅助统计。其中四次夹具和四次记忆阶段分别约 0.548 和 0.550 秒。格点无法精确分配到相邻函数。按签名试验的实际控制顺序，每路在首次 B 之后还有 B、B2、C 三次观察者开库和 C 的一次行为端开库，16 路合计 64 次。B2 与 C 之间还包括两个结局的复核、使用前承诺以及新的真实签署。只消除传输时间解决不了缺口。

## 新试验树

从[原调度器对照](../hcsn_perfruntime_20261229/PLAN.md)的生成内容继续，单独冻结 [89f1707](ASSEMBLY.json)。旧版两组比较的是模板策略。这个版本两组都在计时窗内生成本批模板，R 是两个工作线程，T 是当前线程。两组都增加相同的计量。原 39 次 ACCOUNT 和配对 CPUPOINT 保留，每轮另加 23 次 SUBPOINT，四轮合计 131 个进程时钟点。相对上一棵调度器试验树，三个测试文件增加读数，Linux 的开发依赖明确启用现有 rustix 的 time 特性。生产依赖、业务代码和签名验证不变。

- 每次夹具拆出注册、复制、检查点、行为端记忆开库、信任材料和入口。决策拆出预检、运行器、记录核验、请求、选择、签署和准入。
- 观察阶段另读见证、模板安装、观察者开库、来源写入、记忆写入、启动、绑定、签名对、错误签名拒绝和提交。原标记保留各段尾部。区间含当前进程的其他线程、打点和日志开销，不能解读成某个函数的独占耗时。
- 每路检查顺序、时钟单调、三个外部读数被对应请求和下一次标签读数夹住。131 段必须精确并回 39 段。独立复核器直接按原始数字重建完整统计摘要，包括 B 前后、三次停等之间、回收差额和运行端组 CPU 守恒。
- 保留 479 个包级用例、13 项原有跳过、25 个程序、独立进程冷读和 23 项异常重放拒绝。预跑批号 6 两路 R、T，正式规模批号 8 十六路 RT、TR、TR、RT。每批都有独立的意图文件和一次性模板，开始后的异常不补跑。
- 同机两服务保留原配额与四秒要求。只有四对都完整、每对运行端 CPU 都降低且最慢主窗口未增加时，才建议扩大诊断。任一批超过四秒即不能据该序列主张正式时限通过。同机试验不能替代三台机器上的正式验收。

[解析测试](TEST.json)中两种调度器的合法样例都被接受，1,302 个错误输入被拒。[数值测试](NUMERIC.json)用 132 条合成时钟轨迹检查解码与复算并拒绝 70 次修改。它们不启动 Agentd。此目录的构造记录不包含新树上的完整 Agentd 实测值。

## 独立 SQL 组件

单独使用 16 份锁定的记忆库迁移和源文件中的 131 个必需对象。每次复制新的无所有者文件，启用 WAL、FULL 和外键检查，先执行 quick_check 与 foreign_key_check。每个方案四对，每对每臂 64 次。下表仅计 Python sqlite3 语句执行和取回行的进程 CPU。两轮各用自己的同时期对照，不跨轮比较绝对耗时。

|改动|64 次平均候选减参考|候选更快|
|---|---:|---:|
|[按名分组，序号为常数](LOOKUP.json)|−7.824 ms|4/4|
|[同一语句，以一个 JSON 数组绑定全部名称](ONEBIND.json)|−40.401 ms|4/4|

两个候选都先按必需名字求数量，唯一匹配才直接选取行号。重名时仍执行原来的无序 LIMIT 1，最后按声明顺序输出。每个方案独立检查 108 种组合，涵盖缺失、重名触发器、反向扫描及自动索引开关。单参数方案还把同一索引删除并用同名视图替代，按原逐项语句独立核对。这只覆盖受测数据与 SQLite 版本。初步筛查见 [SQL.json](SQL.json)，其中需要额外语句的查表分支有跨提交观察的风险，没有进入拟议查询。

JSON 编码在 Python 定时窗前完成。配套原生组件从固定源码取得两段 Rust 查询，在时间窗内构造并绑定全部参数。它用已封存测试程序指纹所指的 SQLx、serde_json、Tokio 和 rustix 编译。即使原生测量重现这项节约，也还需要整个记忆库与 Agentd 包回归、独立候选构建和真实交付。此处没有向宿主安装查询改动。

## 离线复现

Python 3.11 以上。在研究分支根目录操作。完整公开历史对象库 G 须包含 perfpath 所需的两个历史提交。ROBUST 是 f564ad396e3142fa306b6a40305c6c24b33f539d 的检出目录。构造脚本拒绝覆盖已存在的输出目录。

~~~bash
set -euo pipefail
D=research/hcsn_perfmicro_20261229
T=tools/hcsn/perfmicro_20261229
P=tools/hcsn/perf130_20261229/pins.json
OUT="$(mktemp -d)"
sha256sum -c "$D/SHA256SUMS"
python3 -BS "$T/check_static.py" . "$D" | cmp - "$D/CHECK.json"
python3 -BS tools/hcsn/perfpath_20261229/source.py "$G" "$OUT/base.py" > "$OUT/base.json"
python3 -BS tools/hcsn/perfruntime_20261229/generate.py "$OUT/base.py" "$ROBUST" "$OUT/clock" | cmp - research/hcsn_perfruntime_20261229/assembly.json
python3 -BS "$T/table.py" "$G" "$OUT/tree.tsv"
X="$OUT/trial"
python3 -BS "$T/compose.py" . "$OUT/clock" "$ROBUST" "$OUT/tree.tsv" tools/hcsn/perf_actual_20261229/build.py "$X" | cmp - "$D/ASSEMBLY.json"
python3 -BS "$T/compact.py" "$X" "$D/ASSEMBLY.json" | cmp - "$D/INSTALL.json"
python3 -BS "$T/test_detail.py" "$X" "$D/ASSEMBLY.json" "$OUT/clock" "$ROBUST" | cmp - "$D/TEST.json"
python3 -BS "$T/test_audit.py" "$X/install.py" | cmp - "$D/NUMERIC.json"
python3 -BS "$T/nativegen.py" "$ROBUST" "$P" "$X/native.py" | cmp - "$D/NATIVE.json"
python3 -BS "$T/lookup.py" "$ROBUST" "$P" > "$OUT/lookup.json"
python3 -BS "$T/onebind.py" "$ROBUST" "$P" > "$OUT/onebind.json"
~~~

已持有上个实测候选 OLD 时可选 install.py，它读取 OLD 中保留的公开树，与大版使用完全相同的覆盖内容。没有旧候选时用 restore.py 从完整 G 构造。可选的 cache.py 只接受前一轮实测的精确封条，核对旧版配置、树、脚本、程序、日志与独立目录。本机同设备满足至少 12 GiB 可用余量时，复制旧 signedcheck 构建产物并排除与源共享 inode，先将旧测试程序移出新目录的搜索位置，再由新树离线构建。旧封条和用例不能代替本轮实测。

~~~bash
NEW="$OUT/new"
J="$OUT/journal"
python3 -BS "$X/restore.py" restore "$G" "$NEW"
python3 -BS "$X/restore.py" probe "$NEW"
python3 -BS "$X/build.py" "$NEW" profile
python3 -BS "$X/build.py" "$NEW" cli a
python3 -BS "$X/build.py" "$NEW" suite a
python3 -BS "$X/combined_seal.py" "$NEW" a a
~~~

只在有资格运行独立诊断的环境中使用下列入口。PIN 取本轮封存结果，N 由操作者按顺序从 0 到 9 显式传入。完整序列结束后才汇总。原生 SQLx 组件在测试根以外的独立可写目录运行。

~~~bash
python3 -BS "$X/diagnostic.py" local "$NEW" "$J" "$PIN" "$N"
python3 -BS "$T/replay.py" "$NEW" "$J" "$PIN" 10 > "$OUT/records.txt"
python3 -BS "$T/audit.py" "$OUT/records.txt" > "$OUT/intervals.json"
(cd "$OUT" && python3 -BS "$X/native.py" "$NEW" "$PIN") > "$OUT/native.json"
~~~

使用 OLD 时，在恢复步骤将首行恢复命令换成 `python3 -BS "$X/install.py" restore "$OLD" "$NEW"`。如需复用缓存，在应用 profile 后、构建 CLI 前执行 `python3 -BS "$T/cache.py" copy "$OLD" "$NEW"`，试验完成后用相同参数将 copy 换成 verify。预检、编译或计时失败应连同原始结果单独保留。
