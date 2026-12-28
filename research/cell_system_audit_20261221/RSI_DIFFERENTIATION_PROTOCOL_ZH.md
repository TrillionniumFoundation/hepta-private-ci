# 共同干细胞、七谱系分化与递归改进验收协议

状态：2026-12-21 新增研发协议，不是新实验结果。当前数值资格、持久化机制与研究分支的功能片段，不构成七细胞系统或 RSI 已实现的证据。目标是在保留现有 owner、代际隔离、资源记账和恢复机制的基础上，验证分化是否提高单位总成本下的持续学习及改进能力。

## 1. 共同干细胞合同

干细胞定义为可分化的计算合同：共享 encoder 提供表示，实例持有私有参数、状态、eligibility trace 与更新规则。先实测当前部署的 encoder、共享关系与资源占用，并纳入“共享冻结 encoder／已共享 421M 配置”的对照；小 encoder、适配器或重训 encoder 各作独立实验，不能用“每细胞重复加载大模型”的劣化基线证明共享收益。设计文档没有替代当前运行拓扑的实测证据。无监督预训练研究支持先学表示再学任务的假设，不能替 Hepta 选择模型。[1]

统一 `CellSpec/CellStep` 必须绑定：owner partition、epoch、request ID、前驱状态、encoder/参数/核版本、输入类型、时间单位及步长、profile 版本、允许读写域、资格与预算。返回状态提案、输出及不确定度、eligibility 增量、实际/保留成本、成功/拒绝/unknown；持久状态由唯一 owner 提交，核不能自行发布版本或执行外部效果。共享表示缓存须绑定输入与版本，训练标签不得进入决策可见字段。

profile 是连续向量：记忆与 eligibility 时间常数、更新率、递归增益、稀疏度、连接范围、回放比例及误差信号通道。七个 lineage 是职责和权限边界；连续 profile 在各边界内分化，不凭混合权重获得额外权限。每次 profile 变化生成新身份，经迁移资格后供新 generation 使用。多模态细胞分类及类型内连续差异启发这种设计，不证明应恰好有七种生物细胞。[2]

干细胞选择先按任务测表示保真、迁移、校准和资源曲线，不能仅按参数量或生物命名决定。共享表征是否阻碍某一谱系，须通过冻结共享层、训练小私有头和受控解冻三个对照定位。只有连续分化仍无法兼顾目标、而新增实例的成本后收益通过独立检验时才拆分；合并必须保持状态语义与来源，不能用丢弃旧记忆换取指标改善。谱系数量、逻辑实例数、并行进程数分别登记，避免把增加线程当成细胞分化。

## 2. 七谱系的 HIA 接口与验收

以下接口是研发目标；每个输出都带来源、状态前驱和成本，不能把表格视为已实现清单。

| 谱系 | 计算接口与连续分化方向 | 必须保留的验收证据 |
|---|---|---|
| PERC 感知 | `obs → feature, confidence`；共享 encoder 后接有界 HIA 投影/头，调稀疏度与适应速率 | 版本一致、缺失/越界输入拒绝、分布变化校准；计 encoder 与缓存成本 |
| MEM 记忆 | `H/W/R, value, checkpoint → state, read`；调保留时间、写阈值与回放密度 | first/latest 来源正确；RESET、冷恢复、重复请求、unknown 保留；长序列遗忘与干扰 |
| PRED 预测 | `feature, hidden, dt → forecast, hidden', uncertainty`；比较既有时序核、GRU、对角 SSM | 同输入与预算下多步未来误差、状态隔离、量化边界和递归稳定性 |
| CTRL 控制 | `feature, belief, budget → action, routing`；调门控阈值、时间尺度和扇出 | 禁止偷看真事件/目标；验证 H/W/R 因果映射、预算及弃权；保留 mixed/shift 失败 |
| VERIFY 验证 | `trace, frozen rules → verdict, reasons`；调检查粒度与开销 | 独立实现核对原始记录，坏状态/缺失记录必须拒绝；不能读取候选自评分直接放行 |
| ACT 执行 | `action, scope → effect intent`；调动作保持时间与批量 | 原 Rust effect owner 消费；权限、幂等、未知结果、重启恢复；HIA 不直接拥有工具授权 |
| LEARN 学习 | `eligibility, credit, rule → candidate delta`；调局部更新率和信用时间窗 | 与可算真梯度的小系统对照；量化和延迟误差；旧任务保持、失败候选与全部搜索成本 |

