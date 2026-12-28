# B2 首次正式控制器：实际失败原件

原 h job `1a2a65d7544-d253-183b0` 实际 exit 1、非取消、非超时；request digest `9c072989fc410629fcb46a197a64550d37dcde08e289fded881b17826f9b212d`，源码83文件manifest `439f768a…`。原固定recipe/输入、curator GO、study GO已在47ae2340776e799401f078f484458dffbfc8b1c5中于派发前发布。没有覆盖失败、续用旧输出目录或更换统计分母。

## 实际原因与未进入的后续门

初始化 `study_setup.prepare → profile_artifacts.create` 仍要求旧A2 V9源manifest `460ca447…`，与已经完成容量资格的B2 `636b7b3f…`不符，原样抛出ValueError。尚未进入第一个科学unit，56个固定units缺失，cost-record和chain-event各为空，不能记正式PASS或学习收益。

全调用链静态审阅又定位 `raw_projection.qualified_a2` 把旧父版本30个phase/133 Reader字段当成当前容量报告字段；该门在本次实际执行中没有到达。修复须同时绑定当前6 CLI/17 Reader容量资格、旧30/133父谱系、原H/W/R/T/O外部门，并沿四个直接消费方及两层wrapper显式传入同一session.config。单独改profile pin不足以闭合这条链。science_gate、storage_contract、capacity_admission及实际Rust/ELF不变，人工容量profile仍不能冒充HAR profile。

## 已发生费用和数据范围

原始gross ledger的前期共享设置为36,181,014 ns，后续共享准备/失败留存为1,447,151,391 ns，合计 **1,483,332,405 ns**。终态报告记录测量及末端投影的4,647,705 ns，总已观测活动区间 **1,487,980,110 ns**；MEASUREMENT_OVERHEAD中较早的2,627,387 ns是其中一段，不能再加到总数。cgroup树峰值上界410,378,240 B，原始物理写入字节未知。最终terminal写出、退出尾部及历史累计成本继续单列未知，不填零。

目录物化和独立curator准备发生在profile门之前，已有实际共享费用。curator按原独立授权读取包括E在内的标签用于导出固定ID/hash；**learner的E入口没有释放**。因此不能把0 unit/0新Reader/0新native写成整个任务没有读过E标签，亦不能把空cost-record清单写成总费用为零。

本目录逐字保留原失败、科学INCOMPLETE、gross、measurement、controller terminal及h权威请求/终态。后续六模块兼容修复须有新冻结源、新study身份和新目录，继承原72小时lease、固定56/112与1200秒/512MiB每unit预算，历史不重置。
