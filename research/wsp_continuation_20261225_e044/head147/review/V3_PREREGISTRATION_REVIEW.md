# Original E6 head147 v3：独立预注册与实现审查

审查日期：2026-12-25。审查对象是执行前的 v3 源码及 host freeze 脚本；文件身份见 `V3_STATIC_REVIEW.json`。本审查没有进行新的拟合、Actor 前向、世界采样或测试集分析，也没有修改候选、实验源码或科学参数。

## 审查结论

当前实现具备一个可复核的原始参数编辑实验合同：Direct 和 Adam 在相同的 147 个已有参数、相同二次统计量和相同信任球内产生请求增量；增量经过实际 F64 加法写入 checkpoint；选择与外评都重新运行原 `NumpyPolicy.predict`；保存后参数的精确变化独立获得代理目标证书。候选选择、完整原模型物化、测试随机性创建和失败恢复的先后顺序明确。

未发现需要阻止源码封存的数学或功能错误。本结论是源码审查结果，不是运行成功、真实收益提升或生产准入结论。CPU、内存、文件和 wall 限额必须由实际 runner 强制执行；把限额写入协议本身不构成执行证据。

## 固定的科学设计

| 项目 | 执行前固定内容 |
|---|---|
| 修改参数 | 原 `w2[:3,:48]` 与 `b2[:3]`，共 147 个 F64 坐标 |
| 不变对象 | 原 encoder、terminal decoder、mask、其余 4,177 个网络字及受保护字段 |
| Direct / Adam 支持域 | 相同 147 维、相同 Gram/RHS/constant、ridge 和半径 |
| 影子价格 | `0, 1/64, 1/16, 1/4`，固定有限菜单 |
| 缩放菜单 | `0.25, 0.5, 1.0`，仅使用 selection 选取 |
| Adam | 每价格 4,096 步，冻结二次目标的梯度；encoder 梯度为零 |
| 独立样本 | 新 32 train、16 selection、64 test 世界，允许 IID 自然重复 |
| 主比较 | 预先选择的 Direct 与预先选择的 Adam |
| 选择规则 | learned law 下均值、混合 CVaR、调用数都不劣于 E6，再要求严格 J 提高；否则 E6 |
| 外评 | 同一新世界上 learned 与 independent 两套 law，完整 PMF 和配对统计 |
| 后测行为 | 仅按预注册门拒绝并恢复研究暂存文件；不重新选参数 |

新的 train 和 selection seed 在 freeze 时生成。test seed 只在已核验 seal 和完整模型物化收据后生成。既有 v1/v2 测试结果不被重新用作 v3 的参数选择数据。新随机采样不等于声称与全部历史世界不重合。

## 数学与数值合同

### 1. Teacher 的动作域和分数锚点

每个状态先依据原始 F64 terminal 分数、原 mask 和最低索引破平局规则选择固定 terminal `t`，锚点 `m` 是这个真实机器分数。Teacher 只可选择 `t` 或合法 continuation；`U_t` 用声明的 learned law 和风险效用计算。目标为

