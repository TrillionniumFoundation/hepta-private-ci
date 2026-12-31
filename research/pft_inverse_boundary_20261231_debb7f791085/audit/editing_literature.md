# Weight-Space Programming 文献核验与 Hepta 实验接口

核验日期：2026-12-31。本文件供主审计整合；不声称已复现以下实验或已读取真实 Hepta checkpoint。既有局部非线性端点收缩、异步 cell 与 764 列固定族凸求解结果由主审计另行核验。

## 1. 实质结论

公开证据支持 agent 读取权重、定位某些局部机制、构造可重放编辑程序，并以独立评测选择修改；不支持仅凭一个输入与输出恢复大模型全部权重，也没有建立直接编辑普遍优于训练的结论。PFT/FBSDE 应提供动力学结构、小型可求解编辑子空间与约束验证。下一步是把已经成立的局部求解接到真实 checkpoint 的观测、因果定位和端到端收益。

最值得迁移的新机制是把交付对象从数值补丁改为可重放程序：

\[
W'=p(W,I),\quad \Delta W=p(W,I)-W.
\]

同一程序在另一 checkpoint 上重新读取表示、估计尺度、定位单元并求解新的修改。它不是无条件复制另一个节点的数值差分。WeightCode 正面比较了程序重放与固定补丁复制。[S7]

## 2. 正式发表的基础方法与实际成本

| 方法 | 出处 | 更新结构 | 梯度/数据成本 | 对 Hepta 的用途 |
|---|---|---|---|---|
| ROME | NeurIPS 2022 | 定位后秩一修改 | 官方目标激活构造用 Adam/backward；矩阵写入才是解析的 | 单个语义通路定位与修复基线 |
| MEMIT | ICLR 2023 | 多层残差分配与批量最小二乘 | 目标激活仍用优化；另需激活、二阶统计 | 批量、多层局部修复基线 |
| EMMET | EMNLP Findings 2024 | 批量等式约束 | 闭式解以已知键值为前提；目标值获得另计 | 可行硬约束编辑基线 |
| AlphaEdit | ICLR 2025 | 更新限制于保留键零空间 | 官方 compute_z 仍用 Adam/backward；需要保留统计 | 保留旧 cell/旧任务；测投影近似误差 |
| PRUNE | ICLR 2025 | 约束连续编辑的扰动/条件数 | 继承底层编辑器成本 | 连续修改后的数值稳定性 |
| MEND | ICLR 2022 | 小网络变换低秩梯度 | 编辑器本身需训练，编辑时也使用梯度 | 学习型编辑对照 |

依据：[S1]–[S6]。不能把“闭式权重更新”写成“端到端无梯度”。

### 局部求解器应声明的接口

以下是固定表示下的线性编辑模型，不是全模型反演定理。设 W 为 m×d，编辑键 K 为 d×n，目标局部输出 V 为 m×n，R=V−WK，保留代价 C 为正定矩阵。

\[
\min_D\operatorname{tr}(DCD^\top)+\|DK-R\|_F^2
\quad\Longrightarrow\quad D=RK^\top(C+KK^\top)^{-1}.
\]

如果要求 DK=R，且 K 列满秩，最小代价解为

\[
D=R(K^\top C^{-1}K)^{-1}K^\top C^{-1}.
\]

关键未知往往是 K 是否因果相关、V 是否对应实际任务改进、C 是否覆盖部署分布，而非矩阵求解本身。若 P 是保留键 K0 的精确零空间投影，则 D=ZP 保证 DK0=0；这仅保证指定局部映射在已知保留键上不变。多层编辑使键改变后，不能直接外推为整个非线性模型任意输入的不变性。若 ||PK0||≤ε，则 ||DK0||≤||Z||ε，可在实际 checkpoint 上报告此泄漏界。

## 3. 2026 年最新证据

以下新作多数为预印本或作者研究博客，状态需保持明确。技术研发可据此复现，但不能表述为本项目已验证的结果。

