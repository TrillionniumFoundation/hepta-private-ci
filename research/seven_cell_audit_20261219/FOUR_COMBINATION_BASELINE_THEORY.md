# 四组合普通基线：精确 gate 不劣与适用边界

**下一轮方法论草案。** 没有修改冻结 v1 协议、结果、主对比或确认 seed，也没有根据确认结果挑选超参。本文是固定候选集合上的有限推论，不是递归改进或长期优势证明。

源码依据为固定版本 [joint_continual_support.py](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/206923587ab2d794bca62d44fee63dc3e772aca9/scripts/hepta_cells/joint_continual_support.py) 的 `combinations`、`StudyOwner.observe/adopt`，以及同版本 [joint_continual_study.py](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/206923587ab2d794bca62d44fee63dc3e772aca9/scripts/hepta_cells/joint_continual_study.py) 的 `select`。

## 1. 共同候选问题

固定同一个 source snapshot，包括参数、所需状态、输入变换和评分数据。两候选都从该 source 训练；顺序采用后不再重训第二候选。掩码 00、10、01、11 分别表示无更新、仅 MEM、仅 PRED、两者更新；编号为 0、1、2、3。

组合 j 的当前任务有限面板 NLL 为 C_j，固定旧任务面板 NLL 为 O_j，gate 为 G_j=(C_j+O_j)/2。固定初始模型旧任务 anchor 为 A，容忍量为 τ，最小改进为 ε>0。所有分数有限，并要求 O_0≤A+τ，即当前 source 本身满足旧任务绝对 guard。

这一前提在“初始合格、旧面板及评分算子/状态语义不变、每次采用后仍合格”下可归纳保持。若 source 已违约，不能把无操作 00 冒称合格，应进入另行定义的 HOLD/回退。

定义可采用集合与普通枚举规则：

\[
\mathcal A=\{0\}\cup\{j\in\{1,2,3\}: O_j\le A+\tau,\ G_j\le G_0-\varepsilon\},\qquad
j_*\in\operatorname*{arg\,min}_{j\in\mathcal A}G_j.
\]

平局规则预先冻结，例如依次比较实际有限精度 G 值、改变组件数、掩码整数。它提供确定性，不建立统计优势；不能根据确认结果改变近似相等阈值。

## 2. 精确 gate 不劣定理

**命题。** 在上述共同 source、候选、数据、状态语义、guard 和 ε 下，令 j_J 为当前 all-or-none joint 返回值，j_S 为任一预定顺序的 strong sequential 返回值，则 j_J、j_S 均属于 A。因此：

\[
G_{j_*}\le G_{j_J},\qquad G_{j_*}\le G_{j_S}.
\]

**证明。** Joint 返回 0 时显然属于 A；返回 3 时规则正好要求 O_3≤A+τ、G_3≤G_0−ε，也属于 A。Sequential 未接受更新时返回 0；只接受一次时，结果满足 guard 和相对 source 的冻结阈值。接受两次时，设中间掩码为 i，第一步有 G_i≤G_0−ε，第二步不增加 gate，故 G_3≤G_i≤G_0−ε，且最终 O_3≤A+τ，所以 3 也属于 A。在包含两返回值的同一集合中取 argmin，两条不等式成立。证毕。

实现应核对实际冻结的有限精度阈值。G_3≤G_0−2ε 是精确实数算术下的额外推论；两次浮点减法未必逐位等于一次减去 2ε，成员关系证明不依赖这个数值增强。

这是有限集合优化的直接结论，不是新学习收敛定理。若 sequential 重训第二候选，或各 arm 使用不同 guard/面板/权重，以上包含关系不再得到保证。严格更优也不保证：strong sequential 可能已经选择相同 argmin。

## 3. 单轮计算成本

现有 `combinations` 已前向计算 source/candidate 各自的 MEM、PRED logits，缓存后得到全部四组合评分。普通基线只对四分数筛选和取 argmin，不新增候选训练或组件前向 dense MAC。

这不表示物理成本为零：比较、收据、资格核对、不同采用路径与持久化仍有成本。作为新长期 arm 时，未来 source 会分歧，该 arm 后续训练、评估和 owner 工作都必须实计，不能把整条新增轨迹称为免费。

## 4. 不能推出 held-out 不劣

二元 logit z、经验正例比例 q 的平均 logistic NLL 为 R_q(z)=log(1+exp(z))−qz。设 gate 和旧任务面板各 6 行、各含 4 个正例，q=2/3；source logit 为 0；MEM 增量 u=3，PRED 增量 v=−2。四组合如下：

