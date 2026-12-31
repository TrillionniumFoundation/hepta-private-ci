# R4 posterior 新种子评价：独立科学静审

**后续发布状态（2026-12-31）：** 冷消费输入三方绑定的四行修复及更新后的SOURCE_ONLY_CHECK已发布于`babf43ee70f29270bc89db8b8c0dc7796c5d0bf3`，两个实际改动文件均已从GitHub逐字节读回，见[发布读回](posterior_r4_review/PUBLISHED_READBACK.json)。科学protocol、字段、任务、seed、门槛与预算未变。下文保留固定4316505/014bd3快照的原静审范围；[R4_SCIENCE_STATIC_REVIEW.json](R4_SCIENCE_STATIC_REVIEW.json)仍只认证原八个blob，不冒充修复后版本的完整运行资格。当前正式R4云运行仍为pending，尚未plan/execute，尚无新的科学结果；最新状态统一见[VALIDATION.md](VALIDATION.md)。

## 结论与当前资格

**冻结方案可以作为两个既有字段在六类已知合成任务上的新种子评价。当前没有本审计可验证的 R4 新数据结果，也没有可验证的 provider run 身份。** 不能把源码冻结、静态检查 UUID 或以前 R3 的 TRAIN 可达性资格写成 R4 已通过。

本审计固定输入是 `4316505c3c540dcf183de84d7a827a99d3d1c908`。又只读核对 `014bd327fe8df5fcff06cce6970ba37529949e21` 下 R4 目录：仍是同样八个文件、同样 Git blob，没有在该目录出现结果或执行回执。本结论仅涉及这两个固定 Git 快照；不从“仓库尚无结果”推断外部服务一定没有任务。未知外部身份须先定位原身份，只 inspect/collect，不另派一个替代任务。

本审计没有导入 R4/R2 的模型或 runner，没有调用任务生成器、`Stem.step`、bank 或读出，没有生成或查看注册种子的观测，没有派发计算。独立机器记录为 [R4_SCIENCE_STATIC_REVIEW.json](R4_SCIENCE_STATIC_REVIEW.json)，检查器为 [science_source_review.py](../../tools/hcsn/posterior_validation_20261230_r4_review/science_source_review.py)。检查器只解析 AST、编译而不执行代码、核对文件与现有 NPZ 字节、计算计划计数。

**固定基线发现的具体缺口是冷消费输入三方绑定。** 原`verify.py`比较cold prediction与`COLD_EXPECTED.json`，但没有把`cold.input_sha256`、`COLD_INPUTS.npy`实际F64LE字节及独立重建的首条episode连成同一身份。修复已按顶部后续状态发布，并更新源码绑定；本次原静审记录没有被追溯改成新版本资格，也没有宣称修复后八个blob仍全部不变。

## 1. 源、字段和原始特征保持一致

独立静审实际核对了八个 R4 Git blob、SOURCE_ONLY_CHECK 中七个自有源 SHA256，以及二十项依赖的 SHA256/Git blob；含字节数的依赖也逐项一致。两份原 evidence NPZ 与 R2 源没有改写。R3 copy 中 `UnknownBayesBank`、`normalize`、`weights` 的源码片段与原 clock 源逐字相等。

| 项目 | 已核对的契约 | 可以支持的结论 |
|---|---|---|
| 字段包 | 2606 字节；SHA256 `b8b2231e129099fe51d1b8320aa10b37bef7b3b32fd7faf8a6a9b8973c9c5ade` | 与已发布后继字段包相同 |
| 四个数组 | 两个 prior、两个 candidate，均为 2×48、little-endian F32、有限、两行互为相反数；四个 payload 哈希逐项一致 | 没有重训练或替换候选 |
| 原 24 列 | 四个 primitive 及按既有顺序排列的二十个三次项 | 没有改特征空间或在新样本上重算 RMS |
| 新增 24 列 | 原 bank 十二个参数假设各自的 plus/minus 联合后验，保持原排列 | HCSN 和 EWMA 共享同一套既有过滤状态 |
| 实际预测输入 | 原 numeric32 观测；任务族、seed、潜在真值、真实 p/h 和未来切换点不传入 predictor | 审查未见标签或任务元信息作为新预测输入 |
| 执行 backend | 两份冻结 evidence NPZ 的 metadata 都是 `backend="numpy"`、`exact_receipt=false` | 这是 NumPy 模型评价，不能写作 HIA native 资格 |

