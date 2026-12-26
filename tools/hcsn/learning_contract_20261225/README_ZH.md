# 非 BP 学习来源与参数消费者 v2

本目录实现版本化参数合同与真实消费路径。它不把 EM 漂移向量称为完整 HCSN，不把受保护读出编辑称为全网训练，也不把测试 owner 的签名身份称为生产发行者。

## 缺口与实现边界

源码基线为研究提交 `829c8f4e7397e323ebed94058566d423aaaa2a6f`。只读核对主干提交 `5bb826a44b29a15edfb3edafcae25be5f0c24461` 后，`hcsn_candidate.rs` 与 crate `lib.rs` 均和该基线相同：旧入口仍要求 `TaskLossBackpropagation`、非零梯度摘要和完整梯度计数。把 EM 或解析编辑塞进它会制造错误的 BP 来源。

本次保留 v1 文件及测试不变，新增独立版本接口：

| 层次 | 实现 | 行为 |
|---|---|---|
| 参数合同 | `hcsn_parameters_v2.rs` | 固定参数族、尺寸、特征、动力学和归一化摘要；严格解析有限 FP64 系数 |
| 学习来源 | `hcsn_learning_v2.rs` | 区分停止路径 EM 与受保护 minimax 编辑；绑定实际 solver trace、evaluation、cost receipt 字节 |
| 发布 | `PreparedHcsnPublicationV2::publish` | 调用原有唯一 artifact owner，保留签名、撤回和持久化围栏 |
| 冷加载与消费 | `hcsn_parameter_consumer_v2.rs` | 按认证 CURRENT 和 pinned 文件加载；每次使用重新核对来源绑定、撤回、失效时间、owner 与历史，再实际计算矩阵输出 |
| 跨语言验证 | `export_vectors.py` 和 `.vector` | 从研究源码重放已有参数，导出 Python→Rust 协议向量 |

原有 Agentd `HCSNPD01` pen-phase 模型合同不变。新接口是可调用的 artifact 层只读数值消费者；接入 Agentd 的 Memory Replay 仍须取得该宿主的实时 typed source grant。本接口没有发行或绕过这种 grant。

## 两种明确的参数族

`FixedFirstPassageDrift` 的输出宽度为 1，计算 `features · drift_weights`。它对应固定距离、噪声和窗口、各窗口独立重置的停止路径 EM。持续膜状态、可学习边界及可学习特征属于不同模型合同，不能靠改标签沿用此族。

`ProtectedLinearReadout` 的输出宽度为 2 至 256，计算输入主序、输出次序的线性矩阵读出。编辑约束只覆盖绑定的支持集与保护条件。返回值是原始坐标，不自动声称任意新输入上的结果是概率；没有静默裁剪或归一化。

输入宽度为 1 至 4096，最多 1,048,576 个参数。精确长度、有限系数、有限输入及有限输出均是必需条件。载荷拒绝尾随字节、NaN/Infinity、错误形状及不一致的合同。

### 协议

`HCSNPB02` 后依次为族编号 `u8`、输入/输出宽度 `u32` 大端、三个 32 字节摘要（feature、dynamics、normalization），最后是输入主序的 `f64` 大端系数。没有隐式 bias；常量特征须写入冻结的特征合同。消费顺序为逐行 `mul_add`。

v2 handoff 使用独立 magic `hepta.hcsn.parameter-learning-handoff.v2\0`，随后为方法编号、binding/candidate/solver/evaluation/receipt 五个摘要，以及已完成外层更新数。EM 样本记录 20 次 EM 更新；两个编辑样本记录一次参数块提交，不冒充内部迭代数或梯度步数。v1 解码器拒绝 v2 handoff。

宿主 binding 同时固定 operation、admitted request、训练代码、训练运行环境、模型图、时钟、基准参数、数据、目标、参数合同、代数及更新数。worker 不能替换 expected binding。训练环境身份与 Rust 消费数值合同分别保留，不把 Python 来源改写成 Rust 训练。

## 来源验证的能力与限制

准备接口要求三类真实保留的证据字节，核对摘要、完成计数、参数、方法/模型兼容性，以及 manifest 的必需 lineage。发布时原有 owner 再检查真实签名、租约、数据撤回和写入状态。

这证明已授权请求、证据、参数与注册 manifest 的一致性。摘要相符的 JSON 本身不是 EM 正确性证明，也不能证明独立评估或性能收益。来源真实性需要宿主取得并冻结实际来源；本目录对三个样本都执行了数值复算。数据撤回与 Memory Replay 许可是不同约束，后者仍由宿主取得。

