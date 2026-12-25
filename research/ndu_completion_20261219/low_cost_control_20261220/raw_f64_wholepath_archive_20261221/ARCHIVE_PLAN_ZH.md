# 正式全路径原件的 create-only 流式封存方案

此候选只归档已完成的正式原件，不执行实验、推理、量化参考、编译、评分或 trace 重放。当前未运行归档。

输入固定为原外层 manifest SHA256 63991ac41fe09603f23cd1f4c6f4c356b2fa7f1f6a295cc18a5ca0883e3d03f0。其 877 项载荷加 manifest 本身，共 **878 文件、431,958,234 B**。脚本要求源目录真实成员集合、总数、总字节完全一致，拒绝链接、特殊文件和路径穿越。原 H 终态/启动/回读等额外证据已在独立 metadata 交付中；本包严格包含这 878 个正式原件，不混入其他实验。

只在 ROG 新的 owned archives 目录生成一次 tar.xz，直接流式写 .partial，不复制 staging，不嵌套中间 archive。使用标准库 tarfile/lzma 的 preset=1；至少预留 SOURCE_BYTES+64 MiB 空间。该余量在实际归档启动前检查，不用旧观察替代。

tar 从每个实际打开的源文件读取时同步计算完整 SHA256，核对原 manifest 的字节数与 hash，检查打开前后 inode/size/mtime/ctime 身份。随后流式逐成员解压回读，逐项验证名字、类型、长度和 SHA256；全部通过后再次核对源成员集合及 stat 身份。原文件内容不变；tar 中 uid/gid/mtime 规范化为零、mode 为 0600。

仅在完整回读通过后用 create-only link 发布最终 archive，再移除本脚本自己的 .partial 名称。不会删除或修改任何 raw 源文件。若失败，保留实际错误、partial 或已发布 archive；收据写入失败也返回失败，不自动重试。唯一真实 H 终态和完整 streams 仍需由调用方保存。

候选单进程没有 subprocess，也不启动其他 worker。计划 H 资源为 CPUQuota 200%、MemoryMax 2 GiB、nice 10、supervisor 1,200 秒。精确私有 root/output/receipt/解释器参数与稳定 key 放在独立的 PROCESS_START_REQUEST.json 供根代理审阅，不在该公开方案中暴露私有绝对路径。

本步骤的科学依据仍是发布 7034e6aed60215b5518f4124dc3a64d41805dce5 和 source freeze 239a7e65e4eedc3b510ade7977278b1cdfbfc0bde02ab4e722528b29bc4794c5。归档 hash/大小须来自实际运行，当前不预称成功或压缩大小。根代理先审源码与请求，再授权一次实际封存。
