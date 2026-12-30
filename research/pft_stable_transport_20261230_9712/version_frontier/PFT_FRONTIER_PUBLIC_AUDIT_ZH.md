# PFT 当前理论与本轮研究：公开审计投影

## 范围与结论

**hepta-papers 为私有仓库，hepta-private-ci 为公开仓库。** 本文件只公开任务相关结论、版本标识、必要哈希和引用。不附原始论文/源代码、完整分支清单、私有输入或运行目录。私有 GitHub 链接仅供已有权限的读者核查。

当前 PFT/R17 已覆盖已知系统控制、有限边界求解、固定表示的读出逆解和有条件的 greedy 序列归纳；没有证明仅凭一个自然语言 I/O 对即可唯一恢复未知全部权重。已有理论、实例化、存储验门和真实自由解码必须分别计数。[研究目标][OBJ]、[已有 greedy 定理][TW]

## 1. 版本矩阵

下列原始来源统一属于 **TrillionniumFoundation/hepta-papers（PRIVATE）**，不是 hepta-private-ci。

| 固定版本 | 内容线 | 审计结论 |
|---|---|---|
| 0f2a366b810e0686887c23bec50a3ba81febd1e1 | main 目录快照 | 目录仍映射到历史 dee656；不是当前13稿入口。[目录][CAT] |
| dee656b7b4042edfcc254c541f87fe10a4248d2f | 历史合稿 | 旧全时域/梯度表述不能代表修订稿。[历史源][OLD] |
| c0c07b17e1a386e6e0571dfe69a8f2a30a06d63e | 修订 PFT 框架与分析 | 已明确结构性适定条件及正确梯度关系；严禁把旧错当新错。[框架][C0F]、[分析][C0A] |
| 069256a6a7e427d0cf89558fee4b64d45abd376c | 当前13稿 | 活动入口为 submissions_20261219；source/README 仍保留历史构建说明。[活动入口][ACTIVE]、[索引][INDEX] |
| 35e289d32e4ab029975ab1319e954982c2c2f8c4 | R17 研究证据 | 有限逆问题、LQ、非二次终端、二阶资格和 target_write；与13稿是不同固定内容线。[目标][OBJ] |

私有审计的95条读取回执对应94个不同原文件，Git blob 全部匹配；重复读取的研究目标文件只计一次。103个分支 head 清单只是元数据清点，不等于103个分支全文已审。原件与完整清单只留私有归档。

## 2. 当前13稿与权重逆问题的关系

本次重点核对01、03、05、06、07、08、09、10中相关定义、假设和证明；其余核对摘要/结构。没有声称独立形式化验证全部13稿。以下为最小语义定位，未复制私有证明。[当前索引][INDEX]

| 编号/主题 | 已有内容 | 限制 |
|---|---|---|
| 01 Parameter Field | 指定系统的适定条件与边界递推 | 系数、信息和终端映射已知。 |
| 02 Recursive Thresholds | 已声明反馈/切换 | 不是未知网络盲辨识。 |
| 03 Factor Acquisition | 某些端点对步长历史的有限识别 | 已知更新规则；某些顺序自由度保留。 |
| 04 Stochastic Acquisition | 指定采样律的获得时间 | 模型与采样机制已知。 |
| 05 Optimizer State | 完整状态、隐藏记忆、观测闭合和度量搬运 | 重构仍需初始记忆、系数和输入记录。 |
| 06 Action Observation | 已知响应算子的有效动作空间 | Gramian 不能由一次 I/O 免费取得。 |
| 07 Nonlinear Error | 代理/实际值比较、刷新、有限步误差 | 仍需具体误差界或实际评价。 |
| 08 Sampling Memory | 记忆/采样控制与真实训练记录 | 训练不等于 endpoint-only 权重恢复。 |
| 09 Variational Boundaries | 已知边界范围、能量路径及有限谱识别 | 已知算子；方向可保留不可辨识性。 |
| 10 Numerical Identification | 有限观测与总体收益符号 | 有限固定读数不自动确定总体质量。 |
| 11 Feedback Selection | 指定候选/成本的策略选择 | 策略唯一不等于原权重可辨识。 |
| 12 Positive Jumps | 指定奖励与阈值场 | 不是全网络参数逆问题。 |
| 13 Acquisition Evaluation | 观测和评价接口 | 没有单个 I/O 唯一恢复全权重的结论。 |