| 掩码 | logit | gate NLL |
|---|---:|---:|
| 00 | 0 | 0.693147 |
| 10 | 3 | 1.048587 |
| 01 | −2 | 1.460261 |
| 11 | 1 | 0.646595 |

对足够小且预先给定的 ε，两个单独更新都不能通过 sequential，组合 11 却可以，并满足绝对 guard。枚举赢 gate。

但若真实标签分布为 Bernoulli(0.1)，该有限 gate 样本仍有正概率出现，真实风险 R_0.1(1)≈1.213262 却高于 source 的 0.693147。因此同分布抽样也可能赢 gate、输给返回 00 的 sequential 的总体风险。再取 u=1、v=−2，则枚举/顺序规则可选 10，joint 返回 00；相同真实标签分布又使 gate 更优者总体风险更差。相对于 joint 也没有普遍 held-out 不劣保证。

这些是说明可能失败的数学反例，不用于挑选确认参数，也不冒充本项目实测结果。

若另有已证明的统一误差事件：该轮全部候选满足 |R_j−G_j|≤η，则事件内可推出

\[
R_{j_*}\le G_{j_*}+\eta\le G_{j_b}+\eta\le R_{j_b}+2\eta,
\]

其中 j_b 为同集合中的比较策略返回值。该条件性不等式没有提供 η 或事件概率，也不是严格不劣。当前 raw NLL 无界，旧面板又适应性复用，不能直接套独立有界均值界。未来如需概率保证，须另行冻结有界评分、抽样、信息隔离和多次选择预算，不能事后重定义本轮原目标。

## 5. 不能推出长期轨迹不劣

第一次选择不同后，arm 的参数、优化器状态、未消费观测和后续候选都会不同。“各自在自己的 source 上取最小值”不能建立跨轨迹的顺序关系。

抽象反例：共同初始状态下，A 选即时风险 2 的分支，B 选风险 3 的分支；下一轮 A 可达候选均不能低于 2，B 却能到达风险 1。第一轮 argmin 更优，第二轮并非如此。这是状态依赖候选集合的逻辑反例，不是对当前 SGD/GRU 的实测断言。

强制每轮重用相同外部 source 时，可以相加单轮不等式；但那是共同 source 下的反事实决策比较，不是真实持续学习轨迹。不能沿 sequential 轨迹逐轮替换采用掩码，就声称重建了自洽的枚举训练轨迹。

## 6. 实际 owner 采用审计

`StudyOwner.adopt` 已支持 0/1/2 个 selected 组件，并核对 source 身份、真实已提交观测与消费集。MEM 每个 released batch 有一份输入观测，PRED 有 train_rows×episode_length 份事件观测。此前拒绝但仍属相同 logical epoch 的未消费观测可能后续一并消费；消费计数不能当成本次梯度样本数。

现有原子分支条件是 `len(selected)==2 and evaluation['arm']=='joint'`。仅新增名为 `enumeration` 的 arm 并传入两组件，会走两次单组件 adopt，**不是原子采用**。这不改变原冻结协议，却是新基线的具体接线要求。

未来实现应分开选择策略与采用方式：00 无操作；10/01 调一次真实单组件 adopt；11 以共同 population snapshot、两份 source/candidate 身份和完整评分记录构造 GroupQualification，调真实 adopt_group，一次提交。沿既有 owner 路径真实消费观测，不能跳过 min_observations。

尤其不能先采用单独不满足 guard 的组件，再补第二组件使组合合格。真实请求可能读到两个提交之间的版本；应结合原子 group adoption 与已实现的请求版本固定，不能把评分矩阵当作中间状态隔离机制。

## 7. 下一份协议的最小建议

1. 新 schema/version、新 development 与 confirmation seed；保留本轮 joint−strong sequential 的原主对比和结果。
2. 新增普通四组合 argmin arm，同时保留 frozen、strong sequential、all-or-none joint；每个 adapting arm 保存从自己该轮 source 提出的两份候选和完整四组合评分。
3. 预先冻结 gate、绝对 guard、ε、平局顺序、采用方式、主对比与等权分母。seed 是独立单位，rho/phase/family/四组合不是独立重复。
4. 输出共同 source 的单轮包含关系检查、候选完整身份、实际掩码、group/single receipts 和消费集。若精确 gate 定理失败，先查实现/契约，不能称为随机胜负。
5. 全部模型封存后用独立确认数据评估真实轨迹；完整保留不利结果、失败和实际成本。新增 arm 的后续训练、评估和 owner 工作并不免费。

这能检验复杂采用规则是否优于已经可执行的普通有限枚举；它不会自动获得递归改进、泛化、稳定性或全局 NDU 保证。
