# 实际 Checkpoint 关联、ACT 共享权重可达性与 Current100k 下界

日期：2026-12-17，America/New_York。本文是 `NEURON_WEIGHT_AUDIT_20261217_ZH.md` 的追加审计。生产权重未修改，没有启动训练。本次新增计算是从两个历史真实私有 NPZ 原始字节出发的联合可达性诊断；历史质量分数与本次诊断分别标明。

## 1. 四种真实计算图必须分开

| 图/产物 | 已核实参数与结构 | 本次证据 | 与 Hepta Neuron 解析机制的关系 |
|---|---|---|---|
| HeptaTrader Current100k | ModernBERT 22 层、宽 768；masked-mean/L2-normalized 表示；768 权重+1 bias 的美元头，输出乘 100 | 固定 Git commit 的研究代码及 54 行历史汇总；原头 SHA `1f3071b3…`、特征 SHA `22d0afbf…` | 不能把它的头/encoder 缺陷直接称作 First-Passage、Reset 或 Belief 电路缺陷 |
| HeptaTrader Laya PRICE+ACT | 七候选 PRICE scorer；ACT 输入 768 pooled +4 confidence，772→256→2；六个 LoRA 因子共 2379 参数；有效可编辑坐标 3968 | 本次直接读取两份父/源 ACT 快照，验证 60 数组原字节；source adapter `94a8a227…`，configured parent `52adec4b…` | ACT 是父模型答案正确性/升级判断，不是 Call/Put，也不是交易执行成功概率；原生 NDU 已接入，但当前 instant 是 PRICE Brier 的负值 |
| Hepta Neuron HCSNQ001 | 166 参数；8 cells、40 active bins、8 refractory age bins、10 logits | 最新固定 hepta-private-ci 源码与既有 qualification | 有显式状态质量、边界、refractory/reset 结构；与上述两图不具有逐权重同构关系 |
| fit53/derived projected belief head | 85→48→4，4324 个 F64 字；末层单输出为 48 权重+1 bias | R22 历史 capture/role manifest；原 gzip 的 ROG locator 与字节 SHA；terminal49 历史结果 | 是完整研究环境中解析状态/Belief/Continuation 的可编辑神经头；不等于 HCSN166，更不等于 ACT |

Laya 的 2379 个因子参数分解是：scorer.1 的 2×768 A 和 4×2 B 共 1544；scorer.3 的 1×768 A 和 1×1 B 共 769；ACT 的 1×64 A 和 2×1 B 共 66。有效编辑 mask 是 scorer.1 前 4 行、scorer.3 全行、ACT 两行前 64 列。不能把因子范数当成合并矩阵的范数预算。

Current100k 来源：`TrillionniumFoundation/heptatrader@ffec655e69c610e0c4af41c00e3565e84edeb940` 的 `research/weight_edit/RESULTS.md`、`LAYER_RESULTS.md`、`current100k_study.py`。本次通过 GitHub connector 独立读过。

## 2. Current100k 的经验下界：验证推导成立，但范围只有原 54 行

设原 54 个归一化向量组成 X，美元预测是 p=100Xw+b，C 为去均值投影。源码使用总体标准差，即除以 n，而不是 n−1。任意斜率范数 ||w||₂≤r 满足

\[
\sigma_p=\frac{\|Cp\|_2}{\sqrt n}
\le\frac{100r\|CX\|_2}{\sqrt n}=B.
\]

因为去均值投影是压缩映射且反三角不等式成立，

\[
\operatorname{RMSE}(y,p)
\ge\frac{\|C(y-p)\|_2}{\sqrt n}
\ge\sigma_y-\sigma_p\ge\sigma_y-B.
\]

令 a 为预测的经验均值。逐点三角不等式、常数预测的中位数最优性以及 L1≤L2 给出

\[
\operatorname{MAE}(y,p)
\ge\operatorname{mean}|y-a|-\operatorname{mean}|p-a|
\ge\min_c\operatorname{mean}|y-c|-\sigma_p.
\]

