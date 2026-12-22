# C7B 资源恢复协议 v1

本文件仅调整正常工程门槛的资源安排，不改变已冻结候选源码、测试语义或成功标准。原事件 `1a29d06f48d-d253-91ee` 的 exit 1 发生在启动 just/Cargo 之前，唯一拒绝原因是“存在任何 Rust 进程”的全局互斥判断。该事件的 START 与权威 stderr 原字保留，不记作 Rust 编译或测试失败。

## 已读取的实际约束

仓库 AGENTS.md（SHA256 c3f80e8386eb170b00af1e21de40d770c4941e464915687e728e2d14a7e79480）要求正常 just test、耐心等待 Rust 锁、不得杀 Rust PID；没有全机排他要求。C7B 原协议的来源预算也没有禁止其他独立工作并行。root 已授权根据实际 CPU/内存选择低干扰的新事件，不得中止外部 CI、恢复被清理的 target 或修改生产代码绕过检查。

只读资源事件 `1a29d0908e6-d253-921e` 已实际 exit 0。原件 `OBSERVATION.json` 的 SHA256 为 f8e37a3d35685263f032eba814ba4a79f863d6a660405197dc2d08b76bdf5026。机器为 Apple M5、10 physical/logical cores、32 GiB RAM；取样时 ps 的全进程 CPU 百分比之和 283.4%，memory_pressure -Q 返回系统级 free percentage 63%，磁盘可用 305,763,540 KiB。loadavg 为 9.73/13.78/18.75，不能据瞬时 CPU 断言前台无负担。vm_stat 压缩及 swap 是累计/瞬时系统观测，保留原值；RSS 加总会重复计共享页，不等于私有内存。

外部 CI 的独立 cargo-nextest、Cargo 与两个 rustc 存在，原进程完全不动。本片在新事件中使用独立 source/target、CARGO_BUILD_JOBS=1、nice 19、Nextest test-threads=1。jobs=1 是 Cargo 调度并行度，不声称操作系统单核硬隔离。此为最低优先级的一项工程验证，不与外部 CI 共用 target，也不修改网络、服务、权限或用户清理控制。

## 恢复事件的准入与证据

- 仍逐字验证 candidate-v1 全部 13,639 路径；tree dd31f65e5225448e9ae16717793f01d17f5c2360 / codex 42b005128face48debb33dfed01975191b859116，完整 manifest SHA256 04ae84f8d979d78de913f02ffb2012ed4f273980a96147eafd88db07a8d7f09f。
- 新事件再读 memory_pressure -Q，要求命令成功、报告 free percentage 至少 30%；磁盘余量仍至少 25 GiB；源目录与新 target 不存在退役 marker，target 在启动前不存在。
- 原 C6 target 退役 marker 仍读取和封存，不恢复它；只产生本片新 target。未对外部任务发送任何信号。
- 正常命令仍为 just test -p codex-hepta-agentd --test decision_replay_binding --locked --offline；仅把 test-threads 从 2 降为 1。
- 原预检失败与新事件分别记录。新事件完整保存 gate.log、workspace 相对路径实际 JUnit、source 前后身份、权威 job 状态和成本。无编译结果前不写 PASS；无 source 变化。
- 无实时前台延迟或持续内存监控资格，不声称此安排证明系统零干扰。

当前仅启动资源恢复工程事件；不合入 C7.2 数值 adapter，不拟合 g4、不发布或采用新一代。
