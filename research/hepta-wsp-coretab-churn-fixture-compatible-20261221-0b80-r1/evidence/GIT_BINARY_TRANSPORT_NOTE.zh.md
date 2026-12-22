# 发布读回的二进制传输边界

原科学提交 `aa5d99ddd5aec2b25f0e1a7a804aa9a69cdc8db2` 的 106 个 blob 创建响应均与本地原字计算的 Git blob SHA 一致。首次逐文件读回中，93 项的完整字节、size、SHA256、Git blob SHA 和本地文件一致；另 13 项 F64 二进制文件，`fetch_file(encoding="base64")` 虽返回正确的 Git blob SHA，其返回内容解码后却与该 SHA 不一致。`fetch` 的 Git blob 路径和 `fetch_blob` 随后明确拒绝非 UTF-8，均保留原错误回执。因此不能把这 13 项称为该原始二进制读取通道的全字节通过。

本次只增加 `BINARY_TRANSPORT_RECOVERY.json`，将这 13 份原字以无损 base64 文本保存，并绑定原路径、size、SHA256 和 Git blob SHA；其解码后的 blob SHA 与原提交中已读回的 raw blob 身份逐项相等。读者可从该文本恢复全部原字。它是发布传输补件，不改原结果、输入、源、候选或参数，也不重复运行。包含全部 242 个原始逻辑文件的 Library ZIP 在 Git 发布前已完成所有成员原字核验；该 ZIP 身份不变。

原读取错误保存在交付目录的 `GIT_FETCH_FILE_BINARY_TRANSPORT_MISMATCH.json`、各 `GIT_READBACK_*_RAW.json`、`GIT_CANONICAL_BLOB_READBACK_*_RAW.json` 和 `GIT_FETCH_BLOB_PROBE_RAW.json`。后续发布核验必须分别报告直接原字读回与通过这一无损文本读回，不隐去通道差别。
