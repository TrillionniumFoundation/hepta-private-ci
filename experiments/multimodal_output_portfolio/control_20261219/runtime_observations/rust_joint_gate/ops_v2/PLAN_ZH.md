# 修复后的 joint world model Rust 工程门 V2

状态：仅完成静态准备；等待 ROOT 审阅本运营三件并发布冻结 SHA。工程源码固定为 `55b334debb0b877d5b29302c35862cdff85e6476`，tree `36c24e3e9b34b5ee958a8e787fdfca8db058fa47`，父提交与 fmt base 均为 `f0931da990df5dc7e640b74960d999fe170605c6`。

## 相对 V1 的具体变动

源码差异已由固定 Git 对比核同，正好 4 个 Rust 文件和一份 TEST_HARNESS_FIX_ZH.md：3 个文件采用原 V1 rustfmt 的逐字后像，loaded_tests.rs 加入子进程观测行的显式换行及缺标记时的 stdout 诊断。测试仍检查实际预测、不同子进程 PID 与回滚。

V2 改用独立 `ndu-3179-joint-world-model-rust-55b334de-20261219-v2` 下的 source、target、evidence 以及各 phase 的新稳定 key。V1 原 test/fix/fmt 结果、原 JUnit、GATES_RESULT 和打包未知回执均保持原字节；这是对已修复源码的独立工程门。

JUnit 收件路径按固定仓库 `codex-rs/.config/nextest.toml` 中的 store 和 local profile 求得：workspace 根为 source/codex-rs，默认 store 为 target/nextest，实际原文件为 source/codex-rs/target/nextest/local/junit.xml。CARGO_TARGET_DIR 继续隔离编译输出。运行前拒绝预存的 JUnit；运行后原 XML 完整复制到 evidence/junit/local/junit.xml。此修复对应 V1 将编译 target 误用为 nextest store 的采集器缺陷。V1 原 required_seen=false 保留，另外的 JUNIT_RECONCILIATION.json 已依据只读回收原件记录 7 项新测试通过及 1 项整包失败。

必需项现在为 7 个联合分布新增 case 和已修复的 distinct_process_load_changes_prediction_and_rolls_back_without_retraining，共 8 项。整个 crate 仍运行一次完整测试；没有筛选掉失败项。

## 保持的执行约束

正常 Git depth=2、blob:none；实体化完整 codex-rs/docs/scripts/.cargo、root 元文件及本次研究说明，逐 Git blob 和 SHA256 核对。资源保持 2 GiB、1 CPU、nice 15。运营 staging 180 秒、source prepare 900 秒、三门整体 1800 秒、终态 collect 120 秒。继续复用已安装 Rust1.96 与正常 Cargo 下载缓存，target 使用新独立目录。

按原入口顺序执行：

1. `just test --locked -p codex-hepta-bellman-operator`
2. `just fix -p codex-hepta-bellman-operator`
3. `just fmt --base f0931da990df5dc7e640b74960d999fe170605c6`

保留仓库 local profile/retry 默认值；CARGO_BUILD_JOBS、NEXTEST_TEST_THREADS、RUST_TEST_THREADS 均为 1。控制器不补跑原 test，fix/fmt 后不追加测试。所有步骤返回码、全部原输出、原 JUnit、前后像以及实际 cgroup 读回继续保存。外层时限由正常 runtime supervisor 施加；不手动杀 Rust PID。

V1 仅 artifact collector 的原身份 `1a2911d3617-774e-a802` 曾 launch_unknown，正常未来 fence 已完成，历史执行和当前进程静止仍未被证明；V1 科学/工程门本身已有完整终态和原结果。V2 使用新 source/target/key，且不会改写或复用 V1 的打包输出名。后续 collector 如遇未知，只恢复其原身份，不循环换 key。

官方 JUnit 路径依据：<https://nexte.st/docs/machine-readable/junit/>；线程环境接口依据：<https://nexte.st/docs/configuration/env-vars/>。两者与原观测文件位置一致。
