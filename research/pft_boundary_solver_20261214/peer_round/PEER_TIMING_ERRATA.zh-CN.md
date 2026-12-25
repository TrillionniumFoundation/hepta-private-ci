# Peer-round 冻结版本的计时范围勘误

日期：2026-12-14。适用 `peer_round.py` SHA256 `03a817f01cf9d4a7a5f008e0cdefae719c8e6f03e92c9fbf1a67c4d9875c83a9`。已发出的科学源与 worker 不修改；本勘误更精确说明记录字段的边界。

## generation_and_statistics 不是完整阶段成本

`generation_and_statistics_wall_s` 和 `generation_and_statistics_cpu_s` 的起点在 `check_common` 和角色配置摘要检查之后。它们包含本角色行生成、仿射变换、精确 moments、body/packet 构造，以及两份 raw JSON 编码。

时间字段在返回字典的前部求值，所以不包含随后为 `statistics_packet_bytes` 进行的包编码、为 `sample_ids_json_bytes` 进行的 ID 编码，也不包含调用方写 `own_packet.json`、最终 `result.json` 或打印结果。`timing_scope` 中“size accounting”的文字偏宽；不能把该局部字段当作所有编码和输出已经完成的完整成本。

## solve 不是完整接收/验证成本

`solve_packets` 先调用 `check_common`，随后才启动 `solve_wall_s`/`solve_cpu_s`。因此该字段不包括前置的共同契约、源 SHA 和基础映射/先验解析检查。

该局部计时覆盖其后的包验证、精确归并、求解、精确 normal residual、候选构造及候选 canonical digest；返回字典末尾的顺序记录、调用方额外故障控制和最终结果写盘不在该字段内。

## 完整报告应保留的层次

局部 generation/solve 字段只能按上述边界报告。worker 外层从子进程启动到完成的 wall 包含子进程的程序执行、额外固定控制、结果写盘和打印，但仍不包括外层随后归档及其输入部署。控制面 request/collect 的跨度、实际部署包、实际统计包、归档和收集字节须另外保留；这些不能直接相加成没有定义边界的“训练成本”。

本轮没有性能优越性验收，也没有把这些局部时间与 BP 或真实模型训练比较。此勘误不改变数学问题、数据、接纳结果或已经冻结的源身份。
