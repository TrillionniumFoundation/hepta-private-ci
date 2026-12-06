# Hepta 去中心化学习：实修、数值证据与距离原目标的真实缺口

审计与研究日期：2026-12-05，America/New_York。所有结果绑定固定提交；本报告区分本轮亲自执行、读取已有记录、数学推导和未实施设计。

## 一、结论

用户提出的方向有可实现的核心：在用户继续使用原 AI agent 的情况下，经过授权捕获可见任务轨迹；用统一且有版本的表示训练局部 Cell；将有效更新组合并进行独立评估；使通过的确切候选用于未来任务，再结算其可验证贡献。固定特征的读出头可以不用 BP，且可分布式精确聚合。最新权重编程研究也确实出现了不调用目标模型 backward、仍安装新行为的实例。

但目前不能把这些局部事实合并成“已有去中心化 foundation model”。用户数量增加不会自动保证数据更有信息、Cell 更好、图结构有效或总质量单调上升。现在的仓库已经有实质训练、Memory 消费、签名 Ledger 和候选采用机制；真实外部来源、真实 worker 完成、最新 V3 数据集 profile、跨用户学习、有效通信图以及独立真实消费，尚未在同一个已验证版本内连成闭环。

本轮没有设置小时续研任务，也没有启动长时间 GPU 训练。工作以两个可复现代码缺口、已发布模型的真实数值重放、官方权重编辑实验复现和可检查推导推进。没有把运行时长、文件数、哈希数或测试数当成用户原目标已经实现。

## 二、交付与覆盖

