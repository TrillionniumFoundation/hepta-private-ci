# 既有 64D trained-head 数值回归输入

本目录供当前 fullwidth HIA CellHead 资格工作的输入冻结审查使用。它只复用历史已暴露的权重与 TRAIN 特征，不提供新训练、新科学样本、holdout 结果、推理输出或性能证据。本次没有运行旧 Rust/HIA 模型，也没有执行原 Rust codec。

## 输入与来源

历史结果固定于 `TrillionniumFoundation/hepta-private-ci` 的 `a172fbb2e91f340d9e0fc2505a2c8a9c2a61bf1e`，原分支 `research/hia-native64-results-20261201-d965`。只取一份既有 CI archive：412,443 B，SHA-256 `b3c01e03207386ad948157e61437bc3fc98beab3ec64fd97b2e3303b7ed528d9`；12 个 base64 分片逐一匹配 [ARCHIVES.json][archives]。没有读取另一份执行归档。

| 保留原字节的输入 | 字节 | SHA-256 |
|---|---:|---|
| [inputs/parent.artifact.json](inputs/parent.artifact.json) | 3,664 | `0f818635e2ecdc63f7cdd180564eed7f0d929335a9cba3480d889d031d7ff500` |
| [inputs/child.artifact.json](inputs/child.artifact.json) | 5,480 | `b2a34d0f0230c94601a9755a5979e59c11f9d078be176102f917232b453dd3c2` |
| [inputs/TRAINING_PREFIX.json](inputs/TRAINING_PREFIX.json) | 50,140 | `f62bde7a2de9b629754f0db573953baec6195c3228ee0200bb07b2d182f50335` |

**实际存储布局需要区分：** ZIP 内的输入成员是 `parent/artifact.json` 与 `child/artifact.json`；50,140 B 特征文件是同一固定提交下的 [TRAINING_PREFIX.json][prefix]，并不在 ZIP 内。ZIP 的 `SOURCE.json.research_files` 与同提交 [FROZEN_INPUTS.json][frozen] 都绑定它的摘要。`FROZEN_INPUTS.json` 本身是 1,371 B 的输入清单，不是特征数组。

ZIP 只解压读取上述两份 head 载荷，以及用于溯源的 `MANIFEST.json`、`SOURCE.json` 元数据。完整 ZIP 的摘要和两个目标成员摘要已核对，但没有重验全部 117 个成员；没有读取旧 `RUST.json`、native 输出、timings 或负例输出。历史 [README][history] 的训练/资格声明作为来源信息保留，本次不重新证明训练过程。

## 可读整数视图与格式边界

| 可读视图 | 转换 |
|---|---|
| [readable/parent.parameters.q24.json](readable/parent.parameters.q24.json) | 对原 parent JSON 的 768 个权重按原顺序重排成 12×64；12 个 bias 原样保留 |
| [readable/child.parameters.q24.json](readable/child.parameters.q24.json) | 对原 child JSON 做完全相同的整数视图转换 |
| [readable/features.q24.json](readable/features.q24.json) | 对原 64 行像素按既有协议执行整数映射 `pixel × 2^20`，保留原行号与顺序 |

两份模型都使用 `cell-head-affine-q24-v1`、`cell_id=public-digits-head`、`input_width=64`、`action_width=10`；parent generation 为 2，child 为 3。JSON 含显式 `weights_q24`、`bias_q24` 与 32 字节 encoder/head digest，因而不需要把不透明二进制猜成参数。原字节保持完整；可读视图不是 canonical artifact 的替代品。

静态读取并核对原 subject `3d33174a7d2d50c80b666f86000c10c3aec736f3` 的两个源码：

- [cell_head_artifact.rs][codec]：`WireHead` 为 `serde(deny_unknown_fields)` JSON；`from_bytes` 调用 `CellHeadV1::new` 重验 shape/digest，并比较重新编码的字节以拒绝非 canonical 输入。
- [cell_head.rs][head]：权重行优先；0–9 行为 action logits，10 行为 value，11 行为 uncertainty。每行使用 checked i128 累加 `bias × 2^24 + Σ(weight × feature)`，最后除以 `2^24` 向零截断；另有值域及 uncertainty 非负检查。

