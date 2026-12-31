# 全仓审计快照到发布基线的有界差量审阅

## 1. 结论

全仓盘点固定于 **8de88fd39f823b7707b6906dbe7892b8855b20dd**。发布基线 **c6638a0f5c1438fca7316b7ab20d50e26e0f0961** 相对该快照增加 **6 个提交、35 个文件、2,869 行**，没有修改、删除或重命名原有文件；35 项全部位于 research/wsp_checkpoint_bridge_20261229_c072/。这批变化中有一项与 HCSN 直接编辑相关的真实理论增量，不能笼统归为“无关归档”：真实图像 sigmoid 与语音 tanh 解码器，在固定上游特征和明确预激活约束下，保留原 MSE 的末层凸优化子问题已有证明及源码绑定。[比较来源](https://github.com/TrillionniumFoundation/hepta-private-ci/compare/8de88fd39f823b7707b6906dbe7892b8855b20dd...c6638a0f5c1438fca7316b7ab20d50e26e0f0961)

该增量没有新增实际模型前向、求解器运行、权重编辑或质量实验，不能证明现有 checkpoint 可行、闭式最优解存在、全模型训练可被无梯度编辑取代，或 HCSN 已超过 Transformer/SNN。原审计的主要否定边界仍成立，但“已有固定特征凸子问题”的描述应补充这个真实非线性解码器的条件结果。[理论正文](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/c6638a0f5c1438fca7316b7ab20d50e26e0f0961/research/wsp_checkpoint_bridge_20261229_c072/NDU_ACTUAL_DECODER_CONVEX_REGION_ZH.md)、[独立审查](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/c6638a0f5c1438fca7316b7ab20d50e26e0f0961/research/wsp_checkpoint_bridge_20261229_c072/NDU_ACTUAL_DECODER_CONVEX_REGION_INDEPENDENT_REVIEW_ZH.md)

本次另外读取一次 main 分支，仍为 **c6638a0f5c1438fca7316b7ab20d50e26e0f0961**，故从发布基线到这次观察到的 main 没有第二段差量。本报告不继续追逐活跃分支。审阅记录时间为 **2026-12-30 03:06:06 America/New_York（08:06:06 UTC）**；该时间是本次记录时间，不是提交时间。

## 2. 固定身份、完整性与统计口径

| 对象 | 固定身份/结果 |
| --- | --- |
| 全仓元数据快照提交 | 8de88fd39f823b7707b6906dbe7892b8855b20dd |
| 快照根 tree | 977c81d6b1f66717767f2c4cbc41b0ed875a9970 |
| 发布基线及本次读取的 main | c6638a0f5c1438fca7316b7ab20d50e26e0f0961 |
| 发布基线根 tree | 55ffa9adf5be0b431241e5fbb0647f6bc4c79968 |
| compare 的 merge base | 8de88fd39f823b7707b6906dbe7892b8855b20dd |
| compare 关系 | ahead 6，behind 0，total_commits 6 |
| 变更状态 | added 35；modified/deleted/renamed 均 0 |
| 文件类型 | Markdown 6；Python 2；JSON 27 |
| 文本差量 | additions 2,869；deletions 0 |
| 返回内容完整性 | 35/35 文件均有 patch；逐文件新增 patch 行数与 additions 相等 |

GitHub compare 返回的共同祖先正是快照提交，故本次比较是该祖先到发布基线的净文件变化，没有分叉语义歧义。返回文件仅 35 项；本报告逐项核对全部路径、状态和 patch 新增行数，并在第 7 节列出完整路径及 Git blob 身份。未把 compare 的提交分页数当作全树条目数。[比较来源](https://github.com/TrillionniumFoundation/hepta-private-ci/compare/8de88fd39f823b7707b6906dbe7892b8855b20dd...c6638a0f5c1438fca7316b7ab20d50e26e0f0961)

**35,233 条树记录、4,682 个 tree、30,551 个 blob、623,107,288 字节仍且仅属于 8de88fd… 全仓快照。** 本次没有重新获取 c663… 的完整递归树，不以“旧计数加 35”宣称新 main 的全仓计数，也不把这次差量审阅算成第二次全仓逐内容审计。原报告的 53 份专项来源是原审阅范围；本次额外阅读另记于本文，不追改其数量。[原审计](REPOSITORY_AUDIT.zh.md)、[固定树清单](audit/FULL_TREE_MANIFEST.json)

六个提交如下：

| 提交 | 标题 |
| --- | --- |
| [084464132d52](https://github.com/TrillionniumFoundation/hepta-private-ci/commit/084464132d520f8b4238dbd37ccaa1e20c3518fc) | research(wsp): prove convex last-layer domains for actual HCSN decoders |
| [3240fc8204b3](https://github.com/TrillionniumFoundation/hepta-private-ci/commit/3240fc8204b3120baf96f6ddb7ee1e1b5caf1fe3) | evidence(wsp): preserve the executed receipt projection source |
| [d1ef648e300f](https://github.com/TrillionniumFoundation/hepta-private-ci/commit/d1ef648e300fc578cdd9ca7398d6797703b5080e) | evidence(wsp): declare exact delivery projection inputs |
| [e891832b83fb](https://github.com/TrillionniumFoundation/hepta-private-ci/commit/e891832b83fb408a25644845d28c043ffc348142) | evidence(wsp): add reviewed no-future projection replay source |
| [1166f6994988](https://github.com/TrillionniumFoundation/hepta-private-ci/commit/1166f6994988c2391ede5d5d4e76389664929bac) | evidence(wsp): bind actual receipt projections without altering scientific originals |
| [c6638a0f5c14](https://github.com/TrillionniumFoundation/hepta-private-ci/commit/c6638a0f5c1438fca7316b7ab20d50e26e0f0961) | Merge pull request #8872 from TrillionniumFoundation/codex/wsp-c072-evidence-20261229 |

## 3. 对 HCSN、PFT、HIA 主结论的影响

| 领域 | 本差量观察 | 对结论的影响 |
| --- | --- | --- |
| HCSN 动力学、首达/reset、完整分布状态、解析 resolvent | 没有修改 tools/hcsn、codex-rs 或原数值实现；只增加研究目录内容 | 原功能与已有局限不因该合并改变；不能计作新的动力学实现 |
| 本轮三个数值模块的复用依赖 | 三个依赖路径均不在变化清单中 | kernel.py、rollover oracle.py、theta memory.py 在这个差量内未变；主代理另已核对 blob 相同 |
| 固定特征直接编辑 | 增加真实 sigmoid/tanh 解码器末层的凸域证明和六件固定源绑定 | 应补充“保留原非线性输出及 MSE 的条件凸子问题”，避免将已有方法仅限于线性读出 |
| PFT 的识别条件 | 没有修改 PFT 实现、观测合同、秩/gauge/零空间结论或既有留出结果 | 编辑器知识仍不能代替隐藏特征、目标和观测；未建立未知 backbone 的唯一权重 |
| HIA 执行、费用与闭环资格 | 新增历史回执的交付投影，没有新增 HIA/ABI/RPC 调用 | 不改变原报告对局部原语、host 计算和完整执行链的界限 |
| 质量与训练效率 | 理论及独立审查明确新增前向、求解、编辑、收益测量均为 0 | 没有新增超过基线的实验，也没有可据此宣布关闭的泛化/费用 blocker |
| CI、AGENTS、工作流约束 | 没有这类路径的修改 | 先前按 c663… 核对的规则与本差量不冲突 |

三个复用依赖的完整路径为：

- tools/hcsn/calibrated_operator_r11_20261031/numerics/kernel.py
- tools/hcsn/rollover_oracle_20261228/oracle.py
- tools/hcsn/theta_memory_20261229/memory.py

以上“未修改”由全部 35 个变化路径直接支持；并非对这些源码新增一次运行证明。理论及执行范围依据[新增正文](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/c6638a0f5c1438fca7316b7ab20d50e26e0f0961/research/wsp_checkpoint_bridge_20261229_c072/NDU_ACTUAL_DECODER_CONVEX_REGION_ZH.md)、[绑定清单](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/c6638a0f5c1438fca7316b7ab20d50e26e0f0961/research/wsp_checkpoint_bridge_20261229_c072/NDU_DECODER_SOURCE_BINDINGS.json)、[交付结果](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/c6638a0f5c1438fca7316b7ab20d50e26e0f0961/research/wsp_checkpoint_bridge_20261229_c072/delivery_projection_evidence/RESULT.json)。

## 4. 相关理论的实际内容与复核

### 4.1 与真实模型连接的对象

新增证明绑定源提交 82655405824dbd8bd56d55fd86ae0d11ae35d849 的六份既有源码。本次额外只读取得其中四份直接决定模型、损失和 profile 的固定源码，返回 Git blob SHA 均与新增绑定清单相同：

| 固定来源 | Git blob SHA | 本次核对 |
| --- | --- | --- |
| [image_models.py](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/82655405824dbd8bd56d55fd86ae0d11ae35d849/research/ndu_portfolio_continuation_20261229/natural_inputs/global_ndu_training_round_v1/sources/science_repo/research/ndu_portfolio_continuation_20261229/natural_inputs/image_reconstruction/image_models.py) | 671fca8e26ddc4e5ae9014d182faf06897263afb | 与清单一致 |
| [speech_models.py](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/82655405824dbd8bd56d55fd86ae0d11ae35d849/research/ndu_portfolio_continuation_20261229/natural_inputs/global_ndu_training_round_v1/sources/science_repo/research/ndu_portfolio_continuation_20261229/natural_inputs/speech_reconstruction/speech_models.py) | f0593b8691ac9f19da48be929e42623066272914 | 与清单一致 |
| [training_models.py](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/82655405824dbd8bd56d55fd86ae0d11ae35d849/research/ndu_portfolio_continuation_20261229/natural_inputs/global_ndu_training_round_v1/sources/science_repo/research/ndu_portfolio_continuation_20261229/natural_inputs/global_ndu_training_round_v1/training_models.py) | 77a119db5359172231959ec154464404a806fa60 | 与清单一致 |
| [training_law.py](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/82655405824dbd8bd56d55fd86ae0d11ae35d849/research/ndu_portfolio_continuation_20261229/natural_inputs/global_ndu_training_round_v1/sources/science_repo/research/ndu_portfolio_continuation_20261229/natural_inputs/global_ndu_training_round_v1/training_law.py) | 67482e7c0fa2e59d43c9f976e9ff8fb27e6fb3f6 | 与清单一致 |

本次读取确认：图像与语音 HCSN 均将两层 boundary/ready 状态拼为 128 维，decode 先计算 2 × latent − 1，然后经过 Linear(128,64)、tanh 和最终仿射层。图像最后接 sigmoid 输出 784 维；语音最后接 tanh 输出 4,096 维，使用最后有效帧状态并只对有效 PCM 前缀计算损失。因此“固定隐藏特征 h”必须包括中心化、第一 decoder 层及 tanh，不能只冻结输入 token 就认为条件满足。上述四份源码是读取验证，没有导入或执行模型。

终端量实际为图像 Y = −0.25 − MSE、语音 Y = −0.25 − 0.5 × MSE_valid。固定 training_law 使用 128 个原子、各概率 1/128；δ = 1、ρ = 0.02、λ = 0.005、β ∈ {0,0.1}。实际 profile 已满足旧门 βM ≤ 1（M = 4，最大 βM = 0.4），因此新的尖锐单调条件不能被用来改写这批实际训练失败的归因。[理论及独立源码审查](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/c6638a0f5c1438fca7316b7ab20d50e26e0f0961/research/wsp_checkpoint_bridge_20261229_c072/NDU_ACTUAL_DECODER_CONVEX_REGION_INDEPENDENT_REVIEW_ZH.md)

### 4.2 凸域证明的含义

对固定目标 t、s = sigmoid(z)，平方损失的二阶导为：

    f″(z) = 2s(1−s)[−3s² + 2(1+t)s − t]。

有限 z 下外因子为正，括号在两个实根之间非负。对所有 t ∈ [0,1] 同时成立的最大逐点凸区间为 s ∈ [1/3,2/3]，即 |z| ≤ log 2。

对 v = tanh(z)，相应二阶导为：

    g″(z) = 2(1−v²)[1−3v²+2tv]。

对所有 t ∈ [−1,1] 同时成立的最大逐点凸区间为 |v| ≤ 1/3，即 |z| ≤ (log 2)/2。各固定目标也有正文给出的更大逐点区间。这里的“最大”仅指逐点损失的区间，不声称刻画全部多输出加权损失的最大凸参数区域。[证明](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/c6638a0f5c1438fca7316b7ab20d50e26e0f0961/research/wsp_checkpoint_bridge_20261229_c072/NDU_ACTUAL_DECODER_CONVEX_REGION_ZH.md)

冻结 h、目标、有效长度、mask、概率、成本及 profile 后，最终预激活 z = Wh + b 对有效 W、b 仿射。预激活区间对应线性不等式；与事先声明的非空紧凸预算 C 相交，得到候选域 D。仍须另证 D 非空。域内 MSE 凸，故各 Y_i 凹。固定分布 NDU 的 F 对 Y 凹且在实际盒域逐坐标不减，才可推出 F(Y(θ)) 对 θ 凹；单说“两次凹函数复合”不够。实际隐式标量函数严格递增，使最大化 F 与最大化原 U 的解集合相同，正文没有将 U 自身凹性当成已证事实。

本次对上述二阶导符号、仿射约束、复合凹性所需单调条件和父模型比较的方向进行了文本数学复核，未发现需要改正的方向或范围错误。这是读取与复核，**没有新增求解器资格或数值实验**。新增独立审查也明确保留了相同前提与范围。[独立审查](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/c6638a0f5c1438fca7316b7ab20d50e26e0f0961/research/wsp_checkpoint_bridge_20261229_c072/NDU_ACTUAL_DECODER_CONVEX_REGION_INDEPENDENT_REVIEW_ZH.md)

### 4.3 应修正的事实表述

建议在当前状态说明中加入以下事实：

> 截至 c6638a0…，除已知固定特征的线性读出/PFT 子问题外，仓库已证明真实 HCSN 图像 sigmoid 与语音 tanh 解码器的最后仿射层，在固定上游状态和明确预激活 slab 内，可保留原重建 MSE，并与固定分布 NDU 组成凸优化子问题。该结果已有固定源码绑定；尚未验证实际父 checkpoint 可行、预算交集非空、求解器输出、留出收益或总费用优势。

原审计“固定特征凸子问题可解”的概括不与新证明冲突，但信息不完整；本报告补齐它，不把这个先于本轮新代码发布的已有结果计作本轮首创。也不得将差量表述为“只有不相关证据整理”。

以下 blocker 仍然存在，不能由定理存在性或归档回执代替：

1. 实际父 checkpoint 是否位于 D，实际预算/保护约束与 D 是否有非空交集。
2. 隐藏状态、权重、目标、mask、代际身份是否精确匹配，有限精度是否保留已声明约束。
3. 实际求解与成本；该稿没有新的 SOCP 表示、闭式最优解或免迭代算法。
4. 未暴露确认集的收益及同支持、同质量的总成本比较；固定训练集最优值比较不保证泛化。
5. 编辑 encoder、boundary/reset/ready、context head、第一 decoder 层或两个 LoRA 因子时，不能直接复用固定 h 的凸性结论。
6. 将实际完整编辑与推理链交给 HIA 的执行资格、buffer/循环和费用；本差量没有新增此类运行。

“父模型不劣”仅在父参数本来属于 D 时，可对同一固定训练目标的精确最优解成立；强行投影到 D 不自动保持原目标。对 sigmoid/tanh 目标做 logit/arctanh 再线性最小二乘会改变原问题，不可冒充这一定理的闭式解。[正文第 4、5 节](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/c6638a0f5c1438fca7316b7ab20d50e26e0f0961/research/wsp_checkpoint_bridge_20261229_c072/NDU_ACTUAL_DECODER_CONVEX_REGION_ZH.md)

## 5. 其余 32 件新增材料的边界

除 3 件解码器理论/绑定材料外，其余 32 件是交付投影及其审查。其中 20 件为历史回执的独立投影，16 件仅在声明位置替换 17 个 launch_nonce 字段，4 件旧 RPC 回执改用严格白名单 schema。它们具有新的路径与身份，原源码、科学结果和历史 Git 对象没有被替换。[根审查](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/c6638a0f5c1438fca7316b7ab20d50e26e0f0961/research/wsp_checkpoint_bridge_20261229_c072/DELIVERY_PROJECTIONS_ROOT_REVIEW_ZH.md)、[投影说明](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/c6638a0f5c1438fca7316b7ab20d50e26e0f0961/research/wsp_checkpoint_bridge_20261229_c072/delivery_projection_evidence/README_ZH.md)

本次完整阅读两个投影版本的来源说明、实际 builder、结果、独立审查，并解析所有 27 个新增 JSON 的结构与范围字段。两个 Python 文件的差别由新增比较材料声明为删除唯一 future import；本次未重跑其 AST 核验或 builder。原 builder 的历史执行身份与未执行的 replay 版本应继续分开记账。[回放说明](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/c6638a0f5c1438fca7316b7ab20d50e26e0f0961/research/wsp_checkpoint_bridge_20261229_c072/delivery_projection_evidence/REPLAY_NO_FUTURE_ZH.md)、[比较材料](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/c6638a0f5c1438fca7316b7ab20d50e26e0f0961/research/wsp_checkpoint_bridge_20261229_c072/delivery_projection_evidence/REPLAY_NO_FUTURE_SOURCE_COMPARISON.json)

实际 RESULT 的状态为 PASS_DELIVERY_PROJECTION_ONLY，新增 native/RPC/model/scientific computations 均记为 0。新 RPC 投影明确 is_original_rpc_envelope = false、new_native_or_model_execution = false；patch/restore 保存的 behavior_evaluated 与 production_eligible 均为 false。因此这些新增文件不能计作新的训练、推理、权重行为评测或 HIA 成功实验。[结果](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/c6638a0f5c1438fca7316b7ab20d50e26e0f0961/research/wsp_checkpoint_bridge_20261229_c072/delivery_projection_evidence/RESULT.json)、[交付投影独立审查](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/c6638a0f5c1438fca7316b7ab20d50e26e0f0961/research/wsp_checkpoint_bridge_20261229_c072/delivery_projection_evidence/INDEPENDENT_REVIEW_ZH.md)

本次没有读取被投影排除的原始 nonce，也没有执行历史原始 RPC；只审阅当前发布的投影与身份记录。

## 6. 对本轮交付的有界说明

本轮三个新数值模块和报告所在发布分支，与本文比较的两个固定 main 提交是不同对象。本文解决的是“全仓快照较发布 base 早”的审计口径缺口，不为新模块 CI、数值资格、合并状态或生产效果提供替代证据。

本报告只新增自身文件；未修改原全仓清单、原审计报告、历史结果、工作流或 GitHub 分支。此次 main 读取后不再循环刷新。若之后 main 又前进，应按新固定区间另记差量，不能悄悄把本文视作覆盖未来提交。本次范围不包含任何密码分析工作。

## 7. 全部 35 个变化路径

下表路径均相对于 **research/wsp_checkpoint_bridge_20261229_c072/**；每项状态均为 added、deletions 均为 0。链接固定到发布基线，不依赖之后 main 的变化。Git blob SHA 为 compare 返回的文件对象身份；本次只对第 4.1 节列出的四件额外固定源码另做返回 SHA 与清单比对，没有把这种比较描述成全差量的独立字节摘要重算。

| 序号 | 相对路径 | Git blob SHA | 新增行 |
| --- | --- | --- | ---: |
| 1 | [DELIVERY_PROJECTIONS_ROOT_REVIEW_ZH.md](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/c6638a0f5c1438fca7316b7ab20d50e26e0f0961/research/wsp_checkpoint_bridge_20261229_c072/DELIVERY_PROJECTIONS_ROOT_REVIEW_ZH.md) | bdf7a0a44ce7935f6b4f3c31508e942fab8a28e2 | 13 |
| 2 | [NDU_ACTUAL_DECODER_CONVEX_REGION_INDEPENDENT_REVIEW_ZH.md](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/c6638a0f5c1438fca7316b7ab20d50e26e0f0961/research/wsp_checkpoint_bridge_20261229_c072/NDU_ACTUAL_DECODER_CONVEX_REGION_INDEPENDENT_REVIEW_ZH.md) | 048cb35bc61894293cc4beab2c90cfa5f0f8a25c | 53 |
| 3 | [NDU_ACTUAL_DECODER_CONVEX_REGION_ZH.md](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/c6638a0f5c1438fca7316b7ab20d50e26e0f0961/research/wsp_checkpoint_bridge_20261229_c072/NDU_ACTUAL_DECODER_CONVEX_REGION_ZH.md) | b3083bfad6b1954ce9d0c77526e5740cb694058b | 120 |
| 4 | [NDU_DECODER_SOURCE_BINDINGS.json](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/c6638a0f5c1438fca7316b7ab20d50e26e0f0961/research/wsp_checkpoint_bridge_20261229_c072/NDU_DECODER_SOURCE_BINDINGS.json) | 468ea4dd48c837ef2b8d35658aab5c760efcadd3 | 64 |
| 5 | [delivery_projection_evidence/INDEPENDENT_REVIEW_ZH.md](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/c6638a0f5c1438fca7316b7ab20d50e26e0f0961/research/wsp_checkpoint_bridge_20261229_c072/delivery_projection_evidence/INDEPENDENT_REVIEW_ZH.md) | 790f4234259133f211853d3cc7ae614fb4e24ee2 | 31 |
| 6 | [delivery_projection_evidence/INPUTS.declared.json](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/c6638a0f5c1438fca7316b7ab20d50e26e0f0961/research/wsp_checkpoint_bridge_20261229_c072/delivery_projection_evidence/INPUTS.declared.json) | 7fe7ce164320b25aa95102d875448863fcee757b | 243 |
| 7 | [delivery_projection_evidence/MANIFEST.json](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/c6638a0f5c1438fca7316b7ab20d50e26e0f0961/research/wsp_checkpoint_bridge_20261229_c072/delivery_projection_evidence/MANIFEST.json) | 1ec13031520d76129d9108d1474809e514c9475a | 133 |
| 8 | [delivery_projection_evidence/MAPPINGS.json](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/c6638a0f5c1438fca7316b7ab20d50e26e0f0961/research/wsp_checkpoint_bridge_20261229_c072/delivery_projection_evidence/MAPPINGS.json) | fe858d0122e969fc8aeaee94995ffac0efafccaf | 298 |
| 9 | [delivery_projection_evidence/PUBLICATION_BINDING.json](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/c6638a0f5c1438fca7316b7ab20d50e26e0f0961/research/wsp_checkpoint_bridge_20261229_c072/delivery_projection_evidence/PUBLICATION_BINDING.json) | e547fc8aac96fa1a0e2d4add25b2e5f1ef51a34f | 162 |
| 10 | [delivery_projection_evidence/README_ZH.md](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/c6638a0f5c1438fca7316b7ab20d50e26e0f0961/research/wsp_checkpoint_bridge_20261229_c072/delivery_projection_evidence/README_ZH.md) | 51a76754bc7cc0ef1961877b528f6aa51759c8f9 | 21 |
| 11 | [delivery_projection_evidence/REPLAY_NO_FUTURE_SOURCE_COMPARISON.json](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/c6638a0f5c1438fca7316b7ab20d50e26e0f0961/research/wsp_checkpoint_bridge_20261229_c072/delivery_projection_evidence/REPLAY_NO_FUTURE_SOURCE_COMPARISON.json) | c9f8e6e3ff4360e2f626f65aa56bdfdea44422c2 | 22 |
| 12 | [delivery_projection_evidence/REPLAY_NO_FUTURE_ZH.md](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/c6638a0f5c1438fca7316b7ab20d50e26e0f0961/research/wsp_checkpoint_bridge_20261229_c072/delivery_projection_evidence/REPLAY_NO_FUTURE_ZH.md) | d9d3e02eeb9a96f93fd1cacbd7c6bc163cd54e71 | 9 |
| 13 | [delivery_projection_evidence/RESULT.json](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/c6638a0f5c1438fca7316b7ab20d50e26e0f0961/research/wsp_checkpoint_bridge_20261229_c072/delivery_projection_evidence/RESULT.json) | 0fd829972d027d4ae5c17f81ac79dbbcc3288b5b | 142 |
| 14 | [delivery_projection_evidence/build_projections.py](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/c6638a0f5c1438fca7316b7ab20d50e26e0f0961/research/wsp_checkpoint_bridge_20261229_c072/delivery_projection_evidence/build_projections.py) | c63dbc6abd8f9f3cd97ad524b6a92ec41b22ea84 | 262 |
| 15 | [delivery_projection_evidence/build_projections_replay_no_future.py](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/c6638a0f5c1438fca7316b7ab20d50e26e0f0961/research/wsp_checkpoint_bridge_20261229_c072/delivery_projection_evidence/build_projections_replay_no_future.py) | 387a27d523a68c258dbbedd3faf191e11bcaeae2 | 261 |
| 16 | [delivery_projection_evidence/outputs/hepta-private-ci/research/wsp_checkpoint_bridge_20261229_c072/checkpoint_ablation/BINDING_EXECUTION_RECEIPTS.public.json](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/c6638a0f5c1438fca7316b7ab20d50e26e0f0961/research/wsp_checkpoint_bridge_20261229_c072/delivery_projection_evidence/outputs/hepta-private-ci/research/wsp_checkpoint_bridge_20261229_c072/checkpoint_ablation/BINDING_EXECUTION_RECEIPTS.public.json) | 9cf5a06426a90b2e92ba43e4553e2ad28ba468f3 | 76 |
| 17 | [delivery_projection_evidence/outputs/hepta-private-ci/research/wsp_checkpoint_bridge_20261229_c072/checkpoint_ablation/EXECUTION_RECEIPT.public.json](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/c6638a0f5c1438fca7316b7ab20d50e26e0f0961/research/wsp_checkpoint_bridge_20261229_c072/delivery_projection_evidence/outputs/hepta-private-ci/research/wsp_checkpoint_bridge_20261229_c072/checkpoint_ablation/EXECUTION_RECEIPT.public.json) | e37621bad669b4963f54af5b268b2e7a8a47db35 | 37 |
| 18 | [delivery_projection_evidence/outputs/hepta-private-ci/research/wsp_checkpoint_bridge_20261229_c072/checkpoint_ablation/failures/BINDING_V1_FAILURE.public.json](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/c6638a0f5c1438fca7316b7ab20d50e26e0f0961/research/wsp_checkpoint_bridge_20261229_c072/delivery_projection_evidence/outputs/hepta-private-ci/research/wsp_checkpoint_bridge_20261229_c072/checkpoint_ablation/failures/BINDING_V1_FAILURE.public.json) | 89fb71b8bf896cd6f14e12ce0d8c11437ef0cab6 | 44 |
| 19 | [delivery_projection_evidence/outputs/hepta-private-ci/research/wsp_checkpoint_bridge_20261229_c072/checkpoint_ablation/full_parent_ball/EXECUTION_RECEIPT.public.json](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/c6638a0f5c1438fca7316b7ab20d50e26e0f0961/research/wsp_checkpoint_bridge_20261229_c072/delivery_projection_evidence/outputs/hepta-private-ci/research/wsp_checkpoint_bridge_20261229_c072/checkpoint_ablation/full_parent_ball/EXECUTION_RECEIPT.public.json) | b9e6ad29a77a189d4422f13072bf19463c7b57b2 | 37 |
| 20 | [delivery_projection_evidence/outputs/hepta-private-ci/research/wsp_checkpoint_bridge_20261229_c072/full_layer_reachability/EXECUTION.public.json](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/c6638a0f5c1438fca7316b7ab20d50e26e0f0961/research/wsp_checkpoint_bridge_20261229_c072/delivery_projection_evidence/outputs/hepta-private-ci/research/wsp_checkpoint_bridge_20261229_c072/full_layer_reachability/EXECUTION.public.json) | 430e880592878352f1a2d4839b73d6db4a01c139 | 59 |
| 21 | [delivery_projection_evidence/outputs/hepta-private-ci/research/wsp_checkpoint_bridge_20261229_c072/linear_capacity_diagnostic/EXECUTION.public.json](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/c6638a0f5c1438fca7316b7ab20d50e26e0f0961/research/wsp_checkpoint_bridge_20261229_c072/delivery_projection_evidence/outputs/hepta-private-ci/research/wsp_checkpoint_bridge_20261229_c072/linear_capacity_diagnostic/EXECUTION.public.json) | 4e96e16375145b2ebafefb0e303477de0e537bf7 | 66 |
| 22 | [delivery_projection_evidence/outputs/hepta-private-ci/research/wsp_checkpoint_bridge_20261229_c072/native_cached_price/EXECUTION.public.json](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/c6638a0f5c1438fca7316b7ab20d50e26e0f0961/research/wsp_checkpoint_bridge_20261229_c072/delivery_projection_evidence/outputs/hepta-private-ci/research/wsp_checkpoint_bridge_20261229_c072/native_cached_price/EXECUTION.public.json) | d69d034ea66221f579c1f07c971e6015824b36f6 | 66 |
| 23 | [delivery_projection_evidence/outputs/hepta-private-ci/research/wsp_checkpoint_bridge_20261229_c072/native_cached_price/PREFLIGHT_EXECUTION.public.json](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/c6638a0f5c1438fca7316b7ab20d50e26e0f0961/research/wsp_checkpoint_bridge_20261229_c072/delivery_projection_evidence/outputs/hepta-private-ci/research/wsp_checkpoint_bridge_20261229_c072/native_cached_price/PREFLIGHT_EXECUTION.public.json) | 4807ab1f0305a6a2c8030008cb6d1fc2645c5860 | 52 |
| 24 | [delivery_projection_evidence/outputs/hepta-private-ci/research/wsp_checkpoint_bridge_20261229_c072/native_linux_checkpoint_artifact_chain/expected_bytes_negative.response.json](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/c6638a0f5c1438fca7316b7ab20d50e26e0f0961/research/wsp_checkpoint_bridge_20261229_c072/delivery_projection_evidence/outputs/hepta-private-ci/research/wsp_checkpoint_bridge_20261229_c072/native_linux_checkpoint_artifact_chain/expected_bytes_negative.response.json) | fcd831719c7882fcf1e63a588e53a0a29b173144 | 18 |
| 25 | [delivery_projection_evidence/outputs/hepta-private-ci/research/wsp_checkpoint_bridge_20261229_c072/native_linux_checkpoint_artifact_chain/initialize.response.json](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/c6638a0f5c1438fca7316b7ab20d50e26e0f0961/research/wsp_checkpoint_bridge_20261229_c072/delivery_projection_evidence/outputs/hepta-private-ci/research/wsp_checkpoint_bridge_20261229_c072/native_linux_checkpoint_artifact_chain/initialize.response.json) | 64d537eeecca0fe2e66862dcf9f14e102d453fec | 17 |
| 26 | [delivery_projection_evidence/outputs/hepta-private-ci/research/wsp_checkpoint_bridge_20261229_c072/native_linux_checkpoint_artifact_chain/native_patch.response.json](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/c6638a0f5c1438fca7316b7ab20d50e26e0f0961/research/wsp_checkpoint_bridge_20261229_c072/delivery_projection_evidence/outputs/hepta-private-ci/research/wsp_checkpoint_bridge_20261229_c072/native_linux_checkpoint_artifact_chain/native_patch.response.json) | a6edc532c5ee160f68a7a05571991001f6eb1e6e | 28 |
| 27 | [delivery_projection_evidence/outputs/hepta-private-ci/research/wsp_checkpoint_bridge_20261229_c072/native_linux_checkpoint_artifact_chain/native_restore.response.json](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/c6638a0f5c1438fca7316b7ab20d50e26e0f0961/research/wsp_checkpoint_bridge_20261229_c072/delivery_projection_evidence/outputs/hepta-private-ci/research/wsp_checkpoint_bridge_20261229_c072/native_linux_checkpoint_artifact_chain/native_restore.response.json) | 4bac27861da2e3110fb0e3fd377a950392abba14 | 28 |
| 28 | [delivery_projection_evidence/outputs/hepta-private-ci/research/wsp_checkpoint_bridge_20261229_c072/option_state_anova/EXECUTION.public.json](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/c6638a0f5c1438fca7316b7ab20d50e26e0f0961/research/wsp_checkpoint_bridge_20261229_c072/delivery_projection_evidence/outputs/hepta-private-ci/research/wsp_checkpoint_bridge_20261229_c072/option_state_anova/EXECUTION.public.json) | 74f2dc7d2d04fd329065f6dc9ed324f048b2e0cc | 69 |
| 29 | [delivery_projection_evidence/outputs/hepta-private-ci/research/wsp_checkpoint_bridge_20261229_c072/private_forward_payload_preparation/EXECUTION.public.json](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/c6638a0f5c1438fca7316b7ab20d50e26e0f0961/research/wsp_checkpoint_bridge_20261229_c072/delivery_projection_evidence/outputs/hepta-private-ci/research/wsp_checkpoint_bridge_20261229_c072/private_forward_payload_preparation/EXECUTION.public.json) | 79ef47b3ae7a14a998cd11ad07775a98e1b7542a | 70 |
| 30 | [delivery_projection_evidence/outputs/hepta-private-ci/research/wsp_checkpoint_bridge_20261229_c072/tokenizer_binding/EXECUTION.public.json](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/c6638a0f5c1438fca7316b7ab20d50e26e0f0961/research/wsp_checkpoint_bridge_20261229_c072/delivery_projection_evidence/outputs/hepta-private-ci/research/wsp_checkpoint_bridge_20261229_c072/tokenizer_binding/EXECUTION.public.json) | 8d64efada1f03efb76d830e7e75dfd7c30068d5c | 71 |
| 31 | [delivery_projection_evidence/outputs/hepta-private-ci/research/wsp_checkpoint_bridge_20261229_c072/tokenizer_binding/INVENTORY_EXECUTION.public.json](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/c6638a0f5c1438fca7316b7ab20d50e26e0f0961/research/wsp_checkpoint_bridge_20261229_c072/delivery_projection_evidence/outputs/hepta-private-ci/research/wsp_checkpoint_bridge_20261229_c072/tokenizer_binding/INVENTORY_EXECUTION.public.json) | f37563f7e58bc5a5ade4106131d2e9725fb2877a | 54 |
| 32 | [delivery_projection_evidence/outputs/hepta-private-ci/research/wsp_checkpoint_bridge_20261229_c072/tokenizer_binding/REFERENCE_INVENTORY_EXECUTION.public.json](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/c6638a0f5c1438fca7316b7ab20d50e26e0f0961/research/wsp_checkpoint_bridge_20261229_c072/delivery_projection_evidence/outputs/hepta-private-ci/research/wsp_checkpoint_bridge_20261229_c072/tokenizer_binding/REFERENCE_INVENTORY_EXECUTION.public.json) | fe01a9e4a636b5c5cec25d382f7eff11181b080d | 54 |
| 33 | [delivery_projection_evidence/outputs/hepta-private-ci/research/wsp_checkpoint_bridge_20261229_c072/tokenizer_binding/REPLAY_V1_FAILURE.public.json](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/c6638a0f5c1438fca7316b7ab20d50e26e0f0961/research/wsp_checkpoint_bridge_20261229_c072/delivery_projection_evidence/outputs/hepta-private-ci/research/wsp_checkpoint_bridge_20261229_c072/tokenizer_binding/REPLAY_V1_FAILURE.public.json) | b873c42ab1d0ecaf3d3f028b126aed5e2490b9ac | 60 |
| 34 | [delivery_projection_evidence/outputs/hepta-private-ci/research/wsp_checkpoint_bridge_20261229_c072/top4_support_reachability/EXECUTION.public.json](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/c6638a0f5c1438fca7316b7ab20d50e26e0f0961/research/wsp_checkpoint_bridge_20261229_c072/delivery_projection_evidence/outputs/hepta-private-ci/research/wsp_checkpoint_bridge_20261229_c072/top4_support_reachability/EXECUTION.public.json) | 0927b91054e4d78d6495d0818a0fc31c08f00a8e | 60 |
| 35 | [delivery_projection_evidence/outputs/hepta-private-ci/research/wsp_checkpoint_bridge_20261229_c072/weighted_full_layer_v2/EXECUTION.public.json](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/c6638a0f5c1438fca7316b7ab20d50e26e0f0961/research/wsp_checkpoint_bridge_20261229_c072/delivery_projection_evidence/outputs/hepta-private-ci/research/wsp_checkpoint_bridge_20261229_c072/weighted_full_layer_v2/EXECUTION.public.json) | e0792dc1ec28682efced3196e5442ba5517d9056 | 69 |

全部路径、状态与 patch 来源：[8de88fd… 到 c6638a0… 固定比较](https://github.com/TrillionniumFoundation/hepta-private-ci/compare/8de88fd39f823b7707b6906dbe7892b8855b20dd...c6638a0f5c1438fca7316b7ab20d50e26e0f0961)。