| 交付 | 本轮结果 | 不能据此声称 |
| --- | --- | --- |
| Hepta Circuit producer 修复 | 8 个旧错误接受反例；修后 20 个 scoped tests 全通过，零 skipped；已发布 [PR #8045](https://github.com/TrillionniumFoundation/hepta-private-ci/pull/8045) | 神经训练、真实用户采用或已经合入 main |
| Chain Circuit consumer 修复 | 25 个结构反例、1 个出版边界反例及 2 个零输入反例；最终 40 个方法通过；原 2,650 路径 source checker 通过；已发布 [PR #1068](https://github.com/TrillionniumFoundation/Trillionnium-Chain/pull/1068) | 真实付费调用、奖励或共识资格已经通过 |
| HCSN 分布式学习数值资格 | 四架构、三 seed、七方法、八 lambda，真 FP32/FP64 路径；QR64 与集中式 SVD 的 96 个部署头逐位一致 | 隐藏表示、通信图或 foundation model 已经训练 |
| WeightCode 官方 SCAN 重放 | 新命令 0/2568 → 2563/2568；旧命令 996/1000 保持；257/803975 参数改变 | 本轮发现了该编辑程序，或测得全流程胜过 BP |
| 独立复核 | 两仓合同互审；两轮所有 forward、候选选择、分数与身份独立复算 | 单机检查替代多位独立用户/多主机生产验证 |

主干固定版本：Hepta `494689d10dde0883f9140b9ed6c42f1c97833fac`；Chain `59bd6ae4223caff6695dc9cf2ee2cdcdc6df5e88`。Hepta 完整 main 树 13,096 条目、11,575 blob、6,567 Rust 文件，树未截断。Chain 枚举了 149 个分支，并读取主干、crates、文档、HIA 及相关实验子树。语义审计覆盖本任务的关键数据流和信任边界，不声称逐行读过所有历史文件。

完整来源和接口审查见 [HEPTA_AUDIT.zh-CN.md](HEPTA_AUDIT.zh-CN.md)、[CHAIN_AUDIT.zh-CN.md](CHAIN_AUDIT.zh-CN.md)。最新论文的一手出处和限制见 [RESEARCH_NOTES.md](RESEARCH_NOTES.md)。附件中的阶段性“待根任务发布/集成”叙述保留原审阅时间；最终发布状态由本报告及实际 PR 决定。

## 三、仓库已经有什么，尚未接通什么

### 3.1 必须承认最新实现的推进

Hepta `e5c150831ed8e6005054fa9623fa45dd91c7bb47` 已把当前 Memory 来源、精确 typed rows、原 ModelUpdate 消费与真实 fit/persist 相接，其已发布资格为 Memory 26、Neuron 50、Agentd 9，共 85 个原生通过用例。本轮读取了这些证据，没有重新执行这 85 项。

`4249610f3fd0c564c857e53bde4ba0ab023b8039` 的 Reserved Decision V3 writer 已核验调用方提供的原 Generator 对独立 V3 payload 的签名，持久化完整事件并保留原预约祖先和 durable history；writer 本身不执行私钥签名。其已发布资格为 Ledger 159、relation 8。它的父提交是 V3 core `1e87777f908da639e49467d1f07f8d644f598a22`。Memory fit 与 writer 分支在 `61361a05ab7e5f57e301d2472ac258a83ff66c62` 分叉，不能把各自测试通过数相加，称为一个组合版本已经验证。

主干 Cell head 是共享编码之后的轻量 Q24 affine head，最多 16 action logits，另有 value/uncertainty。TaskFlow 可执行有界 circuit 图。Chain 的 MODEL_COMMONS 已表达 shared base、organ adapters、cell adapters、router、typed graph、整体评估和后续消费的循环。因此主要缺口是实际组合与证据，而不是缺少再写一张概念流程图。

### 3.2 真正阻断外部轨迹自动学习的边界

原 `NativeTurnObservationOwnerV1` 能观察真实 App Server 完成回合，但它是显式启用的 process-local owner，不是普通用户每个请求的默认学习入口。它捕获到完成通知，不代表 teacher 正确、训练授权完整、隐藏推理可见或 provider 权重已固定。Memory 当前消费的是已经编码的 typed rows，尚不能直接把任意聊天记录解释成可靠监督目标。

V3 的两个拒绝点都必须保留并正确升级：writer 分支的 `production.rs::derive_dataset` 对同 objective 的 V3 返回 `ReservedDecisionProfileRequired`；Agentd `shared_terminal_source_binding.rs` 也要求完整 reservation source relation。只解包 V3 中的 V2 或把拒绝改为接受，会丢失它刚建立的祖先关系。

正确实施需要原 Ledger owner 的 reservation-aware dataset profile、独立签名域的 V3→Memory relation，以及来自真实 worker 完成路径的不可由公开请求值重建的 completion。绑定必须覆盖预约记录/序号/event/chain、input context、三个输出承诺、trust 身份、来源 revision、consumer、参数范围和确切 typed rows。当前 writer 核验 caller 提供的原 Generator 签名与输出承诺，不能独自证明 worker 执行。细化实施与负向验收条件已写入 Hepta 审计第 5 节。

### 3.3 Chain 已有边界不能被“闭合”标志替代

Chain `cell_native_v1/execution.rs` 有实际 gradient/momentum 更新，使用固定 route/discrete state 的 stop-gradient，并非全网络 BPTT。采用 owner 管理候选观察、Adopt/Retain/Defer/Rollback 和 selected guard；权重采用不会自动授予执行权限。拓扑、tokenizer、运行软件改变也不能伪装成普通 adapter delta。

已有真实 Selection/NextUse 记录中，后续任务曾答错；同一 principal 的另一个 run 不是独立消费者。2026-11-23 Circuit 档案是约 6.3 KB base 权重的两任务工程夹具，2,000 development ledger units，training/learning bonus/chainwork 都为零。最新 reader 仍明确返回实际消费者使用、生产采用和学习奖励为 false。不能靠改这些布尔值关闭缺口。

主干 required baseline run `43729710156` 为失败，包含 protocol-contract 与两项 cross-arch-cost；学习分支的 scoped archive CI 成功不等于主干所有必需检查通过。

本轮已继续读取这三个 job 的原日志和全部 27.54 MB 原始 artifact，并逐一核对 GitHub SHA-256。三处实际拒绝码均为 `CONFIRMATION_TARGET`：无攻击 baseline 在 4 秒内确认 1/1 笔，16 worker 压力阶段均确认 0/1 笔；顶层 `finite_target_met=false`，而 invariant 与 same-packet 检查为 true。每处五个原生测试都通过，因为 Rust 测试只断言协议/会计不变量，Python gate 另行检查业务时限。验收门正确拒绝了真实业务失败；具体运行时瓶颈仍未归因，未改变门限或重跑大 CI。原始绑定摘要与源码位置见 [chain_baseline_failure/README.zh-CN.md](chain_baseline_failure/README.zh-CN.md)。

## 四、本轮修复：两个仓库都必须执行每个 Cell 自身上限

Hepta 修复基于 `48ad021075fbd44663a8166468a151fc28359ed3`，Chain 修复基于 `d078e4effd39192d3193688c43840a9d37f4509d`。旧路径只看较宽的 Circuit 预算，可能接受“Cell cap=4，实际 input=5，但 Circuit cap 足够”的自洽记录。反例重新计算普通摘要，避免让无关 hash 错误掩盖实际缺口。

Hepta `check_prediction` 增加逐 Cell 输入/输出比较，并拒绝 `True`、`1.0` 冒充整数 `max_new_tokens`。Chain `circuit_work_from_rows` 增加原生协议、exact positive integer、模型 cap≤Circuit cap、实际计数≤模型 cap。原 EOS 接受范围保持，因为旧材料未完整冻结 PAD、beam 和返回序列策略，不能擅自假设“EOS 后绝不可能有 PAD”。

Hepta 20 个测试实际用时 1.868 秒。Chain 初始 scoped regression 38 个方法 0.208 秒，根任务在真实 checkout 独立复跑同 38 个方法通过。进一步发现消费端接受零长度输入、生产端要求至少一个 token；保留两个旧错误接受反例后补齐 input-only 下界，output 仍允许零，最终共享 checkout 40 个方法全部通过，0.227 秒。Chain 出版负例经真实 `execute→paired_performance→COST/DELIVERY` 路径，mock worker 与计费来源；修复后保留 worker 原输出并拒绝生成 COST/DELIVERY。这是工程拒绝验证，未声称执行真实模型或支付。

当前 source map 最初因 sparse checkout 缺文件而明确 REFUSE。本轮实际恢复全部 1,498 个缺失路径，逐 Git blob 验证，其中 186,517,614 字节需下载，1,733,842 字节已有于本地 Git；没有覆盖五个修改文件。最终在完整 2,650 个 declared paths 上执行原 checker，exit 0，current-source correspondence 为 true，全部既有 HOLD/production false 和 frozen rosters 保持。另有 18 个 source-map 控制通过。原 REFUSE、恢复清单与最终通过分别保留，没有把缺文件或 unit pass 冒充完整检查。

Hepta `execution_binding()` 哈希包含 `circuit_bundle.py`，所以采用新代码必须重建并冻结新的 bundle，再走既有准入；不能重写旧 manifest 冒充同一次执行。两个修复通过独立互审。Hepta 已运行原 `just fmt`；研究脚本的封印源码不在该 recipe 的默认 Python 范围中，已执行的原始源码保持字节身份。

## 五、无 BP 分布式学习：精确命题和实际数值结果

### 5.1 可以证明的范围

固定相同特征映射、归一化、标签含义与样本权重。对第 i 个节点的设计矩阵 X_i 与目标 Y_i，目标为：

\[
J(W)=\sum_i\|D_i^{1/2}(X_iW-Y_i)\|_F^2+\lambda\|W\|_F^2.
\]

令 G=Σ X_iᵀD_iX_i，B=Σ X_iᵀD_iY_i，则最优解满足 `(G+λI)W=B`。均方而非平方和目标应使用一致的 nλ 缩放；截距是否受惩罚也必须统一。各节点可以聚合充分统计量，无需对编码器反传。直接平均各自最优 W_i 一般不等于这个解，因为矩阵求逆是非线性的。

这个实数命题不保证 FP32 稳定：对满列秩设计，未加正则的正规方程在 2 范数下把条件数平方。更稳妥的是压缩 `[D_i^(1/2)X_i,D_i^(1/2)Y_i]=Q_iR_i`，聚合 R 再 QR；本轮实验的 D_i=I。因为正交变换保持范数，对所有 W，局部目标都由 R 完整保留。需要保留包括目标残差在内的全部经济 QR 行；正则项仅在聚合完成后加入一次。这是既有 TSQR/square-root 思想的应用，不是本轮创造的新算法。[通信避免 QR 原始报告](https://www2.eecs.berkeley.edu/Pubs/TechRpts/2008/EECS-2008-89.html)

贡献身份必须绑定 encoder/model、架构、backend、归一化、输出 schema、来源去重和样本数量。不同 teacher 的 latent 坐标不能直接相加。源 ID 防意外重复，不等于证明独立人类；统计量也不自动保护隐私。

### 5.2 实验不是另造一个无关 ridge toy

直接复用 Hepta HCSN `951e6f06b6b5a0595a3714df7767426f8e71c546` 的已发布源、固定隐藏参数和训练数据。输入恢复清单为 120 个文件，6,125,258 字节，包含原 115 个下载项及其余源依赖闭包；按 Git blob 与 SHA-256 校验。每个模型实际重新跑原 FP32 recurrence，train/validation 特征与上游制品逐位相同，归一化也独立重算并逐位相同。

四架构 HCSN、generic_rewards、generic_force、tanh_state_matched；三 seed 65201/65203/65209；24 维特征加截距；128 训练行按 target 排序分给四个非 IID 模拟贡献者；64 验证行。七种方法使用同八个 λ，按实际 FP32 验证误差选择。共有 672 个拟合候选、84 个选中头。它们在 fresh 数据生成之前全部封存；新测试每组 512 episodes，分别有 ID 和 a/b 及目标放大 1.5 的 OOD。

第一轮复核发现 NumPy 2.3.5 的 QR/solve 内部会升到 double，故第一轮“qr32”只描述 FP32 存储因子，不能当作纯单精度 QR。原源码、seal、数据和结果完整保留在 `numpy_mixed_v1/`；更正记录明确标注该限制。第二轮改为显式检查 LAPACK `sgeqrf/sgesv` 与 `dgeqrf/dgesv`，额外保存 cast 前 64 位系数，使用新的 ID seeds 87601/87603/87609 和 OOD seeds 97601/97603/97609。没有用第一轮测试重新调 λ、架构或选择规则。

QR32 的局部/合并分解是真 FP32，最后小型 SVD 明确为 FP64；它不是全管线 FP32。第二轮主要结果如下，表内是三 seed 平均 MSE，越低越好：

| HCSN 学习方法 | 新 ID | 新 OOD |
| --- | ---: | ---: |
| 集中 SVD64 | 0.0000342506 | 0.000924754 |
| 分布式 Gram32 | 0.00405350 | 0.0316520 |
| 分布式 Gram64 | 0.0000342577 | 0.000926398 |
| 分布式 QR32，小系统 SVD64 | 0.0000343575 | 0.000927441 |
| 分布式 QR64 | 0.0000342506 | 0.000924754 |
| 四个局部头直接平均 | 0.000828174 | 0.00352324 |
| 同一冻结头上的 L-BFGS | 0.000113897 | 0.00437812 |

四架构合计：QR64 的 96 个候选部署权重与集中 SVD64 逐位一致，24 组 fresh MSE 全相同；QR32 在所有 24 组自身 λ 和固定 SVD λ 比较中都优于 Gram32；直接平均局部头在 24 组中都差于 SVD。当前设计矩阵条件数约 `7.22e4–8.67e5`，与正规方程风险一致。四贡献者打包数字载荷 QR32 为 5,616 字节，Gram32 为 5,600 字节，另有来源身份开销；这不是实测网络吞吐或广域通信加速。

第二轮 fit 为 4.760 秒 wall/4.759 秒 CPU，fresh evaluation 3.857 秒 wall/3.854 秒 CPU，均为 imports 后单线程 CPU 范围，零 GPU/外部 teacher 调用。第一轮及独立复核成本另存，没有删去。不能将 L-BFGS 的耗时比宣称为全训练加速：它只优化读出头，12 个选中结果中 10 个达到 1000 次迭代上限；并不是双方同精度都收敛的比较。

独立复核重跑了 12 组 train、12 组 validation、24 组 fresh forward；672 个候选的 train/validation 部署 MSE、84 个选择、336 个 fresh 比较全部精确相同。第二轮还从保存的 precast64 系数重算所有 objective、相对 SVD 权重/预测误差及 96 个 L-BFGS 梯度范数，误差均为零。详见 `explicit_lapack_v2/results/INDEPENDENT_POSTRUN_REVIEW.md` 与 `COMPARISON_DIAGNOSTICS.json`。

这些发现关闭的是“共同坐标的固定读出头是否存在可用的分布式无 BP 聚合路径”。四分片是模拟贡献者；没有新真实用户、隐藏训练、learned topology 或 foundation-model 泛化结论。三模型 seed 也不足以推出普遍统计规律。

## 六、最新权重编辑能代替多少 BP

### 6.1 不能把权重编辑一概视为旧事实记忆修补

2026-11-26 的 [WeightCode v2](https://arxiv.org/html/2611.25476v2) 让冻结 LLM 生成检查权重/激活并写入持久编辑的程序，主协议不使用目标梯度或有限差分优化。论文包含新计算能力、保持旧行为、在兼容独立训练网络上重新测量并执行程序的研究结果。它属于前沿预印本，尚不能外推为任意大网络的通用训练替代。

本轮在其官方仓库固定 `297c24db4b63c09a78d3552ac5f90865eaf95c9a`，真实重放了 SCAN 发布程序：新命令 0/2568 到 2563/2568，旧命令 996/1000 保持，之前正确的旧项没有被破坏；改变 257/803975 参数。规范 tensor hash 为 `6c9bc3bdaf347dfb6c868a71f17506bea58ab51f82707f236692604dc34198a0`，与官方一致；独立冷进程重建、序列化、回读再次一致。

官方重放加完整评估 138.297 秒，前置下载 73.484 秒，父/子进程各限一计算线程，零 GPU、零 LLM/API 调用。这里复用已经发现的程序，不包含原 LLM 诊断和搜索费用；没有现场 BP 对照，不能据此宣称端到端训练加速。完整输入/源码身份、driver 和日志见 `weightcode_scan/`。

[Sparks of Weight-Space Programming](https://rikiyat.github.io/blog/weight-space-programming/) 提出的是一类方法，而非统一算法；其广义概念可以包括梯度。[OpenWSP](https://arxiv.org/abs/2611.36676) 在 152 项、360M–1.7B 开放模型上做隐藏测试，表现仍高度不均匀。对 Hepta 合理的工程对象是“带预算和保持条件的可复执行权重程序”，而不是任意 delta 的无条件复制。

### 6.2 AlphaEdit 不是整条流程零 BP

[官方 `compute_z.py`](https://github.com/jianghoucheng/AlphaEdit/blob/main/AlphaEdit/compute_z.py) 明确使用 Adam、`loss.backward()`、`opt.step()` 求目标向量。最终矩阵更新的解析形式，不能消除上游优化。其保护旧 key 子空间的思想可以借鉴，但不能说它保证所有旧能力永久不变。

若 K₀ 是要保护的旧特征行，P=I−K₀†K₀ 为其零空间投影，对新残差 R=Y−XW₀，在 λ>0 时可求：

\[
\Delta W=P(PX^TXP+\lambda I)^{-1}PX^TR.
\]

于是实数算术中 K₀ΔW=0。λ=0 时应在保护零空间内求最小范数解，或使用相应 Moore–Penrose 伪逆，不能沿用普通逆。实现应解线性系统，不显式求逆；需记录 rank、阈值、残差与条件数。如果 XP=0，新信号落在禁止改动的方向，编辑无法满足目标。若 K₀ 已列满秩，则 P=0，线性头没有任何非零严格保留编辑可做。这是容量约束，不能通过换优化器消除。

本轮进一步对上述 12 个真实模型的 64×25 验证特征矩阵生成了**精确满秩证书**。利用 FP32 数都是二进有理数，逐行清分母得到整数矩阵；每个矩阵都有一个 25×25 子式的模 `2^61−1` 行列式非零。另一实现以整数 Bareiss 算法重算完整行列式，12/12 全部非零。因此这批固定坐标上的严格保护零空间确实为零，不只是浮点 rank 的猜测。构造约 0.111 秒，独立整数复核约 0.044 秒，材料见 [protected_edit/README.zh-CN.md](protected_edit/README.zh-CN.md)。

这个证书只约束实数等式 `K₀Δw=0`。只保持 FP32 舍入结果、分类正确率或允许小旧任务误差，要求更弱；改变 encoder、增加分支也超出该证明。FP32 阈值下的有效 rank 在 20–25 之间，近零方向可以支持软保护。扩容时还须检查新列在旧样本上的独立性；增加 Cell 数量本身不保证留下可编辑零空间。

### 6.3 类神经算子提供结构优势，但不自动变成全局线性训练

固定生成元/系数和边界的线性方程、固定策略/特征的某些值函数评估，以及固定编码器的读出头，可以用解析解或数值线性代数学习。内容依赖漂移/噪声、可学习边界、最优控制 max、QVI obstacle、reset 状态和图结构改变，会形成非线性或分段问题；“内部算子可解”不推出所有参数一次闭式全局最优。

如果 value/risk/flow 都是同一输入 x 的确定函数，它们与 x 的联合没有新增信息，但可能提供更适合有限容量网络的表达和计算方式。应做同维度普通非线性特征、同参数和同预算对照，并验证内容确实改变了相关动力学。任何原始编码碰撞都会限制之后的权重编辑：如果两种需要不同行为的输入被编码成完全相同的特征，下游头不可能区分。

可行近期组合是：固定/慢速表征 + 快速 QR/RLS/受保护局部编辑 + 经验证的权重程序 + 少量必要的表征/图学习。是否最终可以彻底移除 BP，仍需跨任务新能力、长期保持和完整成本的实际证据。

## 七、怎样形成高效、确有贡献的 Neural Circuit

把紧密循环留在本机或低延迟计算岛；广域网络交换低频、有语义的紧凑消息和版本化学习统计量。不能把每个神经状态步都变成 WAN RPC。若 N 个 Cell 每轮最多连 k 条边、每消息 b 字节，通信量为 O(Nkb)，稠密全连接为 O(N²b)；关键路径仍受串行 round 数和 RTT 约束。这是复杂度关系，并非本轮测得速度。

每个消息应具有 sender/receiver、schema/坐标版本、范围和预算、parent model、时间或 episode 绑定。不同编码器的 latent 需要显式 adapter 对齐和资格；已学习统计量不能跨不兼容坐标直接混合。路由应允许拒绝、回退与校准不确定性，而不是永远选择表面分数最高的 teacher。

组织结构的增长目标应体现独立增益与资源代价，例如 `utility − α latency − β bytes − γ compute − δ interference`。只有新边/新 Cell 在未参与选择的任务上提供可重复边际价值，才扩大结构；持续无贡献的模块应合并或移除。多用户来源相似、重复或有偏时，新增并发量可能只扩大成本。

源码审查发现了当前实验的关键旁路：八个 Cell 都接收全部 a/b/query 输入，最终 head 又读取全部 24 维特征，因此原任务从信息分配上根本不要求 Cell 间通信。一个不通信但各自存住 a、b 的系统就能完成任务。当前 12 个 FP32 模型确有非零稠密反馈，但其隐藏参数逐位等于随机初始化；旧 primary 则确实训练过反馈强度，两者都没有学习增删边。原 MSE 很低不能证明组织结构已形成。

每 Cell 的 28 维状态经 3 维摘要进入其他 Cell，并被每个接收 Cell 压成一个标量 drive。两个 refractory queue 位置具有完全相同的当前摘要，却会在下一步分别释放和继续等待，这是一个解析的信息混叠反例；它不证明旧任务失败，也不把整个动态状态降成三维。后继通信任务应让 A/B source 分别掌握私有输入、sink 只看 query 且 head 只读 sink，堵住广播与全局 head 旁路。在该新任务中，若 B 在截止前对 sink 没有因果路径，均匀独立 b 与等概率 query 给总体 MSE 下界 1/6；该下界不能套到当前广播输入的旧任务。

证明“形成了有用 Circuit”至少需要共同预算下的 strongest single、共享模型、固定图、同边数随机图、无通信与 learned graph 对照；还要删消息、置换发送者/内容，并在信息分散、必须组合的 held-out 任务中观察因果下降。router 选择既有强 teacher 的收益，与 Cell 间学习形成新能力，应分开计量。当前 HCSN 的实际耦合和混淆因素另见 `CIRCUIT_CAUSAL_AUDIT.md`。

本轮已把其中一个较小问题继续推进到实际实验。对三个 HCSN 的旧 validation，保持所有隐藏权重、head、normalizer、自身反馈不变，分别将跨 Cell 消息清零、替换成只由原训练输入计算的均值、或按发送者在 episode 之间固定置换。原路径与上游特征/预测逐位相同后才实施干预。三个 seed 的平均 MSE 从原来的 `0.0000348120`，分别变为 `376.739`、`11.6949`、`0.386496`；原概率不变量全部保持。完整子进程含启动和读写为 1.570 秒、单 CPU、零 fit/梯度/GPU/API。另一实现以约 1.29 秒独立重放全部 12 条件，特征、状态、预测和分数逐位一致。详见 [circuit_diagnostic/REPORT.zh-CN.md](circuit_diagnostic/REPORT.zh-CN.md)。

由此可以确认这些冻结模型依赖当前上下文的动态跨 Cell 消息，但还不能说训练出了拓扑或通信优于重新拟合的无通信模型。旧 validation 已参与原 head 选择；episode 置换也会在后续状态间形成跨 episode 耦合。巨大误差包括冻结 head 对特征联合分布改变的敏感性，不能当作通信的一般增益倍数或把各 episode 当成独立因果重复。

现有 [Decoupled DiLoCo](https://deepmind.google/blog/decoupled-diloco/) 和 [Streaming DiLoCo](https://developers.googleblog.com/en/distributed-llm-training-across-metros-streaming-diloco-in-maxtext/) 支持低频跨计算岛同步的设计方向；它们仍维护一致模型并使用本地优化，不证明不兼容 teacher 权重可以直接平均，也不提供 permissionless Byzantine 安全。[AgentNet](https://proceedings.neurips.cc/paper_files/paper/2025/hash/9a379c1b05793d1c42dc832269834515-Abstract-Conference.html) 可作代理组织参考，但代理图本身不是新预训练 foundation model。

## 八、HIA 的正确位置

HIA 可以用来表达有界算子、形状/类型、确定性数值 ABI、数据依赖、可审计的权重编辑程序及运行预算；如果编译后减少解释/调度/拷贝开销，它可改善实际执行效率。它不能提供缺失的监督信号、训练目标、跨模型坐标语义、图学习或独立任务收益，也不能消除网络延迟。

本次读取的最新 `84bd4e794cc0a95d8a3caed2eaee9ad65b16d360` 有 40 个 `.hepta` 模块，其中 37 个 opt-in caller kernels、3 个 oracle-only，实际集中于文本、patch、模板、策略等组件；15 能力组为 13 pending、2 partial，完整 workspace/product/performance 资格仍 false，默认 Rust dispatch 保留。不能把这些 HIA 模块当作已学会协作的神经 Cell。

优先为真正需要的 feature extraction、局部状态更新、QR merge、稀疏 message dispatch 和权重程序执行做相同输入/精度的端到端比较；不应把“先把所有代码重写成 HIA”设成研究学习效果的前提。采用语言前后要比较实际数值、加载与消息成本，不只比较一个裸 kernel。

## 九、Proof-of-Useful-Work 必须拆开的事实

1. **执行事实**：确切来源、父模型、程序、输入、运行版本和输出是否相符；真实 worker 是否完成。
2. **学习效用**：同样数据与预算下，候选是否在独立保留任务上改善，并保持旧能力。
3. **真实使用**：确切候选是否被独立消费者采用，在未来任务产生效果。
4. **共识成本**：攻击者能否通过复制、预计算、简单输入、低秩结构或选择性提交取得更便宜的工作凭据。

前几项的身份哈希并不自动证明后几项。高效直接编辑成功时，更不能按其“本来需要多少 BP FLOPs”虚构实际 chainwork。工程开发费、学习效用奖励和共识工作 credit 应保持不同证据与结算域。

冻结 paired evaluation 要包含父/候选、保留集、所有失败候选和检查次数；反复公开同一 holdout 会给自适应编辑器泄漏选择信号。评估后需精确 adoption/load/NextUse 关联，并有幂等结算和可回滚状态。私密/延迟评估、独立 issuer 与去重是必要设计元素，但本轮未证明它们已使经济系统抗女巫、串谋和投毒。

[任意矩阵乘法 PoUW](https://arxiv.org/abs/2504.09971) 针对计算难度提出具体构造，最优对抗安全仍以猜想表述；即使算术证明成立，也不证明选取任务对人有价值。[PoL 攻击研究](https://arxiv.org/abs/2208.03567) 说明某些 checkpoint 重放凭证可被低成本伪造；不是对所有可验证学习的不可能性结论。Chain 应逐项测试自己的威胁模型，不能靠沿用名词完成安全证明。

## 十、剩余 blocker 与关闭所需的证据

| blocker | 本轮状态 | 严格关闭条件 |
| --- | --- | --- |
| Circuit 单 Cell 资源契约 | producer/consumer 修复及 scoped 测试完成 | 正常集成后冻结新 bundle，保留原历史执行身份 |
| 固定特征的去中心化数值聚合 | QR64 精确部署等价已在当前制品上证实；真 QR32 可用 | 生产数据接口、实际分布式传输和 adversarial admission 另行资格 |
| 直接权重编程能否增加行为 | 官方 SCAN 实例真实重放成功 | Hepta 自己的未见任务、保持集、程序发现成本及长期序列编辑对照 |
| 真正外部轨迹→原 worker→V3→Memory fit | 两分支各自有实质实现，组合仍未闭合 | 同一冻结版本下真实源、完整 reservation-aware profile、原 owner 当前性与冷恢复 |
| 表征和输入信息足够 | 当前小任务有正例；通用 agent 轨迹未证实 | 语义/顺序/工具状态可辨别，真实任务的同预算表征学习对照 |
| Cell 间通信有因果价值 | 已证实三个冻结模型依赖动态消息；learned topology 尚缺证据 | split-information 任务、重拟合的学习/固定/随机/无通信图对照及独立新任务 |
| 多用户带来正迁移 | 未关闭 | 独立用户 A 训练、B 盲评、C 后续采用；重复/冲突/毒化来源压力测试 |
| 有用贡献可安全结算 | 身份/读取/拒绝路径较强；实际收益链尚缺 | 同一候选真实未来使用、独立原始 receipt、完整成本、抗复制/串谋/女巫分析 |
| HIA 提供系统收益 | 有 opt-in kernels，完整资格未过 | 相同功能、精度、硬件和网络条件的完整工作负载比较 |
| 自己的 foundation model | 未关闭 | 断开外部 teacher/API 后自有参数独立执行，跨域盲测、保持、扩展曲线和部署证据 |

真正能判定终局的是这些证据，而非连续运行时钟。科学命题可能得到负结果；负结果应关闭一个错误方向，不能被改写为原愿景已经实现。下一阶段应按上述依赖逐个产生真实组合证据，不扩大无目的训练，也不把未解决事项包装成定时任务后的“已完成”。

## 十一、重现与文件索引

Python 环境为 3.12.16、NumPy 2.3.5、SciPy 1.17.0。无 Torch/GPU 要求。输入恢复命令：

```bash
python fetch_inputs.py --destination /tmp/hepta-hcsn-inputs
```

`fetch_inputs.py` 逐项校验原固定提交的字节长度、Git blob 和 SHA-256。它恢复历史 `FETCH_RECEIPT.json` 的确切字节供旧 seal 验证，同时另写本次恢复的耗时和下载量，不把历史下载耗时冒充新测量。

新实验应使用新的输出目录；代码拒绝覆盖已开始的 fresh evaluation：

```bash
export OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1 MKL_NUM_THREADS=1 NUMEXPR_NUM_THREADS=1
python explicit_lapack_v2/run.py fit --inputs /tmp/hepta-hcsn-inputs --output /tmp/hepta-qr-new-run
python explicit_lapack_v2/run.py evaluate --inputs /tmp/hepta-hcsn-inputs --output /tmp/hepta-qr-new-run
```

复跑上述已公开种子属于重现，不能再宣称是未见的 final holdout。独立校验脚本保留实际执行版本，迁移环境时只需修改其 ROOT/OUT/SRC 路径；任何新候选/新协议必须重新封存，不沿用本轮旧 hash。

`numpy_mixed_v1/` 保留第一轮未改动源码与结果、精度更正和独立复核；`explicit_lapack_v2/` 是显式 LAPACK 版本；`protected_edit/` 是精确满秩证书；`circuit_diagnostic/` 是已执行的冻结消息干预；`weightcode_scan/` 保存外部官方重放证据。所有实验制品的来源、完整结果与独立核对记录随本次研究提交保存。
