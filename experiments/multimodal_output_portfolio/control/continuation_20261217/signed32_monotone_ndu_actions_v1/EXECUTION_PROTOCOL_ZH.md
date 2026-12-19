# Signed32/monotone NDU 固定源码工程门

## 本轮目标与冻结身份

测试源码为 `c55ae4afb97681fba69ea9114c91cb8082e2d5ed`，树 `f5fa1649c8139aa319f406461c0ec22b493445f1`，直接父提交及 formatter base 为 `6c7b8adfd8470c8162ac7da665708b3c2ba331b0`。新模块将 32 维物理概率质量承诺接到原单调 NDU 单步算子；核心、测试与 lib 的三份产品后像由 RUN_ACTIONS.json 固定。

完整执行 `just test --locked -p codex-hepta-ndu`，保留原 47 个必需叶并新增 8 个，共 55 个唯一必需叶。正常源码包含旧 186 项及新 8 项；实际数量和通过情况只能来自本次原 JUnit。测试前后检查实际固定源码不变。

测试通过后按仓库原规则依次执行 `just fix -p codex-hepta-ndu` 和 `just fmt --base 6c7b8adfd8470c8162ac7da665708b3c2ba331b0`。记录完整格式后像，fix/fmt 之后不重跑测试；测试身份与后处理身份保持区分。

## 修改和保护范围

相对直接父提交的完整 diff 为 12 个路径，其中仅三份 Rust 文件：
- codex-rs/hepta-ndu/src/signed32_monotone_step_shadow.rs
- codex-rs/hepta-ndu/src/signed32_monotone_step_shadow_tests.rs
- codex-rs/hepta-ndu/src/lib.rs

只允许 fix/fmt 写入这三份 Rust 源，不允许未跟踪产品文件、其它 crate、原算子或原条件编译/authority 保护行改变。原来的保护行比较逻辑保持。78 个源码/配置针已与固定提交正常读取的 11 个目录逐项对照；原门到本源码的旧针变化只有 lib 与两份已接受的 monotone 格式后像，另加本轮两份新源。

## 执行环境和证据

使用普通 GitHub Actions ubuntu-24.04，CPython 3.12.16、Rust 1.96.0、just 1.51.0、cargo-nextest 0.9.143。源码和工程事件分别 checkout；两者均使用原 action 固定提交，凭据不持久化。工程 helper、workflow 与 RUN 在正常事件中重新核对身份。

原 helper 的命令执行、退出处理、JUnit、五轮完整快照、原件日志和 artifact 保存逻辑保持。唯一调整是固定身份、路径、源针/测试数及直接父 diff 路径数。构建任务、测试线程均为一；没有声称实际内存或聚合 CPU 硬限制。

命令总 deadline 为 2040 秒，test/fix/fmt 分别最多 1200/600/120 秒，短命令 30 秒，最终原件保存最多 90 秒；workflow 外层 45 分钟。数值沿用原门，不为凑运行时长延长。科学模型、encoder、训练搜索和 H 调度均不在此门内。

完整原件包含原源码、工程源、执行 stdout/stderr、JUnit、各阶段 patch/源码、原回执及 manifest。普通 artifact 与正常日志两路保留关键原件。失败、超时、未完成阶段和任何非零退出均原样保留，后续结果不覆盖本轮事实。

## 解释范围

本轮只回答新 Signed32 局部模块是否在当前仓库原工程门下通过。它不产生真实终端质量、共享权重全局 Bellman 最优、模型误差、部署权限或 F32 音频实验结果。四个原误差字段的未知状态和 DENY_ALL 保留。
