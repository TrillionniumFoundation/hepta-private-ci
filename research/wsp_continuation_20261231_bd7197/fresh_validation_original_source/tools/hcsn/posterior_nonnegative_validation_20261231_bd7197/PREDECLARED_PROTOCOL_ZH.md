# 新非负 posterior residual：条件性独立验证协议 V1

**状态：WAITING_FOR_CANDIDATE_ADMISSION；本文件不是执行许可。** 本次仅阅读已发表源码、核对 seed 整数名单和编写协议，未调用随机数生成器、状态过滤器、神经核心、LP、训练器或云端科学任务。新 family 尚无已准入字段，候选 SHA 留空。只有 root/pocket 完成下述事前准入并冻结具体源码、字段与运行身份后，才考虑执行一次面板；若两种表示都没有合格候选，状态应为 NOT_EXECUTED_NO_ADMITTED_CANDIDATE，**不生成这批数据**。

本协议将“新候选在旧 TRAIN 上可行”与“在已知六个过程族的新观察上有收益”分开。旧 R2 holdout 和 R4 全部结果已是方法设计背景；本轮不会把它们重新称作未见数据。非负 q 系数只限制各后验分量的读出方向，不保证真实任务更好，也不能撤销旧 mixed-sign 字段在 high-hazard 上的失败记录。

## 1. 来源与允许变化

生成器、状态特征及 Bayes bank 继续使用 R4 固定来源，具体内容见 SOURCE_PINS.json 和 reference/：