向量教学信号、GLE 与兴奋/抑制平衡研究提供三种可比较的信用分配假设，不能合并宣称脑已实现某一精确算法。[3–5] 回放须做“关闭/随机/任务相关”对照，并把生成和检索计费；人类海马研究只支持提出组合回放假设。[6] 低利用单元刷新及递归动力学调节分别对照持续学习退化；2026-12-18 的临界动力学研究只作为新增候选正则，不预设临界性最优或稳定。[7–8]

## 3. 同总预算的分化消融

冻结任务族、encoder、外部模型与工具版本、数据可见性、最大参数/状态及预算；按独立 seed/任务批次配对。比较四臂：单一通用 cell 承担七端口；固定七 cell；七 lineage 内连续 profile；同七职责下允许动态 split/merge。前两臂隔离职责拆分收益，第三臂隔离连续分化，第四臂隔离结构适应。

现有 `PopulationPlan` 要求保留七谱系且实例数为 7..128；单 cell 对照须在专用实验适配器中表达并登记身份，不能谎称现有生产 schema 已允许它。连续与动态臂使用同样的可训练参数/状态上限；拆分复制、迁移、候选试跑、失败、回放、评测和回滚均占总账。GPU/CPU 时间、模型 token、内存峰值、存储和 native 调用分别报告；代理 FLOPs 不冒充硬件实测。主指标预注册为固定预算未来任务分数，并报告遗忘、迁移、时延与失败率，不能以隐藏额外训练换分。

## 4. 能证明什么：条件性局部下降

设固定目标损失 \(J\) 在整个更新线段上为 \(L\)-smooth，\(L>0\)，\(g=\nabla J(\theta)\)，且 \(\|\hat g-g\|\le\epsilon\|g\|\)，\(0\le\epsilon<1\)。由 Cauchy–Schwarz 与三角不等式，\(g^\top\hat g\ge(1-\epsilon)\|g\|^2\)、\(\|\hat g\|\le(1+\epsilon)\|g\|\)。下降引理给出

\[
J(\theta-\eta\hat g)-J(\theta)
\le\left[-\eta(1-\epsilon)+\frac{L\eta^2(1+\epsilon)^2}{2}\right]\|g\|^2.
\]

故 \(g\ne0\) 且 \(0<\eta<2(1-\epsilon)/(L(1+\epsilon)^2)\) 时严格下降；\(g=0\) 时该相对误差假设强制 \(\hat g=0\)。这是条件结论。Hepta 尚未证明真实任务满足光滑性、相对梯度误差或同一目标；局部信用、量化、截断和延迟都可能违背假设。离散路由、split/merge、代码修改及非平稳任务不由此式覆盖。先在小型可微系统测方向、相对误差与步长，再在原生量化路径核对，不把有限采样估计当全域定理。

## 5. RSI 必须检验改进器本身

令 \(A_t\) 为第 \(t\) 代改进器、\(A_0\) 为冻结初代。每代从完全相同的目标快照 \(\theta_t^{ref}\) 分叉，给予相同训练数据、可见历史、工具和预算 \(B\)，分别生成候选；另设固定外部改进器 \(E\) 同预算对照。被测差异是改进规则/提案器及其已冻结内部状态，不能同时给 \(A_t\) 更多上下文、额外模型调用或更好的目标初值。保持 evaluator、评分和任务采样规则独立冻结，记录改进器自身由哪个前代产出及全部成本。

在未参与候选选择的未来任务上，计算相对同一初值的增益 \(G_t(A)\)，再比较 \(G_t(A_t)-G_t(A_0)\) 与 \(G_t(A_t)-G_t(E)\)。只提升目标模型参数或已有任务成绩，不等于提升改进能力。DGM 提供代码自修改与历史候选档案的相关基线，但不能替代这一同起点、未来任务的检验。[9] 冻结多代验收数与最小实用效应；成功须跨独立未来批次复现，完整公开负迁移、失败代和单位成本，不宣称超越所有 agent 范式。

