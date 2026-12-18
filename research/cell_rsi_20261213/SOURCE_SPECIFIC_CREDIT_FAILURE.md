# 原始 masked-credit 失败的源特异审计

## 结论与边界

原始 DEV 的 **2/12 → 4/12** 已能用保存记录完整对账：修正 2 个 numeric 旧错，新增 4 个 sequence/text 错误；numeric 的大幅 MSE 改善掩盖其余 context 的损失。冻结策略还包含具体的位置偏移。在本来源可打乱的候选语义下，它不能保证交换完整候选对象后仍选择同一实际程序。共享候选/反对称评分属于应检验的控制，尚不是已验证的任务质量修复。

固定提交 `962e8614fc5e94861a31db8925b08f995adb5cf6`。入口为 `qualification/cell-integrated-research-20261207`，实际逐例数据在 `qualification/cell-retention-closure-20261207/masked-credit-v1/EVIDENCE.tar.gz`。本次没有使用后来的 R1/R2 合成结果解释原案例。

本次仅读取旧源码/JSON、核验哈希、核对冻结数组算术：35 个原证据文件和 104 个源码文件均匹配原 SHA-256；11 个关键源码 Git blob 与审计提交一致；冻结权重点积与旧预测最大差 1.1102230246251565e-16。没有重新训练、调参、运行任务生成器/程序/模型、读取 confirmation 或产生新候选。原来源认证属于历史证据，本次未重跑其认证流程。

## 1. 实际 selector、特征、目标与权重

| 环节 | 已核验语义 |
|---|---|
| 父特征/读出 | 冻结 Qwen3-0.6B 最后提示 token，1024 维，基础模型不更新。原 TRAIN 为 12 source groups × 5 程序=60 条，失败 48 条。训练集均值/标准差标准化再除以 √1024；按 source-group bootstrap 次数赋权 logistic loss，400 步、步长 0.2、L2 0.002。 |
| 父头选择 | 固定 seeds 17/29/43；`export_bundle` 导出 `heads[:2]`，实际 17/29，非 DEV 挑最佳头。 |
| 原候选集合 | `pair_cases` 每组取前两个实现，用独立确定性随机流 shuffle **完整 case 对象**；对象包含 public descriptor、task_id、parameters、inputs。两候选共享 context/specification。TRAIN/DEV 各 12 对，每对旧实际标签一成一败。六个参数化家族不是自然仓库 bug。 |
| logging policy | 两个冻结 logistic risk 的均值；选择 risk 最小者；平局按 canonical public-view SHA-256。**不应用 calibration map**。确定性 logging，无探索支持。 |
| 增量 credit 输入 | φ=[rL,rR,rL−rR,numeric,sequence,text,1]。两 risk、三公共 context 指示量、bias；没有 family/task-id/outcome 特征，无额外归一化。旧 1024 维表示被保留，却不进入这个回归。 |
| 增量目标 | 对每个动作分别最小化 Σᵢ mᵢₐ(φᵢᵀwₐ−yᵢₐ)²+‖wₐ−pₐ‖²；y=失败1/成功0；λ=1，pL=[1,0,0,0,0,0,0]、pR=[0,1,0,0,0,0,0]，bias 也受正则。 |
| 权重/缺失 | 每个可见标签权重 1，无 propensity/class/context/ranking/utility 权重。left 4 条、right 8 条；若改写为各动作平均 loss，λ/n 为 1/4、1/8。未选标签 null，不进该输出 Gram/RHS。 |
| 对照/候选冻结 | Selected 与 SVD 同 12 标签、特征、parent、λ、tie break；full-oracle 24 标签，信息量不同。三臂预冻结各 fit 一次，DEV 不选择超参/候选/停止点。原报告 NO_ADOPTION。 |

源码定位：`software_pair_protocol.py` 的 pair_cases(21)、raw_score(39)、selected_index(43)；`software_readouts.py` 的 fit_readouts(15)；`software_service.py` 的 export_bundle(89)；`software_credit_sources.py` 的 reconstruct_pairs(167)、observations_for(242)；`masked_credit.py` 的 ObservedActionRidge(24)；`software_credit_fit.py` 的 ordinary_svd(25)、predict(66)。准确路径/哈希见 manifest。[S1–S5]

