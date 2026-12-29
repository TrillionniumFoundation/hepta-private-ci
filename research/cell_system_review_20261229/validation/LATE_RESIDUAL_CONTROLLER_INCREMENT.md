# Late one-sided bounds / residual controller：固定增量独立审计

日期：2026-12-29。唯一来源截止为 **10d5dcf4e7b077aa16a666fb6c2e5fed6e8b13e0**；比较基线 c2ac 的完整身份为 **c2ac0ba882a14cf3fff6d838cba6daa81ebee54b**。只审 experiments/multimodal_output_portfolio 下 one_sided_moment_bounds_20261229 与 residual_controller_20261229；两目录相对基线共新增 50 文件、12039 文本行及 15 个 NPZ。未追踪截止之后的 main。

本轮精读理论、实现、训练/评价/资格代码、协议、冻结、回执与原始结果；对全部 48 项 manifest 条目重新核验散列，对全部 15 个 NPZ 使用 allow_pickle=False 在内存中读取并核对保存数组。仅执行读取、散列和已保存数据的算术汇总，没有导入或运行研究模块、重训 actor、执行优化器/DP/HCSN 或新增实验。唯一新增文件为本报告；原件、此前审计、V2 候选和 root 四文档未修改。

## 1. 结论与需要保留的状态

**一侧矩误差界、固定服务模型的严格凹策略目标、一阶策略残差界，以及条件性的有限时域 Bellman/greedy 残差传播，未发现实质数学错误。四个新 actor 确实完成训练；四个原始 actor 均未通过预声明持出采用门。** 后续 SLSQP 的成功不能改写为网络本身通过。[one-theory] [controller-theory] [training] [assessment]

| 事项 | 审计判断 |
|---|---|
| 一侧矩资格 | 380 条预设记录，300 个不同的原始配置/估计组合，100 条无效联合矩裁剪；全部通过。不是 380 个独立随机训练样本。 |
| 训练事实 | 4 seeds × 98 参数 × 1000 次 Adam 更新；每步完整重复使用 24 个训练配置。不是 critic、HCSN 流、decoder 或大模型训练。 |
| 原始质量门 | 每种子 36 个持出配置最大 observed root-budgeted Γ≤.005；四种子全部失败。 |
| 后处理 | 113/144 个持出项及 4/4 个已知回归项触发 SLSQP；117 个触发项实际全部达到 1e−5。31 个未触发项保持原策略，不能声称全部处理后项都≤1e−5。 |
| 一侧范围跨包使用 | 新控制器 6/36 个持出配置的最大晚期成本超过 .3，不能直接继承固定 M=2 或 M=92/45 的旧 profile 数值。本控制器源码未调用该矩界，现有控制器结果不因此失效。 |
| **P3，汇总字段范围缺陷** | assess.py L81 对 refinement_target_failures 使用 statuses[:-1]，L113 的 all_triggered_refinement_targets_passed 因而不包括已知回归点。此次四个已知点逐项均通过，未导致本次结果失真；若以后该点失败，同名全称字段可能仍为 true。应将字段明确限于 heldout，或聚合全部状态。本轮不改源。 |

没有发现已有失败被删除、最佳种子替换四种子记录或 oracle 后更新权重的证据。训练完成、科学子进程 exit0、execution_complete=true 与采用门通过是不同状态；manifest 已保留 raw_primary_quality_passed=false。[assess-code] L77–87、111–119；[controller-manifest]

## 2. 固定证据身份与复核深度

一侧包 manifest 的 11 项、freeze 的 5 项全部匹配；控制器 manifest 的 37 项、freeze 的 7 项全部匹配，未发现字节数或 SHA 不一致。ROG receipt 的 10 项 source_identities、两阶段 stdout/stderr、训练协议/冻结、最终权重、oracle 前 seal、评分结果与相关摘要之间的绑定均一致。基础 finite_control.py 的固定 SHA 仍为 640a638a72815344d269f831420de1b4478f845ce7db7c0d6d4269e7b4c25261，基础 freeze 的绑定也一致。[one-manifest] [controller-manifest] [controller-freeze] [run-receipt]