| 日期/状态 | 研究 | 已核验信息 | 对下一步的影响 |
|---|---|---|---|
| 11-02，作者博客，11-12 补充 | Sparks of WSP | Qwen 案例允许有限前向评估；作者明确 WSP 是概念，概念本身不排斥梯度 | 保留采样、推理模式和全部候选记录 |
| 11-06，预印本 | WSP-Scope | 16 条编辑轨迹中 6 条最终保留原权重；跨任务迁移不均匀 | 回滚/拒绝编辑必须作为正式结果 |
| 11-12，预印本 | WSP on Unseen Games | 已知规则可编译小网络；固定网络低于直接程序；所测 PPO 会破坏多数写入行为 | 保留直接 HIA 策略基线；不能默认再训练有益 |
| 11-13，预印本 | WeightBench | 42 任务，分开考察读、修、写、不可行编辑和压缩，计量探针与前向预算 | 分别测定位、收益、保留、成本；加入负对照 |
| 11-23，预印本 v2 | WSP Writes ICL | 常把 few-shot 与 zero-shot 残差差值写入权重；提示措辞变化后性能较弱 | 目标构造可解释，但必须测模板外泛化 |
| 11-26，预印本 v2 | WeightCode | 跨独立训练网络重新执行程序并重算补丁；有限检查与保留约束一起选候选 | 共享程序及所需局部统计，而非盲目复制 ΔW |
| 12-14，预印本 | WSP Needs a Standard Library | 工具化提升若干静态代数/修复任务；不能解决所有定位与未观测激活问题 | HIA 先提供可靠原语与契约，再测是否提高任务成功 |
| 12-30，预印本 | A Systematic Study into WSP | 区分数据、反馈和拟合权限；解读/特征构造有用，最强写入仍依赖数据拟合且落后 BP | 加入预算匹配 BP/LoRA、解析读出与直接程序对照 |

来源：[S7]–[S14]。这些发现覆盖不同任务与权限，不构成逻辑冲突。修复被局部机制阻挡的既有能力，与从头学习、跨架构迁移和恢复全部权重是不同问题。

外推边界必须保留：Sparks 的 Qwen 案例允许 10/25/50 次前向调用预算及训练问题；WeightCode 的程序迁移主要在同架构、不同训练权重上重算修改；WeightBench 的任务、参数规模和观测权限不同；12 月 30 日研究对数据访问、反馈和数据拟合分别分级。上述结果只能指导本项目的对照与协议，不能从论文摘要或公开任务的成败直接推断 HCSN 或本项目 Pythia 的结果。

应优先迁移三项：WeightCode 式可重放修复；成功/失败表示差或 ICL 残差的可解释目标构造；AlphaEdit/PRUNE 式保留和谱约束。每项都要直接连到真实网络 forward 与原始任务读数。

## 4. 真实 Hepta checkpoint 的验证契约（本审计建议）

### 4.1 固定对象

记录模型/权重版本、训练步、结构、encoder/tokenizer、dtype/量化、数据划分、实际推理入口和原始读数。对正在训练的文件取一致快照，不混用不同步的权重与激活缓存。

编辑记录包含基线标识、程序、触及 tensor/坐标、结构与范数约束、观测来源、前向/梯度/求解预算、候选选择过程、冻结后评测和回滚对象。

### 4.2 先定位，再求解

| 模块 | 最少观测 | 反事实检查 |
|---|---|---|
| 状态 encoder | 原始状态、不同观测、中间表示 | 换成充分观测状态后收益是否恢复 |
| First-Passage/Reset | 阈值附近轨迹、事件时刻、跳变前后状态 | 只替换事件/重置机制 |
| Call/Put | 双通道读数、适用状态区域 | 分路消融、对称状态交换 |
| Belief | 历史、预测分布、后验 | 完整历史/正确后验作为诊断上限 |
| Continuation Q | 继续/停止动作、后继状态、实际回报 | 固定策略回放并只替换价值读数 |
| NDU | 原始收益、实际费用、约束、动作 | 仅改变选择规则，比较原始净效用 |

如果 Belief 输入缺少所需历史信息，编辑同一静态映射不能补回未观测信息。若 Reset 存在单位或执行顺序错误，运行时修复可能更直接。不能将所有端到端问题都归因于权重。

### 4.3 基线与完整成本

比较原 checkpoint、同秩同范数随机编辑、解析读出拟合、PFT 受约束局部编辑、预算匹配 BP/LoRA，以及规则可明示时的直接 HIA 程序。允许的数据、候选选择集和冻结测试集一致。报告总前向/反向量、求解耗时、agent token/API 成本、内存、传输与执行延迟；不能仅凭修改参数少宣布高效。