因此历史表中 σy=23.265109、B=0.354269、最佳常数 MAE=16.167994 导出 nominal 下界：

| 量 | 同 54 行的下界 |
|---|---:|
| RMSE | 22.910840 美元 |
| MAE | 15.813725 美元 |

偏置在这里自由变化，是对原联合 769 参数范数球的放松，所以该下界仍有效但不紧。它不要求最佳常数本身落在原范数球内。旧研究中 mean/median 常数头分别范数 0.125266/0.147760，超过 0.1，这不使上述下界失效。

显示数值只有六位小数。逐项采用最不利的半单位舍入后，0.1 球下可保守写为 RMSE≥22.910839、MAE≥15.813724。源码另允许 norm≤0.100001 的数值容差，按该较大球保守缩放后的显示界是 22.910835457305 与 15.813720457305。原 FP32 点积的逐操作误差没有重建；若要把实数仿射界升级为全部物理 FP32 执行的严格界，还须加入误差包络。

本次 `verify_current100k_bounds.py` 使用 Decimal 重算上述算术，结果在 `current100k_bound_results.json`。没有取得那份原 54×768 特征原字节并重算奇异值，因此不能把这叫本次实际特征复现，更不能外推未来市场。

历史质量比较也不支持“直接编辑已优于充分训练”：受限解析解 MAE/RMSE=16.345895/23.223326，与同一头足够步数 SGD 的 16.345895/23.223326 相同到显示精度。可以确认的是原狭窄头/表示/范数合同限制了输出幅度；不能由此断言目标全部可预测，或单改某层必然改善外部收益。

## 3. 本次直接核验的真实 ACT 原件

只读原件位置：

- `/workspace/scratch/ef7f2d66edc9/wsp-r22-neuron/private/act_capture/act_snapshot_4.npz`：747600 B，SHA-256 `5e33dafd52c752865bfbee8c49cf90da2f6d3f9a9e907a959dfe8f1d03e53ce3`。
- `/workspace/scratch/ef7f2d66edc9/wsp-r22-neuron/private/source_act_capture/source_act_snapshot_4.npz`：757949 B，SHA-256 `1b1e62af65cbc5f050278ecd9a624b3e676d89c1314ffd8009e1697b9185b73c`。

本次 `diagnose_actual_act.py` 用 `allow_pickle=False` 读取，逐数组检查 dtype、shape、C 序字节 SHA 与有限性，共 60 数组。source receipt 还与公开 `ACTUAL_MANIFEST.json` 的 bytes/SHA 对齐。所有父因子与两份捕获间原始字节一致。

用真实 base、source B@A 的 F32 乘法与独立加法重构 ACT 完整 2×256 合并矩阵，SHA 为 `00b394aa141ee1855fe604116181a788ab18e44690ddf83bf676db83b164e3b0`，逐字节匹配旧 Torch capture；完整 parent 为 `1c6eb4f79ccd9167befead4ee916584039d2a58d9551c4965eb01c815d7baff3`。前 64 列外均未变化。由完整父矩阵原字节计算精确平方范数，与旧 profile 的 2^-298 整数记录完全相等。

全部追加输入的 SHA-256 也已绑定：

| 输入 | SHA-256 |
|---|---|
| parent ACTUAL_RESULT.json | `4b6cfbbe6d53cb444875c9d0d09e22315a16d45446a9d62e5b542bbc6bb5ee68` |
| source ACTUAL_RESULT.json | `173d7b63b5f72a1401cd1d1d3954f73202468c27c6e6687991c4232e8b8e0203` |
| source ACTUAL_MANIFEST.json | `0b8cc6eb01d1f7202e4ef106f1c3c6ad877a047cbea0cc3b7fe87815c5311cfd` |
| NORM_REFERENCE.json | `15c6deef8b330261e7c0267fe94c94c00d23b705b8db7931b0dae30918dd0747` |
| INFERENCE_LOCK.json | `c723e39bd07423686c3e1ae2b5c0ce03a7decab925839c7bdffcd07c55cb9b81` |
| 本次诊断源码 | `7fbba350d65bbed08bffe32e33b798d149924baa3ce91f093c2e2ed73bc1a29f` |
| 发布复算结果 JSON | `81abbcf774b953bd50b1f1fcd6f389b65425515d2e5cd6022f28365644f5b848` |

