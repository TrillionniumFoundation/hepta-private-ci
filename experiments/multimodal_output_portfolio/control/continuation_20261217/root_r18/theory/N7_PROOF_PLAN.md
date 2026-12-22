# N7：从同一个 θF 组合多个视频 bias 事件

状态：这是基于已完成 N6 warm／cold 原件的数学推导与有限实验方案。N7 尚未生成实际 checkpoint、运行模型、执行 H 或修改任何 Git ref。本文先于新载体交付；不把方案写成实验结果。

## 1. 已有实际证据与准确边界

N6 的共同起点为 θF = e151a213a5b01e1fff61efab01c8d55d5950d46142be8c8335728d5ee48ad8a1；原半径中心仍为 θ0 = 677ddee8fdf8751826202bf153a4b5ddf69e395777c13c0f4832d80aef360cb8。实际新 checkpoint ffd7a46bc0ab600f674663cf056d32d3af7f7f74f3362a58edd715829503ac39 仅改了 video 坐标 3518 的一个 bias（F32 word 818353），其余 16 个允许的行权重全部未改。原 LP 的 17 维 delta 前 16 项确实都是 0；这直接支持下一步采用 bias-only 子问题，而不是凭理论假定权重不重要。

实际 N6 warm 与 cold 均通过原 96 项约束。24 个内部视频完整 payload 不变，128 个终端视频 SSE 不增，其中 32 个终端严格改善；全部 584 个叶 Q32 非减，正概率叶存在严格改善。72 个 text/image/audio 质量坐标与 θF 完全相同，24 个 video 质量坐标（8 contexts × 3 laws）严格提高。实际收益为：

- mean 的精确差：119205 / 35184372088832，约 3.38800987265e-9。
- nested NDU 的差下界：13179537012241179 / 4835703278458516698824704，约 2.72546437474e-9；上界为 26359074024482387 / 9671406556917033397649408。
- 各 law 的 expected fee 完全相同。

cold 原作业 1a29b5176f4-d253-6f0a 已正常终态成功。完整 JSON 表明 checkpoint/layout/edit、8 个全树 ZIP、assessment/structure/endpoint、两个实际 guard 共 16 份科学输出逐字节一致；cold 独立重构原 delta，没有新 LP、VJP、event 选择或步长。它实际运行 912 次 head、976 次 decode。子 agent 已完整读取五份 cold JSON 并做 104 项精确一致性核对；未据此声称自己或 ROOT 已完整接收所有 binary。

warm 的 45.509207 CPU / 49.03873890917748 wall，cold 的 32.634602 CPU / 34.074510376900434 wall 均为 publication 前观测。原 H 终态未暴露精确最终资源值；最终成本保持 null，不能把这些数值换名为最终成本或用来宣称速度优势。

原 EVENT_SELECTION 的全量解析扫描记录为 12288 rows、8315 nonempty bias windows、12722 strict event windows。strict event windows 是“坐标 × 终端事件”数，同一坐标可以重复，不等于 12722 个独立可选坐标。还没有实际得到 N7 的独立坐标数、可组合数量或联合收益。

## 2. 单坐标条件以及联合浮点实现的必要限定

固定当前 runtime、原 checkpoint/layout、8 个 context、目标、完整公共树、所有 head argument 和 innovation。令 J 是互不相同的视频 bias 坐标集合；θ^(j) 只把 θF 的 bias j 改为实际落盘的 F32 数，θ^J 同时执行这些改动。全部 head weights、adapter、flow、policy、text/image/audio 参数保持 θF 的原字节。所有 delta 都相对于同一个 θF，不能先采用 N6 endpoint 再把其他 delta 累加。

数学上的线性层第 j 个输出只依赖该行权重和 bias。但是要把各单坐标的实际浮点结果组合起来，还需如下“实际行独立性”条件：对同一个 private state 和 innovation，联合 endpoint 的第 j 个实际 head 输出等于 θ^(j) 的该坐标；未选坐标等于 θF。这里说的是实际 F32 primitive 的结果，不仅是实数线性公式。

PyTorch 的线性层语义、deterministic flag 或“相同输入重复可复现”本身，均不是这个跨参数 endpoint 的逐 bit 行独立性证明。底层 whole-head GEMM/FMA/tanh kernel、layout、实现版本可能影响具体舍入方式。本文不声称已经证明该后端的这一性质。

因此有两个不同层次：

