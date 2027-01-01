# Q16 原文本与canonical诊断字段：Root 语义补记 V1

原准备协议将candidate diagnostics.input_sha256预期为raw source摘要。实际正常服务在Core解析后返回canonical program.input_sha256；原context和source artifact仍分别绑定raw字节。这个差异属于准备协议对字段的语义预期错误，不是源码、opcode、profile或工作负载变化。

Root独立只读字节核查：

| 表示 | 字节 | SHA256 |
| --- | ---: | --- |
| 原Core文本，含末尾LF | 5120 | 1f16db92b53c6229d996513abd1d06cfb6b71298f4b80f43811114580aac594e |
| 同一紧凑JSON，只去末尾一个LF | 5119 | a0ba00a6552c48e8c1a47903f359e8765711eb9ac6fa33bcf5fe3fec6fc42f04 |

两者JSON对象逐项相同，5119B正文已经是原排序/紧凑形式。Root没有运行HIA、模拟Core或生成新预言。

最小补记仅把diagnostics.input_sha256/core_sha256与canonical身份比较；source artifact和context baseline引用继续与原raw身份比较。全部原字节、工作负载64词、预算、claims、安装身份、request key及已发issued refs保持不变。原错误预期保存在原协议中，不追溯改写。

沿原context继续后，Core准入通过；随后emit语义返回context总wall预算过期。完整原receipt和费用由实际执行记录提供。本补记不使过期context重新有效，也不代表已生成native artifact或完成机器执行。