- [R2 tasks.py](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/cd00163976b05174ff207b935dad3917942df479/tools/hcsn/task_edit_20261230_r2/tasks.py) 与同提交 model.py。
- [R4 事前协议及源码](https://github.com/TrillionniumFoundation/hepta-private-ci/tree/93a45fc0561cd4c958dfc37cf56e2a69123aa64d/tools/hcsn/posterior_validation_20261230_r4)。这些参考文件原样保存，不修改原 R4 实验或身份。
- 原 parent 与旧 mixed-sign 候选来自 POSTERIOR_FIELDS_V1.npz，归档 SHA256 为 b8b2231e129099fe51d1b8320aa10b37bef7b3b32fd7faf8a6a9b8973c9c5ade；来源提交 0a388cfbdf00ccbcd9adc0450d42b63611de8180。
- 原 354 行约束 RESULTS.json SHA256 为 9298b6233fffa46069e07d7472144e0fb31ed06711acde3805318e3cd9a8fcc4。原 posterior_guard.py SHA256 为 4ffbc05df2e4cce7a350ba621ca1617214dfad37a6978bac0944b8f11187f54f。两者不得为获得准入而改写。

相对原 R4，允许新增的科学内容仅为：预先准入的新字段、全新 seed 命名空间、固定旧 mixed-sign 对照，以及对应身份/方法映射。状态、特征、RMS、bank 网格与先验、观测时点、评分次序、六族分布和任务门都沿用原合同。新 family 的求解属于另一个已冻结单元；本验证自身的 LP、BP、梯度、校准、字段选择次数均为零。

## 2. 生成之前必须完成的候选准入

HCSN、EWMA 各最多一份新候选，先完成并冻结两者的结果，再读取任何本轮观察、状态或标签。每份候选必须具备：

1. 固定求解单元的协议/源码提交、实际原始终态、候选文件 SHA 和 F32 数组 SHA；不得由本轮验证程序调用求解器补出字段。
2. 原 TRAIN 的 384 行、原 354 个约束、原符号/角色/μ、原 TRAIN RMS 与预算 4 的来源绑定。旧错误动态符号也保留，不能事后删去。
3. 实际 little-endian F32 2×48 字段有限、中心化；用原 guard 的精确有理数与实际 F64 读出误差界核验全部原 μ、RMS 加权更新预算≤4，以及实际读出处于误差包络内。HiGHS status=0 或 1.1μ 缓冲问题可行不能替代这些检查。
4. 新 family 的旧24反对称变化、q 成对反对称及非负系数约束在**存储后的字段**上成立；另核实际两行绝对变化预算。不能只检查未量化的 LP 向量。新候选必须通过其固定 guard 和独立复核。
5. 固定 NPZ/数组字节被写入准入清单并读回比对；父字段、旧对照和依赖源码的 SHA 同时冻结。执行源码及 SOURCE_MANIFEST 在任何新 seed 数据生成前完成发布/静审。

实现方给出的布局为：旧24以 δ=u−v 表示 row0 方向的变化，new0=F32(parent0+δ/2)，new1=F32(parent1−δ/2)。对 j=0…11，q 列按 plus/minus 成对，new1_plus=F32(a_j/2)，new1_minus=−F32(a_j/2)，row0 为相反数，a_j≥0。分数始终是 row1 输出减 row0 输出。此处不推测具体 a、δ 或候选 SHA。

若只有一种表示在读取本轮数据前通过，事先标明另一种为 INELIGIBLE_NOT_EVALUATED；只检验已准入者，仍保留两种 parent 和旧对照。若两者通过，两者必须完整报告，不能根据本轮结果挑一个作为“唯一事前候选”。如果未来候选构造实际不符合本布局，先停止本协议；不得看过本轮数据后变更定义。

## 3. 新 seed 与同一生成合同

namespace 为 posterior_nonnegative_old24_minchange_validation_v1_bd7197。规则：

```text
episode_seed = 2026123100 + 100000 * scenario_index + pair_index
scenario_index = 0..5; pair_index = 0..127; mirrors = [+1,-1]
bootstrap_seed = 2036123100 + scenario_index; replicates = 2000
row_id = 2 * episode_seed + (mirror == -1)
```

| index / 场景 | N | p | 潜在过程 | 本轮 seed 闭区间 | 相对 parent 的门 |
|---|---:|---:|---|---|---|
| 0 static_iid | 64 | .65 | 初态保持 | 2026123100…2026123227 | ≥+5 pp |
| 1 markov_iid | 64 | .8 | t>0 时 hazard=.125 | 2026223100…2026223227 | ≥−2 pp |
| 2 forced_iid | 64 | .8 | t=48 前翻转 | 2026323100…2026323227 | ≥−2 pp |
| 3 static_long_shift | 128 | .6 | 初态保持 | 2026423100…2026423227 | ≥+5 pp |
| 4 markov_high_hazard | 64 | .8 | t>0 时 hazard=.25 | 2026523100…2026523227 | ≥−2 pp |
| 5 double_switch | 96 | .8 | t=32、80 前翻转 | 2026623100…2026623227 | ≥−2 pp |

每族 128 个 seed 对、256 episode；合计 768 对、1536 episode。两镜像共享翻转/观测噪声及干扰，属于一个统计单位。六族都是已知生成机制的新观察，不称“新任务族”。

t 从零开始。每个 episode 使用 NumPy 2.3.5 的 Generator(PCG64(seed))，按原样依次抽 N 个 flip_uniform、N 个 correct_uniform、N×31 个 uniform(-1,1) 干扰；未用的 flip 样本也照抽。不可换随机引擎、跳过未用样本、重排两镜像或用镜像结果直接复制代替真实消费。输入为 numeric32，第0维带噪±1，其余31维为干扰。实际 predictor 不接收族、seed、真值、p/h、终止长度或未来切换时点。

HCSN/EWMA 各 episode 从初态开始，末端真实执行全零 query。q 在最后一个真实观测后从同一次 bank 状态提取，**不额外推进一次 query hazard**。真值是最后观测时刻的潜在状态，不能改成 query 后新的潜在变量。

SEED_SCHEDULE.json 保存完整768整数名单与规范 JSON 摘要。SEED_DISJOINTNESS.json 用纯整数集合核验本名单与已核对的 R2 TRAIN/calibration/holdout、R4 episode 及两轮 bootstrap 范围无交集；pocket 已确认本任务链没有生成上述新 namespace。该查重的范围明确限于这些已曝光来源及本任务链，不声称证明全仓所有历史从未使用同一个数字。将来准入时如发现已有碰撞/消费记录，应在生成任何本轮数据前撤销本版本并另冻；不能静默替换某个 seed。

seed 本身小于2^31，但 row_id 超过有符号32位；保存及核对必须使用 Python int 或 int64，不能截断。不同 PRNG seed 按原生成合同作为独立模拟单位；不把“不重合”当作数学证明伪随机流严格概率独立。

## 4. 固定方法、强基线与评分

主比较仅为已准入新候选相对自己的原 parent。旧 mixed-sign 候选是固定诊断对照，不重新选择、删除或部署。父与旧对照在两种表示中都保留。

| 角色 | HCSN | EWMA | 用途 |
|---|---|---|---|
| 原 parent | hcsn_parent | ewma_parent | 本轮逐族准入参照 |
| 原 mixed-sign | hcsn_mixed_sign_control | ewma_mixed_sign_control | 对照旧失败机制；无选择作用 |
| 新 family | hcsn_nonnegative_residual | ewma_nonnegative_residual | 仅事前准入者参与主门 |
| 同 bank 强基线 | unknown_bayes | 同一份分数 | 同一观测信息下的固定12模型混合 |
| 真实过程先验基线 | known_process_bayes | 同一份分数 | 知道 p/h/切换律，不知道初态/潜在路径/噪声 |

旧 mixed-sign 每数组 SHA：HCSN 为 d6da1a416a44e6f2fa7817b587db7cb6643c78e84f2d2291a33ea6c55d0df8cd；EWMA 为 0d9a565cc8f317fccbfc24187752a1ce0c9e68dcd6b4d54fabab70a245c617c7。方法名改为角色标签不允许改变相应数组字节。

继续报告原 fast、slow、clock_gate、hcsn_equal、last、majority、uniform。hcsn_equal 原样为 sum(margins)/3，包含零专家；不改成除2。原 parent 的**符号**须等于自己 frozen fast 的符号，不能把比例缩放后的分数声称逐位相同。

q 顺序为 p 外层 (.6,.75,.9)、h 内层 (0,.02,.1,.3)，每模型为 [q_plus,q_minus]，均匀联合先验，共24列。原24特征是四个状态差及20个固定三次项，顺序不变。不得在新数据重估任何 RMS、偏置、gate、概率格点、先验、系数、特征或温度。

字段评分严格沿用两次 F64 点积再相减：

```python
values = np.asarray(h, dtype=np.float64) @ field.astype(np.float64).T
score = float(values[1] - values[0])
prediction = +1 if score > 0 else -1
```

其中 h=[old24,q24]，field 是原始存储 F32。不能预先合并两行、先计算 q_plus−q_minus 再另行舍入、替换向量化归约次序后还称同一执行。F32 指权重存储，不是把本合同改成全 F32 推理。非负 q 系数不得被改称凸概率权重；其和没有被约束为1。

必须列出每个新候选相对 parent、两种 Bayes 与同表示旧 mixed-sign 的比较；两新候选都准入时再报告 HCSN vs EWMA。两种旧对照相对 parent 和 Bayes 也固定报告，不从本轮选择较好读出。模型内 disagreement penalty 仍为 mean(|b|·1{candidate≠unknown_bayes})，只称声明混合律内的诊断；本六族含错设/强制切换，不解释为实际生成律的真实超额风险。

## 5. 有限任务门与统计边界

每个新候选必须同时通过全部六族：两个 static 相对自己的 parent 各≥+0.05；四个 dynamic 各≥−0.02。每族分母固定256，可用精确整数实现：

- static：repairs−regressions ≥13；
- dynamic：repairs−regressions ≥−5。

这是原 +5/−2 pp 门在该离散样本量上的等价比较，不是更改阈值或加 epsilon。六族等权均值只能作辅助，不允许抵消某族失败；不得只报 high-hazard 或表现最好的族。

每族记录所有方法的 correct/accuracy、zero_scores，以及所有预定比较的 repairs、regressions、both_correct、both_wrong 和128个镜像对准确率差。2000次配对 bootstrap 使用新 bootstrap seed，linear .025/.975 分位数，明确为描述性。原 pointwise Hoeffding 95% 半径为 sqrt(2 log40/128)；最多两主候选×六族的同时95%半径仍固定为 sqrt(2 log480/128)。即使一种表示事前不合格，也不回收这项预留误差预算来搜索额外候选。

12比较同时界只用于“新候选 vs 自己 parent”的主族均值。Bayes、旧对照、消融和候选间比较的额外区间只作单比较/描述性，不能纳入未经调整的全表同时95%声明。128对带来的区间很宽；有限门通过不证明总体2 pp非劣性，也不证明金融收益、基础模型能力或生产可用。

## 6. 固定消融与数值核验

为保持原 R4 状态归因口径，保留其五个消融，不重新拟合字段：

- query前合法清空 fast、slow 或两者的 boundary/ready/memory，并真实额外执行各一次零 query；EWMA 清相应两个/四个标量。
- reset_belief 将 q 改成合法均匀先验1/24，旧状态保留。
- erase_both_reset_belief 同时清旧状态并重置 q。

同一组合法消融特征只用于已准入新候选；旧 mixed-sign 固定对照仅评完整分数，避免无关增加比较。原神经状态调用次数不因候选数量增多；不得省去实际状态抹除调用后照抄旧计数。全清与均匀 q 得到固定分数，平衡镜像准确率应为50%，无需强行将浮点分数设为零。消融不能在看见结果后变成替代新候选。

独立 checker 不调用核心或 LP；仅确定性重构同一生成输入与读取实际保存状态。逐项验证字段/源码 SHA、所有记录/镜像/labels/hash、实际评分及各族计数/区间、冷消费和完整调用账。其生成器重构不增加独立样本。

对每个实际 F64 行和提升后的F32权重，以 Fraction 计算 exact两行差，并检查实际读出落入 gamma99·Σ|h_jW_kj|+196·2^(−1074) 包络；gamma99=99u/(1−99u)，u=2^(−53)。该界假定 round-to-nearest、无溢出、渐进下溢；不包围整个核心状态生成误差。

对全部1536观察串保留原整数 posterior 参考：冻结 F64 p/h 的精确二进有理数及精确补数、均匀联合先验、末端归一化、不加query转移，质量总和bit length≤111N+11。最大坐标误差≤1e−12，保存最大误差的十六进分子/分母；另报 exact-bank 与浮点 unknown_bayes 的决策差数。

新候选逐例核验：以实际保存的old24为固定量，把 q_hat 替为 q_star 后是否仍与实际执行符号一致；E_q=Σ|W1_j−W0_j|·|q_hat_j−q_star_j|。沿用 R4 的精确分数±E_q 判据，无法认证的行明确计数。combined_finite_panel_and_numeric_pass 必须同时满足：六族有限门、q误差门、该新候选所有行理想q决策稳定、机械/存储检查通过。旧对照的稳定性可报告，但不影响新候选主门，不能用其失败解释为本轮数据无效。

冷消费在新的Python进程从冻结文件读回字段，重放首个static_iid正镜像的同一64个输入；核对old24、q、parent/旧对照/新候选及固定观测基线的完整分数。known_process_bayes另按固定spec核对，不能将真实过程参数传入普通predictor。冷重放增加130次核心调用，不增加独立seed。

## 7. 资源、一次执行与保留

本阶段不派发任务。未来实施必须通过正常 HeptaRuntime owner 准入，优先Colab，其次按现有授权能力检查Kaggle；两者不可用时记录具体阻塞，由root另决定同冻结合同的受限回退。不得改变profile、绕过guard、清理旧UNKNOWN或以新身份冒称旧Pocket4/R4作业成功。这里的小型合成验证不需要643MB交易父模型，不解除另一项Pocket云传输缺口。

沿用R4上限：1CPU、应用合计1GiB；wrapper64MiB、同时仅一个worker960MiB。main与顺序cold共享240秒，cold自身≤60秒；checker≤120秒，科学合计≤360秒，外部监督420秒；已支持profile若仍可准入，其600秒是更外层上限。artifact≤32MiB，不中途扩预算。包内新增字段读出/对照要计入实测时间，不声称免费。

若保留上述原消融，事前计数为：正常核心248832、状态抹除3072、cold130，总252034；主过滤122880 bank/1474560 hypothesis更新，加cold为122944/1475328；独立整数参考另计122880/1474560。这些是**未来预期计数**，本次实际均为零；参考源复制和整数名单查重不记作实验完成。

冻结具体源码提交、全部字段/依赖摘要、candidate eligibility清单、协议摘要和provider request后才开始。输出目录及artifact必须新建，尝试计数在生成/执行之前累加。任何超时、数值失败、部分家族或不利结果均保留，不补样本、不换seed、不改门、不重选字段。UNKNOWN只inspect/collect原身份，禁止重复派发；失败不自动重试。

若本轮通过，结论最多是“固定字段在六个已知合成过程族的这批新观察上通过预定有限门及声明数值检查”。生产采用、全状态误差证明、广泛泛化和完整WSP目标仍需各自证据。