以下均为本轮从固定 Git 对象重新计算的 SHA-256；完整文件清单仍以两份已核验 manifest 为索引。

| 文件 / 相对所属包路径 | SHA-256 |
|---|---|
| one-sided / THEORY_ZH.md | 1c76d0518806b1bdbb81de11016a9dc497b2ab3e3888868218719cc71e879fb9 |
| one-sided / bounds.py | 13aa245cddaa823d38990ce54f927f7ed0151688410c8b03d46f4ca100a121ec |
| one-sided / qualify.py | b876bc806f92a4af2de50891d8d3b6ddcb5ee9f3ad30737816a65e20a413a928 |
| one-sided / SOURCE_FREEZE.json | 46767f7c7012be81c31c22aa41fcda008863222d9d9ac221cd0f5fcfbde97641 |
| one-sided / results_local_v1/QUALIFICATION.json | 9a11238e8280148cf25951b3c9afa7bc8e3bf259b6f5c14c5814853962009725 |
| one-sided / results_local_v1/RUN_RECEIPT.json | ea89f59a98b856caaab42800809f07f8a7d75fdcd62e25e152148562cefc506b |
| one-sided / ARTIFACT_MANIFEST.json | 906c71f5b35b7bfaa579c51edd4d8d5448758964ebe37c09f299cd232eee5b49 |
| controller / THEORY_ZH.md | 5b24038e9a01b4bf505dd5fc040f545ed3c56f1d6f3feeca4c1a847136b3c578 |
| controller / policy_residual.py | 7d9d13a68ce5cc53572066d752fd32c399b3987ad4450f4219ee3e44629ba140 |
| controller / train.py | cad26254f8d631547d0990f828c477cb4ff7feb26be1abaef7866ec21764283a |
| controller / assess.py | 5311d4842a26fb6d7078365d3f7b11393a7bb2e595dfbd23a1ae40482449698b |
| controller / qualify.py | 6e85e09da4fc8cbd7b9f41aa0975ed2558b3a7148c26899432acf99e145ff6f4 |
| controller / PRE_RUN_PROTOCOL.json | 3b500b7edc774485cf5cd5aeba456d1ea94327577c9099332c7ffa0fe18cdd9c |
| controller / SOURCE_FREEZE.json | ce32827499f1746f76454a47d4d744e8b2be0c9e4e91c7b2c266d8cd8be90575 |
| controller / ARTIFACT_MANIFEST.json | 444963b26c18ad5c2aaf173004ed0d39a02c061b8479cd1cfc08f5670a9aa324 |
| controller / results_qualification_v1/QUALIFICATION.json | ab8997e6797f2315e1208bff6ae9cf5e21544779615132ef11626ca771dcd0b4 |
| controller / results_rog_v1/RUN_RECEIPT.json | 9a73170a1a6b71a9ca5ba098e66b3bd7fab415714d041f18310c024e2964549f |
| controller / results_rog_v1/results/train/TRAINING.json | 60811c682fea3bddac0235d3e0c99aeb9dd16decbb536294ec7223be3e38e39e |
| controller / results_rog_v1/results/assess/ACTOR_BEFORE_ORACLE.json | 4f6202780f91d6726b5ab5c373457bf4705a38e54cee462d8bd422ba23ef7457 |
| controller / results_rog_v1/results/assess/ACTOR_EVALUATION.npz | 2398c61d348aac657a02e1d0488d2ba0e7b00c5f7bd3126180efa8fb410a8dbd |
| controller / results_rog_v1/results/assess/ASSESSMENT.json | fbfb85eb1379689298c6db629995ef82e164575b8a3e0f8d74d6c266f925752b |
| controller / results_rog_v1/results/assess/SCORED_POLICIES.npz | f920e3f454a7c972b2641b2bf00221b2cc7c7811ef5ec187d6724784602cea35 |

本轮读到的是完整松散产物，包括 15 个可安全解析的 NPZ，不存在本任务内的 NPZ 内容盲区。原结果归档的 242652 bytes、SHA 6d5194ec43892be16bf1b32cbd54bb4b294933d52bde3fbc190c1b2a0be81326 来自保存的 transport/artifact review 元数据；原完整归档文件不在这两目录，本轮没有重新计算那个归档级 SHA，也未重新向 ROG 查询执行状态。记录的 freeze/seal 和顺序可支持此次源码/产物一致性，不等同于不可回写的独立事前登记证明。[artifact-review] [independent-review]

