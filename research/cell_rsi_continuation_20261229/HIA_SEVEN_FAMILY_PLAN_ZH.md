# 七类 Cell 的 HIA 实现与验收路线 v2

日期基准：2026-12-29，America/New_York。本文是新的开发方案，不修改旧协议、失败记录、源码冻结或历史执行计数。七族机制、接口和阶段中标为“拟议”的内容尚未构成已安装能力。

## 1. 先固定判断：保留框架骨架，补真实机制与宿主闭环

Hepta 应继续使用已有 typed Cell、唯一写入者、journal、checkpoint、fence、后继 generation 和执行 owner，补齐可测试的专门机制与普通请求接线。暂没有证据要求推倒这些所有权与持久化骨架；需要重构的是尚未闭合的状态/端口组合、具体学习生产者、采用事务和宿主安装。

工程干细胞首先是一套共同生命周期和契约，已有 Sparse / Temporal V1 / Temporal V2 是可执行基线。HCSN 可以成为共享动力学核心的候选，但须先具备真实持续状态、准确迁移和目标 profile 资格。精确 episode 存储、感知编码器、读出、技能与评价权威各有不同职责，不能全部归约为一个未验证的 HCSN 状态向量。

**七个 family 不等于七种已验证的认知机制。** 当前分类准确映射如下。

| Family | 合法主角色 | 已有机制或骨架 | 本轮仍不能推出的结论 |
| --- | --- | --- | --- |
| Perception | Representation | 输入/角色/参数绑定、特征 reader、数值 head | 已有通用跨模态语义和新模态保持 |
| Memory | MemoryRead | 独立 partition、checkpoint/history、重放 | 已有选择性写入、巩固和技能组合收益 |
| Prediction | Predictor | 持续 Temporal 状态；V2 保留 authoritative Q61 | trace 平滑已等同动作条件世界模型 |
| Control | Value、Decision、Planner、Router | 决策/abstain、数值 router、有限 NDU 路径 | 已有高效规划、局部信用和动态组织优势 |
| Action | ActionProposal | 绑定身份与成本的提案/决策 | 提案自动拥有外部效果权限 |
| Verification | Evaluator | 指标/单位/证据与 committed decision 绑定 | 自评分或历史 fixture 已成为独立任务评价 |
| Learning | Plasticity | typed update、credit/plasticity、proposal owner | proposal 已自动承担 selection、installation、promotion |

Communication 可绑定每个明确 family，合计十一种 role、十七种合法 family-role 绑定，不是第八类。Mixed 是核组合，role wrapper 绑定职责与身份；它们不额外创造七种学习动力学。基础入口见 `codex-rs/hepta-neuron/src/{cell_role.rs,cell_kernel.rs,cell_update.rs,cell_split_typed.rs,cell_population_genesis.rs}`。[原固定审计及算子规范][S1]

初期不预设一个生物学“正确细胞数量”。先为任务需要实例化合法绑定，再在同参数、同总工作量、同通信和存储预算下比较 K=1/3/7/自适应实例。只有表示冲突、保护约束、容量或信用隔离的可测需求，才是新增实例的理由。新增类型则应以现有族无法表达的独立状态/端口/更新机制为依据。

## 2. 现状账本：安装、源码、历史执行、拟议接口必须分开

### 2.1 本阶段末再次观察的 live HIA

根代理在本阶段末再次执行 describe/read，观察与既有审计一致：

- manifest：`e9525cc95adda2b6a3600f56c1f710dad75708733dfd114104622cf754a68e53`；
- catalog：`e2f7a2377812edd8fe500e27da70aa702ca5be16fe9510f7feb405b6e5ec84a9`；
- selected backend：`18cdaa12f5fec3c6068fba5ee203b800fa9b6032a997038638e7c06d2b2f2b76`；
- selected compiler worker 为 hosted-python；
- whole_worker_self_hosted=false、whole_native_delivery_qualified=false；
- 独立 native checker 默认 entry 为 unsigned scalar、acyclic、无 borrowed/foreign，最多64操作；额外 scalar-call profile 也没有 resources/foreign。

