# Hepta Weight-Space Programming：实际权重、共享修复与 HIA 闭环

本版：V62。用户日历基准为 **2026-12-20，America/New_York**；设备与归档中的 12 月 21 日时间按来源保留。本文集中列出当前结论与支撑证据；较早逐轮记录保存在[不可变 V61 全文][old]及原始实验目录中。实际观察、数学推论、作者报告和待执行方案分别标明。

## 一、目前最有用的结论

**直接修改权重能够修复某些真实行为缺陷，但“解析算子正确、局部修复成功”并不自动带来根收益，更不自动带来净 NDU 提升。** 已有三类具体证据：

1. 固定 BP4 的 Q147 直接编辑与真实 Adam 训练都修复了同一个 READ→WAIT 决策，161 个设计世界的两条 law 各为 1 根改善、160 根不变、0 根退化。随后独立生成的 128 个世界上，直接编辑根增量全部为零，训练为 1 改善、126 不变、1 退化。[D161]；[D128]
2. 新增一个 ReLU 残差确实改变了四个目标状态，并保护其余 593 个保存状态；但原世界根到编辑集的首次命中概率严格为零，根价值增量也严格为零。这个扩容例改善条件状态，却为每次执行增加计算。[old]
3. 本轮将完整 177 世界、76,984 状态的双父联合可达闭包定位为 **1,569 状态**。219 处 R3 恢复目标中，只有 **6 处**位于根可达闭包，且对应六个原退化世界。已证明只在这六处恢复 R3、其余保持 E6 的抽象策略，在两条固定 law 下均严格提高这六个世界相对 E6 的根价值，其余 171 世界根值保持；共享 Q147 权重实现仍需实际求解和验证。[R177]；[SIX]；[MATH]

这把剩余工作缩小为一个具体问题：在原表示、参数域与浮点语义下，能否用同一份权重实现六个目标动作，同时保住其余 1,563 个闭包动作。按状态给出的策略表尚不等于安装到模型的权重修复。

HIA 本轮 **319 状态、957 条读出行**的原生构造与保存参考逐字一致，且接上原 18,117 项 inverse 和 9,093 项 projection 的来源。完整原生规划器、新候选质量和生产采用仍需要各自的结果。[H319]

## 二、Pocket4：当前 checkpoint 与真实运行状态

### 2.1 最新只读观察

本轮 control 与 evaluation 为先后读取，**不是原子快照**。读取结果为 114 completed、2 failed、0 running、0 admitted；设备处于 **HOLD_NEW_TRAINING_FORWARD_WINDOW**。因此这次读取时没有正在执行的训练任务。[P4]

当前候选 ID 为 8fe51f354c8a75001b0948c3588cab7d62dcb54c90f932f32e7bf9eb1505bf5a。完整 adapter.safetensors 为 9,988 B，SHA256 为 94a8a2275e92fa6343b5c2b662c3a440c3cc870f067d73e86bb1c0069b880ee0，与前次 V60 相同。

| F32 张量 | shape | 因子坐标数 |
| --- | --- | ---: |
| act_head.2.A | 1×64 | 64 |
| act_head.2.B | 2×1 | 2 |
| scorer.1.A | 2×768 | 1,536 |
| scorer.1.B | 4×2 | 8 |
| scorer.3.A | 1×768 | 768 |
| scorer.3.B | 1×1 | 1 |
| 合计 | 六张量 | **2,379** |

这是实际 LoRA adapter，与离线 Fit53 的 Q147、HCSNQ001 的 166 参数属于不同模型。主分支另一项已读的几何分析把它映射到 3,968 个有效矩阵支持坐标；因子缩放自由度使因子范数不能替代有效 BA 修改量。其中 scorer.3 的相对矩阵 L2 修改约 0.00468838，已占声明 0.005 层预算约 93.768%。这些是固定来源中的条件性几何结果，尚非完整 GPU 前向或收益验证。[P4G]

### 2.2 训练次数、独立样本与前向收益

实际配置为每个 job 从指定父模型开始，job 间重置优化器；episode 内连续保留优化器状态。价格阶段最多 32 条唯一记录、4 epochs、64 次优化步，固定取末次预算点。辅助 ACT 阶段为独立 AdamW，最多 20 对、40 条唯一记录、80 次优化步，encoder 与 price 参数不更新。重复 presentation 不增加独立样本，114 completed 也不代表 114 次累积模型升级。[P4]

