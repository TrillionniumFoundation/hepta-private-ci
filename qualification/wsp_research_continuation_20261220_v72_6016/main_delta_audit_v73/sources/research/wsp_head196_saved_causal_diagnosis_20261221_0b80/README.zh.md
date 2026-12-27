# Head196 保存工件因果诊断：表示冲突、动作间隔与根收益退化

本次诊断完整成功，**原七个权重候选的质量拒绝结论保持不变**。它解释了为什么受限二次拟合已经近优、四个头的误差也降低，端到端收益仍变差。新证据包括六组精确表示冲突，以及一个确定可达的 Continuation1→Continuation2 首次分歧反例。没有新增模型前向、训练、DP、PMF 或样本。

完整主事件为保存诊断 v3，唯一 job `1a29b352b6c-d253-6c2d`，durable `succeeded / exit 0`，post-fsync 资源门通过。此前 v1、v2 和小型 I/O 资格的失败都保留，未改写成成功。

## 一、最重要的结论

1. **MSE 目标与决策质量存在具体错位。** 联合 196 编辑在四个头上都降低了保存目标误差，非最优动作状态数从 31,064 降到 29,276，但 own/learned 与 independent 两 law 的平均根收益分别下降约 0.04396 和 0.03477。
2. **有一个明确的可达错误边界。** development_174/state18 的父动作是 Continuation1，联合编辑改成 Continuation2。首次分歧概率为 1；该 world 的 own legacy 根损失约 0.74022，精确 regret 分解全归于 Continuation，terminal 分量为 0。
3. **固定读出有局部信息障碍。** 134,211 个状态产生 83,950 个精确 H48+mask 输入；其中六组、共 13 个成员的完整 teacher 最优动作集合交集为空。任何只读取该相同输入的确定性读出都不能同时在这些成员上达到各自 teacher 最优。
4. **这不是“根收益不可能提高”的证明。** 六组冲突的结论只覆盖这些同输入状态；本事件没有把它们全部宣称为根可达，也不否定其它状态上的改进。
5. **继续降低同一 MSE 不是已经证成的修复方向。** 旧联合直接解与 PGD500/2000 的全部 134,211 个实际动作相同。更合适的下一研究是固定 belief，只编辑 147 个 Continuation 参数，并显式保护父策略安全动作和风险条件；目前仍是提案。

本报告的均值表使用旧研究保存的 **legacy** 根价值显示值，风险字段来自原完整 PMF。二者分别引用；没有把 legacy regret 与 canonical PMF 混成一个未经证明的风险恒等式。新的 safe-anchor 方案将使用已保存的 canonical 父 value 与同口径 PMF/费用。

## 二、冻结输入和计算范围

