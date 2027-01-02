# R66 原失败验收与 migration48 最小后继

## 原件与实际执行范围

native78 的原 run `53306869636` / job `165085002050` / attempt1 已失败。原 artifact `18470455336` 为31,660,167 B，SHA256 `0a04c4e99a698e9a0f7eee2724f99a78811fc0a816a439d7d438229d3e6fa817`；830个完整成员已逐项读取并核CRC/SHA，827个声明成员及已发布/实际执行的51个控制文件一致。

原程序实际进入并返回汇编与 verifier 各一次，随后 `scalar_entrypoints == frozenset()` 检查抛出 `only explicit borrowed export`。机器码build、emit、compile、链接、VM、native loader和78次应用调用均未进入；不能将其记为数值失败或部分78次通过。原compile阶段约2.733秒。外层随后记录terminal拒绝，原失败服务的pidfd退出、所持原cgroup移除/空及systemd清理均有原件；collector的qualification字段仍为false。下一修复须先符合固定编译器的真实导出和链接API，不得删除guard换取通过。

migration48 的原 run `53306869735` / job `165085002842` / attempt1 也失败。artifact `18471100916` 为18,261,577 B，SHA256 `b36f3f10fcec2391dcb787b4bb5274a875de1f7720782d82bd0fd7ad73bd6d8a`；76成员全部CRC/SHA读取。七条原命令的退出码依次为0、0、0、0、0、0、101；原fmt、metadata成功，scoped_fix失败。

原Clippy lib轮移除了测试专用的 `pub(crate) use view::GaussianPredecessorObservationV2;`，随后lib test的原导入出现E0432。实际fmt改变27条路径，随后partial fix改变5条，完整48源正文、26份父像、两阶段全58,654行来源清单与实际差分已保留；11份不可变上下文逐字不变。52项测试尚未运行，HIA调用0；原进程组与外层cgroup均已闭合。这里的源码清单核验不冒充重新读取整个1.5 GB生产工作树。

## migration48 R1 的具体修复

后继直接使用原已保存的partial fix末态。仅给 `cell_journal_gaussian_origin.rs` 恢复带 `#[cfg(test)]` 的重导出，共两行；其他47份实际末态完整不变。普通库构建不包含这个测试专用导入，测试构建保留原路径。没有新增lint允许项，没有更换类型或修改迁移/谱系/owner算法。

四份原Python控制、13条命令、52个精确测试、工具及所有资源上限逐字或逐字段保持；新的workflow使用R1路径、独立qualification_key与一次标记。固定生产母本仍是dcf，完整原26父像、22新增及11不可变上下文保持。新的覆盖量按实际完整源重算为58,654文件、1,525,256,553 B。

后继仍是featureless的结构资格。它保留原File/witness和冷恢复测试，但Unissued target不能获得活跃可写路由。原失败不重跑或改写；新的结果须从原命令、实际fmt/fix末态、完整ELF、测试日志/JUnit和终态独立验收。

## 只读验收的含义

`read_original_failures_r0.py` 的一次实际执行退出0，耗时约3.155秒。它只读取保存的两份ZIP、原完整源码/清单/日志，不导入候选，不调用编译器或测试；大量检查包括JSON键与来源身份，不能折算成科学测试或业务能力。两份输出分别明确为 `original-failure-verified`，没有把失败门改为通过。

R67 的120个发布路径已全部远端完整字节核对，其中115个UTF-8、5个binary。ACT准备R1 run `53310246420` 与selection20 R1 run `53310246382` 有各自首运行身份，原件验收仍独立于本次迁移后继。Cell自主跨任务采用、完整费用下持续提升和多代RSI没有因此被宣称闭合。
