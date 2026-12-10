# 持续审计：局部容量、动态观测与真实学习数据流

整理时间：2026-12-09 12:09 EST（17:09 UTC）。这是同一持续工作中的增量快照。主报告的七职责与两类可训练模板判断继续保留；本次新增一个实际机制实验、一个动态观测推导及独立审阅，并明确下一轮任务与原生接线的边界。

## 1. 本轮推进了什么

**在固定四臂构造上，联合 D、E 的分化臂通过了八维历史状态和八维复合读出的预注册数值判据。** 原先“克隆单元数值不再相同”的结果，现在进一步取得了实数参考 Jacobian 的正下界，并且冻结的源程序有限差分能够分辨该变化。当前仍没有新的独立任务收益样本，不能据此认定 RSI 或全面超越普通 agent。

这次 D4 是首次执行同一冻结包。先通过 HeptaRuntime 检查 Colab 和 Kaggle：Colab 账号因 `AUTH_KEYRING_LOCKED` 未准入，Kaggle 的 notebook/submission 准入未满足。完整请求和失败结果保存在 [lifecycle](d4/results_v1/lifecycle/plan.read.json)。随后使用 HeptaRuntime 官方 Rog 执行，实际退出 0、直接 worker 已回收、自动重试 0。一个只读预检查仍有独立 UNKNOWN 记录；它没有模型或写入调用，不能把该记录改写为已经发生的模型实验。

原始 [结果归档](d4/results_v1/recurrent-history-readout-results.tar.gz) 为 237,258 B，SHA-256 `9028da6c3aca9ddfa32cb06edc09903404fb9d2b97a321b60bdb4caa1fc799bc`。执行源码、冻结协议、内外注册与原始数组、事件日志均保留。原登记文件中的执行前状态不回填，实际执行与后续核验分别记账。

## 2. 四臂结果的正确解释

四臂固定为 none、D-only、E-only、D+E。真实原核是固定版本的 diagonal SSM；输入维数为 4，两个历史时步提供 8 个扰动坐标，hidden/head 从 4 扩至 8。所有构造、动作查询、有限差分步长、精度和判据均在执行前固定。

| 臂 | 实数参考历史 rank 8 正下界 | 实数参考读出 rank 8 正下界 | 源历史有限差分判据 | 源复合有限差分判据 |
|---|---|---|---|---|
| none | 未取得 | 未取得 | 未通过 | 未通过 |
| D-only | 未取得 | 未取得 | 未通过 | 未通过 |
| E-only | 未取得 | 未取得 | 未通过 | 未通过 |
| D+E | 取得 | 取得 | 通过 | 通过 |

“未取得历史 rank 8 正下界”本身不能改写为精确历史 rank ≤ 4。三个负控的**读出和复合映射**另有实际数组支持的结构性 rank ≤ 4 见证；两者的依据不同。

D+E 的历史最小奇异值下界为 `1.2471080458192727e-5`，读出下界为 `4.956212115653565e-5`，复合下界为 `6.18093200621852e-10`。原始源有限差分相对参考复合 Jacobian 的误差上界为 `3.536378692968295e-12`。正下界超过冻结的“四倍自身误差”门约 43.695 倍，也超过“四倍最大负控误差”门约 75.392 倍。完整分式、向外舍入区间和每项判据见 [原核验](d4/results_v1/readonly_verification_v1.json)及[结果总结](d4/results_v1/RESULT_SUMMARY.json)。

实数参考可微映射的 Jacobian 与浮点程序的有限探针是不同对象。这里没有把离散浮点映射宣称为处处可微，也没有推出全局可逆、任意输入区域都稳定或一个可训练解码器已经存在。条件数给出的是保守上界：历史约 122,113，读出约 57,840；这不是实际条件数估计，仍须直接检验噪声、低精度和任务学习。

冻结验证器实际完成 904 项检查，0 失败。root 随后另做了 [87 项归档/冻结身份及有理判据核对](d4/ROOT_RESULT_INTEGRITY_REVIEW.json)，0 失败；它没有重跑区间程序或模型。这些检查数都不是独立科学样本数。

