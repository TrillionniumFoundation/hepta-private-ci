# Owner terminal joint Actions 候选：独立窄范围静态审查

审查者：runtime_compute_v2。结论：本候选范围内未见剩余静态阻断；这不是运行通过证明，也不是修复后新 source 的放行记录。

## 固定审查对象

- helper：`2d11eefa5215e2b7e4efc89b5609fff872b82ca3`，309 行，21,777 B，SHA256 `2d473e170efedd23a3b1c9fab7df5da71deebb1c38dc6cd64d420b0dfec5d63e`。
- workflow：`2b5b273bc7d27990b302dd265a0c90114ad4dc78`，113 行，4,663 B，SHA256 `76f20997cee933223e85cb852ec1f25d9e9d5597910942181d2cdbd9f246df6a`。
- RUN：`f0f152ac6d879ef88a5d42da5101570cda6da71e`，45 行。
- 候选 source：`ec5d6f03ad067282dfc77973cb3f6315a1b553a0`；tree：`54da01ed9818149412252eaa222b7d2357f907f9`；base：`e8732f21ade84a250128a8cf9a8cb3cf168d1da7`。
- 对照原 RUN：`189b93361620644062c4af1a4ece5114c5fcd051`。旧 E873 RUN 未被本候选替换。

## 原件阅读及映射核对

已全文静读 helper、workflow 和最终 RUN；本次另从 Git 完整取得旧 RUN，并对照全部 source tuple。
27 针精确等于旧 24 针中仅替换 lib.rs，加 owner_terminal.rs、owner_terminal_joint.rs、owner_terminal_joint_tests.rs 三件；其余 23 针逐字段完全一致，无删除。
本次独立完整取得上述四件变动 Git blob，逐件 UTF-8 bytes / SHA256 全等于最终 RUN；此项核身份，不冒充 Rust 数学或行为复审。
两个 engineering_sources 的实际原文 bytes / SHA256 与最终 RUN 两针完全一致。
Cargo.lock 沿用原 Git blob + bytes 针，RUN 没有预声明它的 SHA256；不得宣称 27 件均已有预声明 SHA256。helper 执行时还会记录实际文件身份。
本次未独立执行 source→base 的 Git compare；13 祖先距离和仅四 Rust 的 API 观察来自交付者。真实运行仍必须通过 helper 的祖先和全树 NUL diff 门。

## 生命周期、资源和证据

真实顺序是 `just test --locked -p codex-hepta-bellman-operator` → `just fix -p codex-hepta-bellman-operator` → `just fmt --base e8732f21ade84a250128a8cf9a8cb3cf168d1da7`。
独立 checkout 使用完整 codex-rs、scripts、根 .cargo 与实际 workspace；没有以缩小或伪造 workspace 取代源工程。
固定 Rust 1.96.0、Python 3.12.16、just 1.51.0、nextest 0.9.143，并正常安装同工具链 clippy。显式固定 RUSTC，拒绝既有不受控编译覆盖。
单构建及测试线程是命令配置；没有物理内存上限或 CPU 配额保证。command deadline 2040 s、test 1200 s、fix 600 s、fmt 120 s、cleanup 2 s、final capture 90 s 均按源记录；外围 step 36 分钟、job 45 分钟另行约束。
deadline 限制命令入口和子进程，不能把 Python 哈希、快照、上传宣称为严格 2040 s 全程预算。GitHub 硬取消可能来不及发布完整终态或 artifact。
原 stdout/stderr、returncode、超时及信号清理错误留存；cleanup 的 finally 在未确认组不存在时标记 unsafe_group，阻止继续发 Git 观察命令。
固定 source identity、运行前后原文快照、修复后变动文件与 full-index binary patch 均保留。只允许 crate/src 下声明范围内 Rust 修复，不能用任意新增文件掩盖改动。
JUnit 必须实际存在，四个指定 owner 测试唯一且非跳过、无失败或 error；原 nextest retries=1 没有删除，因此最终通过不等于每项首次尝试通过。

## 接受边界

原 source 测试后还会 fix / fmt。候选明确 postprocessed_content_tested=false：后处理后的补丁没有被再次测试，须由 ROOT 审查后另行决定是否采用；production=false。
tests、fix 或 fmt 的实际非零退出都不能被报告成工程通过；失败阶段及后续维护动作应按原 returncode 分别报告。
审查时未调用 H，未触发 workflow，未运行 AST/import/tests/fmt、编译器或科学源，未改 Git tree/ref。
ROOT 经协作者转述的最新 E873 CI 存在旧 loaded harness 失败，正在单独修复。本审查不替代该失败修复，也不批准立即触发 ec5d6f 候选；最终 source/RUN 如变化，须重新精确绑定并核增量。
