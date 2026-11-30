第 77 轮验证了一个新的恢复阻塞：**即使撤回的数据与候选训练无关，撤回前沿推进也会卡住已写入检查点的 `NoUpdate` 发布。** 旧准入因前沿失配被拒，新准入因原检查点绑定被拒。同一候选在首个检查点之前按新前沿准入，则能完成发布并冷恢复保留的第 1 代模型。 [报告](/Volumes/T5/Legacy-App-Archives/hcsn-original-research-workspace-38f92/rounds/0077/work/REPORT.zh.md) · [证明](/Volumes/T5/Legacy-App-Archives/hcsn-original-research-workspace-38f92/rounds/0077/work/PROOF.zh.md)

隔离测试覆盖正向采纳、`NoUpdate`、独立冷恢复和拒绝路径。8 次成功冷恢复各自逐字节重现 96 帧，8 次拒绝均输出 0 字节。离线重建和逐字节复跑通过。 [核验结果](/Volumes/T5/Legacy-App-Archives/hcsn-original-research-workspace-38f92/rounds/0077/work/evidence/VERIFIED.json) · [复跑脚本](/Volumes/T5/Legacy-App-Archives/hcsn-original-research-workspace-38f92/rounds/0077/work/replay.sh)

冻结主线的 Shared Replay 接口加载表格终值 `Policy`，HCSN 工件走独立的 BP 准备入口。完整默认 daemon 的端到端接线仍缺运行证据。下一问是原生所有者能否为卡住的操作留下可独立验证的终止回执，并在有效后继视图中恢复仍有数据资格的模型。