# B06 归档提交超期后的独立只读核对

## 可以进入评审的最小补丁

**[已验证]** `recovery.patch` 仅修改 `trillionnium/crates/trnm-data-availability/src/cell/{archive.rs,archive_tests.rs}`。基线为 `d3f1e0222d6f905722017bc370ab4c701b379b04`，树为 `27cba21f2ffaff819e9c195f1ddf8b6f4e266fb3`。通过独立本机 Git 索引中的 41,915 个条目复算全树，逐字节物化了 5,693 个非 evidence 路径。补丁 SHA-256 为 `40887d99ecf798881c75132acaad496bae0f1b94aa30e10bc01242996fc85241`。

| 对象 | Git 标识 |
|---|---|
| 候选根树 | `4bb549babbc13c9cf304a74bd439e519ba20fda3` |
| archive.rs | `c8242e11ce73488b48cc69566f6830d581e3ca66` |
| archive_tests.rs | `7ad63323b1e3d1c314109326a7fca5182e130851` |

源代码镜像分别在 `parent/` 与 `source/`，范围限本次涉及文件及未改动的物理保留代码。ROG 上另建 `r4/step104/archive-recover-publish/source`，仅复用下载好的 Cargo 依赖目录。编译产物、索引和测试临时目录独立。文件系统由 findmnt 核实为 ext4，GNU stat 把该族文件系统合称为 ext2/ext3。预检、暂存预检、包级格式和严格 Clippy 均通过。完整程序 SHA-256 为 `146bf35ec269c4414b939b3a12c6e5336dcaff562699825889ba0ff00f48a064`，运行每个步骤后重新核过散列。离线包不含可执行程序。

| 固定候选的调用 | 观测 | 限定 |
|---|---|---|
| 默认 `cell::archive::tests::` | 原 29/29 通过，新增 1 项显式忽略，4.70 s | 原有测试名和断言全部保留，原 partial_physical 也在内 |
| 新增测试单独 `--exact --ignored` | 1/1 通过，0.06 s | 按原 100 ms 预算执行，不使用真实延迟制造故障 |

这些时间是测试框架报告的整项时长，不用于推断提交延时。默认集合的成功不冲抵任何历史失败。早期 `initial/` 使用相同逻辑但未给新增测试显式忽略，第一棵树上仅单跑新增和一个相邻测试，各 1/1。复验脚本检查其与本次候选仅差新增用例的 ignore 属性。请只取根目录 `recovery.patch`。其他树的补丁不参与发布。

## 受控事件与实际读回

**[已验证]** 正常事务中的 SQLite COMMIT 必须先实际成功。新测试先合法预留三项中的首项，再通过公开 `reserve_release` 进入原始期限为 100 ms 的请求。测试线程仅对该次成功提交后的首个时刻取真实时刻与原截止加 1 ns 中的较大者。比较谓词仍为 observed ≤ deadline，保留原错误 `archive operation deadline`。其余时间检查使用实时时钟，非测试构建没有注入入口。没有休眠、没有省略 FULL、没有修改超时或预留流程。若进入 COMMIT 前已超期，单次钩子未消费且测试会失败，因此只将新增项设为显式选择。

本次新增测试在原调用中核见目录变化量 1，随即释放源与保留句柄。按原配置重新打开，使用外部保留的原始请求和承诺值核对全部合约。对新读请求独立给出 100 ms，而不延长前一请求。公开 `contract` 只能读取条款，pending 来自单独校验过的内部目录行。新连接设置 query_only 后目录变化量为 0，且目录里只有原请求。物理观察连接使用只读模式，两次 data_version 一致。物理表保留初始 1/3 个成员，原始身份和资金操作不变，初始复制和修复计数均为 0，无 repair 行，arena 逐字节相同。这里核的是业务状态未再改变。正常重开 API 自身仍以读写方式打开文件并校验配置，重开单独遵循其原始 10 秒目录审计期限，不声称全程操作系统只读、进程崩溃恢复或断电恢复。

**[未解决 / 纯概念]** 受控读回不提高首次 100 ms 通过率。既有 Desktop 诊断 A 和 B 均仍为 0/1。B 在实际成功提交后的首个观测点达到 119.535961 ms，之后没有独立读回。原两个独立 TMPDIR 仍存在，事后只读盘点均为零个条目。没有历史数据库可供本次重开，因此不得将新夹具结论追溯到 B。旧诊断没有重跑。附录 `prior-directories.jsonl` 保存原目录计数、观察时间与各自旧日志的散列。

## 功能复跑

在独立的准确父树根，将 PATCH 指向本目录根补丁，TMPDIR 和 CARGO_TARGET_DIR 指向同一持久卷上各自的新目录。仅编译默认 Cargo 功能。执行下列步骤可复现测试选择。采集时从 no-run 返回的可执行文件路径直接运行最后四条，避免误取其他程序。