把每对任务归一化分数差记为 \(Z_i\in[-1,1]\)。对预先固定的 \(n\) 个独立配对任务单位，一侧 Hoeffding 下界为

\[
\mathrm{LCB}_{t}=\bar Z-\sqrt{2\log(1/\delta_t)/n}.
\]

以 \(\mathrm{LCB}_t\) 超过预注册效应阈值作为统计门槛，同时满足成本和回归门槛。评分映射在采样前固定为零到一，超时与失败如何计分也先注册。候选和规则在批次前冻结；任务间使用独立状态，共享持续状态的事件须归入同一会话簇。独立单位是任务/会话/预注册簇，不能把同一 episode 的 512 步当 512 样本。各代使用独立隐藏批次，可令 \(\delta_t=\delta_{all}/((t+1)(t+2))\)，使跨代总支出不超过 \(\delta_{all}\)；多个比较再预分配额度。候选选择与最终检验分离；同一 holdout 无限窥视、看结果追加样本或选择停止时刻会破坏该固定样本界，须另注册检查时点和支出。

## 6. 执行顺序及完成定义

1. 保留既有 1536 固定观测、八 head 的 native/saved verifier 资格及 source/library 绑定。按原 `next_pair_plan_v1` 连续执行六族各 512 步：共享 3072 次 head，两策略各自 MEM 状态合计 6144 宏事件；一 seed 的功能资格不冒充独立总体实验。
2. 新建明确 composite 合同，将原始输入、head 执行身份/输出、动作到宏映射、pair 前驱、epoch 与完整预算绑定到同一持久 intent。gate 由可信执行路径产生，owner 强制验证因果链；外部提供任意 receipt 不能获准。拒绝伪造原组件 context 或绕过 exact-type 检查。
3. 让真实 Rust owner 直接消费 composite：先保留 intent/资源，再调用原 HIA 核，原子提交状态、receipt 与成本账；CPU 执行本身不能冒充数据库原子事务。跨崩溃不确定调用保留 unknown/reservation，冷恢复、重放、旧 epoch 和回滚均需真实进程测试。Python owner 通过不等于此项通过。
4. 接入其余谱系的有界核和局部学习，完成各行验收后运行四臂消融，再启动预注册多代 RSI 对照。优先使用 heptaruntime Colab/Kaggle；每项保留冻结源码、环境、原始轨迹、失败记录、独立 verifier 和总成本。native Rust tests、实际生产消费与科学收益分别结算，未完成项保持 blocker。

## 原始文献

[1] [无监督预训练，Nature 2025](https://www.nature.com/articles/s41586-025-09180-y)。
[2] [单细胞转录组与投射组，Nature 2026](https://www.nature.com/articles/s41586-026-10424-8)。
[3] [树突向量教学信号，Nature 2026](https://www.nature.com/articles/s41586-026-10190-7)。
[4] [GLE 时空信用分配，Nature Communications](https://www.nature.com/articles/s41467-025-66666-z)。
[5] [兴奋/抑制平衡与局部误差，2026-12-08](https://www.nature.com/articles/s41467-026-79423-7)。
[6] [海马回放与组合规划，Nature Neuroscience 2026](https://www.nature.com/articles/s41593-026-02291-3)。
[7] [持续学习中的可塑性损失，Nature 2024](https://www.nature.com/articles/s41586-024-07711-7)。
[8] [临界动力学与持续学习，2026-12-18](https://www.nature.com/articles/s41467-026-79645-9)。
[9] [Darwin Gödel Machine，ICLR 2026](https://openreview.net/forum?id=pUpzQZTvGY)；[会议论文](https://openreview.net/pdf/98932dd098fa5b83419746439f3e35a4e3cf54a3.pdf)。

代码基准：研究树固定 `cbae9bf26407225452148539dc1cacf6b4ceea1c` 的 `scripts/hepta_cells/population.py`、`component_types.py` 和 `learned_gate/hia_qualification_v1/next_pair_plan_v1/PROTOCOL_ZH.md`。本协议不修改原 source freeze，不代替新 composite 的实现与资格记录。
