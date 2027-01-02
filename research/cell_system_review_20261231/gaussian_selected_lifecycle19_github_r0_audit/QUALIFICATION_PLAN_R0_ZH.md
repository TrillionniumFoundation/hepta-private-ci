# Gaussian selected-input 生命周期首次资格计划 R0

## 状态与范围

本文件是尚未派发的资格计划。已冻结 R1 的 14 个自有源文件和 5 个 Selection20 上下文文件保持原样；本轮 Rust、Cargo、rustfmt、Clippy、测试、HIA、native、workflow dispatch、ref 更新均为 0。旧源包对旧基线的说明作为历史保留。新的执行绑定将使用 root 即将发布的 R70 精确提交，不能以分支名、消息或待定字符串进入运行。

首门目标是完整内容消费、原 CURRENT / trust / 活 dataset 边界及其工程生命周期。该门不授予 Gaussian 数学质量、同历史 prior migration、fresh-task 采用、worker dispatch 或模型写入权限。10 个生命周期测试中的 11 个夹具和两组 4096 行窗口仅为功能输入。

## 固定输入与 R70 前置

R1 完整 14 源：Git b5f7ad61b788142f5c38f01d9ae1f8fc65e3cdb0。
R1 完整 19 源：Git e61b5edca275ad953130ef73fac2b3f356c59b90。
R1 交付索引：Git 60b34f3c4df3d1a178931dfe7d4b45abd712ee22。
已安装 Selection20 实际五源：Git bd540027694440a98f48a8027c4f70a853ac69f9，
126067 B / SHA256 273011f09abeb3f36a2dcdea265cedfd23372e8e80235d0465a5cee1c379f1c4。

R70 预计只新增迁移相关 Neuron 源。它是 Agentd 的实际依赖，首次运行必须在该真实组合上进行。root 发出确切提交后，重新核对完整 Git 树以及：

- 14 个自有路径中，Agentd lib.rs、Agentd BUILD.bazel、Neuron BUILD.bazel 三个完整父像；
- 另外 11 个自有新增路径确实不存在；
- Selection20 五个已安装上下文逐字等于实际受测末态；
- 所有 19 个候选内容逐字等于冻结 R1；
- 原根规则、两个 Cargo 配置、Cargo.lock、MODULE.bazel.lock、相关 Cargo manifest、justfile、defs.bzl、V8 下载 helper 的固定身份。

运行时只安装 14 个自有文件。已安装的五个上下文只核验、不覆写；fmt / fix 也不得修改这五件。完整运行输入为 8 个已存在父像 + 11 个新增，最终保存全部 19 件；不能拿旧源包中的历史 before_files 冒充 R70 父像。

## 实际控制来源与不可变部分

从 Selection20 R1 的真实成功原件派生，保留原完整源码盘点、held-leader / WNOWAIT、原组观察 / 清理 / reap、原退出码、流上限、JUnit 与 nextest 交叉核验。原四个控制文件为：

- prepare_ci.py：e1d1a66db96c20092a1079ff36f7c59fff2bc8e6；
- launch_ci.py：714bef505f8d07e127c432c7e065e71c9d482f65；
- qualify_ci.py：b25f43bfae5205c615f007b7ca23772749c9eed6；
- source_guard.py：890cb79a2f2e385d791dad45c5a98de953d92f45。

原 Selection20 的 13 命令与 20 PASS 仅证明其自己的旧范围。Migration48 的源码分层设计可参考，但其旧控制失败不计为本门监督资格。新控制逐函数保留与改动将用完整 diff / AST 对照登记，不以“复用”代替实际绑定。

继续采用 Selection20 R1 的规则：先保存完整有界观察清单及越界变更的原字节，再拒绝越界。被拒绝的快照绝不替换 EXPECTED。fmt_initial / scoped_fix / fmt_final 每阶段都保存实际 19 源和完整差分，14 以外所有路径、五个上下文、两把锁和 mode 保持不变。

## 精确测试范围与包图

拟固定 37 个精确测试身份，均由既有冻结 JSON 原文读取：

- Agentd 17：R1 的 10 个真实生命周期测试 + R0 的 7 个结构回归；
- Intelligence Eval 20：Selection20 原成功协议中的 5 个 artifact join、3 个 selector、5 个 artifact provider、4 个时间单位、3 个 structural comparison 回归。

两个实际 binary_id 分别为 codex-hepta-agentd 与 codex-hepta-intelligence-eval。每个指定身份必须在本轮 listing 和 JUnit 各出现一次、非 ignored、无失败 / 错误 / retry。完整 listing 决定总数、filtered 与 ignored，不能继承旧计数，也不宣称整个库 zero-skip。成功日志、JUnit、listing、原退出码和终态必须一致。

两个 package 都使用 --no-default-features；不显式启用 HIA / native / trusted-inprocess-eval。完整 locked/offline metadata 保持 --filter-platform x86_64-unknown-linux-gnu，不能用 --no-deps 缩小解析。另增加一次只读 cargo tree 原命令（120 s）：

cargo tree --locked --offline -p codex-hepta-agentd -p codex-hepta-intelligence-eval --no-default-features --target x86_64-unknown-linux-gnu --edges normal,build,dev --prefix depth --format {p}|{f}

