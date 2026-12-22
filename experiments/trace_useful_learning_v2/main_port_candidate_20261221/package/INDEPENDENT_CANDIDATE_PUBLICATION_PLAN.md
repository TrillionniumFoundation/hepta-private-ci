# 独立源码候选证据发布计划（root 指定，未由本 agent 执行）

## 唯一发布范围

本包交付到现有研究分支的 `experiments/trace_useful_learning_v2/main_port_candidate_20261221/package/`，作为完整 source overlay、唯一 patch、身份/接线审阅和取消事实。该目录以外的当前研究生产 `codex` 子树应保持 `586a6dcace5e36fe877adb8c8a649fb1c49b9364` 原身份；不另开未经门槛的生产分支、更不合入默认 main。root 是唯一 publisher。

本包固定 main base commit `87cd498314ee649c5f29b88f6414aecad939e541`；候选 codex `39f0429c4a4d630cc5ae7ed99b8725ee638d4987`；完整 main 元数据推导的候选 root `a9011dbff2edebe2866be063923230df76f92f05`。这些是候选身份，不是当前研究生产树身份。没有在本阶段写 Git objects/index/refs、提交、创建 PR 或触发 CI。

## 可复核的包内材料

- 121 个新增和 17 个修改，共 138 份完整 after，17 份原 main before，完整补丁。
- 固定 main 和候选的完整叶路径/mode/blob 清单；实际执行13,291路径的完整SHA/尺寸清单。
- 两个新适配 hunk，136/138原字复用映射，静态module/cfg/use/owner roster闭包与底层独立审阅。
- 原正常 just 命令和控制；完整取消、退役marker、原gate.log、源码未变证明。
- 本包自含的只读元数据/overlay身份检查器，不需要原机器的绝对路径。
- C73→本候选的 exact codex 差分另立 companion 包；原53路径差分包含gix0.90→main0.83等依赖恢复，不能当纯Ridge升级应用。

README 的可移植复核入口是已发布固定 base commit + 包内完整overlay/patch；本机81MB源码归档只提供额外已核快照身份。该步骤是源码复核，不构建Cargo目标，也不提供复活被退役门槛的许可。

## root 发布前的明确验收

核包内每个文件身份、全部138 after与17 before、完整Git树元数据及实际生成时态；包内早期FREEZE/静审中的zero-Cargo字段保持原生成状态，外层报告明确其后唯一事件已被取消。核证据目录安装不改研究生产codex子树。发布说明应写0/124未进入而不是904条依赖编译通过，不与旧65PASS+1TERM+58未跑事件拼接。

唯一新正常门槛已取消，精确target已退役；不重建、不改目录恢复、不用另一Cargo构建绕过。当前不存在能据以宣称已修复的rustc错误：原日志只见依赖警告与signal15。完整owner资格、真实wire互操作、Bazel图更新和post-gate fix/fmt均未闭合。源码审阅和原件发布可以继续，执行边界交root依真实授权另行判断。
