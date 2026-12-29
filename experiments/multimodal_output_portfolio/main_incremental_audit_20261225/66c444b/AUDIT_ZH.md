# main 66c444b 增量独立审计：低尾 Farkas、共同历史策略与来源边界

## 1. 结论与覆盖

本次审查固定于 hepta-private-ci 的 `0ba77fe1205dcee1074c200341fbf7996fa9bb68 → 66c444b053b10aacdb79e3ad444b78071cf644cf`，一个提交、25 个路径：23 新增、2 修改、0 删除。全部 Git 文件原字已经正常连接器取回并逐 Git blob SHA1、字节数和 SHA256 核验；新增源、协议、证明、报告与保存结果均已审阅。总报告未修改部分沿用此前对 0ba77 原文的完整审读，本次完整检查全部变更 hunk、当前 §5.1 及其上下文和第14节；没有把历史阶段叙述当作本批新运行。25 件共 336,702 B、4,075 行，其中4个 Python 文件1,389行。另核对7件固定来源，共318,931 B。

在明确的固定源模型和条件信息合同内，未发现使新 Farkas 接受逻辑、原未收紧 x/z 上界映射或保存结果失效的数学／实现阻断。可以保留原字合入，再单独修正一个确认的旧文案问题：

**总报告 §5.1 仍把一个风险预算称为“保存 F64 的精确值”。本提交没有修正此句。** 该有理数不是单个 binary64 值；精确分数、门限和证书无需改变。完整 old/new 字串见 `EXACT_F64_WORDING_ADDENDUM.json`。

本轮没有运行任何原研究模块、LP、模型、PMF、梯度、策略或私有数据重放。唯一执行是标准库源文件材料化、AST语法解析、公开 JSON 标量／身份对账；它没有读取私有矩阵、完整系数向量、原世界或checkpoint。原作者的 5,876 列科学结果和另一实现的 8,814 列复核结果是已有证据，不记作本代理的新计算。

