# 世界摘要也可能泄漏状态

环境配置已使用带盐承诺，但无盐 `before_world_sha256` / `after_world_sha256` 仍可能使策略枚举有限暂存值。即使 stage 回执只说 ACCEPTED，如果策略已知对象输入和八个变换候选，公开完整世界的裸 SHA 也可能成为一个免计费的读回 oracle。

因此 owner 保留完整原请求、SQLite 回执、世界 SHA、原回执 SHA、曝光计数和实际状态变化；策略只接收 `policy_view` 明确列出的部署身份、带盐配置承诺、请求 ID、new/replayed/conflicted/quarantined 状态及工具的公开 outcome。stage/commit/discard outcome 只有状态和版本，数值只由真实 read/probe 提供。回放的旧 read 明确标为 replay，不能当作当前新观察。

此限制对所有策略一致。策略也不能读 owner 原件路径或其内容摘要；将来接入模型上下文时必须检查实际请求字节，不只检查此 helper。工具代码同 OS 用户的公开工程夹具不是强对抗权限隔离，native owner 接线仍有独立责任。

首轮六项边界单元测试已在旧源码 epoch 执行并完整保留于 `UNIT-RECEIPT-v1.json`。该风险导致一个新的投影边界测试，单独执行并保存 `UNIT-RECEIPT-v2.json`，不改写首轮原件，也不重跑旧候选或新增科学 cohort。
