# Guard48 R2 增量独审

**结论：源码、字节运输与后续元数据入口通过；实际资格许可仍为 false。** 本审绑定 SOURCE_FREEZE 6995 B / 6d38c1d05b23bb529807554edba7c8c9d8cf8e236990e5e5b0fcf85098b8e7a5。完整52叶的本地字节与不可变Git blob身份一致，38个冻结条目合计634414 B；实际运输为39件641409 B，另附source manifest形成40件源码树。

## 修复的具体问题

R1 的观察器把 native cases 当作原 planned cases，然而原329f服务会为每例 native case 加上 baseline VM 的完整 expected。R2没有改SDK，也没有忽略 expected：两VM仍接受原 planned，native只接受已保存的完整 baseline prepared 列表。两个VM返回对象在任何投影前独占写入并fsync，candidate继续逐例比较value、trap_code与ledger.resources，两个native完整返回对象也保存，并最终与原measurements逐字join。

官方 _value_observation 只抽取返回值/status及存在的buffers，不包含trap/resources；R2另核这两项，保持原服务语义。固定96次projection只是对保存观察对象的host调用，不能计作额外VM/native。完整readout比较函数与R1原字相同。

## 算术与计数边界

原48例=28row+20parent-budget，另8host拒绝；2compile、96VM、96native、warmup0/repetition1不变。26算术+6格式哨兵拥有完整独立预期，16unsupported维持status2、输入/输出长度、差分buffer hash与丢弃语义。后者的VM-derived expected不是独立scratch算术oracle。原128完整预期hash、192输入hash、192 buffer parity及64discard成功门不变。返回3不伪造为合法域内必触达例。

作者、fixture、reference、open guard、old Core及已审数学域原字不变。未来v2一次author生成必须得到与R1相同的331253 B/2991c75c…ae26d Core；目前没有执行它，不能把该预期称为本轮已生成。

## 生命周期与运输

supervisor与materializer相对R1仅有namespace替换。spawn仍屏蔽ALRM/XCPU/TERM直到PID登记，子进程恢复mask；WNOWAIT保留leader，唯一killpg后reap；日志终值、所有原件、manifest/terminal自身均受成功期限和体积上限。worker部分初始化持有Boundary引用并finally close；失败保留下界计数、未返回frame与可能未确认工作，缺记录不作零调用证明。

紧凑wrapper绑定174473 B单zlib帧与862686 B原JSON，输出上限862687 B；逐字嵌入冻结materializer。所有39件内容/路径/总量/AST门在mkdir前，随后create-only、fsync和readback。原1MiB transport/source cap、25秒外限、CPU15/16及AS256MiB不变。审查只解压/散列/比较字节，没有调用stager或目标函数。

资格仍240秒成功/244清理/245provider、1CPU、1GiB物理、worker AS4GiB；额外保存工作在原预算内，不保证时限充裕，也不自动续延。正常SDK仅新私有store，实际selector必须本来为空，audit直接继承，无相对路径放宽。没有lease、adopt、稳定参数写入或checkpoint rollback；这里只验证算术组件的有限机器输出。

## 实际准入

Root还需真实source materialization、Node/generation外部终态和派生Core审查、fresh metadata、实际cgroup/runtime/selector绑定与新qualification admission。四份保存对象是Python返回对象的JSON序列化，不是原子进程stdout或实际native buffer原字。最终成功必须同时有计数、source后验、store close、owner final inventory及外部exit0；文件中的completed字样不能覆盖外部失败。

R1失败保留，历史未保存VM字节不重造。我们本轮仅源码阅读与字节/JSON/zlib检查；author、reference、fixture、SDK、VM、native、H进程、模型及ref mutation均为0。完整逐项检查与来源在 INDEPENDENT_SOURCE_REVIEW.json，字节清单在 STATIC_BYTE_VALIDATION.json。
