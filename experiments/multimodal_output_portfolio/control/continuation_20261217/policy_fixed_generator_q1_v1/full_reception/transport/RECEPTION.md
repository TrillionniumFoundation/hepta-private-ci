# Q1 XZ 正常只读收件完成

## 实际结果

- 同一固定远端 version 的 385 块完整接齐：ROOT 原 95 块，加本次 290 块。每块偏移、next_offset、总长度、version、eof、严格 base64 与独立 SHA256 全核。
- XZ：17,715,628 B；SHA256 062af8a139ab7f8f0bb66e90a876c7a5a68bf95cb2d60b2fb1acd590948faf8b；本地 Git 内容哈希 06a1d0e9994de8005eadc4974ba3ed28f99c2c7e。
- raw ZIP：22,907,415 B；SHA256 d6dc671ca67b6043283f03094c516bbfcbba010c9933e5856b242b2f25b95c87；本地 Git 内容哈希 47d6d225fe81f02b0c3e82130dfc2354ab6dcfc7。
- 本地重建实际 exit 0，wall 1.441585838998435 秒。LZMA 内存门 64 MiB，解压输出固定 22,907,415 B；拒绝尾随压缩内容。两个二进制输出均 flush/fsync。

## 原件与验收边界

XZ：/tmp/hepta_ndu_20261217/q1_generator_originals_120.received.zip.xz

ZIP：/tmp/hepta_ndu_20261217/q1_generator_originals_120.received.zip

实际报告：/tmp/hepta_ndu_20261217/Q1_XZ_RECEPTION_AUDIT.json

全部分块及 42 批原始元数据：/tmp/hepta_ndu_20261217/q1_xz_chunks/

本次证明固定 XZ 和 raw ZIP 的传输原字身份。完整 ZIP 已交 runtime 按 ROOT 原授权执行已审 bdaeb175ac1c1c6b7558f095330c73e79a65cad5 saved-data receiver；其成员/manifest/32×76 分段/纯字段验收结果不在本报告预填。未执行归档源码、codec、interval、actor、模型或科学作业；未产生 H process、CI、tree、commit、ref。

## 错误保全

16 条正常 H 原生错误全文保留；只重试同路径同 version 的读取。三个辅助记录保留一次本地 exec 暂停、一次读取者误判 I/O 模板输出应为 null、以及 assembler 本地落盘额外一个尾 LF 导致的执行前身份检查失败。最后一项逐字证实只多一个 LF，删除后完整 5,844 B / SHA ab179111c011653f81769053deaa2ba051892ab507aa6a5ce8ea5c21be9f6ccd 与原审源码精确一致才执行。总 H 调用数保持 null；未知返回的中断请求不补成功。

## 完整 XZ Git 保存尝试

ROOT 另行授权的一次正常 create_blob 使用 23,620,840 B base64；全部分块与整 SHA/Git 身份先已独核。工具返回 HTTP 400，明确 MCP request body invalid or exceeds the 16 MiB limit；未返回 blob SHA。本次没有确认完整二进制对象已上传，未重试/换通道/访问凭据或拆块上传。完整原生拒绝另存 immutable JSON。上列 XZ/ZIP Git 值仍仅为本地计算内容身份；小型报告和读取原文索引正常 create_blob 独立保存。
