# 实际 Checkpoint 的原生工件链：平台前置拒绝

## 结果

这次没有生成原生 candidate，也没有执行原生 restore。部署中的 `h_weight_artifact_patch` 实际返回 `isError=true`、`INVALID_ARGUMENT` 和：

> native weight artifact publication is qualified only on Linux

之前用于创建私有 controller 暂存目录的 `h_directory_create` 也实际返回：

> Scoped directory creation currently requires Linux

因此这是**当前部署平台不支持的真实拒绝回执**，不是这份实际 checkpoint 通过了原生编辑、恢复或旧字节不匹配拒绝测试。没有修改配置、权限或 policy，没有借其他主机或 Python 复制绕过这个前置限制。

## 输入选择与已完成的检查

候选选择在本操作前已经固定：原 24 臂中的 `protection=unprotected, method=direct_guarded_ball, seed=null`。没有重新拟合或按结果重新选臂。

| 对象 | 大小 | 全文件 SHA-256 |
| --- | ---: | --- |
| 原 child | 9,988 B | `94a8a2275e92fa6343b5c2b662c3a440c3cc870f067d73e86bb1c0069b880ee0` |
| 原冻结候选 | 9,988 B | `39f85685dbdbcc33a4468b330828cdf8a3be81d2176863bc9c752111f4698a68` |

操作后，两个文件均通过 Pocket4 的 `h_file_info` 重新读取完整 SHA-256，仍与上述承诺一致。对应原始回执是 `source_child_after_refusal.json` 和 `frozen_candidate_after_refusal.json`。它们证明源与原冻结候选未变，不证明创建了新原生工件。

本次只读取得两个私有 A3 区段，各 3,072 B，来自 checkpoint-audit 已冻结导出。两次 `h_binary_read` 的 chunk SHA 和本地对原始 bytes 的 SHA 均与既有承诺一致：

- 原 A3：`0fd9497da3a574aad9b97d5527487f9d9a07f4339433961c24cff033657bd595`。
- 候选 A3：`297049520d42ba68b9d7a5e3f94fde24f297567f005320cf494727f100299cdc`。

`model.scorer.3.A` 是 F32[1,768]，原文件绝对字节区间 [6912,9984)。已用导出的 little-endian bytes 生成 768 项精确替换请求，并独立检查每个 index/expected_hex/replacement_hex 都与原始区段对应；768 个元素全部变化。请求没有任何数值重算或舍入。请求文件 SHA-256 为 `53d59bdb1e29cbfc14503c2942602e628384937db91c2d14beb15b5e0cdb6f61`。

原始权重区段、二进制读取回执和完整参数请求只存在本地 0700 私有目录，文件权限 0600；**不在此交付目录，也不应复制到公共 Runtime 仓库**。

## 原生调用的准确范围

实际调用了原生 `h_weight_artifact_patch` 一次，使用上述真实 768 个 bytes 编辑及原全文件 SHA；path 为计划中的相对 controller 路径：

`c072-wsp-native-checkpoint-chain-20261230/source_adapter.safetensors`

目录创建已经失败，因此这个 path **没有创建、没有暂存源文件**。该调用被明确标记为平台 preflight，只用于收取原生 API 自身的准确拒绝；不能将其表述为已经用 checkpoint 跑完编辑。

所检查 Runtime 源码 `src/mcp/weight_artifact.rs` 的 SHA-256 是 `6822c543eb3fdaef2694162f7ce0b056029bef8dd5424b880a113f0564651049`。其 `apply_with_roots` 在参数验证、`open_confined` 和工件存储操作之前检查 Linux，非 Linux 时产生相同拒绝。所检查源码对应发布源 `0d1ca654727a3f1cd9c2ae6bd33239bc0bd22dd3`（本地等树提交 `356a09e9cd78cda3365fdec9902c8ec9ca59299f`）；没有取得部署二进制的精确 source pin，因此这里只能说**实际拒绝与该既有源码合同一致**。

`h_effective_config` 仅返回一个 controller workspace root 的数量；它不披露 root 路径、不证明可达性，也没有将 Linux operator host 变成这个 controller 的授权。没有据此推测控制器绝对目录或改变 host/root 绑定。

## 尚未关闭的验证

还需要在已经明确授权且符合现有 Linux controller 合同的部署上，完成原始 9,988 B 文件的私有暂存、相同 768 项原生 patch、候选全 SHA 比对、真实 artifact ID 的原生 restore，以及 restored 全 SHA 比对。目前没有这种成功回执，不能用先前 Python 逆恢复替代。

本次没有虚构 artifact ID，因此没有调用 restore；没有调用旧字节不匹配对照，避免把平台拒绝当成字节校验拒绝。没有新训练、没有加载 644 MB base、没有生产激活，也没有修改原 116 臂研究结果。

## 回执文件

- `directory_create_receipt.json`：真实目录创建平台拒绝。
- `patch_preflight_receipt.json`：真实原生 API 平台拒绝及请求边界。
- `effective_config.json`：当时的能力数量投影。
- `source_child_after_refusal.json`、`frozen_candidate_after_refusal.json`：操作后原文件完整 SHA。
- `RESULT.json`：机器可读的完成项、零成功计数与剩余缺口。
- `manifest.json`：本目录交付文件的字节长度和 SHA。
