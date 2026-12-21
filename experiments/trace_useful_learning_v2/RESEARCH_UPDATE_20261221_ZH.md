# 本轮研究续审：有效数据、结构成本与闭环收益

复核日期：2026-12-21。本文件为 cloud 环境离线后恢复的新 revision，不声称与原文逐字节相同。历史 v1 数字来自所列证据。v2 已在 desktop 按原冻结协议重新运行并独立复核；当前 evidence 来自该次新运行，身份与成本见 [README](README.md) 和 [原生桥](closed_loop/NATIVE_BRIDGE.md)。原 cloud 原始证据未恢复，已观测历史记录与当前可复现证据分开保留。

## 1. 规模收益来自新增信息，固定数据拆成更多 cell 没有增加能力

来源：`experiments/trace_useful_learning_v1/evidence/RESULTS.md`。

| 对比 | 已记录结果 | 结论边界 |
|---|---|---|
| 用户与不同数据共同增加 | 1→8 users/cells、12→432 行；MSE 0.125564→0.00679846 | 固定表征、匹配生成器中，新增独立覆盖改善拟合 |
| 固定数据，仅增加 cell | 432 行、1→16 cells；MSE 始终0.00679846；上传估计17,152→67,072 bytes | 分片未创造新信息，上传量约3.91倍 |
| 学习稀疏路由 | 准确率0.93138；验证选出的最佳单 head 为0.688542 | 指定任务族中组合专家有收益 |
| 强固定路由 | fixed cue scheduler 准确率0.946354 | 比学习路由高约1.50个百分点 |
| 复制专家 | 2→16 heads 输出不变；payload144→1,152 bytes | 节点/调用量本身不代表能力增长 |
| 新目标 | 已训练任务 MSE0.00679846，新任务0.817592 | 精确拟合与合并不自动学习新目标 |

上传仅含指定数值矩阵与 sample ID；0/50ms RTT 是假设，非实测网络。路由面板是预设专家和固定图上的 NumPy 实验。

同一目标和数据下，Python pooled ridge 平均0.0113472s，L-BFGS0.00460558s，MSE相同。当前闭式路径没有训练时间优势。ridge 包含精确整数矩构造；原生冷进程约0.020–0.021s包含启动和JSON，不能与进程内kernel混排。后续应匹配质量阈值、比较完整成本并保留负结果。

## 2. 结构学习有效，但搜索成本与遗忘不可忽略

来源：`experiments/trace_useful_learning_v1/circuit_growth/evidence/RESULTS.md`。

- stationary piecewise：adaptive clipped risk0.0802011，pooled affine0.455787，知道真实四象限的 static tree0.0083569。四叶来自六轴、三分位阈值、最小叶样本数等先验。
- piecewise→linear：adaptive最终一叶，当前风险0.00657736，与pooled相同。
- 同一漂移的旧风险从round-4的0.0729867升至1；未剪枝版本也升至1，不能只归因于剪枝。
- linear/noise的三种自适应策略共480轮均NoUpdate。
- 平均训练wall：adaptive0.10724s、pooled0.00355091s，约30.2倍；adaptive平均291次ridge fit，失败候选计成本。
- 每study有192训练group、16,384验证group、768测试group，验证是训练约85.33倍；并非真实用户。

历史结构gate比较本轮已refit的parent与结构候选，refit本身未gated，故不保证优于上一轮实际模型。这是本轮完整候选与实际parent比较要修复的问题。

## 3. 旧能力保持有明确条件和代价

来源：`experiments/trace_useful_learning_v1/retention_probe/evidence/RESULTS.md`及该实验README。

显式任务上下文、冻结旧路由/encoder/heads、另分配新cell后，20/20 seed旧输出逐字节一致。旧clipped risk0.0721257与旧参考相同；新风险0.00649246，也保留了旧错误。

参数56→70（+25%）、节点7→9、边6→8。错误上下文下旧风险1、新风险0.976155。未知任务自动识别、共享表征改变后的保持、无限任务容量均未解决。

## 4. 教师状态一致率不变，闭环成功率显著变化

当前来源：[冻结协议](closed_loop/PROTOCOL.md)、[恢复运行汇总](closed_loop/evidence/summary.json)、[独立 replay](closed_loop/evidence/verification.json)及20个study。正式结果来自 desktop 新执行，原 run.py 和协议保持不变。

每个种子用256条expert-state标签拟合初始模型，该种子内两条continuation共享起点。各追加两轮、每轮256次计入成本的synthetic expert query；表示、head大小与拟合规则相同。学生在自己访问的状态请求标签，当前动作不偷用标签。完整候选与实际installed parent比较，拒绝保留权重和generation。