## 3. 一侧矩界：成立条件和实际检查

### 3.1 范围证明成立

B∈[.25,2] 给 α=51B/160≤.6375<log2。预算单纯形上 g(s)^2 严格凸且端点为 0、1，所以 g(s_i)^2≤s_i，进而 Σg(s_i)^2≤1。由 G_j=2g(s_j)−1−Σg(s_i)^2，得到 −2≤G_j≤0；将全部服务放入一个非目标坐标可达到 −2。这是解析证明，不依赖网格观测替代全域论证。[one-theory] L5–19。

一般晚期成本上限 d_max 下，H'≥a、C=1/a 给负右端的 H^{-1}(b)≥Cb，因此共同后继范围可取 M_g=max(2,C(2+d_max))。固定 Δ=.5、ρ=.4、λ=.15、d_max=.3 时 M_g=92/45。文中的 log2、e^4 有理界确实推出 logcosh2<4/3，故 H(−2)<−2.3，可以进一步取 M=2；这个更紧数值不适用于任意成本或折扣。[one-theory] L21–39。

**与新控制器的交叉条件：** 训练配置最大 service_cost×B=.3，但持出 B=1.25/1.875、service_cost=.28 的六个配置分别允许晚期成本上限 .35/.525。旧 M=2、92/45 的固定数值不能直接覆盖全部完整策略域。对整个新持出集合使用相同通用推导，可取 max(2,(2+.525)/1.125)=101/45；这是条件性范围计算，不是新实验或新的优化证书。policy_residual.py 并未导入一侧矩误差界，所以这里是跨包使用边界，不是现有残差实现的错误。[controller-protocol] L7–8；[policy-code] L6–8、49–53。

### 3.2 矩形上的一侧误差系数正确

对 Y∈[−M,0]，先分别将估计投影到 [−M,0]×[0,M²]，再用 v=(q−m²)_+。在 q>m² 区域，

\[
W_m=1+\frac{\beta m}{\sqrt{1+(q-m^2)/\Delta}},\qquad
W_q=-\frac{\beta}{2\sqrt{1+(q-m^2)/\Delta}}.
\]

在另一侧 W=m，交界连续，因此沿矩形内坐标路径积分 a.e. 导数可得 L_m=max(1,βM−1)，以及

\[
|\widetilde U-U|
\le C\left[L_m\varepsilon_m+\frac{\beta}{2}\varepsilon_q+
\Delta\varepsilon_r+\varepsilon_H\right].
\]

分析不要求估计点自身对应有效联合矩；βM≤2 才可统一用 L_m=1。这是估计器斜率条件，不能代替 Bellman 单调 admission。[one-theory] L41–77；[bounds-code] L7–25。

有限固定 contexts、每个 context 内独立有界样本给出 ε_m=M sqrt(log(4L/η)/(2n))、ε_q=M² sqrt(log(4L/η)/(2n))；context 间无需独立。训练后冻结策略并使用独立新验证样本，可条件于训练数据应用；训练残差、反复查看同一验证集或连续状态总体不能直接继承此结论。新控制器的训练是重复全网格、直接算期望价值，并没有产生这里假设的独立验证抽样。[one-theory] L79–96。

### 3.3 真实资格没有虚增训练量

原始 JSON 的 380 条 passed、300 个不同输入组合和 100 条裁剪均重新计数一致；全部逐条值差/预算判据成立，最大独立 Brent 差为 6.661338147750939e−16，最小预算剩余为 8.61193651373153e−7。五个 B 各含 495 个可行向量，保存的终值最小值均为 −2。[one-qualification] [one-qualifier]

βM=4 的预定负对照被保留：实际绝对值变化 5.311870472146651e−6，错误单位系数界 1.7777777777777775e−6，正确 L_m 界 5.333333333333333e−6。失败的是错误系数主张，不能将这个反例写成额外控制参数通过。

