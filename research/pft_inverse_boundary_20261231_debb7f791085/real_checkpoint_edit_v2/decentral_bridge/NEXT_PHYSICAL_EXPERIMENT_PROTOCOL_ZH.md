# 两个物理 worker 的真实末行统计实验协议

状态：已形成可审查协议，**本研究链物理双 worker 实际执行为 0，HIA 绑定未完成**。本协议不申请云资源、不运行模型。运行前必须有真实 feature artifact、完整父模型重放、冻结源码/计划以及正常 host admission。

## 1. 具体命题和对照问题

验证两个物理 host 对同一父模型、同一 B、同一全局权重下的不重叠观察生成统计，聚合后的候选能否通过原始 H/K/R、真实 FP32 行、原 profile 和 action 保护门；同时测完整成本，允许分布式结果更慢或流量更大。

配置父模型和最近保留父模型分开运行、分开记账，不能混合 H/K/B、adapter 或原四/六 tensor mask。

首次 data-statistics 实验选择 soft weighted quadratic：

$$f(z)=\frac12\sum_{a=1}^{224}w_a(H_a^\top Bz-r_a)^2
+\frac{\tau}{2}(z-z_0)^\top(B^\top B)(z-z_0).$$

τ、z₀、全部权重、R/targets、范数预算和接受容差在观察分布式结果前固定。第一阶段保持FP64统计，不混入通信量化。若采用 global mean，每个观察权重为所保存的1/224，每个16输入分片的权重和按声明语义为1/2，不在worker内改为local mean。

central 对照必须是同一 soft 问题。已有 hard equality / margin QP 继续保留为不同方法的质量参考，不能将它们的耗时与 soft normal solve 直接当作同问题加速比。

## 2. 后端容量决策

完整基 q≥656，Typed exact V1 上限32。运行前选定并单独声明：

| 配置 | 要求 | 结论范围 |
| --- | --- | --- |
| 完整FP64统计 | 新host envelope/完整roster校验到位；实际资源和artifact预算通过 | 完整指定soft端口；不冒充Typed exact V1资格 |
| 有证明的等价压缩 | 报告谱、原H/K残差、恢复范数，完整计入压缩成本 | 声明误差内的等价问题 |
| 受限q≤32空间 | 预先公开编辑空间变化，验证物理映射 | 小空间接口及方法研究，不能取代完整端口结论 |

不得直接调大MAX_DIM而沿用旧资格。不得把192条margin不等式包装成data normal或parameter Gramian。

## 3. 两个真实host和分片

优先配置为一个获准ROG worker加一个HeptaRuntime正常Colab CPU600 worker，协调者在ROG。这个配置有一条远端统计往返；不能把两个本地进程或两个逻辑tag称为两个物理host。实际远端执行必须有worker/资源/回收receipt，只有plan或ready状态不足。

如改为两个远端worker，须变更协议version和通信计数。Kaggle若未通过正常准入，保留资源blocker，不把认证失败计为实验完成。

冻结construction顺序后，输入索引[0,16)归worker A，[16,32)归worker B，每个输入七个选项同属一个worker。Typed小空间配置再将每个worker分成四个microblock，每块4输入×7=28行。因此计数为 **2物理host、8逻辑块、32输入、224标量观察**，四者不能混用。

用短ID如`c000:o0`适配64字符上限；把到原row ID、horizon、option index和父身份的映射内容绑定到residual_layout。完整expected roster要求每个观察恰好一次，缺失或重复在聚合前拒绝。

## 4. 固定输入与合法资源路径

协调者冻结并分别绑定：

1. 原base/candidate/adapter、mask、源码、tokenizer和实际特征提取receipt。
2. 全H/K/R、global weights、唯一B及rank policy、prior/metric、原row IDs与分片列表。
3. SharedBindings全部15内容身份与正整数version、完整expected roster、每块admitted raw digest。
4. worker/协调者/checker源码、dtype、BLAS线程、wire、容差、错误预算和正常资源合同。
5. central/distributed完全相同的目标、选择规则、接受门和成本口径。

worker接收相同B字节，不自行重新SVD。若只发送投影A，要计入协调者生成A及验证A=HᵀB的完整成本，并说明本事件验证的是投影统计分发，未验证远端自主提取模型特征。

私有CPU600正常输入限制为每文件4MiB、总8MiB，source与输出也按原合同限制。按实际序列化文件检查。完整base不上传；不能偷偷拆基/模型文件、漏掉验证数据或更改合同来通过容量门。需要时先完成合法数学压缩、明确受限空间或使用正常获准的合适资源配置。

## 5. worker输出

