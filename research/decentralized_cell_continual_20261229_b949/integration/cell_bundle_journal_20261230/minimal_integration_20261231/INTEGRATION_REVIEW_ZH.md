# Bundle journal 13 项原资格后的最小生产集成

## 真实资格与派生源码

原执行源为 `632d43a2af72fd64e4f49383751bd2323b2196fa`，原 run `52917041304` / job `163827955509` 实际 success：`just test --locked -p codex-hepta-learning-artifacts --lib cell_parameter_bundle_journal --test-threads=1` 执行 13 项，通过 13 项，另 221 项未选入该 filter。原 scoped `just fix`、`just fmt --base 1c8fd07d2ebb044cb909b44277afbf24723068c4` 随后均退出 0，没有后测。完整原件固定在 `0dd1ffa76f3e75471ebc942c48e1e2778ed05f88`。

原后处理 patch 共 118,653 字节，SHA256 `c3c739a9ac0604a713473b79c5d434b8e32c9fcf04c4bbfac977e3aa2cf180a0`。本审查从 Git 取回全部 11 个原源文件，先做 `git apply --check`，再在隔离普通目录应用原 patch；11 个派生文件的完整字节数和 SHA256 均与原 SUMMARY 完全一致。没有重跑 fix、fmt 或 Rust。

## 实质差量

原 fix 日志明确发生 3 处 Clippy 修改：新 `cell_parameter_bundle_journal_tests.rs` 中 `second.clone()` 和 `first.clone()` 的末次使用改为移动；已有 `owner_snapshot_reuse_tests.rs` 中 `original.clone()` 的末次使用改为移动。没有改变测试输入、断言或生产校验。

对 9 个 Rust 文件的逐词差量核对，余项为导入拆分/排序、模块/导出排序、换行、尾逗号和元组字段访问的空白。该核对结合原实际格式化回执，不冒充 Rust AST 等价证明。两个 CI Python 文件 AST 完全相同。原 patch 并非“仅空白”，因此不会盲贴全部 11 文件。

## 最小 8 路径

候选仅纳入原 7 个 journal 模块及 `hepta-learning-artifacts/src/lib.rs`。相对根固定源 `dda22492fbf09716310c5bd915d485ec9eeb4e22` 的 lib，只有 6 行模块声明（含 cfg）和 6 行显式导出新增；不覆盖别的已有导出。

完整 crate Git tree 逐 blob 比较：根 crate tree `80ce8cd91b1aa7f534b9eb1b0f34507e2a53730c` 与原受测 crate tree `925eca0520dcf45a9796c04ae5039fefa911bc15` 的差异恰为这 8 路径，没有截断。原 owner、bundle、storage 和所有其他 crate 文件身份一致。workspace Cargo.toml、Cargo.lock 和 hepta-types tree 也相同。两份外部 CI 脚本及旧 `owner_snapshot_reuse_tests.rs` 的 lint 修改留在原 patch 证据中，不纳入此生产候选。

此候选源包含真实后处理得到的 8 文件字节，但没有重新执行 Rust；13 项通过记录属于格式前 632d，不把格式后新 commit 描述成同字节已测。根需按当前原 blob 审核合入，不能覆盖此后变化。

## 范围仍有限

这是原 bundle owner 的有界完整 request / expected head / receipt 日志、真实文件 sync 与独立 witness 的冷读取回放。已有内存 API 保留。未完成两个 owner 的联合持久采纳，不构造 Memory 或 Native 的 opaque 来源许可；不把 close/cold open 称为真实断电测试。损坏或不完整 witness 仍需宿主协调，不保证 recover 能原地修复一切失败。替换 journal 与 witness 整对历史、宿主目录持久性以及实际生产 deployment 仍受原宿主信任边界约束。
