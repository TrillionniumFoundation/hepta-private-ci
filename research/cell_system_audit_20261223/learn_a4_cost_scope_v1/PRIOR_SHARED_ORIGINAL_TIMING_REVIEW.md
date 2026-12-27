# 原始共享科学成本计时复核 V1

状态：只读复核完成；未生成可直接准入 A4 的 COMPLETE 成本投影。

本报告只读取既有源代码、结果元数据、原进程请求和开始/终态回执。
0 新构建、0 Reader、0 native、0 模型、0 数值资格；没有打开任何 T/V/E payload。
原 CURATOR_RESULT 的元数据及路径清单不等于读取其引用的数据文件。
精确原件路径、完整 SHA256、46 个读取原件和逐项计量范围见同目录 JSON。

## 1. 可确认的实际耗时

| 原工作 | 原字段 | 实际 ns | 该计时的完整覆盖范围 |
|---|---|---:|---|
| A1 两个 HIA 核的一个 build driver | BUILD_RESULT.wall_ns | 361855761 | main 入口至结果准备；不含最终结果写入 |
| A1 父进程执行该 build command | BUILD_HIA.COMMAND.wall_ns | 422242978 | 子进程启动至退出，并含 stdout/stderr flush+fsync |
| A1 ROG wrapper | HOST_BUILD_RESULT.wall_ns_before_final_receipt | 481017850 | argparse 后至库/工具检查结束后的结果准备 |
| HAR 原六源 curator driver | CURATOR_RESULT.wall_ns_before_result | 12015320556 | argparse 后至 archive close；不含最终结果写入 |
| HAR 父进程执行 curator command | CURATOR.COMMAND.wall_ns | 12085384665 | 完整子进程及流 flush+fsync |
| HAR curator wrapper | WRAPPER_RESULT.wall_ns | 12150225158 | 部分前置核验之后，至子进程结果/normalizer/原 archive 后验核对完成 |
| HAR 官方 GET V2 | DOWNLOAD_RESULT.wall_ns | 39474622013 | 前置核验之后，完整 GET、archive 持久化/身份核验及目录检查至结果写入前 |
| HAR 原 GET V1 失败 | DOWNLOAD_FAILURE.wall_ns | 1476995570 | 原失败分支计时，0 body bytes 仍是 1 次 GET 和非零成本 |
| HAR HEAD-only 观察 | RESULT.wall_ns | 1632009643 | 原 HEAD 观察至结果准备；0 GET、0 body read |

A1 的两核是一次 driver 内的 eligibility 与 update 编译。
原编译回执分别保留 native_elapsed_ns=40942678/29339582、
wall_elapsed_ns=75289363/54305315。这些区间包含在表中 driver/command 内，
不能再把它们加到 command 或 wrapper wall 上。
A1 的内层、父 command、外层三个时段彼此嵌套；curator 同理。
CPU、wall、最大单子进程 RSS、cgroup peak 的含义也不同，不能相互替代或重复相加。

## 2. 完整子进程计时与完整原作业计时必须区分

A1 build_hia.py 和 curator prepare_har.py 的最终 JSON 在各自 timer 取值之后写入。
父 command 的定时器包住 subprocess.run，并在子进程退出及流 fsync 后取值，
所以 422242978 ns 和 12085384665 ns 是真实完整子命令的已测区间：
包括该子进程的内部结果写入、解释器退出及父端流持久化。

它们没有包括父 command 之外的科学检查。A1 之后仍有两个 readelf 调用、
实际库字节/工具身份复核和 HOST_BUILD_RESULT 写出。
curator 之后仍有结果、T1 normalizer、PUBLIC_MANIFEST、源 archive 检查、
输出体积统计及 WRAPPER_RESULT 写出。

外层计时范围更广，但仍不是完整作业：
A1 的 perf_counter_ns 起点在 argparse 后，终点在最终 cgroup 读取及结果写出之前；
curator 的 monotonic_ns 起点甚至在 GO、source、download result、61 MB archive 身份核验
以及输出目录同步之后。不能以外层字段名 wall_ns 推断覆盖其之前的所有工作。
GET V2 的 timer 也在 GO/source 预检与输出目录同步之后，结果 fsync/print 在其终点之后。

因此，现有字段可直接作为明确命名的已测区间。
若要求原科学作业从全部准入/初始化到最终留存的完整单调 active_ns，
本次读取没有找到覆盖全部边界的一对原单调端点，不能直接填 COMPLETE。

## 3. 已进一步读取原监督进程开始与终态

