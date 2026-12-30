# ObjectiveStart 贯穿预算：独立后继

基底固定为 `32c1e8994c032c138af25712ddc6b752fdcdc00c`，树 `6d74043426d90e87cc59e781cd6e229092d734b0`。本分支与正在原生验证的固定源分离，不改变该验证批次，也不改变 Neuron owner trait。

## 阶段 A：已保存的基础代码，尚未接通生产调用

新增一个原始起点、保守的 durable/authentication 截止转换和非 Clone worker permit；将原始起点从真实 ObjectiveRuntime.submit 入口传入已发布 material。worker-owned material 逐值复制原 envelope/profile/context/publication/record，并保留同一个 live Prompt owner Arc。它不能从 RunStart digest 重建，也不赋予新授权。

时间界与 permit 分离：可克隆的 prepared 结果只保留不可延长的时间界，唯一 permit 将随实际工作和最终入账过程移动。provider 返回的 total budget 从最初起点计算，不能重新开始；更紧的 durable objective / authentication 截止保持有效。超过边界的 blocking worker 不能被强制中断，仍占据自己的 permit，迟到结果丢弃。

复用 robust 固定源 `f564ad396e3142fa306b6a40305c6c24b33f539d` 的保守时钟转换和新 run 的 context admission 清理：清理只适用于本次新插入、仍完全相等的 Admitted 记录；幂等返回的既有记录不修改，失败与清理失败都必须保留。

本提交是持久源码检查点。provider / runner / final writer 的接线和针对性回归将在本分支后续提交完成；不能据此声称全调用预算已修复或生产已部署。

## 验证状态

当前执行器没有 Cargo、rustfmt 或 just。仅完成固定源读取与本地 whitespace 检查；**Rust 编译、格式化和原生回归未执行**。统一原生验证由既有 Mac 队列承担。本工作不创建新训练任务，不包含模型质量结果，也不替换尚处 remote unknown 的原四 seed 云实验。
