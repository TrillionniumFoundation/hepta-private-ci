# 概率质量失败后的学习方法修复方案

状态：**设计稿，未冻结，未生成新的正式训练、校准或确认数据**。基线：`8b1b030c3f6e36006630bf2e2491d58f3a5634cc`。这里只写 continuation 的新研究目录，不改变前轮证据。

## 1. 待解决的失败

前轮独立复算确认：校准后的 coupled 总体 NLL 为 0.6699234219897665，但新任务 NLL 为 0.6964451367743236、Brier 为 0.2513005935655136，分别差于 uniform 的 log(2) 与 0.25。校准后的 independent36 总体更好；普通 26 维 replay logistic 也更好，但享有额外旧数据与不同训练预算。总体改善不能关闭新任务质量 blocker。

以下是源码支持的机制事实与待检验假设，**不是根据旧确认完成的因果归因**。没有使用旧确认选择新的学习率、正则化、校准参数或最佳步数。

## 2. 已确认的机制差异

| 项目 | 源码事实 | 假设与边界 |
|---|---|---|
| 目标与历史 | 神经新候选只用 task1 的24行；gate 为 0.5 old + 0.5 new | old guard 只能否决，不能提供旧任务梯度。共同 replay 可检验缺口，不保证确认改善 |
| 暖启动组合 | 64步暖启动分别最小化 MEM 单独 CE、PRED 单独 CE，预测却相加 logits | 相关专家可能重复计数证据；最终单 alpha 不能修复任务间不同误差 |
| coupled 更新 | MEM 对冻结 Q0 做8步，再让 PRED 对 M1 做8步；都只含新任务 | 是一次块顺序更新，不是共同新旧目标；没有 GRU 收敛或泛化证明 |
| 普通 replay | 64 old +24 new pooled mean CE，加 lambda=0.1 的 L2 | 权重为8/11与3/11，和等任务评价不同；但完全分离、无正则、训至最优的任务块是权重不改变最优点的例外 |
| 表达能力 | teacher 在每个公开 context 内，对公开6×2历史是线性的 | ordinary26 包含该条件分布族，未得到 teacher 参数；这不证明 GRU 对一般时序任务无用 |
| 参数几何 | MEM 两个 logits，ordinary 一个 margin；MEM 还有共享/context复制特征，PRED 又看完整历史 | 同一数值学习率或步数不等于相同函数更新；耦合对照必须保持同参数化 |
| 选择与校准 | 原四组合 gate 加 old guard，之后再校准已选 raw profile | 学习、候选搜索、采纳资格、概率校准是不同因素，不能混为一次“耦合改进” |

证据：`scripts/hepta_cells/{joint_continual_support,coupled_proposal,coupled_study,joint_continual_selection_v2,semantic}.py`；`scripts/hepta_pred1/models.py`；`research/seven_cell_audit_20261219/calibrated_fresh/{protocol.json,replay_model.py,study_models.py,calibration_core.py}`。

## 3. 数学对象

### 3.1 共同任务目标

所有学习臂得到相同 D0、D1，分别64、24行。令 `a_i=1/(2*n_task(i))`，则每任务权重恰为1/2，`sum(a)=1`。共同预测损失为

`R(theta)=0.5 mean_D0 BCE(s_theta,y)+0.5 mean_D1 BCE(s_theta,y)`。

普通线性模型保留先前固定的先验 `F(beta)=R(beta)+0.1/2*||beta||²`，包括 bias。神经臂先保留原实现无 L2；模型类别比较具有共同预测目标、信息与行访问预算，但不同参数先验。两个神经臂的模型、正则化和优化器完全相同。

对于分离的任务参数块，`sum_t q_t R_t +lambda/2 sum_t ||beta_t||²` 等价于各块最小化 `R_t+lambda/(2*q_t)||beta_t||²`。因此原 pooled 目标中新任务有效 ridge 系数为0.366666…，macro 中为0.2；改变平均方式同时改变有效先验强度，必须披露。无正则且充分优化时，该完全分离模型的最优点不受正任务权重影响。

### 3.2 一个组合预测器，明确更新依赖

总 logits `Z=M+Q`。两块都使用总预测的 weighted CE 梯度，不再独立训练完整分类器后相加。

共同暖启动采用 Jacobi：M 的梯度看 Q_k，Q 的梯度看 M_k，两者从同一循环起点计算。保存一次共同 source，复制参数和 Adam 的 m、v、steps 给两个神经臂。

- **parallel_joint**：每个循环，两块均使用循环起点的对方作为固定 offset，再各做一次更新。
- **coupled_joint**：先更新 M，再让 Q 使用本次实际 M_next 的 offset；仍各做一次更新。

“独立”指不读取对方本轮的新参数，仍优化共同总预测目标。不能把新 parallel_joint 写成原 standalone-CE independent8/36。固定保留 MEM lr=0.1、PRED Adam lr=0.01、clip=5、hidden_dim=6。现有 `fit_step(sample_weights=...,logit_offset=...)` 已支持所需 PRED 操作；MEM 加权梯度写在新研究模块，不改旧源。

### 3.3 尺度反例与等价性

对二分类 margin `s=z1-z0`，两个 logits 分别有相反的 CE 梯度；两个 logit 参数各按 eta 更新，margin 参数等价于单 margin 以 `2*eta` 更新。该关系用于等价检查，不是重新调神经学习率的依据。

