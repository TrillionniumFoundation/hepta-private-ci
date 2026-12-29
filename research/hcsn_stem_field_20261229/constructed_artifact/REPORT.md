# HCSN constructed Population：真实 artifact 发布、冷加载和原生消费资格

## 结论

**本项隔离资格通过。** 冻结的 `qualification_v3` 两套实际 Population 权重，经现存 `DatasetIndependent` admission、真实 artifact owner/publisher、独立保留的 registry 收据和签名 CURRENT 下限，进入新进程的 pinned loader，再由未修改的 `hepta-cell-population` 执行。全部 **108 行特征、648 个 Q24 整数输出逐项一致，最大整数误差为 0**。

这关闭了一个具体接入问题：**现有生产 artifact crate 能合法发布、冷加载并向真实有限消费者提供零数据集、零 optimizer 的 constructed Population。** 不需要删除 `CellUpdatePortV1` 的数据集或执行步数校验，也没有伪造训练、owner 或 optimizer 记录。没有修改或替换任何生产服务。

本项消费者范围是六个仿射数值输出。HCSN 状态推进、完整十一角色和通用 foundation model 能力不由本项资格证明。

## 输入和执行前固定的身份

所有新增文件都在 `/tmp/hcsn_85cbbb4d4f72/constructed_artifact_probe/`。固定生产源码为 `hepta-private-ci@4d328bcbf01400e869a8cb0206411a577e471ec0`。

- `PROTOCOL.json` 在 artifact 发布前固定，SHA-256 为 `184b5e6f711ee60a6195293d6bec0e289c4bde9372ed3323f2614a9138217c17`。
- `EXECUTION_PLAN.json` 在发布前绑定了 protocol、最终 build receipt 和 `IDENTITY.json` 的内容摘要。
- 身份是新建的**隔离资格 authority**，不是生产 owner，也没有使用生产凭据。Registry 为 `registry:hcsn-isolated-construction-v1`，scope 为 `scope:hcsn-isolated-construction-v1`，producer 为 `constructor:hcsn-direct-weight-qualification-v3`。
- 实际公开验证密钥为 `568f061c53ee1a09dcc0c87c3200b579935bf852e238869dd3f20e20475dd746`。签名和验证均使用真实 `ed25519-dalek 3.0.0`。发布前的 `IDENTITY.json` 固定此公开身份；私有 seed 没有写入任何公开收据。
- 根资格的模型协议 SHA-256 为 `6b8a3c243d556f4c948de02aa5352aee701502652f2e1881ac8b74ce049e0987`。本项直接复制实际 Population payload，未重新编造模型。

| Profile | 实际模型 ID | Payload 字节数 | Payload SHA-256 |
|---|---|---:|---|
| before | `726c509a24cb3f0da0523e95f22ef9a12794a452290a90dc026316166584b4eb` | 2224 | `3cb1790722efb3329896d4656805baf2708093354ab8d45f0ef8dc5003d65ab8` |
| after | `4b05deb1f1babdd4f7cb06c2ddcbca160cbf4e7636df0870d9751d7a84d3558e` | 2224 | `cdd22515616e20e873923064cc88fcfc135f1d03d8b16558a07bacc95959bc2d` |

## 真实源码和依赖边界

`SOURCE_MANIFEST.json` 记录了从上述固定 Git 对象只读提取的 127 个文件，包括完整 `hepta-learning-artifacts`、`hepta-types` 和原始生产 Cargo.lock。提取前后检查 Git blob 与 SHA-256；资格结束后再次确认没有修改这些生产源码副本。

仅在隔离目录中使用小型 Cargo workspace adapter manifest，使未改动的真实 crate 源码能够独立编译。没有 stub dependency，没有替换签名验证、admission、owner 或 pinned loader。43 个锁定的 registry package 版本及 checksum 与固定生产 Cargo.lock 一致；本 target 实际获取的 39 个 crate archive 均逐一核对 checksum。Cargo.lock 中其余四项没有被此次 target 获取，不将它们声称为已编译：`fiat-crypto 0.3.0`、`libc 0.2.186`、`serde_derive 1.0.229`、`syn 3.0.3`。

