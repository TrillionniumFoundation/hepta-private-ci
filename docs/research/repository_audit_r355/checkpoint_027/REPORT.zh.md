# 固定85f审计检查点027：覆盖、canary与拓扑恢复

固定 85f378d4738b655294ff3b31647a2817ba87232c；父 b151ed666c41ff0274d582cd4dbc6f92dd405c79。

5件已全文读，共2330行/84541字节。coverage 验证声明的目标集合与 evidence partition；canary 使用真实durable receipt构造私有计划并拒绝越序/安全失败；fault matrix仅枚举40格，不是40次实际故障测试。

拓扑 complete-tail 恢复缺少本registry文件屏障，已在427c原字同一的4件调用源确认并交付独立修复17a007dc5f0646bd1a64078b637d6db57367aead。修复2文件、3回归均SOURCE_ONLY；旧85f仍保原缺口，不把Root后续验证写回旧证据。

新增344+继承385=729唯一路径；总29670中28941身份/未读。hepta/src新增296+继承185=481，剩436/917。原来已读的3件caller复核不重复计数。0H、科学、编译、测试、普通ref。