编辑集、候选选择集、最终评测集分离。时间序列按时间切分，同轨迹相邻片段不跨训练与测试。报告所有尝试、失败候选与保持原权重次数。

### 4.4 验收序列

记录局部方程残差 → 原始 forward 读数变化 → 实际目标任务改进 → 保留组退化 → 跨来源/类别泛化 → 多次编辑稳定性。端点误差减少只完成首项。

采用搜索前固定的阈值和置信区间规则：实际收益差的区间下界为正，每个关键保留组退化的区间上界不超限，且预算满足。评估单位应尊重轨迹相关性；不能把相关帧视作独立样本。

## 5. 去中心化：哪些对象可以合并

若各节点使用同一基线、同一表示与同一参数基，局部线性目标可发送正规方程统计：

\[
G_i=A_i^\top\Omega_iA_i,\quad h_i=A_i^\top\Omega_ib_i.
\]

共同正则与约束下用 G=ΣGi、h=Σhi 求统一修改，而非平均各节点最优的权重增量。通信量由编辑子空间维度决定。

若 checkpoint、潜变量坐标、键表示或 reset 规则不同，可加性前提失效，需重基、重新观测或重放编辑程序。各节点独立成功也不意味着组合成功，合并后须联合回放。

程序声明所需观测、可写模块、前置条件、数值容差和预算。节点检查前提并本地重算；verifier 以原始任务评测；失败保持基线。程序重放能处理部分坐标变化，但不是任意异构架构自动合并的证明。

## 6. REA 与 HIA

REA 官方仓库为 morluto/rea，提供 MCP/CLI 驱动的本地软件观测和带范围说明的证据。[S15] 可借鉴工具契约、可组合观测和独立复核；它不是神经权重唯一反演算法。

HIA 的价值应以同语义数值结果、原生执行记录和开销验证：可靠取观测、低秩求解、正交投影、条件数/残差检查、shape/资源约束、补丁重放与回滚。更换语言不改变逆问题可辨识性，不免除实际收益验证。

先复用现有正式 runtime 契约，闭合真实 checkpoint → 语义探针 → 局部候选 → 独立评测 → 多节点重放，之后按实测热点优化 HIA 内核。

## 7. 当前真正需要关闭的 gap

| Gap | 关闭所需证据 |
|---|---|
| checkpoint 与原轨迹未连通 | 一致快照、schema、可重跑基线 |
| 错误未因果定位 | 单模块反事实改善实际任务 |
| 局部求解与收益脱节 | 相同候选通过真实 forward、任务、保留集 |
| 多节点/多编辑干扰 | 多轮、过期节点、不同基线、联合任务评测 |
| 无梯度效率缺完整账目 | 同数据/预算 BP/LoRA/解析/程序总成本 |
| HIA 价值仅路线图 | 等价数值、原生运行与开销记录 |

## 8. 直接来源与代码核验

- **S1 ROME**，NeurIPS 2022：作者项目主页 https://rome.baulab.info/ 。本次重新打开主页，标题、作者与 “How to Cite” 明确列出 NeurIPS 2022；已删除无法核实的会议 hash URL，不以该旧 URL 支撑出版信息。
  官方代码 https://github.com/kmeng01/rome/blob/main/rome/compute_v.py ，本次 connector 读取 blob SHA `7bd8e22c8c8c576822d2850963181884620b0c2f`；目标构造中观察到 Adam/backward，之后才线性求解。
- **S2 MEMIT**，ICLR 2023：作者项目主页 https://memit.baulab.info/ ，其 “How to cite” 明确列出 ICLR 2023。此次 OpenReview 返回浏览器验证页，因此主引文改为可读取的作者主页。
  官方代码 https://github.com/kmeng01/memit/blob/main/memit/compute_z.py ，本次 blob SHA `9aceb7c4a4b7fde9d66965c7d234fe262abb9fdd`；同样使用目标激活优化。
- **S3 EMMET**，EMNLP Findings 2024：https://aclanthology.org/2024.findings-emnlp.903/
- **S4 AlphaEdit**，ICLR 2025：https://proceedings.iclr.cc/paper_files/paper/2025/hash/29c8c615b3187ee995029284702d3f43-Abstract-Conference.html
  目标代码 https://github.com/jianghoucheng/AlphaEdit/blob/main/AlphaEdit/compute_z.py ；更新代码 https://github.com/jianghoucheng/AlphaEdit/blob/main/AlphaEdit/AlphaEdit_main.py ，本次更新代码 blob SHA `6cc07e798bbc91e91d04ef7195d255d22a9c36c5`。