已有 Core v1–v9、Linux x86-64 object/shared 输出，不能直接推成任意状态核已通过 Core→最终机器码 refinement。默认整数/布尔/byte-buffer profile，也不能替代另行选择并资格验证的软件 F64 / SSE2 profile。后续必须保存根本轮精确 readback；本文不以 moving source 或新研究报告替换安装身份。[S2]

### 2.2 应承认的实际进展及其边界

- 真实 Worker bridge 已把泛型 kernel 贯穿 prepared 输入、执行、编码与恢复；Sparse 兼容入口保留。本轮进一步覆盖 pending result 的实际进程中断恢复。
- bare 与 role-bound Temporal V2 已有 exact checkpoint split、parent fence、child genesis/cold reopen，Q61 bits 保持；不覆盖 Mixed/HCSN 的任意迁移，也不等于生产路由已切换。
- Agentd evaluated ranker 已修复 canonical model identity 与 payload byte digest 混淆，保留独立 selection/rollback 和真实 evaluation owner。加载、普通读取、最终使用、冷重载均重新检查当前评价数据；真实 correction 和并发消费回归已进入本轮测试。Agentd全范围342项通过是工程证据，不能作为任务收益证据。
- 持久上下文C、快态、slot的实际HCSN研究已存在；它尚未成为带 typed journal、迁移和普通 Agentd 安装的生产 CellKernel。
- 14f 的小型 margin / two-cell / mac32 原生结果真实存在；guarded mac32 保存471个唯一输入、两侧942次 native调用，required claims通过但 baseline=candidate、outcome=unchanged。151元素聚合的数组遍历、进位、符号及最终舍入仍有 host 部分。[S3]
- 81dd 的条件恢复链真实完成 native patch→HIA拒绝→native restore，恢复9,988 B；但重放已知历史输出，分类0/3→0/3，新模型前向为0，无active pointer或生产激活。[S4]

源码合入、Rust通过、数值对照、HIA组件资格、目标执行、采用和已安装 release 是不同状态。每项交付应明确标记其中哪一个状态取得证据。

## 3. 共同干细胞合同与四种端口

下表是下一版接口合同要求；描述名不是当前已经安装的 MCP 函数。

| 合同 | 必须绑定的字段或规则 | 写入与拒绝边界 |
| --- | --- | --- |
| 身份/谱系 | cell ID、family-role、kernel kind、generation、objective、capability profile、parent/genesis、状态schema | owner核对；不允许用同shape替代语义或更换Communication所属family |
| 状态 | authoritative快态、参数版本、局部信用、长期存储句柄、预算状态；定义字节序/dtype/长度 | Q61由完整状态恢复，不能从Q24投影重建；HCSN须包含完整readiness及所有持续C/slot |
| 数值 | 值域、舍入、溢出、拒绝、dt单位、投影/观察语义 | 模型dt和评价时钟分开；不隐式混用ms/μs；越域拒绝，不静默夹紧冒充原算子 |
| 一次step | 输入身份、预期generation/journal head、输出、费用、pending/committed状态 | 原owner唯一提交；中断后恢复已完成结果，避免重算或重复效果 |
| 版本采用 | candidate/source/payload/canonical model identity、评价cut、选择授权、目标generation | 候选自身不能授予采用权限；当前评价撤销/纠正导致消费关闭 |
| 有界资源 | 输入/状态/输出字节、维度、循环次数、调用次数、内存、CPU和I/O费用 | 先做host admission，HIA内部再次校验所需前提；失败也计费 |

四种端口分别承担：

1. **数据端口**：带时间、来源、编码器/表示版本、dtype、shape和预算的只读特征或预测。必须约定 latent 语义；相同shape不代表两细胞表示对齐。
2. **教学端口**：绑定真实 decision/episode/outcome、观察者、目标单位、延迟/删改状态的监督和信用。使用当前owner的有效投影，不把历史receipt当成永久有效数据。
3. **调制端口**：有界且有单位的学习率、readiness、资源或资格迹调制。它不授予额外工具权限；若改变动力学系数，原稳定性资格必须相应重验。
4. **结构端口**：分裂、休眠、恢复、替换和退出的提案。由结构owner执行fence/genesis/事务，必须先证明具体状态映射和新预算，而非直接变更运行中的角色标签。

