# 固定 48 维 readout 的边际、质量与关联消融

## 当前状态与问题

本包是**未执行的源码方案**。它复用已执行 PRED v4 的 32 个独立 seed-pair、64 条镜像流、每流 64 个观察，以及原 HCSN / EWMA 的六个固定 2×48 F32 字段，检验“较好的 Belief 是否经过旧 readout 变成较好的动作和完整终点收益”。本次准备没有读取数值数组、运行滤波器、生成样本、拟合权重或发起 H 作业。

这不是新盲测：PRED v4 两族结果已被观察，方案形成于其后。镜像不能算成独立样本。旧 48 维研究字段、PRED 连续参数状态、Pocket Laya / LoRA 真实 adapter 是三个不同参数空间；本包只在前两者之间做明确的研究接口，不宣称 Pocket 已接入。

本轮不编辑字段、校准、选阈值或训练。核心对照固定原特征与权重，仅改变 posterior 的组成，以决定后续应修状态接线、head，还是补价值目标。逐文件原件身份见 SOURCE_BINDINGS.json，预算与执行阻断见 PROTOCOL_DRAFT.json。

## 1. 实际消费接口

原 ObservationBank 的 old24 是 fast / slow 两个 cell 的四个 boundary / ready 差值，展开为四个一次项和二十个三次项。第 64 个观察之后，原 terminal(ablate=False) 还会对两个 cell 各做一次零输入推进；Bayes 不再更新。新 kernel 保留这个约定。

posterior24 已来自 CLOCK.UnknownBayesBank 的 log_weights / log_odds，包含参数假设的后验质量。因此不能把问题说成“根本没有 regime posterior”。原网格为 binary64 P=(.6,.75,.9)、H=(0,.02,.1,.3)，p-major/h-minor，每个假设先 plus 后 minus。它不是 PRED 的 F32 RegimeBelief rho0 / rho1/128；后者的参数重抽也不等于 First-Passage / Reset 价值控制。

六字段均为不可写 (2,48) little-endian F32，每个 96 词 / 384 B：

| 角色 | HCSN | EWMA |
|---|---|---|
| parent | hcsn_parent | ewma_parent |
| mixed-sign 对照 | hcsn_mixed_sign_control | ewma_mixed_sign_control |
| nonnegative 主字段 | hcsn_nonnegative_residual | ewma_nonnegative_residual |

原主字段的 old24 列也含已有合格改动。主字段对 parent 因而是旧候选整体对照，不能把不同字段的全部差异归于新 posterior。表示归因使用**同一字段内**的五设计。

消费路径仍是原 contract.score：两个 F64 行 dot 后作差。精确有理计算只解释单个实际输出的误差，不替换 NumPy 路径。Stem.loads 还绑定 NumPy 版本、机器/字节序和五个源文件内容；reference/ 只是阅读原件，不是可直接派发的模块布局。

## 2. 五个固定设计

令原 joint 为 qO，总质量 tO；Gaussian 分格 joint 为 qG，总质量 tG。保存 F64 的精确和未必等于 1。四个派生目标先用 Fraction 定义为总质量**精确等于 tO**，各坐标只舍入一次到 F64；原 qO 保持原字。

| 设计 | 定义 | 所隔离的变化 |
|---|---|---|
| ORIGINAL_JOINT | 原 qO | 基准 |
| ORIGINAL_INDEPENDENT | 原假设质量 × 原符号边际 | 删除原关联 |
| GAUSSIAN_MARGINAL_ONLY | 原假设质量 × Gaussian 符号边际 | 只换符号边际 |
| GAUSSIAN_INDEPENDENT | Gaussian 假设质量 × Gaussian 符号边际 | 再换假设质量 |
| GAUSSIAN_JOINT_PUSHFORWARD | 完整 Gaussian joint 分格、缩放到 tO | 恢复 Gaussian 关联 |

输入必须是全部 **2178** 个保存状态值：负符号块、正符号块，每块 33×33 p/h 节点。按原合格节点字面值，以精确有理距离选最近的旧 binary64 P/H 中心，中点选较低索引。映射不依赖 family、真 p/h、标签或结果。