`fingerprint()` 对依赖执行冻结哈希检查，对 R4 自有源只记录摘要及执行前后相等。后者能发现执行中变化，不能单独认证调用方传入的任意 40 位 `source_commit`。派发方还须将实际上传源码逐字节绑定到真实 Git commit / 发布 manifest；完整回执要保留这些源摘要。

依据：[SOURCE_MANIFEST.json](../../tools/hcsn/posterior_validation_20261230_r4/SOURCE_MANIFEST.json)、[contract.py](../../tools/hcsn/posterior_validation_20261230_r4/contract.py)、[原 R2 model.py](../../tools/hcsn/task_edit_20261230_r2/model.py)、[run.py](../../tools/hcsn/posterior_validation_20261230_r4/run.py)。

## 2. 终端时间、比较项与消融

`predict()` 只创建一份 ObservationBank，并包装该 bank 已有的 Bayes 对象计数。每个观测只向这一套 bank 更新一次；终端真实执行 HCSN 零 query，并使 EWMA 衰减一步；q 从同一 bank 的最后观测后状态提取，**没有附加一次 hazard 转移**。目标仍为最后一个实际观测时刻的 latent state。这与原 R2 约定一致。

保留 unknown_bayes 的未学习读出 b，而不是只同自己较弱的 parent 比较。known_process_bayes 只掌握真实过程参数及预定切换规则，不掌握实际潜在路径或噪声；它是信息更强的诊断对照，不能算同信息条件的公平 predictor。hcsn_equal 保留原来的 sum(margins)/3，第三个零专家的缩放没有偷偷改成除以 2。

消融按原合法状态清除 boundary、ready、memory 后真实 query，额外两次核心调用形成 erase_fast/slow/both；EWMA 清除对应标量。另有合法的均匀后验 reset_belief，以及状态与 belief 同时清除。保留 q 的 erase_both 正好检验候选改善是否主要来自新增过滤状态；不能把这种改善全归因于旧 HCSN。全清后为常量决策，完整镜像上应为 50%，原代码与独审均检查这一点。

如果声明的十二假设混合生成律正确，同一历史下 b 的符号已经是当前隐变量的 Bayes 0/1 决策。因此任何新读出相对它的模型内超额风险为：

\[
E[|b|\mathbf 1\{d\neq\operatorname{sign}(b)\}].
\]

实际六个生成场景包含离散 bank 网格外的参数和强制切换，协议没有混淆这两个层次。所报 float-b disagreement penalty 只是面板上的模型内诊断，并非实际生成律的真实风险差。这个限定必须保留。

依据：[原 R2 tasks.py](../../tools/hcsn/task_edit_20261230_r2/tasks.py)、[PROTOCOL_ZH.md](../../tools/hcsn/posterior_validation_20261230_r4/PROTOCOL_ZH.md)、[run.py](../../tools/hcsn/posterior_validation_20261230_r4/run.py)。

## 3. 配对统计与置信边界

六个场景与原 HELDOUT_SCENARIOS 的 literal 一致。每场景 128 个不同 seed，每 seed 含正、负初态两个镜像，共 **768 个抽样单位、1536 条 episode**。不同场景有独立 seed 段，不把跨场景重复 seed 当独立。注册范围为 67,010,000–67,010,127 至 67,510,000–67,510,127，与旧 12/13/14 百万段不交叠。此结论只核对 seed 名单及规则，未运行 PCG64。

