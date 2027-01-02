# 完整原始结果的无损存储

本批次原始 `RESULT_R0.json` 为 5,963,026 字节，SHA256 为 `19cdd194212f3ebb8e8b635e17779583abc361c95e7cefcb16afc5cafbb2ebc1`。Git 中只保存一次无损压缩的完整字节：[RESULT_R0.json.gz](RESULT_R0.json.gz)。压缩包为 699,316 字节，SHA256 为 `af5fc743aac56ea930c913abca354b3dc3db43f961811725ed88a0a4b770ce05`，gzip mtime 固定为0。它不是摘要或重新运行的结果。

解压后仍是原执行的精确 JSON；`EXECUTION_R0.json` 及协议记录的原结果身份保持不变。可以在独立目录解压，以免覆盖既有结果：

```sh
gzip -dc RESULT_R0.json.gz > /tmp/fee_aware_RESULT_R0.json
sha256sum /tmp/fee_aware_RESULT_R0.json
```

完整文件保留8,525个动作决定、275套策略的32条新旧财富路径、全部三组风险域比较和原96条记录映射。原源码、冻结协议、stdout/stderr和执行元数据同时保留。主要发现见 [RESULT_SUMMARY_ZH.md](RESULT_SUMMARY_ZH.md)，条件范围见 [README_ZH.md](README_ZH.md)。