拟议第一批 profile 使用小而明确的形状，例如单核宽度≤32、候选动作≤16、rollout≤8步、一次检索/回放≤256条。它们是便于完成证明和真实验收的新预算，不是当前服务支持这些数组核的声明。每个具体profile仍须冻结精确上限和字节布局；禁止一次扩大为任意shape解释器。

## 4. 七族逐项开发计划

### 4.1 Perception：从数值head到可保持的表示学习

**下一机制。** 固定首个真实模态encoder及表示版本，先接事件驱动的归一化、局部仿射适配器、误差/新颖度输出。通过保持门后再学习新模态或增量表示；输入编码的变化必须使下游依赖显式失效。不能把七个固定特征的ridge head包装成完整感知系统。

**拟议HIA算子。** 有界特征校验、归一化/点积、冻结表示上的仿射适配器、输出误差与有限统计。完整encoder暂由其已验证执行路径承担；exp、norm、sigmoid、矩阵投影等须逐项选择正确数值profile，不能继承renewal小核资格。

**状态/端口。** 保存输入统计、适配器版本及可选HCSN快态；数据端口包含编码器hash和表示版本，教学端口提供实际模态标签/误差，调制端口只影响声明的适配范围。缺失输入、异常dtype、非有限值、旧编码器版本必须明确拒绝或按冻结缺失协议处理。

**验收。** 首先在两个明确分开的真实模态上测同模态保持、新模态迁移、噪声/OOD与延迟。基线包括冻结encoder无适配、同特征线性/ridge适配、同预算MLP及标准递归/状态空间模型。所有编码、统计构建、重编码下游数据和保存适配器的成本计入；混合指标改善不得掩盖单模态退化。

**依赖/退出。** 依赖共同表示合同及Verification。退出要求：真实普通输入使用新版本、旧模态门通过、重启恢复一致、比明确强基线有预注册终点上的收益。只有affine算子通过不算此族能力验收完成。

### 4.2 Memory：精确episode与可塑连续状态分工

**下一机制。** 将精确episode/journal存储与有界连续上下文分开：实现选择性写入、定量遗忘/巩固、来源撤销后的失效、检索与回放。HCSN持续C/readiness可承担局部连续记忆候选，不能替代需要逐项精确恢复的事实存储。

**拟议HIA算子。** 有界context advance/reset、确定性address/score计算、有限top-k和回放聚合。先将连续状态核与SQLite/ledger owner分离；HIA不直接取得任意存储或文件权限。

**状态/端口。** 完整快态、readiness、持续C/slot、memory partition句柄、编码器版本、写入/巩固watermark。数据端口输出带来源的内容和检索分数；教学端口依据实际后续使用结果更新写入/回放策略；结构端口只有证明全状态映射后才允许分裂。

**验收。** 延迟回忆、相似内容干扰、来源纠正/删除、顺序重排、重新组合技能和冷恢复。强基线包括当前精确memory、相同总容量的FIFO/LRU/向量检索、静态和可学习回放；总缓存、通信和查询预算相同。计入索引、编码、失效传播、回放、WAL和重启成本。

**依赖/退出。** 依赖typed状态和真实数据owner。归一化低通+binary readiness的联合收缩门只覆盖其明示机制，不能扩展成任意raw-theta记忆收缩证明。退出还需在相同存储预算下产生回忆/组合任务收益，且纠正后的内容不能通过旧缓存继续消费。

### 4.3 Prediction：固定Timeline上的Q61与动作条件预测

**下一机制。** 保留Temporal V2作为准确持续状态基线，再接动作条件一步预测、有限rollout、残差及校准置信度。trace本身是时间状态，不直接等于世界模型。

**拟议HIA算子。** 首个目标是完整固定Temporal V2单坐标更新，而非替代性的乘加helper。其既有规格为40-byte输入、24-byte输出、421条静态Core操作、102轮恢复除法，保留authoritative i128/Q61和独立Q24观察。

**固定Timeline与阻塞。**

