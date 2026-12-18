# PFT、Hepta Neuron与去中心化权重求解：接续审计

日期：2026-12-17，America/New_York。研究基线149e8ca264a664e76b8cd2aa5092b647c8b4162a；沿原research/pft-psd-moment-sum-20261214-2b6f分支继续，以expected_sha快进更新。

## 判断与实际进展

输入与目标输出可以定义带先验、保护约束和成本的参数选择问题，但通常不能唯一识别全部权重或未知FBSDE边界函数。固定表示、受限编辑空间和已知线性动力学中存在直接可解的条件子问题；不同Cell的更新还需共同坐标、版本和残差。

本轮新增精确LDL构造器、有限高度证明、确定性CRT核验器、typed moment入口及ridge/PSD-sum桥接，解决旧小整数变换族不能覆盖全部合法Gram的问题。原G、RHS、prior、lambda和ridge核心保持。推导见[INVERSE_FIELD_DERIVATION.zh-CN.md](INVERSE_FIELD_DERIVATION.zh-CN.md)。

ROG已实际编译执行独立算术核心，8/8通过。完整crate、实际example和真实激活集成按各自回执验收，不用核心测试替代。

## 仓库范围和实际前沿

已取得37个可访问仓库默认头，见[audit/repository_heads.json](audit/repository_heads.json)，并跨仓检索parameter field、FBSDE和Hepta Neuron，追踪相关研究分支。这是全仓清单与重点源码审阅，没有把清单覆盖称为所有文件、历史分支和证明全部重做。

| 对象 | 固定来源 | 与本题有关的状态 |
|---|---|---|
| hepta-private-ci主线 | 8e49e8b6d8ce994d898e19e336b2aa9c6884374c | 规范区分utility、噪声敏感度、参数导数；文档closure不等于学习收益 |
| PFT原生研究 | 5390d01b0c923d4013cc1472cc56680242a974d5→149e8ca264a664e76b8cd2aa5092b647c8b4162a | 原有ridge、reachability、来源挑战、PSD-sum，本轮从此接续 |
| PFT当前修订 | eb75772c05bad353a55996588692651ffc946d01 | 取得34,140行JMLR.tex，定向读状态/FBSDE定义及当前实验 |
| NDU | 3955acdd326cfa75e630aeb9c04ebf96bf9b6591 | 直接编辑、生产目标桥有条件实验，完整训练与成本仍开放 |
| hepta-runtime | 9c0ebc58cbd79907a56b9d5c2d1d84141f707a11 | 增广QR后备保持原目标，仍有资源及数值条件 |
| Hepta | 8d2c2a8cbc6f92454ccab160e86574404c23b9a6 | HIA可承载明确的计算和执行语义，不增加端点信息 |
| HeptaTorch、Chain | 固定源及中途更新另列 | 构建/回放/加载与数值、任务收益、实际采用分别验收 |
| heptatrader | ffec655e69c610e0c4af41c00e3565e84edeb940 | 256维Neuron及聚合研究保留独立基线和失败结果 |

HIA、runtime、Torch及Chain的源码、更新和边界见[CROSS_REPO_HIA_AUDIT.zh-CN.md](CROSS_REPO_HIA_AUDIT.zh-CN.md)。

