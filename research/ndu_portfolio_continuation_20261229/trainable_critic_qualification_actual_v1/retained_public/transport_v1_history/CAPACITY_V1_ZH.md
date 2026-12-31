# 三种容量与固定上界

1. **科学原件**：原 134 正常/135 含 FAILURE、每件 2 MiB、总 32 MiB 不变。固定正常 writer 的原证明上界为 21,430,272 字节；运输不把它当任意失败路径的精确大小。
2. **worker 原始工作树**：actual 包括科学原件、两份 science log、child gate/receipt/manifest/failure，最多 160 regular files、40 MiB；静态科学/运输/元数据/PACKET/public source最多 2 MiB。归档前原件最多 42 MiB、256 文件。全部原件与两份 ZIP 副本同时保留，含 256 KiB 外层 source 和 128 KiB 本任务 host文本预留，最终实际门为 88 MiB。没有删除原件来满足上界。
3. **平台 artifacts 与最终 collect**：2 个 ZIP_STORED 和 1 个 delivery JSON。按逐成员原始字节加保守 header bound 顺序分组，每卷 bound 不超过 31 MiB，因此实际每 ZIP 小于 32 MiB；全部原件上限 42 MiB，首卷达到约 29 MiB 前不会切卷，所以两卷足够。delivery最多 512 KiB。平台 stdout/stderr 合计另预留 16 MiB；最终 collect 总门 60 MiB。该预留不是已观测的实际日志大小。

public profile 单 artifact 32 MiB 不是 aggregate。最终需独立读取真实目录/ZIP/平台日志大小；所有计数和容量包括 manifest 自身。正常 logical data、归档双份 worker 和返回 artifacts 不混称同一总量。

entry 使用 bounded zlib 解包：压缩公开 source <=262,144 B，解包 PACKET <=1 MiB、payload <=768 KiB、<=96 members；每个源文件 <=2 MiB。PACKET 与 public source 保留在 worker，二者按 1 MiB+256 KiB 预留进入静态 2 MiB 总门。所有源的 SHA 和输出名由 metadata build 确定，无媒体、Tensor、模型或私有凭证进入 capsule。

ZIP 使用独占新文件、固定 ASCII 路径、无 ZIP64、无符号链接；close/fsync 后续异常不得覆盖原 primary。文件写失败可能留下不完整卷，原文件和失败信息仍保留，不称完整交付。无论原 JSON 写 pass 与否，最终 exit/完整 readback/全部容量门缺一都不能接受实际通过。