输出只是“Gaussian 节点 joint 的固定分格聚合”，不是原十二个 HMM 动力学下的 posterior。同格内仍有不同参数，聚合也未必保留未来 forecast。不能把 Gaussian 均值/协方差摘要 reshape 为 24 概率。本轮只读已保存 T64 全 joint，不重算 Gaussian / direct，不延伸到 T128。

## 3. 当前 Z 不预设需要 joint

当前二元 Z 的 Bayes 0–1 决策只取决于 q(Z)；proper score 的最优报告也是该边际。因此不能预设完整 joint 是改善当前分类的必要表示。这里两套近似模型的边际也不等于已证明的真实条件概率。

原 nonnegative 主字段的 posterior 有效系数为每对 (+a_h,−a_h)，a_h≥0。令 r=q/t、w_h=r(h,+)+r(h,−)、m=E_r[Z]，理想 posterior 项精确为：

\[
t\left[m\sum_h a_hw_h+
\sum_h a_h\{r(h,+)-r(h,-)-w_hm\}\right].
\]

第二项是该固定 head 对关联的响应。若 a_h 全相等，该项严格为零。源码从实际 F32 行差提取 a_h，验证成对非负关系；不会预设实际 a_h 是否相等。完整 joint 相对独立积的动作差异，只能说明 head 响应关联；改善与否仍须评价。它不证明信息论上的 joint 必要性，更不是价值优化。

未来观察预测可涉及 E[(2p−1)(1−2h)Z]，停止、Reset、Continuation Q 还需动作/奖励/终点/信息集。分格 joint 也未必保留这些任务所需的量。详细证明与量词见 ATTRIBUTION_MATH_ZH.md。

## 4. 数据角色和时间

原 INPUTS.json 混合 observations / latent_truth。准备器会解析 4096 个已暴露观察整数和 4096 个已暴露 latent 整数，不能宣称未读标签。只把观察序列传给 prediction_panel，把 64 个终点标签传给评价角色。正式 owner 必须先封存全部 64 条预测，再授予评价输入；调用者自报 label_access=false 不是权限证明。

二元观察嵌入 x=(observation,0,…,0)。Core 运行前，两个原 input_projection 的第 1…31 列须逐值为零，否则失败。这是新的固定输入约定，不冒称恢复原随机 numeric32 distractors 原字，也不签所有浮点后端的等价证明。五设计共享同一实际 old24。

各 family 保留 16 个 pair，镜像顺序 +1/−1。不重选 seed、丢弃失败流或扩充长度。已经看过的这批数据仍是探索诊断。

## 5. 动作与完整收益的有限连接

原 head 的 score 不是概率。只有原 joint / Gaussian joint 的规范化符号边际计算终点 Brier 与 NLL：Brier 用精确有理数；NLL 用概率一次 F64 舍入后的 math.log。保留这个新口径，不称其与旧 PRED 的两个 F64 输出归一化指标原字相同。

动作仍为 score>0 取 +1，否则 −1。一个真正闭合、但很有限的完整收益目标是 G=1{终点动作=Z64}：固定终点、动作不改 law、没有其他收益/费用。输出经验 E[G]、E[G²]、Var(G) 和符号接口

\[
F(\beta,\Delta)=m-\beta\Delta\left(\sqrt{1+\operatorname{Var}(G)/\Delta}-1\right).
\]

不选择 β/Δ、不数值计算 NDU、不把经验矩当总体矩。这建立 synthetic 终点动作到完整 payoff 的边，仍没有费用齐全的金融收益、停止/Reset、Continuation Q 或生产采用边。

仅列每个 family 的全部 16 个 pair 差值、repairs / regressions 和描述性均值。不新 bootstrap、置信区间或显著性实验；所有正负方向都保留。当前分类、观察预测和终点表现必须分开。

## 6. 给 planner 的有限判据

固定 old24、固定字段行差 c 与非负 q 的总质量 t，理想 score 区间为

\[
[b+t\min_j c_j,\ b+t\max_j c_j].
\]

