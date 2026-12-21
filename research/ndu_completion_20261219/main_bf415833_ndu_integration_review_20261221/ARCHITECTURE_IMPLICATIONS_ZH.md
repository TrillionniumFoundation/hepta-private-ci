# 固定 main 的 NDU 架构约束、覆盖与未取得结果

范围固定 `bf415833ae2fc2f9549a276121aed82483b87f17`。本次只用 `main_bf415833_review_20261221/00.json` 至 `24.json` 原取回件，未再次 fetch、运行模型或求解。机器 DOCUMENT_INDEX.json 给出25条原回执 SHA、正文 SHA/Git blob、固定路径和阅读范围。

## 1. 实际阅读覆盖

本代理语义全文阅读4篇：08 NDU目标接口、12实际数值生产者、22研究总览、24 STOP风险结构。其余21篇只核保存内容身份与文档路径，尚未逐段评价其论证；不能把25项字节核验写成25篇独立数学审查。所有底层 Actor、原生、DP、策略支付和云事件的原件均未在本次重跑或全面复核；数字明确归属固定文档作者。

| 原件 | 路径类别 | 本次覆盖 |
|---|---|---|
| 00 | fixed241 representation alias README | 元数据/正文身份 |
| 01–02 | joint W1/W3 upper bounds 证明与README | 元数据/正文身份 |
| 03 | original W3 bound README | 元数据/正文身份 |
| 04 | Pocket price semantics README | 元数据/正文身份 |
| 05 | Torch initialization probe README | 元数据/正文身份 |
| 06 | 552 parent/current tail README | 元数据/正文身份 |
| 07 | risk preflight failure review | 元数据/正文身份 |
| 08 | NDU_OBJECTIVE_SOURCE_AUDIT_ZH.md | 语义全文；源码引用未重新取回 |
| 09 | risk preflight README | 元数据/正文身份 |
| 10–11 | exact head objective 证明与README | 元数据/正文身份 |
| 12 | PRODUCER_PROVENANCE.zh.md | 语义全文；原算子未执行 |
| 13–14 | head196 producer README与v1失败 | 元数据/正文身份 |
| 15–17 | interval jointQ 241结果/数值界/README | 元数据/正文身份 |
| 18–20 | interval jointQ confirm64结果/数值界/README | 元数据/正文身份 |
| 21 | Pocket restart lifecycle README | 元数据/正文身份 |
| 22 | 研究与实现总README | 语义全文；独立报告另存 main_bf415833_ndu_readme_review_20261221 |
| 23 | risk planning Case_Report | 元数据/正文身份 |
| 24 | STOP终点风险README | 语义全文；16个合成资格仅按原文报告 |

## 2. 对当前 NDU 输出组合设计的新增约束

**同名 NDU 必须对齐具体合同。** 08引用 Hepta `5d680b8…` 的 HIA OBJECTIVE_SCHEMA 只支持 latency_ns/artifact_bytes，require_net_benefit 在缺完整模型、发现、采用、未来使用费用时拒绝。它与 private-ci `08b5ef8…` 的 ContributionSet、UtilityProfile、EvaluationPolicy及可选 scalarization 是不同链；typed evaluator先可行性，再Pareto，再可选标量化，不能把缺项视零或擅自选权。我们的仿射/递归效用、质量/费用单位、owner contribution、风险偏好都须显式映射。这是固定源码审计文档的事实，不代表本次重新核过当前已部署服务。[08固定文档](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/bf415833ae2fc2f9549a276121aed82483b87f17/research/wsp_allowed_risk_preflight_20261221_0b80/NDU_OBJECTIVE_SOURCE_AUDIT_ZH.md)

**部署函数身份应含实际算子变换。** 12显示同一E6模型中，前241缓存的两个矩阵乘法保留，后64通过AST把 MatMult 替成显式乘积求和；模型、Python、NumPy和BLAS哈希共同并不锁定算序。各事件内部 matched 比较可保留，跨事件不应声称同一 producer。后继 θ/φ 更新、旧输出重放和 HIA 动作比较均应锁实际执行实现及容差语义，不能按case换后端通过门。[12固定文档](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/bf415833ae2fc2f9549a276121aed82483b87f17/research/wsp_head196_producer_identity_20261221_0b80/PRODUCER_PROVENANCE.zh.md)

**STOP需要独立而可定价的风险表达。** 24讨论的特定四头接口给出 Q_STOP=0、Q_SUBMIT=±(2p−1)，所以实数下STOP没有严格最大间隔；p=1/2及continuation非正时仍可因首平局选STOP，不能说完全不可表示。若需准确belief同时风险弃权，必须独立风险偏移/通道或不同参数化，并计新增费用。这不是所有Hepta actor的结构限制：本轮原96×3自由线性STOP头不受该固定±公式约束。[24固定文档](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/bf415833ae2fc2f9549a276121aed82483b87f17/research/wsp_stop_terminal_risk_20261221_0b80/README.zh.md)

**完整延续、真实占用、风险和独立law必须一起评价。** 22中的根不可达局部编辑、终点belief修正后过早提交、joint-C均值改善但CVaR恶化及新OOD负根，都约束“局部优化自然提升全局NDU”的主张。全表有限核规划最优不代表真实law正确，也不能把静态CVaR改称原递归效用。详细数值与固定来源已在单独22报告保留。

## 3. 代码实现仍缺哪些结果

| 对接点 | 已有文档范围 | 尚未取得的结果 |
|---|---|---|
| HIA性能→typed NDU | 接口/拒绝路径、注册profile与owner要求 | 同一真实任务的单位/价格/贡献实例、authenticated caller、selected writer、activation/release链；缺费用不能填零 |
| 四头末层压缩 | 原字不等失败、两个producer来源已定位 | 对真实A/g的拟合及最优性检查、同kernel跨组比较；12合成检查不足以替代 |
| STOP风险教师 | 原文报告16合成分布一次精确资格，且共享PMF/尾积分组件 | 305真实世界结果、真实checkpoint调用、压缩到受限共享权重、独立风险通道对照和完整DAG风险规划 |
| 生成过程训练 | 有限全Q、权重编辑和原生事务 | 四自然模态联合encoder/generator、完整θ/φ目标与梯度、独立新任务验证；SCAN与价格头不替代 |
| 生产闭环与资源 | 原生事务恢复与客户端拒绝有报告 | 服务端强制科学准入及七owner绑定；未知Colab终态和真实业务追账不能由只读对象缺失推断解决 |

索引不更新旧全树计数、不宣称新主线已通过CI或已部署上述接口。它提供阅读边界和后续整合位置；未读的21篇若需成为新证明依据，应另做全文/原件核对。

## 固定 Git 根树与测试范围

根代理已从固定 `f53bcaba29b65087c9fcf2f8fc4faba33a0ffd95` 与 `bf415833ae2fc2f9549a276121aed82483b87f17` 实际取回两份56根项表。本代理从保存回执再次逐项比较 path/mode/type/Git对象SHA：55个非research根项相同，唯一变化的根项是research。根项包括文件和目录，不是55个语义模块。完整回执17,193 B、SHA256 `50ee67870ee68641806493a79a0ed3f888fe1dd6826f92c5d08bb648ed31ee55`。

这说明本次固定两提交间研究之外的受版本控制子树身份不变，不表示实际部署环境不变、当前main已通过门禁，也不等于对所有研究后代逐行语义审核。没有为该增量重跑测试、Actor、DP、native或训练。根代理报告另行全文读25篇；本代理只把自身4篇全文与21篇身份索引记入覆盖，不叠加为重复独立审阅。