每个worker只读自己的construction分片，核完整context、来源字节、代次、row/option顺序、全局权重切片和原始数据关系，再计算**未加prior**的S/g/c。

事件输出保留：原始统计、每文件实际字节/dtype/shape/摘要；context、source、事件和host身份；输入数、标量观察数、权重和、local_prior_count=0；各阶段CPU/wall、峰值RSS、读写与序列化字节；正常、失败或未知终态。失败时已发生工作不得记作零。

如果采用对称上三角FP64格式，事先规定浮点S的对称化规则。局部对称化再求和与先求和后对称化可能有不同舍入；central对照必须匹配规则并保留原始checker。Fraction canonical wire使用实际JSON字节，不能套用FP64理想payload。

worker不提交“自己解完整目标后的参数，让协调者相加”。该数据轴共享同一primal z，聚合对象是统计。

## 6. 聚合与原始接受门

协调者先核严格context和完整roster，拒绝重复、缺失、错父、错B、错prior/metric、错global weights、错version；随后按冻结顺序合并，只在共同聚合处加入一次prior。

Typed配置按正常source复算、canonical接收、solve、verify执行；每次重复求解和验证都计入成本。floating完整配置保留现有`check_sharded_solution`，从全H/K/R/B/weights/prior重算raw objective、gradient、保护泄漏和物理增量。它的原始观察重算可能占主要成本，不能在分布式路径删除而在central路径保留。

候选以父完整adapter加增量形成新因子，并通过：

1. `check_factors` 对原H/K与存储因子独立复核。
2. 实际batch-one FP32 base linear加两次adapter linear；合并矩阵不能替代原路径。
3. 原profile范数：父/候选分别FP32合并，再分别转FP64作差，检查层和global预算。
4. construction误差/margin/PRICE指标；保护PRICE与action logits、argmax翻转和非有限值。
5. 最终source、输入、候选artifact与回收receipt一致性。

soft最优点未必满足hard targets。若实际write/margin/norm门否决，保留失败诊断，不能把stationarity改称hard写入成功，也不安装失败候选。

历史开发输入只做无标签输出变化检查。独立留出资格为零，本事件不产生泛化收益、NDU全局收益或foundation训练成功结论。

## 7. central对照和成本清单

central使用相同输入、B、weights、prior、数值精度、序列化规则与独立接受门。保留单机直接raw solve和单机按两分片同序合并，区分分片舍入与网络效应。

| 阶段 | 必须测量的量 |
| --- | --- |
| source/输入准备 | 实际读、哈希、manifest、验证、保存字节与CPU/wall |
| 特征取得 | 本次base载入、完整forward、捕获、序列化；共享阶段单列并公开分摊 |
| 基与投影 | K分解、rank决定、B/M、A生成/分发；cold和复用状态 |
| 生命周期 | admission、排队、上传、启动/import、inspect、collect、release的wall |
| worker | 各host CPU/wall/RSS、统计构造、序列化、来源重算、失败尝试 |
| 网络 | 实际上下行/协议字节、消息数、往返wall，含B/H/身份与artifact回收 |
| 聚合求解 | parse/context/source checks、prior、分解、恢复 |
| 验证 | 原始checker、FP32行/action、norm、保护与输出artifact |
| 故障收尾 | 重发、重复拒绝、失败/未知事件消耗、终态确认、资源释放 |

不同host的monotonic clock不能直接相减；网络往返使用协调者时钟，各host CPU/wall独立记录。CPU和重叠wall分开，嵌套阶段不可重复相加。单次事件不能推导p95、稳定吞吐或故障恢复性能。

同时给出从资源申请开始的cold end-to-end，以及真实已有同一feature/basis的warm incremental；后者须记录复用次数、失效条件与前处理摊销。禁止把分布式前处理藏入另一任务。

`COMMUNICATION_BUDGET.json`只是预声明格式算术。q=656时远端统计加z约1.73MB，大于同一分片的raw投影约0.59MB，还未加约4.03MB共同基。这一尺寸允许验证正确性，但不能提前宣称低通信优势。

## 8. 完成条件和HIA下一步

功能阶段要求两个真实host的完整终态、完整roster、同问题central对照、原始checker与FP32门全部通过，并回收证据、释放资源。候选若被质量门否决，执行闭环可完成，模型改进blocker仍开放。

性能结论只能来自完整生命周期实测。数据分片、两个逻辑贡献或统计一致，不证明去中心化权重保管、采用授权或收益机制完成。

HIA另行绑定矩阵布局、字节序、舍入、reduction次序、ABI、异常/回滚和原始checker，运行同一数值问题的native cold/warm对照。HIA实现有新implementation/version身份；不能把Python Fraction内核或编译成功当成原生性能结果。
