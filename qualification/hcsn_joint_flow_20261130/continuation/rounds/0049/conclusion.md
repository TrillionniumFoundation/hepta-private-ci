第 49 轮完成。固定主线的 HCSN 准备入口接受与原作业完整绑定的任务损失 BP 交接。消费端仍须取得与当前登记视图匹配的独立选择。[源码核对](/Volumes/T5/Legacy-App-Archives/hcsn-original-research-workspace-38f92/rounds/0049/work/SOURCES.zh.md)

**新发现**：旧见证签发者到期后，新见证可从前三个持久阶段续跑同一发布操作。到 `WitnessDurable` 阶段，两份见证均被拒绝，冷读输出零字节。隔离试验通过了采用正例和 `NoUpdate` 对照，保留模型的 **96 帧**冷恢复输出逐字节一致。51 次拒绝均无输出，空目录复跑重现了 238 件证据。[报告](/Volumes/T5/Legacy-App-Archives/hcsn-original-research-workspace-38f92/rounds/0049/work/REPORT.zh.md) · [证明](/Volumes/T5/Legacy-App-Archives/hcsn-original-research-workspace-38f92/rounds/0049/work/PROOF.zh.md) · [复跑脚本](/Volumes/T5/Legacy-App-Archives/hcsn-original-research-workspace-38f92/rounds/0049/work/replay.sh)

本轮执行了冻结 Rust 模块，租约与存储由研究夹具提供，完整默认 daemon 尚未实跑。最值得验证的是，原生宿主能否在见证已持久化、发布尚未确认时换租约，沿同一操作 ID 完成恢复并开放独立冷读。