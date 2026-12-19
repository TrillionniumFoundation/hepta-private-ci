# ROOT：三份既有独立收件报告的完整原字复核

ROOT 从正常 Git 接口取得三份完整报告，逐份以原 UTF-8 字符串重新创建 blob，服务器返回的 Git 标识均与先前 Mac 全文件收件标识完全一致。三文件均为 ASCII JSON，字符数等于字节数；没有重新编码原 JSON、重跑验证器、重新解压或执行科学实验。

| 原报告 | 字节数 | 既有检查结果 | 其所指工程结果 |
|---|---:|---|---|
| cache V2 | 1,196,605 | 6,815 / 6,815 passed | 原 postprocess 门 fix/fmt 通过；本轮无新测试 |
| private V3 | 1,809,862 | 9,613 / 9,613 passed | 原 build/test 通过，fix 在 600 秒超时，fmt 未运行，原 gate=false |
| private V2 failed | 1,792,415 | 9,534 项中最后一项失败 | 错误 class-map 校验的历史报告完整保留 |

ROOT 另外核对三个收件索引的固定版本、19/28/28 页、连续 offset、仅最后一页 EOF 及总字节。该项是索引核查；完整 H 页的逐块 SHA 核验由同目录既有原始收件记录提供，不宣称 ROOT 在本轮重新读取了 Mac 页。

private 两报告都包含原 391 个 testcases 和 24 个精确 classname，汇总为 Agentd 323、Bellman 68；V3 分开校验完整 class-map 和两大类汇总，17 项必需用例另核。V2 错把两类汇总用作完整 class-map 导致的失败没有被删除。

cache 报告记录 316 个归档文件、34 个源针及 40 条命令；private V3 记录 491 个归档文件、68 个源针及 42 条命令。cache 的四份 fmt 原字已在 888d8aa 提交，收件成功不新增 fmt 后测试次数。

六件总索引另列三份完整 ZIP 与本次三份完整报告，共 9,991,883 B。旧四次 SSH 读取失败前缀仍保留。原 private fix 超时、旧 cache 测试后 fix600 超时、terminal 编译错误均保持原结论，不因归档完整而升级为工程通过。
