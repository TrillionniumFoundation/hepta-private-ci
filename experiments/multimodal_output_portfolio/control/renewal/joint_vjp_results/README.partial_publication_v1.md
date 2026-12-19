# 联合 reset law VJP：原始数据交付状态

2026-12-15 05:48 UTC恢复接续时，本目录只提交此交付说明。原唯一科学作业
`1a276521897-10ced-1af46` 已成功完成并具有durable输出；本次未运行科学。
源、证明、协议、verifier、原结果文档和运行收据先按已冻结Git blob入ref。

下列原始字节仍保存在ROG任务目录
`ndu-cloud-v2-20261214-v1/joint-reset-vjp-root-20261214-v1/actual_v1/`。
ROG读取超时期间没有根据摘要重建、重新格式化或重算它们。

| 待交付文件 | 原始字节数 | 原始SHA256 |
|---|---:|---|
| analysis.json | 1553572 | 8e8f80a8dbda424a165265e4913809a492141e0c917f53f25aa7df627c2f7ff3 |
| summary.json | 1429 | fc183775e86d25d2d1e2d0a1a30c156c61947cc85ec6af98c61f5c0060dd45d4 |
| partial.json | 206 | 12f265fe6a45d51d691ce0444739abda4e3b39ed9c46dfc03d5600a1b2df2372 |
| artifact-manifest.json | 508 | 53e0e57509da23364da04d2a2a3e4b24faae95ae42168ba4e85b9e0f689c0948 |

原 `source_preflight.json` 待以未修改字节发布为上一级的
`joint_vjp_preflight.json`；其原作业为`1a27651be08-10ced-1af42`，只检查7份源字节与语法，未运行科学格。

[原结果文档](../JOINT_VJP_RESULTS_ZH.md)中的完整数据路径描述保留原冻结内容；
在上述成员实际补入ref之前，应以本页的交付状态为准。
已知成功科学与当前尚未完整交付是两个独立事实。
本次新增Python文件仅再次解析AST，未声称重跑数值门，也未把上一批`just fmt`收据用于本批。
恢复后继续执行仓库格式门，补齐原件并再次核对hash。