实际调用为 2 次构造、4 次 Adam、8 次 BPTT、21 次 forward/81 个 history 样本、13 次 predict/219 个查询样本。完整 source 外层 self 与已回收 child CPU 合计 `0.259282222 s`，含归档 wall 为 `0.359254547 s`；worker、归档是嵌套费用，不能重复相加。独立区间核验 CPU `3.679611694 s`，978,235 次区间操作。云端拒绝、设计、传输、排队和未知预检查费用另列，不能用这个极短计算窗口冒充研究总成本。详见 [原执行回执](d4/results_v1/launch_receipt.json)与[完整结果审阅](d4/results_v1/RESULT_REVIEW.zh-CN.md)。

## 3. 修正一个容易误用的容量结论

上一个 CD 实验的实际 head block 为 `[B B]`，所以固定时刻、外生动作下的读出仅经过四维投影。这一结论保持成立。但它不能用来断言未来连续观测也只有四维。

对保存的实际 diagonal SSM 参数，在共同未来输入、冻结参数和同一初始状态演化的条件下，差系统为 `Δh_t=Δh_0 Λ^t`。将四个时刻的内部 preactivation 排在一起，其观测矩阵可分解为 Vandermonde 部分与四个衰减模态对。原数组的四个 decay 互异；active 的四个模态对均具有精确非零二阶子式。因此 zero 的四时刻内部观测 rank 为 4，active 为 8。

[推导](dynamic-observability/DERIVATION.zh-CN.md)使用保存的实际二进制参数而非理想化初始化，另给出保守最小奇异值下界约 `7.115693933303095e-9`。[独立审阅](dynamic-observability/INDEPENDENT_REVIEW.json)从原归档重新解码并完成 104 项检查，0 失败、0 模型调用。

这仍是内部参考方程的数学结果。它要求同一初态之后真正连续推进三个时步；原 `forward` 每次从零初始化，反复调用它不满足该条件。最终 API 的 logits、tanh 饱和、未来观测成本与历史可达性都需要另验。旧 CD 的执行账单没有增加这些尚未运行的未来观测。

## 4. 下一步如何检验任务收益

PRED-1 不是天然证明八维优越的任务。固定源码只有四个 `(slow, fast)` 隐状态；在其独立转移与观测结构下，末端 belief 可进一步因子化。迟延观测的在线处理还需要 lag buffer，所以也不能仅凭 belief 的两标量表达断言整个在线实现只需两个数。

下一轮保留原任务，比较窄模型 N4、从头训练的普通宽模型 W8、只复制的 C8、联合分化的 DE8，以及从相同公共输入重建历史的 Bayes/controller。普通 Bayes 对照需要明示已知 simulator 这一先验，并支付过滤、规划与缓存成本；不得读取 evaluator 的隐藏 posterior。若窄模型已经足够或 Bayes 更便宜，这些结果必须进入结论。

训练预算、三组固定初始化、配对比较、确认数据、停止规则和全部原始预测将在执行前冻结。统计单位是独立 history，不能把三个固定训练 seed 当成三倍独立环境样本。共同 parent 的物理执行只计一次，但每个依赖它的方法都必须承担完整 parent 成本。完整预测预计约 180–200 MiB 原始证据，将按预定清单保留；不会只留下胜出摘要。

这轮任务包仍在制作和审阅，尚未执行。它检验任务收益；真正的递归改进还需在共同初始 solver、同信息和同预算条件下，比较祖先/后代改进器对新的任务族的后续适应效率。

## 5. 原生学习数据流的开发分期

