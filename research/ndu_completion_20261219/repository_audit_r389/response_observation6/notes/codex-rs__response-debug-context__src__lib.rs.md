# response-debug-context/src/lib.rs 全文语义审阅
固定85f；blob 822210d14402b064b9405d29a118a995cef0de74；1–168 连续 EOF；fixed main 同 blob。

D01（11–61）：只在 TransportError::Http 中提取 headers；x-request-id 优先，x-oai-request-id 为后备，另取 cf-ray 和 authorization-error。x-error-json 用 STANDARD base64 解码、JSON解析、error.code 字符串提取，任一步失败为 None；不读 HTTP body。API 包装仅在 Transport 分支委托。

D02（63–88）：HTTP 与 API HTTP 状态只输出数值状态；retry/quota/policy 等若干类别返回固定标签。但 Connection/Network/Build/Stream 分支明确保留 err.to_string()。因此这里不是覆盖所有错误详情的统一 redaction 证明；保留非HTTP细节正是当前定义的行为。本批不根据类型名虚构已泄露秘密的事件。

D03（91–168）：三个 inline 测试分别定义身份头提取、HTTP body 不进入 telemetry 字符串、非HTTP详情保留。已全文读断言/构造；全部 0 Rust 执行。测试存在不能代替当前生产输出采样或完整日志链审计。

NDU/费用范围：此 crate 是诊断上下文和错误消息映射，不计 token 费率/实际物理费用，不实现风险控制或 neural encoder。结论仅针对本文件实际函数体。