若两个专家都输出真实 log odds `s*=logit(p)`，总预测却为 `2*s*`，风险为 `H(p)+KL(Ber(p)||Ber(sigmoid(2*s*)))`。非退化且 p≠1/2 时严格高于最优风险。该反例证明独立训练后相加没有概率正确性保证，不证明它解释了前轮全部失败。

### 3.4 普通线性下降保证

Phi 使用两块 `[1,flatten(6×2)]`，权重 a 归一化。则

`grad F=Phi.T@(a*(sigmoid(Phi@beta)-y))+lambda*beta`；

`Hessian F <= (0.25*sum_i a_i*||phi_i||²+lambda)I = B I`。

取固定 `eta=1/B`，每步有 `F(next)<=F(current)-||grad F||²/(2B)`；lambda>0 给出标准强凸界。B 仅取允许的 training inputs 和固定 lambda，不看校准/确认。不得外推到 GRU Adam。

## 4. 推荐主试验的明确 preset

建议先做**固定终点的学习质量 profile**，不同时改变四组合采纳搜索；后续再把有效方法接回 owner/guard。这样可以识别组合目标与共同历史修复后的质量，但不单独分离二者各自的贡献。

| 项目 | 拟冻结选择 |
|---|---|
| seeds | 2026122091…2026122098，root 先检查并发 namespace 未占用；本稿不生成 |
| cases | 8 seeds×rho{-0.6,0,0.6}；seed 为统计单位 |
| arms | ordinary26、parallel_joint、coupled_joint；真正 uniform 零学习基线 |
| information | 相同 old64+new24、公开 context、完整 episode；不使用 teacher 手工特征 |
| warmup | 神经共同 source 为64 Jacobi循环，每块64更新；普通128全梯度更新。每臂8192 loss-row访问 |
| new learning | 神经每块128更新；普通256更新。每臂22528 loss-row访问；256沿用已声明普通控制预算，不依旧确认挑选 |
| stopping | 固定终点；不 early stop，不 gate 选步数，不四组合搜索；保留全部失败 |
| first seal | 所有24case的source、候选、优化器、训练行、目标轨迹、成本和源码全封存，root外部pin |
| calibration | 原单 alpha∈[0,1]规范；相同Gaussian task0/1各64行，batch7/release9；first seal之后释放 |
| second seal | 全部alpha/profile/面板/候选身份全封存，root外部pin，然后才允许确认 |
| confirmation | task0/1×Gaussian/shifted-Laplace各64行；同样本给所有臂，8seed等权 |
| reporting | raw/calibrated NLL、Brier、accuracy；old/new/family/rho/seed分项；ECE仅诊断；保存raw warmup source作遗忘诊断 |
| main question | 新任务proper scores是否优于uniform；同信息/同行访问下 coupled是否优于parallel和ordinary；旧任务同时单列 |
| adoption scope | 固定候选不自动获得owner资格；校准profile不继承raw source guard；另冻结采纳阶段后才能连接runtime |

同时间改变共同 replay 与组合目标是一项方法修复，不是两个独立因果结论。若需要逐项归因，应另冻结2×2设计，不能事后选有利解释。

## 5. 公平性的不同口径

共同信息、训练 loss-row 访问与实际 MAC 是不同量。不同架构不能只靠同一步数同时匹配所有资源；不能 padding。

- 每臂唯一训练信息为64 old+24 new labels；同128 calibration labels；确认 labels只评价。普通模型不再独占旧数据。
- 训练预算为旧期8192、新期22528次实际 loss-row 访问。MEM、PRED各算一次 weighted CE 按两次计；如果实现复用一次 residual，必须运行前修订冻结口径。
- 每个矩阵乘、GRU前后向、weighted loss/gradient内积、校准查询、标量优化器运算、评分前向、恢复和artifact bytes分开记录。普通模型便宜就保留真实低成本。
- 两个神经臂确实复用一次共同 source：总执行账本只记一次；同时单列每臂单独部署时包含暖启动的归属成本。不得混加。
- 这是信息/训练行访问匹配，**不是同实际MAC**。报告质量与实际成本；若coupled更多MAC才好，不称效率优势。普通更便宜且更好时保留这个负结果。
- reserved不加到completed；warmup、training、calibration、confirmation、verification、persistence分开；不以跨进程PID或perf-counter作为冷启动证明。

## 6. 先实现的解析与功能夹具

不生成正式数据即可验证：macro任务权重；非均衡shared-intercept例子及完全解耦例外；weighted二logit梯度和margin因子2；26维普通特征与MEM6/PRED20分区的精确代数等价；monolithic GD与分区Jacobi逐步相同；weighted ridge的trace/spectral下降界；神经Jacobi使用旧offset而GS使用实际新offset；相同source/Adam状态及真实计数。

夹具只证明实现符合方程，不能证明正式新任务质量已改善。正式确认必须等待root冻结后一次执行，不论正负结果均保留。方法分析不能关闭七类职责、HIA产品接入或RSI blocker。

## 7. 需要在正式运行前定下的边界

本目录先实现纯数学 weighted objective、固定目标 updater、成本事件与解析夹具。后续 orchestrator 应在新目录复用三阶段外部seal逻辑，不改旧 calibrated_fresh；独立checker不导入runner的评分函数。

root需要在正式运行前选择本稿的固定终点质量profile和256次loss-pass预算。若保留owner采纳为主端点，须先为普通模型和神经臂规定同信息、同候选数的搜索空间；仅写“同gate”不能使不同候选搜索预算公平。
