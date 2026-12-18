# 已完成 Theta 权重归档的批量字节传输

这项工作只保全已完成的 158,747,076 字节 ZIP。原 ZIP、两个已冻结输出 checkpoint、旧 64 KiB 成功块与所有失败回执均不修改，不调用模型、优化器、DP、评价或归档重建。

正式 h.read_multiple_files 合同允许每个请求读取 1–16 个完整小 UTF-8 文件，单文件上限 65,536 字节，总序列化文本响应上限 262,144 字节。本方案自己收紧到最多 6 文件、单文件 42,000 字节、响应仍为 262,144 字节。每个原 65,536 字节范围仅被分为两个不超过 32,768 字节的页，以标准库 Base85 无损存为独立 JSON 文件。六页通常对应三个原块，减少 SSH 往返；没有扩大 binary_read、PTY 或其他工具的上限。

源复制器只读取原路径固定 inode/version 的原 ZIP，开始和结束各一次完整 SHA256。已经成功取回的块在冻结协议中排除，不生成或再次下载。每页内绑定完整原 ZIP SHA/version、原 64 KiB 块 SHA、页 offset/长度/SHA；生成后的独立文件由正式工具返回其完整文本 SHA/version。所有新文件 create-only，输入原 ZIP从不以写模式打开。

本地接收器沿用现有唯一 partial inode。先核验整批返回，再解码和写入未完成页；逐页 pwrite/fsync/pread，只有相应原 64 KiB 块全部页已到且整块 SHA 一致，才写入共同 accepted 索引。旧二进制读取回执不伪造、不转换为新的工具回执。新回执保留原 multi-file response 的可逐字重构模板与 SHA，失败响应原文保留。已记录页可按同身份进行幂等本地对账。

新复制器一次执行，CPU 硬限90秒、wall SIGALRM120秒、AS256 MiB、单核、每文件4MiB。正常结束报告完整源前后 hash、实际耗时、RSS、文件和字节计数。硬终止可能没有最终 JSON；原 PTY与partial新目录保留，不能自动换 key重跑。由于只做复制，不宣称模型实验或质量改进。

最终验收不变：2423个原范围全部完成，ZIP完整 SHA bf478a1d88c331c854cdca78c18d5915dc0b9cdbd4208f589c3277559444586a，3成员，两个 checkpoint与原manifest逐成员完整SHA一致。只有全部通过后才按原名保存 Library 一次。元数据 archive 与配对审计的既有 Library项不再次上传。
