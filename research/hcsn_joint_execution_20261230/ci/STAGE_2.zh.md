# 已核验 V8 预编译包与测试特性的对应修复

失败固定在提交 `a49a7fb0eb60f6136ce5cc98af21b37997a9d824`
的 scoped native 作业 `163395077818`：
`codex-v8-poc::tests::sandbox_feature_matches_linked_v8` 观察到
实际 V8 sandbox 为 true，而 POC 自身的 Cargo feature 为 false。

源审阅确认包装器固定下载 `ptrcomp_sandbox_release` 的 archive
和 binding，并校验这两个文件的 SHA。生产 `code-mode-runtime`
也显式启用 `v8/v8_enable_sandbox`。Cargo 依赖特性合并会启用
V8 的特性，却不会反向启用 POC 自己的 `sandbox` 特性。
原来的测试正确揭示了这一配置不一致，测试断言不应删除。

修复让已核验配对包的解析器同时导出其 profile。影响分析器只在
选定包包含 `codex-v8-poc`、且这个已知 sandbox profile 存在时，
给 test/clippy 加上 `--features codex-v8-poc/sandbox`。
完整 workspace、精确包集合、shard 分配、原重试及所有断言保持。
无配对包标记的源码构建、其他包、空 shard 和格式化命令不受影响。
未知 profile 直接拒绝；半个配对包、校验失败或环境注入仍不写
任何环境值。独立 V8 canary 的有/无 sandbox 变体保持原入口。

本地工程回归覆盖配对包解析→环境→完整测试命令，并检查单包、
clippy、空 shard、其他包、源码构建和未知 profile 的分支。
新旧三组测试共 59 项通过；首次运行因本地尚未还原
`hepta_ci_scope.py` 出现两项缺失依赖错误，补齐固定原文件后
重跑通过。Ruff 随后执行格式化。原生 V8 测试的实际成功仍需
由新提交的 hosted CI 确认；本地没有声称运行了 Rust/V8 二进制。

本阶段修复的是 CI 的运行配置；真实 Rust 测试结果将继续独立核验。