| 次序 | 已有/待做 | 退出条件 |
| --- | --- | --- |
| T0：历史冻结 | admission/ELF成功；lowering_refinement=unsupported；512 prepared、0 native workload | 保留原结果，不能标为执行通过 |
| T1：checker实现 | borrowed byte入口的范围、别名、生命周期、读写分离；定长循环归纳/终止；完整商余数、向零舍入、i128表示及machine状态保持 | 独立checker对真实421-op/102轮候选产生原objective要求的claim |
| T2：完整对象绑定 | 同一Core、object、最终ELF、target、ABI、profile和编译器身份 | 全部required claims有效；不删除claim、不只把64上限改大 |
| T3：真实native workload | 原冻结512 cases及全部边界/拒绝控制 | 实际执行与Rust exact参考逐项一致，0新增skip；含完整低位和长序列恢复 |
| T4：动作条件任务 | 有界动作输入、预测残差、置信度和rollout | 相同成本下胜过Temporal/Sparse及标准递归基线，且闭环任务收益成立 |

当前live acyclic unsigned-scalar checker仍不覆盖T1。这个阻塞不能靠延长实验或多分配计算资源消除。borrowed+bounded-loop qualification未完成前，生产预测沿已验证Rust路径运行，并明确记录host/native边界。

**状态/端口。** 完整时间状态、上个动作和输入版本、模型残差/置信度统计；输入动作必须属于已声明动作空间，输出包括预测范围、horizon、单位和不确定度。变输入保护使用每个实际\(A_u,C_u\)及更新后\(C_uA_us\)索引；分别验证恒定输入不能替代任意混合词保护。

**验收。** 延迟/非均匀dt、长序列、重置、动作切换、未见组合和扰动。除Q61逐位对照外，任务端比较一步和多步误差、校准、下游成功率及完整rollout费用。有限字母表理论/有理数参考与真实HCSN Float对照分开报告，尚未执行的混合输入协议不能提前计为通过。

### 4.4 Control：把Value、Decision、Planner、Router的职责做实

**下一机制。** Value输出带单位和不确定度的继续值；Decision保留完整候选集合及显式abstain；Planner做预算内rollout；Router根据实际预测与费用分配计算。每个角色须有独立消融，避免把同一个分数重复命名为四种机制。

**拟议HIA算子。** 有界候选评分、费用/风险聚合、固定law的NDU数值核、有限route/plan评分和确定性选择。真实effect选择仍由既有decision/执行owner授权。

**状态/端口。** 当前目标、候选集合身份、资格迹、预算账户、规划状态、固定law/profile版本。每次selection绑定模型和数据cut；abstain、候选顺序/完整性及成本不可省。局部向量credit与标量广播、随机打乱credit作等资源对照。

**验收。** 真实有成本任务上的成功率、拒绝质量、规划收益、尾延迟、费用和风险。强基线是当前静态策略、mean/expected-value、当前router、相同rollout预算的搜索及适用任务的标准agent流程。分开报告任务/模态，不能以共同NDU增益覆盖语音或其它子目标退步。

**依赖/退出。** 依赖Prediction、Verification和Action反馈。81dd凸编辑器仅适用于固定law/表示和凸有效权重域；双可变LoRA、encoder变化、联合离散策略及无限Reset不自动满足。下一实现应是一个确实符合条件的有界模块及可独立核对的可行性/最优性差距，而不是重新包装历史反传训练。[S5]

### 4.5 Action：提案到真实结果，但权限仍属于执行owner

**下一机制。** 形成有界技能/动作提案、真实结果观察和可复用技能状态；将预测效果与实际效果偏差送回Prediction和局部Learning。提案内容和执行权限分离。

**拟议HIA算子。** 确定性动作参数校验、有限成本计算、提案编码及结果特征抽取。网络、文件、进程和外部服务效果由已有执行owner/工具适配器处理；HIA数值核不直接扩大权限。

**状态/端口。** proposal ID、generation、目标、所需capability、预期费用/效果、durable pending/result。数据端口承载提案；教学端口只能来自实际观察。unknown-effect必须保留原请求身份与诊断，不盲重试。

**验收。** 先在可重复环境验证，再在已授权的有限真实操作中验证：正常、拒绝、超时、中断、重放、代际切换、重复效果防护。基线是相同工具/权限/预算的当前执行路径和标准agent。计入工具等待、网络、失败、恢复与外部效果核对成本。

