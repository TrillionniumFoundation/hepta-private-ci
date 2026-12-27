# V8 默认 sandbox feature 修复与原始资格

产品提交 [d4ea41d2](https://github.com/TrillionniumFoundation/hepta-private-ci/commit/d4ea41d2a699c53ae3bae08c78a309ea083b944b) 仅改 codex-rs/v8-poc/Cargo.toml 两行：默认启用既有 sandbox feature，使 Cargo 本地 cfg 与既有 Bazel feature 和 CI 实际链接库一致。原有严格相等断言保持。

基线 b86253c338c667d1af2eb07abaa58a70be4b9da7。旧 native shard2 原件见 ../ci_native_b862_shard2_v1/；5,280项中5,279通过、一项sandbox配置失败，另有原自动重试记录，不能称旧CI全绿。

| 原阶段 | 实际结果 | 完整经过时间 |
|---|---|---|
| 首次限定测试 | 外层1/Cargo101；upstream release archive HTTP404，未运行测试 | 39.279265603s |
| 官方CI artifact获取 | 三项官方asset、摘要文件及archive/bindings匹配 | 20.461151004s |
| 第二次限定测试 | 默认features，六项原测试通过，0 skip/0 retry | 3.870228283s |
| scoped fix | just fix --locked -p codex-v8-poc 返回0，十项准备输入未变 | 9.081229206s |
| fmt | just fmt 返回0，无需格式化，十项输入未变 | 0.314615991s |

成功测试使用现有setup-rusty-v8指向的openai/codex rusty-v8-v150.4.0 release，通过原有RUSTY_V8_ARCHIVE和RUSTY_V8_SRC_BINDING_PATH指定匹配文件；未在测试命令手工加sandbox feature，未改profile或断言。Nextest UUID361d6a6a-5c02-44d4-8753-7b042bd72530报告0.036s测试时长，不能替代完整命令或artifact获取成本。

目录保留最初失败、成功尝试、前后源码、差分、执行脚本和权威终态。29,366,352B原生archive与39,884B官方生成bindings留在Pocket4原目录；Git保留官方URL、摘要、大小、接收原件，不声称包含这两个文件。最终发布Cargo.toml与已测试字节相同，fix/fmt后没有再测试。新head完整CI另行观察。
