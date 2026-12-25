# 固定保存 NPZ 的 CE / 稳健 root：独立数学与成本窄审

## 结论、身份与范围

对固定七件新运行核心及直接数学、来源对齐调用链，未发现确定数学或所审成本合同阻断。
候选根：/home/qian-qi/.cache/ndu-staged-accepted-npz-ce-diagnostic-source-282018167c22-v1/core_review_v1。
SOURCE_MANIFEST.json：3546 B / e546bf5c8cdcbc005ec6b002eed90220341dc50fa85ad63bf15fc461b2b0944b；Root 提供的已发布源 ref：31ef028e31b828d6987b38128baf22d85ead1fb9。
本审完整读取 17 件候选范围文件（含 MF、七新核心、直接复用数学与合同），另比回 10 件既有来源；所有逐件 pins 见 READBACK.json。
没有导入/编译候选、运行 AST/NPZ/exp/log/Fraction 算法/模型/LP/资格，也未修改候选或 Git。下面数目按固定循环手核，不是新实验计数。
没有扩为全部 30 件包、全部 IO owner 或 158-file runtime 的独立全审；Root 的完整审阅与实际终态仍单列。

## 1. 原数值图与足够统计

saved_ce_functions 的 bump / interval_score / actual_moment 三函数体与原 row_metrics / root_acceptance 精确相同。
interval_math 整个 7826 B 模块保持 SHA d676ccf409997dc7ffd40c9490a79b242c38de478416eba20105a611b1fa017d，eta=5 / 160-bit 外向 dyadic / D=2^208 不变。
packets 从实际保存 reward 字和四 limb 分子恢复完整 320 叶；不从质量均值减 MAC 均值重造 reward。
原 count 表的 law SHA 与已完成 cheap 任务的相同 payload / 成本恒等式继续比对；Study 另核保存 Q/reward/correct/pixel 字值 hash。
每 pair 新建空 cache；baseline 的 interval_score→actual_moment 之后才 candidate 的同两步；actual_moment 再调用 ce(moment) 核相等。
因此每 pair 4 次 CE，1536 pair 加 3 seed×2 root CE，完整路径恰 6150 次 CE/log；其中 interval_score 的 3072 次另记 new_qplus_CE_interval_calls。
cache 键仍为精确 Fraction 奖励，±0 同键，不跨 pair 复用；actual_moment 仅查 cache，不添新 exp。
每 pair 保存两端 moment / CE 区间、配对 CE 差、payload pin、ID/顺序、cache 键数和原 COUNTS 差；每 seed 保存完整 512 moment 表。
root 按原顺序累加每行 moment，最后 over(512)、两端 ce、相减；mean conditional CE 另存，没有替代 root。
新 nominal root、条件均值和完整 CE 负项比回原 SUMMARY，但新行不是旧 TRACE 的恢复。

## 2. 固定 epsilon 合同与符号

候选 references/ROBUST_ROOT_CONTRACT_ZH.md 与本审从 Git ref ab396d8e09be57bf529614f8ae3ae4ffc690695a 全读的 contract_revision_02 正文完全相同。
该正文 9309 B / cfe60a6bfd56f32b96b6211bf0f1518e835e27c0d35a21cb8c5850872772fe71。
集合固定为 (511/512)u+(1/512)Δ512，u 是原训练 512 context 的均匀分布；不是 TV 球，也不覆盖新输入域。
两端使用同一输入揭示前的 context 权重，三 seed 各自分析，不用 pooled 值掩盖失败。

记 l_i^0 / u_i^1 为 160-bit moment 整数端点，B=Σl_i^0、C=Σu_i^1。
代码在正 moment 下界门后，逐 j 精确形成 r_j^U=(511C+512u_j^1)/(511B+512l_j^0)，取 r_U=max_j r_j^U。
共同 512²·2^160 尺度消掉，候选用 hi、基线用 lo 的方向正确；完整 512 个顶点均枚举。
真实最坏比值不大于 r_U，故 G≥−log(r_U)/5≥(1−r_U)/5。后一个有理下界不需要新增 log。
只有 r_U<1 标 root True；其余为 None / not_certified_by_this_envelope，不把包围未证通过说成真实退步。
硬门 signed 向量为 (−Δquality,+Δpixel,+ΔMAC)，均由原精确差值生成。
support=(511Σd+512max d)/262144，检查 support≤0；若精确 support>0，确有声明顶点违反相应硬约束。
代码保存全部 signed vectors、最大坐标、支持值及全部 root ratio；风险 tilt 没有替代物理 MAC 权重。
ratio 无量纲、root 下界为 reward 单位，Q/E/MAC 保留各自单位，不混加或改阈值。

## 3. 预约界与实际费用

按未改 interval_math 的 tick 源逐项展开：一个新 exp 键含 I.fraction 和 times(−5) 至多 217 tick；
每个 log endpoint 除冷 _LOG2 外至多 522，单 ce 至多 1048；首次 _LOG2 构造另计 516。
pair 的 gain 减法及两 moment / conditional 累加再计 5，键数 K≤640，因此预约 217×640+4×1048+516+5=143593 足够。
root 块两 ce、三 over(512)、一次 gain 减法，保守再留一次冷构造：2×1048+516+5=2617 足够。
1536×143593+3×2617=220566699<225000000。重复预留冷构造是余量，不是实际重复收费。
IntervalWork 在块前核容量、次数及 cold 初态；finally 保存原 COUNTS 差、实际使用和释放未用量。
完整门要求实际 CE/log 都为 6150、_LOG2 只构造一次、exp 成功键数一致、48 项 / 10 次平方关系及 reserved=used+released。
exp 失败前的 attempt tick 与成功 cache 键计数分列；没有把全部预留当作已发生工作。
计算 primary 与块关闭/checkpoint 错误分开保留，失败块 complete=false，partial 状态不能通过完整门。
COUNTS 明确不是每个 CPython 整数操作、不是 forward MAC；低/高 moment 的整数加权在该计数范围之外。
完整 caller F64→Fraction 为 983040；legacy actual_moment 另 3072×320=983040，两者合计 1966080。
legacy 失败只报告至多 320 次/调用，不伪称已知精确 partial 构造数；caller 则逐次登记 attempted / returned。
原成本恒等式另有每 pair 两个 legacy Fraction 构造，共 3072，import 常数另列。

## 4. 稳健算术、身份及保存

完整 robust helper 每 seed 为 4115 次 Arithmetic 返回：2 初值+512×4 行操作+512 ratios+2 下界操作+3×517 支持操作；三 seed 共 12345。
沿用每次返回检查的 16384-bit / 20000000-return Arithmetic；未用 interval COUNTS 代替 Fraction 费用。
moment parser 限正上下界与最多 4096-bit；511Σ+512单项的 ratio 输入≤4115-bit 检查保守，未放宽 Fraction cap。
Study 固定 (7103,k4)/(8207,k5)/(9301,k4)，按同 512 ID 对齐；原 63 输入和已完成 cheap 8 输入均要求完整首末读取与原 pin 相等。
本审核的是这些源码谓词，没有实际重读 48 NPZ、cheap JSONL 或运行结果。
新 moment / robust / CE 文件是新的保存值诊断。new_reference_Armijo 与 new_five_gate_acceptance 保持 None；历史五门仅为来源资格。
即使新诊断完成，也不释放旧 history gate、不恢复 TRACE、不改变 epsilon/rho/旧选择/USPS 拒绝或生产状态。
新源最终身份、真实 H exit0/双 EOF、完整输出和全部资源边界仍须 Root 审核执行；本窄审不授权任何实际任务。