统计单位是 mirror pair。两镜像的平均正确率差 \(\Delta_i\in[-1,1]\)，代码以 128 个 pair 做 bootstrap 与 Hoeffding，不把 256 条相关 episode 当作 256 个独立样本。2000 次固定 bootstrap 仅作描述；单比较与十二个主比较的同时界分别为：

\[
r_1=\sqrt{2\log(40)/128}=0.24008069783,
\qquad
r_{12}=\sqrt{2\log(480)/128}=0.31058880835.
\]

这意味着同时界的半径约 **31.06 个百分点**。它只覆盖预先声明的“两个 candidate 相对各自 parent × 六场景”十二项，不覆盖所有辅助 baseline 与消融比较。后者有描述性结果和逐项界，不能把它们统称全比较同时 95%。

有限面板门槛为：两个 static 场景各至少 +5 个百分点，其他四场景各不少于 −2 个百分点。256 条 episode 下，实际等价于 static 的 repairs−regressions 至少 13，其他场景至少 −5。每场景单独判断，没有用总体均值冲销局部回退。

**通过该有限面板门槛不等于总体非劣，也不等于达到了部署收益。** 例如要用现有同时 Hoeffding 下界证明总体差异 ≥−0.02，观察均值本身至少需要约 +0.29059；仅观察到 −0.01953 并远不足够。协议已把 population_noninferiority_claimed 与 deployment_adopted 固定为 false，应继续如此。也不能在看到结果后改主 baseline、挑较强 candidate 或删掉失败场景。

这六类任务已经是设计背景，新的只是随机 seed，不能称“未见任务族”“开放环境泛化”“比 Transformer/SNN 全面更优”。

依据：[contract.py](../../tools/hcsn/posterior_validation_20261230_r4/contract.py)、[verify.py](../../tools/hcsn/posterior_validation_20261230_r4/verify.py)、本次 [静审计数与区间记录](R4_SCIENCE_STATIC_REVIEW.json)。

## 4. 独立数值核验的有效范围

`verify.py` 没有调用主 runner 的预测函数；它独立重建注册 generator 的输入与 latent path，核对完整 F64LE 输入及干扰哈希，再用独立整数质量递推计算十二假设的精确后验。参数取原 binary64 p/h 的精确有理数，初始先验均匀。每个历史终态只归一化一次，不加 query hazard；首个转移作用在均匀二态先验上，不改变初始比率。

对存储的 F64 特征和 F32 字段，Fraction 计算精确内积，检查 gamma99 加 196×2^-1074 的保守浮点包络。后验最大坐标误差门槛为 1e-12，并另检查主 candidate 的实际判定是否与理想 q 下的精确读出符号稳定一致。不稳定者计为 ambiguous，不悄悄丢弃。

范围有两项明确边界：

1. 这是对实际存储行及 q 参考的核验；没有给旧 HCSN 全动力学建立新的连续状态 enclosure，也没有证明全输入空间行为。
2. ideal-q 检查认证的是实际判定相对于**精确读出模型**的符号稳定性；不是声称重新量化/重新浮点执行任意 ideal q 时所有实现都得到同一结果。

检查器的输入顺序、label、镜像数、全部主比较、bootstrap、Hoeffding 和有限面板 gate 都复核。它与主程序共享 contract 的冻结常量/比较名单，所以属于独立算术和统计重算，不是完全无共享规范的第二份任务定义。共享规范本身在本次静审中也已经检查。

冷消费 identity 缺口修复前，即使 prediction 字典相等，也尚不能把它表述为“冷进程确实消费了被登记的首条历史”。无需新增观测即可在 checker 内完成三方绑定。

依据：[verify.py](../../tools/hcsn/posterior_validation_20261230_r4/verify.py)。

## 5. 成本、资源与失败证据

成功完成时的计数可由冻结循环独立推导：