当前候选注册为 **NO_FORWARD_TRIAL**，future_observations=0，trial_allocated=false；没有足够连续开放窗口。最新资源记录已无资源 blocker，可用内存约 12.63 GB，但训练与 forward 窗口限制仍在。automatic_trading=false、broker_orders_sent=0、promotion_performed=false。该候选的新端到端收益尚未由 forward 数据建立。[P4]

离线解析修复可以减少权重搜索成本，但不能生成尚未出现的市场观察，也不能用训练损失代替部署后的收益。


## 三、最新 Weight-Space Programming：方法与复现

### 3.1 WeightCode：可重用程序生成权重

已完整审阅 arXiv:2611.25476v2 正文与附录，并核对作者代码固定提交 297c24db4b63c09a78d3552ac5f90865eaf95c9a 的关键路径。原链接现指向 Gen-Verse/Weight-Intelligence；代码提交早于论文 v2，不能自动视作全部 v2 实验的同版本实现。[WC]；[WCA]

核心对象为程序 \(p(W,I)\)：读取网络与经验，重新定位单元或构造变换，返回原张量名、原 shape 的差量，最终存为 F32；安装后仍由原网络运行。程序跨网络重建重新消费目标网络和数据，不等于复制源差量，也仍有实例化、前向和验收费用。

执行代码限制既有键与 shape，固定架构有实际支撑。论文 LEARN 的 20% 实际变化条目门与一般技能默认 5% 分属不同设置。retention 使用 **fixed−broken 的净正确数**，不能改述为“最多破坏相同数量的样本”，也不能替代 Hepta 的逐状态价值门。转移入口保留 within_limits=false 的诊断子模型，有指标或 status=ok 不等于通过编辑限制。[WCA]

### 3.2 官方 SCAN 重建与九臂消融已完成

前序实际运行了作者固定版本的 SCAN 重建程序。checkpoint canonical SHA256 为 6c9bc3bdaf347dfb6c868a71f17506bea58ab51f82707f236692604dc34198a0，与官方一致。网络 803,975 参数，实际改变 257 个，约 0.032%。这是作者发布程序的重建；历史编辑代理为 Claude，没有声称是一场新 GPT 会话自主发现。[old]

| 固定臂 | 新任务正确 / 2,568 | 原任务正确 / 1,000 |
| --- | ---: | ---: |
| 原模型 | 0 | 996 |
| 完整编辑 | **2,563** | **996** |
| 仅输入 embedding | 0 | 996 |
| 仅输出 weight+bias | 683 | 996 |
| 输入＋输出 weight，去 bias | 0 | 996 |
| 完整修改取反 | 0 | 996 |
| 同支持、同范数随机 seed 0 | 0 | 996 |
| 同支持、同范数随机 seed 1 | 9 | 996 |
| 同支持、同范数随机 seed 2 | 634 | 971 |

完整程序关联 jump 与已有 walk/look/run 表示，并调整输出 bias；部分权重分量不能重现完整收益。五个剩余失败命令保留，未据此追改。程序执行 220.6127 秒，10 次静态 forward、15,195 序列；九臂评估 265.803 秒，72 次 forward、32,112 序列。没有目标梯度训练不等于没有样本或前向成本。[old]

### 3.3 更近期结果要求保留强训练基线

| 一手来源 | 对当前方法的意义 | 本项目状态 |
| --- | --- | --- |
| WeightCode，11 月 26 日 v2 | 固定架构内可重用权重程序；联合组件消融重要 | SCAN 已重建；固定代码独审新增发布 |
| WSP Toolkit，12 月 14 日 | shape/finite 通过与预算、质量通过是不同接口 | 真实 BP4/Q147 的 inspect/check-patch 已运行，识别 98 处修改 |
| Post-Cutoff Tabular Data，12 月 16 日 | 知识先验与结构贡献需分离；随机切分不等于时序预测 | 固定作者提交，复现结果单列 |
| [Tool-use sensitivity][TOOLS]，12 月 16 日 | 代理工具与任务选择影响成功率 | 原文审阅 |
| [HAR 对照][HAR]，12 月 17 日 | 作者四数据集上的训练优于所测 WSP，不能只选成功例 | 原文审阅 |
| [ASPIRE]；[ASPIRE]，12 月 18 日 | 固定结构补偿提供解析启发，但不是同一种 LLM 权重代理 | 原文审阅 |

