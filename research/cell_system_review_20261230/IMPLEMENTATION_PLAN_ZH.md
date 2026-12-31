# 七族 Cell 的具体研究与 HIA 实施顺序

日期：2026-12-30。本文是依据当前源码和本轮真实执行制定的下一阶段方案；已完成的工作以 [REVIEW_ZH.md](REVIEW_ZH.md) 和对应执行结果为准。

## 1. 两个明确区分的接线对象

最新 main `6d341283` 新增的 **leased_stem** 已有2层×64宽的完整动态消费者、15模式单位增益theta记忆、显式事实槽、HIA binary64仿射状态算术和SQLite研究owner。生产接线优先复用这套较完整的状态/版本路径，把核和状态迁入既有Rust owner；不新增另一套生产权限系统。它的最终回执任务由精确事实槽决定，神经动力学的因果收益仍待实证。

本轮 **IntegratedHX → opposed renewal → raw-theta memory → probability readout** 是另一条明确数值语义的候选路径，已执行streaming、原生memory consumer和完整整数状态。它采用raw gain和111模式；leased stem采用单位DC增益、15模式和binary64状态。二者的renewal方向、时间定义、参数、状态和checkpoint不能混用。本轮Q48实现不能直接替换leased stem的低通记忆。

这两个工程对象共同进入生命周期接口及同预算任务比较，不预先决定最终最佳foundation model。先在当前可真实执行的小规模参数上获得任务收益，再扩大宽度、模式数和实例数。100M/500M/1B参数工件、实际知识、可塑性和完整原生性能分别验收。最新源见 [leased_stem说明](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/6d341283fb8c4eda5b147f77b4c8fb09c7e305ef/tools/hcsn/leased_stem_20261230/README_ZH.md)。

profile 至少包含以下不可变字段：

|对象|须固定的内容|当前落点|
|---|---|---|
|结构|输入 schema、width、mode 数及顺序、各profile的renewal/memory/readout方程|研究模型与新的 profile；不能仅用 family/role 名称代替。|
|参数|完整 encoder、renewal、normalization、head 参数身份和共享范围|现有 model state_dict 是实验参数；生产需接现有 artifact/parameter owner。|
|状态|leased stem的b/ready/低通q/事实槽，或IntegratedHX的z/ready/raw q words；版本与形状|两套状态分别定义；新exact Q48 codec只解决后者memory的整数状态。|
|时间|事件顺序、clock domain、内部renewal时间和外部elapsed、reset/timeout语义|leased stem的elapsed=0仍推进renewal；固定实验dt不能代替生产时钟合同。|
|执行|HIA source/Core/image、compiler、平台、合法数值域|本轮native覆盖Q48 scalar memory；最新main另有binary64 affine，两者分别验收。|
|学习|可编辑字段、eligibility 状态、教学输入、预算和候选谱系|复用泛型更新提案；增加实际 learner 和后继消费者。|

重新加载 memory checkpoint 只检查该数值 profile，并不能证明整套模型参数、外部时间或 owner lineage 相同。生产 checkpoint 必须绑定这些完整对象，再进入既有 durable journal。

## 2. 保留共同干细胞接口，允许不同内核

共同接口是 `CellDefinitionV1<K>`、typed checkpoint、状态 owner、角色/谱系和更新生命周期。先保留两类可学习模板：

1. **表征/读出模板**：共享编码器加任务或角色读出，可有稳定底层与快速上下文通路。
2. **事件状态模板**：显式时间状态、输入条件化动力学、eligibility 和受限更新位置；HCSN、Temporal V2 与成熟小型序列核分别实例化。

精确事实、操作身份和原始证据另用 MEM 原语保存。它们可以有 HOLD 方向，不应为追求所有状态收缩而衰减或丢失。共同接口不要求参数量、时间尺度、更新算法或每个 cell 的方程相同。

七族、十一个角色、十七种允许绑定先保持。实例数量由任务净收益和全成本决定；先比较共享、独立读出和少量专门化实例，再按可测负迁移拆分。不得把增加 role 标签、复制 checkpoint 或增加 parameter count 直接计作能力提升。

## 3. 每族的研究问题与具体开发对象