| 完整策略 | 教师路径错误率 | 总体成功率 | 平均动作数 | 精确loss |
|---|---:|---:|---:|---:|
| 初始 | 3/32=9.375% | 1/4=25% | 22 | 4223/7680 |
| 追加教师路径 | 3/32=9.375% | 1/4=25% | 22 | 4223/7680 |
| 学生访问状态补标签 | 3/32=9.375% | 1=100% | 35/2=17.5 | 7/96 |

各seed离散行为相同，Q24参数不必相同。额外教师40候选均拒绝；学生首轮20/20接受、次轮20/20拒绝。共80个gate、60次拒绝保持、25,600训练query、69,700总体记录。旧floor仅覆盖无instruction锚点。

697公开已知模拟任务完整枚举，统计alpha为零；20seeds改变训练采样，并非真实独立部署。总体policy forward1,526,720次；teacher-state probe forward及真值标签各669,120次，不能只报告训练query。

### 4.1 独立复核与恢复身份

当前第二路分析不导入run/verify，从CSV及随机数流独立重建训练、总体、gates、拒绝状态；100次拟合用独立Schur有理数解对照。最坏误差480/961≈0.4994797086368366 Q24单位。保存的Q24参数是量化近似，精确的是有理数对照。

[恢复脚本](closed_loop/analyze_policy_class.py)SHA256：`23204bf048596b42ea111d5b05e24fbf949f3920ffcf6018022747df6e87f805`；当前[分析输出](closed_loop/evidence/policy_class_analysis.json)SHA256：`0da8076c06f85bc4869c4a8a2d24b1936e4dd1174bb80e950e3e639284654df4`。正常与Python -O运行输出相同；两个独立篡改副本（错误summary、改变训练action后重算文件hash）均被拒绝，见[检查记录](closed_loop/evidence/policy_analysis_recovery_checks.json)。[数学推导](closed_loop/POLICY_CLASS_ANALYSIS.md)保留方法和边界。

离线前曾记录的脚本SHA `564ac3de83f1a1648656eca37bd420d90821de78e2d5880b8d98f5e5e77a88fb`与输出SHA `d3501ec7057961acab9dd3289e42a985ae231cb78700d1dc7e369824f38ee894`只保留为历史身份；其原始文件未恢复，不用于替代当前证据。

令bin计数n_j、标签计数s_{ja}、Q24 prior p_{ja},p_{ba}，Q=2^24，则

\[
b_a=\frac{Q\sum_j s_{ja}+p_{ba}-\sum_j n_j(Qs_{ja}+p_{ja})/(n_j+1)}{1+\sum_jn_j/(n_j+1)},\quad
w_{ja}=\frac{Qs_{ja}+p_{ja}-n_jb_a}{n_j+1}.
\]

检查完整拟合参数，而非只看离散动作。

### 4.2 解析收益与有限类最优性

环境长16，instruction数k在{0,1,2,3}均匀，位置为相应均匀子集。主路径四bin全action0时，教师错误率E[k]/16=3/32。recovery也action0时，非空instruction使学生停滞，仅k=0成功。平均已完成位置

\[
\frac14(16+15/2+14/3+13/4)=377/48
\]

对应loss4223/7680。改recovery为action1，每个instruction只增加一次恢复动作，16+k≤19<24，全成功、平均17.5动作、loss7/96，净改善1221/2560=.476953125。

五bin二选一给32种无额外记忆确定性策略。枚举全部697任务得唯一最优(0,0,0,0,1)，risk7/96；次优四种均83/960。

证明：主路径action1位置集S大小s∈{0,4,8,12,16}，recovery=1时错误数|S△T|。s=4全部≤23步完成，平均错误数s+E[k]−2sE[k]/16=19/4，risk83/960。s≥8有|S△T|≥s−k≥5>k，每任务比s=0多走；未完成loss≥5/32超过s=0最大单任务loss。recovery=0、s≥4而|T|≤3，必有不可恢复错误，同样loss≥5/32。剩余全零策略已算得4223/7680。

全观察expert需16步，risk1/15；最优学生仍多1/160损失。应增加足够任务表示并作匹配比较；堆积同类数据不能突破该表示类的最优值。

## 5. 有限验证预算决定哪些能力增益可被可靠接受

已有`SCALING_EXISTENCE.md`在iid、充分表示、固定目标及容量增长条件下，给histogram cell的期望excess-MSE上界O(n^{-2/(d+2)})。已有`circuit_growth/THEORY.md`给fresh-window gate与单候选power。以下只把它们与实际验证预算衔接，不宣称新的通用学习定理。

