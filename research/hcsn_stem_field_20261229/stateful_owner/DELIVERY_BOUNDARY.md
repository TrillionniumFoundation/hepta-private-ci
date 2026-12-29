# 显式交付边界

仅复制 `PUBLIC_FILES.json` 本身及其 `files` 中逐项列出的文件，禁止递归打包。

可交付清单包括：研究源代码和 Cargo adapter manifests/lock、冻结输入、模型/源码绑定、执行前协议、构建收据、两进程原始 Event 和结果、checkpoint/ACK anchors、独立重算参考、筛选导出的实际 state JSON 与 HIA 调用日志、七个负例、失败尝试诊断及生产补丁设计。

必须排除：

- `private/`，任何 seed、私钥、凭据。本项没有创建新私钥。
- 原始 `owner/` 和 `development_v1/owner/`，包括 witness/journal/work 目录。
- `native-build/*.so`、`.o` 等本地构建二进制；交付 Core/assembly/build receipt 与摘要。
- `/home/agent/hcsn_85cbbb4d4f72_build/` 下 target/cache，及任何 `target/`、`cargo-home/`、临时目录。
- 前一任务的 `constructed_artifact_probe/private/` 及其签名 seed。

`evidence/` 仅由 `export_evidence.py` 明确筛选复制，无私钥。其 state payload 是合成研究 Event 的实际数值 checkpoint，HIA 日志包含真实调用计数与输入/输出摘要。公开验证资料不改变用户私有仓库的访问范围，不是公开互联网发布授权。

本包是固定 workspace 的研究 harness。复现需要对应的固定 Git 源码和上一项仍在本地的真实 artifact owner store；这些外部依赖路径、SHA 和验证条件都在 `WORKSPACE.json`、`INPUT_BINDINGS.json`、`SOURCE_BINDINGS.json` 中。若重新建立 owner，应使用新隔离身份重新发布并生成新的协议/收据，不复制私钥或伪造旧 ACK。