n=10000、L=36 的比较只计算解析上界：旧 0.35478907546486643，通用一侧 0.04738930821320348，固定 M=2 为 0.046122579810432635；最后是旧界的 13%。没有执行 36×10000 次验证抽样，也没有测量 7.69 倍训练或样本效率提升。此包仍使用被冻结的 V1 moment_risk.from_moments，不表示它已采用本 root 的另一路 V2 数值修复。[bounds-code] L4、14；[one-qualifier] L71–84。

## 4. 控制器数学与 Bellman 残差

完整策略为 q=(x,y1,…,y4)，20 个坐标非负且各分支满足 Σx+Σy_j≤1；早期不能观察未来 J，晚期 y_j 是预先声明的历史反馈映射。完整风险基、均匀目标、同质固定流与严格单调门均是必要模型条件。[controller-theory] L7–26。

g² 与 (g−1)² 在给定 α 范围严格凸，终端负平方效用严格凹；递增凹 H^{-1} 与逐坐标严格递增的单步风险映射复合后，F(q) 对完整 P 严格凹。若 early 变化，截止项严格提高；若 early 不变而某 late 变化，对应继续项严格提高，正概率与严格单调性保留严格号。由此连续最优策略唯一，但网络参数 θ↦F(qθ) 并不因此凹。[controller-theory] L28–42。

置换平均和删除非目标晚期服务支持二维对称 actor 的最优策略覆盖结论；闲置必须允许，不能强加用完预算。有限 sigmoid logits 只能逼近部分边界。证书仍在完整 20 维 P 上计算，未只验证 actor 两个输出方向。[controller-theory] L44–50。

支撑公式 σ_P(γ)=max(Σ_j max(0,max_iγ_yji),max_iγ_xi) 正确：固定 early 总份额后目标关于它线性，两个端点即给最大值。凹性得到 F*−F(q)≤Γ(q)。P 的 L1 直径≤8，所以真梯度有统一 ε_g 误差时可加 8ε_g。代码中的五个根、完整 Z、隐式梯度和根残差贡献与理论对应；只有最后的支撑扫描是 20 个梯度数，不能把整个策略评价成本说成仅扫描 20 个数。[policy-code] L11–26、55–106。

有限时域的两条递推 E_t≤r_t+L_t E_{t+1}、D_t≤r_t+g_t+L_t D_{t+1} 及其相加得到

\[
0\le V_0^*-V_0^\pi
\le\sum_{t=0}^{N-1}\left(\prod_{s<t}L_s\right)(2r_t+g_t)
+2\left(\prod_{s<N}L_s\right)\epsilon_N.
\]

若每个 action value 的统一误差≤η_t，r 增 η、g 增 2η，总项相应加 4η，系数正确。全部是对可达状态/动作真正有效的 sup 界；有限样本、有限差分误差或训练平均损失不能代替它。该 actor 实验使用完整策略 Γ，没有训练一般 Bellman critic。[controller-theory] L117–135。

根误差 e1=Cr1、e0=Cr0+C²r1，及以 f_z 的 β-Lipschitz 性、H' 的 Δλ-Lipschitz 性推导的梯度误差贡献成立；发布值使用 observed F64 residual，并没有覆盖流误差、投影求解和全部舍入。没有发现把这些观测当完整区间证书的必要结论。[controller-theory] L72–115。

## 5. 新控制器实际训练了什么

| 项目 | 代码和原件一致的事实 |
|---|---|
| 网络 | 输入 B、deadline_probability、service_cost；3→16 tanh→2 sigmoid，48+16+32+2=98 参数 |
| 策略 | s,t 为 sigmoid 输出；early 每维 s/4，late 只给对应 target (1−s)t，允许闲置 |
| 种子 | 291201、291202、291203、291204，全部保留 |
| 训练配置 | B={.5,1.5} × deadline={.25,.45,.65,.75} × cost={0,.1,.2}，共24 |
| 损失 | 负的 24 配置平均直接 NDU，使用解析隐式策略梯度反传；不是 DP 最优动作标签蒸馏 |
| 优化 | full-batch Adam；1000 次更新/seed，lr=.01，betas=.9/.999，eps=1e−8，global clip=5 |
| 选择 | 最终 step1000，未做 validation checkpoint/best-seed 选择 |
| 未训练对象 | 固定 HCSN 服务曲线、流参数、目标概率、风险 driver、natural decoder、critic、U/Z 参数模型均未训练 |

