# 仓库覆盖与可执行入口

2026 年 11 月 30 日美东 22:30:21 的快照有 24,741 个 Git 引用。主分支固定在 a50fce5fce9a09bfc276b37dcb9f56bd179d8ab4，研究父分支固定在 c3d8073bf2d190c2c276642ba2e7b8643399d1af。全可达历史包含 90,966 个提交、426,274 棵树和 396,652 个唯一文件内容，共 30,455,887,398 个唯一内容字节。对前次可复验的证据账本增量核对了 302 个新内容对象（7,458,473 字节）。主分支全部 11,268 个路径由原始字节重新核对 SHA-1 对象和 SHA-256 内容，11,131 个不同文件内容合计 119,173,858 字节。此次未重新逐项人工判读全部历史字节。

对同一主树再次逐个 Git 对象解码扫描并核验对象摘要。11,148 个路径是无 NUL 的 UTF-8 文本，120 个属于二进制或其他编码。研究名称、定价术语、事件动力学、编辑与载入协议五组公开表达式与文件名或文本共命中 46 个路径。HCSN 名称匹配 11 个 Rust 文件及 1 份研究说明。主分支这组精确短语未命中原论文或自由边界，先前研究分支持有可执行原价实现。词组匹配有漏检和误匹配可能，每个匹配的路径、对象摘要、首行和计数均在 inventory.json。主树的合约及运行时还需逐条检查实际调用。

| 主树组件 | 核实的用途 |
|---|---|
| hepta-neuron/src/continuous_time.rs | 显式时间剖面、左端采样规则、物理不应期和单调时间预算。接口把数值执行留给 backend。 |
| hepta-automation/src/hcsn_job.rs 与 hcsn_taskflow.rs | 任务身份、预留、进程/供应端凭据、结果回收。 |
| hepta-learning-artifacts/src/hcsn_candidate.rs | 将数据、图、checkpoint 和学习规则绑定到训练结果，包括已实际更新的参数数和单元数。 |
| hepta-bellman-operator/src/loaded.rs | 加载固定格式 HEPTTB01 的持久表式算子并校验。 |
| 研究分支的 native-reader 及本分支 pen_phase_reader | 父研究的 590 字节回归载荷，以及本轮从原始轨迹到十个 logits 的完整 24 单元网络，分属不同格式。 |

[完整对象核验](verify_snapshot.py) · [引用增量](refs.json) · [对象统计](graph.json) · [主树核验](main.json) · [研究代码路径增量](delta-hcsn-paths.json) · [全主树主题扫描](inventory.py) · [逐路径结果](inventory.json) · [继承的工作记录说明](SNAPSHOT.zh.md)
