# 聚合未修正 renewal：forward 资格结果

冻结 source `c1d20fefa03021106b3e5ecd90c9c148e00dd22e` 的唯一正式面板已完成，**15/15 stage 通过**：四条共同接受路径、十项预期域拒绝和一项预算阶段。源码及 manifest 前后不变，收尾完整性错误为空。逐 stage 文件与 summary 的 15 项一致性核验也全部通过。

原始结果见 [summary.json](results/forward_v1/summary.json)，紧凑记录见 [forward_qualification_summary_v1.json](forward_qualification_summary_v1.json)。原始 summary SHA-256 为 `3d4d9e45936cfe35d00dd80196028b662dd443fa11113caebe571cc795c73fa0`。

## 同网格输出核对

| 路径 | 最大强度差 | 最大逐行密度差 | 计数绝对差 | 结果 |
|---|---:|---:|---:|---|
| one_interval_no_reset | 0.000000000000e+00 | 0.000000000000e+00 | 0.000000000000e+00 | 通过 |
| flat_no_reset | 5.551115123126e-17 | 1.332267629550e-15 | 0.000000000000e+00 | 通过 |
| hump_with_reset | 2.220446049250e-16 | 8.881784197001e-16 | 1.110223024625e-16 | 通过 |
| alternating_delay_one | 4.440892098501e-16 | 1.776356839400e-15 | 1.110223024625e-16 | 通过 |

密度参考把初始及各重置 cohort 分别传播后再按旧事件权重叠加，包含新输出 p_N；它与原实现共享解析段核，属于有限网格代数身份核对，不是独立连续时间真值。四条路径还通过释放索引、常数边界平移、漂移/边界速度补偿及只读数组检查。

Hump 的最早重置影响为 J[4]，增量 `0.30813658856341875`；delay=1 的交替路径为 J[3]，增量 `0.08842888116199665`。更早时刻与初始 cohort 强度一致。

## 预算与诊断边界

固定 N=128、M=128，旧 profile 在原 `3 MiB` 预算下正常抛出 `MemoryError`，其声明估算为 `12,423,344` bytes；新 profile 按独立 `2,278,528` bytes 估算接受同预算。新预算设为 `2,278,527` 时，在调用 quadrature_grid 前拒绝，调用次数为 0；恰等于估算时允许 profile 构造。这里检验数组预算机制，不是测量进程 RSS。

末态网格质量与旧 active_mass 按各自含义分别保存。例如 hump 为 `0.7977458595519291` 和 `0.8251889310549412`，交替路径为 `0.9402206933681138` 和 `0.9614002450427959`。这些量不采用同一末端释放/解析 survival 约定，没有设置相等门槛，也没有把它们当作新的全局守恒证书。

## 执行与保留

实际 unified session 为 `94006`，退出 0；主体耗时 `0.688447747` 秒，完整进程 `1.517252004` 秒。仅记录这次完成成本，不据此推断旧/新速度。没有重跑 Monte Carlo 或既有科学面板。

完整控制台与启动/退出记录为 [forward_v1.console.log](results/forward_v1.console.log)、[forward_v1.execution_started.json](results/forward_v1.execution_started.json)、[forward_v1.execution_receipt.json](results/forward_v1.execution_receipt.json)。新增结果逐文件清单见 [forward_delivery_manifest_v1.json](forward_delivery_manifest_v1.json)。旧源码和既有结果保持原样。

手工 VJP 的独立正式结果由另一 agent 保存；本报告的 15 项计数不重复包含那些测试。性能比较仍需独立冻结协议、同点正确性预检和成对计时，当前结果没有覆盖性能优势。