Post-Cutoff 论文使用 32 条训练样本、5 个随机分层切分，9 个真实任务加一个负对照；作者报告 named WSP 平均 0.783、blind 0.736。命名优势未校正 p=0.008，Holm 后为 0.086；没有证明优于所列全部强基线。其若干明日任务使用对应日已观测协变量，不能直接当严格实时预测。复现必须区分发布程序重建、旧 checkpoint 原字重放与重新调用 LLM 设计。[POST]

GPT 的实用角色是读取源码、张量布局、激活及反事实，提出可执行权重程序。当前证据不支持仅凭任意大数组就普遍读懂语义电路。Hepta 的解析状态、首达/重置结构、合法动作和价值目标，可以先把问题缩小到可达状态与共同权重条件，再由实际运行裁决。


## 四、七个模块：已定位的问题与可编辑边界

| 模块 | 实际来源与发现 | 当前修复边界 |
| --- | --- | --- |
| 状态表示 | Fit53 为 85→48 body，附偏置得 H49；完整输入/记忆/mask 的别名和共享线性约束均需检查 | 改 head 不能加入缺失信息；没有别名冲突也不保证共同 Q147 可行 |
| First-Passage | HCSN 保存通量、active/escape 和边界检查；没有定位到该解析算子的实现错误 | 若问题来自首达核、物理状态或边界，必须改对应过程，读出编辑不能改变已固定的首达律 |
| Reset | age/FIFO、释放质量与新边界位于 law_step；AGE=8、RESET=0.2 等是代码语义 | 改 reset 语义后须重建状态和 hidden；它们并非可任意调整的神经权重 |
| Call/Put | Fit53 的终止分数是 \(1-2p\)、\(2p-1\)，\(p=\sigma(\operatorname{clip}(z))\)，STOP=0 | 两终止通道不能独立任意改；实数 sigmoid/tanh 等价不保证原浮点执行等价 |
| Belief | B49 控制 logit 与终止分数，固定 H 可编译为 logit 区间条件 | 固定 READ 已严格高于 WAIT 时，仅改 B 不能让 WAIT 获胜；联合 B/Q 可能改变 learned law，需重新验证 |
| Continuation Q | 单状态 READ→WAIT 已由真实存储 Q147 实现；本轮找到六个根可达动作修复目标 | 需共同参数、原域、F32 存储与真实执行均成立，不能拼接逐状态权重 |
| NDU 价值控制 | 已见设计集修复、新环境零根增量和非根退化；无暴露的局部修复不贡献根收益 | 验收必须含原根分布、风险、旧能力与计算/容量费用，不能用平均预测误差替代 |

上述模块定位来自实际源码和保存输出；当前没有证据把所有端到端损失归因于 First-Passage/Reset 权重错误。HCSNQ001 的 166 参数中，76 个影响动态 body，90 个是 8→10 带 bias 读出；只改后 90 个不能改变输入流和固定边界规则。[old]

### 4.1 已有一个“继续改 head 无法得到大收益”的定量结果

在 HCSN 的固定 48 行、8 维流式读出上，event 与 risk 特征高度接近。保存数据给出的条件数下界超过 **1.426×10⁸**；标准化两列后仍超过 **2.223×10⁶**，不能只归因于尺度差异。单坐标逐行无损域均为零；进一步证明 event/risk 两参数整个实数平面的逐行无损域也只有零。[old]

八维联合方向能够严格改善全部 48 行，但在原 \(L_\infty\) 半径 1 与逐行误差不增约束内，**任意八维 head 编辑的 MSE 改善上界只有 \(3.8708433526691255\times10^{-8}\)**，约为原 MSE 的 0.0001452913%。上界由实际保存的非负乘子、精确有理残差构造，不依赖浮点 LP 宣称精确最优。[old]

已有候选实际改善约 \(1.27837\times10^{-8}\)。还发现并修复一个存储边界问题：旧半径实际为 \(1+2^{-54}\)，向父值移动一次 nextafter 后变成 \(1-2^{-54}\)，全部 48 行改善保持。该实验没有新 body 前向或新 holdout，也不是生产 NDU 提升。[old]

因此，对这一固定表示和保护域，重复换优化器或反复训练同一个 head 无法产生大幅 MSE 改善。要取得更大改善，需要在明确的新合同下改变表示、保护范围或问题本身，不能偷偷放大预算后沿用原结论。

## 五、从局部修复转到六个根可达修复

### 5.1 两父价值包络