NPZ 的两份 SHA 已在上文列出。`ACT_AUDIT_INPUT_PINS.json` 另存机器可读的完整输入清单。最终版本补足冻结温度、source/parent identity、最后 bias 与 NPZ 角色的交叉核验，以及 parent 的 fixed-A 方向非零检查。发布前按仓库 Python 约定移除了 annotations future import 并重新执行；除代码 SHA 和运行时间外，所有科学结果逐项相同。

原件是旧 PRICE 训练的前四态。没有新标签，没有把四态当 ACT 温度总体，也没有新环境采样。本文所有新结论是对这四态与已声明编辑族的可达性诊断。

## 4. 新诊断：四态可分，但共享编辑的局部控制非常弱

令 H 为 source 的真实 ACT final input 的前 64 列，形状 4×64。用精确 Fraction 从 F32 dyadic 字节构造 HHᵀ，精确高斯消元证明 rank(H)=4。故这四态在该表示中没有完全相同的硬碰撞。

但 F64 SVD 诊断显示奇异值约为

\[
(4925.7814004,\ 9.1371863,\ 7.9757037,\ 1.7373595),
\]

条件数约 2835.21。任意两态 cosine 为 0.99998715–0.99999856。共同行为方向占主导，区分四态的方向很弱。这里不能把“接近共线”夸成完全缺失信息，但能量预算会限制沿这些弱方向作选择性修复。

固定 A 的 ACT rank1 因子族更窄。其 margin 增量只能为

\[
\Delta m=(\Delta B_0-\Delta B_1)\,HA^\top.
\]

本次精确检查四个 HAᵀ 均非零，所以保留任意另一态的 margin 就强制 ΔB₀−ΔB₁=0，四态 margin 全部不能改变。fixed-A 的 margin 映射精确 rank=1。若同时允许 A、B 变化，source 的 B₀−B₁ 非零，连续实数 Jacobian rank 恢复为 4；configured parent 的 B=0 时 A 的一阶导数为零，margin Jacobian 只有 rank1。这揭示了实际优化起点、因子冻结规则与可编辑电路之间的区别，不能把 safe fixed-A 子族的能力宣称为任意 LoRA 的能力。

### 4.1 保留三态完整 logits 的精确最小范数与区间

P 为完整 parent ACT 矩阵。只允许两行前 64 列变化，其他坐标/bias 固定。本文绑定的精确实数 per-layer 0.005 信赖球给出

\[
\|D\|_F^2\le R^2=\|P\|_F^2/40000,
\qquad R\approx0.004139206954690934.
\]

这里使用精确有理准入；仅靠旧训练器浮点 sum/div/sqrt 在边界可能额外接受的点没有被声明覆盖。放松 rank1 和全局预算，允许任意 2×64 D。较大集合的不可达结论也适用于原较小集合。这里并未建议取消原门。

对需要保护的三个状态 R，令 G=H_RH_Rᵀ，Y 为这三态 source 相对 parent 的两个精确实数 logits 改变量。满足保护约束的最小能量矩阵为

\[
D_0=Y^\top G^{-1}H_R,
\qquad e_0=\operatorname{tr}(Y^\top G^{-1}Y).
\]

对剩余待编辑状态 h，令 g=H_Rhᵀ，

\[
r^2=\|h\|^2-g^\top G^{-1}g,
\qquad
c=m_{parent}+g^\top G^{-1}(Y_{:,0}-Y_{:,1}).
\]

D₀ 与所有满足保护约束的附加扰动 Frobenius 正交。附加两行反向且沿 h 在 ker(H_R) 中的投影取值即可达到最大 margin，因此该放松族的精确实数可达区间是

\[
[c-\sqrt{2(R^2-e_0)r^2},\ c+\sqrt{2(R^2-e_0)r^2}].
\]

指定 margin m 的精确最小能量为

