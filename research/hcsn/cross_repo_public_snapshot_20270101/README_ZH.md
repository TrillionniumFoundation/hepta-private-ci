# HCSN 公开仓当前默认分支固定快照

本次重新枚举已连接 GitHub 中的公开仓，固定默认分支后完成 **14 仓、452,599 个路径条目、398,478 个文件** 的树清点。54,135 个树对象以 Git 原始编码重算 SHA-1，全部与固定提交和子树身份一致。该检查验证路径集合与对象身份，源码与证明的语义审阅另计。

固定 head 读取完成时间为 `2027-01-01T07:06:41.728Z`；结束复核为 `2027-01-01T07:16:05.207Z`。本文只包含公开仓信息。详细口径见 [SCOPE_MANIFEST.json](SCOPE_MANIFEST.json) 和 [树身份复核](TREE_IDENTITY_VALIDATION.json)。

## 1. 本次公开仓范围

| 仓库 | 固定默认分支提交 | 文件数 | 关键词路径条目 |
| --- | --- | ---: | ---: |
| CEX | `8e685ec2e056` | 1,142 | 0 |
| hepta-private-ci | `8a71409833de` | 45,547 | 7343 |
| Trillionnium-World | `0f6117a56263` | 3,387 | 0 |
| Trillionnium-Chain | `660e56ddb933` | 41,872 | 0 |
| TrillionniumGame | `7b8f8b5c0b51` | 865 | 0 |
| trillionnium-os | `d784e3e12640` | 1,409 | 0 |
| HeptaBao | `e947b0ba6cd8` | 8,087 | 0 |
| hepta-glasses | `719b4bdb38d5` | 790 | 0 |
| hepta-runtime | `106c4a8f6391` | 12,519 | 0 |
| pipecat-rs | `5a6ca71878ab` | 2,188 | 0 |
| trillionnium-os-desktop | `16bc329f1874` | 7,843 | 0 |
| Hepta | `b2abd9abc022` | 7,428 | 0 |
| HeptaTorch | `ec6982cc8417` | 234,538 | 0 |
| HeptaKernel | `5879c71587b7` | 30,863 | 0 |

关键词为大小写不敏感的 `HCSN / FBSDE / rollover / Hepta-Neuron`，完整匹配路径及 blob 身份保存在 [KEYWORD_PATHS.json.gz](KEYWORD_PATHS.json.gz)。目录条目与文件分开计数。零命中仅表示该路径条件未命中；例如下文 Hepta 原语和 Runtime 目录通过相同 blob 关联发现，名称本身不包含 HCSN。

完整 40 字符 head、root tree 和覆盖数字见 [REPO_HEADS_AND_COVERAGE.json](REPO_HEADS_AND_COVERAGE.json)。本轮使用连接器读取和隔离 bare Git 目录读取；没有变更这些项目的工作树、分支或远端。

## 2. 实际全文阅读与当前研究入口

本次保留并核对 **10 份公开文件、60,914 字节**，均已全文阅读，Git blob 与固定树一致。其内容包括主仓入口、整理记录、四相报告与证据说明、R19 状态、Source02 状态、原生 belief 说明、Hepta F32 原语说明与源码、Runtime 配对说明。逐文件阅读回执见 [SOURCE_READ_RECEIPTS.json](SOURCE_READ_RECEIPTS.json)。这些阅读没有重新运行模型、求解器或论文实验。

