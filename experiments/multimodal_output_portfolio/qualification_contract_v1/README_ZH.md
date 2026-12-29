# 固定 producer / schema 的成功字段准入

原 range gate 读取 all_passed，而对应 producer 写 passed；该历史 FINAL_GATE_RECEIPT=false 保留原样。后继模板的任意 success_key 覆盖也缺少固定 schema 接合。

本实现将四个已冻结 producer SHA256 绑定到其准确 schema 和成功字段。未知 stage、producer、schema、错误字段覆盖、缺失结果、false 与整数 1 均拒绝；只对确切的历史 stationary_enclosure producer 允许 schema 字段缺席。Root 已核四个原 producer 全文 SHA 与注册值一致。

八项 stdlib 测试已唯一实际运行并全部通过，0 skips，源码前后完整一致。UNIT_EXEC.original.json 保留执行工具原件，UNIT_RESULT.json 保存完整结果与日志；RUN.py 和 SOURCE_FREEZE.json 可在本目录运行这一独立协议测试。原作者源码中的 SOURCE_ONLY/UNRUN 是其冻结时状态，此实际结果单列，未篡改原包。

这里验证纯协议准入，不重新计算数值结果、不扩大数值门，也不认证 caller 提交的任意 SHA。实际 owner 必须读取真实 producer 文件、冻结模块并保留 before/after 检查。完整未来 pipeline 差异在 ORIGINAL_PROPOSAL_PACKAGE.json 的原文内；未派发该 pipeline。当前未找到足以认定活跃正式 dispatcher 正在使用旧错误行的证据，因此不把本提交称为生产 dispatcher 修复。