\[
e_{\min}(m)=e_0+\frac{(m-c)^2}{2r^2}.
\]

维度绑定是必要条件：本文先核验 source 与 parent 的另外 192 列及 bias 相同，所以 Y 可由选定 64 列的差完全解释。若这些固定部分不同，应先将其贡献移入约束右端。若 e₀>R²，可行域为空；若 r²=0，只能达到 c。本次四组都精确通过 e₀≤R²、r²>0 的检查。上述公式经过独立代理的纯代数复核；冻结 H 的前提仅适用于末层干预，不覆盖修改 PRICE、ACT 首层、表示或后续策略访问分布。

所有 G、Y、r²、e₀ 与比较均使用真实 F32 数的精确 Fraction。区间端点使用 80-bit 向上平方根；下表是该已向外包络的显示小数。

| 待编辑状态 | source 缓存 raw margin | 保留另外三态全部 logits 时，source margin 最大可增量的上界 | 单独增加 1 是否可达 |
|---|---:|---:|---|
| 0 | 2644.463134765625 | 0.0356388406654 | 精确不可达 |
| 1 | 2617.846923828125 | 0.0506543551381 | 精确不可达 |
| 2 | 2631.617919921875 | 0.0163115596505 | 精确不可达 |
| 3 | 2673.790893554688 | 0.0129060277601 | 精确不可达 |

表的缓存 margin 只帮助读者识别状态；严格比较的中心是合并矩阵与缓存 H 的精确实数 margin。两者存在微小执行舍入差异，结果 JSON 逐态保留残差，未拿缓存小数冒充精确中心。

这比旧“单态在全向量球下能否翻零”的结论更严格：它同时使用一个共享权重候选，保护另外三态的两个输出，而不是为每态单独挑不同修改。它表明：继续在同一窄 mask/预算中试更多 SGD 或随机直接编辑，都不能完成这一明确的选择性编辑要求。

### 4.2 与实际消费者阈值的关系

实际 source 的冻结温度为 T=2753449/1024，约 2688.915039。ACT 概率达到 5/6 才跨推荐门，对应 margin≥T log5，显示约 4327.641807。原 source 四态均远低于该门。

本次判断不依赖浮点 log：用正项 Taylor 及几何余项精确证明 exp(8/5)<5，故到达门至少需要 margin>T·8/5。将这个更低的必要门代入 e_min，已经超过原预算；保留三态时必要半径/现有半径的显示下界为约 45964.56、32756.65、100785.74、122843.93。数字大是因为要求其它三个输出完全保持，并非一般改进模型必需相同比例。放弃该保留要求时，原同半径仍不足到达 5/6 门，但不能据此宣称 ESCALATE 是错误行为。

本次未认证全部 unmerged Torch FP32 因子执行。F32 合并矩阵与 unmerged `base(h)+B(Ah)` 在全域不完全相同，任意 gauge 还可放大中间量。实数不可达证书须绑定声明的算术族；若用于生产 rejection，需要原 backend 的全域舍入合同或明确接受仅实数 surrogate 的诊断级别。

## 5. 为什么解析 NDU 正确仍可能没有端到端收益

本次又通过 GitHub 独立读取了固定实际源：

