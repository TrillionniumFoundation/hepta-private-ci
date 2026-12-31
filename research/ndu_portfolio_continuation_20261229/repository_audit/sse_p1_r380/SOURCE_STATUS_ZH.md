# SSE 两项 P1 源码修复

状态：源码完成并经独立审阅；正常 Rust 编译、包测试、fix 和 fmt 尚未执行。后续实际结果单独保存，不能把本文件当作运行通过记录。

## 修复行为

- seconds 重试提示使用 `Duration::try_from_secs_f64(...).ok()`，不再由不可表示的时长触发 panic；仍通过原 typed Retryable 错误传播，时长不可表示时为 None。
- misalignment policy 错误尊重现有 `redact_provider_diagnostics` 设置；开启时只返回固定安全文字，关闭时保留原有非空消息/默认消息逻辑。策略判断和错误类型不变。
- 两个独立测试模块通过真实 `spawn_response_stream` 入口检查 2 个巨大时长和 8 个诊断遮蔽组合，并检查错误交付后的流关闭。原 28ms、1.898s、35 seconds 测试不变。

## 来源与审阅

原件包 Git blob：`899be8cd695c35295a6c17e5457ed090a08b01ec`。
原件包 1,211,566 bytes，SHA-256 `c107d3010c7b353ed33a7ed95876bae378d01c6d2791df29073e793ffcff6e37`。
原固定来源为 `e5f6da5ac7034e53327618f78b5b4ba0e2cc4abf`。
发布前研究分支 `69c98b69de73348d468bbb2dffa391a953dd594b` 的完整 responses.rs 与原 before 逐字相同，两个新测试文件确认不存在。
根 AGENTS.md 完整读取且 SHA-256 为 `c3f80e8386eb170b00af1e21de40d770c4941e464915687e728e2d14a7e79480`；四级相关子目录未发现覆盖 AGENTS.md。
Root 已完整核对 38 个包成员的字节身份，阅读完整组合补丁、调用链、守卫和运行计划。

## 正常验证顺序

使用完整独立 checkout 的固定源码及正常仓库工具，依次运行：

1. `just test -p codex-api`
2. `just fix -p codex-api`
3. `just fmt`

逐阶段保留完整原始输出、退出状态及最终源码差异。fix/fmt 后不重跑测试。未修改依赖、features、锁文件、测试过滤或 sandbox 环境规则。
