# 精简公开包说明

本包是已完成一次 HIA 数值资格的无损文件投影，没有重新编译、加载 ELF、调用 HIA 或运行模型。源码、冻结协议、fixture、driver、实际资格结果、构建回执、ELF、对象文件与两份独立审查均保持原字节。

为缩小体积，qualification/observations.jsonl 和 qualification/core.json 采用 gzip 压缩，mtime 固定为 0。解压后的 SHA-256 与 ORIGINAL_MANIFEST.json 中原始文件相同。完整逐调用日志仍然包含 9,489 次 ABI 调用，并未抽样或删行。可先验证 MANIFEST.json，再解压到另一个目录核对 ORIGINAL_MANIFEST.json；不要覆盖原冻结资格目录。

README_ZH.md 与原始包字节一致；其中引用的两份原始未压缩文件在本包内应从相同路径加 .gz 的文件还原。ORIGINAL_MANIFEST.json 是原始交付清单的字节副本，当前 MANIFEST.json 是本精简投影的完整清单。publication_history/ 保留初版 README 对 Core 摘要标签澄清前的文本和清单；PACKAGING_NOTES.json 说明文档更正，实际科学结果未改变。

既有二进制的读取和日志校验不会自动建立可信执行来源。这里没有正式 MCP quality route、模型/批次认证或 artifact 自动恢复。