| 项目 | 计划数量 | 口径 |
|---|---:|---|
| 主要观测 | 122880 | 六场景长度总和 480 × 256 |
| 正常核心 step | 248832 | 两 cell ×（观测 + 每 episode 一次 query） |
| 清除消融核心 step | 3072 | 每 episode 额外两次 |
| 冷消费核心 step | 130 | 首条 64 步历史 + query，两个 cell |
| 总核心 step | **252034** | 以上三项 |
| float bank update 含 cold | 122944 | 主要观测 +64 |
| float hypothesis update 含 cold | 1475328 | 每 update 十二假设 |
| 独审 exact-reference event | 122880 | 另计，不当作零成本 |
| 独审 exact-reference hypothesis update | 1474560 | 另计 |
| 独审 generator replay | 1536 | 同样本校验，不增加独立样本量 |
| LP / 梯度 / 校准 | 0 | 本轮评价不改变字段 |

全观察时间包含 core、bank、gate 与 EWMA 的相关工作；core/bank 子计时嵌在总观察时间里，不能相加后冒充总耗时。known-process oracle 的处理及 checker 精确后验同样属于总程序/独审预算。现有细分 ledger 没有给每个 gate/EWMA/oracle 都独立计时，不能从共享运行时间推导两候选各自的独立吞吐优势。

主程序与 cold 共用 240 秒；独审最多 120 秒；科学阶段合计 360 秒；外部监督 420 秒，600 秒 profile 另留控制与回收余量。只用一个 CPU，wrapper 64 MiB、一个活动 worker 960 MiB 的应用地址空间限制，且 worker 串行。1 GiB 口径不包含整个 notebook/runtime 自身。墙钟可行性仍需唯一实际运行确认；静态计数不是时限完成证明。

**异常证据存在，但不是任意终止点都能拿到完整精确成本。** wrapper 在超时时对 worker 进程组发 SIGTERM，必要时 SIGKILL。worker 未安装 SIGTERM 异常处理器，默认终止可能跳过 Python finally；最新 ledger 仅在内存里，gzip 也可能没有最终 trailer。wrapper 保留 stdout/stderr、已落盘片段及 last_persisted_ledger，并用 counts_finalized=false 表示不完整，这个边界是正确的。最终报告必须把它写成“保留已落盘失败证据及最后计数”，不能写“失败成本完整闭合”。若需要完整失败成本，应另行设计事件级持久计数/可恢复片段并事先冻结，不能用事后补算假装原实测。

独审若在 preamble 失败，可能尚未写 INDEPENDENT_CHECK.json，但 wrapper 会收集 checker stderr 和非零退出；不能以缺独审文件推断没失败。负面的科学结果也可能正常 exit 0：需要看 finite_panel_budget_pass、数值 gate 和 combined pass 的实际值，不把机械执行完成等同于候选通过。

依据：[execute.py](../../tools/hcsn/posterior_validation_20261230_r4/execute.py)、[run.py](../../tools/hcsn/posterior_validation_20261230_r4/run.py)、[verify.py](../../tools/hcsn/posterior_validation_20261230_r4/verify.py)。

## 6. 唯一执行的交接条件

在不改变 seed、字段、baseline、任务、gate 或预算的前提下：

1. cold输入三方绑定小补丁与新源码摘要已发布并读回；完成的是源级及人工输入边界检查，没有先跑注册样本试参数。
2. 将实际 runner/二十依赖/字段包与冻结快照逐字绑定。provider request 与 run 身份先登记；如已有身份，沿原身份观察及收集。
3. 只做一轮受预算约束的正式评价。超时、数值不稳定、门槛不满足全部保留；不靠重抽 seed、扩预算、换字段或无身份重派获得“通过”。
4. 回收后同时报告科学结果、机械核验、真实资源与失败状态，保留 HIA native=false、Agentd qualification=false、自动 adoption=false 的范围。需要扩展模型或试验时另立新协议，不能追溯修改这次资格。

可直接纳入主审计报告的表述是：**R4已有冻结的新种子评价协议，字段、特征和配对统计经固定版本独立静审核对；冷消费身份绑定修复已发布并逐字节读回。正式评价保持唯一执行协调，当前pending且尚未plan/execute，尚无本次可验证的新数据结论。**