消费者用完整验证 manifest 的摘要作为 registry pin 的 support digest。每次使用读取签名 CURRENT、验证同 scope 的单调历史并检查数据撤回；失败会丢弃消费者状态，随后传入旧备份 owner 不能复活同一缓存。输出带 `AuthorityPosture::DENY_ALL`，发布状态仍是 `Candidate`。这些动作没有选择、激活或 HIA 发行权限。

## 三个实际来源样本

| 样本 | 真实来源 | 参数数 | 复算范围 |
|---|---|---:|---|
| `em.vector` | 既有 `first_passage_credit_20261225/CHECKS_MAIN.json` | 3 | 重建 24 条、4 步、3 维固定数据，再执行 20 次 EM |
| `edit.vector` | 本轮 `strict_output_20261225/analytic_fixture.json` | 2 | 重新求解 1 个固定特征、2 类的严格输出合成例 |
| `shd.vector` | 本轮登记 SHD 首组 `physical12`、无保护子空间的实际参数包 | 19,200 | 20×960 固定支持特征、960×20 权重，独立重算首组编辑，再走相同 owner/消费者 |

EM 存档 SHA-256 为 `79a698ce1af06a4b2f94f8751895ea6a1bd6e39fddcda8ff159ee1f8b1d03217`。重放权重与存档的最大差为 `9.992007221626409e-16`；目标约从 14.96957 降至 13.29834，首条特征漂移约 −0.3399703424995232。它仍是合成任务。

合成编辑存档 SHA-256 为 `41e5a53b599b3d399fb9389618617ebed1eff930535b127e85189971dd1aa0b4`。原输出约 `[1.9142, -0.9142]`，编辑后为 `[1, 1.11e-16]`。其证据保留“没有该单次编辑独立计时”的成本缺口，不虚构测量。

SHD 参数包 SHA-256 为 `89b47c138ac3f744bc4acaf862a8015c538e51d7010ba35a548991ce1eabc0b9`。支持输出满足 `1e-9` 数值容差，但查询命中 **685/978，低于 target-only 的 690/978**；978 条查询输出都不满足全局概率单纯形约束。旧样本命中为 1360，target-only 为 1380。完整首组评价保存在 `shd_evaluation.json`，这些负面结果没有删除。消费成功不能替代质量评估。

序列化、Rust 输入、逐项 FMA 与输出全部采用 FP64。Python 重算核对全部 20 行支持输出；Rust 的往返测试实际回放第 1 行的 960 维输入和 20 个输出，数值差门限为 `2e-14`。它是数值消费互操作验证，并不是整个支持集的 Rust 概率证明。任何下游 F32 转换都须重新检查实际输出，不能继承 FP64 的 `1e-9` 验收。

`EXPORT_CHECKS.json` 记录载荷、binding、数据与向量摘要；`*_dataset.json`、`*_solver.json`、`*_evaluation.json`、`*_cost.json` 保留摘要所使用的精确字节，包括约定换行。原 SHD 参数数组保存在 `shd_source_arrays.npz`，来源摘要和登记身份保存在 `shd_origin.json`。`synthetic-test-*` owner、key 与撤回通知仅是 Rust 测试身份，与真实数据来源分开。

## 复算与门禁

完整源码仓库可执行：

```sh
python3 tools/hcsn/learning_contract_20261225/export_vectors.py \
  --em-directory tools/hcsn/first_passage_credit_20261225 \
  --edit-directory tools/hcsn/strict_output_20261225 \
  --real-edit-directory PATH_TO_RETAINED_SHD_RUN \
  --vector-directory codex-rs/hepta-learning-artifacts/tests/fixtures/hcsn_v2
cd codex-rs
just test -p codex-hepta-learning-artifacts --locked
just fix -p codex-hepta-learning-artifacts
just fmt
```

SHD `result.json` 中的源代码摘要逐项核对。若同轮 runner 后续改动，只接受 `primary_source_v1.tar.gz` 中**相同文件名且摘要精确相符**的原始源码；不执行历史归档的 runner。实际重算仍使用已核对的核心 solver。工具链按仓库固定为 Rust 1.96.0，不新增 Cargo 依赖。

实际执行记录见 `VALIDATION.json` 与日志。新增测试包含跨语言字节一致性、发布重试、冷重开、真实数值消费，以及方法改标、来源/模型/特征/时钟替换、重新哈希的非法载荷、缺失证据、错误完成数、签名错误、撤回、旧备份复活、外来 frontier、过期/倒退时钟、错误输入合同和溢出。不能将未完成或失败的执行计作通过。

## 尚未因此闭合的目标

这里闭合的是“非 BP 来源没有独立版本化候选与参数消费接口”的工程缺口。HIA 发行和选择、完整模型部署、持续膜状态训练、全模态性能基准以及全网无 BP 训练证明仍须分别验证。新的 learned-boundary 模型应使用自己的模型合同与适用测试。