\[
y_a=m+\frac{E[V_\lambda(s')\mid a]-U_t}{A},\qquad A>0.
\]

所有当前动作含相同调用价 `0.01 + λ`，所以它在当前动作比较中抵消，未来调用价留在 V 中。各 continuation 使用同一个 A，才能保持排序。实现逐状态核验精确 argmax，并验证 teacher 的根值等于原价 support 减去 `λ × calls`；随 λ 增大，最优 teacher 调用数非增。这个单调性不被扩展声称到拟合后的共享线性头。

该 teacher 是有固定 terminal 限制的状态级 oracle，不能保证在 147 维共享参数中可实现。特别地，三个 terminal 合法而机器概率不为 0.5 时，至少一个 SUBMIT 分数严格为正；任何仅修改 continuation 的方案都不能令 STOP 成为最大分数动作。这个参数域限制不会被更精确的二次求解解除。

### 2. 请求增量与实际变化分别认证

实现区分

\[
\delta_i\quad\text{与}\quad\Delta_i=F(w'_i)-F(w_i),\qquad w'_i=\mathrm{fl}(w_i+\delta_i).
\]

`actual_certificate.py` 始终把 Δ 保持为 Fraction；没有先进行 F64 减法，也没有在证书入口把 Δ 转回 F64。实际球约束用 `sum Δ_i²` 检查。Direct 和 Adam 都保留 planned certificate 与 realized certificate，并与相同有效下界比较。

对冻结 F64 二次统计量提升后的精确实数问题，若 `G ⪰ mI`、μ≥0，残差 `r=(G+μI)x−b` 给出

\[
f^*\ge f(x)+\mu(\|x\|^2-R^2)-\frac{\|r\|^2}{m+\mu}.
\]

源码中的 exact LDL 认证 m，后续计算保持有理数。取两个有效下界的最大值仍是有效下界。因此共同下界比较是合法的；它不要求 Adam 达到 KKT 条件。

这个证书覆盖所声明的冻结二次代理目标。它不证明原 Actor 浮点排序最优，也不证明全局 NDU 目标最优。即使 Δ=δ，重跑矩阵乘加仍可能不同于“旧输出加残差”；独立功能 fixture 已展示这种差异。

### 3. 真实 Actor 和缓存边界

候选通过保存后的 JSON/gzip 重新构造原 `NumpyPolicy`。每个实际物理状态执行原 `predict`，重新计算原网络及 decoder；没有用 `old_output + delta × features` 替代。

缓存只保留受保护的 representation。每个 checkpoint/world 的首、中、末状态另执行未缓存的原 `predict`，逐字比较 q、belief、mass、bank、logit。所有物理状态的 terminal words 与基线一致，E6 全分数还与准备阶段逐字一致。只有完整 checkpoint 字节身份相同的候选才复用动作数组，且 E6 被强制先评价。

固定 E6 的 `w1[:,3] == 0` 是显式前提：沿用物理状态动作到费用增广节点时，不能悄悄把任意新 encoder 当成同一接口。本实验没有放宽这个模型域。

## 四个阶段的隔离

| 阶段 | 输入和允许操作 | 必须留下的证据 |
|---|---|---|
| fit | 仅无 nominal evaluation law 的 learner checkpoint；新 train；同 Gram 下比较 Direct 与 Adam | 精确球、planned/realized 证书、候选和请求增量身份、运行时、完整成本 |
| select / seal | 只用新 selection；原 Actor 评价固定价格与缩放菜单 | 所有选择门、选择指标、冻结候选、源码和运行时身份 |
| full materialize | seal 后才提供完整原 checkpoint；把同一个已封存请求增量写回原文件 | learner/full 保存147字一致、受保护内容 canonical 一致、旧训练 fixture 的原 Actor 一致、完整 gzip 零编辑身份 |
| evaluate / statistics | 核验 seal 和物化收据后创建 test seed；加载独立 law；评价已冻结候选 | 全部 raw 和 selected 结果、完整 PMF、配对统计、有限样本门和恢复收据 |

完整原模型与剥离模型的对应使用 canonical bytes 比较；这能区分 `+0.0` 与 `-0.0`，不会依赖 Python 字典数值相等。物化时保存147字和真实 Actor 的对应都另作核验。零编辑恢复完整原 gzip，而不是一个语义相同但重压缩的文件。

## 恢复、统计与资源

研究暂存副本在任一 law 的均值、风险或调用门失败时，从双向身份核验通过的 before bytes 恢复，通过临时文件、fsync 和原子替换写回，并核验完整 gzip 相等。不可变候选工件和原测试指标继续保存。恢复后的 E6 不能在同一测试上被包装成一个新独立选择的改善结果。

统计以整世界的条件 PMF 为配对重采样单位，所有候选共享同一组 bootstrap 权重；每次先混合再重新计算 CVaR。mean 与 calls 的 Hoeffding 区间使用配对差范围宽度 8 和 12。报告明确是固定候选的 pointwise 近似百分位区间，没有宣称同时多比较优越性。

源码 zip 的文件集合和每个文件身份都需匹配协议。阶段间输入 bundle 逐包核验身份，解包拒绝路径穿越、重复和覆写，并限制条目数和解压大小。输出拆成 core 与 checkpoint 两个不超过 4 MiB 的包；完整模型、暂存和 before 工件进入 checkpoint 包，避免单包容量问题改变科学方案。

Host 协议声明单阶段 CPU soft/hard 45/46 秒、wall 60 秒、AS 1 GiB、单文件 4 MiB。Python entry 本身不调用 `setrlimit`；实际强制效果须由 official runner 或明确记录的等价执行外壳证明。若资源上限中止实验，应记录阶段未完成；不能把未完成阶段当作效果结果。

## 尚待实际执行验证的事项

本次静审不替代阶段收据。完成后仍需核对：冻结协议和源码是否与审查快照一致；环境与来源是否真实记录；四阶段是否各自成功；实际保存 Δ 是否在球内；真实候选是否改变动作和质量；selected 是否被选择门回退；测试后是否正确保存候选证据并恢复暂存。任何质量结论都应同时报告 Direct 与 Adam 的实际端到端结果，而非仅比较求解时间或代理 gap。

## 后续阶段包构建器复核

另审 `build_head147_v3_next.py`，文件身份和冻结协议身份见 `V3_PACKET_BUILDER_REVIEW.json`。冻结的 19 份科学源码与本次静审快照完全一致。

构建器核验上阶段已完成、phase 正确、core/checkpoint 两包字节身份、执行 entry 身份，以及 core 内协议与冻结协议完全一致。三种推进分别绑定 `FIT_COMPLETE.json → fit_sha256`、`CANDIDATES_SEALED.json → seal_sha256`、`FULL_MATERIALIZATION.json → materialization_sha256`；evaluate 还重查先前 seal 的身份。因此 phase 标签不会代替阶段结果的实际绑定。

完整原 checkpoint 仅被加入 materialize 的输入，加入前先核验原文件身份；select 的输入不含它。构建器使用 exclusive 新目录，保存所有上传文件身份，逐输入限制 4 MiB、总输入限制 8 MiB；它不解包执行或创建科学样本。后续 runtime 对输入包、源码和阶段收据再次验收。未发现包构建阻塞，无需修改冻结科学源码。