- [native.py](https://github.com/TrillionniumFoundation/heptatrader/blob/2b5d7ee927d9c2a08498dd2b9aca091ac9fa8f07/research/neuron_learning/laya_cell/native.py)，Git blob `cda71ffc685bdbb08d7fe0e6be59a54d16d955fd`。
- [resident_train.py](https://github.com/TrillionniumFoundation/heptatrader/blob/2b5d7ee927d9c2a08498dd2b9aca091ac9fa8f07/research/neuron_learning/laya_cell/resident_train.py)，Git blob `378da5fcf674bb8dd14764ea863eaf1de11525fe`。

训练最后调用 `native.predictive_utility(brier, rows, dataset_digest, objective_digest)`。该函数要求每项 loss 在 Brier 单位范围内，构造 instant_i=−loss_i/n，discount_i=exp(−Δt_i/3600000)，再送入原生 utility 操作。proposal 的更新规则标记为 `SUPERVISED_CE_PLUS_AUX_TEACHER_KL`，记录明确 `pnl_reward_used=False`。

所以不能说“没有接入 NDU”。真实缺口是此路径的效用语义仍然是 PRICE 预测评分：固定 PRICE、行、时钟及 objective 时，只改 ACT 不会改变该 native utility 请求。正确实现的 NDU 算子不会自动把 ACT 正确率、Call/Put 支付、First-Passage/Reset、Continuation Q 的价值变成 instant。若编辑的参数根本不流向实际接受指标，权重编辑再精准也可能无法兑现全局目标。

原 prospective evaluator 会记录 action_head_brier，但原 qualification 主门选择的 `candidate_brier` 仍是 PRICE Brier。应先明确编辑目标的消费者路径和效用单位，再选择参数族。改变阈值、温度或把开发分数当交易收益都不能修复这一语义缺口。

## 6. fit53 4324 参数图的原件线索与历史成果边界

R22 只读 manifest 记录的 original gzip 是：

`rog:/home/qian-qi/wsp28_native_margin_20261214_5177_v1/host_run_v1/research/fit53_historical/value_edit/inputs/fit_53_A.json.gz`

本轮主代理已经从 ROG 取得并核验原 gzip：162370 B，SHA-256 `f08c9cf21a819ab3b666447533caa3cfbc022a3da2da4ea11df07d8268513edd`。直接解压保留末尾换行的原字节为 384440 B、SHA `608e4f54ebf89d85f9778a26034144c6c7cc3f5f8e0b988cbcd9a5ac57dcb937`；去除该换行后为 384439 B、SHA `a8ee86a325ff01069177f33b3c7f617d5d2fa7135336779d99a261e43a1a3ea2`，与历史 manifest 的无换行口径一致。原始下载字节完整保留。该对象是研究 fit53 的冻结训练快照，不是 pocket4 当前 Laya 服务的在线权重。

本地 R22 最新终态证据 `terminal_weight_realization_v2_actual/public/RESULTS.json` 的 SHA 为 `1af2b35d3919e6abc43ee6a66f2d6311072ce23c7f2fec4ab92e1856cbb14f96`。它记录 projected_HEAD.f64 原件 34592 B、4324 words，SHA `5488f06d833e77d27792396e221fd374be38e2b990cbdf626e9b28fd2ccd2769`。历史 NEW49_ROW_BALL 改 49 words、保护 4275，64 个原 root replay 全通过既定 CVaR/负概率条件，equal-weight mean 改进约 0.00589072771447；原 bias-only 实现不匹配物理目标而被拒绝。

该成果是既有 15066 cached hidden、32 worlds×2 laws 的开发集 witness，没有新 encoder 前向、没有新 holdout，也没有生产采用。旁边 `FIXED_CHECKPOINT.json` 实际为零字节，绝不能用它冒充完整 checkpoint。旧 64 root gate 的通过不等于当前训练模型已修复、不等于新分布质量、更不等于全部神经网络全局最优。

## 7. 对原生 Weight-Space Programming 的具体含义

当前已有 affine 编译、语义 binding、参数保护与回滚接口；新增的最有用前置步骤是“目标是否被本编辑族控制”的可检验判定。每次 Agent 提案应冻结真实图、目标消费者、edit mask、retention、norm 球心/单位与 forward 算术，先算 reachable rank 与必要能量。不可达时返回可复查的证书及导致缺口的保护约束，不再用训练时长充当进展。

这些诊断只能决定在哪里值得做下一次干预。若要扩大表示/首层编辑族，必须重新做真实原图前向、目标效用绑定、独立完整 episode 评价，以及同预算训练对照。本文已经闭合的是真实字节关联、四图分离、54 行经验界推导、四态联合权重可达性和 ACT→当前 NDU 请求的语义缺口；没有宣称闭合新分布收益、所有 blocker 或持续二十小时工作。

## 8. 本次新增可复现文件

- `diagnose_actual_act.py`：读取原私有快照、校验 manifest/数组/合并矩阵、精确联合可达性。命令参数是原 `wsp-r22-neuron` 根与一个尚不存在的输出 JSON 路径。
- `actual_act_joint_controllability_results.json`：本次完整输入绑定后的执行结果；所有关键 norm/区间/能量保留 Fraction 分子分母。较早的无温度文件 pin 版本单独保留，不作为最终引用。
- `ACT_AUDIT_INPUT_PINS.json`：全部输入及结果身份，私有数组只列 SHA 与原始定位，不复制原权重。
- `verify_current100k_bounds.py` 与 `current100k_bound_results.json`：从原已发表六位汇总数计算 nominal/舍入/容差界，不冒充新特征测量。
- `frozen_head_diagnostics.py` 与 `verify_mechanisms.py`：通用数值诊断及先前本次完成的解析机制验证，详见主审计。

## 9. 基于真实图的最小修复顺序与可执行下一步

1. **先将实时训练源与四条图分开。** 主代理已继续取得 pocket4 的实时服务状态并读取当前 checkpoint；本文不将此前远端超时写成最终访问结论。将新原件的 graph、adapter、base、objective、mask、norm center 与本文历史 `94a8…/52adec…` 做身份对照。不同源不能沿用本次四态数值，需捕获新源的真实 hidden 再重算；不能改掉旧输入 SHA 让校验通过。

2. **让编辑目标实际流向接受指标。** 对当前 PRICE predictive NDU、ACT 分类成本和真正的交易/解析策略 NDU 分别使用明确的 objective ID。保持原消费者阈值，先给 evaluator 增加一个可检查的依赖记录：哪些参数改变哪些 action、哪些 action 改变哪些原始 outcome/instant。单改 ACT、固定 PRICE 时旧 predictive NDU 应严格不变，这可作为应有的语义控制组；不能把它视为编辑器失败。

3. **在任何优化前执行可达性拒绝。** 对冻结图上的实际干预目标与保护状态，用本文公式计算最小能量。若明确超出所声明球，返回 `EDIT_FAMILY_UNREACHABLE` 与精确证明。当前四态的单态+1只是一个可复查 probe，不等同于业务目标；实际目标应来自已冻结的价值差/动作门，而非挑容易达到的 margin。只有通过这层的候选才进入实际 dtype 原 forward。

4. **对状态缺陷扩大正确的编辑范围。** fit53 的历史终端49词是最小可行的解析目标→物理权重接口，应在新原件与完整 forward 上复验；若端点状态相同但 event history 不同，先补足 First-Passage/Reset 的联合状态，不能让 readout 拟合互相矛盾的标签。ACT 若要作新的首层/表示归一化干预，须另建明确参数族与保留约束，旧末层证明不自动授权或验证该方案。温度、阈值、风险定义不能随候选改变以制造分数提升。

5. **在同一目标、同一 mask 下比较可实施编辑与训练。** 原始无编辑、no-op/rollback、解析编辑、同 norm/rank 的随机控制、SGD/Adam 是最小必要组。固定数据与初始 checkpoint；记录原 dtype 实际差异、完整接受指标和总成本。原 Current100k 的解析解与充分 SGD 已显示相同质量，本次不将其重述为直接编辑胜出。

6. **最后才把开发 witness 升级为质量结论。** 候选冻结后取未被候选选择读取的完整 episode，使用主代理/runtime 的配对验证门，确认独立性及效用有界条件。若目标是 recursive/tail-sensitive NDU，应由原 episode 目标生成最终 utility，不能把某一层的条件均值或旧32 worlds的均值当替代物。新 encoder/rollout 的重工作优先使用用户指定的 Colab/Kaggle；本文精确 CPU 诊断不到一秒，不需要GPU。

建议将本文与脚本、最终发布结果、输入 pins 作为新目录加入 `hepta-private-ci/qualification/wsp_checkpoint_graph_audit_20261217_77ebb/neuron_act_audit/`。原历史 snapshot、原 R22 qualification 与私有 NPZ 不覆盖、不复制到公共仓；主代理统一提交 GitHub。