对每条固定 law，设两父为 R3、E6，保存差值 \(\Delta=V_{E6}-V_{R3}\)，包络 \(M=\max(V_{R3},V_{E6})\)。两父动作的包络 Bellman 残差可写为

\[
\Gamma_{R3}=P_{R3}\Delta^+-\Delta^+,\qquad
\Gamma_{E6}=\Delta^- -P_{E6}\Delta^-.
\]

这利用保存价值消去重复计算。单 law 每状态至少有一个父动作使残差非负；两 law 要求同一动作同时通过。完整共同闭包上 \(\Gamma_\pi\ge0\) 时，有限 DAG 的反向归纳给 \(V_\pi\ge M\)。这是策略层的充分条件，不是任意模型权重存在性定理。[SIX]；[MATH]

完整 177 世界的原 lazy 结果共有 219 处恢复 R3、3 处冲突。本轮沿两父正概率边构造完整根闭包，逐字比较两 law 标记，而不只比较总数；联合闭包为 1,569 状态，只有以下六处恢复可影响当前根：

| 世界 | ordinal | 状态 | E6 → 恢复动作 |
| --- | ---: | ---: | --- |
| iid17 | 66 | 251 | 1 → 4 |
| iid26 | 75 | 117 | 3 → 5 |
| iid31 | 80 | 20 | 2 → 1 |
| iid41 | 90 | 8 | 1 → 2 |
| iid55 | 104 | 116 | 2 → 1 |
| iid63 | 112 | 30 | 2 → 1 |

每个世界只有一个恢复点，且两 law 下该点都被原 E6 正概率访问。候选只使用两父动作，所以其路径仍留在已完整构造的联合闭包内。[R177]

### 5.2 严格根改善证明

在每个目标世界，设唯一恢复点为 d。其后继部分保持 E6，且完整共同闭包上的 E6 包络门通过，因此后继 \(M=V_{E6}\)。d 处相对 E6 的优势为

\[
A(d)=\Gamma_{R3}(d)+M(d)-V_{E6}(d).
\]

六世界×两 law 的 12 种情形中，11 个保存 \(\Delta(d)<0\)，故第二项严格正；iid41 learned 的 \(\Delta(d)>0\)，但保存的 \(\Gamma_{R3}(d)\) 严格正。于是 \(A(d)>0\)。首次抵达 d 前两策略一致，原 E6 的命中概率 \(p(d)>0\)，得

\[
V_{\pi_*}(root)-V_{E6}(root)=p(d)A(d)>0.
\]

这证明六个目标世界各自两 law 的严格 E6 根改善，并保持两父包络下界；不声称严格超过两父中较高者。目前没有用该式伪造尚未计算的数值增益，也没有把它当作共同 Q147、全状态无退化、新环境或净 NDU 已通过。[SIX]；[MATH]


### 5.3 三个全动作冲突也已实际算完

对 iid35/state124 与 iid53/states42、61，本轮检查了全部合法动作，而不只检查两个父动作：共 26 个精确 \(\Gamma\)，其中 18 个 terminal、8 个归一化转移行、20 条边。三个共同允许集合均为空，原计划保留 255 未解标记。[C3]

保存符号还给出一个更强但范围有限的结论：iid35 的 learned law 中全部合法残差非正，只有动作 2 为零，而 independent 在动作 2 严格负；iid53 两点的 independent 中只有动作 4 为零，而 learned 在该动作严格负。因此同一个随机动作概率向量也不能同时通过这两个 law 的一步非负残差门。这个结论只排除当前包络的一步充分门，不能证明完整价值优化无解。[MATH]

三个冲突均位于当前双父根联合闭包之外，在原两父各自闭包内也不可达。故它们不阻断本轮六点根修复定理；若要求任意初态或以后改变策略可达域，仍必须处理，不能删除原失败。[R177]；[C3]

本次三冲突实际 child CPU 0.7018 秒、parent CPU 1.053994147 秒，合计 1.755794147 秒；0 新 Actor、训练、solver 或价值 DP。完整归档 11,515,623 B，SHA256 dfcdc2e0bd555dc528e2e53edda220869dc15012ff3beb641ff453af6b494805，已保存。[C3]

### 5.4 共同 Q147 编译的具体合同

固定 E6 的 body、B49 和其他输出，三条 continuation 行各 48 权重加偏置，合计 147 个编辑坐标。对保存特征 \(\phi_s=(H_s,1)\)，目标动作 a 与每个合法对手 b 比较。first-legal-argmax 要求：

