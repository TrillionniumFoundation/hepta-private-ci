# 反链人工资格入口：v1 静审记录

全文只读审阅 `QUALIFY.py` 7,004 B / `75b30bc29261f26eb7feb2524d84e02cacee0c0f7dc7d5b89295265e274575d6`、`PROTOCOL.json` 3,661 B / `c1cce73457d3e1b122202f1b80dcd9d0294f083c77ea65ea90fd4e04d575065c`、`EXEC_REQUEST.json` 804 B / `44a75d58e460162c542a66493113db8c1abb056d6f20decaa396be65949f053e`。没有运行入口、测试或 checker。

## 派发前修正项

入口先在 `identity(protocol_path)` 内读取协议并核 SHA，随后重新 `read_bytes()` 才解析 JSON。这两次读的内容没有直接绑定；末尾文件回到原 SHA 也不能证明实际解析的是最初核验的内容。应只保存一次 `protocol_raw`，从同一 raw 计算身份、检查命令行 SHA，再从该 raw 解析。此为预执行来源合同修正，不是数字方法或案例改变。v1 未执行准备应保留。

## 其余范围

Fraction 被序列化为整数分子/分母，没有转成 float；原始 JSON 应由保留整数精度的读取器使用。10 方法 / 71 次已记录调用 / 22 返回 / 49 合同拒绝的成功门与测试静态路径一致。异常路径保持失败，源和协议 after 门会否决成功；硬终止可能只有前缀或没有 RESULT，须以外部可信终态判定。

失败时 `checker_calls` 仅为已写入 CALLS 的 return/refusal 数量，不能据此推断异常或硬终止之前的完整 attempted 调用数。没有该计数的失败不得补零。

固定128 MiB AS、CPU 8/10 s、15 s alarm、外部25 s及3 s kill grace、每文件8 MiB与协议一致；这是有界资格，不是任意输入完成时间证明。输出目录独占创建，来源/模型质量/采纳字段保持 false/null，未读取真实 TRAIN/TEST 或模型。除上述协议读取绑定外未发现阻断。最小修订后仍需核新 source/protocol/request pins，不能把本记录当作 v2 已执行或已通过回执。
