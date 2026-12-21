# B62 对 F60 字节预算消费者的补充确认

F60 冻结 DEL `0f694426144bfd51f4006b729159f47dd00904b6` 不变。本件是新增消费者证据，不替代 peer 或原生测试。

原 [agents_md.rs:1003–1068](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/9b849ab60cb26677831b3fcac409317093e9585e/codex-rs/core/tests/suite/agents_md.rs#L1003-L1068)，blob `297bc1d60f54505633cc209e62f9807fd301b9cd`，给两个环境的项目文档共享正文预算 7，预期 ABCDE 和 VW。环境标题与包装在正文预算之外。因此现有 consumer 是多个项目文档共享 UTF-8 正文字节 cap；修复应保留标题与分隔语义。

同源 [1194–1226](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/9b849ab60cb26677831b3fcac409317093e9585e/codex-rs/core/tests/suite/agents_md.rs#L1194-L1226) 的 invalid UTF-8 case 只作用于 global instructions，没有覆盖 project 文档在 byte cap 附近的 lossy 替换扩张。F60 新 private regression 补该范围，不把旧 global case 重命名为 project 覆盖。

F60 保留完整读取，并改为完整 lossy 解码后沿字符边界保留不超过剩余预算的正文。其约束是保留正文有效 UTF-8、正文 bytes 不超 cap；不是输入 I/O、RSS 或解码工作量上限。完整解码可能比旧前缀增加分配与工作，已在原合同说明。

原 integration、global instructions、分隔、deadline/retry、权限及 F60 三后像未改。T 已消息报告独立 peer DEL `75ec22854ec3deabefeaa4e376bc56bf3443e3c8`，本文作者尚未全文审该 peer，不把它列作本人核验或实际测试成功。ROOT 的原 just 门仍需自己的真实回执。