\[
Q_a>Q_b\quad(b<a),\qquad Q_a\ge Q_b\quad(b>a).
\]

不能给所有并列统一套一个非严格条件。若目标和对手均为固定终止动作，比较是常量；若常量条件失败，任何 Q147 都不能修复该规定动作，无需求解器。本轮唯一实际检查已完成：36 个保存 F64 字、6 次 first-legal、23 次顺序比较及 4 个终止常量比较全部通过，0 新 Actor、solver 或训练。两个终止目标原字分别为 3fd7c43f7c349a78 与 3fd7048e9a0525d8；必要条件通过仍不代表 Q147 可行。child 加 parent CPU 为 0.384462270 秒，完整原件 3,414,492 B，SHA256 7acd906e8557d46ca55240847248aac998400c8eb1533e79c495e45dc4d7ba04。[CONST]

原 R4 中心是 **P196**，不是 R3、563a 或 E6。恢复的原外盒为 P147±half，满足

\[
147\,half^2+\|B_{\mathrm{fixed}}-P_B\|_2^2\le16,
\]

因此该完整盒足以保证原 196 维半径 4。旧 95 个单坐标区间是不同对象，不能取其笛卡尔积冒充共同可行域。保持原外盒时，可为严格比较引入共同裕量 τ，用一次 LP 寻找 max-τ 点；这优化的是规定动作的裕量，不是全局 NDU 或最小修改量。

原 46,686 项合同作为独立完整后验保留。新目标的可行点不自动继承 E6 旧门通过，也不能将新求解器未包含的旧门默认为成功。唯一存储候选须分别经过 F32 舍入、原域、全部动作比较及实际数值执行；任何失败都保留，不能以连续求解器 success 代替。

固定表示与固定 law 下，若 deterministic policy 在一个参数区域内不变，真实价值在该区域也不变。优化 logits 或拟合误差可以不断下降而根值不动，直到跨过有价值的动作边界。因此把“根可达优势”先编译为动作条件，比盲目增加训练步数更贴合当前目标。[old]；[SIX]

## 六、直接编辑与传统训练：已经完成的质量比较

### 6.1 同起点、同 Q147、同设计目标

161 世界对照使用同一 BP4、固定 body/B、1,387 状态保护闭包、3,423 个可编辑比较与同一 F32 参数盒。直接法为解析投影加一次 SLSQP；训练为 2,048 次真实 Adam 更新和 backward，固定取最后一步，不选择中间最佳值。[D161]

| 指标 | 直接编辑 | Adam 2,048 |
| --- | ---: | ---: |
| 原连续 planning gate | false | true |
| 实际 Actor／精确根价值 gate | true | true |
| 每 law 根改善／相同／退化 | 1 / 160 / 0 | 1 / 160 / 0 |
| 改变 F32 词 | 98 | 98 |
| 全 71,433 状态动作变化 | 9，6 世界 | 62，35 世界 |
| 非根及全支持状态价值退化，独立／learned | 13 / 13 | 31 / 28 |
| 存储后半平方 Q 距离 | \(6.00069416\times10^{-8}\) | \(2.05068986\times10^{-5}\) |

共同目标 iid45/state23 的 READ→WAIT 根增益为 0.46264992867598836／0.4753715675506399，精确等于事先冻结的反事实；其余 160 根相同。两个候选都有非根退化，不能写成全状态无害。

原直接浮点端点有三条连续约束微负，最小约 −5.757×10⁻¹⁷，历史 planning=false 保留。后来对同一固定活跃集完成精确有理 KKT 重建，全部 3,423 比较、294 盒约束及原始—对偶差通过，得到连续内问题的唯一最优解；其 RN32 仍是同一份实际模型。这个新构造不追溯改写旧浮点失败，也不证明 F32 网格或全局 NDU 最优。[KKT]

构造阶段 worker 约 54.438 秒与 66.779 秒，均包括检查；完整模型验收各约 51 秒。新增精确求解 33.1685 秒、独立整数复核 0.58076 秒须另计。参数距离更小或某段程序更快，都不能直接当成总成本与泛化质量的胜利。

### 6.2 冻结后新生成的 128 世界

五个端点先冻结并发布，再取新熵生成 64 IID＋64 OOD。实际运行 281,960 次原 Actor、1,280 次精确 DP；该数据现已曝光并加入排除账本，后续不再称新测试。[D128]