来源：[controller-protocol] L7–18；[train-code] L16–46、65–110。

四份曲线均为 float64 的 (1001,7)，step 精确等于 0…1000，全部有限；四份 final 权重都有 w1(3,16)、b1(16)、w2(16,2)、b2(2)，98 个标量全部与各自 initial 不同，final SHA 与 TRAINING/seal 一致。曲线首尾与报告逐项一致。实际是每 seed 24000 次“配置参与更新”，总计96000次重复暴露，不是96000条新独立训练数据；1001 行含初始和最终评价，不是1001次更新。12 个网络方向差分检查也不是训练步。[training] [train-code] L49–62、86–109。

| seed | 初始训练 loss | 最终训练 loss | 最终训练最大 Γ | 持出最大 observed Γ | 持出超 .005 / 36 |
|---:|---:|---:|---:|---:|---:|
| 291201 | .4876058843266618 | .4550139434400127 | .02378062123186262 | 1.065568239731259 | 31 |
| 291202 | .4873422477515774 | .45502156269648547 | .02227567254624024 | 1.0456971765219853 | 28 |
| 291203 | .4871930261005935 | .4550136199951847 | .0210230331241203 | 1.0155995349879205 | 28 |
| 291204 | .48774033906720743 | .45504677367895185 | .023244087718762012 | 1.0301238816906064 | 26 |

最大保存梯度范数均小于 .026，因此阈值5的 clipping 在这些保存训练步中未触发。第四条曲线有两步 loss 上升，原始曲线未删；整体首尾改善不能改写为每步单调。SOURCE_FREEZE 的 training_executed=false 是执行前快照，实际训练事实来自后来保存的曲线、权重和回执。[training] [controller-freeze]

旧 finite bridge 的“0 train”描述继续对应其固定流/枚举资格，旧 moment 与本次一侧矩包也没有训练；但它已不能概括含新 residual_controller 的固定 10d5 整体。新增的是一个有限同质参考问题的98参数分配 actor，不是七类 cell、基础模型或自然全模态系统完成训练。

## 6. 训练与 oracle 评价分离、实际失败与后处理

训练仅调用 train_cartesian 的 PolicyBatch；源码中没有 Bellman solve 调用。持出为4×3×3=36配置，与24训练配置无完全相同三元组；另加已知 (B=1,deadline=.35,cost=.15)，它明确是 previously_observed，不能计为新持出。协议预先公开持出配置位置，不能将这些固定点视为未见总体的随机保证。[train-code] L68–79；[controller-protocol] L7–14。

assess.py 先核验 final weight SHA，生成 initial/raw/refined 策略，保存 ACTOR_EVALUATION.npz 和 ACTOR_BEFORE_ORACLE.json；之后 L89 才导入并在 L98 调用 solve，且没有后续参数更新。实际 seal 与权重、NPZ 哈希一致，SCORED_POLICIES 内所有 pre-oracle 数组与原数组逐元素相同。支持此次“oracle 不参与训练、动作与后处理先封存”的结论，但文件 seal 本身不提供独立不可回写保证。[assess-code] L63–120；[seal] [actor-arrays] [scored-arrays]

持出 raw gate：四种子全部失败，113/144项超过 .005。对应触发113个持出及4个已知点，117个 SLSQP 的 optimizer_success/target_passed 全部为 true，无40次迭代上限命中；全部触发最大观测gap为7.775029518918358e−7。合计保存580次 function_calls、559次 iterations；这些是优化器计数，未包含外围 before/after 和批量再评价。31个未触发持出策略原样保留，其最大gap=.004977999953535877，不能冒称已达到1e−5。[assessment] [assess-code] L17–32。

P3 字段问题位置：L81 的 statuses[:-1] 将已知点排除，L113 用该计数定义 all_triggered_refinement_targets_passed。此次另外读取全部148个状态，确认四个已知点全部通过，所以现有 true 结论实际成立；代码自身汇总范围仍应明确，不能将这个字段泛化为自动检查所有状态。