**依赖/退出。** 依赖Control、既有executor和Verifier。Worker pending-result恢复不证明任意外部工具幂等；每个effect adapter要有自己的结果与恢复合同。81dd原生工件恢复仅关闭已知历史拒绝分支，接受/激活及生产crash recovery仍单独验收。

### 4.6 Verification：从数值检查到独立任务评价

**下一机制。** 构建与候选生成隔离的评价数据和真实结果连接，分别检查新收益、旧能力保持、费用、当前授权及环境效果。Evaluator role不能把候选自评分升级为独立证据。

**拟议HIA算子。** 有界有限值/单位校验、原子指标、确定性聚合、严格比较与状态字编码。现有HIA质量/聚合小核可作为组件；完整任务指标与来源真实性仍依赖真实执行和typed owner，不由一个数值gate包办。

**状态/端口。** 预注册协议、冻结输入/候选/基线、独立身份、dataset snapshot、评价有效期、confidence及结果来源。当前evaluation ledger仍是权威，历史receipt只是身份绑定。

**验收。** 真正独立的新任务/时间窗、保留集、变分布数据及已知负控。必须拒绝错owner、错canonical/bytes身份、过期/信任轮换、纠正/撤销、错profile和伪造执行计数；尤其覆盖加载后、普通read后、final-use前的变化。已有Agentd v4的真实correction与并发writer顺序是基础工程回归，不能代替模型质量实验。

**依赖/退出。** 所有会产生后继采用的路径都依赖本族。退出要求评价能分辨无效候选、历史训练暴露和新收益，且最终使用仍重新确认current cut。数值比较正确、日志自洽、旧实验重放分别报告，均不当成新增独立观察。

### 4.7 Learning：接通普通请求的生产者、采用和后继

**下一机制。** 各族保有局部统计/资格迹/回放；Learning协调更新规则、候选和改进器元状态，不集中接管全部参数或评价权威。先把一个真实生产CellUpdatePort与有效decision/outcome连接，再逐步扩大编辑范围。

**拟议HIA算子。** 有界局部credit、受保护读出/低秩适配编辑、候选统计与精确可行域检查。先固定编码器和body，后验证body/结构编辑；候选重新序列化后再核对实际精度、保护和预算，不能只核对理想实数增量。

**普通Agentd必须补齐的明确缺口。** `hepta-agentd/src/{config.rs,runtime.rs,plasticity_runtime.rs}`的默认invocation provider为None；真实proposal owner不承担selection/installation/promotion。新的evaluated ranker提供可用且current的消费边界，但不是自动训练和安装系统。下一最小安装应由host显式选择一个合格profile，依次完成：

1. 普通请求真正调用选定Cell，生成有身份与成本的decision及真实独立outcome。
2. 生产typed update port将其变为局部credit和有界候选，绑定当前参数/数据/目标世代。
3. 独立评价完成保持、收益和成本门；冻结selection及当前evaluation owner。
4. 采用owner以事务推进选中工件/参数与generation，保留父代恢复资料和拒绝记录。
5. 后继普通请求及新进程从durable选择状态加载新版本，确实表现为候选，而非继续用旧cache。
6. 后续纠正、撤销或回归按原合同关闭消费并请求新的有效采用/恢复；不能用旧receipt强行自动恢复。

**验收。** 同数据/候选/总预算的冻结更新器、常规微调/优化器、受保护编辑和随机/空编辑对照；比较学习速度、旧能力保持和有效后继比例。只改参数、只提交proposal或只在专用runner中成功，都不算ordinary loop闭合。

**依赖/退出。** 依赖所有者和Verification先行。HCSN或Mixed仅在自身state/journal/migration资格完成后才进入同一宿主链；已有Temporal role split不向其自动泛化。

## 5. HCSN readiness、状态算子与证明对齐的独立主线

不能把理想ODE、源码实数图、精确二进制有理系数递推和逐操作Float执行混为一个过程。

