# V11 原件完整回收（V94 增量）

原 V11 两端点 fresh 质量与同 owner inverse 实验已经完成，本增量只补证据回收。固定版本 ZIP 的 149/149 个区间全部耐久；9,707,443 字节整件 SHA256 为 `30f7cf2db4fb6c8f12c33210412b6410de744d49c7686da38b66b52707ceb5ac`。

一次有界 after-only 审计逐字流式复核 502 个原始文件、20,672,678 字节，ZIP 连同导出 manifest 共 503 个成员，全部 CRC/SHA 与独立 index 一致。它还从唯一原档重建全部 149 个原始 RPC 对象并核对原摘要，保留此前只读 SSH 错误回执；没有重启任何科学或 owner 请求。审计源与实际 RESULT/TERMINAL 随本包公开。

原记录中 guard RN32 的 fresh 质量通过，naive RN32 的 fresh 质量完成但失败，后者 inverse 原因仍是 `QUALITY_FAILED_AUTOMATIC_INVERSE`。两份实际 RESTORED 完整 checkpoint 均为 172,222 字节、SHA `da7e77018f55126fe75cb83b1013ac117b444314228438a1e1abde866b620e3d`；恢复的 Q147 均为 1,176 字节、SHA `1683cd02a039d9d16d714418496a2aa9c5694cef270740bef3df2b49da54d38d`。本次只复核保存原件，没有新的 Actor、PMF、VM、native、求解或参数调用，不把旧质量记录称作 fresh 再验证。

审计实际耗时 0.7380334109984688 秒，外层 wall 0.9110940659957123 秒，正常 exit 0。私有 ZIP、输入权重和完整控制 RPC 保持私有；V93 已发布科学源码与结果原字不变。
