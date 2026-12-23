# Development177 的 own-law、reward-only 147 参数输入导出

## 结果与研究范围

冻结 V2 的唯一执行已完整成功。177 个已曝光世界、76,984 个状态的父策略 canonical Bellman 等式逐个精确成立，导出 179,890 条保护半空间。额外的保存输出核验确认全部 717 个文件、28,887,533 字节完整匹配清单。

这一步准备真实小权重投影的输入，没有生成候选、修改参数、运行 Actor、重建隐藏表示、执行 head forward、重算 DP、解 LP，或生成新世界。它没有证明任何新策略已经改善，也没有把 own-law 保证扩展到 independent law、真实市场或生产 NDU。

| 已保存检查轴 | 数量 |
|---|---:|
| 世界 | 177 |
| 状态及精确父 anchor 等式 | 76,984 |
| 合法动作 | 289,166 |
| 规范化 continuation 行 | 58,214 |
| 规范化边，含保存的零质量边 | 83,478 |
| 完整保护半空间 | 179,890 |
| 零法向半空间 | 110,620 |
| 单一 head block 的非零法向 | 64,248 |
| 两个不同 head block 的非零法向 | 5,022 |
| 非零法向合计 | 69,270 |

零法向对应 anchor 与 unsafe action 都不依赖三个可编辑 continuation head。其右端项非正，零增量满足约束；这些行仍在原约束轴中。非空 block 的特征包含精确常数 1，两个 block 属于不同的 head，所以不能互相抵消；因此这里的零法向计数不需要重新做点积或求范数。

## 原执行及实际成本

1. Opaque 输入准备：H `1a29c7c6729-d253-8619`，durable succeeded / exit0。复制并核验 1,254 个允许对象、32,809,778 字节；CPU（收据前）0.253168559 秒、wall 1.557046568 秒。此阶段不解码世界或价值载荷。
2. 隔离对象完整字节核验：H `1a29c7d62ad-d253-862e`，durable succeeded / exit0；CPU 0.032442519 秒、wall 0.032825179 秒。核验全部对象的 SHA、目录全集、所有者及私有权限。
3. 唯一导出：H `1a29c7e04a3-d253-863b`，durable succeeded / exit0；完整 stdout 299 字节、stderr 0，无截断或自动重试。CPU after-fsync 8.517450786 秒、wall after-fsync 9.245251441 秒。执行 2,829,137 个登记的精确标量操作，最大保存标量 870 bit、最大预操作界 1,198 bit。
4. 保存输出完整字节及零法向核验：H `1a29c80eff8-d253-867d`，durable succeeded / exit0；CPU after-fsync 0.365043963 秒、wall after-fsync 0.351386133 秒。没有再次导出或运行模型。

这些计时分别属于各自事件内记录的位置，不是整个工具传输时间。导出执行在 ROG 单 CPU、nice15、Python 3.14.4 上完成；60/61 秒 CPU、512 MiB 地址空间、80 秒 alarm 与外层 GNU timeout 90 秒的冻结上限保持不变。完整输出远低于 256 MiB 总帽及逐文件 4 MiB 帽。

## 固定输入与禁止域

输入清单 `SELECTED_INPUT_IDENTITIES.json` 为 486,663 字节，SHA256 `2ffb9104427da7ca2bf4da59dece7db96244609458863a836b361c9db5515e30`。其中仅有 development177 的 public/state/mask、own 图、保存的 canonical 父价值、H48、父四头输出、父完整输出和父动作，以及固定参数和必要原源码。

来源完整归档为 `Hepta_OwnC_Head196_Complete_Comparison_20261221_0b80.private.zip`，152,472,944 字节，SHA256 `0576c1d712ce8b852742250d255b7dd4a9e111121a8a59cddce72fdc6f1c4641`。隔离准备只复制清单列出的对象；导出读取白名单物理排除了 independent / truth、R3 与两批 64 世界。旧费用 UNKNOWN 作业没有触碰或重放。

`frozen_review_v2/PROTOCOL_FROZEN.json` 的 SHA256 为 `36a989d9af5061992af1d629bca501b3e5f31715afb36bdd0b8858bb4b64e5d1`。V1 仅作未执行源码稿保留；V2 自检修订和父完整静审保留在同目录。所有实际执行请求、原 start、status、完整 stdout/stderr 均在 `execution_v2/`。

## 实际参数及动作映射

原输出动作顺序是 `STOP, WAIT, READ, REPAIR, SUBMIT_0, SUBMIT_1`。三个可编辑 head 只对应动作 1、2、3；STOP 和两个终点动作没有这 147 个参数的可编辑系数。

参数增量轴为三个 head 顺序串联，每个 head 的 48 个 W2 权重后接其 bias。真实 safetensors body 则先放 4×48 个 W2 字，再放四个 bias。可编辑 body 索引依次为 `0..47,192; 48..95,193; 96..143,194`；Belief 的 `144..191,195` 共 49 个字严格保护。原 body 与 theta49 布局已逐字互相核对。

| 实际 body | 长度 | SHA256 |
|---|---:|---|
| `PARENT_BODY196.f64le` | 1,568 | `f51f30195db1ed5d3fe5cc9903889ae67948ae2c33e58be3a71048ff49ee0033` |
| `REFERENCE_BODY196.f64le` | 1,568 | `e8c77066fc8c4a870cb0166b1a9be8abfa551ca56ab6c9be84698ab9eed476df` |