b 是 old24 项；主字段成对非负时为 [b−t max a,b+t max a]。源码返回 FIXED_HEAD_IDEAL_POSTERIOR_SIMPLEX、whole_weight_domain=false、actual_float_uniform_error_bound_present=false。

区间若完全同号，只能排除**理想固定 head**下 posterior 替换的某类动作。不能排除所有合法权重编辑，不能否决 Brier 改善，也不能用单点 readout error 代替全域浮点误差界。未排除只叫 NOT_RULED_OUT，不叫可实现。

## 7. 成本与执行前提

以下是**成功方案的计划数量**，本次实际科学调用全部为 0：

| 阶段 | 数量 / 口径 |
|---|---:|
| 旧 trace 完整 frame 哈希/元数据检查 | 8320；仅复制 64 个 Gaussian T64 frame |
| 新解码 Gaussian 状态 | 139392 个 F64，1115136 B 有效负载 |
| 原 rule reader | 2 次，132 个节点/权重 F64 字面值 |
| 原 cell initial / step | 128 / 8320 |
| 原假设 bank 更新 | 4096 次；49152 个假设更新为成功控制流推导 |
| 原 2×48 score | 1920 次；3840 个逻辑 F64 行 dot |
| 单点 readout error / 固定-head 区间 / 关联恒等式 | 1920 / 384 / 640 |
| 终点 payoff / proper-score 行 | 2112 / 128 |
| 新 Gaussian / direct step、RNG、拟合、权重更新 | 全部 0 |

保留 entered / completed / raised，失败不补齐成功计划计数；不声称穷尽 NumPy / Fraction 的全部标量操作。导入/依赖、两个 Core archive、三个 field archive（共八数组，六角色使用）、准备、计算、评价和最终封存成本分开。新 kernel 的无 RNG 不能免除正式 owner 对完整依赖导入/setup 的实际计账。旧 Gaussian 全状态成本单列，不因复用抹成零。

优先正常 HeptaRuntime Colab：只传 64 个完整终点 joint、两份约 1.7 MB 原规则及小源/字段，不上传两个大 trace。建议自限单文件 4 MiB、总输入/输出各 8 MiB，1 CPU、512 MiB，58 秒工作 / 60 秒 worker 总墙钟 / 90 秒 outer；必须由当前正式 profile 接纳。原 Stem 绑定 NumPy 2.3.5。正常云无法满足时记录具体不匹配，使用新绑定的既有 ROG CPU，不改 profile 或冒称环境相同。

正式执行仍缺：

1. 原 PRED 完整结果/输入/trace/model-id 的 actual SHA custody。
2. 原规则、六 field 所在的三 archive/admission/evidence、两个 Core archive 与完整可导入源布局。
3. 实际 runtime、一次性 owner/supervisor、绝对 deadline、失败回收、总包上限及权威外部终态。
4. 完整输入/源码 freeze、物化读回与独立最终准入。

代码里的调用者参数与布尔字段不是这些权限的替代品。本包不创建作业，不授予科学许可。

## 文件导览

- PROTOCOL_DRAFT.json：目标、五设计、数量和阻断。
- ATTRIBUTION_MATH_ZH.md：规范化分解与可辨识边界。
- source/prepare_role_split.py：原混合数据的角色拆分。
- source/select_terminal_frames.py：完整 trace custody、仅复制 terminal frame。
- source/load_selected_gaussian.py：原 rule / 完整 selected frame 读取，无 actor 重建。
- source/representation_lifts.py：五设计、精确分解与 error bound。
- source/prediction_panel.py：保留原 cell / bank / terminal / score 的科学 kernel。
- source/evaluate_terminal.py：预测封存后的终点描述性评价。
- reference/：固定原件阅读快照，非已资格可运行布局。

## 本次准备的失败记录

文档准备期间两次元数据写法报错：一次文件写入后 V8 缺少 TextEncoder；一次同一 apply_patch 中对相同文件同时 Delete/Add 被拒绝。随后仅修正文档写入方式，原源码/数据未运行。一次长文调用在 dispatch 前被消息中止，未产生执行。本包的本地静态检查与 Git 读回另存，不把这些元数据操作当科学测试。
