# 全参数 NeuralMedia 递归 NDU 单步实验：冻结准备包

**准备完成、尚未执行科学。** 这套新源码把已存在的递归 NDU adjoint 接到实际 NeuralMedia 的同一套 827123 个参数上。它产生公平的 mean 与 NDU 两个完整检查点，再用原真实 UTF-8、PNG、WAV、AVI 管线和固定 train/eval 数据分别验收。旧源码、既有运行记录及旧最优性界均保留。

## 审阅入口

| 文件 | 用途 | 状态 |
| --- | --- | --- |
| shared_ndu_step.py | 固定反馈/公开分组软目标；同θ的16次Torch VJP；两臂各一步；完整F32/F64输出 | 新源，未import/执行 |
| actual_ndu_assessment.py | 从实际F32概率重建三law；exact 32κ；全部三profile与80bit逆根证书 | 新源，未import/执行 |
| run_full_theta_pair.py | 实际树、输出保存、训练冻结、heldout、冷加载、资源与失败封装 | 新源，未import/执行 |
| INPUT.json | 10源码、完整677d checkpoint、原bundle、完整bank、原runtime的固定身份 | 完整具体字段 |
| PROCESS.json | 新namespace、唯一科学argv、原systemd约束与接收条件 | ROOT审后使用 |
| WORK_BUDGET.json | 两臂共同180CPU/240wall限额和所有固定菜单/计数 | 完整具体字段 |
| THEORY_ZH.md | 代理目标、同θ链式法则、实际分组与有理区间证明、能力边界 | 静态论证 |
| RECEPTION_PLAN.md | 正常产物必须如何独立接收 | 无预填actual结果 |

完整源和所有文字在DELIVERY.json列出字节数、SHA256与immutable Git身份。原binary bundle按已有Git身份保留；完整baseline checkpoint从INPUT所列已核原路径复制，不由新初始化器产生。原10源码中，7件是逐字原件，3件是新实现。Python没有新增__future__。

## 这个实验实质上检验什么

旧model的soft_partition是exponential terminal代理，且旧from_checkpoint冻结115个policy词。这里显式解冻全部16块，保留原文本c=initial路由，使用同一图中terminal和raw-weight两类cotangent回传到adapter、flow、四head、policy。两个目标共用每个train context的同一次前向、同一完整起点、同一个1/8归一投影步和同一约束预算。没有修复、line search、重训或eval选步。

训练目标明确是**固定baseline真实反馈与公开分组下的soft terminal递归NDU**。net fee仅扣一次，soft payoff必须处于原[0,1]域；不clip负值。原soft_quality内已有的逐模态clamp保持原样。实际codec量化和公开分组改变的导数不在此VJP内，不能将它称为序列化输出目标的精确导数。

真实验收会重新构造每个候选的public keys，并处理跨context同root的条件混合。旧fixed-catalog上界不适用于改变generator后的新对象；本包没有联接或缩小旧global gap的字段。新checkpoint只是从完整677d出发的实验提案，也不冒称旧policy-only更强lower已被替代。

## 固定顺序与输出

1. 完整源码/runtime/数据准入；仅解码train的8个packet；生成并保存baseline train真树。
2. 一次共享soft图菜单，mean和NDU各一次梯度步。写全量两checkpoint、layout、两F64梯度和TRACE，然后写PAIR_FROZEN。
3. 完整生成两个hot train cohort。原三law各32κ、完整性、[0,1]域、主continuous implicit NDU决定推荐状态。若mean更强，保留并明确记录。写TRAIN_DECISION_FROZEN。
4. 此后才加载eval张量与targets。baseline及两个candidate全部评价；eval只检查，不能改选、修复或改变检查点。
5. 从两份完整新checkpoint各自新建cold模型，完整重建train和eval，32个context归档与各自hot归档逐字核对。整棵TREE、CALLS及76份媒体bytes都在比较范围内。
6. 保存三profile、三law、旧严格CE、historical uniform-path content B、所有失败和输入postimage。原数据完整性、全部参数与完整cold输出一致性必须保留。

正常成功路径有111个文件，其中80个context归档；每归档包含原TREE/CALLS和76个实际媒体payload。每个新checkpoint3308492B，每份完整F64累积梯度6616984B。raw head完整数组没有全部保存；保存全部head的字节承诺，失败时另外保留最后实际head的完整词。不能把hash承诺写成已接收所有head数组。

旧硬目标严格CE和historical uniform-content B不被新门替代。结果分别显示这些门的pass/fail。exit0只表示全菜单执行和封装完成，不意味着训练改善、所有质量通过、部署或全局最优；deployment_accepted始终false。若实际域、codec或资源失败，保留完整已完成前缀与失败值，禁止省略坏case或重放以换取成功状态。

## 数据、资源与来源

完整bank在INPUT所列原epic16 bank_01，固定train packets08–15、eval00–07，16个participant互不重合。ROOT先前已独立核全部145文件1789527B；本准备者没有decode或模型调用。所有bank embeddings是已编码4×768 F32；本实验只训练它们后面的adapter及模型，不重新运行或更新基础encoder。[ROOT_BANK_BYTES.original.json；原worker_helpers.py的load_bank]

ROOT已优先检查Kaggle和原Colab状态，报告三Kaggle账户无法认证ready，原Colab d49仍UNKNOWN。本独立新task使用已实测原desktop venv，Python3.12.3/Torch2.14.1+cpu，CPU0/nice15，实际1GiB cgroup、swap0、CPU100%。不下载/安装包，不把新task当旧未知job的重试。cloud状态在INPUT中明确注明来自ROOT此前正常metadata观察，并未由本producer另查。

共同工作限额180CPU/240wall；publication总deadline189CPU/250wall，RLIMIT_CPU189/190，service255秒。source上限64KiB、单件产物8MiB、总256MiB，另留8MiB失败/终态reserve。该预算没有预言实际耗时或保证成功；任何新预算或科学重试需作为另一个清楚标识的任务，不能悄悄重放此namespace。

原控制面carrier由ROOT按已读live H/systemd能力实施。PROCESS冻结了完整科学argv和必须实际观察的cgroup条件，没有伪造已经发出的H请求、job ID、unit状态或ROOT_NORMAL。准备者只写本地文件、读/核原字节、创建并全文回读immutable Git blob；未更改任何Git ref。

## 待真实结果回答的问题

这一步主要回答：原全局递归目标是否能在真实同θ模型上给出完整可执行VJP；在相同起点和预算下，NDU目标是否比mean产生更好的真实输出；约束和heldout是否保留；序列化后冷加载是否一致。它不保证固定一步保持perfect-text等原κ，不是通用受约束最优训练器。若失败，保存的梯度、参数编辑、输出和精确margin为下一项约束训练设计提供具体证据。

基础encoder端到端训练、大规模预训练、任意负reward域、codec/分组边界可微方法、随机部署熵源、population generalization和神经全局最优，都没有由本静态包得到结论。
