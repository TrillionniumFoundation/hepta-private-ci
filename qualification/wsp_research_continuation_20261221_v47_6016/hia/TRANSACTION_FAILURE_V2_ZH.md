# Typed owner 五次补丁资格 V2：真实失败与完整保全

本次唯一测试没有通过。外层任务 `1a297622463-d253-2afb` 返回 exit 1，唯一 Rust 测试进程返回 exit 101。实际执行到第一项已知亏损事务：正向补丁和逆向补丁各一次，共两次原生补丁均正常返回；随后已知亏损分类断言失败，余下三次计划补丁没有发生。

## 具体原因

`weight_saved_rawmass_value_gate.rs` 的 `check_graphs` 将 `negative_numerators=0` 无条件用于 lower 和 upper 图。已资格 raw-mass 原语保存的是未按方向翻号的 `T(W)-W` 分子。下界 L 要求非负，上界 U 要求非正。因此原第 1 个 upper 图具有 319 个负分子、0 个正分子、0 个数学拒绝行，是正确上界；该消费器却把它误拒为不完整或不合法证据。

实际消费器返回 `saved real24 value evidence rejected: negative_numerators`。事务据此走 UNKNOWN 分支并完成原头恢复，保存状态是 `UNKNOWN_OR_INVALID_SAVED_EVIDENCE`。测试预期 `KNOWN_STRICT_COMMON_LAW_ROOT_LOSS`，因此失败。不能把本次回滚归因为已经完成的严格负值消费：严格六根值证据本身此前已实际合格，但本次消费器在 upper 摘要检查处提前终止。

## 原件核验

原 `OUTPUTS.zip` 为 2,379,850 B，SHA256 `1c772525cec48cd34f813ed95047658fff00d1213cb37a7eae45d9f2d15c5cc9`。全部 40 个成员、39 个 manifest payload 的长度、SHA256 和 CRC 已逐字核验；两个原生 intent 均有对应 returned，没有未知原生前缀。两份完整 196 字输出分别与原 R1、R3 头逐字相同，B49 原字保持不变。

完整候选 gzip 保留 162,019 B / `fcfcab250494f24bdbf63d086aa6b8246ac35e13f4978cfb432eb033feb29348`；逆向恢复的 162,023 B gzip 与原 R3 全字相同，SHA256 `90bfccc4a25c7facf56fa960f6cd613ee994602a7ed7cc97b3e9ec8ea80b1aff`。两工件属于同一隔离 owner 与原实现，发布代际分别为 1 和 2。原请求、错误分类、消费器及完整原模型原字均保留，没有覆盖结果或重试。

## 实际成本与结论边界

唯一测试 child 的 wait4 CPU 为 4.324517 秒，wall 为 7.1248216801323 秒，maxrss 为 88,584 KiB。包含父进程和完整回收的 cgroup CPU 为 5.545821 秒，driver wall 为 8.62319007795304 秒，cgroup 峰值内存 267,304,960 B。父进程没有超时，完整快照回收成功，功能结果保持 false。

新增构建、Actor、DP、训练、价值原生调用均为 0。本次新增的是两次真实 Q147 typed patch，不能写成五次完成。MCP transport、真实 crash recovery、生产部署及活动策略指针修改均未执行。原 46,686 约束的 23+4 个失败不因本次恢复而消失。

## 后续修复范围

修复将在独立新源码版本中完成：lower 禁止负分子，upper 禁止正分子；三种分子计数均须为 u64，checked sum 等于 states；数学拒绝行数为 0 且 first_refused_row 为 u64::MAX。新功能用例覆盖两方向、零分子、反向符号、计数缺失/溢出/错误类型。因为消费器属于 12 源 implementation 摘要，修复后必须使用新的实现与新的隔离 owner，不能把原工件隐式升级到新 owner。本次失败和成本继续保留；新构建与新五次补丁请求须分别冻结并经根审后才可执行。
