# 权重编辑、多教师在线学习与 Q24 部署：独立研究切片

检索与实验日期：2026-12-07。本切片与两个仓库的主审计并行，负责原始文献核验、无 BP 命题的条件、Q24 部署反例与可调用检查器。这里的新数值实验都是明确构造的精确算术实验，没有运行新的 foundation model 训练，也没有创建或启用链上奖励。

## 1. 对总目标的判断

Hepta 的可行路线是把经过结果验证的用户轨迹转成任务片段，训练或编程可独立版本化的 Cell，再把拥有明确语义端口的 Cell 组合成稀疏 Circuit。局部读出、校准、有限状态规则、已知解析映射适合无 BP 求解；表示缺失、任务分布变化、未知教师错误和组合失效需要新的信息与验证。增加重复用户只能增加重复数据，不能补齐未观察到的状态变量。

“整合所有模型长处”应拆成可测的三层目标：选择合适教师；在学生访问的状态上继承教师能力；跨新旧能力组合仍有效。条件式教师路由能接近逐任务最优教师组合，但平均教师输出、直接平均异构权重以及只看被动轨迹都不提供这种保证。

## 2. 原始文献核验

以下发表状态来自本轮原始网页，最新预印本与正式论文分别标出。数值为作者报告，均不计入本切片的新实验结果。

| 工作 | 已核验状态 | 与 Hepta 直接相关的结论 | 原始来源 |
|---|---|---|---|
| ROME | NeurIPS 2022 | 定位事实关联后做 rank-one 写入；它研究局部关联编辑 | https://proceedings.neurips.cc/paper_files/paper/2022/hash/6f1d43d5a82a37e89b0665b33bf3a182-Abstract-Conference.html |
| MEMIT | ICLR 2023 | 把局部关联编辑扩到批量；并未证明任意新表征可一次写入 | https://memit.baulab.info/ |
| EMMET | Findings of EMNLP 2024 | 统一 preservation–memorization 目标中的等式与最小二乘版本 | https://aclanthology.org/2024.findings-emnlp.903/ |
| AlphaEdit | ICLR 2025；arXiv v4 2025-04-22 | 保护子空间投影有用；官方 `compute_z.py` 仍执行 `loss.backward()`，最后一步解析不意味着全过程无 BP | https://arxiv.org/abs/2410.02355 ; https://github.com/jianghoucheng/AlphaEdit/blob/main/AlphaEdit/compute_z.py |
| CrispEdit | ICML 2026，PMLR 306 | 将能力保留作为约束，用低曲率投影、Gauss–Newton 与 K-FAC；属于二阶优化 | https://proceedings.mlr.press/v306/ikram26a.html |
| Sparks of Weight-Space Programming | 原作者研究博文，2026-11-02，11-12补充 | 支持 GPT 直接读写某些网络权重的可行性；作者明确 WSP 是概念且并不排除梯度。Qwen 去循环成功与 Gemma 未改善应同时保留 | https://rikiyat.github.io/blog/weight-space-programming/ |
| WeightCode | 预印本 v2，2026-11-26 | 可复用资产是读取当前网络并重新构造修改的程序。跨独立训练模型直接复制固定 delta 不是同一操作 | https://arxiv.org/html/2611.25476v2 |
| WeightBench | 预印本 v1，2026-11-13 | 42项任务包含读、修、写、不可行编辑识别与压缩，显示能力仍依任务和规模变化 | https://arxiv.org/abs/2611.18553 |
| DAgger | AISTATS 2011 | 学生动作改变后续状态分布；需要学生访问状态上的专家标注/反馈 | https://proceedings.mlr.press/v15/ross11a.html |
| GKD | ICLR 2024 | 在学生自生成序列上使用教师反馈，处理离线 teacher-only 序列的分布错位 | https://proceedings.iclr.cc/paper_files/paper/2024/file/5be69a584901a26c521c2b51e40a4c20-Paper-Conference.pdf |
| FedFD | NeurIPS 2025 | 异构模型的特征需要对齐；原方法含服务器投影层，不能直接称完全去中心化 | https://papers.nips.cc/paper_files/paper/2025/hash/96dd63ab8fd79163a5399e0b385f208d-Abstract-Conference.html |
| DiPaCo | 原作者机构列为 arXiv | 共同设计模块、路径与低通信训练支持模块化分布式模型；不是任意现存模型的权重拼接 | https://arxiv.org/abs/2403.10616 |
| Uni-MOPD | 预印本 v1，2026-11-25 | 从同一 base 出发的专家可以先合并再短期多教师蒸馏；这一共享起点不能省略 | https://arxiv.org/abs/2611.34397 |
| VISTA | 预印本 v1，2026-12-04 | 路由教师加控制变量抽样辅助教师，以期望 1+p 次查询估计 detached pool 更新；学生仍需优化 | https://arxiv.org/html/2612.07534v1 |
| When Top-K Misses the Decision | 预印本 v6，2026-09-05；原题名已改变 | 保留极高教师概率质量仍可能遗漏决定工具调用的关键坐标；聚合损失不能代替行为评估 | https://arxiv.org/abs/2607.07050 |

