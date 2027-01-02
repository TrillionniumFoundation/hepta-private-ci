# HCSN / Neuron–Cell main 增量核对

## 结论

本次固定 `main@89be377ba7fc5ad748a4801491dc1d6139c7b99f`，相对已审基线 `d9510860b5238cfa7aab6b9f272104bfba8c4d4d`。新增实现确实补齐了四相位 belief、完整 HIA 数值步、Cell 持久化与同模型影子克隆，以及受限整数赔率任务的成本编辑。**所审材料没有给出可替代当前手机模型的通用视觉／语言 grounding、真实手机任务权重编辑收益或自主权重采用证据。当前冻结 027 不据此更换模型。**

这是 Git 原件与源码的只读增量分析。未执行研究代码，未重跑资格测试，未访问手机，未改 Git refs。28 份源／结果文件已逐份核 Git blob SHA1 和长度，并记录本地 SHA256。完整数值步与 clone 的二进制归档只读了公开摘要及关联源码，未解包复验其内部原始运行日志；下述数字是固定仓库记录，不能冒称本轮独立执行。

## 覆盖与截断

compare 返回 ahead 2503、behind 0，但只返回 300 个 changed files；`too_large=null` 不证明清单完整。因此没有用 compare 文件表作全仓结论，改用固定 SHA 的分层 Git tree。所取相关递归树均 `truncated=false`。

| 范围 | 精确差异 |
|---|---|
| `research/hcsn_foundation_20261227` | 整树仍为 `944358270d407494c83b517f26808a753c95210d`，无变化 |
| `tools/hcsn/foundation_20261227` | 整树仍为 `de7ac9c91984ce2eb778b4b46952e9e9cd04978a` |
| `tools/hcsn/leased_stem_20261230` | 整树仍为 `ef0085e60ecf5d4d72c932c4fa0d11c42fd70943` |
| `tools/hcsn/direct_stem_20261227` | 整树仍为 `8de36ed427ed3c9cc4e0fb768e9edfff24d3a793` |
| `apps` | 整树仍为 `11c36a7504c37ce3880b642029c602b106e679ed` |
| `tools/hcsn` | 两个 main 快照都没有 `mobile_razr*` 子目录；手机 027 的独立分支不能混作 main 更新 |
| `codex-rs/hepta-runtime` | 12 项树中只有 `Cargo.toml` 变化，既有运行源码未变 |
| `research/hcsn`、phase 工具、integer-odds 工具、`hepta-neuron`、`hepta-cell-roles`、`hepta-infer-core` | 已取完整选定树；对下列与手机架构选择有关实现作源码核对，不声称 2503 个提交全部语义审查 |

## 实质新增及其边界

### 1. 已知观测规律的四相位 belief：有实测，不能扩大成手机 grounding

