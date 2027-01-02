# Gaussian prior：19 源组合的原次资格与生产合入

## 接受结论

原 GitHub run `53294976242`、attempt 1、job `165047610310` 已成功；触发提交 `d3f17b4a03eb79c8ffc941de5a966a2646ec14ac`，固定生产父为 `f9357e12607725ac29e957b7dc683a20b9009025`。本版将接受的 19 份实际最终源码纳入 `codex-rs/hepta-neuron/src/`。

原次通过 13 条命令和 25 个精确测试，包含 4 个完整 source-pair、4 个 prior typed codec、2 个原 journal prior source、7 个 Gaussian fence，以及 8 个既有 parent-fence 回归。完整清单为 584 个条目：25 通过、558 被表达式过滤、1 个 ignored。17 个实际 GitHub 步骤全部成功。未运行 HIA VM、HIA 编译、native 算子或 worker，也未安装迁移状态。

## 完整原件和独立读回

原 artifact `18465621615` 为 28,093,654 B，SHA256 `bfe9b1bdf32730a0cd30efb9a466b1f88b93946f9513a0ce7234f2b642e8284e`。125 个成员已完整 CRC 与字节读取。内层测试产品归档为 5,758,362 B，SHA256 `8de7a2a57995aff96f6e1aba0cae3f5794e634a43f18935766e8c3a289756b6f`；其中完整测试 ELF 为 23,161,400 B，SHA256 `d06a3933924863d8b071e9217bc37b8a86aab63820b1b5902548deca3437f203`。普通 library 的 rlib/rmeta 保存了原身份，未据此声称其完整二进制也在该归档中。

独立保存件 reader R2 实际退出 0，读取耗时 6.506 秒，含外部启动与收件共 6.753 秒。它没有导入或执行归档里的代码，也没有重跑原测试。检查覆盖原 run/job/artifact、全部命令与 stdout/stderr、原 leader/reap/组关闭回执、九份分阶段源码守卫、全源码清单、25 个 JUnit 身份、原 PASS 日志及同一实际测试 ELF。

原 source inventory 为 58,207 件；应用 19 件 overlay 后为 58,219 件。七份完整原父像逐字相同，12 个新增路径原来不存在，58,200 个非 overlay 文件的身份和模式保持。原 outer 为 exit0、原组关闭，墙钟 257.916 秒；systemd MemoryPeak/CPUUsageNSec 为 `[not set]`，资源峰值保留未知。

读者作者错误有两次，均完整保留：R0 把命令里的 `@EVIDENCE@` 占位符与实际展开路径直接比较；R1 把 `METADATA` 的初次格式化源码守卫误当作最终守卫。R2 精确验证原路径展开和原 13 命令顺序，把每份守卫绑定到其实际阶段。原始 25 个测试始终只有同一次执行，失败读者没有被改写成成功。

## 实际源码变化的复核

最终原 capsule 为 314,701 B，SHA256 `1ac18396ab5a25eba393343d43e6882136f3be6c0541575817af316b1c616244`，Git blob `c445155f3072d3c1d1b0697b7f2d69bd5b0428cd`。它与资格输入 capsule 的区别已逐阶段完整保留。

初次 fmt 调整七个文件的排版及模块/导出排序；保留各自 cfg 所属项。scoped fix 只把 `cell_gaussian_source_fence.rs` 中 `.any(|digest| digest.is_zero())` 简化为 `.any(codex_hepta_types::Digest32::is_zero)`，调用对象、谓词和短路行为一致。最后一次 fmt 的差分为空。生产合入使用这批实际末态，不使用格式化前草稿替代。

这些接面让原 owner 能导出完整当前/前驱状态，保管 prior 请求与 reply 的结构身份，并在独立 witness 确认后冻结原 source。公开 DTO、结构合法 reply 和 source fence 均不授予模型采用资格。

## 后续义务

先验数值的 78 次 native 面板、真正改变参数的 typed native 测试、独立选择、真实时钟域、单目标 genesis、可继续写入的 owner 与原路由交接仍须各自验证。新的谱系 A/B/C 候选和 ACT 准备流程不继承本次 19 源的执行资格。该固定结构合入不构成自主 RSI 或跨任务净收益证明。