1. **冻结实际单层算子。** 从真实\(db,g,rb,da,ra\)定义\(b'=db\,b+g\,a+rb\)、\(a'=da\,a+ra\)，保存完整初态和token先更新后读出的顺序。持久C、slot、reset和任何投影都明确列入状态/依赖。
2. **处理源码分支。** stable-duration升级与near-integral多项式、Python常量及实际dtype独立绑定；近gap分支不能无条件等同\(\exp(G)\)。旧model pin/旧ELF的资格不能直接继承新源码。
3. **稳定性只认证声明机制。** binary readiness+归一化低通的共同范数检查、真实HX约束和一般margin gate分开；任何raw-theta、改变反馈增益/输入律的扩展重新给出条件。有限trace或默认数值rank不替代全域证明。
4. **完整生产状态。** 为HCSN定义typed CellKernel checkpoint/journal和确定性decode，再做新进程恢复、reset、分裂/迁移映射。先复用当前owner骨架，不增加任意checkpoint setter。
5. **HIA逐项资格。** 标量renewal已有有限历史执行；channels、exp/sigmoid、norm、projection、heads和完整网络是另外的算子集合。对每个实际profile绑定source、Core、object、final image、ABI和必需claim，记录仍在host的步骤。
6. **真实任务。** 把准确数值/状态资格与任务学习分开：相同初态、相同输入词、相同成本下比较真实HCSN、标准递归/状态空间/MLP及冻结基线。局部收缩、输出相等或有非零保护方向都不自动意味着更高任务效用。

## 6. 全部实验统一计算完整成本

每个候选同时保存冷启动与热态结果，不只报最后一个小核：

- 数据获取/去重/划分、tokenizer/encoder与表示统计；
- 父代读取、拟合、梯度或解析求解、所有搜索试探、失败/拒绝候选；
- 源码生成、编译、link、refinement/checker、资格样本、人工或自动协议检查；
- HIA/host调用、实际模型前向/反传、循环次数、内存峰值、I/O和通信字节；
- 评价、保存、WAL、采用、后继加载、冷恢复、回滚；
- 云排队、启动、运输、collect和release；计算时间与总墙钟分别记录。

以冻结目标、数据、源hash、profile、硬件与随机种子配对比较。CPU/GPU工作量、参数量和训练预算分别给出，不用其中一个代理全部实际成本。历史NDU实验的72次试探/48次拒绝应保留；其共同U改善不能覆盖语音指标变差。[S6]

计算优先使用HeptaRuntime现有Colab/Kaggle路由：先readiness再冻结账户、请求ID、CPU/GPU profile和source manifest；CPU数值/数据门不预占GPU。确认无远端效果才允许换账户重新计划；unknown-effect保留同ID诊断，不盲重试。当前已资格的native ABI或Rust依赖若只在x230/ROG满足，应单独使用其隔离任务并说明原因，不能把Colab数值通过写为这些native目标通过。

## 7. 按退出条件推进的实现顺序

| 阶段 | 主要产物 | 退出条件 | 后续解锁 |
| --- | --- | --- | --- |
| P0：身份与当前性 | 源/安装/profile/状态合同；完整现状账本 | 每个声明有可追溯身份；拒绝/历史失败保留；新门没有skip替代通过 | 所有并行开发 |
| P1：ordinary最小闭环 | 一个真实生产update port、评价owner、durable采用/后继加载 | 普通请求学到候选；独立门决定采用；冷重启后普通请求确实使用新世代；纠正/过期关闭 | 有任务效用的受控持续学习 |
| P2：Q61 HIA blocker | borrowed+固定循环独立checker及完整目标receipt | T1–T3全部满足；真实512 workload执行而非prepared；精确状态恢复 | qualified Temporal native执行 |
| P3：HCSN生产状态 | 完整readiness/C/slot与typed journal、映射、数值profile | 参考与实际算子对齐；所有状态可恢复；必要稳定性条件通过；迁移无越权 | HCSN候选进入同一ordinary宿主 |
| P4：七族专门机制 | 各族至少一个明确定义的有用机制与typed端口 | 本族强基线/消融/保持/完整费用通过；跨族表示和单位一致 | 动态组合与分化 |
| P5：组织与分化 | 预算内新增实例/退役/通信和信用 | 等总资源下优于固定组织；证明或测明保护/容量冲突，真实fence/genesis和后继消费 | 受控多代改进 |
| P6：改进器的多代对照 | 冻结更新器与自修改更新器的独立谱系 | 新任务族上，后代改进器单位预算的有效改进能力提高，保持/费用/恢复门持续成立 | 限定任务域的递归改进结论 |