- **S5 PRUNE**，ICLR 2025：https://proceedings.iclr.cc/paper_files/paper/2025/hash/2c15b0221da28bc6f4373a7e78b896dd-Abstract-Conference.html
- **S6 MEND**，ICLR 2022：https://arxiv.org/abs/2110.11309 ，原始 arXiv 页面 Comments 明确列出 ICLR 2022；官方代码 https://github.com/eric-mitchell/mend 。此次 OpenReview 返回浏览器验证页，主引文已换成可读取的原始论文。
- **S7 WeightCode**，arXiv:2611.25476v2，2026-11-26：https://arxiv.org/abs/2611.25476 ；全文 https://arxiv.org/html/2611.25476v2 ；官方代码现重定向 https://github.com/Gen-Verse/Weight-Intelligence
- **S8 Sparks of WSP**，作者博客，2026-11-02：https://rikiyat.github.io/blog/weight-space-programming/ ；日志 https://github.com/RikiyaT/lm_understand-logs
- **S9 WSP-Scope**，arXiv:2611.09382，2026-11-06：https://arxiv.org/abs/2611.09382 ；代码 https://github.com/WSP-Scope/WSP-Scope-Project
- **S10 Unseen Games**，arXiv:2611.16981，2026-11-12：https://arxiv.org/abs/2611.16981
- **S11 WeightBench**，arXiv:2611.18553，2026-11-13：https://arxiv.org/abs/2611.18553 ；全文 https://arxiv.org/html/2611.18553v1 ；代码 https://github.com/Aayush-Marasini/WeightBench
- **S12 ICL into weights**，arXiv:2611.26841v2，2026-11-23：https://arxiv.org/abs/2611.26841
- **S13 WSP toolkit**，arXiv:2612.22773，2026-12-14：https://arxiv.org/abs/2612.22773 ；全文 https://arxiv.org/html/2612.22773v1 ；代码 https://github.com/Exorust/wsp-toolkit
- **S14 Systematic study**，arXiv:2612.48142，2026-12-30：https://arxiv.org/abs/2612.48142 ；全文 https://arxiv.org/html/2612.48142v1
- **S15 REA**：https://github.com/morluto/rea

仅使用作者论文、官方会议信息、官方代码与作者研究页作为实质证据。未把二手消息或未验证接受状态作为发表结论。未执行外部仓库代码，本文件没有复现成功声明。

## 9. 配套源文审计

同目录 `pft_source_audit.md` 固定了 `hepta-papers` 主分支及 `journal/jmlr` 实际论文快照，逐项核验完整优化器状态、FBSDE 终端费用、离散伴随、场闭合残差、低维控制求解及真实模型 NLL/成本。`pft_source_manifest.json` 保存路径、提交、blob SHA 和关键行。

主分支旧 `concept_only` 导航指向历史稿；当前稿已有实质结果，但不证明 prompt/solution 唯一决定未知全权重，也不证明稳定端到端训练提效。`family_89c1844666_navigation_suggestion.patch` 是保留历史记录并添加当前来源的最小建议；本笔记编制未执行Git推送，实际导航发布身份由主审计回执确认。

## 10. 引用入口复核

2026-12-31再次核对S1–S15的作者、会议或原始论文入口。ROME旧会议hash链接无法核实，已删除并以作者主页替换；主页明确列出NeurIPS 2022。MEMIT与MEND的OpenReview此次返回浏览器验证页，改用可读的作者主页与原始arXiv入口，分别核对ICLR 2023与ICLR 2022。AlphaEdit和PRUNE官方ICLR页、EMMET的ACL页及S7–S14论文/作者页均可读取，标题与所引研究一致。

附加代码库入口Weight-Intelligence、lm_understand-logs、WSP-Scope-Project、WeightBench、wsp-toolkit及REA均可读取。ROME compute_v、MEMIT compute_z与AlphaEdit_main的GitHub网页此次不被搜索工具读取；上述文件已由先前GitHub connector完整取得并保留blob身份，这与链接失效或代码不存在不同。AlphaEdit compute_z网页此次可读。本轮不依据搜索抓取失败推断仓库内容不存在，也不因链接恢复读取就推断研究结果已复现。
