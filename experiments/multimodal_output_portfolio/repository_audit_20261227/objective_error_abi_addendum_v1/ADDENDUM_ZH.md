# Objective 新 run 补偿审阅：固定 error ABI 的窄补充

本附注补齐先前独审缺失的一项固定源码证据，不修改 `ndu_objective_new_run_cleanup_peer_v1` 的任何原件，也不重做该补偿算法审阅。

## 新取得并全文读取的原件

`root_objective_fixed_dependency_read_v1/error_abi_v1/error.rs`：5331 字节，SHA256 `73865546debac8bfbb769a73f80d94df5172025337704f2dc68b9fbfec306f5c`。来源为固定 base `9f1ae4287ce04762858634d5551618aa94c6cfb4` 的 `codex-rs/hepta-agentd/src/error.rs`，Git blob `74d6047cb5b782f300cf0dfc053dbe1c3738011e`；同行保留的 `STATUS.json` 记录根此前成功读取。本审只读原件并独立核字节身份，没有执行 Git。

## 被补齐的精确转换

该文件定义 `AgentdError::IntuitionPolicy(Box<AgentdIntuitionServiceErrorV1>)`，以及

```rust
impl From<crate::AgentdIntuitionServiceErrorV1> for AgentdError {
    fn from(source: crate::AgentdIntuitionServiceErrorV1) -> Self {
        Self::IntuitionPolicy(Box::new(source))
    }
}
```

因此从 service error 进入这个 in-process AgentdError 的转换是对整个原值装箱，不是取 Debug/Display 字符串再生成 Protocol。结合旧独审已全文读取的 policy finalizer，可确认它产生的结构化 service 错误、其嵌套 primary 与 policy receipt 在**这一转换**中没有被丢弃或重新解释。先前“尚缺固定 From 源码”的证据缺口在此精确范围内闭合。

透明 Display 属性用于错误展示；它不等于 typed payload 的传输合同。文件内两个 Rust 测试只作源码读取，未执行；其中 policy 测试覆盖的是 `PreparedEvidenceExpired` 分支，不能把静态测试源存在视作所有 receipt 分支已运行通过。

## 仍未扩大的结论

本附注不证明网络/wire 序列化会携带完整 boxed error，不证明客户端会恢复 typed receipt，不证明错误已 durable append，也不证明跨崩溃恢复。旧补偿 helper 自身失败时拼接成 Protocol 调试文本的限定仍在，不能用本次 From 转换反向消除它。

没有重新主张所有 idempotency、fence、revision 或 post-bind 路径已经覆盖；这些仍按原独审的有限范围。没有候选执行、Rust 编译/测试、远端 H、Git 或新科学。最终 Rust gate 与产品边界仍由根独立处理。
