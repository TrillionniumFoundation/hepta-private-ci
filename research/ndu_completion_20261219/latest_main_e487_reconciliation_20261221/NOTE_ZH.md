# 固定 main 增量核对：bf415833 → e4873152

本说明固定比较 `bf415833ae2fc2f9549a276121aed82483b87f17` 与 `e487315222cf4c4400308b0c27ab33eb4a667676`，不追踪继续移动的 main。树结论来自根代理已取得的完整两端记录；文档结论来自根代理与 ndu_theory 各四份全文阅读。本说明仅合并已有证据，没有重新执行文稿中的科学程序。

## 1. 路径覆盖与语义覆盖分别计数

| 范围 | 固定比较结果 | 可支持的结论 |
| --- | --- | --- |
| 仓库根 | 两端各 56 项；55 个非 research 项的 path/mode/type/SHA 相同 | 这些受版本控制项身份未变；不是 55 个新审完的语义模块 |
| research 根 | 29 项变为 42 项；旧 29 项全部保持相同身份 | 新增 13 个目录，未把旧目录变化混进新增结果 |
| 新增目录 | 13 份递归树均 truncated=false；合计 327 个新增 blob | 完整新增路径元数据覆盖；0 个旧 blob 修改、0 个删除 |
| compare API | 响应只列 300 条 | 不作为新增全集；全集依据上述完整树 |
| 文稿全文 | 根代理 4 份、ndu_theory 4 份，共 8 份 README | 8 份文稿的内容分析，不是 327 个 blob 的全语义审阅 |

完整树回执与八文档索引由根代理另行封存。本说明的撰写不增加一次独立的八篇全文复核；不扩大原 bf415833 的 25 篇阅读范围，也不把历史 284 个 research 文件的元数据计数或 5,833 个 heads 盘点改写为全部语义通过。

## 2. 八份固定文稿及与原 NDU 方案的关系

下列数值均归属固定 README 的原作者报告；本轮没有重跑其原生核、Actor、QP、DP、训练或评测。

