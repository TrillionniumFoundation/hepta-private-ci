# Windows SQLite 后代目录 DACL：只读诊断

## 身份与范围

固定源为 `7516ab2b0caf42b53957974556ba3da2b27caab9`。
原失败 run 为 `53259156778`，job 为 `164935142179`，实际 merge 为 `3029d2f33e1c0ccf78016b3b1c409d6d0b287a35`。
原日志位于 `rsi_windows_ci_26aed/job_164935142179.log.xz`。
解压后为 7,712,812 字节、59,389 行，UTF-8 SHA256 为
`93c31370ce24abbfcd943d355766292ef3e6260c4c3a9c74c683f1b8b82b8dc3`。
本说明来自原件读取、哈希和固定源码审阅；没有运行新 Windows 测试、模型或应用，没有触发 CI。
新的诊断候选不是已经通过的修复，也不改变任何权限接受条件。

## 已确认的实际失败

日志第 389 行在 06:29:25.2781133Z 记录了已独占创建的 `D:\\t279e9836`。
TokenUser 与 owner 都是 `S-1-5-21-1326781838-1725453237-3268527573-500`。
其 protected DACL 为 true；只有一条 ACE，flags=3、mask=2032127；existing_acl_modified=false。
这排除了“该 job 根本没有创建初始私有 TEMP”这一解释。

六个 memory 分段合计 140 passed、254 failed、8 ignored。
全日志有 274 条 `sqlite_windows_security.rs:357` 拒绝记录；这是日志条数，不是独立测试数。
273 条对应的后续路径含 `fleet`，另有一条直接拒绝 `\\\\?\\D:\\t279e9836\\.tmpSjUAWr`。
后一条属于
`local_lease_outbox::outcome_tests::store_tests::real_sqlite_replay_keeps_per_event_decode_owner_and_transition_error_order`。
因此，不能将问题限定在 fleet 的创建操作。

固定 security 源的 Git blob 为 `1c70a4fb91698ba296f19adc59cb0e5b944f8480`，与失败源码相同。
该分支之前已经完成 owner 等于当前用户的检查。
第 357 行表示某条普通 ACCESS_ALLOWED_ACE 的 SID 既不是当前用户，也不是 SYSTEM 或 Administrators。
原日志没有该条 ACE 的 SID、flags、mask，也没有测试期间 TEMP 根的后验 DACL。
现有材料不足以辨认实际修改者。

## 普通目录创建路径

仓库锁定 tempfile 3.27.0 与 Rust 1.96.0。
tempfile 的 Windows 非 Unix分支调用 `std::fs::create_dir`，没有 DACL 改写。
Rust 的 Windows DirBuilder 调用 `CreateDirectoryW(path, NULL)`。
Microsoft 文档规定该默认创建路径从父目录继承 ACL。
cognitive_test_support::layout 对 fleet 使用普通 `create_dir_all`。

所以没有证据证明 tempfile 主动加入宽权限 ACE。
若父目录始终保持最初单条 owner ACE，普通创建应沿该继承路径工作。
必须实际观察父目录和子目录，不能仅由静态代码推定文件系统的本次结果。

## 已定位但未证明实际发生的干扰机制

`resolved_permissions.rs::windows_temp_env_roots` 在调用方 env map 缺失 TEMP/TMP 时回退到进程环境。
含 writable tmpdir 权限时，这些根进入 writable roots。
`spawn_prep.rs::apply_legacy_session_acl_rules` 可对这些根调用 `ensure_allow_write_aces` 或 `add_allow_ace`。
`acl.rs` 通过 SetEntriesInAclW / SetNamedSecurityInfoW 添加可向对象和容器继承的 allow ACE。
这可以把 capability SID 加到共享 TEMP，并影响随后创建的后代。

Bazel 的 Windows workspace_root_test_launcher 没有为 Rust 测试重绑定 TEMP/TMP。
其中 TEMP_ROOT=TEST_TMPDIR 只用于分片名单临时文件。
因此存在跨 Bazel 目标共享 TEMP 的具体干扰路径。
但原日志缺少 offending SID 和根 ACL 后像，尚不能证明本次失败经过该路径。
Bazel 捕获输出的打印顺序也不能替代实际执行时序。

