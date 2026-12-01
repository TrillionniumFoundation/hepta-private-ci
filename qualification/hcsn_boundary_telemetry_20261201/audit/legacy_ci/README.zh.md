# 旧研究基底的实际 CI 修复与主线对照

本记录固定旧研究基底 `bba0205d677fb42bbecf570df7d08dc55883b30b`，
以及实际主线 `a50fce5fce9a09bfc276b37dcb9f56bd179d8ab4`。
它没有改写旧失败为成功，也没有通过新增依赖忽略项让旧分支变绿。

## 六文件源码修复

两个 SQLite 迁移测试改用仓库的 `SqliteConfig` 测试入口，保持临时目录存活至连接池关闭。
其余四文件将只用于测试 fixture 的 expect/unwrap 改为包含实际错误的描述性 panic，
满足该旧分支启用的 Clippy 规则。生产错误传播与依赖策略没有修改。
[原补丁](initial_source_fix.patch)及[机械格式差异](formatting_only.patch)均保留。
后者只改变三个文件的导入排序、换行和逗号，不重写数值结果。

ROG 使用旧基底所固定的 Rust 1.95.0，实际执行结果如下：

| 命令范围 | 实际结果 | 墙钟时间 |
|---|---|---:|
| 四个相关 crate 的 scoped Clippy | exit 0 | 98.553 秒 |
| 迁移、writer、automation、authority 相关 lib tests | 28/28 通过，486 filtered | 含编译 183.666 秒；测试运行 2.201 秒 |
| agentd kernel_evidence_product 集成测试 | 3/3 通过 | 含编译 8.690 秒；测试运行 0.408 秒 |
| `just fmt` 与 `git diff --check` | 均 exit 0 | 0.387 秒及 0.006 秒 |

首轮 Clippy 因用户磁盘配额耗尽而失败。确认本任务进程退出后，仅清理了本任务的
30,702,698,496-byte incremental cache，再按原工作流设置 `CARGO_INCREMENTAL=0` 重跑。
[首轮配额失败](quota_failure.log.gz)与[完整成功日志](clippy_tests.log.gz)都可读取，
没有清理别的任务缓存。最终六文件摘要见 [formatted_source_manifest.json](formatted_source_manifest.json)，
原始命令、记录和日志摘要见 [validation_records.json](validation_records.json)。
格式后未再次重跑相同的行为测试。

## 同版 cargo-deny 的完整复现

原工作流 action 固定在 `82eb9f621fbc699dd0918f3ea06864c14cc84246`，
其容器实际安装 cargo-deny **0.19.0**。
[初始解析记录](cargo_deny_initial_resolution.json)保留下载前的状态，
不能把其中“尚未运行”当作最终结果。
官方 musl 压缩包 8,265,108 bytes 的 SHA256 为
`0e8c2aa59128612c90d9e09c02204e912f29a5b8d9a64671b94608cbe09e064f`。

实际命令为 `cargo-deny --log-level warn --manifest-path ./codex-rs/Cargo.toml --all-features check`。
旧基底用 Rust 1.95.0，6.728 秒后 exit 1，出现 **61 条 advisory error**，
包括 53 vulnerability、8 unmaintained，涉及 28 个 crate/version。
当次 advisory database HEAD 为 `c23d772757b0f4c3ea00160f7efd32a095b8067a`。
全部条目和结果见 [cargo_deny_old_result.json](cargo_deny_old_result.json.gz)。

对主线使用同一 cargo-deny 0.19.0、主线固定的 Rust 1.96.0，实际 exit 0：
advisories、bans、licenses、sources 门均通过。
主线已包含较新的依赖、局部补丁以及原有的政策例外；**门通过不等于所有 advisory 都被消除**。
[逐包版本对照](cargo_deny_package_comparison.json)保留具体差异。
两次执行未改 Cargo.lock、Cargo.toml、deny.toml 或 toolchain。

完整旧日志 16,659,049 bytes，主线日志 15,988,202 bytes。
原 gzip 分别为 920,443 与 868,651 bytes，按原二进制字节分片，每片至多 400,000 bytes。
[log_manifest.json](log_manifest.json)记录每片、拼接压缩流及解压原字节 SHA256。
已在归档时实际拼接、解压并逐字节核对；没有改变内容来缩小报告，也没有放宽仓库 blob 门。
官方 advisory 的原始 JSON 另按确定性 gzip 完整归档：其中一个官方术语被拼写检查误判，
这里保留原词与全部原字节，未新增词典忽略项。解包脚本同时恢复这一原始 JSON。

## 后续方向

六文件修复只闭合该 scoped Clippy/测试问题，不能代表旧分支全仓 CI 已通过。
旧分支与主线还有 V8 toolchain、Windows socket/运行时等差异。
主线原生 24-cell owner 实现已单独发布为
[PR #7829](https://github.com/TrillionniumFoundation/hepta-private-ci/pull/7829)，
研究证据正按明确依赖闭包迁到这一主线基础。
不会为旧研究分支新增 61 个忽略项，或直接覆盖主线的依赖锁与连续/多模态模块。

重建两个 cargo-deny 原日志可运行 `python reassemble.py --output <new-directory>`。
脚本逐项验证压缩片、压缩流与原字节摘要；目标目录必须不存在。
