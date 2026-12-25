# V4 构建的实际失败与测试路径修复

唯一 desktop 作业 `1a29777ea4e-d253-2bda` 已终止：外层退出 1，Cargo 退出 101。构建请求只执行一次 `cargo test --lib --no-run`，没有运行测试二进制、HIA 补丁、模型或价值递推。

编译器在新增测试入口报告 E0433。测试源把消费者的文件名误作 `mcp` 模块名，实际声明是 `f64_gzip` 的私有子模块 `rawmass_value`。新增测试也是 `f64_gzip` 的子模块，因此正确调用是 `super::rawmass_value::qualify_directional_residual_counts()?`。这是新增测试路径错误，不能归因于模型、数据或原生算术。

失败前 723 个新源码文件已完整复制，18,502,355 B；前后完整源校验、原源 723 件、59 个保留原件、360 个 crate 归档及 8 个主机输入均通过。原方向性生产修复 `d5087e…` 保留，新构建尚未产出经确认的测试 ELF。

原始输出已按文件完整收回：Cargo stdout 380,201 B（398 条 JSON，最终 build-finished=false），stderr 826 B（唯一 E0433），外层 stdout 484 B、stderr 0 B。全部字节 SHA 与原 BUILD_RESULT 及版本绑定的读取一致。

实际 Cargo wait4 CPU 70.577693 秒，wall 78.03214575210586 秒，maxrss 3,288,488 KiB。完整 cgroup CPU 77.919016 秒，内存峰值 3,993,346,048 B，driver wall 86.15148202888668 秒。没有超时或 OOM，也没有遗留新 cgroup 进程。成本归属本次失败，不能并入后继成功或丢弃。

新源版本 V4 仅改测试调用的一行；22 个固定元数据例、5 次计划补丁、生产消费者和 12 源 implementation 摘要均保持。未来构建与测试须独立冻结、准入；本报告没有执行新构建。此前 V2 功能测试已实际运行 1 forward + 1 inverse，完整 R3 恢复，但原因是 UNKNOWN 证据；该两次调用仍计入累计成本。新方向修复的 22 项与 5 次补丁尚未执行。