P1与P2可以并行；已有Rust执行不能被HIA blocker无谓阻塞。P3可先取得参考/状态结果，但在相应native门通过前只报告host执行。Verification与各阶段同步建设，不留到最后补一张评分表。

每阶段都按“推导/反例→冻结协议→实际运行→保留失败→最小修复→复验→接入后继”连续推进。源码准备、profile资格和实验结果分别更新，不能把长时间占用资源或重复定时任务计作blocker闭合。

## 8. 最终RSI对照必须测量改进器，而非只数代数

先完成多次冷重启和版本切换的工程谱系，再冻结正式科学协议。确认实验应包含多个独立谱系、多个新任务族和至少跨越多次采用的连续世代；样本量、种子数、世代数及停止规则在观察确认集结果前按功效/预算冻结。五代或十代本身不是RSI证明。

每代同时比较：

- **任务效用**：新世代在封存新任务上的收益、旧任务保持、成本与尾延迟；
- **改进器效用**：给第g代改进器与固定初代改进器相同新任务、数据、工具权限和总预算，看其产生的合格后代是否更好/更省；
- **组织必要性**：相同总资源下固定单体、固定分化、自适应分化；避免把更多内存或通信误认成仿生优势；
- **真实性**：后继从durable采用状态启动并实际消费新版本，拒绝候选、失败执行和恢复事件完整进入分母；
- **独立性**：生成、选择验证和最终确认分离；长期选择不能反复消费同一封存集，历史训练暴露明确标记。

至少保留冻结无学习基线、冻结更新器、同预算传统训练/搜索、随机或无效编辑负控，以及适用任务的强agent基线。各基线使用相同可用模型、工具、权限和成本口径；不能仅与刻意弱化的父代比。

若只有权重适配改善而改进器没有提升，结论是持续学习或局部自适应。若在预注册任务域内取得多代改进器优势，可以报告该有限范围的递归改进证据。它不自动证明开放域“真正RSI”、七类机制的唯一性、全部原生，或全面超越所有现存agent范式。

## 来源与当前性说明

[S1]: https://github.com/TrillionniumFoundation/hepta-private-ci/tree/1601d5cf577c831acc2fba584b31420df6db7bee/research/cell_rsi_audit_20261229
[S2]: https://github.com/TrillionniumFoundation/hepta-private-ci/blob/1601d5cf577c831acc2fba584b31420df6db7bee/research/cell_rsi_audit_20261229/RUNTIME_HIA_AUDIT.md
[S3]: https://github.com/TrillionniumFoundation/hepta-private-ci/blob/14f3088db850d9e957c0adb6a6f9bb6471dfc3f4/research/hcsn_continuation_20261229_r2/HIA_NATIVE_ZH.md
[S4]: https://github.com/TrillionniumFoundation/hepta-private-ci/blob/81ddffff7980820f6afde14c5afeaceb281fecd4/research/wsp_checkpoint_bridge_20261229_c072/conditional_native_restore_replay_v2/README_ZH.md
[S5]: https://github.com/TrillionniumFoundation/hepta-private-ci/blob/81ddffff7980820f6afde14c5afeaceb281fecd4/research/wsp_checkpoint_bridge_20261229_c072/NDU_CONVEX_WEIGHT_EDITOR_DERIVATION_ZH.md
[S6]: https://github.com/TrillionniumFoundation/hepta-private-ci/blob/81ddffff7980820f6afde14c5afeaceb281fecd4/research/wsp_checkpoint_bridge_20261229_c072/ndu_global_training_audit/README_ZH.md

本阶段最新live readback与本轮Rust source/test身份由根代理随交付清单绑定；旧固定链接仅支持相应历史范围。本文没有将81dd之后尚未审阅的研究、未安装的新compiler或待执行混合输入HCSN协议计入已通过能力。