## 最小诊断及条件性修复

新增日志仅位于原拒绝分支内，使用已经有界验证的 ACE/SID 副本。
原条件、原 `return failure()`、owner、reparse、identity 和未知 ACE 拒绝均保留。
日志给出 PID、ACE index/count、flags、mask、descriptor control 和 SID words。
这不授予任何 principal 权限。

普通继承探针必须在同一个 fresh TEMP 根下调用 CreateDirectoryW(NULL) 创建 probe/fleet。
不得给 probe/fleet 另填私有 DACL，否则测到的是显式创建而不是原始继承。
记录 root、probe、fleet 的文件身份、owner、control 和完整有界 DACL。
在唯一指定失败用例后，无论其退出码如何，再读同一个根和已有 probe/fleet。
原件同时保留 setup、测试两流、退出码、前后来源身份和后验读取失败。

若后验确认共享 TEMP 被改写，再考虑为每个 Windows 测试进程独占创建并验证私有 TEMP/TMP。
只更新该进程环境，不放宽 SQLite，不重写既有目录，也不直接信任 TEST_TMPDIR。
该隔离方案目前只是条件性后续，不是已经验证的修复。
替换 fleet 创建为 prepare_private_recovery_directory 也不必然解决：
该 API 先要求既有父目录通过 bind_parent，已经被污染的 .tmp 父目录仍会被拒绝。

## 来源锁审查

HIA cognitive.store IMPLEMENTATION_MAP 的 84 个 sourceObjects 已逐项与固定 7516 Git 树核对，全部一致。
其 exact_blob 模式、sourceBase 和观察域不得删除或降级。
新日志改变一个 Rust blob；来源观察只能在真实 source commit 之后，按明确差异单独更新。
这种源码观察不是重新获得历史运行资格。

另发现旧 scripts/windows_parent_identity_probe.py 的四项 SOURCE_HASHES 在修改前已全部漂移。
本诊断不得静默刷新这些旧常量或调用其 source_identity/main 并假称通过。
新工具只按新独立冻结清单复用它的 Native API 绑定；旧锁原样保留，漂移在 LOCK_REVIEW.json 明列。
这不使旧探针重新可执行，也不继承其历史成功结论。

## 固定来源

- [原权限检查](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/7516ab2b0caf42b53957974556ba3da2b27caab9/codex-rs/state/src/sqlite_windows_security.rs)
- [原 TEMP 创建器](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/7516ab2b0caf42b53957974556ba3da2b27caab9/.github/scripts/setup-private-windows-temp.ps1)
- [Bazel Windows wrapper](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/7516ab2b0caf42b53957974556ba3da2b27caab9/workspace_root_test_launcher.bat.tpl)
- [TEMP 权限解析](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/7516ab2b0caf42b53957974556ba3da2b27caab9/codex-rs/windows-sandbox-rs/src/resolved_permissions.rs)
- [沙箱 ACL 入口](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/7516ab2b0caf42b53957974556ba3da2b27caab9/codex-rs/windows-sandbox-rs/src/spawn_prep.rs)
- [ACE 写入](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/7516ab2b0caf42b53957974556ba3da2b27caab9/codex-rs/windows-sandbox-rs/src/acl.rs)
- [私有目录显式准备](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/7516ab2b0caf42b53957974556ba3da2b27caab9/codex-rs/state/src/sqlite_bootstrap_windows.rs)
- [tempfile v3.27.0](https://github.com/Stebalien/tempfile/blob/v3.27.0/src/dir/imp/any.rs)
- [Rust 1.96.0](https://github.com/rust-lang/rust/blob/1.96.0/library/std/src/sys/fs/windows.rs)
- [Microsoft CreateDirectory](https://learn.microsoft.com/en-us/windows/win32/api/winbase/nf-winbase-createdirectory)