| 相对 BP4 | independent 平均根差 | learned 平均根差 | 每 law 改善／相同／退化 |
| --- | ---: | ---: | --- |
| 直接 D | 0 | 0 | 0 / 128 / 0 |
| 训练 T | +0.0014783411 | +0.0014963878 | 1 / 126 / 1 |

训练的 IID 改善在 iid10，OOD56 两 law 均退化 −0.03。D 每 law 仍有 5 个非根状态退化，T 为 49；BP4、D、T 同时继承 17 世界至少一种 law 的原 max(P,R) 根 floor 缺口。该实验说明直接法更局部，但没有证明它在新环境平均收益上优于训练。

### 6.3 其他实际消融如何解释

Credit-g 的已曝光 667 行、固定 5-fold、46 参数结构中，统计 W-only 平均 AUC 0.771113；W 初始化加 1,000 Adam 为 0.755651；随机 seed0 加相同步数为 0.730778。10 个实际训练 fit、10,000 backward 均执行，训练 BCE 全部下降。这支持本合同下统计初始化有用；没有未见数据、最佳调参训练或完整 Agent 成本，因此不能外推为普遍优于 BP。[old]

固定 177 世界的较早三臂中，原生单轮端点相对 R3 的根为 8/166/3，Adam 为 22/77/78（independent）与 24/77/76（learned）；两候选均拒绝。端点目标与构造预算不完全相同，不能把它们作为等预算胜负表。更新的 E6 均值更高仍有六／五个负根和 446／440 个负状态，本轮六点定位正是针对这些实际损失。[old]


## 七、HeptaRuntime 原生 WSP 子系统

### 7.1 已实际具备的组件

已有研究入口包含保存参数的 HIA 读出、整数稳定筛查、F32 patch、原始权重恢复、精确 KKT 验证、有限 DAG 价值门，以及真实 stdio MCP 的编辑／验证／拒绝／回滚链。成功和失败请求的同 key 重放、部分 head 预算用尽后恢复完整父模型，均有前序实际记录；它们绑定特定保存 H/Q 合同，不代表完整 Actor 或生产 incumbent 已接入。[old]

本轮新增 real319 V3：

| 项目 | 实际结果 |
| --- | --- |
| 原生目标 | hia_fixed_q147_rows_v1，复用已验证 ELF |
| 状态／读出行 | 319／957 |
| RN64 乘法／加法 | 45,936／46,893 |
| 完整实际与参考 frame | 各 974,912 B，逐字相同 |
| threshold／suffix | 216／192 |
| 旧 inverse／projection 来源接合 | 18,117／9,093，原字匹配 |
| 新 ELF 加载／目标调用 | 1／1 |
| 新 Actor、DP、训练、旧核重跑 | 0 |

完整 frame SHA256 为 0638adbd63565cdd24050da373c95abb762db3c3c1106624e6bd948c3ceaccd6。输入、guards、只读区、mapping 生命周期及原浮点环境检查通过。[H319]

前两次在原生调用前失败：V1 错把活跃 95 族要求为覆盖全部三行；V2 把全部 threshold 误计为 suffix 的 192，真实为 216。失败和成本保留。V1＋V2＋V3 的 child 与 parent CPU 合计 **5.527524750 秒**；内部计时不重复相加。

该输入的 Q1..3 来自原 563a 顺序读出，只有 Q0/4/5 来自 E6 保存分数；其中 785 个 continuation 词与 E6 不同。故不能把这项组件资格称作整个 E6 模型原生复现。完整原件 14,191,197 B 已保全，代码与结果推送到 runtime 提交 e96704e0de51df0eaaba0cda6de7935071136dc8。[H319]

### 7.2 剩余原生部件

当前最小剩余部件是将阈值与 prefix 转成有符号中点分子 N，以及将局部 rank 区间做全局交集。逆加法与投影本身已实际运行，但 N 生成和聚合仍有宿主计算；源码准备不等于实际原生通过。

单坐标区间聚合与高维共同 Q147 求解也不是一件事。某坐标在其余参数固定时的完整可行区间，可以支持有限编辑原语；不能把许多这样的区间直接拼成独立盒，宣称共同修改仍成立。

### 7.3 Agent 闭环