五个 job 的 started.json / exit.json 均严格匹配 job_id 与 launch_nonce。
同一 40463 B runner.py 的 SHA256：
65564ce756f3a341def2cf34b2c0d54ef3e75960923c6002c4c56db13564ebf1。
已完整读取 A1 的 runner，并逐文件核四个 HAR job 的 runner 相同 SHA。

| 原 job | 原开始→终态 Unix 毫秒差 | 终态 |
|---|---:|---|
| 1a2a485e936-d253-157d6，A1 ROG build | 558 ms | exit 0 |
| 1a2a53c6ead-d253-1698c，curator | 12278 ms | exit 0 |
| 1a2a53a332c-d253-1695f，GET V2 | 39591 ms | exit 0 |
| 1a2a52fc2d3-d253-16874，GET V1 | 1568 ms | exit 1，原失败 |
| 1a2a534ae14-d253-168e8，HEAD | 1720 ms | exit 0 |

这些原件说明 workload 的终态与 log durable/complete。
源码明确两个时间戳都来自 int(time.time()*1000)：
started 在实际 child 派发前写入，正常 terminal 在流 drain/fsync 后取值，
随后才写 exit.json 和 witness。前面的 supervisor 初始化以及最后 terminal/witness
写出不在这一对时间戳里。

这是 Unix realtime 的毫秒差，不是原 CLOCK_MONOTONIC 测量：
没有保存单调起止对，也没有保存 clock-step / suspend 校验。
原 proc_start_ticks+boot_id 用于进程身份，不能补出单调的终点。
MCP created_unix_ms 也不是 child 开始时间；不得拿 controller 创建时间
和 worker 终态跨域相减来填 active_ns。

上述差值可以作为原件支持的描述性监督区间，并保留其时钟和分辨率。
未经单独声明的时钟/范围前提，不能把它改称“完整精确单调耗时”。

## 4. A4 准入影响

已读当前 shared_costs.py：
/home/alex/work/cell-fcf2-learn-a4-coordinator-v3-20261223/source/shared_costs.py
2421 B，SHA256 4b569da0fdb8d9632d70f76b7e4ab11aff9f036aa256daf354ef015ec9e154fd。

它要求每个原 receipt 一条 COMPLETE shared_science 行，
finished_ns == observed_through_ns，且未知 prior 必须拒绝首次科学准入。
它只验证 root 审阅的离线投影结构，不会从原回执自动证明计时事实。

因此本报告不输出冒充该 schema 的合格输入；full_job_monotonic_active_ns 保持 null。
可确认完整的 child command 区间，不代表同作业其余检查和留存耗时为零。
若 root 决定采用这些完整子命令作为预先明示的科学边界，并将确定的
外围工作列为工程/测量成本，需另行明确范围、例外与原件绑定。
若采用监督区间或保守预算，需另行声明其时钟假设、精度和上界来源。
这些都是需要明确审阅的计费合同，不能在 JSON 投影中静默替换。

本报告没有替 root 选择任何修订；严格全作业单调计费的未知仍是未知。
特别不能因预算紧而删除失败、将 UNKNOWN 改 0，或相加嵌套区间来假造总量。

## 5. 原件定位与范围限制

A1 原 BUILD_RESULT：
/home/qian-qi/hepta-cell-fcf2-learn-a1-20261223-v2/rog-fallback-v1/evidence/build/BUILD_RESULT.json
8126 B，SHA256 eaa110ec546ba160f834c830e1133d4312ee0c9a2f8560386698b597ff83b172。
Pocket inputs/HIA_BUILD_RESULT.json 完整字节与该原件相同。

HAR 原 curator 结果：
/home/qian-qi/hepta-cell-fcf2-har-download-plan-20261223-v1/curator-attempt-v2/prepared/CURATOR_RESULT.json
24212 B，SHA256 382d72519a2be93a74e57ab18a44b127c25c80fc615b72c9ce3c5c9543e0ce8b。

HAR GET V2 原结果：
/home/qian-qi/hepta-cell-fcf2-har-download-plan-20261223-v1/download-attempt-v2/DOWNLOAD_RESULT.json
1784 B，SHA256 a24a90dd8039e44e17f1cfbac22d309640254ada2112dbeb0c5d6756c3b2fd5d。

本次仅定位要求的成功 HIA build、数据准备/下载及相邻 GET 失败与 HEAD 观察。
它不是全历史成本目录：旧云失败、两次 Reader cancelled、metadata/transfer、
后续收档等均保留原事实，未在这里补零、删除或归为成功。
A2 构建成本由另一审阅者核对。整个复核没有重新执行任何旧过程。