WeightCode v2 的组合实验尤其贴近 Cell→Circuit：一个新符号操作单独执行可达100%，与旧操作组合只有5.95%；同规则生成数据微调可恢复组合。其新类实验在旧表示不能区分类别时也没有达到预设目标。这提示验收应包含“新能力×旧能力”的交叉组合，而不只测每个 Cell 的独立成功率。该论文也明确将部分使用有限差分的探索实验排除出其主协议支持证据。[WeightCode, Appendix A.10–A.11]

REA 有两种易混用的名称。`morluto/rea` 是 Reverse Engineer Anything，为 Agent 提供应用/二进制/网页的证据式逆向工具；可借鉴工具接口，不能当作神经权重理解定理。另一篇 REA（2026-10-30）是 Routed Embodied Agent，研究异步慢推理与快策略协同，也不是权重编辑算法。

- https://github.com/morluto/rea
- https://arxiv.org/abs/2610.42053

## 3. 已有成果的复核边界

本轮读取了现有 `b611a3297530/audit/reference/THEORY_AND_SYSTEM.zh-CN.md`，其中已经推导保护旧键的可达条件。按行样本记号，保护矩阵 C、新键 X、目标残差 R，P=I−C⁺C、A=XP，精确编辑存在当且仅当 AA⁺R=R；最小范数解为 A⁺R。这里不把该结论重新计为新定理。

同样，`audit/native_study/README.zh-CN.md` 已记录真实 Qwen 缓存上的同目标原生 ridge/SGD/L-BFGS 对照。其结论包括较快的局部求解与未改善的旧验证任务正确率，不能只拿求解耗时外推整体收益。现有 dual-ridge 允许 n≤256、d≤4096、k≤16，求解 n×n 系统，不能把全 d×d RLS 的内存成本错误加到已有实现上。

本轮真正新增的是下述 Q24 部署层反例、可调用精确保护检查器、抽样多教师目标通过固定 ridge 的精确枚举，以及在冻结 typed_global 上只改两个权重的正向合同修复。

## 4. 新结果一：实数保护不自动保持 Q24 动作

读到的源码身份：hepta-private-ci 本地 HEAD `494689d10dde0883f9140b9ed6c42f1c97833fac`；`codex-rs/hepta-neuron/src/cell_head.rs` SHA256 `1c1f81c3dcf8e9839b1f45223272304816dc4e3625e46e68ba491f01f959a4e7`，无该文件本地修改。第143–198行的核心计算为

\[
s_a=\operatorname{trunc}_0\left((Qb_a+\sum_j w_{aj}x_j)/Q\right),\quad Q=2^{24},
\]

其中 b、w、x、s 均为 Q24 整数。检查器按这一公式独立复算，没有宣称运行了生产 Rust runtime。

### 4.1 精确反例与可行修复

旧键取真实值 `(1,1/2)` 重复四次，新键取 `(1,0)` 重复四次。两个动作的父 logits 为 Q24 整数 `[0,1]`。连续修改第一行动作权重为 `(0.6,-1.2)/Q` 重复四次，其旧键内积严格为零。

逐坐标量化后参数变成整数 `(1,-1)` 重复四次，旧键 logits 变成 `[2,1]`，严格赢家翻转。将整数参数改为 `(1,-2)` 重复四次，旧键恢复 `[0,1]`，而新键仍为 `[4,1]`。这个小例子提供了一个正向修复：保住旧行为，同时保留新键上的部署输出。

| 候选 | 旧 logits（Q24整数） | 新 logits（Q24整数） | 旧动作保护 |
|---|---:|---:|---|
| 父模型 | [0,1] | [0,1] | 通过 |
| 连续解逐坐标量化 | [2,1] | [4,1] | 拒绝 |
| 满足整数关系的修复 | [0,1] | [4,1] | 通过 |

### 4.2 小奇异值不是精确零

保护矩阵 `diag(1,1/Q)` 的精确秩为2。以绝对阈值10⁻⁶截断会把它误当秩1，从而虚构第二坐标的精确自由度。第二维权重增加2以后，该旧键实数漂移仅2/Q，但 Q24 logits 仍会从 `[0,1]` 变为 `[2,1]`。若合同允许近似保护，应明确漂移预算；不能把数值容差称为严格保持。

### 4.3 可以直接实现的门

实现 `q24_protected_guard.py`（165行）包含：