原研究：[固定 305 世界的 Head196 对照](https://github.com/TrillionniumFoundation/hepta-private-ci/tree/ee71992b317f7af6de27b6fd554d91e5303804c3/research/wsp_ownc_head196_comparison_20261221_0b80)。

| 项目 | 本次范围 |
|---|---:|
| 已曝光世界 | 305：development177 + previous_validation64 + new_confirmation64 |
| 状态 | 134,211 |
| 已封存候选 | 7 |
| 候选状态记录 | 939,477 |
| 精确 H48 输入字核对 | 6,442,128 |
| 新 Actor / hidden / head forward | 0 / 0 / 0 |
| 新 fit / optimizer / DP / PMF | 0 / 0 / 0 / 0 |
| 新世界 / 生产采纳 | 0 / 0 |

七臂为 direct_q147、direct_belief49、direct_joint196、pgd20、pgd100、pgd500、pgd2000。全部参数、实际 tail、动作、父 E6/R3 value、PMF、own-C teacher 和 source 都来自原已封存资料。本次没有根据诊断结果改动参数。

原输入 ZIP 为 152,472,944 B，SHA256 `0576c1d712ce8b852742250d255b7dd4a9e111121a8a59cddce72fdc6f1c4641`。它已经独立存入 Library，当前诊断档案不重复塞入这 152 MB。完整依赖身份见 [EVIDENCE_INDEX.json](EVIDENCE_INDEX.json)。

新 manifest 为 6,128,785 B，SHA256 `bd1af650be939e7929250246099856100105bdcaceadbd7755597180f00b5d52`；冻结协议 SHA256 为 `a873752500e948d3cda7a41556ce746d19787616a1fce7177b65f967c6ab1eae`。协议文件名仍含 DRAFT 是当时冻结的原名，其精确字节和唯一执行授权由回执绑定，未事后改名冒充另一协议。

## 三、降低误差为什么没有改善根价值

下表显示每个头的 world-equal、quarter-weighted half-MSE。它由保存 F64 字精确 dyadic SSE 计算每个 world 后显示聚合，**不是旧存储 Gram 正则化 objective 的另一个精确重算**。Q1–Q3 仅计合法行，belief/logit 计全部行；保留原目标和 clipping 来源。

| 策略 | Q1 | Q2 | Q3 | belief logit | 非 teacher 最优状态 |
|---|---:|---:|---:|---:|---:|
| E6 | 0.01088743 | 0.01078518 | 0.00701499 | 0.01477490 | 31,064 |
| direct_q147 | 0.00351110 | 0.00452002 | 0.00303332 | 0.01477490 | 32,049 |
| direct_belief49 | 0.01088743 | 0.01078518 | 0.00701499 | 0.00864387 | 28,279 |
| direct_joint196 | 0.00375246 | 0.00473564 | 0.00324976 | 0.00978191 | 29,276 |
| pgd20 | 0.00473828 | 0.00545154 | 0.00396519 | 0.01082916 | 30,454 |
| pgd100 | 0.00370897 | 0.00472538 | 0.00324994 | 0.00982664 | 29,361 |
| pgd500 | 0.00375243 | 0.00473564 | 0.00324974 | 0.00978196 | 29,276 |
| pgd2000 | 0.00375246 | 0.00473564 | 0.00324976 | 0.00978191 | 29,276 |

这些汇总包括所有状态，不能把对不常访问状态的修正和根路径上的一次错误等量解释。所有八条保存策略在本批输入上的 selected exact-tie 行数均为 0；这不表示间隔普遍很大，更不证明换数值 producer 后仍无平局。

原质量和本次保存聚合一致：

| 候选 | own legacy 平均根增益 | own 负根 / CVaR95 更差根 | independent legacy 平均根增益 | independent 负根 / CVaR95 更差根 |
|---|---:|---:|---:|---:|
| direct_q147 | −0.05181666 | 165 / 208 | −0.04545734 | 164 / 208 |
| direct_belief49 | +0.00682227 | 31 / 21 | +0.00941307 | 27 / 21 |
| direct_joint196 | −0.04396126 | 166 / 210 | −0.03477167 | 161 / 209 |
| pgd20 | −0.04418008 | 159 / 202 | −0.03524803 | 154 / 201 |
| pgd100 | −0.04787079 | 172 / 214 | −0.03815281 | 165 / 213 |
| pgd500 | −0.04396126 | 166 / 210 | −0.03477167 | 161 / 209 |
| pgd2000 | −0.04396126 | 166 / 210 | −0.03477167 | 161 / 209 |

belief49 的平均值虽为正，仍有负根和风险退化，不能据均值单独接纳。所有候选原拒绝继续有效。

完整分层、原精确每-world 身份和显示聚合保留在 [DISPLAY_AGGREGATES.json](event_v3/output/DISPLAY_AGGREGATES.json) 及每个 world 的 STATE_METRICS/CAUSAL_IDENTITIES 中。没有把两个已曝光的 64-world 审计集重新称为未见验证。

## 四、development_174/state18 的具体因果反例

首次分歧见证固定选取最负的 20 条项。它们是**同一 world/state 的五臂 × 两 law × 两种 value 语义**，不是 20 个独立失败样本。

父动作是 1，联合候选动作是 2，own-C 最优集合只有动作 1。首次分歧质量为 1。保存 teacher Q1 为正、Q2 为负，且 Q3 不合法；源中保留完整有理数，不用小数符号近似代替其比较。

| development_174 项目 | E6 | direct_joint196 |
|---|---:|---:|
| own-law 可达状态 | 9 | 11 |
| 可达且非 teacher 最优状态 | 0 | 5 |
| own legacy 总 regret | 0 | 0.7402208371551873 |
| terminal regret | 0 | 0 |
| Continuation regret | 0 | 0.7402208371551873 |
| inclusive calls | 7 | 7 |
| CVaR95 相对 E6 | 0 | 约 +0.22 |
| 全状态非最优计数 | 57 | 48 |

这一个 world 中，四头误差全部下降，非最优状态计数也下降，根表现却严重变差；调用数没有增加，因此不能把此例解释为“调用更多所以损失更大”。联合编辑真正破坏了可达动作边界。

相同首次分歧的 independent 根贡献约为 −0.6957377774573158。legacy 与 canonical 的完整 Fraction 身份分别核对；显示末位可能因各自保存语义而不同。

belief49 在这个 world 保持父 9 个可达状态、首次分歧为 0，根价值和风险不变。pgd20 则有不同机制：own 损失约 0.57767，其中 Continuation regret 约 0.25572、terminal regret 约 0.32195。不能把所有臂都归为同一种故障。

详细来源：[首次分歧见证](event_v3/output/WORST_FIRST_HIT_WITNESSES.json.gz)、[该 world 的精确因果身份](event_v3/output/development_174/CAUSAL_IDENTITIES.json.gz)、[状态误差和动作记录](event_v3/output/development_174/STATE_METRICS.json.gz)。

## 五、两类精确恒等式及其边界

### 首次分歧

在相同冻结概率律下，父 E6 与候选在首次动作分歧前具有相同前缀。诊断核验：

`candidate root value − E6 root value = sum(first-hit mass × conditional candidate-minus-E6 value)`。

两 law、两种语义、305 world、七候选，共 **8,540 项根恒等式全部通过**。首次分歧条件价值包含该点之后所有策略差异，不是孤立一次动作的即时因果效应。本恒等式只相对 E6，未套用给 R3。

### own-C regret 与访问权重

只在 own/learned 的 legacy teacher 合同内核验：

`C root optimal value − policy root value = sum(policy occupancy × (C value − C Q(selected action)))`。

父 E6/R3 的 610 项身份、候选 2,135 项身份、相对两父的 4,270 项 terminal/Continuation 分解全部通过。终点类别为 0/4/5，Continuation 为 1/2/3。

此处没有重新传播 occupancy、计算 value 或求解 teacher max-DP；使用既有封存量做 exact arithmetic。也没有声称 own-C 是 independent law 的最优解。CVaR 的非线性没有被拆成 additive regret；风险只引用原完整 PMF 的结果。

## 六、六组精确表示冲突

key 包含完整 48 个 F64 字（384 B）和六位合法 mask。源码确认读出没有另一个动态输入可用。对每个相同 key，取全部成员的 teacher 最优动作集合交集；使用完整最优集合而不是任取一个 teacher label。

| 世界 | 冲突状态见证 | mask bits | 最优动作冲突 | 组成员数 |
|---|---|---:|---|---:|
| development_000 | 29 / 46 | 55 | 2 / 1 | 2 |
| development_000 | 35 / 52 | 55 | 2 / 1 | 2 |
| development_001 | 14 / 20 | 55 | 1 / 2 | 2 |
| development_077 | 30 / 31 | 55 | 1 / 2 | 3 |
| development_114 | 5 / 8 | 59 | 1 / 3 | 2 |
| previous_validation_056 | 5 / 8 | 59 | 3 / 1 | 2 |

第 4 行用两个冲突见证即可证明该三成员组交集为空，未伪造第三个状态编号。六组总共 13 成员。五组来自 development177，一组来自已曝光 previous_validation64。

证明很直接：相同 key 的固定确定性读出只能产生同一个动作；若各成员最优集合交集为空，这一个动作无法对所有成员都最优。该限制甚至不依赖末层是否 affine，但依赖“固定读出只用此 key”的实际接口。

这不证明全局根目标不可改善，也没有定位冲突究竟由原 X85 丢信息、W1 压缩还是 tanh/数值饱和造成。进一步定位需要另一个冻结的只读输入研究，不能从这六组直接跳到“必须扩大模型”的结论。完整原字见 [REPRESENTATION_ALIASES.json.gz](event_v3/output/REPRESENTATION_ALIASES.json.gz)。

## 七、一个有限范围的成本证书

原 joint196 在全部 305 世界上，两 law 的 mean legacy 根增益均负，而 inclusive-decision 调用增量均正：own 约 +0.91379，independent 约 +0.91264。

因此，对明确限定的目标

`J = mean legacy task value − kappa × mean inclusive decisions − edit_cost / reuse`

若 kappa>=0、candidate-only edit_cost>=0、reuse>0，joint196 的增量严格为负。任务费用已包含在 V 中，不再重复计价。

这是 [AFFINE_MEAN_PRICE_CERTIFICATE.json](event_v3/output/AFFINE_MEAN_PRICE_CERTIFICATE.json) 对保存精确符号的证明。它不涵盖任意 NDU、不同资源归因、风险函数或生产价格，也不把未知价格当零。原生编辑和回滚成功不能取消这个质量拒绝。

## 八、执行、失败与完整计账

| 事件 | 实际结果 | 已发生科学范围 |
|---|---|---|
| diagnosis v1，job 1a29b1bd508-d253-6a56 | exit 1；ZipFile 惰性 cp437 导入与清理根目录 fsync 不在原 scope | 0 world/state 科学读取 |
| 第一次微型 I/O 资格，job 1a29b218975-d253-6aa1 | exit 1；自有 fixture ZIP 成员名不符合 CAS Reader | 0 实际世界/模型 |
| 修正的微型 I/O 资格，job 1a29b2782c5-d253-6aeb | exit 0；Reader→writer→fsync→terminal 闭合 | 仅 21 B 自有 literal |
| diagnosis v2，job 1a29b2c666b-d253-6b2f | exit 1；误把 baseline PMF 当作含 calls 字段 | 已分析 368 父状态、2,576 候选状态；0 完成 world |
| v3 结构资格，job 1a29b311f54-d253-6b7d | exit 0；首 world 的 91 份资产 keys/shape/type/pin | 0 Fraction/F64 unpack/SSE/firsthit/DP |
| diagnosis v3，job 1a29b352b6c-d253-6c2d | durable exit 0，post-fsync 资源通过 | 完整 305 world / 134,211 states |

v2 的真实重复成本保留：CPU 0.213251596 秒、wall 0.283963794 秒、RSS 79,920 KiB，输出 4,032 B。它并未产出完整首 world 两份分析结果，因此 v3 重做这 368 个保存状态的诊断，而不是重复模型/DP。

v3 的 schema 修正只把 calls 来源绑定到原 baseline SUMMARY，并逐 case 校验身份；四个其它科学模块保持原字。协议的路由 metadata 还有一个独立纠正：旧复制字段把 manifest bytes 写为 6,079,018，改为实际 6,128,785；原路由字节保留，protocol/运行 args 未变。

完整 v3 post-fsync 计账：

| 指标 | 实际值 |
|---|---:|
| CPU | 35.778706175 s |
| wall | 39.911972210 s |
| max RSS | 181,412 KiB |
| 输出含 terminal | 3,239,642 B / 620 files |
| exact SSE terms | 1,881,080 |
| Fraction parses | 8,200,697 |
| bounded Fraction adds | 4,194,209 |
| bounded Fraction multiplies | 274,918 |
| first-hit terms | 615,820 |
| physical asset reads | 18,384 / 152,883,257 B |

所以“零新模型/DP”并不等于零计算。所有上述保存算术、资格、失败、传输/封装都有独立范围，不把直接 solver 的 0.0 粒度计时当零成本。

资源选择先查正式 Colab/Kaggle CPU 元数据。Colab 可用但既有合法 private profile 为单文件 4 MiB、总量 8 MiB、45/46 CPU、60 wall，无法容纳冻结的 152 MB archive 和 6 MB manifest；Kaggle 返回 HTTP_ERROR。因此按根批准使用独立 ROG CPU 任务，没有拆包绕过 profile、借用 owner 不明会话或重启旧 UNKNOWN 任务。

## 九、下一研究的边界

下一方案只提出：固定 belief 和 H48，把 own-law reward unsafe 动作限制在父 anchor 以下；再做固定父根 CVaR hinge 的消融。参考目标为已封存 q147 差的欧氏投影，避免纯保持约束下零编辑最优被包装成能力提升。

这些都是充分条件，可能保守地拒绝实际有益策略。回到父动作只算恢复基线。新 reward safe 必须使用 canonical 父 value、同一转移/收费语义；现有完整 canonical values 已保存，不用 legacy 混配。hinge DP 是新增计算，尚未运行。

开发 177 与两个曝光 64 均保持原边界。新候选、预算、failure rules、允许输入和完整历史 signature ledger 冻结前，不取新的验证熵。independent law 只能在候选 seal 后评价，不能暗中作为规划或拟合输入。

运行库机制另有独立成果：[F64 实际 196 参数原生事务资格](https://github.com/TrillionniumFoundation/hepta-runtime/tree/323844955219b62b509b3e8b7bf3c1507b053544/research/wsp_f64_actual196_qualification_20261221_0b80)。它验证了 14 次 MCP 请求、196 个参数字修改、质量拒绝及原生逆序恢复；没有因此生产部署或接纳本研究的失败候选。

## 十、复核与归档

主结果 SHA256：`f4968cbf27d087d885eaa6089b3f537d6609fa4b33cf6b75416e76aa6fecca45`。
terminal SHA256：`17683b15d49b247e75c1f5d07d5d9d195c7aa4c35fabecd2cf79a09362b01da6`。
输出 manifest SHA256：`938adf19bcbab783eb0392dba338e83eaf302f1b34008c7f526962a2e0472317`。

完整远端诊断档案 6,535,770 B，SHA256 `48a066dd6a628da677cac476fc499ed4fa59f7350ed6b07cd0fd8d45df8cccfe`，含 695 个成员。已固定同一 version 分 100 块回收；块 SHA、全包 SHA、ZIP CRC、安全路径以及 EVIDENCE_INDEX 中 694 个逻辑文件的 size/SHA 全部核对。本地传输曾有只读连接超时，只恢复缺失传输块，没有重新执行任何科学事件。

最终交付包包含全部 v1/v2/v3 source、输入 manifest、修正与结构资格、原失败、全部 305 世界的输出、durable 记录和本报告。Git 保存可审源码与关键结果，完整大 manifest 和逐世界证据保留在 Library 档案；还原输入需要 EVIDENCE_INDEX 指定的原 152 MB 科学档案。不得把 Git 子集说成独立包含全部原 checkpoint/输入。

本次结论是“故障原因得到更具体、可验证的定位”，不是“七个候选已经改进模型”。参数修改、数值资格、目标质量和生产权威仍分别验证。

