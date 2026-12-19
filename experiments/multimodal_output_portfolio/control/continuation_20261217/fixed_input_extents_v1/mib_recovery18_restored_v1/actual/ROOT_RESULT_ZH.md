# e266 恢复实际结果

正常 H job `1a28c057a96-774e-6e1f` 已终态 succeeded／exit 0，stdout 38,552 B、stderr 0 B，输出完整且终态发布确认。请求 digest 为 `783e4e70467158124289d1c34fb09f9f70cf90566119a00566422bd22da19ecd`；启动原件已随 09c83d7 提交。

ROOT 收取完整磁盘 receipt（blob `db7d81f8c2724173912833a9d287e8a062b771d0`，38,552 B，SHA256 `7d3e37a90269cc57865100bed20a13c474338c19b018ddefe9b4b3db9148ec79`）。二进制分页读取在 offset 0 至 38,552 完整到 EOF；第一次 SSH 断连原文也保留。这里没有声称另行收取所有 stdout 分页或独立重读 37 个元数据文件。

8 个 e266 子块全部成功，写入 8,388,608 B；规范 extent SHA256 为 `c29bffdfa04e8ab5a732b59a4a1fb9ea712ad66315d6c62ca1c3b91b82ecf8ff`。本次回执成本 wall 196.2593230693601 s、CPU 1.515981 s、maxrss 34,148,352 B；receipt 前的 37 个元数据文件共 618,537 B。

原未知作业、未来阻断记录、此前解释器缺失的 exit 127、空日志及标准库恢复原件均沿用原字。未知成本仍是未知，不归零；本次成功不回写旧作业终态。

本次未运行 decoder／encoder／训练，`all_epic16_verified=false` 保留。16 个视频的完整组装、全文件摘要与实际科学环境仍按后续独立步骤核验。
