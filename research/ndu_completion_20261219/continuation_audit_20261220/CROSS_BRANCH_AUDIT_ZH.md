# 当前研究线增量与合并审计：恢复后版本

本文件在本地重连后重新编写，依据保留的完整 GitHub compare 工具结果、已发布原件和新的独立复核。不是已丢失未发布文件的原始字节。当前合并代码快照为 `da3f05d402d6946f52cc1aab73c442e5a0a50633`；恢复后工作树来自已发布 `0e7efa3b065d373d460e8558f753dafd0a2a0b27`。

## 分支范围

| 来源 | 固定头 | 相对共同 aa7b639 基础 | 完整差异 |
| --- | --- | --- | --- |
| resource-control | `418d6e149c23e4d99451ead49f12bc4f2adc72cc` | ahead 42 / behind 0 | 343 路径：338 新增、5 修改；树中 13,632 文件 |
| adaptive-generation | `5030a5af496ca1e9207ce6feb2ac2e4d1d1222e0` | ahead 45 / behind 0 | 502 路径：498 新增、4 修改；树中 13,792 文件 |

两组变化路径无重叠，主代理已保留各自历史正常合并。两次 GitHub compare 的文件列表都触及 300 上限，完整路径数来自实际 Git diff，不能用 API 返回量代替全量。观察过 498 个名称含 NDU 的远程 refs，不等于阅读了所有分支。源身份及提交清单见 [CROSS_BRANCH_AUDIT.json](CROSS_BRANCH_AUDIT.json)。

resource 所有变更都在研究目录，没有 Rust 改动。与本轮评分提交 d3a255a 唯一重叠的 `RESOURCE_QP_RESULTS.json`，全部 33 案例、2112 gap 检查和源码身份相同，仅耗时不同。旧 canonical 结果及回执保留，本轮结果移至 `sealed_evaluation_20261220/results/RESOURCE_QP_RESULTS.json`。

## 旧评分已完成，本轮属于独立再现

adaptive 的 `online_scoring_followup_20261219` 已在 ET 12 月 19 日 23:00 实际执行同一旧 128-call online 评分和独立逐例复核。因此本轮评分不得称全项目首次闭合；它是原件恢复后的独立再现。本轮又核对 23 个离线策略，确认 11 个 known-projected 家族逐样本质量与零调用 copy 一致。这个旧输出集合的结论不能扩展到下述后续方法。

## 已有实际生成和训练进度

| 工作 | 已保存的实际结果 | 范围 |
| --- | --- | --- |
| 有限条件生成训练与新增 48 上下文 | 6 名新参与者；主 CE 相对 NLL +0.0016776562，参与者 3 增 3 减，实际抽样缺字率略低 | 有限生成器；本审计未重算其全部分数，不是全模态神经训练 |
| constrained generation v2 | Colab T4 96 次 raw 生成，96 / 96 mask 完成；test 子组缺字率 0.0577049380，整句正确 0 | 固定 Qwen 权重、每输入一次调用、已复用开发 cohort |
| guided generation v3 | Colab T4 288 次三臂调用；test 子组 initial / NLL / NDU 缺字率 0.1613920189 / 0.1834981909 / 0.2032154528 | 有限 order-2 guide 近似引导；不是精确 Qwen Doob 变换，整句正确全为 0 |
| resource 低秩头 CPU 检查 | 真实 Colab CPU exit 0、原件收回并 release；人工张量梯度和 autocast 检查 | 基础模型加载与 GPU tensor 调用为 0，不替代真实训练 checkpoint |
| v4 rank-4 神经输出头 | 训练 / 四臂评价协议已冻结，T4 分配和绑定已确认 | 56 更新、256 训练轨迹、384 评价是计划，尚无合格 checkpoint |

v2 / v3 保留源码、PLAN、原始 token / bytes、模型及 tokenizer 身份、独立核对和成功收回 / release 回执。v3 共 20,079 input 和 2,804 output tokens。细化评分方案在 dispatch 后、读取新输出前固定，称 pre-read；固定臂顺序的墙钟差不构成随机化加速证据。复用 cohort 的标签不能继续承担新方法的独立封存测试。

resource 还已有另一条 192-call initial / refine 候选：完整 ASCII adapter、processor preflight、token evidence、artifact store、critic 和 online 流程均存在。旧 `d6aa1f7` 因 no-normalizer 前提错误零调用失败，`3689bff` 修正 exact NFC，`05ddb14` 冻结 v3，实际 corrected CPU gate 仍 pending。它与 adaptive guided v3 是不同路径的版本；应明确新实验要回答何种条件 refinement 问题，避免重复已有 96-call admission。