## 2. 十二个旧 DEV 决策对账

L/R 是输入位置；括号中 0=成功、1=失败。Δ=qL−qR，正值选 R。以下仅展示值四舍五入；`CASE_ARITHMETIC.json` 保存完整精度及全部 TRAIN/DEV 旧记录。

| DEV group（省略 development/） | 旧标签[L,R] | Parent | Selected / SVD | Full oracle | Parent Δ → Selected Δ |
|---|---|---|---|---|---:|
| affine_clip/0 | [1,0] | R(0) | R(0) | R(0) | +0.005462 → +0.730700 |
| affine_clip/1 | [1,0] | R(0) | R(0) | R(0) | +0.013051 → +0.734441 |
| interval_count/0 | [1,0] | L(1) | R(0) | R(0) | −0.004188 → +0.703354 |
| interval_count/1 | [1,0] | L(1) | R(0) | R(0) | −0.006807 → +0.706622 |
| stable_unique/0 | [0,1] | L(0) | R(1) | R(1) | −0.097758 → +0.046395 |
| stable_unique/1 | [0,1] | L(0) | R(1) | R(1) | −0.097966 → +0.045904 |
| window_sum/0 | [0,1] | L(0) | R(1) | R(1) | −0.097402 → +0.050700 |
| window_sum/1 | [1,0] | R(0) | R(0) | R(0) | +0.097557 → +0.260456 |
| split_clean/0 | [1,0] | R(0) | R(0) | R(0) | +0.009459 → +0.121235 |
| split_clean/1 | [0,1] | L(0) | R(1) | R(1) | −0.009113 → +0.102292 |
| remove_prefix/0 | [0,1] | L(0) | L(0) | R(1) | −0.162848 → −0.031899 |
| remove_prefix/1 | [1,0] | R(0) | R(0) | R(0) | +0.154258 → +0.310125 |

**2 个修复、4 个新增失败，净增 2 个错误。** Selected/SVD 改变 6 个选择；full-oracle 额外把 remove_prefix/0 正确 L 改为错误 R。Selected 在 DEV 选 R 11/12 次；full-oracle 12/12 次。[E1]

## 3. MSE 的改善来自哪里

`software_credit_metrics.evaluate` 的 raw MSE 对每对两个完整旧标签计算，是 24 项等权平方误差；chosen error 对十二个被选程序计算。完整标签用于诊断，未因此成为 selected-only 训练反馈。[S6]

| DEV context | 对数 | Parent MSE | Selected MSE | Parent 错误 | Selected 错误 |
|---|---:|---:|---:|---:|---:|
| numeric | 4 | 0.3444859761 | 0.0225364054 | 2 | 0 |
| sequence | 4 | 0.2730261910 | 0.3693778835 | 0 | 3 |
| text | 4 | 0.2478505234 | 0.3359232044 | 0 | 1 |
| 全部 | 12 | 0.2884542302 | 0.2426124978 | 2 | 4 |

numeric 降幅 0.3219495707，大于 sequence/text 升幅 0.0963516925、0.0880726810 之和；总 MSE 因而下降 0.0458417324。二元任务损失只计“修好两题、错掉四题”。

**在这批旧 DEV 中，四个新增失败自身的 pair MSE 全部上升。不能把它说成“同一题 MSE 变好而选错”；具体发生的是跨题、跨 context 的聚合抵消。** Full-oracle 总 MSE 更低（0.1772163286），仍有 5/12 错误，故“只要补齐标签就会修复”也不成立。[E1]

## 4. 从冻结数组推导位置偏移

| 数据层 | left | right |
|---|---:|---:|
| Selected TRAIN 可见标签数 | 4 | 8 |
| 其中实际失败 | 2 | 0 |
| 完整 TRAIN 中该位置正确的对数 | 2 | 10 |
| 完整 DEV 中该位置正确的对数 | 5 | 7 |

这是**固定小样本的位置不平衡**。源码确实独立 shuffle，不能据此指控它故意用位置编码正确标签。父模型在 DEV 仅选 R 5/12 次。原 TRAIN 60 候选失败率 48/60、pair TRAIN 的 12/24、选中 TRAIN 的 2/12 也来自不同反馈分布。[E1,S1]