后处理连续价值相对 raw 没有保存到负改进；约束均成立。量化用最大余数、显式 idle 和 carry，没有整数动作搜索；量化后仍不是精确网格最优策略。74次DP=37配置×K12/K24，保存的592个整数评分包含576个持出项和16个已知项。重新用 oracle_value−integer_value 逐元素构造 regret，与保存数组完全一致；最小值−1.11e−16属于原容差内F64误差，不声称数学 regret 为负。[scored-arrays] [assess-code] L91–119。

| K | raw 平均 regret | 处理后平均 regret | raw 最大 regret | 处理后最大 regret |
|---:|---:|---:|---:|---:|
| 12 | .019299199606328962 | .0005512787422902987 | .3037291092574101 | .0040254964899558154 |
| 24 | .017730346789631698 | .00021171429469774402 | .257972180080283 | .0021293983959458362 |

这些统计均只含36持出×4seed；处理后包含31个未触发策略。连续策略超过某个整数oracle只说明其超过该网格值，不给负连续 regret 或一般最优性结论。

已有强基线也没有被忽略：持出平均连续值 initial=−.4933373403506695、raw=−.4849901332773379、处理后=−.4675130006333976、wait=−.499032608260682。以严格短差>1e−12计，raw有29/144项不如wait，最大短差 .27892790179238197；处理后仍有2项不如wait，最大短差 .0007751037842650965。平均提高不保证每配置支配wait。这是保存数组的重新汇总，不是新运行。[actor-arrays]

## 7. 独立资格与完整成本边界

独立资格的 NPZ 重新读出：48个scalar Brent值最大差6.439293542825908e−15；960个20维坐标差分最大差1.4853199226116942e−10；144个线性规划支撑差0；192个量化策略的整数carry约束全部成立。48个粗根误差逐项落入保存的根预算加原容差，最大值误差1.1163818088189004e−5、最大梯度误差7.940118817439945e−7，确有非零扰动，非“零误差检验零预算”。[controller-qualification] [controller-qualifier]

资格参考分别使用独立标量Brent、完整方差恒等式、有限差分和SciPy LP，没有调用 production roots/projection 来构造同一参考值；但它们仍共享同一已定义服务模型与数学目标。持出DP评分相对训练独立，固定整数策略重评价差2.220446049250313e−16；DP与production评价共享部分有限桥接基础，不能称整个数学问题、输入和软件栈完全独立。有限资格也不替代全域证明或全部F64误差证书。

一侧包保存执行是本地CPU，Python3.12.16/NumPy2.3.5/SciPy1.17.0；科学函数 .075730718秒，子进程1.089480467秒，receipt记录1 CPU affinity、单线程、512MiB硬限、30秒timeout、峰值60768KiB，exit0。[one-receipt]

控制器实际记录是ROG隔离CPU，Python3.14.4；训练/评分子进程均exit0，无timeout，receipt记录1 CPU affinity、单线程、2GiB地址空间硬限、两阶段共同240秒deadline、峰值94404KiB。不是Colab成功，本轮没有新执行这些工作。[run-receipt]

| 保存计时 | 秒 | 含义 |
|---|---:|---|
| 训练内部 | 1.2087200170026335 | 含backprop检查、四seed训练及相应过程开销 |
| actor与refinement内部 | .22333963200071594 | 37配置×4seed及基线/后处理相关评价，不是单次actor延迟 |
| 离线oracle评分内部 | 10.700715418999607 | 74次DP及量化、固定策略重评价和评分工作 |
| 两科学子进程合计 | 12.50372463199892 | receipt的共享预算范围，包含子进程启动等额外成本 |
| 预训练独立资格 | 3.1955197990027955 | 另一次资格，不在上述训练/评分合计中 |

“不枚举”适用于解析支撑扫描、actor输出及SLSQP后处理，不包括离线DP评价。部署若需Γ检查，仍需流输出、五个隐式根、七维Z及完整策略梯度；触发SLSQP还需额外重复模型评价。逻辑服务预算B不是实测FLOPs、时延或能耗；本包也未给自然媒体encoder/decoder或端到端请求成本。实际Torch HCSN接线在README中列为独立阶段，本审计不认证那个范围外阶段的执行状态。[controller-readme] L11、39–45；[controller-theory] L139–141。