实际编译器为 `rustc 1.93.0 (254b59607 2026-01-19)`。最终隔离 harness 的构建使用 `cargo build --locked --offline`，binary SHA-256 为 `d0b4db2057129bf7f1736895bf026286d2f183305cbcbbc581ecbb3c7d71dbfe`。复用的原生 Population binary SHA-256 为 `fc69aab73ff8bd2732a59190c4946b8ad0b3502a33a0a3049432c231b3ffc312`；本项没有重编或修改此消费者。

`PREFLIGHT_CORRECTION.json` 保留了两次发布前的工具检查修正：首次错误地要求所有锁定依赖都已下载；随后把新 harness 的 serde_json 从旧 probe 所用 1.0.151 对齐到固定当前生产 lock 的 1.0.157。两次修正发生在首次 artifact 发布前，未改变验收标准、生产源码或冻结模型。

## 实际调用路径

| 环节 | 未修改的真实接口 | 本项行为与凭证 |
|---|---|---|
| 构造来源 | `closure_v2.rs::LearningArtifactManifestV2` | `DatasetIndependent`，`source_dataset_digests=[]`，实际 payload/code/runtime/schema/normalization 摘要，完整 lineage |
| Admission | `admission_v3.rs::admit_manifest_at_withdrawal_head_v3` | 使用真实 scoped withdrawal registry 和当前 head；没有伪造 dataset |
| 兼容投影预览 | `owner_host.rs::LearningArtifactOwnerHost::stage_compatibility_registration` | 在真实签名 writer lease 和 writer fence 下生成内存投影，预览不写 publication/registry 记录 |
| 耐久发布 | `owner_service.rs::LearningArtifactOwnerService::publish` | 真正执行 payload、registry、witness、checkpoint 和 ACK 流程；每套请求重复一次验证 terminal receipt 幂等性 |
| 独立保留 | `retained.json` | 保存实际 publication receipt、完整 V2/V1 manifest、registry receipt、签名 head 和公开验证身份；由发布进程输出其摘要，另行传给冷进程 |
| 冷 CURRENT | `owner_current_reader.rs::ArtifactOwnerCurrentReaderV1::open_existing/current_registry_view` | 新进程仅使用公开 trust 和独立保留的签名 current-head 下限；不读取 seed，也不持有 writer lease |
| 精确冷加载 | `pinned.rs::load_pinned_candidate` | 打开 owner 真实写入的 immutable registry snapshot 和 payload；expected receipt 来自独立保留记录，不从被检文件推导 |
| 每次使用前校验 | `pinned.rs::RevalidatingCandidate::with_current` | 实际执行 110 次当前 registry 校验：两次本地模型实例化与 108 次有界数值消费 |
| 真实模型消费 | 未修改的 `hepta-cell-population` | `install` 收到的是 loader 返回的 payload bytes 解码结果；随后真实 `open/evaluate` 执行 `CellHeadV1`，不是把通用 blob 回读当模型执行 |

V2 的历史字段 `training_code_digest` 在本次明确绑定实际 direct-constructor 源码摘要集合；`retained.json` 明文记录这一解释，不声称进行了梯度训练。

## 代际、前驱和数值结果

| 项目 | before | after |
|---|---:|---:|
| 原 stem 模型 generation | 0 | 2 |
| 本次 artifact generation | 1 | 2 |
| Native identity encoder generation | 1 | 1 |
| 原 pin 的 registry records | 1 | 2 |
| 冷消费时 authenticated CURRENT records | 2 | 2 |
| 特征行 | 54 | 54 |
| 数值输出比较 | 324 | 324 |

三个 generation 属于不同协议，不把正的 artifact generation 说成训练次数。`after` 的 predecessor 和 rollback_predecessor 均真实指向 `artifact:hcsn-constructed-before-v3`。旧 `before` pin 在 CURRENT 已含两条记录时仍通过实际历史前缀与 eligibility 校验。本项保留并验证前驱可读性，没有执行生产模型回滚。

每套为固定 27 个场景、每个两次事件：18 个旧历史风险场景加 9 个新规则场景。测试特征来自根 `qualification_v3` 冻结的完整 CPU HCSN 状态轨迹。本项用独立 Python 标准库 `Fraction` 从实际 11×4×26 浮点权重抽取 Decision 的四行、Value 的第一行和原输入 uncertainty，按 nearest-even 转为 Q24，并用任意精度整数和 toward-zero 除法计算参考值。

