# V8 PoC default feature 窄静态审阅

结论：GO_STATIC_WITH_LIMITS。只读审阅，没有 Cargo、V8 或 CI 执行。

基线 b86253c338c667d1af2eb07abaa58a70be4b9da7。GitHub 精确 ref 原件：
- codex-rs/v8-poc/Cargo.toml，Git blob 9615ab977f9dfdb35467d1eadaf0bc6dfa641625。
- codex-rs/v8-poc/src/lib.rs，Git blob 093ccd5eb21118b6b5f477c8ffedc234007eaad0。
- codex-rs/v8-poc/BUILD.bazel，Git blob e7d9c59c5feab97aa004c4e04c5a109834826791。

在已有 [features] 中新增 default = ["sandbox"] 符合这三份源码的默认配置合同：本 crate 的 sandbox 已向 v8/v8_enable_sandbox 转发；因此 Cargo 默认构建同时启用本地 cfg 和上游功能。Bazel 已显式启用同名 wrapper feature。原测试通过实际 C 符号 v8__V8__IsSandboxEnabled() 读取链接库状态并保留与 cfg 的相等断言；该修订不删除真实检查、不关闭 sandbox、不更换目标或依赖版本。源码中六项原测试保持原义。

范围限定：这修复默认 Cargo profile 的一致性，不能推出所有任意 feature 组合的 cfg 与库状态必然相同。显式 --no-default-features 时，如另一 workspace 依赖仍统一启用上游 v8 sandbox，本 wrapper 的本地 cfg 仍可能是 false；这是另一声明配置，不能把本次默认配置资格写成该组合已通过。环境显式指定不匹配的 native artifact 时，保留原断言继续发现问题。

根报告的实际 CI 左 true / 右 false 和 5280 项计数由其原始日志支持；本审阅未独立重读那些日志，未用源码推断任何新测试结果。最小修订可进入根已经安排的独立 b862 默认-profile 六项原测试验收。