本次只静态核对源码与结构，**没有运行**上述 Rust decoder/evaluator，没有生成模型预测或 expected outputs。这个 affine head 的单次向零除法不能与其他 HIA 内核的“两次 ties-even”数值契约混用。当前资格 owner 仍应使用自己的入口、原 Rust 对照、边界证明和完整回执验证。

本次结构核对包括：两头恰好 768 个 i64 权重、12 个 i64 bias；重排再展平与原向量逐项相等；digest 数组均为 32 个 byte；64 个 row ID 与冻结清单一致；每行只有 `index`、`pixels`，64 个像素均为整数 0–16。parent/child 参数绝对值最大值分别为 6,804,949 和 6,710,322；这只是输入范围描述，没有计算 head 输出。

## 数据解释与下一步冻结

这些是既有 parent125 TRAIN 数组的前 64 行，原顺序已在历史协议执行前固定。125 行原训练源摘要为 `903357d085c7278b239d9bd29c55c35f98dcd313354c9af7e0d9c833f5408848`；本次没有读取该原始训练源，只读取已保留且标签省略的 64 行前缀。没有读取或评分 UCI final/holdout 数据。[历史协议][protocol]

两头使用同一组 64 行，不能把 128 个 head-row 输入配对称为 128 个独立科学样本。它们适合增加已训练整数权重的数值回归覆盖；不能用于报告新增训练收益、准确率、独立确认结果、RSI 或部署采用。

当前 HIA 资格 owner 如将它们纳入 corpus，应在新 native 执行之前明确冻结本目录输入、现行实现/原 Rust 对照、参数布局、feature 映射与比较数量。这个提取包本身不代表当前 corpus 已冻结，也不代表新的资格实验已经执行。

## 复核

[RETAINED_INPUTS_MANIFEST.json](RETAINED_INPUTS_MANIFEST.json) 保存固定仓库来源、git blob、每片和 ZIP 摘要、读取过的 archive 成员、原源码摘要、原始/可读输入摘要与未执行事项。包只保留三份原始输入和三份可读视图，不重复存放旧归档或旧实验结果。

在本目录运行以下命令只校验文件字节，不执行模型：

```bash
sha256sum -c RETAINED_INPUTS_SHA256SUMS
```

[archives]: https://github.com/TrillionniumFoundation/hepta-private-ci/blob/a172fbb2e91f340d9e0fc2505a2c8a9c2a61bf1e/qualification/hia-native64-results-20261201/ARCHIVES.json
[prefix]: https://github.com/TrillionniumFoundation/hepta-private-ci/blob/a172fbb2e91f340d9e0fc2505a2c8a9c2a61bf1e/qualification/hia-native64-results-20261201/TRAINING_PREFIX.json
[frozen]: https://github.com/TrillionniumFoundation/hepta-private-ci/blob/a172fbb2e91f340d9e0fc2505a2c8a9c2a61bf1e/qualification/hia-native64-results-20261201/FROZEN_INPUTS.json
[history]: https://github.com/TrillionniumFoundation/hepta-private-ci/blob/a172fbb2e91f340d9e0fc2505a2c8a9c2a61bf1e/qualification/hia-native64-results-20261201/README.md
[protocol]: https://github.com/TrillionniumFoundation/hepta-private-ci/blob/a172fbb2e91f340d9e0fc2505a2c8a9c2a61bf1e/qualification/hia-native64-results-20261201/PROTOCOL.json
[codec]: https://github.com/TrillionniumFoundation/hepta-private-ci/blob/3d33174a7d2d50c80b666f86000c10c3aec736f3/codex-rs/hepta-neuron/src/cell_head_artifact.rs
[head]: https://github.com/TrillionniumFoundation/hepta-private-ci/blob/3d33174a7d2d50c80b666f86000c10c3aec736f3/codex-rs/hepta-neuron/src/cell_head.rs