```mermaid
flowchart TD
  A["固定模型与执行来源"] --> B["定位根可达的行为缺陷"]
  B --> C{"共同权重条件可行？"}
  C -->|否| B
  C -->|是| D["生成隔离参数候选"]
  D --> E{"存储与行为验证通过？"}
  E -->|否| F["保留或恢复父版本"]
  E -->|是| G{"完整 NDU 门通过？"}
  G -->|否| F
  G -->|是| H["发布新模型版本"]
```

图示为目标闭环；当前各组件的实际覆盖范围见上表及剩余 blocker，不能从流程图推定全部已实现。

系统保留六个明确步骤：绑定 checkpoint/源码/张量/后端；从根分布和首次分歧定位优势；把目标和保留条件编译成共同权重约束；生成隔离候选；验证存储、行为、根值、风险和费用；通过后生成新版本，失败保持或恢复父版本。

REA 模型检查与权重 patch/restore 工具提供部分工件能力，但张量目录读取不等于理解内部电路。研究 MCP 消费链与生产模型指针切换分属不同事务，HIA 程序 generation 的 adopt/rollback 也不能代替模型 incumbent 切换。


## 八、NDU：能力改善、风险和费用

设部署初态分布为 μ、候选策略为 π，固定评价 law 下可写

\[
J(\pi)=\mathbb E_\mu[V_\pi]
-\lambda_{\rm risk}\mathcal R_\mu(\pi)
-\lambda_{\rm latency}C_{\rm inference}(\pi)
-\lambda_{\rm storage}C_{\rm storage}(\pi)
-\frac{C_{\rm synthesis}+C_{\rm verification}}{m}.
\]

系数、风险定义和复用次数 m 必须来自实际任务合同；这只是明确成本如何进入目标，不是已经选择系数或完成全局优化。LLM 生成费用、失败候选和验证成本不能填零，也不能与嵌套子计时重复计费。

固定 law 下，令编辑集 B 的首次命中概率为 p。两策略在首次进入 B 前可耦合；范围 R 的有界路径指标期望差不超过 Rp，首达/重置事件概率差不超过 p。原 p=0 时，局部价值修复不能改变原根分布。新残差每次调用都运行时，其执行成本不能乘以零而消失。[old]

对重复 reset 系统，非负事件间折现核 K 需满足谱半径小于 1，才有

\[
V_{\pi'}-V_\pi=(I-K_{\pi'})^{-1}A_\pi^{\pi'}.
\]

有限 DAG 自动幂零；循环系统必须另证收敛。Belief 改变 learned law 时，原固定 law 价值证据不能照搬；模型自报概率提升也不能替代独立 law 的真实效果。

本轮六点定理提高了有限、已曝光环境中的根价值可行性；仍需共同参数、旧门、费用和未见环境，才可能构成净 NDU 提升。当前没有全参数、全架构、全环境的全局最优性结论。

## 九、资源与剩余 blocker

已优先通过 HeptaRuntime 正常接口检查 Colab/Kaggle：Colab authenticated=true、resource_eligible=true，有一个既存 runtime，但 ready=false，原因 EXISTING_RUNTIME_REQUIRES_EXPLICIT_BINDING；Kaggle 返回 HTTP_ERROR、ready=false，不能据此断言凭据失效。本轮没有云资源分配或云端科学提交；小规模有界 CPU 工作使用当前执行环境。[CLOUD]

| 原目标 | 当前状态 | 关闭所需的实质结果 |
| --- | --- | --- |
| Pocket4 权重与训练谱系 | 原件及当前只读状态已核 | 新 forward 窗口、成熟观察、同候选端到端收益 |
| 最新方法复现 | SCAN 九臂完成；新论文代码数据固定 | 新论文实际重建及匹配训练 |
| 六世界根修复 | 闭包和抽象严格改善已证明；常量门通过 | 共同权重、存储及实际执行通过 |
| 全状态价值保护 | 三处一步包络冲突实际确认，当前根不可达 | 新全域构造或明确可行域，保留原失败 |
| 状态／首达／Reset 编辑 | 语义与部分表示上界建立 | 动态候选及闭环质量，不能用 head 资格替代 |
| HIA 原生规划 | 行、逆像、投影及有限消费者实测 | N 生成、全局聚合、完整候选来源链 |
| NDU 全局目标 | 根暴露、风险、费用条件已推导 | 实际部署合同、成本、未见环境及净目标改善 |
| 生产自主采用与回滚 | 研究事务有实际成功和失败恢复 | 独立生产采用合同及实际验收 |