| 切片 | 已核实的问题与最小职责 | 本快照状态 |
|---|---|---|
| A：历史输入资格 | 从原 journal、当前 owner 和窗口识别实际输入，不能以当前 frontier 替代历史来源 | 冻结候选，原生环境准备/验证继续进行 |
| B1a：提交后输入保留 | 当前 invocation 继续持有原准备输入；已提交弃权、后置拒绝与 reconcile 不丢来源 | 源码已静态审阅，待依赖的实际 gate |
| B2：Neural→评分→分布 | 真正数值进入 scorer 和 assignment；只改 digest 或 utility 不足以改变 CounterBased 选择 | 完整设计已核读，prefix/suffix 最小实现切片在审阅 |
| B3：live learning owner | 从同一个 writer 读取已独立确认的 frontier、当前 trust；普通 snapshot 不作 witness 确认 | 前置受控读取 API 候选已实现，尚未原生执行；完整 Agentd adapter 待接 |
| 签名升级结果 | `with_slot` 已取出槽位后不能再从 map 查找；可能已发生的持久化错误不能归为确定无效应 | 最小 A/B 源码静态接受，三阶段共同测试待执行 |

B2 已区分三个编码域：前置 legal 身份、Intuition 身份、含 scores/probabilities 的完整 calibrated 投影。顺序必须是身份固定 → 实际 Neural → scorer → 分布封闭 → Generator 固定完整性结构 → 原 RNG 一次 draw → 唯一完整 Q → Observer/capture/reservation → 实际 Intuition 与 Decision。Generator 证据不能在 Q 固定后回填结构；scorer 不能看见 draw 后再挑概率。完整 [B2 设计](owner-design/B2_POST_NEURAL_PRODUCER_DESIGN.zh-CN.md)与[顺序补充](owner-design/B2_COMPLETENESS_ORDER_ADDENDUM.zh-CN.md)保留。

B3 的新增 API 只解决同一 writer 的只读入口，不替代外部 owner 取证、信用签名、proposal 当前性和参数采用。callback 不应重入同一锁；外部取证后须重新核对 head、trust 和实际时间。原 ledger 已 append、witness 未确认时，读取资格拒绝，原 receipt 保留。见 [B3 边界说明](owner-design/B3_LIVE_LEDGER_WITNESS_ADDENDUM.zh-CN.md)。

## 6. 最新神经科学如何约束这轮工程

[Francioni 等，Nature 2026](https://www.nature.com/articles/s41586-026-10190-7)在指定小鼠 BCI 任务中观察到与细胞因果角色有关的有符号树突教学信号，相关扰动损害学习。工程上应分别保留前向信号、局部 eligibility 与反馈来源，再做消融和符号干预；D4 的实际 Adam 实验本身没有实现这一生物学习算法。

[Bates 等，Nature 2026](https://www.nature.com/articles/s41586-026-10735-w)的 brain-and-cord 连接组和 influence 模型支持局部反馈、长程协调与学习区域监督的组织方式。对 Hepta 的启发是为 ACT/CTRL 保持有界局部反应，并用较慢学习/规划层监督。是否改善两秒服务期限、恢复和真实控制效用，仍须靠运行证据，不能从连接图直接推出。

[Xu 等，Nature 2026-10-28](https://www.nature.com/articles/s41586-026-11201-3)研究了活动相关的突触前稳态机制。对应工程假说是同时约束活动、状态幅度、学习速度和资源占用。把预算帽写进配置不等于已经稳定；高压力下的排队、过期与已提交结果恢复应作为独立行为门槛。

这些是有来源的研究启发。七职责的下一步仍按实际输入、状态、决策、工具后果、学习资格与采用的依赖推进，类型数量由任务、干扰和成本决定。

## 7. 复核与未闭合项

本目录 [CURATION.json](CURATION.json)记录 116 个原件的来源、原始/保存大小和 SHA-256。历史代码只改变保存文件名，字节不变；[恢复脚本](restore_original_layout.py)可在新目录重建原路径，执行源文件次数为 0。

尚未闭合的主要门包括：独立任务效用、低精度与噪声下可用性、原生历史输入资格与完整 B1/B2/B3 接线、handoff 全包失败、签名升级差分、各产品 PR 的 required checks，以及跨任务多代递归收益。对前一报告提交的 [GitHub 只读快照](prior-publication/GITHUB_CI_FOLLOWUP.json)仍显示 pending/queued；这不是通过，也没有从该状态推断 runner 或账户故障。后续实测将继续作为新的不可变增量保存。