Native consumer 执行了 218 个真实子进程调用：两次局部 install、108 次 open、108 次 evaluate；每个调用限制为五秒。所有 native 回复 `ok=true`、`grants_authority=false`，所有 head digest 与实际冻结描述相符。完整命令和回复保存在 `cold-consumer/commands.jsonl`，逐行输出保存在 `COLD_READOUTS.json`。

发布阶段用时约 1.90 秒，冷读取和消费阶段约 27.71 秒，均为此次进程耗时记录，**不是性能基准**。两阶段是不同进程；冷进程没有打开原始 `inputs/population-*.json` 作为模型来源。原生 journal 写在本隔离目录中，用于有限消费者实例化和回执；不对应任何 live selection 或生产模型 adoption。

## 实际失败关闭验证

| 控制 | 实际结果 | 消费者调用 |
|---|---|---:|
| 复制 payload 后翻转一个字节，再交给真实 pinned loader | 拒绝，`PayloadMismatch` | 0 |
| 独立保留 head 的签名翻转一个字节，再交给真实 current reader | 拒绝，`InvalidSignature` | 0 |

上述控制只改变测试副本，没有修改 owner 原始记录。`OWNER_STORE_CONTENTS.json` 证明冷读取前后的整个 owner store 文件内容摘要相同。冻结 v3 的 17 个 Python 源文件也逐一确认摘要未变。

## 已关闭和仍保留的接入边界

| 项目 | 本项结论 |
|---|---|
| 零 dataset、零 optimizer constructed payload 能否合法 admission/publication | 已在现存 `DatasetIndependent` 路径真实验证 |
| 发布后是否能跨进程按精确 manifest/receipt 冷加载 | 已真实验证 |
| 冷加载 bytes 是否能被真实 Population/CellHead 消费 | 已真实验证，六个 affine readout、108 行 |
| 是否需要放宽 `CellUpdatePortV1` 现有训练要求才能做到上述三项 | 不需要；生产 policy 未变 |
| 完整 HCSN stateful encoder 是否已接入 `SharedEncoderOwnerV1` | 本项未实现；26 维特征由冻结 CPU 轨迹提供 |
| 十一 role head、七类 cell 的完整 typed adoption | 本项未实现 |
| 生产 Agentd cutover、state migration、live rollback | 本项未执行 |
| `LearningIteration` 的 constructed lifecycle、完整 RSI 提案采纳 | 本项未实现；先前 admission 调查中列出的生产 gap 仍需独立处理 |
| 全模态生成、电脑手机 effects、通用 foundation model 能力 | 不由本项资格证明 |

`with_current` 是当前时点的只读验证。此次 owner 在冷消费期间保持静止；没有把本结果扩展为并发发布条件下的全局 effect lock 或任意动作授权。

## 关键结果身份与交付

- `RESULT.json` SHA-256：`d8d03bc439c88f059b37aad4e40f370f095e325d803db931c8d6d855efc412fa`。
- `BUILD_RECEIPT.json` SHA-256：`6beb095da278254f47a6985790be7d08aab7aaffd90154efabc02b980c45fb26`。
- `retained.json` SHA-256：`147fcd0d0d7cc554dde69d6e9551e000ae13981e58f2fe5c6909e9df2bde6565`。
- `COLD_READOUTS.json` SHA-256：`98716e587b8cb6fe0654aaefd8d7c912c72333153bc515b65e2f75e18bd9171f`。

`PUBLIC_FILES.json` 是唯一建议打包清单，逐个列出相对路径、大小和摘要。该清单中的“public”意为本资格中不含私有签名材料的可交付文件，不意味着改变用户私有仓库的公开范围。**不要递归打包本目录。** 必须排除 `private/`、所有 seed/私钥、`target/`、`cargo-home/`、`tmp/`、`source/`、原始 `owner/` 和 `cold-consumer/*.journal`。完整未修改生产源码通过固定 Git SHA 与 source manifest 追溯，公开回执仅包含验证密钥、签名和摘要。