固定历史后，M个候选及parent在评价前冻结，n_v个新独立group，每个loss∈[0,1]。令

\[
\gamma_j=R(parent)-R(candidate_j)-\kappa_j>0.
\]

不同候选可共享任务，group之间仍须独立。family error δ、预先指定好候选漏检上界η下，Hoeffding下界gate充分条件：

\[
\gamma_j>\sqrt{2/n_v}\left(\sqrt{\log(M/\delta)}+\sqrt{\log(1/\eta)}\right).
\]

第一项同时控制M个配对均值乐观误差，第二项控制指定候选均值向下偏差。条件Hoeffding加union bound得family false-accept≤δ、通过概率≥1−η，无需候选间独立。

parent每group缓存一次，V预算可用n_v=floor(V/(M+1))。等成本model-group evaluation下的充分预算：

\[
V\ge(M+1)\left[1+\left\lfloor
2\{\sqrt{\log(M/\delta)}+\sqrt{\log(1/\eta)}\}^2/\gamma_j^2
\right\rfloor\right].
\]

不同模型应计各自实际成本；旧任务/子群增加比较与power预算；每轮δ来自lifetime allocation，不能重置。

V=100,000、δ=.05、η=.10，M=1/16/64对应n_v=50,000/5,882/1,538，充分净增益阈值约.02054/.07227/.15118。这是充分界，非信息论必要界或实测结果。独立development搜索后冻结一个胜者可减正式比较数，但搜索成本仍计入。

若另有|Y|≤B、B>0，并把预测裁剪到[-B,B]，则归一化loss=(ŷ−Y)²/(4B²)∈[0,1]。若再另行证明/假设数据翻倍后此损失下实际净收益γ_n≥c n^{-β}，β=2/(d+2)，则一项充分预算为

\[
V_n=O\!\left((M+1)n^{4/(d+2)}
[\log(M/\delta)+\log(1/\eta)]/c^2\right).
\]

不能相减两个risk上界来获得γ_n下界。正margin和有界loss均是新增假设。若同一固定风险的连续更新始终要求固定正κ，有界风险只支持有限次该降损；渐近margin还需κ为零或随规模衰减。固定V不表示模型停止改善，只表示gate不能承诺持续检测越来越小的改善。有限方差一致性结论不自动提供这些条件。

有效新数据仍需可用表示、可学目标、实际净收益与验证预算。Cell数、不同数据量、通信量、验证调用量必须分别报告。

## 6. 最新权重编辑证据

另见[新能力安装及可复用程序的正向证据](WSP_RECENT_EVIDENCE_20261221.md)：WeightCode、WSP Writes In-Context Learning、Edit-Ready Training 和 ALTER。它们扩展了值得实现的候选机制，包括示范/规则到新计算的安装和慢训练—快编辑；下列较早材料与本项目 ridge 成本对照不能被解读为“WSP 只能修复已有能力”。四项均为预印本，任务条件、是否使用 BP 及完整成本在补充文档分别列明。

- [Sparks of Weight-Space Programming](https://rikiyat.github.io/blog/weight-space-programming/)，作者博客，2026-11-02、11-12澄清。WSP范式不排除梯度；Qwen突出改善涉及循环修复，Gemma270M一般推理改善未确立，不构成全网络BP替代证明。
- [Exploring Weight-Space Programming](https://arxiv.org/abs/2611.09382)，2026-11-06 **预印本**：16轨迹中6条保留原权重，迁移不均；相同forward request数不等于相同计算量。
- [From Diagnosis to Repair](https://arxiv.org/abs/2612.14947)，2026-12-09 **预印本**：MNIST/Fashion-MNIST147接受修复中146主要改输出层；禁止bias修改时平均改善接近targeted fine-tuning。不能直接外推foundation model。
- [AlphaEdit, ICLR2025](https://proceedings.iclr.cc/paper_files/paper/2025/hash/29c8c615b3187ee995029284702d3f43-Abstract-Conference.html)的[官方compute_z.py](https://github.com/jianghoucheng/AlphaEdit/blob/main/AlphaEdit/compute_z.py)用Adam及`loss.backward()`生成目标latent，完整方法不是无BP。
- [DAgger, AISTATS2011](https://proceedings.mlr.press/v15/ross11a.html)是学生访问状态补标签的理论动机。本v2是小型有限环境诊断，不是论文应用复现，未比较真实LLM训练成本。
