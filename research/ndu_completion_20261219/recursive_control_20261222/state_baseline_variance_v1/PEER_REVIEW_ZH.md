# NDU 状态 baseline：独立数学与源码审阅

## 结论和读取范围

冻结原包：`312fb226a39c7110a36e43c2a4c43d14b98d5939`，25151 B，SHA256 `66dc42fbcd0d3fa10ee5acca06edd922aa0f3422928982d714f7b108bd427898`。本次一次完整读取、逐字核两成员：
- PROOF_ZH.md：7962 B，`6e841b8a53f44cbdbdb60fc1bfc9b037cc5215b793e4cc67e6a4da91eb3a80b2`，125 行。
- REFERENCE_AND_TRAIN.js：15814 B，`d820bb58d8e74df67216e34a5b691415b245967dd9e417fa5768e06f4ea68f87`，260 行。

只做全文静态和代数审阅；没有调用 study、RNG、训练、数值 fixture、H、Rust 或旧参考入口，没有更改源码、参数、种子或预算。源包的 syntax-only 通过不是本次执行；Root 告知的派发前拼接语法错误不算科学运行失败。

在固定可微策略/局部无切换范围内，未发现正常域数学阻断。最优 baseline 保留 path-gradient 项，源码保留正确 L/H 相关项、A 组独立和过去批次拟合。首次运行前建议同一 V2 修订固定策略适用域、失败 complete 赋值顺序、每条 geometric 的帽名称；另将空摘要显式记 null。没有建议新实验、调参或重跑旧参考。

## 1. 无偏性与最优标量

固定节点、参数和过去数据后，令 S 为当前联合分支得分，B=G+YS，e=∇E。E[S]=0，c 在当前采样前固定，(L,H) 与整个 (S,G,Y) 组独立，则
`E[L(B-cS)+He]=E[L]E[B]+E[H]e`。
c 可以依赖 θ 和过去数据，但不再添加 ∇c。此处是在每个固定 θ 处减均值为零的向量控制变量，不是对一个包含可训练 baseline 的随机目标再做自动微分。

完整二阶矩为
`E||L(B-cS)+He||² = E[L²]E||B-cS||² + 2E[LH]E[B]·e + E[H²]||e||²`。
后两项与 c 无关，故 a=E||S||²>0 时 c*=E[S·B]/a；其中 E[S·G] 必须保留。a=0 时 S=0 几乎处处，baseline 不影响估计器。

c∈[-4,0] 时，最优解为该区间投影；原文在 c* 位于区间外时保留了额外交叉项，正确。Y,c∈[-4,0] 给 |Y-c|≤4，所以原幅度界在相同 b≥0、T≥0、有限深度等前件下保持。局部方差降低并不自动降低最坏幅度界。

给定同一个后继 J=j，G/Y 独立时，B_c 二阶矩为
`Σ p_j [G2_j + 2(V_j-c) S_j·G_j + (Y2_j-2cV_j+c²)||S_j||²]`。
原式保留了 G2 而不是平方均值。独立性须条件于同 J 和已经固定的过去数据；不能给 G/Y 分别抽不同 J，也不能复用会破坏 L/H 与 A 组独立性的随机子树。原文的叶到根改进只对所列固定价值采样器与条件独立估计器类成立，不是所有训练系统的全局最优。

## 2. 固定策略与 hard max 的最小补文

建议开头加入：

> 本稿评价预先固定的合法可微策略，或所选动作在当前参数邻域保持不变的策略分支。若行为策略采用平滑随机化，动作概率必须并入同一联合 pθ 并计入其导数。逐节点硬 max 的最优值在动作切换/并列点不直接主张普通梯度存在；本稿不通过这种 argmax 反传。下文标量模型是平滑两分支期望再经过 Riccati flow，网格投影属于优化器更新。

这不改变五个精确点或训练参数。当前源码没有通过 Bellman hard max 求梯度：全网格 max 仅作报告用 optimum 枚举，参数投影发生在 batch 之后。

## 3. 负二项核和精确例子的独立代数核