## 8. 采用边界和本轮保留

当前可以更新进度为：“固定有限参考模型已真实训练四个小actor，保留原始采用门失败，并对触发项完成有界次数的模型优化与后续独立评分。”不能更新为“原始网络全通过”“一般critic已获Bellman证书”“全部七cell/自然多模态训练或RSI闭合”。

36个持出点和已知回归点已经公开成为开发观测；新方法不能继续把同一组点作为全新持出证据。现有四seed全部保留、无最佳seed替换，失败索引、训练曲线、初始/最终权重、raw/refined/未训练/wait基线和评分数组都可审阅。

此前 LATE_MOMENT_RISK_INCREMENT.md 仍为 d2d04bc711da5e8e8f21a15cad7ee1d70abe2efec56b270883852cdd7eff6042；STOCHASTIC_EXOGENEITY_FIX.md 仍为 0b80c92d473509bfd240c9182fe8760c1fd6bb854420c3573d34b1ab293e81dc；本 root 另一任务的 moment V2 manifest 仍为 7284c4b0c7f26597b2f2fb55135e703196ee38c8d9f172527c06c5ecdabefd4f。本轮仅新增此报告，所有训练/数值通过均明确属于固定上游已保存执行。

[one-theory]: https://github.com/TrillionniumFoundation/hepta-private-ci/blob/10d5dcf4e7b077aa16a666fb6c2e5fed6e8b13e0/experiments/multimodal_output_portfolio/one_sided_moment_bounds_20261229/THEORY_ZH.md
[bounds-code]: https://github.com/TrillionniumFoundation/hepta-private-ci/blob/10d5dcf4e7b077aa16a666fb6c2e5fed6e8b13e0/experiments/multimodal_output_portfolio/one_sided_moment_bounds_20261229/bounds.py
[one-qualifier]: https://github.com/TrillionniumFoundation/hepta-private-ci/blob/10d5dcf4e7b077aa16a666fb6c2e5fed6e8b13e0/experiments/multimodal_output_portfolio/one_sided_moment_bounds_20261229/qualify.py
[one-qualification]: https://github.com/TrillionniumFoundation/hepta-private-ci/blob/10d5dcf4e7b077aa16a666fb6c2e5fed6e8b13e0/experiments/multimodal_output_portfolio/one_sided_moment_bounds_20261229/results_local_v1/QUALIFICATION.json
[one-receipt]: https://github.com/TrillionniumFoundation/hepta-private-ci/blob/10d5dcf4e7b077aa16a666fb6c2e5fed6e8b13e0/experiments/multimodal_output_portfolio/one_sided_moment_bounds_20261229/results_local_v1/RUN_RECEIPT.json
[one-manifest]: https://github.com/TrillionniumFoundation/hepta-private-ci/blob/10d5dcf4e7b077aa16a666fb6c2e5fed6e8b13e0/experiments/multimodal_output_portfolio/one_sided_moment_bounds_20261229/ARTIFACT_MANIFEST.json
[controller-theory]: https://github.com/TrillionniumFoundation/hepta-private-ci/blob/10d5dcf4e7b077aa16a666fb6c2e5fed6e8b13e0/experiments/multimodal_output_portfolio/residual_controller_20261229/THEORY_ZH.md
[controller-protocol]: https://github.com/TrillionniumFoundation/hepta-private-ci/blob/10d5dcf4e7b077aa16a666fb6c2e5fed6e8b13e0/experiments/multimodal_output_portfolio/residual_controller_20261229/PRE_RUN_PROTOCOL.json
[policy-code]: https://github.com/TrillionniumFoundation/hepta-private-ci/blob/10d5dcf4e7b077aa16a666fb6c2e5fed6e8b13e0/experiments/multimodal_output_portfolio/residual_controller_20261229/policy_residual.py
[train-code]: https://github.com/TrillionniumFoundation/hepta-private-ci/blob/10d5dcf4e7b077aa16a666fb6c2e5fed6e8b13e0/experiments/multimodal_output_portfolio/residual_controller_20261229/train.py
[assess-code]: https://github.com/TrillionniumFoundation/hepta-private-ci/blob/10d5dcf4e7b077aa16a666fb6c2e5fed6e8b13e0/experiments/multimodal_output_portfolio/residual_controller_20261229/assess.py
[controller-qualifier]: https://github.com/TrillionniumFoundation/hepta-private-ci/blob/10d5dcf4e7b077aa16a666fb6c2e5fed6e8b13e0/experiments/multimodal_output_portfolio/residual_controller_20261229/qualify.py
[controller-qualification]: https://github.com/TrillionniumFoundation/hepta-private-ci/blob/10d5dcf4e7b077aa16a666fb6c2e5fed6e8b13e0/experiments/multimodal_output_portfolio/residual_controller_20261229/results_qualification_v1/QUALIFICATION.json
[controller-freeze]: https://github.com/TrillionniumFoundation/hepta-private-ci/blob/10d5dcf4e7b077aa16a666fb6c2e5fed6e8b13e0/experiments/multimodal_output_portfolio/residual_controller_20261229/SOURCE_FREEZE.json
[controller-manifest]: https://github.com/TrillionniumFoundation/hepta-private-ci/blob/10d5dcf4e7b077aa16a666fb6c2e5fed6e8b13e0/experiments/multimodal_output_portfolio/residual_controller_20261229/ARTIFACT_MANIFEST.json
[controller-readme]: https://github.com/TrillionniumFoundation/hepta-private-ci/blob/10d5dcf4e7b077aa16a666fb6c2e5fed6e8b13e0/experiments/multimodal_output_portfolio/residual_controller_20261229/README_ZH.md
[training]: https://github.com/TrillionniumFoundation/hepta-private-ci/blob/10d5dcf4e7b077aa16a666fb6c2e5fed6e8b13e0/experiments/multimodal_output_portfolio/residual_controller_20261229/results_rog_v1/results/train/TRAINING.json
[assessment]: https://github.com/TrillionniumFoundation/hepta-private-ci/blob/10d5dcf4e7b077aa16a666fb6c2e5fed6e8b13e0/experiments/multimodal_output_portfolio/residual_controller_20261229/results_rog_v1/results/assess/ASSESSMENT.json
[seal]: https://github.com/TrillionniumFoundation/hepta-private-ci/blob/10d5dcf4e7b077aa16a666fb6c2e5fed6e8b13e0/experiments/multimodal_output_portfolio/residual_controller_20261229/results_rog_v1/results/assess/ACTOR_BEFORE_ORACLE.json
[actor-arrays]: https://github.com/TrillionniumFoundation/hepta-private-ci/blob/10d5dcf4e7b077aa16a666fb6c2e5fed6e8b13e0/experiments/multimodal_output_portfolio/residual_controller_20261229/results_rog_v1/results/assess/ACTOR_EVALUATION.npz
[scored-arrays]: https://github.com/TrillionniumFoundation/hepta-private-ci/blob/10d5dcf4e7b077aa16a666fb6c2e5fed6e8b13e0/experiments/multimodal_output_portfolio/residual_controller_20261229/results_rog_v1/results/assess/SCORED_POLICIES.npz
[run-receipt]: https://github.com/TrillionniumFoundation/hepta-private-ci/blob/10d5dcf4e7b077aa16a666fb6c2e5fed6e8b13e0/experiments/multimodal_output_portfolio/residual_controller_20261229/results_rog_v1/RUN_RECEIPT.json
[artifact-review]: https://github.com/TrillionniumFoundation/hepta-private-ci/blob/10d5dcf4e7b077aa16a666fb6c2e5fed6e8b13e0/experiments/multimodal_output_portfolio/residual_controller_20261229/results_rog_v1/ARTIFACT_REVIEW.json
[independent-review]: https://github.com/TrillionniumFoundation/hepta-private-ci/blob/10d5dcf4e7b077aa16a666fb6c2e5fed6e8b13e0/experiments/multimodal_output_portfolio/residual_controller_20261229/results_rog_v1/INDEPENDENT_REVIEW.json

