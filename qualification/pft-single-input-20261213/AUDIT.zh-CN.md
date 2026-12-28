# PFT / Hepta Neuron 跨仓固定版本审计

审计身份：`/root/hepta_repo_audit`。会话日期：2026-12-13（America/New_York；对应 2026-12-14 UTC）。本文件供后续研究及独立复核使用。

## 1. 结论与证据等级

现有代码与实验已经支持受约束的读出反演、条件参数场构造、固定表示下充分统计合并、原生 Q24 算术和带身份绑定的候选交接。已有论文修订也包含完整参数更新的有限 AdamW 树实验。它们尚不支持“仅给初始 input 和最终 solution，就唯一直接恢复任意大模型全部权重”，也尚不支持“公网多节点训练已在同质量完整成本上优于现有方法”。这两个目标不能由已完成的读出层演示或档案重放替代。

本审计区分四种证据：

- **本会话直接读取**：固定 SHA 的源码、协议、原始 JSON/CSV、分支及 PR 状态。
- **本会话重新执行**：锚定头档案的 JavaScript 验证器；Mac 上三个已知模型文件的存在性、大小和 SHA-256。
- **归档报告**：过去实际运行的结果、原生 Rust 编译和云计算回执。本会话未全部重新执行这些历史计算。
- **审计判断或下一步验收**：从接口、结果和未完成条目推导出的缺口，不能算新实验结果。

这是沿相关源码、实验和跨仓依赖展开的审计，未逐行重读全部仓库历史或每个无关分支。`hepta-private-ci` 报告的仓库历史体积很大，本会话读取固定 HEAD 的相关树和文件，未全历史克隆。后续不能将此文件描述成“所有分支全历史已逐行审计”。

## 2. 固定源码与主干/研究分支边界