PFT最新稿位于revision/pft-jmlr-adaptive-20261214-3d9c，默认分支主要是目录。稿件定义X=(U,M,C)，成本V与utility Y=-V分开。[JMLR源](https://github.com/TrillionniumFoundation/hepta-papers/blob/eb75772c05bad353a55996588692651ffc946d01/papers/LLM_theory/source/JMLR.tex)。主线[ALGORITHM_STATUS.md](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/8e49e8b6d8ce994d898e19e336b2aa9c6884374c/docs/learning/ALGORITHM_STATUS.md)明确closed只指文档要求，能力由实际证据决定。


## 既有结果保留，本次新增单独归属

原PFT报告已有affine坐标运输、正确prior/metric、ridge残差界、控制Gramian、Doob边界势、低树宽终端结构、两物理节点统计与重哈希伪造反例，不重新计算为本次创新。[原报告](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/5390d01b0c923d4013cc1472cc56680242a974d5/research/pft_boundary_solver_20261214/REPORT.zh-CN.md)。

既有真实模型结果继续保留：

- R1 Pythia-70M曾执行6,577个prefix、119,512个token的新forward。三个条件参数场的训练题均64/64，fresh paraphrase均0/64；训练拟合不是泛化。
- 既有Q24 single的fresh结果9/64，改变61/128个negative-first top-1；同batch的64/64 cohort使用额外信息，不能充当等信息成功对照。
- 已有两节点ridge相对集中结果误差约4.558e-13，说明统计合并的数值一致性；完整控制过程约1853.852秒，不能由小矩阵耗时推出端到端更快。
- 原R18完整成本比较未提供稳定优势。baseline/new小于1意味着新方案更慢，不能反着解释。
- 当前PFT稿已有Pythia-14M、70M及GPT-2全backbone实验。32步native扩展在64条tape胜35条，低于40条预设门槛；四个分离文本的记忆选择比较中，选择成本均超过fit收益。这些是原研究结果，不是本轮重跑。
- NDU的336个配对完整成本比较没有稳定速度优势；32个机制案例中的8/8拟合结果仍需面对更快的普通强基线，不能把机制成立直接写成完整训练成立。

## 新增PSD结果

原有限profile为增广维度d≤65、整数Gram元素绝对值≤2^70。

1. 精确Schur/LDL接受当且仅当G为PSD。零pivot存在非零cross项时返回严格负二次型，预算不足返回unresolved。
2. 子式和Hadamard界保证存在整数下三角C、非负对角D，CGCᵀ=D，C幅度≤2^4672、D幅度<2^9418；新5120/10240bit词宽足够。
3. 核验规范整数、正对角、三角形状及原矩，再按实际词高选择固定素数。最大残差<2^10325，345个素数的乘积超过该界，全部模下相等推出整数相等。
4. 原G/RHS/prior/lambda进入原求解器，不用D替代原曲率，不加jitter或偷偷改变目标。

严格反例：Q=2^24，x=2^20+1，真实单行v=(x,Q)。任何把vvᵀ变为弱SDD的可逆整数下三角C，其第二对角都是x的非零倍数，超过旧2^20界。PSD拆分仍在同一rank-one射线，不能绕开。新C=[[1,0],[-Q,x]]给出diag(x²,0)。

这证明有限数学profile准入的完整性，不证明指定数量的有界整数行可实现性、外部来源、任务效用或实际采用。原生回执见[native_qualification/NATIVE_CORE_EVIDENCE.json](native_qualification/NATIVE_CORE_EVIDENCE.json)。

NDU当前状态来源：[CURRENT_PROGRESS_ZH.md](https://github.com/TrillionniumFoundation/NDU/blob/3955acdd326cfa75e630aeb9c04ebf96bf9b6591/research/ndu_weight_rl_20261214/continuation_20261216/CURRENT_PROGRESS_ZH.md)。


## 新增实数行可实现性判据

给定n≥1、常数bias Q>0、Gbb=nQ²，存在n行X/Y同时满足X最后列全Q、XᵀX=G、YᵀX=B，当且仅当G为PSD、rank(G)≤n、ker(G)⊆ker(B)。固定bias可由等范数列之间的Householder正交变换实现；CGCᵀ=D中零D对应的C行构成G零空间，因此检查BCiᵀ=0即可。

新增标准库诊断实际通过14/14测试，含250组显式行、65维边界及不相容见证。它对任意实数行完整，对整数和逐行幅度约束仍不充分：n=2、G=diag(1,2Q²)在实数域可实现，但整数feature零和使平方和为偶数，不可能为1；G=diag(2,2Q²)、B=(1,0)虽有整数feature，整数target仍不可实现。

见[REAL_MOMENT_REALIZABILITY.zh-CN.md](real_moment_realizability/REAL_MOMENT_REALIZABILITY.zh-CN.md)及同目录实际回执。后继诊断不修改冻结Rust，不把实数可实现性称为完整Q24样本真实性或已部署原生门。


## 新增有界整数构造与端点信息界

对于样本数 n=1 或 n=2，固定正整数 bias、逐坐标对称整数幅度界下，已给出联合 Gram/RHS 可实现性的充要条件和直接构造。n=2 令 s=Gfb/Q、u=Bb/Q、A=2Gff−ssᵀ、R=2Bf−usᵀ。非零 A 必须为整数差分向量的外积 ddᵀ，R 必须为 vdᵀ；整数平方根、整除、全外积、奇偶与幅度检查给出完整判定。A=0 时两行 feature 相同，目标取满足和约束的最平衡整数对。

实际16/16测试通过。一维 M=T=2、Q=2 下，n=1 的3,645个候选矩和n=2的44,217个候选矩与独立真实行枚举均无不一致；另核对二维729组显式行对。更大n明确返回unsupported。一个n=4、三个幅度饱和feature的PSD/弱SDD反例连有界实数行也不存在，保留此范围区别。见[整数构造证明](bounded_integer_rows_n12/BOUNDED_INTEGER_ROWS_N12.zh-CN.md)。

针对原始端点问题，补出固定线性读出下的精确信息界：若Δ0是满足观测的最小先验改动，N为观测feature的正交补投影，剩余平方范数预算为s，那么新输入h的全部可能输出恰好是以(W0+Δ0)h为中心、半径√s||Nh||的欧氏球。中心给出同一信息下的minimax预测，任何其他求解方式都不能消除尚未提供的信息。新增观测的投影变化和所需最小改动也有精确递推公式。

有理数实现实际通过8项测试，含120个精确生成例。使用归档Pythia全部512个hidden坐标加bias，1/4/16个数值端点的精确秩分别为1/4/16，所研究的513参数标量读出仍有512/509/497个未观测方向；实际构造9对保持端点和同一声明预算但在新查询上输出不同的权重。n=4、16再加入下一观测时超出原声明预算，负结果原样保留。此为明确先验情景下的线性信息诊断，没有新forward或模型质量声称。见[端点信息界](endpoint_information/ENDPOINT_INFORMATION_BOUND.zh-CN.md)。

## 归档真实激活：结构诊断与成本

输入是已归档Pythia激活，SHA-256为7d4ea6b231b9a4e231609d6de5c98d31232913ea186f2c5d6d2860f729968b82：[原NPZ](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/6b6cb63eeefb81cce3a7f1e1be4f62664fca62d3/qualification/pft-single-input-20261213/evidence/r1/fresh_training.npz)。本轮读取数组不计作新模型forward。

固定取前1/4/16/32/64个hidden坐标，hidden/128、gap/32后ties-even量化Q24，添加常数bias。244行按122+122检查可加性；独立复核以Fraction精确舍入，并从原整数行另算合同矩。

| 特征宽度 | 增广维度/精确秩 | C最大位数 | D最大位数 | 完整结构构造单次时间（秒） |
|---:|---:|---:|---:|---:|
| 1 | 2 | 52 | 146 | 0.000903 |
| 4 | 5 | 183 | 409 | 0.002641 |
| 16 | 17 | 693 | 1428 | 0.045741 |
| 32 | 33 | 1363 | 2769 | 0.409939 |
| 64 | 65 | 2680 | 5400 | 5.421341 |

五个原矩均非SDD，生成C都超旧界且在新界内；这不证明五个满秩矩阵不存在别的小C。只有上一节特定rank-one反例证明了那个强结论。时间是参考构造器单次观察，不是训练或稳定性能排名。

128/32缩放定义本轮二次目标；若声称与未缩放空间相同数值lambda的各向同性ridge等价，必须运输prior/metric。本轮入口对照使用相同量化行。

首次因共享盘满而截断width64 JSON。重算后，前四完整文件逐字节相同，旧width64恰为完整文件前缀。这是确定性重算，不增加独立样本。旧字段maximum_observed_exact_bits实际记录化简词位宽，不是所有内部临时乘积的硬内存界。

新witness增加通信，重建器列出i64 rows、i128 G/RHS、规范C/D limbs、共同ID和JSON字节。不能漏掉witness后声称省通信。接收方将来从G自行构造C/D可以交换通信与CPU成本，但当前协议未实施，不预先计入收益。共享环境离线后新增可重建诊断明确标记为新回执，不冒用先前输入manifest摘要。

固定244行下，width32的矩加证明数值体积为原行的1.472398倍，width64为4.732393倍。width64仅C/D规范表示便占531,806字节，完整shard JSON为1,612,064字节，相对rows JSON的161,582字节约9.98倍。当前大证明协议没有在这些宽度上实现通信节省。报告中的样本临界数仅固定本次证明大小估算，换数据量必须重算。完整[通信计量](native_qualification/fixtures/COST_REVIEW.zh-CN.md)与11个原生输入一起归档。

## 计算资源与执行

ROG rustc1.100.0实际编译，数学核8/8通过。首次额外-D warnings在独立harness因append_canonical未使用而退出；集成digest会调用它。正常rustc --test使用同一源通过，两个记录均保留。

已优先实查hepta-runtime的云资源：三组Kaggle为HTTP_ERROR，三组Colab为AUTH_KEYRING_LOCKED，没有写成成功申请或训练。旧PFT-25不确定请求、PFT-18缺失原source artifact继续按原身份核实，没有新run冒充旧run。

共享环境从reconnecting变为offline；源在此前逐段推送，新的重建/验收脚本通过GitHub接口继续保存。ROG借用旧Git对象遇missing blob后，改为隔离空仓抓固定源；未知启动回执保持原job身份。另探查健康的Mac/pocket4执行条件。

完整crate的just test、实际example、五正六负输入和fix/fmt结果单列；上述核心测试不代替这些门。GitHub研究分支仅push不自动触发CI，是既有workflow配置；现有手动converged-learning工作流保留既有门，并准备显式opt-in的五正六负原生输入验证，以复用同一次包编译；当前是否完成以真实运行回执为准。Mac指定文件just fmt已实际通过，完整checkout下载超时亦保留。


## 原任务的剩余义务

| 原义务 | 当前状态 | 需要的闭合证据 |
|---|---|---|
| PFT-26 自动变换/一般有限PSD | 数学、源码和独立原生核已推进 | 完整crate与真实输入集成；有界行可实现性和来源另列 |
| PFT-13 新任务模型收益 | 开放 | 未见任务、等信息强基线、实际新forward及保护指标 |
| PFT-14 同质量去中心化完整成本 | 开放 | 真实物理分片、通信/验算/重试/采用成本，质量匹配后优于基线 |
| PFT-15 owner采用/版本一致性 | 开放 | 实际写入、活跃版本校验、旧版本拒绝和回滚 |
| PFT-18 原cloud缺失artifact | 保持恢复义务 | 找回原source或核实原终态，新run不能代替 |
| PFT-25 Kaggle不确定请求 | 保持恢复义务 | 原provider/nonce状态与回执确定核对 |
| 连续20小时要求 | 不以长作业代替 | 实际持续研究时长；不虚报已满20小时 |

审计时主线8e49与本轮1281比较ahead20/behind296，diff触发300文件返回上限。这里接续的是已有研究线，分支推送不能称为主线合并或生产采用。主线整合应与现有Rust合并工作协调，保持原目标语义与证据。

可实施目标是“给定结构下的可核验直接更新，并验证真实效用和完整成本”。FBSDE、Hepta Neuron、HIA各有作用；现有证据还不支持仅凭prompt/answer一步反解全部大模型权重，或高效去中心化训练全目标完成。
