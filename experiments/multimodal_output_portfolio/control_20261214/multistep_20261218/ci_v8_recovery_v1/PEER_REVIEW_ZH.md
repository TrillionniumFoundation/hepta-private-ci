# PR8612 V8 feature 对齐：独立静态设计审阅

审阅基线：4036f0d5180eaf57884d40eee1400f433275f3e4。只读Git原件核对 scripts/hepta_ci_dependencies.py 的 execution_command/main/execution_shard、scripts/hepta_ci_v8.py、scripts/codex_package/v8.py、codex-rs/v8-poc/Cargo.toml 与 src/lib.rs、根justfile、scripts/run-nextest.py、.github/workflows/v8-canary.yml。未改代码、未运行Cargo或CI；真实失败日志由root掌握，本审阅不冒称重新复现该失败。

结论：在生产Hepta CI使用ptrcomp_sandbox_release archive/binding的合同下，拟将 selected['packages'] 包含codex-v8-poc时的test和clippy Cargo参数加上 --features codex-v8-poc/sandbox，是相符且范围合理的修正。没有发现必须改变crate默认feature或旧断言的理由。

1. PoC只定义sandbox=["v8/v8_enable_sandbox"]、没有default；它自己的cfg!(feature="sandbox")不会因为别的workspace包把v8依赖的sandbox feature并集启用而自动变成true。必须显式启用PoC本包feature，才能使其编译期期望与所链接生产artifact一致。
2. 带包前缀的feature适用于多个workspace member共同选择；Cargo官方文档的[命令行feature说明](https://doc.rust-lang.org/cargo/reference/features.html#command-line-feature-options)明确支持package-name/feature-name。这里只给目标包加feature，不给所有包启用同名sandbox或--all-features。
3. root just test将参数传给run-nextest.py；该脚本保留 --features 给最终cargo nextest run。clippy的feature必须在--之前，放在之后会成为Clippy/rustc参数而非Cargo feature。
4. execution_shard在full_workspace时仅index0分配完整packages，其余为空。execution_command先检查空packages返回None，再构造一个--workspace命令。保持这个顺序，新增feature不会使full-workspace变成多次执行，也不会使空shard额外编译PoC。
5. 有PoC的scoped selection同样需要该feature。未选PoC、fmt、plan和空shard应保持原命令；条件应该依实际shard传入的packages，而不是仅凭full_workspace为true。
6. v8-canary直接使用Cargo，并按SANDBOX false/true分别选release与sandbox pair，true时自己加--features sandbox。改变crate默认会破坏false分支的独立覆盖；本次execution_command修正不经过该canary路径，因此应保持其两种配置及原断言。
7. 范围边界：resolve_codex_v8_cargo_env并非无条件重写所有环境。V8_FROM_SOURCE为true/1/yes或已提供完整archive/binding override时会返回空override。本修正声明应限定当前生产CI artifact合同，不能写成任意用户提供非sandbox pair都会自动匹配。from-source在显式sandbox feature下会要求对应构建；若将来允许指定非sandbox archive，则需要明确的artifact/feature契约，不能默默改断言消除不匹配。

建议验收覆盖有PoC的scoped/full test与clippy、未选PoC、fmt/plan/空shard，以及clippy的--边界；真实linked_v8_has_sandbox断言保持并用于后续CI验证。本审阅只证明拟议参数传播与现有源语义一致，不声称新的CI run已通过。