原 metadata 静态解析的 170 个本地 package / 249 个外部名字 / 2021 条可能边，是保守路径包络，不是本门实际启用图。真实 cargo tree、metadata 与 compiler-artifact 中的 package / target / features / profile 必须完整保存，并区分 normal lib 与 dev/test 构建；不能把根 package 的 no-default-features 解释成全部传递依赖默认特性均关闭。

## 14 个命令与标准工具

在原 13 命令流程中只增加 dependency_tree；两包的 fmt / fix / clippy / build / list / test 参数明确冻结：

1. rustc -vV；
2. cargo --version；
3. just --version；
4. cargo nextest --version；
5. 完整 locked/offline metadata；
6. 上述 dependency_tree；
7. just fmt；
8. just fix -p codex-hepta-agentd -p codex-hepta-intelligence-eval --locked --offline --no-default-features；
9. just fmt；
10. just fmt --check；
11. just clippy 对同两个 package，保留原 recipe 的 tests lint 范围；
12. cargo build 对同两个 lib，保留完整 JSON compiler-artifact；
13. cargo nextest list 对两个 lib 和 37 精确名字；
14. 原 just test 对两个 lib，同一 37 名单，--retries 0 --test-threads 2 --success-output immediate。

在 fix / fmt 之后才首次测试，不在测试后重写源。编译 / listing 不算测试通过。两个本轮实际测试 ELF 均在执行前完整流式保管、SHA / 元数据绑定，执行后逐件复核。

Agentd 的 dev 依赖链会到 Core / app-server / code-mode / V8。新工作流必须使用固定生产 scripts/hepta_ci_v8.py 的官方 checksum resolver；保留其完整依赖源，网络获取只在准备阶段。systemd 显式交接 RUSTY_V8_ARCHIVE 与 RUSTY_V8_SRC_BINDING_PATH，并保存两件实际绝对路径 / 完整摘要，执行前后核验。just 与 cargo-nextest 继续原已修正的真实工具 PATH / 绝对路径绑定。不能只复用小 Eval crate 工作流而漏掉 V8，也不引入旧 Current120 的 HIA 编译或 Codex binary 步骤。

## 资源和保管

采用已有 Agentd 范围的 Current120 CI 资源，而非按小 Eval crate 估算：

- ubuntu-24.04 / x86_64，2 CPU，CPUQuota 200%，MemoryMax 12 GiB，MemorySwapMax 0，TasksMax 4096；
- 内层 wall 7185 s，systemd 7200 s，外层等待 7240 s，GitHub job 240 min；
- 准备前磁盘至少 60 GiB，持续至少 8 GiB；target 上限 45 GiB，CARGO_HOME 6 GiB；
- 原单流 32 MiB，全部测试重试 0；
- 两个测试 ELF 每件最多 2 GiB，总原文最多 4 GiB；测试产品 ZIP 最多 512 MiB，全部 evidence 最多 1 GiB。相对原单 ELF 门，这是明确的新保管容量，不改变计算时间或 CPU / memory；
- 独立 source / target / CARGO_HOME / DOTSLASH_CACHE / TMP，冷依赖准备后固定 offline；不共享写旧门缓存、不复用旧测试 ELF；
- full source / tools / V8 / products / 原始 stdout-stderr / 每命令原闭合 / source delta / raw archive 全量留存。任何 unknown、timeout、越界或失败保留原件后停止，不自动更 key 重跑。

64 MiB 单源 / 3 GiB 全源 / 250000 entries 的现有源码上限保持。旧已核 71e645 基线为 59141 叶对象 / 1540035807 B，最大 22313323 B，只有一个 mode 120000 symlink，无 gitlink；完整树原文可重算到 d174bfe4。该事实仅是历史容量证据，R70 必须按精确新 tree 再核。symlink 核链接本身 bytes / Git hash，不 follow；不支持的 gitlink 必须显式拒绝或另立来源，不能静默略掉。

## Bazel 文件依赖

唯一新增模型 fixture 是原 1712 B model.bin，Git ee654f4d0ab071fda1925f762a987d242ba570b2。Agentd 的既有 _SELECTED_STARTUP_FIXTURE_SOURCES 明确增加 //codex-rs/hepta-neuron:fixtures/gaussian_pairwise_v1/model.bin，流入原普通 rust_test compile_data 与既有 qualification compile_data；Neuron exports_files 仅向 //codex-rs/hepta-agentd:__pkg__ 开放该文件。原两个 #[path] support 文件已在既有列表。

没有 Cargo.toml / Cargo.lock / MODULE.bazel.lock 修改，因此没有 bazel-lock-update 触发。本轮会跑 just fmt 中的 buildifier；实际 Bazel 构建未列入，不把 Cargo 通过称为 Bazel 已通过。

## 首次运行仍需解决的实际约束

- R70 精确提交 / tree / 完整容量 / 8 父像与 11 absent 的实际绑定；
- 首次编译确认 include support 的 cfg、借用和实际 API；
- 实际启用 package / feature 图与 V8 原件完整身份；
- 本轮完整命令、37 例、两 ELF 与原进程闭合；
- 成功后复核实际 fmt / fix 差异，再作新主线三方保留；
- trust 只保证回调前的点时内容，不能变成消费后的持续授权；回调 panic 的锁 poison 按设计保留，不重试成功；
- 所有 owner / clock issuer / Gaussian adoption / native quality 缺口仍独立开放。

完整控制、协议、工作流和新来源绑定将单独冻结供 root 全文审阅。本计划本身不构成派发或发布动作。
