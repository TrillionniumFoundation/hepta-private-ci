# Gaussian migration48 R1：原实际 rustfix 末态的最小修复

原 R0 run53306869735 的 scoped_fix 退出101：lib检查移除了仅被测试使用的 GaussianPredecessorObservationV2 重导出，随后 lib test 编译 E0432。原52项测试均未执行。原76成员ZIP、七条命令、完整fmt与partial-fix源码及失败终态保留。

R1使用原实际 partial scoped_fix 的全部48份完整源码，只在 cell_journal_gaussian_origin.rs 加回带 #[cfg(test)] 的两行重导出。其他47份逐字不变，26份固定dcf父像及11份不可变上下文保持。库构建时不产生unused reexport；test构建保留原测试所需路径。没有加 lint allow，没有删测试或改变运行时迁移逻辑。

prepare/source_guard/qualify/launch四份Python控制逐字保持；13原命令、27新加25保留的52精确测试、工具、资源、ELF完整保管、逐阶段全源守卫、原进程和cgroup终态全部保持。workflow只更新R1路径/标记/qualification_key及显示名；原运行不重试。源格式schema仍沿用r0数据格式，revision在独立key与来源记录中区分。

这是独立后继输入冻结。新的Rust、测试、HIA、worker或业务采用尚未运行。原Unissued目标不能成为活跃可写路由。后续只有取得原完整执行结果并复核实际fmt/fix末态后，才讨论生产合入。