令 U=(Y+4)/4，μ=E[U]，q=E[U²]，p=1/E，r=1-p，N 为两条几何长度之和减二，T(x)=p²/(1-rx)²。
源码对应 L=E∏U_i、H=-4(∏U_i)U_1(1-U_2)，两个额外 U 与共享乘积独立，A 组也独立。L/H 共用 N 和乘积，因此相关，原源码保留 LH 项正确。

逐式核得：
- E[L]=E T(μ)，E[H]=-4μ(1-μ)T(μ)；
- E[L²]=1/(1-rq)²；
- E[H²]=16q(1-2μ+q)T(q)；
- E[LH]=-4Eμ(1-μ)T(q)。

固定 N=1 的四个分支索引分别用于共享乘积、H 的两个额外 U、A 组。16 个联合权重与 conditional 公式一致；五个参数点和边界投影检查不调用旧 suite。

θ=1/2 时：
`μ=1/2, q=17/64, E[L]=24/25, E[H]=-16/25`，
`E[L²]=36864/30625, E[LH]=-24576/30625, E[H²]=18496/30625`。
B 的均值是 1，真实完整梯度是 4/5。三种 B² 为 26、2、1，方差相应为
`927732/30625, 42996/30625, 6132/30625`，与原文一致。

同样本拟合 c=B/S 使 B_c=0，此时估计均值为 -4/25，而相对于真梯度 4/5 的偏差是 -24/25。原 PROOF 第108行和 same_sample_fitted_mean 字段写的是“均值”，正确；摘要中勿把 -4/25 当偏差本身。

本例还可代数推出 c*=4θ²-5θ-1。在冻结 θ∈[1/4,3/4] 内均落在 [-4,0]，两分支的 B_c 都等于 3-4θ。这是该一维两原子结构的特殊消差，不是一般多模态 baseline 的结论。以上是手推核对，未运行任何新入口。

## 4. 冻结训练及实现接合

固定 index=256…768、分母1024、初值512、80更新、batch32、学习率0.03、过去衰减0.9。六方法和16种子全部固定，无结果驱动选择。exact_gradient 每步调用一次两分支 oracle，另五方法每步32个随机样本。全完成时计划有204800个随机梯度样本及1280次 exact-gradient 更新；这是从循环界推导的计划量，不是实际计数。

每个 batch 内 θ 固定。complete_past_fitted 先读取旧 baseline，完成本 batch 后才将当前 ΣsB、Σs² 加入历史。没有当前样本代回当前样本的泄漏。过去不同 θ 的数据可令拟合 baseline 不等于当前 c*；但任何由过去固定且有界的 c 仍保持条件无偏性，不能据 past-only 推出其方差一定更低。

oracle 正确使用
`m=-3+3θ-2θ², m'=3-4θ, E=11/8+θ/4, E'=1/4`，
`J=4Em/[4-(E-1)m]`。
gradient 第一项是 F_m m'，第二项是 F_E/4。omitted_law 明确只保留 path-gradient 与 E 项，是有意有偏对照，不能作为第二个正确实现。

精确 BigInt 部分与 binary64/PRNG 训练分开标明。理想无限独立随机字下的无偏性不自动成为有限确定性 PRNG、浮点乘积、硬帽后的条件成功样本或网格更新的无偏性。源码对此有明确限定。

## 5. 首次执行前的记录修订

### 5.1 末态 complete 顺序

第214行先置 complete=true，再调用受 BigInt/gcd guard 限制的 exactValue。若该最终评价触发 guard，catch 会留下 first_error，但该 trial 的 complete 仍可能为 true；外层整体失败不能修复这个 trial 内部的标志矛盾。此项是失败记录路径问题，不是正常域梯度错误。

保持原数值和失败传播的最小替换：

```js
result.final_index=index;
result.final_value_exact=str(exactValue(index));
result.complete=true;
```

成功标志置于最后一个可能失败的 trial 步骤之后；不需增加实验。

### 5.2 几何帽名称

