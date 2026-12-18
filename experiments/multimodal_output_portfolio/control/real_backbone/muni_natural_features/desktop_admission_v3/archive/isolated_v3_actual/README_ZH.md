# Natural36 原始数组传输 v3 实际结果

原 H 作业 `1a287779534-774e-43d0` 权威终态为 succeeded / exit 0，
没有超时；父 stdout 229 字节完整到 EOF，stderr 为 0。
这一次正常传输在原 150 秒、1 GiB、CPUQuota 100%、nice 15 门槛下完成，
源报告 elapsed = 24.547055491711944 秒。

临时候选 commit 为 `7183e74f643a43813b11024a305cf8ade097c191`；
flat tree 为 `60aff103022f70a838d2e9dbf715a83ed9c24a31`，
与运行前从十一固定 blob 独立计算的 tree 完全一致。
原十一件共 5,469,231 字节，源逐件验证 size、SHA256 与 Git blob ID；
此次没有重跑 Natural36、载入模型、训练、抽样或解码 NPZ。

本目录保留 24 件传输原文件及 5 份原始 H 文本回执。
24 件包括 receipt、candidate、两份 intent 和全部 20 条 Git 步骤。
每件已完整读取并与 H 提供的长度/SHA256 核对后原字节入 Git。
20 条命令均 exit 0，完整捕获日志，返回后进程组已观测消失。
第18条记录专属 ref 原本不存在，第19条记录新分支 push 成功，
第20条精确读回同一 commit；没有 force push 或重试。

此结果证明本次独立对象图传输成功。将十一 blob 接入研究提交、
检查最终可达性以及清理自己创建的临时 ref，由 root 的后续提交单独记录。
本次传输本身没有修改研究分支；科学质量结论继续由原 Natural36 结果与审计支持。
