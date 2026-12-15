# 联合 reset law VJP：完整原件已补交

2026-12-15 恢复期间，原唯一科学作业 `1a276521897-10ced-1af46` 经正常 H 接口再次确认 succeeded、exit 0、output_durable 和 terminal_publication_confirmed。原科学没有重跑；本目录现在保存其全部三个数值 JSON、原 manifest，以及上一级的原 source preflight。

| 文件 | 原始字节数 | 原始 SHA256 |
|---|---:|---|
| analysis.json | 1553572 | 8e8f80a8dbda424a165265e4913809a492141e0c917f53f25aa7df627c2f7ff3 |
| summary.json | 1429 | fc183775e86d25d2d1e2d0a1a30c156c61947cc85ec6af98c61f5c0060dd45d4 |
| partial.json | 206 | 12f265fe6a45d51d691ce0444739abda4e3b39ed9c46dfc03d5600a1b2df2372 |
| artifact-manifest.json | 508 | 53e0e57509da23364da04d2a2a3e4b24faae95ae42168ba4e85b9e0f689c0948 |
| ../joint_vjp_preflight.json | 1726 | e0cc505a6d7f25c714832ad650c99532e12efd39b4cb166a8689e2bb49db8de0 |

analysis 由原 ROG 路径按同一文件 version 分 24 块只读取回，每块 SHA256 和完整原 SHA256 均重新核对；JSON 字节没有格式化或根据摘要重建。网络短断后的读取仍绑定原 version，没有重新执行任何科学任务。其余四件也按原字节核对 bytes、SHA256 与 Git blob 后发布。

[原结果文档](../JOINT_VJP_RESULTS_ZH.md)、[冻结协议](../JOINT_VJP_PROTOCOL.md) 和[源预检](../joint_vjp_preflight.json)保留原身份。本结果与后来的固定 gap v2 样本包是不同科学对象，不能合并为一次试验或相互代替原件。

此前部分交付的准确历史说明保留在 [README.partial_publication_v1.md](README.partial_publication_v1.md)，原失败、超时和未交付记录仍在提交历史内。此次关闭的是原件交付缺口；本轮 `just fmt` 门和其他未知云任务的身份核验各自保持独立状态。
