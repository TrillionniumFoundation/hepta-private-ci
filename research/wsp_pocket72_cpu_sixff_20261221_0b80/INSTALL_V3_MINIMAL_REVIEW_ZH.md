# CPU overlay v3：固定文档文件的最小处理

v2 原 H `1a29da9a484-d253-a1c4` durable exit 1，非 UNKNOWN；完整 RESULT 1,203 B / `5635bd3faca79f6565e48a9b309c60a4ce5dff813f561b20d1f4c8172a3331e8` 和原日志已逐字验证。第 27 个 wheel（固定 SymPy 1.14.0）的 `.data` 路径触发原 `UNSUPPORTED_WHEEL_DATA_SCHEME`。完成 27 个完整 wheel 哈希，共 20,089,187 B；已写 2,299 文件 / 45,271,083 B。packaging 工具导入、Torch/native 目标导入、模型、网络均 0。实际 CPU 0.405598227 s / post-fsync wall 2.764759315 s。v1、v2 两个部分目录都保持不变。

随后唯一只读闭包检查 `1a29dab81fd-d253-a210` durable exit 0。32 个固定 wheel 共 36,450,525 B 的完整 SHA 全部匹配；所有顶层 RECORD/METADATA/WHEEL 存在，全部 ZIP 目录只有一个 `.data` 文件：`sympy-1.14.0.data/data/share/man/man1/isympy.1`，6,659 B。没有 `.data/scripts`。只有 setuptools 自带一项 `.pth`，原安装器已经保存为惰性文件并禁止 site/.pth 执行。目录检查没有解压 payload、导入包、安装或运行模型；CPU 0.052132453 s、main wall 0.036896826 s。36,450,525 是完整 SHA 扫描字节，另 86,767 B 两份元数据；ZIP 目录重复读取不计入该计数，不称完整 I/O 总量。全部 32 目录结果为 10,073 B / `cf819490fccc96e23acae5306dd70c322a20ab8992c9e4f2380895cf86c303ea`。

## v3 差异

1. 新独占 event/root `wsp0b80-pocket72-rog-cpu-wheel-install-v3`。
2. 仅精确允许上述一个固定 manpage 路径，保留原路径到私有 site 下的 `sympy-1.14.0.data/...`，作为不执行的文档。不把它安装到系统前缀，不写 PATH，不执行脚本；其余未知 `.data` scheme 仍拒绝。

完整 root RECORD 仍必须精确覆盖所有成员，每个文件仍核 CRC/RECORD SHA256/extent；manpage 不跳过、不丢弃。跨 wheel 碰撞与所有路径限制保持；32 wheels、版本、source hashes、兼容性/依赖检查和资源合同不变。该允许路径由固定 wheel 全文件哈希和本次目录证据绑定，不能泛化为任意 `.data/data` 接受。

仅 984 B source diff，源码 16,179 B / `47792617c79c3d65ddafe541afcbf32f21df36a19fb7c307553898d133455301`。新协议 3,971 B / `de003422e945c78fd8cc54bab4bf8fccac3bbb9b19b215ed60d35d02ce039ebb`；旧失败和目录证据均明确 provenance-only，不虚称 v3 会额外读取它们。任何新失败依原合同保留，仍无自动继续、下载或更换依赖。待 root 审阅后机械冻结并独立一次安装。真实 six-FF 源未运行、未改数据；后续只需 INSTALL 根从旧 v1 机械改到实际成功 v3 并填真实 metadata pins。
