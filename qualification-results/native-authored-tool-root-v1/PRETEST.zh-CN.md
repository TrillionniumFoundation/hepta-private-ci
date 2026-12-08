# 明确新生的空 Tool 状态根：PRETEST

AuthoredToolStateRootV1 唯一初始化 laws 为 sources=[]、contexts=[]、全部事实/计数为0，显式旧 v2 空状态供相同当前 runtime 的固定 child migrate 到 v3。只接 PolicyToolStateIdentityV1；不接 caller state、历史 learned summary、分布概率、模型参数或53d旧标签。冷读重新构造全部原字节，重 hash 的已学状态仍拒绝。

其 ArtifactKind 为 Policy，DatasetIndependent 仅指这个明确 authored empty checkpoint；full source/runtime identity 保留，schema 为独立 Tool profile，不借软件 GoalError/readout 身份。manifest 只是待独立 Artifact writer 授权的数据；不执行 ModelUpdate、发布或采用。

复用统一 identity_for_state 投影，无第二份7/10文件身份逻辑；补新 Unix-only updater 的 cfg(unix)，并合入根此前实际编译给出的 cfg/u64 读界修复。两项 Rust 边界测试尚待实际 gate，当前 PRETEST，0新child/工具/科学样本。下一明确 Tool owner fixture将用这个空根执行真实 learn→Artifact→cold restore与撤回拒绝。