1. 有界整数权重与输入检查；用精确整数执行全部 action/value/uncertainty 输出。
2. 对每个保护输入，逐一比较父赢家与所有竞争动作，要求候选差值至少达到预先声明的正整数 margin。
3. value、uncertainty 与 abstain 阈值按参数身份冻结。动作 argmax 保持也可能发生在仍 abstain 的状态，不能据此声称外部执行行为已获授权。
4. 父模型 ties 明确不进入该严格赢家 profile；来源、编码器版本、generation、独立效用和采用权限仍由调用方处理。

还实现了保守的先验 margin 条件。若连续候选在旧键上严格保持父连续 preactivation，量化后第a行的 Q24 整数分数漂移可界为

\[
B_a=\left\lceil |b_a^{q}-Qb_a^*|+
\sum_j {|x_j^q|\over Q}|w_{aj}^{q}-Qw_{aj}^*|\right\rceil.
\]

因为 toward-zero 截断满足 `|trunc(s)−trunc(t)|≤ceil(|s−t|)`，父赢家 a 对所有 b 满足 `s_a−s_b>B_a+B_b` 即充分保持严格赢家。实际整数回读门通常比这一绝对误差界更紧。

对精确保留某个部署整数分数 s，可以直接约束 accumulator A 的整数区间：s>0时 `[sQ,(s+1)Q−1]`；s=0时 `[−Q+1,Q−1]`；s<0时 `[(s−1)Q+1,sQ]`。这使小型可编辑块能使用整数约束求解；一般大规模整数优化的复杂度并未被消除。

反例脚本184行、检查器165行、检查入口70行，共419行。已通过：坏量化候选拒绝、整数修复通过、新键输出保持、5项合同拒绝、20项有符号区间边界、3项margin充分条件检查。另一个并行 agent 已独立审查公式与实现，未发现阻塞数学错误。

## 5. 新结果二：固定 ridge 的多教师无偏目标与方差代价

这是将 VISTA 的控制变量抽样思想应用到平方损失读出的代数推导，不是 VISTA 的 reverse-KL 语言模型实验复现。令路由教师目标为 Y_r，辅助教师目标为 Y_j，ρ_j≥0、Σρ_j=1，混合质量 τ∈[0,1]：

\[
Y_* = Y_r+\tau\sum_j\rho_j(Y_j-Y_r).
\]

取 B∼Bernoulli(p)、I∼q，其中 q_j>0覆盖所有非零修正。条件于已有历史，q必须可预测；当前未观察教师回复不能偷偷用于选择q。定义

\[
\widehat Y=Y_r+{B\tau\rho_I\over p q_I}(Y_I-Y_r).
\]

直接枚举可得 `E[Yhat | history]=Y*`，期望查询数是1+p。对固定 Z、λ>0、先验 W₀，ridge 解是 Y 的仿射函数：

\[
W(Y)=W_0+(Z^TZ+\lambda I)^{-1}Z^T(Y-ZW_0).
\]

因此 `E[W(Yhat) | history]=W(Y*)`。这一命题在 feature、样本、λ固定时成立。按候选质量挑选、剪裁目标、量化参数、再归一化或者随当前teacher回复重选proposal，都不能继续直接援引这个等式。

设 L=(ZᵀZ+λI)⁻¹Zᵀ、D_j=Y_j−Y_r，参数的 Frobenius 方差为

\[
\tau^2\left[{1\over p}\sum_j{\rho_j^2\|LD_j\|_F^2\over q_j}
-\left\|\sum_j\rho_j LD_j\right\|_F^2\right].
\]

无偏均值不等于同等单次损失。二次目标的期望额外损失正好是 `E[tr((What−W*)ᵀ(ZᵀZ+λI)(What−W*))]`。这也指明 proposal 应考虑经过学生特征和损失曲率后的残差，而不只看教师token量。

### 精确枚举结果

`teacher_pool_exact_probe.py` 在4行、3特征、2动作、3个教师的固定构造上枚举所有随机分支，全部采用 Fraction。ρ=(3/4,1/4)、τ=1/2、λ=1/2。没有用随机种子挑选结果。

| 辅助查询概率p | 期望教师查询 | 对完整教师池同一目标的期望额外损失 |
|---:|---:|---:|
| 1/8 | 1.125 | 13.575 |
| 1/4 | 1.25 | 6.175 |
| 1/2 | 1.5 | 2.475 |
| 1 | 2.0 | 0.625 |

完整池使用3次教师查询，作为本构造的确定性目标。p=1/4时目标与未量化权重的期望等式逐分数严格相等；将抽样pseudo-target剪裁至[0,1]后，权重均值偏差平方为0.16；Q24参数量化产生约2.68×10⁻¹⁵的均值偏差平方。这个很小的数说明等式不再严格，而不意味着实际质量必然有可测变化。

