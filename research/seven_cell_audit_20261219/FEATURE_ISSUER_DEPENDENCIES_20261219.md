# Ordinary feature issuer：实现与部署依赖

日期：2026-12-19（America/New_York）。本次核查接续 main `2ac92f4bc93dca813b7954177371a08df951ebb1` 的实际 Sequence Reader provider。目标是确认普通产品链缺哪一层，而非把运行工具可用性当成 feature 执行许可。

## 1. 已检查的实际边界

| 固定源码 | 实际内容 | 对接入的含义 |
| --- | --- | --- |
| hepta-private-ci main 2ac92f4 | 现有 Unix authorizer 请求 `runtime.codex.turn_start`；其 `claim_exact` 已消费 grant。B adapter 需要完整 feature V2 binding 的未消费 SignedFinalUseGrant | turn-start client 不能直接当 feature issuer；B worker 仍是唯一 claim 点 |
| hepta-runtime 818d86257d05f859e81ceff25f2f86e8f78e9d4c，src/lib.rs | embedding host 独立负责 final-use、generation、exact-payload 验证 | 导入 runtime library 或获得 operator 工具，不自动取得 cell/model/tool authority |
| 同版本 src/mcp/runtime/execution.rs | ShadowFinalUseV1 仅有 NotGranted，shadow admission 返回 executable=false | 这是记录/预检层，不能用于 reserve、start 或效果执行的授权 |
| Hepta e3ff51605c1bb3cdfce11f734d9b73096b1fa20b，prepared-artifact leases 文档 | 限定 full_lifecycle checksum 研究 profile；authority=DENY_ALL、serialized_receipt_authority=false | 数值/工件复用资格不等于 feature worker 或 Cell/Circuit 的当前执行许可 |

上述三个外部文件由 root 精确读回；Git blobs 分别为 `b1719ba5b4929346edadad3b8c04499a88b76890`、`541d7bf2ee069ae082b01ac10e0b1ed215927683`、`c00218d6b7e40d0914ab797bf3ea594dd4f2d9e6`。[R1–R3]

补充只读核查覆盖 runtime 的公开配置 schema、两个相关仓库的精确词检索、live capability 投影，以及 rog 上已命名相关 systemd 单元的非敏感元信息。没有取得可供 B 合法消费的部署 feature issuer 证据。这些检查有明确范围，不能推出所有机器或全部外部服务都不存在该能力；通用 host 权限、HIA catalog 和文件名中的 authority 也不能证明它已经接通。

## 2. 可以继续开发的实现部分

以下是待实现的合同，不是现有已部署接口名：

1. **独立 typed acquisition。** 以冻结的完整 FeaturePlanV2 为输入，绑定 source、subject、scope/NDU、generation、authority epoch、model manifest、实际 runtime、普通 request/reservation/assignment、payload 与 deadline。保留旧 turn-start 语义。
2. **服务端 owner 决定许可。** 服务端从自己的可信状态验证所需 admission/currentness，而非把调用者提供的版本向量或序列化 receipt 直接视为许可。未知协议版本和不支持的 operation 应明确拒绝。
3. **返回未消费 grant。** 受保护传输绑定服务身份、对端 UID/process 与有界消息；返回完整 signed grant 及可信撤销状态。客户端不提前 claim，既有 B worker 是唯一 claim 点。
4. **同一请求的恢复。** 发出请求、收到响应、claim、dispatch 与 terminal receipt 分开持久化。未知状态按原身份观察/恢复；已经完成的原请求读取双日志，不重新计算、claim 或创建第二个业务请求。

可以独立实现并做行为验证的模块包括请求/响应类型、完整 binding 构造、版本协商的明确不支持路径、protected transport adapter，以及 ordinary caller 的 composition。单独增加客户端 operation 字符串不能证明服务端支持；测试发行方只能验证机制，不能被写成实际部署。

## 3. 必须有真实宿主状态的部署部分

| 依赖 | 需要的实际证据 |
| --- | --- |
| 独立 issuer | 受保护 socket、进程身份、受信 public key、epoch/revocation 状态、实际 policy 和服务端协议版本 |
| Source/NDU 与 Cell/Circuit | 当前 admission/lease、源数据用途和 freshness、调用时 deadline、撤销后的拒绝 |
| Ordinary control | 真实 request、资源 reservation、Assigned 记录及选定 runtime；native reservation 不能改名充当 ordinary assignment |
| 产品接入 | 普通启动加载固定 artifact/sequence，调用 C/B；新请求使用新版本，旧请求恢复原版本和原结果 |

这些是可实施的工程依赖与独立 owner 配置需求，不是永久性开发障碍。源码和宿主配置两层都满足后，才可把普通产品链列为闭合。

## 4. 来源

[R1] [hepta-runtime 原生 library 边界](https://github.com/TrillionniumFoundation/hepta-runtime/blob/818d86257d05f859e81ceff25f2f86e8f78e9d4c/src/lib.rs)。

[R2] [hepta-runtime shadow execution](https://github.com/TrillionniumFoundation/hepta-runtime/blob/818d86257d05f859e81ceff25f2f86e8f78e9d4c/src/mcp/runtime/execution.rs)。

[R3] [Hepta prepared artifact leases 的限定 profile](https://github.com/TrillionniumFoundation/Hepta/blob/e3ff51605c1bb3cdfce11f734d9b73096b1fa20b/docs/HIA_PREPARED_ARTIFACT_LEASES_20261029.md)。

[R4] [C provider 与测试范围](https://github.com/TrillionniumFoundation/hepta-private-ci/commit/2ac92f4bc93dca813b7954177371a08df951ebb1)。