实现提交 [`6cdcd6f8042b60a8f155d3d075a1c4f3a63668b6`](https://github.com/TrillionniumFoundation/hepta-private-ci/commit/6cdcd6f8042b60a8f155d3d075a1c4f3a63668b6)，后续严格 F32 发射与时钟修复 [`f260bb7b21e73ebe8f8fcdaccee36bab257ea010`](https://github.com/TrillionniumFoundation/hepta-private-ci/commit/f260bb7b21e73ebe8f8fcdaccee36bab257ea010)。[model.py](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/89be377ba7fc5ad748a4801491dc1d6139c7b99f/tools/hcsn/phase_type_stem_20270101/model.py) 明确存储已知 rate 和条件独立传感器发射概率：三传感器版本为 25 个 F32，完整四相后验用 F64。`qualify.py` 直接把刻意设错的 rate 0.5 编辑为生成规律的真实 rate 1.0；无参数拟合、优化器或 GPU 训练。

已直接读到的第二批原始 [RESULT](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/89be377ba7fc5ad748a4801491dc1d6139c7b99f/research/hcsn/20270101_phase_type_stem/evidence/confirmation_v2_results.json) 有 6000 条独立合成轨迹，三组各 2000。候选准确率为 72.20%、67.65%、61.45%，与同规律精确四状态 Bayes 完全相同。相对刻意半速父代的提升分别为 2.70、1.85、1.90 个百分点；最后一组配对误差差的近似 95% 区间为 −0.136 至 3.936 个百分点，跨零。它证明正确模型参数在这个已知规律任务上有效，未证明从真实 UI 数据学习、跨任务保留或比匹配最优模型更优。

README 的两批共 12000 是两组不同种子的轨迹；Python/HIA 重放同一轨迹不增加独立样本数。原结果显式 `open_world_tasks_tested=false`、`production_adopted=false`、`autonomous_rsi_demonstrated=false`。

### 2. 完整数值步进入 HIA：有 x86-64 原生结果，未证明 Hexagon 路径

提交 [`0965603b284c15dee0ce7517256a95f2255e39b8`](https://github.com/TrillionniumFoundation/hepta-private-ci/commit/0965603b284c15dee0ce7517256a95f2255e39b8)。[原生实现说明](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/89be377ba7fc5ad748a4801491dc1d6139c7b99f/tools/hcsn/phase_type_stem_20270101/NATIVE_FULL_ZH.md) 与 [SUMMARY](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/89be377ba7fc5ad748a4801491dc1d6139c7b99f/research/hcsn/20270101_phase_type_stem/evidence/native_full_v1/SUMMARY.json) 绑定实际 x86-64 ELF：17 个 F32 参数、200 字节输入、72 字节输出，每一步一次 FFI，包含传播、两路观测、归一化和 forecast。179 个数值例加 33 个 ABI／参数例，共 212 次调用；posterior 最大误差 `6.772360450213455e-15`，门槛 `2e-11`。

这是完整计算边界的可复用实现方向。两轮共 424 次调用仍只有 179 个独立数值例；记录明确没有性能优胜、owner 准入或 RSI 主张，也没有 ARM64、QNN、Hexagon HMX 或手机 NPU 实测。不能用它替代当前手机 11 dense/event 路径的实际时延与精度比较。

### 3. 原 CellKernel / journal 接线与影子克隆：状态管理进展，不是权重采用

初次集成提交 [`a0c800c10be4444dca265019bdc410e7b1b2d00d`](https://github.com/TrillionniumFoundation/hepta-private-ci/commit/a0c800c10be4444dca265019bdc410e7b1b2d00d)、[`e367716b6b1edc02d3670bcdc9f52dfe51c1003d`](https://github.com/TrillionniumFoundation/hepta-private-ci/commit/e367716b6b1edc02d3670bcdc9f52dfe51c1003d)。[原 RESULT](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/89be377ba7fc5ad748a4801491dc1d6139c7b99f/research/hcsn/20270101_phase_type_stem/evidence/rust_phase_v1/RESULT.json) 记录 503/503 通过、1 项原有忽略；其中新 Phase 测试仅 6 项。17-F32 profile 不是前述 25-F32 任务，不能继承 12000 轨迹分数。它保存完整 p4，普通 CJ03 通过冻结 kernel 重放恢复；校准与 transport 仍为 fixture，Rust profile 未调用 HIA，未通过新 OS 进程恢复或 daemon 准入。

后继 clone 提交 [`3f04cd899bd26019a486b61456c7a432ad837ff7`](https://github.com/TrillionniumFoundation/hepta-private-ci/commit/3f04cd899bd26019a486b61456c7a432ad837ff7)，测试提交 [`d10cb2a86fcf6ee10514ae9a62abb18f582a4bf9`](https://github.com/TrillionniumFoundation/hepta-private-ci/commit/d10cb2a86fcf6ee10514ae9a62abb18f582a4bf9)。[clone 摘要](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/89be377ba7fc5ad748a4801491dc1d6139c7b99f/research/hcsn/20270101_phase_type_stem/evidence/rust_phase_clone_v1/SUMMARY.json) 记录 3 个定向测试和 506 个 crate 测试通过，1 个既有忽略。源码只允许活跃 witnessed owner 派生两个同模型影子子代，保留全部后验位、时刻和 sequence；父代仍可写。未实现权重分化、父代 fencing/cutover 或参数采用。506 的 tested_v2 和格式整理后的 final_source 不是逐字节相同，原记录明确整理后未重跑；本次不改写这一边界。

### 4. 受限整数赔率的成本编辑：可复用受约束控制逻辑

[integer_odds.py](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/89be377ba7fc5ad748a4801491dc1d6139c7b99f/tools/hcsn/multi_observation_integer_odds_20270101/integer_odds.py) 与 [cost_region.py](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/89be377ba7fc5ad748a4801491dc1d6139c7b99f/tools/hcsn/multi_observation_integer_odds_20270101/cost_region.py) 基于二元静态隐状态、条件独立传感器、共同基底的整数幂似然比与固定有限效用。后者从已验证 H/M witness 得到精确成本半空间；只对仍在接受区域内的成本变化保留已缓存策略。

已读 [Colab 原 RESULT](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/89be377ba7fc5ad748a4801491dc1d6139c7b99f/tools/hcsn/multi_observation_integer_odds_20270101/results/colab_v1/scientific_result/RESULT.json) 记录 750 检查、18 次成功编译、18 个独立参考、21673 个独立线性系统和 3 次冷进程。成本区域的原结果另记录 127/127 检查，禁止求解调用为零，运行墙钟约 0.267 秒。原件发布提交 [`2f944707abca7c502666f3c68d0f04981a571e6b`](https://github.com/TrillionniumFoundation/hepta-private-ci/commit/2f944707abca7c502666f3c68d0f04981a571e6b)，汇总提交 [`a8db55c09783f7028ea1022b7faa6a4a316b2131`](https://github.com/TrillionniumFoundation/hepta-private-ci/commit/a8db55c09783f7028ea1022b7faa6a4a316b2131)。这些是受限模型内的计算／拒绝资格，不是通用 UI 观察规律或手机业务收益。

### 5. shared encoder 与七角色适配：有接口，没有新增学习器

[`8e1db814295f7a490a8150a61a4d3ea13b298ba1`](https://github.com/TrillionniumFoundation/hepta-private-ci/commit/8e1db814295f7a490a8150a61a4d3ea13b298ba1) 恢复原 F32LE 与 shared-encoder seam。`multimodal_shared_encoder.rs` 把已验证 stem 的 Q24 向量交给调用方提供的 driver，一次调用后绑定来源；源码明确调用双方仍须自行约定 manifest、投影及尺度，身份一致不保证语义兼容。它不提供新的视觉／语言 encoder 或动作决策。

`hepta-cell-roles/src/learned_runtime.rs` 消费调用方提供的**已执行回执和完整 successor state**，不运行学习器、不制造回执。相关文件历史为 2026-12-22 的适配实现，shared encoder 为 2026-12-30 的恢复；它们相对基线新出现，不应写成 2027-01-01 新训练出的 foundation model。

## 对下一轮手机架构选择的影响

1. 保留当前模型身份与既有实际手机验收边界；main 没有提供可直接切换的通用手机 foundation 参数包。
2. 可将四相位 belief 与整数赔率控制作为明确任务子模块候选，前提是从真实 UI／业务记录建立并检验其观测规律；先做同模型、同输入对照，不能把已知合成规律的收益移植为真实任务收益。
3. 可借鉴完整 HIA 单次调用边界、不可变权重编辑及 journal 派生合同；它们分别需要 ARM64/QNN 精度与时延证据、真实 owner 切换／回滚证据后才能进入手机方案。

仍缺：面向真实截图／可访问性树／文本的可靠 grounding，购物／机票／备忘录的独立保留任务，真实任务改善与退化约束，以及 App UID 下模型执行和后台虚拟屏幕闭环。此次所审新增材料没有闭合这些项。

## 来源原件与公开范围

`CAPTURE.json` 保留主线／基线、compare、所取树、文件历史与前 23 份来源；`SOURCE-MANIFEST.json` 和 `SOURCE-ADDENDUM.json` 对应 28 份 `sources/` 精确原字节。`RESEARCH-DELTA.json` 保存结论、覆盖与原始指标。本报告只标识本次固定快照，不宣称此后 main 未变化。

此公开文本副本未包含私有 CAPTURE、执行标识或归档二进制。固定 Git 来源清单随同发布；所有指标均保持“读取仓库记录、未在本轮重跑”的原边界。原文 SHA256 见 PUBLICATION-SOURCES.json。