```bash
set -eu
bash scripts/project-preflight.sh --dev
git apply --check "$PATCH"
git apply "$PATCH"
git add trillionnium/crates/trnm-data-availability/src/cell/archive{,_tests}.rs
bash scripts/project-preflight.sh --staged
test "$(git write-tree --missing-ok)" = 4bb549babbc13c9cf304a74bd439e519ba20fda3
cd trillionnium
export RUSTUP_TOOLCHAIN=1.95.0 CARGO_BUILD_JOBS=1 CARGO_NET_OFFLINE=true
export CARGO_INCREMENTAL=0 CARGO_PROFILE_TEST_DEBUG=0 CARGO_PROFILE_DEV_DEBUG=0
cargo fmt -p trnm-data-availability -- --check
cargo test --offline --locked -j 1 -p trnm-data-availability --lib --no-run
mapfile -t programs < <(find "$CARGO_TARGET_DIR/debug/deps" -maxdepth 1 -type f -executable -name 'trnm_data_availability-*')
test "${#programs[@]}" -eq 1
unit="${programs[0]}"
"$unit" cell::archive::tests:: --list
"$unit" cell::archive::tests:: --list --ignored
"$unit" cell::archive::tests:: --test-threads=1
"$unit" cell::archive::tests::late_catalog_commit_reopens_pending_intent_without_reserving_or_charging_again --exact --ignored --nocapture --test-threads=1
cargo clippy --offline --locked -j 1 -p trnm-data-availability --lib --tests --no-deps -- -D warnings
```

## 离线核对

在本目录执行 `python3 -BO verify.py --check`，或在相邻 `archive-window/diagnostic/` 原始日志在场时加 `--prior`。复核仅依赖 Python 标准库与 Git。它从关联目录的 Git 树兄弟对象标识复算父树和补丁树，验证输入 blob、补丁、正反向应用、输出源、真实 argv、测试名和独立退出码。程序不会访问外部服务或执行 Cargo。编译和 Clippy 日志内机器绝对路径置换为占位符，原始和投影散列分别留存。原生测试日志保持原字节。目录抽样、Git 树证明和工具回执独立于远端签名或第三方运营认证。

## 公开树与独立 Node 诊断

公开分支回读 `b8aacd0cacfcc399b6dbd0131f4754225a3f4f93` 与根补丁的两个 blob 及根树完全相同。核对来自同级 `recover114-published.json` 的本地快照，复核脚本不会联网读取远端。`runners/` 保存当时实际执行的脚本，项目相对路径、空工作区和离线依赖均由原运行环境提供。

**[已验证]** 目录 `owner/` 对上述 d3f1e022 父树另开实验，树为 `86f429db6686090953c6e00f2ef4838f91195fdb`。该临时树没有叠加公开补丁。DA 作为 Node 的依赖时不带单元测试 cfg(test)，因此该分支使用一次性的编译条件 `trnm_archive_commit_fixture` 观察提交。禁止将这份观察补丁与公开候选合并。该独立用例也通过 1/1，整体 0.22 s。

这次使用现有开发节点与四份真实本机任务测试夹具，在 `PermanentAccountGrowthV2` 状态后端走完整 `Node::retain_native_cell_release` 调用。从调用开始给 100 ms，目录落盘后才人为推进该次时钟读数。调用返回原始目录截止错误。此时 M12 日志已记录 4 次开预算和 4 次预留，3×200+400=1,000 单位预留未退回，4 个 source 和 4 个 claim 仍在，未 dispatch 任何 effect，未发生原生付款。物理库和目录释放后按原配置重开，同时关闭源缓存并重开预算日志。Node 实例和请求留在同一进程，未伪造网络成功或重启整机。

新 100 ms 的核对调用保留原申请及 live Node，在测试辅助函数中按原次序使用 `release_checks`、`budgets.check_effects` 和 `check_recovery_members`，再核对承诺值、发布者、成员合约及持久记录。目录本身为 pending，M12 的 4 项观察结果均为 New，表示没有已发出的效果意图。此时尚未走到原调用的 `begin_effect_in_window`。重开前后及独立核对后的 `budgets.report()` 整份内容相同，包含序号、journal_root、金额和资源计数。总目录行 1、状态 0，物理行仍 1/3，只有第一个原始成员，初始复制和修复费用均为 0。核对阶段未再调用 reserve、ACK、repair、payment 或 complete_effect。

这验证了真实调用顺序下的有限 readmission 功能。该检查是原有只读预检与读回方法的测试组合，未新增公开 Node API，也没有为将来的写入发放权限。覆盖范围不含外部运营者、账款结算、付款最终性或公网负载。对应真实入口在 `owner/records/release.rs` 第 93–184、204–250 行，预算预检和报告在 `owner/records/native_budget.rs` 第 916–1005、1329–1367 行。所有文件都绑定上述父树。

独立诊断只可在未叠加公开补丁的原父树副本及新的 target 路径下运行。复用前节的编译环境，随后使用下列命令。运行后无需将该目录合回公开树。

```bash
git apply --check "$OWNER_FIXTURE_PATCH"
git apply "$OWNER_FIXTURE_PATCH"
cd trillionnium
export RUSTFLAGS='--check-cfg=cfg(trnm_archive_commit_fixture) --cfg=trnm_archive_commit_fixture'
cargo test --offline --locked -j 1 -p trnm-pon-node --lib store::storage_service::tests::release::funded_catalog_late_commit_does_not_open_effects_on_fresh_inspection -- --exact --nocapture --test-threads=1
cargo clippy --offline --locked -j 1 -p trnm-pon-node --lib --tests --no-deps -- -D warnings
```
