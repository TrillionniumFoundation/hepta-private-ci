第 42 轮验证了冻结主线的回放接纳边界。HCSN 准备入口只接受绑定到原任务的 BP 交接。发布确认后，独立冷读仍须取得与当前登记视图匹配的有效选择。隔离试验中，正例的留出损失从 **6.93394 降至 0.04340**，小步候选触发 `NoUpdate`。采用后与保留原代后的 **96 帧**冷恢复输出逐字节一致。 [报告](/Volumes/T5/Legacy-App-Archives/hcsn-original-research-workspace-38f92/rounds/0042/work/REPORT.zh.md)

新结果是，**确认已持久化，冷读仍可能被恢复栅栏阻止**。三种确认后故障均需原操作成功读回当前登记，才能返回原回执并解除栅栏。若只走到 `WitnessDurable`，签发者到期后，同一请求仍被拒绝。共 **23 次拒绝，均输出 0 字节**。空目录复跑逐字节重现了 74 件证据。 [证明](/Volumes/T5/Legacy-App-Archives/hcsn-original-research-workspace-38f92/rounds/0042/work/PROOF.zh.md) · [复跑记录](/Volumes/T5/Legacy-App-Archives/hcsn-original-research-workspace-38f92/rounds/0042/work/VERIFY.txt)

试验执行了冻结的 Rust 所有者代码，持久层和评估门由研究夹具提供。完整普通 daemon 仍待验证。最值得检验的是，原生宿主换租约后，能否沿同一操作恢复到期前未确认的发布，并在解栅栏后冷恢复原模型。