| 仓库及分支 | 固定提交 | 本次用途及状态 |
| --- | --- | --- |
| `hepta-private-ci/main` | `b49ecb2b7b88c95a855572b815bc514ac8413ca2` | 主干 NDU、PFT 候选、分片、CellHead 接口。tree 为 `790ce6fe9c3022ddaa2e5c78aab152a50d408bb3`。 |
| `hepta-private-ci/research/pft-anchored-head-20261210` | `b8cc0561807c4c3e4e98cadd1871edd2a89d6843` | 锚定读出、条件场、Q24、分片与缓存实验；本会话已物化并重新验证。 |
| `hepta-private-ci/qualification/pft-frozen-evidence-20261210-5757` | `734e74fd6ccf510ecfd82bbd47c28ff941e755a1` | [PR 8348](https://github.com/TrillionniumFoundation/hepta-private-ci/pull/8348) 观察时仍 open、未合并、behind。它补齐了归档输入打包和 Rust 锁文件；整体 CI 尚未通过。 |
| `hepta-private-ci/feat/pft-actual-readout-inverse-v7-20261126-8a32` | `97239878a7f239161a3e7ce0846456b9a621ef0e` | SmallHCSN 实际模型的可识别读出与不可识别反例。 |
| `hepta-private-ci/research/pft-registered-native-worker-c688d5e` | `c688d5ea615b79c19f07a4b0ff36df030c16cf1e` | 原生 worker 的运行、输入、评估、保留集身份绑定。不能据此推断已执行新的前向。 |
| `hepta-private-ci/research/decentralized-cell-learning-r16-20261213-f14e` | `4740b5d39213ee9e807586de92b5119c446a5e18` | 12 月 13 日纽约时间的新跨系统复核、精确残差证书；57 项义务中报告 16 项局部完成、41 项仍开放。 |
| `hepta-private-ci/research/wsp-20261213-r17` | `179744d7162a99509504be3cf490b7bb064a10fb` | 冻结表示上的直接编辑、匹配梯度基线、HIA 生成器、交易回放；另有独立 Colab 检查。 |
| `hepta-papers/main` | `0b0deb48727defd62aab2221b1f4b7396758a675` | 导航主干；不应因主干未含完整 `papers/LLM_theory` 就宣称论文或实验不存在。README 指向研究分支，NDU 材料已迁至独立 NDU 仓库。 |
| `hepta-papers/revision/pft-jmlr-field-20261211-5f46` | `df82092f0b28a920c3b2406ed936624dad94f1cc` | 最新发现的 12 月 11 日 PFT 修订，完整 blocker 表及新增理论/原生计算。 |
| `hepta-papers` 历史采集固定版本 | `8f67964b87d35f58ab2471caf88c5aebac16d7e7` | 原始 61 前缀与 24 guards、16 key/三措辞的 Pythia-70M 采集源码及模型身份。 |
| `heptatrader/main` | `ffec655e69c610e0c4af41c00e3565e84edeb940` | 生产基线版本。 |
| `heptatrader/research/wsp-live-audit-20261213-5177` | `c3195ff1d8d270d394423a8c2fc720ec67cae76d` | 最新同目标、收敛投影梯度与解析 trust-region 的对照，未修改生产模型。 |
| `Trillionnium-Chain/main` | `59bd6ae4223caff6695dc9cf2ee2cdcdc6df5e88` | Chain 主干基线。 |
| `Trillionnium-Chain/fix/chain-usefulness-mixture-current-20261209-0910` | `432b52fad4a1bfe62ea6240ee73312a57db88be6` | V2 分簇混合证据账本和 native panel 接口；不能当作主干已合并。 |

除 PR 8348 已直接读取 PR 状态外，本表记录分支身份和代码位置，不为未逐一查询的分支推断最终合并状态。研究分支结果与主干能力必须分开叙述。

## 3. 主干已经有什么

固定版本的关键源码与测试：

- [NDU_FBSDE_SPEC.md](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/b49ecb2b7b88c95a855572b815bc514ac8413ca2/docs/learning/NDU_FBSDE_SPEC.md)、[ALGORITHM_STATUS.md](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/b49ecb2b7b88c95a855572b815bc514ac8413ca2/docs/learning/ALGORITHM_STATUS.md)、[utility.ndu/STATUS.md](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/b49ecb2b7b88c95a855572b815bc514ac8413ca2/docs/modules/utility.ndu/STATUS.md)。
- [pft_boundary_candidate.rs](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/b49ecb2b7b88c95a855572b815bc514ac8413ca2/codex-rs/hepta-learning-artifacts/src/pft_boundary_candidate.rs) 与同目录 `pft_boundary_candidate_tests.rs`。
- 同目录 `pft_parameter_shards.rs`、`pft_parameter_shards_tests.rs`、`pft_parameter_shards_publication_tests.rs`、`pft_parameter_shard_storage.rs`、`pft_parameter_shard_storage_tests.rs`、`owner_pft_sidecars.rs`、`owner_pft_contract.rs`、`owner_service.rs`。
- [cell_head.rs](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/b49ecb2b7b88c95a855572b815bc514ac8413ca2/codex-rs/hepta-neuron/src/cell_head.rs)。本次读取的 Git blob SHA-1 为 `43e2259fd71a000c953cad69b85f024e506de1e3`。

NDU 文档明确区分训练参数场与推理传播。随机条件矩路径求的是 `Z Σ = B`，这里 Z 是价值过程的鞅敏感度，并不等于已经找到了原模型权重场。当前 utility 状态描述为确定性 NDU/偏好评估及随机数值构件，不能报告为生产级已学习 FBSDE。

PFT 候选交接绑定 request、training、runtime、graph、metrics、layout、batch、checkpoint、dataset、boundary 的摘要、代次、预算、owner 和参数数目。prepare 检查 2–16 owners、非零摘要、正参数数、`Converged` 终态、计数、证据/载荷上限及 manifest/lineage。它验证数据契约和来源绑定，不能替外部 worker 证明数值残差真实、参数可识别、或非线性模型输出正确。接入应复用这些 owner，不另造一套生产 owner。

## 4. 已完成的反演和锚定场工作

### 4.1 SmallHCSN：已完成受限精确反演与反例

[ACTUAL_MODEL_INVERSE.md](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/97239878a7f239161a3e7ce0846456b9a621ef0e/qualification/pft_six_experiments_20261125/actual_inverse_v7/ACTUAL_MODEL_INVERSE.md) 对实际 `original_model.py` 做了两种不同问题。

固定其余部分、只改两个读出坐标时，两个端点给出 `F_i(u,v)=F_i(0,0)-p_i u-v`，在 `p_1 != p_2` 下可用精确 Fraction 唯一反演。放开六个坐标而仅保留两个端点时存在四维歧义，非线性体变化还可由读出补偿。N=8 时另有 48 个被掩蔽的循环权重构成精确不可观测方向。这里的主体是 Markov generator/resolvent/QVI，不应改称为已求解任意 Brownian FBSDE 权重反问题。

QVI 的实根/控制域适定性与实际 56 步浮点二分的导数一致性是两个问题；有限差分检查曾失败，归档未识别到可归责的单一算子。不能把代数根唯一性升级为完整自动微分实现已通过。

### 4.2 Anchored-head：已存在完整有限输入实验，不必重做

源码根目录：[qualification/pft-anchored-head-20261210](https://github.com/TrillionniumFoundation/hepta-private-ci/tree/b8cc0561807c4c3e4e98cadd1871edd2a89d6843/qualification/pft-anchored-head-20261210)。重点文件为 `continuation/FIELD.zh-CN.md`、`THEORY.zh-CN.md`、`VALIDATION.zh-CN.md`、`EXTENDED.zh-CN.md`、`REPRODUCE.zh-CN.md` 和同目录脚本/JSON。

条件读出构造使用已观察的隐藏状态 h_i、目标增量 s_i 和 Lipschitz 常数，设 `f_j(h)=max_i[s_ij-L||h-h_i||_2]_+`，再由 `D(h)=f(h)h^T/||h||²` 给出条件矩阵。它是可显式求值的条件读出场；尚未证明它等于历史训练参数场、存在指定动态下的可达路径、或能恢复未观察的大模型权重。

| 已有结果 | 正确的范围 |
| --- | --- |
| Pythia-70M 的 8 题/33 前缀和 1B 的同题面板可构造 margin=3 的场 | 给定隐藏状态上的构造可行性；70M 与 1B 的最小常数分别约 0.461732、0.199578。 |
| 70M 的 16 key/61 前缀：原措辞 16/16；两组改写 0/32 | 高训练命中不能替代改写泛化。该场在改写前缀上 0/122 激活。 |
| 后续基于同 key 多措辞隐藏状态的条件策略：缓存 48/48 | 依赖分组/参考样本，不是单个新输入的冷启动推理。 |
| 序列记忆首轮 1792/2048；两头早接收 1920/2048；第二轮 2048/2048 | 64 个重排运行反复使用同 32 个不同改写 prompt，不能当作 2048 个独立新任务。 |
| 五个 Q24 头共 33,280 个有效权重；原始分片和原生分数一致 | 分片必须合并未截断的原始累加量，再做一次截断。分别截断后相加在 68,698 分数中有 34,072 个差一单位。 |
| 1/2/4/8/16 逻辑节点的版本化训练统计可重现输出 | 原浮点顺序与重排顺序仍有 1/33,280 权重相差一单位；固定顺序可重现，但不是跨机网络实验。 |
| 9-of-6 GF(257) 恢复通过全部 84 个六节点子集、拒绝 126 个五节点子集 | 已发布贡献的纠删恢复；不是隐私、共识或未提交计算的恢复。 |

负面例子也已保存：各 owner 的局部 winner 投票会漏掉联合 winner；只取本地 Lipschitz 上界会漏跨 owner 约束。继续研究应从这些真实失败延伸，而不是重复只含线性闭式解的 toy。

### 4.3 本会话重新验证的内容

已将固定 b8cc056 版本的根目录 23 文件及 continuation 116 文件，共 **139 文件**，物化到：

`/workspace/scratch/91d79eb05f70/pft_anchor/qualification/pft-anchored-head-20261210/`

逐一核对 Git blob SHA-1；清单在 `/workspace/scratch/91d79eb05f70/pft_anchor/FETCH_MANIFEST.json`。运行 `node verify.cjs` 的新输出为：

```json
{"source":"sha256:13458e3f0dd9c84d07a0fb1f81bd1a9e3817fe0188f16ea2af7b26b48586463e","files":115,"fixtureScores":260,"rawSplitScores":68698,"subsets":84,"negativeStates":5394,"deltaConstraints":1254,"reranFullModels":false}
```

这是新的档案一致性核验，**未重新跑完整模型**。

PR 8348 已报告 locked/offline Rust 原生 20 case、260 scores parity 通过，且加入 `Cargo.lock`。旧 README 的“尚未编译 Rust”不能继续原封不动列为未关闭项。与此同时，本会话读取到 Architecture required 成功、CI required 失败、多个 Bazel 平台失败、部分 Rust 检查 skipped；因此“整个 PR 已通过并合并”仍为假。该 PR 的八个原始文件被逐字节收进 `frozen-inputs.tar.xz`，复现须先解包，不能误判为证据缺失。

## 5. 12 月 11 日论文修订：新增实质工作与原始未关闭项

[论文 README](https://github.com/TrillionniumFoundation/hepta-papers/blob/df82092f0b28a920c3b2406ed936624dad94f1cc/papers/LLM_theory/README.md) 明确 backward value 研究训练决策怎样影响后续性能。它是 JMLR-25-1656 的作者修订；原决定是 rejection，不能称为已接受发表。47 页阅读版与完整论文、回应和源码并列提供。

[当前审计](https://github.com/TrillionniumFoundation/hepta-papers/blob/df82092f0b28a920c3b2406ed936624dad94f1cc/papers/LLM_theory/review/field_revision/AUDIT.zh-CN.md) 与 [BLOCKERS.csv](https://github.com/TrillionniumFoundation/hepta-papers/blob/df82092f0b28a920c3b2406ed936624dad94f1cc/papers/LLM_theory/review/field_revision/BLOCKERS.csv) 记录新增结论，不能只依据更早的 anchored-head README 判断所有进度。

重要的已完成条目包括：可测日程下的尖锐适定时限；有限记忆窗的 `χ_m<1` 条件与完整轨迹上界的分工；共同可行矩域上 AdamW 方差敏感度的尖锐半系数；二元量化采样律的加性误差；原生 AdamW 完整有限树及两份独立重构。原生树报告更新全部 **14,067,712 参数**，64 路径、24 比较、154 完整继续节点、120 记忆节点、68 次矩删除，独立复核分别 72 与 167 项通过；24 个记录标量的有理恒等式残差为 0。这些是已有归档报告，本会话未重跑模型。

修订还给出两个不能忽略的反例：相同权重、当前损失、下一批分布和步长，却因 AdamW moment 不同而有不同的最优剩余成本；以及 `X'=Y, Y'=-X, X_0=x, Y_T=0` 在 `T=π/2` 时的无解/多解情形。单独给“终点”和一般 Lipschitz 正则性不能保证任意时域 FBSDE 可解且唯一。

当前 CSV 有 16 条：7 条 open、1 条仅当前资源生命周期关闭、6 条一般 closed、1 条引用范围关闭、1 条排版关闭。以下 7 条仍保留原关闭条件：

| ID | 尚未完成的原目标 | 必须保留的身份或门槛 |
| --- | --- | --- |
| `S_NATIVE32_NUMERICAL_POPULATION` | 原 32 步方向的逐步数值误差、积分/尾界、完整有限律或总体推断 | 原 35/64 未达到 40 的结果，单侧精确 p≈0.266154；新 AdamW 树不能替代。 |
| `S_H4_EXECUTION` | 原四步任务权威结果与执行绑定 | `pfth4native14m20261204v1`；历史 submit effect unknown、HTTP_ERROR、receipts 空。 |
| `C_ORIGINAL_FULL70M` | 原账户远端状态及原始产物 | `pft70mfulla20261203d163`；当前路由 REQUEST_NOT_FOUND 不能消除历史 UNKNOWN。 |
| `C_BOUNDED70M_RELEASE` | 原已完成分配的明确释放/生命周期回执 | key `pft70mtree20261204d98dv1-attempt03`，job `1bf65973-6f83-463d-adca-185119c3444e`；FIXED_RUNTIME_NOT_FOUND 不是 release ACK。 |
| `S_CONFIRMATION_1024_EXECUTION` | 原冻结确认实验的完整配对终点 | `pftcf14m1024s0transport_20261209_4d779485v1`；冻结门槛 **539/1024**。 |
| `S_NATIVE_MEMORY_20261209` | 原 SGDm v2 的 144 路径结果 | `pftmem14mh3science_20261209v2`；新 AdamW 64 路径不是此任务结果。 |
| `W_CONTINUOUS_20_HOURS` | 超过 20 小时的连续实质推导、实验和审计 | 等待、累计计算时长、旧日志或单个长任务不能替代。 |

`C_NEW_COLAB_ALLOCATION_20261209` 只关闭原 replacement r1 的**当前生命周期**：同账户、notebook、spec 范围的 typed absence 和空 inventory 支持当前 allocation absent。它仍保留 `historical_allocation_outcome=unknown` 和 `original_request_must_not_be_replayed=true`。不能重复提交未知远端效果来伪造对账。

## 6. 最新跨仓工作给出的约束

### 6.1 Decentralized Cell R16

[SYSTEM_REVIEW.zh-CN.md](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/4740b5d39213ee9e807586de92b5119c446a5e18/qualification/decentralized-cell-learning-r16-20261213/SYSTEM_REVIEW.zh-CN.md) 记录了最新实质进展及成本。

固定特征的 ridge 统计可聚合、减去来源并重解；原先微小浮点漂移在全来源撤回后可能翻转动作。R16 新增精确残差证书，8 组合每组 31,214 次判定；binary64 全部认证，Q24 原方案保留 36 次拒绝。post-hoc dual 证书又处理了这些例子，但不能删除原拒绝和额外计算成本。以 batch=256 为例，浮点重解约 0.0295 CPU 秒、binary64 精确认证 4.869 秒、Q24 1.916 秒；没有建立训练加速。此处是 27 动作研究头，原生 CellHead 上限为 16 动作，不能声称部署到了生产 owner。

已有 R15 真实轨迹/多教师结果也限制总体主张：同数据增加节点不增加信息；24 条自动选边使 holdout 少 115 个命中；编辑加短 BP 的 CPU 节省尚未建立同质量优势；按组选择教师可提高局部指标但增加调用。该体系仍缺真实授权宿主→现有 owner→更新→撤回传播→正式消费者的完整链路，以及未来独立用户/终局、同质量全成本和动态网络条件。

Chain 侧已经存在 V2 分簇混合 evidence ledger 和 native panel，而不是仅 V1。执行正确、净效用和共识安全是不同验收对象。`quality_is_work=false`、`historical_training_is_fresh_work=false` 的状态应保留。R16 指向的 V2 文档修正 [PR 1103](https://github.com/TrillionniumFoundation/Trillionnium-Chain/pull/1103) 是独立 Draft PR，不能当作主线已经闭合。

### 6.2 R17 原生直接解：有局部速度结果，没有部署正效用

[R17 README](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/179744d7162a99509504be3cf490b7bb064a10fb/qualification/wsp_conditional_20261213/README.md) 及 [matched_native.json](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/179744d7162a99509504be3cf490b7bb064a10fb/qualification/wsp_conditional_20261213/results/matched_native.json) 不应被忽略。

同一个冻结 768 维末层目标、正则、球约束、15 候选、F32 量化、前向选择和逆写，随机交错 15 区组：七阶对偶直接解全流程中位 63.064 ms，加速投影梯度 92.601 ms，最终适配器 SHA 相同，配对比值中位 1.455，直接解在 15/15 区组更快。16 步 PG 的 63.058 ms 对应更差预测，不能作为同质量比较。这个结果是可用的局部证据；它排除了激活采集/编译，且两种最终模型均被验收拒绝。

直接方案使历史 F 的 NLL 从 2.289440 降至 1.809594，命中从 17/426 到 148/426，但仅使用训练类别频率的常数基线达到 1.294745、228/426。历史交易回放仍未通过缺价、日删除和成本验收。114 个既有适配器在 834 个有标签时点给出相同最高类，说明继续在现有小支持/半径上反复训练未必能修复方向表示。

HIA 的具体价值已经有独立例程：`wsp17` 候选审核/可逆修改，`wsp17_generate` 冻结激活到七阶 ridge 生成，`wsp17_ndu` 有限回放汇总核验。源码固定在 [hepta-runtime e2dd3ca](https://github.com/TrillionniumFoundation/hepta-runtime/tree/e2dd3ca6d06a605945240106e16a8b014b5866a2/examples)；匹配梯度对照在 [4b99b4b](https://github.com/TrillionniumFoundation/hepta-runtime/tree/4b99b4b95321a04a732a85d3c57dad3e1983f6e8/examples/wsp17_gradient)。报告合计 17 单元测试；本会话未重新编译。它们尚未注册为生产训练/交易服务，跨进程特征、轨迹、权重、规则和同一回执仍未全链绑定。语言/编译器有用与任意训练问题可解析求解是不同结论。

### 6.3 最新 HeptaTrader 同质量反例

[head_trust_region_followup/REPORT.md](https://github.com/TrillionniumFoundation/heptatrader/blob/c3195ff1d8d270d394423a8c2fc720ec67cae76d/research/wsp_live_audit_20261213_5177/head_trust_region_followup/REPORT.md) 使用同 32 个开发行（24 编辑、8 保留），没有新 holdout 或 encoder forward。可写末层 768 坐标。

解析 trust-region 与谱步长 PG 都达到同一个理想目标 0.6362786122076918，实际 F32 768 words 完全相同、669 个坐标变化。PG 只需 3 更新，TR 用 53 次 scalar bisection。单次求解计时约 0.000664 秒对 0.00134 秒，共同准备 0.02133 秒，全进程 2.014 秒。两者原始 top-1 仍 1/32，改善很小。它推翻“对任意直接编辑都能由历史 Adam64 对照得出更快更好”的口径，指向表示/可写支持/约束瓶颈。原始 objective 的真实 gap 与 encoded-point 投影目标差已分开修正。

## 7. 新实验必须衔接的模型身份

原采集目录固定在 [hepta-papers 8f67964](https://github.com/TrillionniumFoundation/hepta-papers/tree/8f67964b87d35f58ab2471caf88c5aebac16d7e7/papers/LLM_theory/experiments/decentralized_field/inverse_observations_61a4/endpoint_margin_20261202)。`native_runner.py`、`PROTOCOL.json`、两份 acquisition JSON、generalization runner 和模型 config 已保存于：

`/workspace/scratch/91d79eb05f70/pft_anchor/old_acquisition/`

模型为 70,426,624 参数的 Pythia-70M。原加载使用 `GPTNeoXForCausalLM.from_pretrained(..., dtype=torch.float32, local_files_only=True, attn_implementation="eager").eval()`；冻结所有梯度，`use_cache=False`；tokenizer 不自动加特殊 token、不 padding/truncate，batch 右补零并给 attention mask，取最后实际 token 的隐藏状态。

| 文件 | 字节数 | SHA-256 |
| --- | ---: | --- |
| model.safetensors | 166,029,852 | `ebfa4e2f18696ebd83716a0d39fe2c025f2ff8483f72a83ca59c475692fc9d15` |
| config.json | 567 | `002050231a9b1ec3ac77aa6b9b3bbdc4d923f4068a7dd33b8da72a9bd6ad9a43` |
| tokenizer.json | 2,113,710 | `c24618a1b3e6a38167beff1c72cffd126c3a66254347304b50547d12c5f25624` |

FP32 output head SHA 为 `f06230d58710d3c75b5da586761e7bfddf07f8627be3cba1cea0c37fd67bbe60`。61 行原 cache SHA 为 `479c9b2b191f4a35b2e6884811c11aad160cc3fa742915751f0c5289ad84dcdb`；183 行改写 cache SHA 为 `ae00cbe5affa471d714cd8551a6ca1967eeb1efb2496da0802803ebe3e144544`。

本会话已通过 HeptaRuntime 只读 shell 对原 Mac 路径的三个模型文件做完整 SHA-256，均与原始身份匹配；旧 Python venv 路径已不存在。这关闭的是“原模型是否还在”的资源定位问题，未完成新的独立前向。原任务 prompts/answers、16 keys 与 EOS token 规则须复用采集源，避免随意替换公开仓库最新版模型导致同源失效。

## 8. 真正跨机 Q24 分片的最小可验证接口

这是一份基于当前 `CellHeadV1` 的接口审查建议，尚未实现或执行网络测试。

原生 evaluator 用 `i128` 累加 `bias_q24 * 2^24 + Σ weight_q24 * feature_q24`，最后仅一次 `checked_div(2^24)`（向零截断），再检查 i64 和 ±8Q24 输出界。原生 getter 可读权重和 bias，但没有公开“未截断 partial sum”方法。

要验证真实两 owner 分片，应在隔离 qualification worker 中直接从同一原生头及特征构造未截断 i128 局部积，输出精确整数十进制字符串；聚合端检查 disjoint/complete 的列集合、同一 encoder/head/generation/request/feature hash，并且只加一次 bias、只做一次最终除法。不要先调用两次 `evaluate` 再加输出。

单个回执至少包括：源 SHA、worker 二进制或脚本摘要、request ID、输入行 ID 与 feature 字节摘要、head digest、encoder digest、generation、列范围、逐行原始和、宿主身份、exit status 和载荷摘要。聚合结果必须与原生完整 `CellHeadV1::evaluate` 比较；另做错版本、重复/缺列、旧回执和错误 bias 的拒绝检查。该 qualification 无需修改生产 owner，也不应自行创建新的生产协议。

当特征/权重各限 8Q24 且仅 256 列时，可以单独推导较紧的 partial sum 界；总体实现仍应采用原生 i128，不将特殊 256 列推导当作 4096 列通用 i64 安全性。

验收要把四种结论分开记录：整数算术一致；真实独立进程/机器通信；在断连或重启下的回执绑定与恢复；训练/推理总成本收益。前两项通过也不证明后两项。现有 GF(257) 缓存恢复不覆盖尚未计算或尚未发布的 worker 输出。

## 9. 对本轮后续实验的独立审查清单

当前最有价值的增量是：使用同源模型进行真正新前向；把依赖同 key 多措辞分组的算法改为可单输入推理的候选；所有 nuisance 子空间、阈值、超参数只由训练数据确定；将独立输入与历史 16 keys/三措辞复用样本分开；保留原策略和强同目标梯度基线；做真实跨机原始 Q24 和比较。以下条件属于验收约束，不是已关闭的结果：

1. 新输入的答案、隐藏状态和统计不得进入候选生成、quotient/basis 拟合、特征归一化或阈值选择；若为了诊断使用，明确标为 oracle/post-hoc。
2. 单输入模式不读取其他待测输入、同 key 全组均值、未来 token 真值或测试批量统计。采用 teacher forcing 与自由生成分别报告。
3. 按 prompt、task/key 和自由生成轨迹报告独立数量；重排、前缀和重复 seed 不能平移为新的独立任务数。
4. 模型、tokenizer、dtype、attention、head 和源版本都进入 artifact manifest；新实验不能关闭不同历史请求 ID。
5. 将“数学不可能的普遍目标”“可在明确假设下实现的范围”“工程未完成”和“未回收的历史执行”分别记录，不能通过重命名验收条件把全部 blocker 归零。

本文件为独立审计底稿；新代码、云执行结果及其推送状态见同目录 R1_RESULTS.zh-CN.md，生产模型未被修改。