固定源入口：[本次25路径提交](https://github.com/TrillionniumFoundation/hepta-private-ci/commit/66c444b053b10aacdb79e3ad444b78071cf644cf)。完整成员及精确身份见 `SOURCE_INVENTORY.json`；合入守卫见 `MERGE_PLAN.json`。

## 2. 完整矩阵与低尾精确证书

### 2.1 维度与自由变量确实一致

原固定 η=(1,1) 构造器 `two_law_eta1_lp/joint.py` 已额外从固定 Git 取回，19,176 B，SHA256 `0628ebc599ef5a66915e84ee6ff7edc0807e98d7f4913da6f75d7ae182b22a2d`，与历史证明引用的 `original_joint.py` 完全相同。该源码的 `matrix` 明确生成：

- 1,453 个 primary state/action 占用量 x；
- 五个缺陷child各三个终端动作，共15个非负z；
- 一个**自由** τ，总变量1,469；
- 396条 primary_flow 加5条 terminal_component_mass，共401等式；
- 15条 z≤x、15条 secondary_nonnegative、两law各3预算、2增益、1质量行，共39不等式。

新保存的区间矩阵严格解码为401等式、43不等式、τ索引1468。新增源检查唯一行标签、严格递增且不重复的列索引、非零存储系数、规范既约有理数、位宽与无尾部字节。它另外逐项检查质量行确为所有1468非负变量系数1、RHS=8、τ系数0；只允许两条gain行带τ且各系数+1。因此没有把自由τ偷偷改为非负变量。

区间阶段的43行是被保存二进制和独立复核器实际验证的合同。**从39行原构造到区间43行、局部条件hinge和尾约束的具体转换源码 `TAIL_INTERVAL_BUILDERS.py` 本轮未取得**；其SHA与文档依赖被准确记录。不能由“43”这一计数自行声称已重审全部来源变换。详见第5节。

源码：[原401/39构造](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/66c444b053b10aacdb79e3ad444b78071cf644cf/research/wsp_continuation_20261225_3b67/two_law_eta1_lp/joint.py)；[新完整解析器与提案](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/66c444b053b10aacdb79e3ad444b78071cf644cf/research/wsp_continuation_20261225_3b67/var_tail_farkas/FARKAS_BUILDERS.py)。

### 2.2 证明方向与数值提案分工正确

等式权重y自由、不等式权重w非负。完整组合 C=Aeqᵀy+Aubᵀw、R=bᵀy+dᵀw 若满足所有非负列C≥0、自由τ列0、R<0，就与任意原可行点矛盾。两gain权重和须为0，而它们均非负，故把两gain权重固定为0有精确依据。

固定解析臂先取secondary mean与strict-tail组合，逐个x列确定R比值，再由原15条secondary_nonnegative行精确消去对应z。实际解析臂合法而右端为正，未伪称成功。唯一数值臂是845个变量、1469个不等式的归一提案；它不重新求原策略primal LP。即使求解器状态不佳，只要返回的完整向量有限，也仅被视作提议：各binary64字转Fraction、w非负裁剪、gain归零、规范化，然后重新计算**原**矩阵全部列。

质量修复 r=max(0,−min C) 加到原sum(x,z)≤8行，给每个非负列加r、RHS加8r、τ不变。修复后不再宣称提案LP的归一约束仍成立，最终要求重新计算后的全部列和严格负RHS。该区分正确。求解器曾删去小矩阵项，最终证书并未把删项矩阵当作证明对象。

保存结果为：

| 对象 | 已保存结论 | 精确／显示值的角色 |
| --- | --- | --- |
| 解析低臂 | 非负组合合法、反证失败 | RHS约 +0.004222359241089468 |
| 数值低臂 | 完整原矩阵严格反证 | RHS Q64=[−582758649880877881,−582758649880877880]/2^64 |
| 高区间 | 旧负目标上界，经另一实现复核 | 约 −0.022840112330540095 |
| 中心U11 | 旧正目标上界，继续继承 | Q64=[305462,305463]/2^64 |

前两行的RHS是线性组合右端，不是模型收益；只有符号承担低区间反证。新结论为固定来源合同下 0≤supτ≤U11，U11严格为正，约1.655913901558302×10⁻14。没有推出精确最优=0。

### 2.3 运行入口和失败合同

`RUN_FARKAS.py` 先绑定14个保存输入、原完成状态和after回执、184+1+7覆盖、压缩／规范矩阵身份；科学源／协议的after门通过后才组装新全域结论。v2只把“向量转换无可用提案”视为可恢复拒绝；证书、写盘、来源和资源错误进入失败路径并将新上界置null，避免v1宽catch吞掉真实失败。

该程序承诺的是已经落盘的前缀，而非硬杀后恢复内存。数值solver返回后，phase日志和序列化仍是顺序操作；磁盘／资源异常可留下不完整前缀。公开合同已经明确这一局限。本轮成功记录不能外推成任意失败时所有返回原字均保证保存。独立复核器也以最终保存arms和计数为准，没有无限制容错承诺。

请求的512 MiB、1 CPU、75秒与实际RLIMIT_AS=1 GiB、CPU45/50、alarm60分别记录；没有把请求字段冒充已验证cgroup enforcement。原科学计数是1矩阵、1提案LP、2组合、5,876列、69,000稀疏项；随后独立核验是2矩阵、6向量、8,814列、102,656稀疏项、2,664 RHS项。这两份成本不能互相替代。

## 3. 共同历史策略是否真的包含在旧矩阵中

对原 `joint.matrix(...,tightened=False)` 的逐字核查支持证明的关键点：它没有加 z=x_parent·π(a|当前节点) 这种Markov因式分解约束。历史策略完全可以根据入边历史选择不同终端动作。

在固定规范历史、共同策略机制、law独立且环境独立的内部随机性下，同一完整路径的动作因子在两law似然比中消去。普通边有ρ_vT0=ρ_uT1，因此路径比率望远镜为ρ_v；五条例外边均位于最后一步、T0=T1=1，因此经例外e到child的历史比率为ρ_v−g_e。

把z_e,a定义为“经例外e进入child，随后选择终端a”的primary历史占用，便得真实secondary占用 y_v,a=ρ_v x_v,a−g_e z_e,a。旧源码确实使用同一lift系数：x乘ρ、z乘−g。五个分量等式sum_a z=x_parent、十五个z≤x、十五个g z−ρx≤0，均由真实历史占用满足。有限tick0…6最多7次逻辑call，而tick5的五个例外事件互斥，所以sum x+sum z≤7+1=8。这里没有把外放松所有点反向宣称可实现。

这个扩展有两个不可省略的前提：

1. 可用历史限于原增广节点／行动及这些转移编码的观测。聚合边后的额外事件标签、独立传感、host计时、跨episode真值或law身份oracle均不在类内。
2. 在给定规范节点与终端行动后，完整历史条件下的终端奖励核仍必须是原K_l。按state汇总的经验均值不足以证明这个条件，更不能借此断言真实市场的条件独立性。

在这两个前提下，mean、固定η hinge、尾质量、calls及终端PMF由占用线性恢复。单law primary筛选可用该law内的Markov化证明其上界，不需要把两law分别Markov化成两个不同策略。secondary有限支撑按低184／中心1／高7覆盖；低反证、高负上界、中心U11便约束所有满足原预算的共同历史策略。

扩展不覆盖tightened=True的L11策略恢复、2D/40D/12D收紧充分条件或真实物理CPU费用。ρ加权平衡也不等于T0=T1；tick2旧反例仍说明law可区分。文稿没有把五个终端小残差误作全路径TV上界。

证明来源：[COMMON_HISTORY_SCOPE_PROOF](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/66c444b053b10aacdb79e3ad444b78071cf644cf/research/wsp_continuation_20261225_3b67/law_observation_scope/COMMON_HISTORY_SCOPE_PROOF.zh.md)。本轮独立核到了旧未收紧矩阵的实际x/z生成源码；没有重建其私有图系数。

## 4. 公开结果的独立只读对账

本代理的 `READ_PUBLIC_METADATA.py` 没有导入上述科学模块。实际metadata作业 `1a2af5bbeb5-d253-2a08d` 已正常exit0、输出完整且持久，完成：

- 25个本次文件和7个固定来源的Git blob SHA1、长度、SHA256逐字核验；4个本批Python仅AST解析。
- 原公开11项PUBLICATION_MANIFEST匹配；已公开的runner依赖成员与协议来源哈希匹配。
- ROOT_AUDIT_RESULT 原43,288 B、SHA `4731efddbc857165698364c6b7ebb3c4093be0a1d7b522a182d647a937542309` 与原执行回执逐字相同。
- 公布的18个完整有理数记录，重新检查既约分子／分母、规范二进制哈希、Q64外包围与浮点显示；三臂R_after=R_before+8r、min_after=min_before+r=0、严格符号，以及U11正上界顺序均一致。
- COMPACT_RESULT所载标量身份与原独立结果一致；6×1469、4×17250+2×16828等计数算术一致。
- 新METHOD_COST_RECEIPT四组fit字段、stage CPU和总CPU，与其固定Git原RESULT逐字段一致。

这是公开标量与身份的复核，**不是本代理重新计算8,814列**。根代理已有的独立复核器确实自行解码两矩阵、按转置列重算三个组合并比较六个完整向量；其源码与原保存结果已经全读，但那些大私有矩阵／向量本轮没有取回。

精确readback清单见 `PUBLIC_SCALAR_READBACK.json`。它使用原十六进制与十进制字符串，不把超过2^53的Q64整数先转成JavaScript Number。没有重新求解、重评策略或打开旧世界。

## 5. 公开投影与继承边界

`PROTOCOL.public.json` 是替换两个私有路径后的说明投影；`ROOT_AUDIT_PROTOCOL.public.json` 替换了66个输入角色的路径。两者保留实际已执行协议的SHA，但都明确不是可直接运行的协议。不能把public投影的哈希当作当次执行协议的哈希，也不能用placeholder路径运行后宣称重现。

公开文件不足以从零复现来源模型证书：

| 依赖 | 本轮状态 | 可支持的判断 |
| --- | --- | --- |
| original_joint.py | 固定Git原字已取得，SHA完全吻合 | 实际401/39/1469、x/z lift和未收紧约束已核 |
| TAIL_INTERVAL_BUILDERS.py，SHA1a41efa3… | 仅有相对路径、协议身份和旧独审记录；未取得完整原字 | 区间系数来源继续继承，不伪称本轮逐行核验 |
| 两份规范矩阵、六份全列向量与全部权重 | 私有原件，本轮未打开 | 公开报告及独立复核器可审；完整列正确性引用原保存复核 |
| primary全η筛选、center U11对偶、root基准可行性 | 原冻结证据继承 | 新反证不能单独替代这些前提 |
| 原world、终端K_l与观测图构造 | 本轮没有重新解码／生成 | 同历史扩展是显式模型条件证明，不是真实世界验证 |
| DESIGN_PROTOCOL.json与SUPERSEDED_PRELAUNCH_V1.json | 被runner来源表引用，未在本批公开目录 | private完整来源包依赖仍保留 |

原Farkas完整包被报告为52成员、6,395,409 B、SHA `8c8076c48d09b951aa68cfa2140701201d16bf9677c2348ad25505bbe3073bb2`；14个原输入以固定身份引用，未重复装入该包。独立复核另绑定66输入角色。因此既不能说“一个公开ZIP含所有重现依赖”，也不能把对public摘要的审核扩成对整个私有闭包的重新执行。

本轮没有猜测私有路径、广搜凭据或重建缺失矩阵。父代理也没有已确认的TAIL_INTERVAL_BUILDERS完整远端locator。该限制是审计覆盖边界，不会伪造为已解除。

## 6. §5.1 的精确F64措辞确实尚未修正

当前新总报告第367行仍为：

> 原预算是保存 F64 的精确值 `75660473739824333/72057594037927936`，不能用显示数字 1.05 对应的有理数 21/20 替换。

分母是2^56、分子为奇数、数值位于[1,2)。该区间binary64格点间距为2^-52，所以它不可能是单个binary64字的精确值。本轮标准库只读核验也确认 Fraction(float(q))≠q，且q≠21/20。

固定Git的 `root_coin_math/SOURCE.py` 实际先要求旧CVaR记录的Q64上下端点相同，再由该整数除以2^64恢复cap，并与冻结baseline_CVaR相等；它没有从某个单独浮点budget字恢复这项值。因此建议仅替换该句为：

> 原预算由已保存风险记录中相同的 Q64 上下端点恢复为精确有理数 `75660473739824333/72057594037927936`；该值并非单个 F64 字的精确值，也不能用显示数字 1.05 对应的有理数 21/20 替换。

后面的primary触边和secondary余量保持原文。精确分子、分母、阈值、任何来源结果和科学计算都不改。精确唯一old/new全段及原blob守卫已给出，合入原上游blob后再作独立文案修补即可。此问题不推翻原精确预算或新Farkas证书。

## 7. 方法成本与六模块接口

新成本澄清准确。固定 `fit_actions.py` 的direct每步显式计算解析梯度，使用active-set二次子问题和方向导数线搜索，且实现存在projected-gradient fallback。两份既有direct结果的fallback计数都为0，但这不能改写为严格“无梯度”。model_backward_calls=0、optimizer_gradient_steps=0描述其实际执行类别，不排除解析梯度参与。

四组旧fit CPU分别0.040002420、1.202912333、1.254493062、183.023541791秒，完整旧研究CPU327.955244917秒；本次公开派生记录与固定原RESULT全部字段一致。只比较fit环节不能得出整个系统同倍数加速，更不能把教师／特征／支持／选择和失败开销抹去。来源：[原159拟合实现](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/67221fa3731fb8c7ab0ac6faf2f7efea988533da/research/wsp_action_programming_20261225_e16e/action_repair/fit_actions.py)。

六模块表与两个固定引用原文一致：E6的33 mass／9 bank／43 public、HCSNQ001完整400状态、其他Q24／TaskHeadNative／Pocket4是不同profile。Laya的PRICE／ACT、监督正确性、Q32权重和norm gate不自动对应金融Call/Put、WAIT/READ/REPAIR、全局NDU或在线PnL。额外读取的MODULE_MAP明确active_serving_identity_verified=false和cross_model_semantic_equivalence_verified=false；本轮没有刷新checkpoint、服务身份、实际市场状态或数据链。

这些澄清有助于避免把同名词语当作已接线能力。它们没有提供新encoder、生产decoder、全模态训练收益或Merton式全局解。

## 8. 合入建议与实际审计产物

推荐保留上游25件原blob后合入独立审计，再对§5.1作单独文案提交。基线守卫：

| 修改路径 | 必须匹配的0ba77旧blob | 拟合入66c444b新blob |
| --- | --- | --- |
| Hepta_WSP_Research_20261225_ZH.md | 48e2e9e2b863a8c26d926a414d27f919092483b0 | 258f221110034808ef7ca0f79a94ea9b69995dd6 |
| README.zh.md | ba65aeee290bb3d38e40917c5e326b4053ee813d | a707226165773d326421a95d529bc584d20c9274 |

另外23项要求目标路径尚不存在；任何已有并发变更都应由root显式审读，不覆盖。完整路径／blob／mode已在MERGE_PLAN，Git与ref写入只由root进行。本代理没有改上游源、原结果、私有原件或分支。

本次完整审计目录为ROG `/home/qian-qi/work/ndu-main-66c444-audit-29c21622-20261225`。源材料与审计将按项目Git存储例外保留；没有反复尝试已失败的Library认证路线。报告、逐成员身份、合入计划、公开标量复核、文案增补与metadata执行原回执均单独保存。完整来源归档仅含已获授权Git文件和本轮审计，不包含私有模型输入。

**本批真正新增的闭合**是低区间精确反证及条件共同历史策略范围证明；**仍开放**的是public-only完整来源重现、其他信息／目标／费用下的能力、生产数据链、全模态性能、以及这套有限CVaR合同与一般神经微分效用的关系。正U11上界保留原精确意义。