参考增量使用 `Fraction(reference_word) − Fraction(parent_word)`，没有先做浮点减法。原半径平方精确为 `7473634191514381335401/18889465931478580854784`，与父 147 字的平方和除以 4 一致；保存的参考增量在该半径内。

`ACTION_AFFINE_SCHEMA.json` 绑定原 legal 与 predict AST、真实六动作映射及严格 first-legal argmax 顺序。特征为 `phi=(cached_H48,1)`；父中心化线性代理是 `cached_parent_Q[a] + F_a·delta147`。这一代理不是实际 F64 的 48 项点积与独立 bias 加法。后续真实候选必须按原 head 程序重新核实际参数字及实际获胜动作，不能仅凭线性代理的半空间值宣称策略安全。

## Canonical own-law 与半空间

终点概率采用保存的 own posterior F64 字的精确有理数；奖励为 `0, 1−2p, 2p−1`。每条 continuation 行将保存的非负质量精确除以行和，保留零质量边，费用采用保存 F64 字的精确有理数。每个合法动作的一步 Q 使用已保存的 canonical 父 V 代入，因此不是重新解 DP。

对每个状态 s、父动作 a0，已核 `Q_parent_policy(s,a0)=V_parent(s)`。对每个合法但 own advantage 严格负的动作 a，保存父模型 score gap `g=score[a0]−score[a]`。若 a 比 a0 更早，取 margin=g/2 且必须 g>0；若 a 更晚，margin=0。半空间为

`(F_a0 − F_a)·delta147 >= −g + margin`。

所有右端非正，原点可行。它们是限制新赢家只取 own-policy improvement 动作的一组充分约束，不是全部安全参数集合的完备刻画。实际 F64 winner 仍需另查；该证明也没有外部价格、tail 风险或 independent-law 保证。

## 完整输出接口

ROG 根目录：`/home/qian-qi/wsp0b80-head147-reward-only-export-preparation-v1/export_once/`。

| 文件 | 字节 | SHA256 |
|---|---:|---|
| `RESULT.json` | 8,051 | `3f51c31b49d9242ff909bb2f4da7852e864df72c673d8548ac04a5a34d1bc2d6` |
| `CASE_INDEX.json` | 24,963 | `f2ff30585139283f3ae98fb0e1180ac0fc0000a787eb4ac0ea37c4855e58bc44` |
| `OUTPUT_MANIFEST.json` | 96,498 | `7fa5bc6ef1fde7390510a49777c67382e48e9a5e5d93cc5d693ecbe3d1012c26` |
| `ACTION_AFFINE_SCHEMA.json` | 1,807 | `a1bfbe24be691bc5bd6f9c4a545f8fc8129d29ef666924650990274d2b184f67` |
| `PARAMETER_BINDING.json` | 6,872 | `a5a67e28edffe691e420ef7163c5643e9ce1289057a37183b16d7b7070d8c054` |

`CASE_INDEX.json` 是按 development ordinal 0..176 排序的 `{name,bytes,sha256}` 列表。每个 `development_NNN/OWN_SAFE_INPUTS.json.gz` 的 schema 为 `hepta.reward147.own-parent-sparse-export.v1`，包含：

- 轴：`ordinal, output_name, case_id, group, split, states, root`；`group=development177`。
- `masks`：N×6 boolean。
- `canonical_parent_values`、`own_posterior_exact`：N 个规范 Fraction 字符串。
- `canonical_parent_Q`、`canonical_advantage`：N×6，合法值为 Fraction 字符串，非法项为 null。
- `normalized_own_edges`：N×6；合法 continuation 为 `[probability_fraction, child_index, immediate_fee_fraction]` 列表，终点或非法项为 null。所有 child 严格向后且 tick+1。
- `raw_row_mass_sums`：与 N×6 对齐的规范化前精确行和。
- `safe_halfspaces`：每行含 `state, anchor, unsafe_action, blocks, bound, parent_gap, protection_margin, unsafe_advantage`。`blocks` 是 `[head_index,sign]` 的 0..2 项列表，对应共享的该状态 phi。
- `feature_ref` 指向同目录 `H48.f64le.gz`；`parent_score_ref` 指向 `PARENT_Q6.f64le.gz`。另有 N 字节 `PARENT_ACTIONS.u8`。

第 0 个世界的 OWN_SAFE_INPUTS 压缩文件为 31,431 字节、SHA256 `ff7585ddaee4857d357ff5bdf1a2261391283ff5252f3c544e967b955b77472d`。所有 177 项的精确身份及单件大小均在 CASE_INDEX / OUTPUT_MANIFEST 中，不需依赖浮动目录或猜测 schema。

额外保存输出核验的逐 case 零法向计数位于远端同根 `saved_output_review_v1/RESULT.json`，46,049 字节、SHA256 `52eca4ac277743b1e02ba81140380af1911706df2279304380d776766095a040`。它仅检查已保存文件和行结构，没有重新核算 Q 或优势。

完整原输出与隔离输入保留在上述私有 ROG 目录。源码、冻结协议、结果/接口、全部输入输出身份及原执行回执按本轮 Git 交付保存。Library 当前配额已满，未重复申请上传，也未删除用户旧资料；不把尚未保存至 Library 的新原始数据声称已经上传。