第60/174/177行中，64 的帽位于 geometric() 内，每个梯度样本调用该函数两次。所以实际边界是每条 geometric 最多64 coins、单样本最多128 coins，N≤126。per_sample_coin_cap 名称过窄。

最小改为 per_geometric_coin_cap:64 并同步唯一引用，协议可注明每样本128、乘积长度126。循环及参数不变。每次 integer rejection 帽仍16，全局 RNG 帽仍5000000。

### 5.3 空完成集摘要

done=[] 时，除法/Math.min/Math.max 会产生 NaN/Infinity，普通 JSON 会静默转 null。建议对零完成 run 显式将 gap、index、standard-error 指标设 null，同时保留 started/completed/failures/work。原程序没有把这些失败标成成功，但显式空摘要更可审，不改变成功路径。

seed_standard_error 是预注册16条确定性伪随机种子轨迹的描述统计；这些种子并未提供独立随机种子的频率保证，不能据该数宣称统计置信区间。

## 6. 资源和失败范围

源码保留 RNG words、integer rejections、geometric coins、branch/value/path derivative、oracle branch、拟合样本、更新计数。oracle 的完整两分支读取确实追加两次 branch/value/path-derivative；exact-gradient 也走该账。过去拟合复用原 A 组，不额外调用模型，但拟合代数有自身费用。

应保持以下口径：
- gradient_samples 是 Monte Carlo 样本，exact-gradient 的真实工作由 oracle_branches 与 updates 记录。
- 这些计数是逻辑操作账，不是统一物理币值或总CPU。
- 拟合浮点代数、全网格精确评价、最终gap和参考检查也发生；BigInt 有全局 operations/gcd 计量。单方法的 branch 数不能推出整次wall-time加速。
- 固定步数/固定batch的六方法对照不是已经完成的等成本对照。physical_training_speedup_measured=false 与“自然模型仍需等资源实验”应保留。
- 错误保留已完成 steps、实际计数、当前 step/sample/stage 和首错；失败 batch 不冒作已接受 update。若触帽，应保留全部失败运行，不能只发布 completed 子集的优势均值。
- global RNG 的 ++totalRng 位于 word 生成前；极限失败时包含一次被拒绝请求，per-run rng_words 只计已生成词。结果解释应区分 attempted 与 generated，不能把差1当作丢失成功样本。

## 最终判断

在固定可微合法程序、固定参数和所列条件独立前件下，状态 baseline 保持完整递归梯度均值，最优标量与二阶矩公式成立。源码参数和样本空间预先冻结，完整运行是否成功仍由首次实际结果决定。

本报告不证明 hard-max 最优值到处可微、任意 shared actor 可实现、不识别自然联合 law，也不把该两分支 oracle 检验当真实 encoder/decoder 训练收益。本次新增入口次数为0，既有1200参考和已资格Rust原件均未动。

## Root V2 修订接合说明

在本 V1 全文审阅之后，Root 报告已形成 V2，仍为0次 study 执行：
- source：15979 B，SHA256 `8ecfa33dd1c82dc4eab06cf260dbf19ba4a4862d491f4aa9b1190c35ac1595b8`；
- proof：8191 B，SHA256 `2d6cce92a855fbb6c1c0d70733cdc3959d73904dff5dc665ac3fb7a664007b5a`。

Root 明确描述的增量为：固定可微策略/局部无切换前件；末态 exactValue 成功后才置 complete=true；catch 显式 complete=false、final_value_exact=null，避免失败后立即重复评价；空完成集的描述量显式 null；帽改名 per_geometric_coin_cap64，并注明总128/N126。实际循环、参数、学习率和种子不变，Root 已 syntax-only 检查。

这些描述的最小增量分别解决本报告列出的范围和失败记录问题；catch 明确失败也符合保留前缀要求。本报告的独立全文读取对象仍是 V1 两文件；V2 这里只审上述明确文字增量，没有重新取得 V2 全文/精确patch，不能冒称 V2 逐字独立复审或执行结果。唯一实际运行仍由 Root 在 V2 冻结和读回后承担。