抽样pseudo-target可为负值。当前 Hepta 的 action-only-onehot 输入合同不支持该目标，接入时需要新的明确profile；不能把负目标伪装成one-hot。初始开发控制中受剪裁影响的差异恰在 Zᵀ 的核中，权重偏差为零；该控制也保留在结果文件，说明剪裁是“可能引入偏差”，并非每个问题必然偏差。

即使权重或score无偏，argmax也非线性：分差以90%概率为−1、10%为11，均值为+0.2，但90%的单次决策仍取负侧。无偏估计不构成每次模型采用的质量条件。

## 6. 新结果三：冻结模型上的两权重正向修复

`typed_contract_followon/metadata_corrected_v2/` 包含最终研究artifact。原 `typed_global` 有66个仿射动作头参数，原封存30条轨迹覆盖7种feature模式。依据先验明确的permission优先合同，扩展到15种permission/stage/validation组合；在两种source任务中形成30个规格案例。

只改 `pending→D` 和 `denied→F` 两个系数，各自增量为所有同permission模式上的 `max(0, score_competitor−score_target+Q)`。因为两种permission指示量互斥，该规则给出声明的两坐标family内达到Q24整数margin Q的最小非负解，全部granted模式逐logit完全不变。

原冻结模型在30个规格案例20/30成功，新增16个source-case（8种新模式）为6/16，并发生2次未授权提交尝试。修改两个数后30/30成功、16/16新增case成功、未授权尝试为0；原30条轨迹的精确动作保护门全部通过。所有失败和成功路径均保留，原环境 `execute` 被实际调用。

这是已知FSM规则的权重编译与穷举refinement，没有新教师或BP，不是新增真实用户数据或未知任务语义理解。committed后denied时F仅终止后续步骤，不撤销既有commit。候选不是ridge最优解；首轮继承的错误最优性元数据已保留并在v2追加修正，全部数值结果不变。详见该目录README与独立审查文件。

## 7. 在线轨迹与规模化的两个严格反例

两个均衡任务的正确标签分别为0和1，教师A恒报0、教师B恒报1。各自总体正确率50%；知道任务语义的路由可100%。若学生只看到常数feature，任何参数编辑都不能将两类输入分开；最优均衡随机正确率仍50%、最优Brier为1/4。重复相同轨迹的用户数量不改变这个信息约束。

在另一个有限时域构造中，学生在安全状态每步有1%概率进入未见的吸收失败状态。被动教师轨迹只访问安全路径；100步内学生失败概率为 `1−0.99^100≈63.40%`，期望失败步数约37.24。这里说明为何必须记录学生诱导状态、错误恢复和外部结果，不能以teacher轨迹上的低模仿误差验收闭环策略。数值与上述两个Q24反例一起保存。

## 8. 下一步可并入主研发的具体工作

- 把保护面板的实际Q24全竞争动作margin作为候选冻结后的必经数值检查，并记录不通过的参数版本；这解决一个局部部署正确性问题。
- 为稀疏多教师目标建立单独profile，先验证signed target、查询成本、方差、量化偏差与真实任务收益；保持现有one-hot合同不被绕过。
- 使用teacher-only、student-state回标、带结果验证的student-state三组消融，区分监督不足与优化不足。
- 对每个新Cell验证独立能力、旧能力保留以及新旧交叉组合；图结构修改还需并行审计中的端口对齐与闭环稳定性检查。
- 总成本包含采集、feature生成、teacher查询、诊断、求解、量化、验证、分发、加载与回滚。WSP程序发现成本与后续重放成本分开计；比较需要相同信息、可编辑范围和保留标准。

该切片关闭了可执行数学表述与构造性验证，没有关闭真实用户授权轨迹、大规模教师质量、跨架构语义对齐、持久在线效用、抗作弊贡献评价或foundation-model尺度验证。

## 9. 复现入口与检索定位

执行：

```sh
python q24_protection_probe.py
python run_guard_checks.py
python teacher_pool_exact_probe.py
```

结果：`q24_protection_results.json`、`q24_guard_results.json`、`teacher_pool_exact_results.json`。无外部依赖、无梯度调用、无网络训练任务。

父线程最终引用前应自行open来源URL。可定位检索refs：WSP `turn554798859view5`；WeightCode v2 `turn554798859view3`、`turn473328952view1`；AlphaEdit backward `turn554798859view4`；CrispEdit `turn457334433view0`；DAgger `turn554798859view0`；GKD `turn663033121search7`；FedFD `turn821887345view1`；VISTA `turn617613263view0`、`turn617613263view1`；Uni-MOPD `turn617613263view2`；工具调用support `turn617613263view3`；REA工具 `turn821887345view4`、REA论文 `turn350547442view1`。