prompt 不等于 PFT 的完整初态；后向值/伴随也不等于答案文本。现有控制结论预先给定更新算子、观测和终端成本。真正有限识别结果包括已知隐藏表示与完整概率下的读出商空间、已知更新下的历史量、已知边界的部分谱信息；它们都没有消除未观测方向与相应规范自由度。[框架][C0F]、[读出逆问题][OI]

## 3. 实际记录与准备状态

本审计只读原始记录；没有新 forward、优化或旧实验重跑。

| 项目 | 核对结果 | 适用范围 |
|---|---|---|
| R17 LQ | 9组，116/116 check；5/5执行源身份匹配 | 小型已知二次数值资格。 |
| R17 非二次终端 | 37 case，450/450 check；5/5源匹配 | 指定一维积分对照，非高维大模型精确积分。 |
| observable inverse | 20配置中18个达到各自精度；两个F32失败保留 | 固定读出的保存观测验证，非全原权重恢复。 |
| conditioned inverse | 该实例选行后精度改善；此前已读取256行 | 不可据128行求解宣称查询量减半。 |
| HCSN 二阶 | 51项通过；detach二阶负控失败保留；9个正则性对照通过 | 指定可微分支，非切换面全局经典 Hessian。 |
| target_write | 6/6源码绑定；有冻结与静态准备 | 没有在本快照取得完整真实解码结果。 |
| 当前13稿新 native-memory | 12×16=192更新；16 train/8 eval的实际32-token前缀交集为0 | 独立新训练实验，不追销旧身份或证明总体优势。 |

详细原始数据保留权限控制；本公开包只列聚合计数。[LQ结果][LQR]、[非二次结果][HR]、[读出结果][OIR]、[HCSN结果][HQR]、[native记录][NR]

## 4. 本轮贡献去重与下一证据

| 本轮材料 | 可计入的增量 | 不可外推 |
|---|---|---|
| 有限 BVP | affine endpoint、SPD、保护条件展开与独立核验 | 主结构为R17已有 prox/projection 特化，不算首次一般BVP闭合。 |
| GELU局部/联合 transport | 具体物理坐标、解析 Jacobian、交叉余项和存储预算 | 一般动作约化/非线性误差门已有。 |
| 内部单行构造 | 具体非线性有限插值与保护扩展 | 最小范数限指定行/gauge/预激活，不保证小半径或未见质量。 |
| 多行激活域代理 | 可行凸代理、同域逆误差转移及上下界 | 真实权重目标未因此全局凸；数值QP状态不是严格最优性证明。 |
| 共同列 shift | 无数值QP的可行上界和范数分解 | 只在固定第一阶段后最小，不称联合gauge或全QP最优。 |
| full-body必要界 | 区分构造上界与该类任意编辑的必要成本 | 限固定捕获图，不直接延伸到原生舍入或总体质量。 |
| 稀疏target-token行更新 | 既有保护/任意score/greedy定理的实现特化 | 不是新greedy定理。 |

上述“未见已有覆盖”仅针对本次固定版本；基础线代、凸对偶、反函数方法不作原创性或全球文献首创性主张。

R17 已证明固定 deterministic backbone、untied head、逐目标前缀严格 margin 的 greedy 归纳。但原 target_write 协议固定 **0 backbone forward、0 holdout read**。新的完整自由解码必须另立身份，固定 tokenizer/图/停止规则、保存F32候选并实际回放；不能把旧线性读出准备改名为解码完成。[已有定理][TW]、[旧协议][TWP]

未见质量、固定物理预算下普遍成功、以及把采集/求解/传输/回放/更新全计价的去中心化收益仍需证据。Hepta Neuron/HIA可以承载算子和字段合同，不能补足未知观测或代替实测门。

## 5. 公开投影与私有归档身份

私有完整版主报告 SHA256：707f835fee5b608c7456e11178236f66977c5226c6c6c39027f54c62edcddfe8。

私有旧协议清单 SHA256：25b4091f231ccad51535878792afa2eb7677d336ab8d0ec0acf04f1b76a8c0d4。