|族|下一项可证伪研究问题|最小实现与HIA依赖|独立关闭条件|
|---|---|---|---|
|PERC|稳定底层加快速上下文，能否在新来源适应同时保留旧来源？|版本化输入编码、矩阵/RMS/gate/readout；显式区分 forward 与可塑性开关；绑定实际权重。|未见来源/模态/噪声下，同输入同总预算胜过固定 encoder 和成熟小型模型；学习冻结与执行冻结分别消融。|
|MEM|精确事件存储、theta 动态记忆和可学习检索分别提供什么收益？|HOLD/WRITE/RESET、可寻址证据、完整整数 q checkpoint、版本化检索读出；再迁移bank循环与readout。|延迟消费、纠错、撤回、模式重排拒绝、冷恢复和低位状态连续；事实保真与任务收益分别测量。|
|PRED|显式 Δt 与 renewal 是否改善未见时长和部分观测预测？|固定事件方程、系数生成、状态更新、概率读出；只用实际发生的后续 outcome 配对标签。|时间外推、校准、重置/first-passage 和下游决策收益；与 GRU/SSM/MLP 或简单过程强对照，保留未胜出的结果。|
|CTRL|Value/Decision/Planner/Router 的分工能否减少干扰并提高全成本净效用？|合法动作 mask、价值及成本读出、有界展开、候选路由、预算；NDU 研究必须保持其实际数学范围。|真实任务中的价值排序、规划长度、固定/打乱路由对照、拥塞及尾延迟；小状态误差须传播到动作 margin。|
|VERIFY|独立 evaluator 能否可靠区分有效改进与选择噪声？|原始结果读取、固定评分、失败/成本归并、版本身份；复用既有 ledger，采用依据可外部复算。|未参与候选选择的未来结果、完整失败记录及预定统计门；自报预测或自身journal摘要不充当独立 outcome。|
|ACT|新策略在执行、丢ACK和重启后是否保留正确效果？|有类型动作提案、现有最终执行 owner、操作身份、deadline、实际执行回读；HIA先覆盖参数编码与前置检查。|真实执行与冷恢复；已提交操作先按identity观察，禁止在FinalUse已消费后盲目重复效果。|
|LEARN|定向教学/局部编辑是否比同预算固定更新器产生更好后代？|eligibility、教学端口、参数差量、完整next-snapshot；实际调用 `propose_cell_update<K>`，随后独立评价、采用和消费。|冻结/打乱教学、同预算BP/直接解/搜索对照、旧能力保持；改进器本身再进入三代交叉验收。|

通信是各族具体端口，不新增“万能通信细胞”。抑制、竞争和资源调节先落在 CTRL/Router、LEARN 和 VERIFY 的现有责任中；有独立功能与收益证据后再决定是否需要新亚型。

## 4. 生产接线的依赖顺序

### A. 输入、参数和 typed kernel

`codex-rs/hepta-neuron/src/cell_kernel.rs` 的 `CellKernelTickV1` 目前仍别名到 `SparseTick`。先审定 HCSN 所需输入与教学端口；能由 encoder 正确产生的继续复用，语义不兼容的采用显式新版本。随后为具体 HCSN 状态定义关联 checkpoint，并扩展 `cell_mixed.rs` 的 dispatch；不能只增加一个枚举标签而沿用错误状态格式。

checkpoint 必须包含完整动力学状态、模型参数身份、时间与原始数值格式。恢复验证需覆盖错参数、错mode顺序、错clock、错schema、截断、低位状态和真实进程重启。现有 Sparse/Temporal 路径继续保留各自语义。

### B. Agentd 实际消费者

将当前只有定义/导出的 `AgentdNeuronOwner` 接入 canonical startup 的持久 population，让普通请求产生真实 tick、读取实际输出并产生独立结果。具体对象仍由现有 runtime/agentd 所有，不新增第二个旁路执行器。

先打通一个完整作用路径：观察 → PERC/MEM/PRED → CTRL → ACT提案 → 既有执行owner → 实际结果 → VERIFY/LEARN → 候选 → 采用 → 后继普通请求。调用身份、参数版本和失败必须可追踪。多族标签的宽度1演示不能代替这条路径。

### C. 动态分化和迁移

给 `CellSplitExecutionPortsV1` 增加真实 owner adapter；当前只有 MockOwners。复用已实现的 Temporal V2 exact child genesis 和 durable parent fence，补全：

- process generation 与2–64个逻辑 child 的完整manifest绑定。
- 目标恢复成功后的真实readiness，关联kernel、checkpoint、clock与独立witness。
- 真实 ingress route 的持久CAS、观察和重启再入；一个本地路由锁不能代替跨进程提交状态。
- source parent fence、target readiness、route观察的顺序与失败处理；不能把HandoffJournal记录当成实际效果本身。

父代分裂成功和新拓扑稳定性分别验收。精确复制latent到两个子代可能改变下游总输出；需要函数保持变换或明确计入迁移误差。

### D. HIA完整前向

按实际profile逐项完成系数/矩阵、HX/renewal、bank循环/readout、state codec与完整head。每一步都保存reference、源/Core/image身份和真实调用证据。当前借用buffer路径的required native-refinement不支持时，先补编译器对应能力，或选择已经受支持且保持语义的接口；不得关闭required claim后将emit成功记作执行通过。

先比较端到端质量与完整成本，再决定是否扩宽或扩族。Python系数、ctypes逐标量调用、host循环、F64读出和进程启动均计入当前实现成本；不能仅用机器码核心耗时声称全模型提速。

### E. 连续学习与递归改进

先完成单代真实 learner→独立评价→采用→后继消费，再执行 [RSI_ACCEPTANCE_ZH.md](RSI_ACCEPTANCE_ZH.md) 的连续三代、两个父代×两个改进器交叉。跨代收益必须来自实际继承的改进器；新增数据、更多搜索预算和人工修补分别控制。功能接通、学习有效和改进器有效依次验收。

## 5. 计算资源与停止无效扩展的条件

优先使用 HeptaRuntime 的 Colab/Kaggle 做需要加速器的完整模型训练与跨来源任务；本轮入口因作业索引不可用未能启动这类作业。CPU 上可确定的数值、codec和真实x64原生调用已先执行。资源恢复后应执行上述同预算协议，而非启动一个任意持续40小时的计算来代替研究。

当前主要阻塞是具体 owner/consumer、完整数值链与独立任务收益，增加更多命名细胞不会关闭这些缺口。每次扩展均先说明它改变哪个可测失败模式；若没有额外收益，保留较简单的共享或固定方案及完整负结果。