这些条目只在有真实结果时关闭。没有创建每小时续研任务，也没有用空转或单一长实验代替推导。后续按固定输入、唯一候选、完整结果和失败保留推进，不把执行时长或源码审阅当作成功。

## 十、来源与复核入口

本版新增结果分别推送 GitHub，完整原始归档保存在 Library。以下链接对应具体结果，历史逐轮细节仍可从固定版本全文及专项目录追溯。

[old]: https://github.com/TrillionniumFoundation/hepta-private-ci/blob/25fbc74bac9cf031516336359bb7e9736cfc5378/qualification/wsp_current_checkpoint_study_20261218_6016/Hepta_Weight_Space_Programming_Research_20261218_ZH.md
[D161]: https://github.com/TrillionniumFoundation/hepta-private-ci/blob/25fbc74bac9cf031516336359bb7e9736cfc5378/qualification/wsp_bp4_exact_recovery_original_audit_20261218_6016/README_ZH.md
[D128]: https://github.com/TrillionniumFoundation/hepta-private-ci/tree/802e5881e451611028f5075e64ad4876c2ab9a87/qualification/wsp_bp4_five_endpoint_fresh128_20261218_6016/results
[KKT]: https://github.com/TrillionniumFoundation/hepta-private-ci/blob/25fbc74bac9cf031516336359bb7e9736cfc5378/qualification/wsp_exact_active_set_q147_20261218_6016/README_ZH.md
[R177]: https://github.com/TrillionniumFoundation/hepta-private-ci/blob/25fbc74bac9cf031516336359bb7e9736cfc5378/qualification/wsp_research_continuation_20261220_v62_6016/rootreach177_actual/REPORT_ROOTREACH177_ACTUAL_ZH.md
[SIX]: https://github.com/TrillionniumFoundation/hepta-private-ci/blob/25fbc74bac9cf031516336359bb7e9736cfc5378/qualification/wsp_research_continuation_20261220_v62_6016/six_root_repairs/SIX_STATE_ROOT_CLOSURE_POLICY_THEOREM_V62_ZH.md
[MATH]: https://github.com/TrillionniumFoundation/hepta-private-ci/blob/45792a755664842b17816e0f74b45e7cf871f530/qualification/wsp_research_continuation_20261220_v62_6016/independent_math_addendum/Hepta_Six_State_And_Three_Conflict_Actual_Sign_Addendum_ZH.md
[WCA]: https://github.com/TrillionniumFoundation/hepta-private-ci/blob/45792a755664842b17816e0f74b45e7cf871f530/qualification/wsp_research_continuation_20261220_v62_6016/weightcode_pinned_review/Hepta_WeightCode_Paper_And_Pinned_Code_Independent_Review_ZH.md
[WC]: https://arxiv.org/html/2611.25476v2
[POST]: https://arxiv.org/html/2612.26234v1
[HAR]: https://arxiv.org/abs/2612.29121v1
[TOOLS]: https://arxiv.org/abs/2612.27474v1
[ASPIRE]: https://arxiv.org/abs/2612.29914v1
[P4]: https://chatgpt.com/library?file_id=libfile_fde3_f-7882ac157aec8191bc0f1ce5e6b41344_8da960a3c0b48191a74898256d846263&account_id=personal
[P4G]: https://github.com/TrillionniumFoundation/hepta-private-ci/blob/11ce5c38852a9186db80ffa31c2b8f8c23655600/research/wsp_pocket4_effective_geometry_20261221_0b80/README_ZH.md
[C3]: https://github.com/TrillionniumFoundation/hepta-private-ci/blob/25fbc74bac9cf031516336359bb7e9736cfc5378/qualification/wsp_research_continuation_20261220_v62_6016/three_conflict_all_legal_actual/REPORT_ZH.md
[H319]: https://github.com/TrillionniumFoundation/hepta-runtime/blob/e96704e0de51df0eaaba0cda6de7935071136dc8/experiments/weight/hia_fixed_rows_real319_byte_composition_source_20261221_v1/actual_v3/ACTUAL_REPORT_ZH.md
[CLOUD]: https://chatgpt.com/library?file_id=libfile_fde3_f-e5f8de0be88c81918c6eba096020c874_8da960a3c0b48191a74898256d846263&account_id=personal
[CONST]: https://chatgpt.com/library?file_id=libfile_fde3_f-09f18173314c81919d93c9bb8434c305_8da960a3c0b48191a74898256d846263&account_id=personal