| 来源 | 固定快照所记进度 | 尚未由该结果覆盖的范围 |
| --- | --- | --- |
| [四相确认报告](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/8a71409833de700492cef0db8b4669639560c5b6/research/hcsn/20270101_phase_type_stem/README_ZH.md)、[四相证据版本说明](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/8a71409833de700492cef0db8b4669639560c5b6/research/hcsn/20270101_phase_type_stem/evidence/README.md) | 两批共 12,000 条不同已知律轨迹；新确认 6,000 条，3,021,018 次 HIA 标量调用，最大差约 3.44e-15。同轨迹 Python/HIA 不重复计样本。 | 正式 CellKernel owner、未知观察律、真实任务和自主采用；与精确同律 Bayes 相同不构成超越强解析基准。 |
| [R19 状态](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/8a71409833de700492cef0db8b4669639560c5b6/tools/hcsn/stateful_linear_operator_20261231_r19/TRANSIENT_STATE.json) | v4 本地及 Colab 726 项；云端 v3/v4 均已回取，任务资源释放已确认。 | 常时钟浮点参考；严格一致误差界、原 semiseparable 扫描验收、native 和真实任务尚未由该面板覆盖。 |
| [Source02 状态](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/8a71409833de700492cef0db8b4669639560c5b6/research/hcsn_multi_observation_parameter_field_20261231/fixed_profile_reference/STATUS.json) | Source02 固定 5 内点域执行通过；3 个头、27 保存行、729 独立稠密参考系统。 | 候选 H/M 和策略 witness 为固定缓存，候选策略求解次数为 0；任意先验／多通道通用编译、冷持久状态与真实 owner 仍需另行资格。 |
| [Hepta 原语说明](https://github.com/TrillionniumFoundation/Hepta/blob/b2abd9abc022385b6ca06d2a088aa2522a8d83a2/examples/hia_f32_patch/README.md)、[HCSN 原生 belief 说明](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/8a71409833de700492cef0db8b4669639560c5b6/tools/hcsn/numeric_belief_native_20261231/README.md) | 公共 P321 位级补丁已由 HCSN 直接复用；原生 belief 另有自己的恢复版与新身份。 | 位编辑原语、有限 belief 数值更新、完整连续首达／reset Cell 是不同验收对象。 |
| [Runtime 目录配对说明](https://github.com/TrillionniumFoundation/hepta-runtime/blob/106c4a8f63918bafd2018ba2ae5af1f9f1931956/docs/HIA_CATALOG_SYNCHRONIZATION.md) | 精确历史 e2f 目录与主仓冻结合同相同；当前目录、历史 owner 与 C703 合同分别保留。 | 保留历史合同不表示当前 live worker 已升级，也不自动赋予新的观察或执行权限。 |

[固定主仓入口](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/8a71409833de700492cef0db8b4669639560c5b6/research/hcsn/README_ZH.md)中的 FBSDE 判断仍以首达、reset、完整状态和物理时钟为设计约束。现有分析和执行结果支持明确子问题中的解析结构复用；本轮没有得到“预设处处有解析解的耦合 FBSDE 可替换全部 HCSN 并全面提升”的证据。

## 3. 去重与规范来源

以关键词路径及已读来源中的非空 blob 为起点，对全部公开默认分支树比较，得到 **12 组跨公开仓相同 blob**。多数是编译版本日志、失败回执、约束模板或冻结接口；逐项关系见 [DUPLICATE_BLOB_RELATIONS.json](DUPLICATE_BLOB_RELATIONS.json)，不能把组数视作 12 套重复 HCSN 模型。

可直接复用的明确原语是 `Hepta/examples/hia_f32_patch/patch_f32.hepta` 与主仓 `tools/hcsn/numeric_belief_native_20261231/patch_f32.hepta`，两者均为 Git blob `ffbf86958de3f7449de1639cd8c1e34faaa4967b`。前者说明通用位写入合同，后者保留其实际 HCSN 集成依赖；继续维护固定来源引用与版本关系，保留原实验的字节绑定。当前未识别出可直接删除的重复活跃 HCSN 模块。

## 4. 时间边界与未覆盖内容

结束复核时公开主仓与 HeptaTorch 的 head 已推进，具体提交见 [REF_DRIFT.json](REF_DRIFT.json)。本快照继续绑定最初读取的 head，没有把后续提交混入相同覆盖数字。主任务后续发布及当前 blocker 状态由主仓新的统一入口维护。

历史 37 仓清点、历史 273 命名分支审阅、固定 `8774→7ef` 主仓增量和本次公开默认分支快照是不同范围。旧 37 仓原始基线未恢复，本文没有伪造仓库集合变化或逐仓内容差分。本轮未重新清点所有非默认分支，也未逐行审阅 398,478 个文件或重做全部证明。Git submodule 的目标仓内容不由所在仓的树对象自动覆盖。