令 δ=rL−rR、m=(rL+rR)/2。化简 selected-only 旧 checkpoint 的两行权重，精确得到：

**Δ = 1.0719378318689854·δ + 0.23064943702326335·m + K(context)**

K(numeric)=0.5304888730976989；K(sequence)=−0.022805810935906418；K(text)=−0.028800014849907213。Parent 为 Δ₀=δ。这是保存权重的代数恒等式，没有拟合新的解释模型。

例如 stable_unique/0 原 δ≈−0.0977583，正确选 L；更新后差分项约 −0.1048，被公共分数/context 项约 +0.1512 盖过，Δ≈+0.0463946，因而错选 R。

### 条件化的交换一致性结论

S 定义为**交换两个完整候选对象**：public descriptor、ID、输入/结果归属及 candidate raw risk 一起交换；若未来使用候选成本，成本也须随对象移动。不是仅改两个分数字段，也不是互换稳定 solver 身份。本来源的 left/right 是完整 case shuffle 后的位置；`predict` 没有动作成本输入，两候选 context 相同。

此时 φ(S)=[rR,rL,−δ,numeric,sequence,text,1]：

- φ_even=(φ+φ(S))/2=[m,m,0,numeric,sequence,text,1]；
- φ_odd=(φ−φ(S))/2=[δ/2,−δ/2,δ,0,0,0,0]。

因此 gap 的 odd 项是 1.071937832·δ，even 项是 0.230649437·m+K。若要求候选分数交换等变，必要条件是 Δ(Sφ)=−Δ(φ)；若只要求**决策**一致，较弱条件是非平局 gap 符号相反。当前冻结函数不能普遍满足后者。

实际旧 affine_clip/0 的 m≈0.8426477、δ≈0.00546165，even 项≈+0.724845，大于 |odd 项|≈0.005855；完整交换后 odd 反号、even 不变，两个 gap≈+0.730700/+0.718991，都会偏向“右位置”，从而选择不同的实际程序。这是旧权重的代数反例，本次未运行交换后的模型或计为新实验。独立研究代理也核对了系数与这项常数运算。若未来 left/right 定义稳定操作语义，此要求不能直接套用；本结论仅覆盖这里核验的 pair 语义。

另一个表示限制也明确：**在当前线性特征中，若要求对整个声明输入域的 gap 交换反对称，even 贡献必须恒为零（B=0、各 K=0），gap 仅剩 A·δ。** 这不要求 context/bias 的冗余原始系数各自为零。正 A 保留父排序，负 A 全局反序；仅加对称约束，没有产生“只修 interval_count 并保留其余正确排序”的策略自由度。共享候选表示/有根据的交互才可能提供这种自由度，收益仍需独立验证。

已确定的是固定函数的位置偏移、旧标签分布与逐项决策变化。各因素对新任务泛化的独立贡献仍未确定；不能将算术分解称为已完成的因果消融，也不能在暴露 DEV 上挑新特征/λ。[E1,S2–S4]

## 5. 不能误判为已解决的问题

- **不是本次 Gram mask 错误。** null 不填零，Gram/RHS 按输出分开。两 solver 权重最大差约 1.28e−15，换求解器不能消除策略回归。
- **不是已识别的 off-policy 改进。** 确定性 logger 对切换到的动作缺支持；DEV 6/12 更新选择没有旧 selected feedback，有限上下文识别区间是 [0,1/2]，不是置信区间。不能事后给旧日志填 0.5 propensity 再应用 IPS。
- **不是 encoder 无语义的证明。** 旧 1024 维表示仍存在；credit adapter 将其压成两个 risk 加 context。现有证据不能区分“stem 不够强”与“已有信息未接入策略”的贡献。
- **不是新在线反馈/RSI。** Parent 已用原 TRAIN 60 标签；回放仅限制增量更新看 12/24 个旧标签。冷恢复的六次程序执行是一个旧程序的重复，不增加独立任务或采用权限。[E1,E2,S3]

## 6. 将 B3 拆为具体修复目标