| 全文阅读者 / 固定文稿 | 已报告结果与必须保留的界限 |
| --- | --- |
| 根 / [any-four-upper-bounds](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/e487315222cf4c4400308b0c27ab33eb4a667676/research/hepta-wsp-pocket-any-four-upper-bounds-20261221-0b80-r1/README.zh.md) | 相同理想图的 32 项实例中，fixed4、any≤4、all768 的可正确比例必要上界分别为 1/32、7/32、18/32。这是支持/范数约束排除结果，不是新测准确率或可实现解。 |
| 根 / [budget-necessity](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/e487315222cf4c4400308b0c27ab33eb4a667676/research/hepta-wsp-pocket-budget-necessity-20261221-0b80-r1/README.zh.md) | 使用同 93 个保存 coefficient cases、488 个 sqrt bounds。所给 r3²<G<r1² 使 W1 layer cap 在原 global ball 内冗余，单放松 W1 不改可行域；移除 global 后 fixed4 仍排除 31 项、any4 排除 18 项、all768 排除 1 项。必要条件仍非充分收益。 |
| 根 / [contract-routing](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/e487315222cf4c4400308b0c27ab33eb4a667676/research/hepta-wsp-pocket-contract-routing-20261221-0b80-r1/README.zh.md) | 实际配置 layer=0.005、global=0.0025，采用 optimizer 后检查/restore；3 个 LoRA 块共 3,968 坐标。ACT 使用 raw probability，不能与 V3 校准决策 law 混用。V3 Brier 0.7955167148973 劣于 prior 0.7951429980276；旧 480 项已曝光，0 新训练。 |
| 根 / [full_dag_cvar_synthetic](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/e487315222cf4c4400308b0c27ab33eb4a667676/research/wsp_full_dag_cvar_synthetic_20261221_0b80/README.md) | 作者报告 16 个有限合成 DAG、6 个预设 budget cap，14 个可行最优、2 个不可行；以 binary-payoff 枚举及 root-pair mixture 对照。没有真实 checkpoint、305-world、Actor 或云生产结果，不用合成根风险例补齐真实模型资格。 |
| ndu / [head196_actual_exact_qp](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/e487315222cf4c4400308b0c27ab33eb4a667676/research/wsp_head196_actual_exact_qp_20261221_0b80/README.zh.md) | 177 世界/76,984 状态拟合；12 输入审计 7 个保存候选，精确球可行，joint gap≤5.14890658979086e−15。原执行有 inode 失败，记录到 301 完整世界及部分 confirmation060，4 世界待续接；完整 305 独立评价未释放，不能据 QP 小误差声称七候选收益或风险改善。 |
| ndu / [hia_f64_primitives](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/e487315222cf4c4400308b0c27ab33eb4a667676/research/wsp_hia_f64_primitives_20261221_0b80/README.zh.md) | word/extent 为 17/43 Core ops；750 native+750 VM、0 mismatch。baseline/candidate ELF 均 13,728 B，improvement=0。范围是原字有限性/旧字身份与 2 GiB extent 门，不是新增通用 F64 算术、CAS、事务回滚或模型收益。 |
| ndu / [hia_terminal_risk_selector](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/e487315222cf4c4400308b0c27ab33eb4a667676/research/wsp_hia_terminal_risk_selector_20261221_0b80/README.zh.md) | 1,258 输入、108 风险配置，2,516 native+2,516 VM、0 差；固定 λ/η 与三动作实际支付的解析终点阈值保持 p 的概率语义。这是独立风险决策通道，不证明根 CVaR 可行；continuation、η、真实 p 校准及全路径风险/费用仍须接齐。 |
| ndu / [original_ast_confirm64](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/e487315222cf4c4400308b0c27ab33eb4a667676/research/wsp_original_ast_confirm64_20261221_0b80/README.zh.md) | 64 个已曝光世界/28,811 状态、57,622 次原始 AST Actor；E6/R3 动作差均 0，但 F64 字差分别 923,806/923,450。复用 value/PMF，没有新 DP 或新世界；full_kernel_equivalence_proven=false、production_NDU_qualified=false。 |

## 3. 对后继训练与推理整合的约束

- 优化误差、数值动作、概率校准、真实策略评价是不同证据层。head196 的精确 QP 审计不能替代尚未完成的 305 世界完整对照，更不能替代全模态收益实验。
- Pocket4 的必要支持/范数界可排除不可能的候选；剩余未被排除项仍须实际构造和同合同评价。放宽一个冗余限制不自动取得新可行策略，Brier 的负结果须保留。
- fixed-η 终点 selector 与有限合成 full-DAG 风险规划各有自己的合同；二者不能冒充真实生成过程的根 CVaR 校准。其 p、λ、η、continuation、费用和原 NDU 偏好必须显式对齐。
- 原 AST 的动作一致不等于 logit/概率字相同。后继 305 对照须保留 241 旧原始 @ 与 64 新原始 @ 的双事件 producer 身份，不能只凭共同模型和环境名称合并。
- HIA 原生/VM 一致、SMT 或局部字节门的报告只在各自固定函数范围成立；没有生产激活、全模型原生化或更快的新增结论。

## 4. 本轮执行与未取得结果

本轮新增科学执行为 0；没有运行 e487 的测试或 CI，也没有取得该提交 required checks 通过的结论。旧提交的门禁与根树身份相同不能替代这一项。未知云任务仍保持 unknown；本地读取、控制查询或有限资格退出 0 不为 provider 补造权威终态。

本增量闭合的是“固定新 main 增加了哪些路径、八份已读文稿如何约束方案”的范围说明。它不声称完成新主线全仓语义审计、真实 305 独立评价、四自然模态联合训练/推理或所有 blocker 闭合。
