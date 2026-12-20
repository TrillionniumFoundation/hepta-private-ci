# 联合分布工程验证与跨进程测试输出修复

固定源码 `c22c7301579ee360afff8e56850d63ab02e43f5a` 在 desktop 原任务 `1a291188f5f-774e-a7d9` 上实际完成整个 `codex-hepta-bellman-operator` crate 的 `just test --locked -p codex-hepta-bellman-operator`。Rust/Cargo 为已安装的 1.96.0，实际资源为 2 GiB、1 CPU，测试线程为 1。

原 JUnit 的 50 项测试中 49 项通过、1 项失败、0 项跳过；本次新增的 7 项联合分布测试全部通过。原始测试命令 exit 100，不能因此宣布整个 crate 验证完成。原 JUnit 为 13,685 字节，SHA256 `8c1a33132390abc70d4870c804f6ca65fa9019df449dee94ea180791d3c52313`，保留仓库自动 retry 的两次失败。

失败项为既有 `loaded::tests::distinct_process_load_changes_prediction_and_rolls_back_without_retraining`。其子进程成功退出，父进程随后找不到行首的 `tabular-observation:`。测试用 `--nocapture` 启动同一个测试 binary，却假定自己打印的标记天然位于行首。Rust 官方 [libtest pretty formatter 源码](https://doc.rust-lang.org/src/test/formatters/pretty.rs.html) 显示，串行模式先输出没有末尾换行的测试进度前缀。原日志与该源代码路径一致；没有把本次未保留的子 stdout 内容伪写成观测。

本增量让子标记主动以换行起始，并让未来缺失标记的失败保留完整子 stdout 诊断。原有 payload 绑定、子进程实际 prediction 等于预期值、三个独立 PID、前一工件回滚和无重新训练的断言全部保留。没有忽略该测试、放宽期望值、改变生产模型或改变测试线程配置。

原合同后续 `just fix` 和 `just fmt` 均 exit 0。fix 没有改变源码；fmt 只改变 dataset_bound.rs、dataset_bound_tests.rs、joint_world_model_tests.rs 的导入排序与排版。这三份后像已全文审阅并采用。原测试覆盖 c22 前像，不能倒推覆盖格式化后像或本次新的输出修复；后续验证必须绑定新的源码提交，并依仓库顺序测试、fix、fmt，完成后不做无意义重复测试。

运营采集器原本在独立 CARGO_TARGET_DIR 下寻找 JUnit，但此仓库配置实际写入 workspace store 路径。原 GATES_RESULT 中因此为空的 junit 数组及 false required 标记保留。随后通过原任务目录只读回收完整 JUnit，独立解析获得上面的真实 50 项结果。下一版采集器须按原配置修正路径，并明确要求原跨进程项与 7 项新增项共 8 个必需测试出现且成功。

此文件记录实际失败和针对性修复。新源码尚未完成后继工程验证，main 合并、生产采用及整体研究闭合仍不由此文件宣告。