私有只读结果 SHA256：1ab51c2ab3e84673def89025344992d8ad1d8e373358fc7e6b1bd6bbc1ad461b。

私有完整包 SHA256：72a83e8d6bc46e162e5adc6b75fcc5561ed67521d2d93fc438dc24dbb500fcde。**此包含私有论文原文，不得推公开仓库。** 公开目录使用独立白名单 manifest。

[OBJ]: https://github.com/TrillionniumFoundation/hepta-papers/blob/35e289d32e4ab029975ab1319e954982c2c2f8c4/research/pft_fbsde_hepta/r17_risk_boundary_20261228/SCIENTIFIC_OBJECTIVE_ZH.md
[TW]: https://github.com/TrillionniumFoundation/hepta-papers/blob/35e289d32e4ab029975ab1319e954982c2c2f8c4/research/pft_fbsde_hepta/r17_risk_boundary_20261228/target_write/source_v1/DIRECT_TARGET_WRITE_ZH.md
[CAT]: https://github.com/TrillionniumFoundation/hepta-papers/blob/0f2a366b810e0686887c23bec50a3ba81febd1e1/catalog/branch-commits.yaml#L55-L58
[OLD]: https://github.com/TrillionniumFoundation/hepta-papers/blob/dee656b7b4042edfcc254c541f87fe10a4248d2f/papers/LLM_theory/source/JMLR.tex
[C0F]: https://github.com/TrillionniumFoundation/hepta-papers/blob/c0c07b17e1a386e6e0571dfe69a8f2a30a06d63e/papers/LLM_theory/source/sections/02_framework.tex
[C0A]: https://github.com/TrillionniumFoundation/hepta-papers/blob/c0c07b17e1a386e6e0571dfe69a8f2a30a06d63e/papers/LLM_theory/source/sections/03_analysis.tex
[ACTIVE]: https://github.com/TrillionniumFoundation/hepta-papers/blob/069256a6a7e427d0cf89558fee4b64d45abd376c/papers/LLM_theory/README.md
[INDEX]: https://github.com/TrillionniumFoundation/hepta-papers/blob/069256a6a7e427d0cf89558fee4b64d45abd376c/papers/LLM_theory/submissions_20261219/README.md
[OI]: https://github.com/TrillionniumFoundation/hepta-papers/blob/35e289d32e4ab029975ab1319e954982c2c2f8c4/research/pft_fbsde_hepta/r17_risk_boundary_20261228/observable_inverse/source_v2/OBSERVABLE_INVERSE_THEORY_ZH.md
[LQR]: https://github.com/TrillionniumFoundation/hepta-papers/blob/35e289d32e4ab029975ab1319e954982c2c2f8c4/research/pft_fbsde_hepta/r17_risk_boundary_20261228/lq_bridge/evaluation_v1/RESULTS.json
[HR]: https://github.com/TrillionniumFoundation/hepta-papers/blob/35e289d32e4ab029975ab1319e954982c2c2f8c4/research/pft_fbsde_hepta/r17_risk_boundary_20261228/heat_kernel/evaluation_v1/RESULTS.json
[OIR]: https://github.com/TrillionniumFoundation/hepta-papers/blob/35e289d32e4ab029975ab1319e954982c2c2f8c4/research/pft_fbsde_hepta/r17_risk_boundary_20261228/observable_inverse/evaluation_v2/collection_v1/artifacts/RESULTS.json
[HQR]: https://github.com/TrillionniumFoundation/hepta-papers/blob/35e289d32e4ab029975ab1319e954982c2c2f8c4/research/pft_fbsde_hepta/r17_risk_boundary_20261228/hcsn_second_order/evaluation_v2/collection_v1/artifacts/QUALIFICATION.json
[NR]: https://github.com/TrillionniumFoundation/hepta-papers/blob/069256a6a7e427d0cf89558fee4b64d45abd376c/papers/LLM_theory/submissions_20261219/reproducibility/native_memory_extension_20261219/collected/native_memory_extension_20261219/RESULTS.json
[TWP]: https://github.com/TrillionniumFoundation/hepta-papers/blob/35e289d32e4ab029975ab1319e954982c2c2f8c4/research/pft_fbsde_hepta/r17_risk_boundary_20261228/target_write/source_v1/PROTOCOL.json
