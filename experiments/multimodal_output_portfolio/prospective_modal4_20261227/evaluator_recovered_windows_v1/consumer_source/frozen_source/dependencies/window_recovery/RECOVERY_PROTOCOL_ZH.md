# 七窗口 native 只读身份修复 v1

这是独立的运行时恢复版本。原 source manifest、plan、selection、HEAD、七份失败窗口及其 once-key 全部保留。原执行没有在 codec admission 之后产生媒体窗口。

73 个已锁 native 文件的完整字节与 SHA 均未变化；唯一触发条件是 `/usr/lib/x86_64-linux-gnu/libc.so.6` 现有 `st_nlink=2`，而原只读检查要求 1。系统库不作修改。

本版本只对该精确路径、2,125,328 B、SHA `18840a43bdeaf17ca5ff5d8f05c1faf72eba59697d0f272594fd35aa6d3a8e8a` 接受稳定的 1 或 2 链接。每个路径组件使用 `O_NOFOLLOW`，完整读取并验证 SHA，核文件描述符与目录项的 inode、mode、nlink、size、mtime、ctime 前后一致。普通输入、输出、归档、模型、私有目标读取仍使用原单链接约束。

`range_cohort_runtime.checked` 与 `codec_probe.identity` 两处 native 读取采用该专用函数。全量环境前后校验的零媒体 preflight 已通过；新组件的完整 source manifest 和实际 normal/receipt 在 `metadata/RECOVERY_LINEAGE.json` 中绑定。

恢复 producer 不允许 select 或 HEAD。它继承原七视频、原两个 participant clusters、原 earliest legal one-second window、原强 ETag/Range、原 checkpoint/mode freeze、原 encoder lock 与原 preparation plan。保留原提取、采样、掩码、packing、八次 codec decode 和 collect 数学代码字节。恢复期间不改变任何候选、评分、训练或样本选择。

跨版本 `admit_phase` 仅对完整指定的原 select/HEAD proof 使用原 source root/SHA，其余阶段使用本版本 source root/SHA。每次恢复执行先完整核原 source、七份实际失败 normal/archives、成功零媒体 preflight，以及模型与预选计划映射。

每个新窗口使用独立 recovery once-key 与新输出根。原失败 key 不重放。collect 只接受七个完整成功窗口，不能按幸存窗口挑选。随后 CPU28 和 N7 必须承认显式 recovery lineage；不能把新 producer manifest 冒充旧 producer manifest。

本次科学执行前的源发布形式是 HeptaRuntime 中不可变、完整 SHA 固定并全字回读的 source package。请求中的 `--published-commit` 使用 `sha256:<manifest>`，明确不声称执行前已有 GitHub commit。最终 GitHub 提交由根任务在保存实际结果后执行。

结果仅覆盖固定七视频和两个 participant clusters。任何完成声明必须另外满足 28 次实际 encoder forward、四臂生成、独立全部输出回读、随后目标释放与评分；本恢复协议本身不宣称这些已成功。
