# Rust 可观察 history adapter：实际只读独审

结论：本次固定测试可接受，保留资源和观测范围。独立元数据核验为 **152/152**，手工语义检查为 **18 项**；两类计数分开。未新增编译、测试、求根、模型或 Git 操作。

## 实际结果

唯一作业 `1a2ca2da7c7-13a23-b16` 的原回执和安全状态投影记录 succeeded / exit 0。`just test -p codex-hepta-bellman-operator` 实际输出 130 PASS、0 skipped，其中七个新 history 测试逐名对应实际 formatted 源码。

新测试覆盖：可见 observation 后不同动作的完整策略、付费信息与 blind 路径差异、费率乘 delta 一次、标签/语义 binding、零质量非法终值拒绝、原 count 帽，以及组装/递归共享预算和取消。固定源含 12 次 adapter 调用（5 返回、7 拒绝）和 1 次原 solver 直接计数对照；日志没有独立逐调用 trace，因此没有把源级调用数写成新的逐调用实际计量。

## 源码与原件

六份原 proposal、六份实际格式化源、六份格式化差分、原 source peer/freeze 与实际前后记录构成精确身份链。四份非空差分只含 import 排序、排版、尾逗号和末尾空行；两个其他文件未变。实际 checkout 基提交为 `50e89500d0c1b33963646dd19b5f794614865ff4`，工作树六项 modified/added 由原记录保留；本审计不宣称这些改动已存在于该提交内。

原格式化阶段的 `FORMATTED_NOT_COMPILED_OR_TESTED` 与零 compiler/tests 标签保持原文。后续成功测试由其后独立 actual 原件说明。Cargo 的未使用 imbl patch 警告完整保留。三个入口及五个锁/配置基础件的原 before/after pins 一致；本次没有重新读取远端这些文件。

## 时间、终止和资源

|记录层次|秒|
|---|---:|
|日志编译|52.44|
|日志 nextest|0.753|
|科学树监督|53.64527031200123|
|完整测试 wrapper|53.90860199101735|

这些时间有包含关系，不相加。树限 540 秒、H 外层 600 秒，原件记录未超时。原监督记录 leader 已 reap、整树静止、清理完成；本审计没有重新观察运行中的 PID。

两次资源原件均显示 supervisor 属于本 job cgroup，2 GiB memory.max、1 CPU 配额、affinity=[0]、16 GiB AS。两次 memory.current 是当前值而非峰值；没有连续采样或 scientific leader 的直接 membership 样本。FSIZE 1 GiB 只在 before 出现，未伪造 after 字段。

## 审计修订历史

V1 reader 误把 before 的格式化历史字段与 after 的精简身份字段要求整对象相等，得到 151 检查中一项失败。原 reader 与报告完整保留。V2 只修此 schema 对齐：after 必须恰含 path/bytes/SHA，六份共同身份逐一一致，其余字节、差分和日志核验不变。V2 152 项全部通过。该误报不属于 Rust 科学执行失败，也没有引起重跑。

该结果证明固定 Rust 接口和测试的运行情况；不宣称自然条件律、HCSN encoder、真实 owner 执行或完整事件成本已接通。