## v4 的未决状态不能改写

原请求 `ndu-adapter-train-cbdf-20261219-v4` 为 `RECONCILIATION_REQUIRED`；提交观察到 `DISPATCH_LEDGER_INVALID`。合格轨迹 / checkpoint 为零，而实际历史执行、成本和释放仍 unknown 或未确认。正式 observer 的 `FIXED_RUNTIME_NOT_FOUND` 在安装契约中指 endpoint 匹配数不等于一，不能推出零个匹配、已释放或从未执行。collector 的 future-launch fence 不证明历史无效果或当前 quiescence。第二阶段未物化、未申请资源；应继续核对原身份，不能换 key 隐藏未知效果。

## 递归效用与 HIA 已有的证据

adaptive 的 conditional bridge 包含一般递归 NDU、Merton 资源、状态误差和训练梯度推导。离散模块给出隐式二元事件算子、单调性条件、硬预算候选 Bellman、局部伴随及“唯一但不单调”等反例；资格对象是合成数值候选与穷举有限策略。连续模块在明确有界、Lipschitz、单调、稳定、经典解条件下连接 Bernoulli Euler 与连续递归方程，6 个固定策略 Fourier 实例通过。固定候选跳跃与 Euler 小步不是同一模型，值收敛不自动给出神经梯度收敛。本审计没有宣称逐行重新证明全部正文。

HIA 新本地恢复资格保留 376 次真实 ABI 调用、376 个不同输入、mismatch 0。结果为 759,902 bytes，SHA-256 `c240b43bae8f24f8f979a592ad612d5813854243d91bf5e86b94ac979f53b691`。恢复后本审计再次逐项用 Python 任意精度整数、位拆分和独立排序式检查记录，mismatch 0；未加载库、未增加 native 调用。110 例含大于 `2^53` 的参数，均保留整数精度。见 [INDEPENDENT_HIA_RECORD_REVIEW.json](INDEPENDENT_HIA_RECORD_REVIEW.json)。

新的本地运行没有恢复丢失的旧本地原件，没有关闭远端第八页 measurements 的 `HIA_OPERATION_UNKNOWN`。选择核只覆盖声明的量化价值、mask 和费用上界，不证明 critic 准确、encoder 充分、媒体质量或性能加速。

## 原生接口与最后测试门

7 个 Rust 变化是实际库的 opt-in 接口：infer-core 的 durable control / local candidate completion；worker-host 的 model worker / generation / local candidate；以及 generation execution 和 local candidate tests。它把已观测候选、完成态来源、模型 / 任务 / validator 与精确 bytes 绑定，在同一 owner journal 内 prepare / commit。本地完成函数没有 driver 参数。

默认 CLI、Agentd 和异步 AppServer 未切换；异步 native_record 的 stopping seam 仍需接通。16 KiB bytes 不代替大媒体 artifact 协议。host 必须让停止价值对应现有候选，而不是未来重新生成分布。

原新增 7 用例通过，但两 crate suite 是 285 run、281 passed、3 failed、1 timed out、1 skipped；后续隔离成功不等于整轮全绿，CLI 一次非 Completed 失败根因未排除。原 clippy / fmt 后未运行最终源测试。本轮已在原 Desktop 独立 checkout 核对最终 7 源码和 Cargo.lock 身份、Rust 1.96.0、nextest 0.9.137、缓存及 CLI 前置，并启动新的单线程、零重试 scoped suite：`1a2926f143d-774e-bbde`。以实际终态 / 日志为准，不提前填成功。

新 main `e833fb60650dc4c79dd7c9b68e11ccc27fa62494` 较 2ac92f4 增 3 提交 / 9 文件，推进 typed Unix unclaimed V2 grants、精确绑定、non-consuming acquisition 和 Reader 持久恢复测试。本轮未执行该主线新测试。未来整合必须统一 feature、capture、local candidate 的容量预留，不用旧 helper 覆盖新规则；S32 已有 827,123 个 F32 参数的微型四模态重建实训，包含 adapter / flow / policy 和四个输出头。后续实质工作是普通产品 composition、质量合格的多模态共享状态生成及原始递归 NDU 联合参数训练，而非从未进行过四模态训练。

## 最终研究源测试的后续终态

本轮新 scoped suite 已完整通过：285 run、285 passed、1 skipped，源码与 Cargo.lock 前后身份不变，六页日志已完整收齐。此结果更新前文“运行中”的历史描述，且不覆盖后续 main e833 合并。见 [NATIVE_FINAL_SOURCE_GATE_ZH.md](NATIVE_FINAL_SOURCE_GATE_ZH.md)。
