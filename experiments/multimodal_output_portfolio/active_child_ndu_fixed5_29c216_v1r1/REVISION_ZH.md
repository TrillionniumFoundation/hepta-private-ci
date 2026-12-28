# 同图 V1R1：恢复反向保存的真实行身份

本版独立修复 GC-B01：reverse 必须接收现有 set_phase 回调，在每行开始时按该行真实 packet.identity 恢复 center_reverse 上下文，并在跨行聚合前清除。qualification 显式传入同一个保存器回调。数字 stencil 的原始归属门保持不变，所有原请求/返回仍完整保留。

GC-P01 的文案改为每行194次 Recorder.call，其中包含八次完整 gc.full_rollout。科学函数、固定五个 N2 forward、五列反向、费用、方向、步长、阈值和资源上限未变。仅作业根、key 与 profile 使用独立 v1r1 身份。

旧源码、静态检查和独立 HOLD 报告在 provenance 原字保留；旧版没有科学执行。当前仍为源码修复，实际正常作业及独立保存数据回读须另行取得结果。