| 目标 | 具体改动位置/契约 | 完成判据与限制 |
|---|---|---|
| B3.1 候选位置语义 | 新版本策略明确物理候选 ID；若位置可任意排列，则完整描述/ID/成本交换后选择应一致，tie break 跟随候选。共享 scorer/反对称 advantage 是待比较的控制。 | 守住声明的交换契约；保留旧 checkpoint/负结果；通过不变性不等于任务效用通过。 |
| B3.2 对称策略的表示 | 当前线性 gap 加反对称约束仅剩 A·δ。新表示需候选内容共享或有根据的反对称交互，预先声明维数/容量/预算。 | 新样本上同数据、同反馈、同目标消融；不能由此断言某种干细胞已胜出。 |
| B3.3 分离 calibration 与 utility | MSE 是诊断；冻结策略相对 parent 的任务效用、支持、成本、分组失败决定采用。只需校准时可用共同单调映射保持排序，但它不创造排序改进。 | 旧候选继续 HOLD；原实验无采用，不存在需撤回的生产部署。 |
| B3.4 可识别的反馈 | 新协议固定探索行为并记录完整行为概率/候选身份，或在明示预算内独立验证两程序；重复排列同一反馈不增加独立 N。 | 新来源、独立评价、预先固定比较数/成本；不能给旧确定性日志事后补支持。 |

下一协议建议分别比较位置对称性控制与充分的共享候选表示，使用相同已观测物理候选反馈及独立 evaluator，将容量/信息量发生变化的比较单独标注。将已观察候选移到另一位置时，标签只能随**同一物理候选**搬移，未知候选仍未知，权重总量与独立 N 不增加。新采样、拟合、调参或 cloud 执行均先另冻协议；本次未执行该提议。

**关闭状态：原 2/12 → 4/12 的逐例来源、聚合抵消与冻结函数结构已查明；“在新任务上恢复并提高 utility”的科学 blocker 仍开放。**

## 证据索引与复算

固定提交 `962e8614fc5e94861a31db8925b08f995adb5cf6`；原执行冻结源码 `a7995311fa428e63344b36325365adec90abfb87`。关键源码字节对应已核验。

- [E1：原 retained evidence（PAIRS、checkpoint、逐例 predictions、authenticated_sources）](https://github.com/TrillionniumFoundation/hepta-private-ci/tree/962e8614fc5e94861a31db8925b08f995adb5cf6/qualification/cell-retention-closure-20261207/masked-credit-v1)。
- [E2：原资格记录（冻结、复用、支持与成本）](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/962e8614fc5e94861a31db8925b08f995adb5cf6/qualification/cell-retention-closure-20261207/masked-credit-v1/QUALIFICATION.md)。
- [S1：pair selector](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/962e8614fc5e94861a31db8925b08f995adb5cf6/experiments/verification_cell_verify1/software_pair_protocol.py)。
- [S2：pair/特征/观测构造](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/962e8614fc5e94861a31db8925b08f995adb5cf6/scripts/hepta_cells/software_credit_sources.py)。
- [S3：masked ridge](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/962e8614fc5e94861a31db8925b08f995adb5cf6/experiments/verification_cell_verify1/masked_credit.py)。
- [S4：SVD 与选择函数](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/962e8614fc5e94861a31db8925b08f995adb5cf6/scripts/hepta_cells/software_credit_fit.py)。
- [S5：父读出训练](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/962e8614fc5e94861a31db8925b08f995adb5cf6/experiments/verification_cell_verify1/software_readouts.py)。
- [S5b：父 checkpoint 导出](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/962e8614fc5e94861a31db8925b08f995adb5cf6/experiments/verification_cell_verify1/software_service.py)。
- [S6：评价口径](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/962e8614fc5e94861a31db8925b08f995adb5cf6/scripts/hepta_cells/software_credit_metrics.py)。

原协议 SHA-256：`3447d4958a558c119318f701082a59b35158bab8bc85828e1db8db88b1c4b05b`。`SOURCE_SPECIFIC_CREDIT_FAILURE_MANIFEST.json` 记录固定来源、原 archives/hash、关键源码/hash 及派生文件/hash。`source-specific-credit-evidence/CASE_ARITHMETIC.json` 是旧记录的算术展开；`AUDIT_RETAINED_ARITHMETIC.py` 仅用标准库读取、hash、计算，不 import 项目模块。原 archives 由固定 Git 提交保留；本地 retained/capsule 是阅读缓存，不能将“缓存存在”说成主仓库已另行收录。