1. 条件组合定理：在实际行独立性成立时，单坐标的充分条件能够推出联合充分条件。
2. 本轮工程验收：不依赖未证明的后端定理。对唯一联合 endpoint 实际执行 152 次视频 head/codec，核全部完整早期 payload、全部终端 SSE 及未选坐标，再完整生成 8 棵原树、检查 state/law/96/Q32。联合 guard 失败时不能以“各坐标分析上安全”代替通过，更不能删除失败行后临时重试。

实际 codec 源 1e6ede5207f0a41ab642e5d551460e025e1b5f97 的 emit 将 represented F32 head 转为 Python float，再逐坐标执行 clamp(round(127.5*(v+1)),0,255)。AVI 是固定 4 帧、固定头与 RGB/BGR 排列；没有有损压缩或跨坐标量化。故一旦实际 head 的坐标组合条件成立，decoded RGB 就逐坐标组合。文件头和顺序仍须在实际 raw bytes 验证中确认。

## 3. 组合定理：SSE、反馈与固定 law

记 k_(a,j)、t_(a,j) 为调用 a 的旧解码整数和目标，k'_(a,j) 为单坐标 j endpoint 的解码整数。假设每个所选 j 满足：

- 对 24 个可达内部视频调用，单坐标 endpoint 的完整 raw payload 与 θF 相等。
- 对全部 128 个终端调用，(k'_(a,j)-t_(a,j))² ≤ (k_(a,j)-t_(a,j))²。
- 未选坐标、长度、帧布局、合法性与结构不变。
- 所有这些条件都以相同 θF 和相同调用状态为锚。

在实际行独立性下，联合视频 SSE 有精确恒等式：

SSE_a(θ^J) = SSE_a(θF) + Σ_(j∈J) [(k'_(a,j)-t_(a,j))² − (k_(a,j)-t_(a,j))²]。

不存在跨像素项，因为 SSE 是坐标平方误差之和。因此每个终端的联合 SSE 非增。所有内部视频的每个整数坐标与完整 raw bytes 都保持不变；其他内部模态由未改参数和同状态得到原 payload。

按当前两步树的时间顺序归纳：初始 encoder-memory/adapter 状态相同；初始 payload 相同；policy 收到相同状态、remaining 和 mask；第一个动作及 innovation 菜单相同；early raw payload 和其 decoder feedback 相同；advance 参数及输入相同，故后续状态、policy 输入、q、Hamilton 分配和 conditional laws 相同。当前公共 key 由 root state/mask 和 first-action 整个 raw payload 构成，不含 checkpoint SHA；所以公共 partition/别名关系也相同。终端视频改变之后没有下一个反馈决策。

归纳仍依赖实际执行保持相同输入的语义。最终必须逐项核对完整 state bytes、所有 policy node、真实 q/counts、公共分组、合法动作、depth、fee、completion。只报告“counts 一样”不足以替代完整 law/partition 固定。

各终端 video quality = 1−SSE/D，D = 12288·255² = 799027200。其他模态不变时，joint = Σ_m quality_m/8 + min_m quality_m/2 逐坐标非减；fee 固定，reward 和 ties-even Q32 也非减。因此三种固定 law 的各原质量行均非减。原 96 门仍使用原 evaluator、原阈值与完整输出复验，不删行、不平均约束、不以这个推论替代实测。

严格 SSE 改善不能不经检查直接写成实际 NDU 区间严格改善。要有正概率有效叶的实际 Q32 严格上升，并且实际评估仍在原 [0,1] 无裁剪域内；最后要求新 NDU lower > 旧 upper。

## 4. 固定 law 下的严格性与联合收益界

实际评估器 496220f29ebef58f818ae9a0331ce38c8f664295 的叶坐标是 φ = reward_q32_raw / 2^32。local 对固定归一化概率 p 计算 μ−Var/4，再反解 h(u)=9u/8+u³/64。对完整 [0,1] 终端立方体，

∂_i(μ−Var/4) = p_i[1−(x_i−μ)/2] ≥ p_i/2，

且 h'(u)=9/8+3u²/64 ≤ 75/64，故 ∂_i CE ≥ (32/75)p_i。当前树最多两层该聚合；直接 STOP 只有一层，仍满足同一较弱下界。固定 root-class prior 与固定公共 grouping 后，对 coordinatewise Δφ ≥ 0 沿线段积分得到

Δ NDU ≥ (32/75)² · Δ E_legacy[φ]。

这里 E_legacy 是与该次 nested NDU 使用同一完整 legacy law 的终端均值，不是另换一个分布。root prior、outer mass、inner normalization 相消后，每叶混合权重正是 count/(8·1024)。这是固定 law 的坐标单调界，不是 θ 空间的凹性、全局最优或 Merton/HJB 保证。

若一个指定 terminal 的某坐标平方误差至少下降 g，所有其他坐标不增，则 joint 至少提高 g/(8D)。令该叶全部选中坐标的保守 SSE 降幅和为 G，则 round-to-nearest 的一般界给出

ΔQ32 ≥ max(0, ceil(2^32·G/(8D) − 1))。

此式只用于解释保守充分条件；proposal chart 的预测 G 不能冒充实际 G。实际整数 SSE、Q32 和 NDU 区间仍有独立 gate。

联合 endpoint 在这些条件下至少不劣于任一只应用部分安全坐标的 endpoint，但不能把各单坐标的 Q32 增量或 NDU 增量直接相加。Q32、min-quality 和 nested certainty equivalent 都是非线性的；只有坐标 SSE 的上式可精确相加。

## 5. 原 θ0 半径的精确组合

令 d = θF−θ0，Δ_j 为新 F32 bias 减旧 F32 bias的精确有理数。互异 bias 坐标联合时：

||d+Δ||² = ||d||² + Σ_(j∈J)(2d_jΔ_j + Δ_j²)。

不同坐标之间没有 Δ_jΔ_k 项，但每个坐标有与旧 d_j 的交叉项。各单坐标单独通过原半径并不推出联合通过：即使 d=0，两条正交的半径 R 步分别可行，组合长度也是 sqrt(2)R。

N7 因而要对实际落盘的联合 F32 bytes 相对原 θ0 做完整精确范数检查，仍要求 ≤ 1/64。F32 数都是 2^-149 的整数倍，平方和可以按 2^-298 的整数单位计算；同时验证 box4、所有非选 bias 字节不变、protected/text/policy 原字节不变。

为了便于有限筛选，可额外要求 Σ Δ_j² ≤ (84/1024)²。已有 θF 原范数 ceil ≤43/1024，则三角不等式给出总范数 ≤127/1024 <1/8。这个联合 L2 充分条件比逐项相加 L1 更适合互异坐标，但不扩大原 θ0 的半径；最后仍做原完整精确检查。N6 的单行 L1 是其提案约束，不是可以取代原半径的全局定义。

## 6. N7 一次有限候选计划

建议冻结 K_max=1024、K_min=16；在实际 chart 和整数原件中没有至少 16 个满足条件的独立坐标则返回 complete_no_update。这不是对“有解/无解”的理论结论，只是该有限计划的结果。

| 阶段 | 固定操作 | 失败后行为 |
| --- | --- | --- |
| 原件准入 | 同 θF、θ0、原 layout、8 个当前 seed 原树、原 96 阈值、当前 runtime/source pins；N6 成功只作方法和收益参照 | 保留失败，不换 reference |
| 基线 | 与 N6 相同的 152 个实际 head/codec；全部旧 head hash/raw bytes 相等；1 次完整 F64 proposal GEMM、144 次 private tanh | 不使用近似或旧结论顶替当前 baseline |
| 有限解析扫描 | 12288 个 bias 行；每行交 24 early 固定 bin 与 128 terminal 非劣 bin；对有限 strict event 取带 guard 的中点，落盘为 F32 一次，检查表示后的 delta 仍在对应窗口 | 非有限、空窗、rounding 越界或零 delta 直接剔除，不调整步长 |
| 每行与集合选择 | 每行保留一个候选；按 count·guaranteed_SSE_drop / actual_delta² 的精确比值排序，再按降幅、绝对 delta、pixel、observation 固定破同；一次 greedy 按联合 L2 与原 θ0 范数加入，最多1024行 | 不把 greedy 称为 knapsack 或 NDU 最优；不回看已跳过项，不作模型试探 |
| 冻结唯一 endpoint | 所有 bias 相对 θF 同时落盘；checkpoint、完整 rows/menu、实际 delta、选择原因和联合精确半径先保存 | 不从 N6 checkpoint 接续，不做多个候选 |
| 联合 probe | 152 个真实视频 head/codec；24 个 early 完整 bytes、128 个完整 SSE、所有未选整数坐标相等；另核每个所选坐标在所有128终端的平方误差非增及其冻结 strict event 确实发生 | 任何失败即拒绝，不删除失败行重试 |
| 原全树 | 原 608 heads 生成 8 棵完整树，验原96、所有584 Q32、完整 state/law/partition/fee/membership、实际 NDU 区间 | 不放宽、不换目标、不把 probe 成功当完成 |
| 独立 cold | 仅 warm 接受后，绑定实际 checkpoint/menu/输出；重建同一联合 delta 并重生成比对；0 新扫描/LP/VJP/选择 | 没有 cold 不作该候选复现成功声明 |

N6 只保留了 proposal chart 的 shape/digest，而 manifest 没有完整 chart artifact；不能假装已经有可读的 chart 文件。因此 N7 明确重算一次原 chart，成本进入同一个真实 cgroup。目标是相同核心物理上限：152 baseline +152 joint probe +608 original tree =912 head，64 bank +152 baseline +152 joint +608 original tree =976 decode。解析扫描、排序、F32 reconstruction、精确范数、GEMM 与 publication 都计真实资源；LP/VJP/新 rawencoder 为零。N7 不因坐标数增加而循环调用模型，每个完整向量 head 一次覆盖全部选中坐标。

保留原 N6 warm 预算与进程约束，不扩 CPU/wall/memory；未发生实际 N7 运行时，不预报它一定更快或一定完成。后续实现尽量只替换 proposal/联合写参/联合 probe 小核心并复用原 reader、Runtime、完整 evaluator。

为回应“更大增益”，另预注册实用目标：实际 N7 NDU 差下界至少达到 N6 已知差上界的 16 倍。这个目标与原科学可行性分开报告：原96和固定law通过但增益不足，就记录“feasible，较大增益目标未达”，不声称方法升级已完成；没有这种目标保证，更不能依据 proposal score 宣称已达到。它也不要求牺牲原约束换收益。

## 7. 下一阶段仍未解除的问题

这个计划是 target-conditioned 的监督训练局部步骤。它没有解决未知 input 的真实 utility 在线可得性，没有训练 raw text/audio/image/video encoder，没有证明全参数全局 NDU 最优，也没有构成同成本 mean/NDU/resource 三臂比较或 heldout 泛化证据。固定 head bias 改善证明当前共享 θ 下存在实际离散可行方向；全局 optimal output portfolio policy 仍需另外定义和验证状态、可观测反馈、可行动作、时间一致性与分布外表现。

## 原始证据与源码身份

以下均是正常 Git blob；本文引用其完整内容／已说明范围，Git blob 身份不等于已发布到分支。

- N6 warm RESULT：02f9c23a3ef26d709088b52ee4293359e4853d3b；MANIFEST：666ce8f504dfaf8a17f36b047ce448677294ee79。
- N6 cold RESULT：b9566b6bec95b91682e4ecbaa7836ec3f23aef76；MANIFEST：7f61897b8433b520a4d361acbdd622dda45c1d30；COMPLETE_COLD_RECEIPT：9b2088490d0f223b50e8478d67b9e5472638273d；RUNTIME：aa0646bf36a257ace904d613c5cd001ace16d821；COUNTS：1036f336e1526ccb2ec21ea0bf360fee662fc600。
- 子 agent cold 104 项 JSON 一致性核对：808702caca7fd9006028b5f3e003c5660f331739。
- EVENT_SELECTION：c23fb2f0e64e1e3548f1da477d94464fc71cc546；LP_RESULT：d1f8fb4a138e4b41b30efedd3689be4e414884c7；BASELINE_VIDEO_PROBE：6e629e83d9e37f50d5a2ceb43e2252ea3bd5726a；EVENT_LP：7f84eed0f254334c7573dea69ffca33d243102bd；LP_INPUT：24d192e104535cce225b773a2b9f32ab01533d4d。
- 神经模型／head／字节 layout：281650ab9c84f747bf87d44b771c5837e12ae51b。
- 实际 canonical codec／整数 SSE／joint／Q32：1e6ede5207f0a41ab642e5d551460e025e1b5f97。
- 实际树／public key／反馈：ae8ae423f7811f6b896e9da2039fe07a426b9b0f。
- 实际 [0,1] φ／nested local 与 recursive evaluator：496220f29ebef58f818ae9a0331ce38c8f664295。
- 已成功 N6 core：3dc0b90e6f0f2d26f53c1e9000a4e56834dd3abc；warm runner：4b767246b959a56ac1752e685e418789c4bd6e04；cold runner：74a41949d2cd4139c84aa338f257904b0efb1b00。本文未修改这些原源或 N6 结果。
