# 同机分进程的西雅图十二年复验

[原任务与标准](FREMONT_PLAN.md) · [首次跨机执行](FREMONT_SERIES.md) · [付款方式比较](SETTLE_TIMING_RESULTS.md) · [前六年](fremont_time_early.json) · [后六年](fremont_time_late.json) · [全链交付与超时](fremont_timing_result.json)

**首轮 96/96 个实例交付，87/96 在四秒内完成。** 同一主机、评分与执行分进程的训练、观察、B 计费、重新推理、选择、下一任务和两次冷恢复链条在这次试验完整。仍差九个时限。原跨机首轮 32/96、13 次中断没有消失。测试复用了已公开的任务与选择判据，不能作为新的泛化证据。

| 年 | 按时数 / 8 | 最慢，秒 | C 命中 / 8 | C 实读 | C 损失 |
|---|---:|---:|---:|---:|---:|
| 2013 | 8 | 3.700 | 5 | 1 | 135 |
| 2014 | 7 | 4.188 | 5 | 1 | 167 |
| 2015 | 8 | 3.598 | 8 | 2 | 49 |
| 2016 | 7 | 4.225 | 5 | 1 | 182 |
| 2017 | 8 | 3.905 | 3 | 0 | 319 |
| 2018 | 7 | 4.090 | 6 | 2 | 124 |
| 2019 | 8 | 3.976 | 4 | 0 | 174 |
| 2020 | 6 | 4.077 | 5 | 1 | 171 |
| 2021 | 8 | 3.873 | 5 | 2 | 167 |
| 2022 | 8 | 3.903 | 4 | 2 | 243 |
| 2023 | 6 | 4.419 | 5 | 1 | 127 |
| 2024 | 6 | 4.078 | 3 | 2 | 291 |

## 输出与采用

12 个年度分别使用空目录，每年八个全新 Rust 测试进程，申请、启动、推理、确认、读取与退出全部在槽内。沿用原程序 2c75c92c 和重建 CLI 3c1c067f，沿用[原时间和栅栏](SETTLE_OBSERVED_DELAY.md)，每阶段使用常驻读取者，B 端每十个实测输出同时到达才处理一组。执行方和评分方分别持有 A、C 或 B 的题库，只交换题号及协议消息。两端同一操作用户，原始资料对研究者已经公开。没有证明主机之间的隔离或第三方独立性。

每槽在 A 按三题两种行为训练，B 得到十个真实无分数输出后评分，逐次重新推理对照，B 回读通过才判定。C 在确认前和冷启动各有一次核对。这是受控 Agentd 和表格模型头。2,592 次终端输出、5,184 条记录、1,632 个计分动作、591 份签收、192 次恢复。三段分别实读 288、195、15 次，损失 13,270、26,771、2,149。题号、候选、B 分差、选择、逐阶段计数与按年完整的跨机结果一致。新流水具有自己的时间和输出回执。

57 槽行为相同。15 次采用里 9 次在实际 C 严格少损失且整个 C 时段多命中，6 次实际 C 判断错误。24 次候选不同而保持里 5 次满足严格标准，另有 5 次单题正确但整段命中方向反转，14 次单题错误。严格保持中只有 3 次整段损失也下降。不能把 9 与 5 当作累计策略胜出，参见[完整反事实](FREMONT_OFFLINE.md)。

## 时间和资源

全程 12 个独立限额组，单一逻辑核，每 100 ms 最多 25 ms CPU，内存 2 GiB，禁用交换，最多 256 个任务。现场最高内存 547,913,728 字节，任务数最高 69。每年从程序调度到两端退出合计 412.948 秒，资源组 CPU 增量合计 103.147 秒。准备题库和事后审计另行计。槽内合计 355.469 秒，最短 3.200、中位 3.699、最长 4.419 秒。部分批次与其他核上的编译重叠。

- 训练开始至六个反馈合计 121.687 秒，观察 104.447 秒，重复评分 100.787 秒。这些区间也包括服务和调度开销。
- 两次交换累计 2.793 秒，其中 B 服务 2.454 秒。对每个槽扣除两次交换的全时长，保持其他已测时段不变，九个超时还剩八个。最长槽仍需约 409 毫秒的额外缩短。原跨机整批耗时中交换约 821 秒。两项的核限额、机器间传输、计费和背景工作不同。

## 复核方法

[计时执行](fremont_timing.py)给每次启动写入实际使用的三个程序摘要，历史版仍只认自己的启动记录。[现场验账](fremont_evidence.py)复核原题、每项物理读取与 SQLite 流水。两台机器分别从源档与完整流水摘要复算[年度汇总](fremont_timing_report.py)，文件摘要为 bb477ad13aa04e68f05dc3ef12f2cc86b2e56ec1596367c1dfe68db14490dfcd。第二台未执行这批 Rust 实例，未收取第一台的私有帐本。另用独立 [JavaScript](settle_timing_review.cjs) 核对[前一批 104 槽](SETTLE_TIMING_RESULTS.md)的 6,240 个分段和 20 项故意改错，全部检出。用 V8 和本机 Node 分别执行，同样通过。

~~~bash
set -euo pipefail
node settle_timing_review.cjs | cmp - settle_timing_review.json
python3 -B -S fremont_timing_report.py | cmp - fremont_timing_result.json
python3 -B -S fremont_timing_report.py "$RAW" | cmp - fremont_timing_result.json
python3 -B -S fremont_timing.py install "$RAW" "$SENSOR" "$NEW"
first=$(python3 -c 'import os; print(min(os.sched_getaffinity(0)))')
for y in $(seq 2013 2024)
do
  systemd-run --user --quiet --wait --collect --pipe --service-type=exec \
    -p CPUQuota=25% -p CPUQuotaPeriodSec=100ms -p MemoryMax=2G -p MemorySwapMax=0 -p TasksMax=256 \
    --setenv="HEPTA_COGNITIVE_TEST_CODEX_EXE=$CLI" --working-directory="$PWD" \
    /usr/bin/taskset --cpu-list "$first" "$PY" -B -S fremont_timing.py trial \
    "$NEW" "$y" "$BIN" > "$NEW/$y.json"
done
python3 -B -S fremont_timing_report.py export "$NEW" 2013 2019
python3 -B -S fremont_timing_report.py export "$NEW" 2019 2025
~~~

RAW 为 36 份按[来源摘要](fremont_source.json)核对的 CSV，SENSOR 为日历 HIA 内核。沿用[上一轮](SETTLE_TIMING_RESULTS.md)的二进制和绝对路径要求。重新实测应保存新时长和标识。未带源档的仓库内重算检查原有行为、计数、时长和账目摘要，不能从摘要恢复原始私有日志。
