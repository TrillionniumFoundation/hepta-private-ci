# 分化可识别性：冻结方法与证据边界

本研究检验一个条件命题：给定相同任务信息、相同因子参数化、相同初始化、相同事件流和相同逐块更新算子，私有任务头与按任务索引的参数 bank 具有相同函数和训练轨迹。它不把七个工程职责当成七种必要神经模型，也不声称不同分化机制没有价值。

## 输入身份与冻结约束

实验前冻结的 PLAN.json SHA256 是 `184dec7fe81506bd68c51ac38dd229960b7aeea2d2903e02368f8c3c67027560`；SOURCE_MANIFEST.json 为 `69d98fe82de4b2b68ea59495efb84ad6589d0e2a78f74a6375e4e9147b73e47c`。执行入口验证两者和每个输入文件，任一不匹配就失败。

仓库语义 producer 来自已发布研究基底 `ba31fbf3e0e0f63bb123a686159cf2077d76e068`，必要的 hepta_pred1 来自 `3959aac6829a345ef674b7901cbdd62316305d89`。native_layout.py 表示直接使用仓库已有实现，实际是 Python/NumPy，不是 Rust daemon、CUDA 或生产代理调用链。所有 vendor 文件保留原字节。

固定 seed 为 17、29、43。七个合成任务拥有相同四维输入域、相同可见任务编号和预先生成的事件流。训练期间没有 dropout 或其它随机算子。多个 seed 是初始化与顺序复现，不是独立真实任务群体。

冻结计划中 held-out-panel 一处术语不准确：panel 是全部 16 个 ±1 四维顶点，训练也从这些点抽样。结果把它称为完整有限域诊断面板，不解释成独立留出集或泛化证据。原计划保留，公开纠正解释，未事后修改条件。

## A. 仓库真实语义 producer

每个 rank 内，一侧存七个独立 LocalHead 对象；另一侧把相同 first、bias、second 因子按任务轴堆叠，只选择被激活的块。bank 使用相同 LocalHead.predict 与 SemanticComponent.propose 算子，验证可实现的精确映射，不验证另一个 fused kernel。

bank 仍保存七份独立参数，没有跨任务权重绑定。因此不能把结论改写成任意强度的跨任务参数共享均等价，也不能由共同代码容器推出只需要一个功能角色。

每 case 84 个事件，每次更新一个头。真实 SharedSemanticPool.train_candidate 产生数据摘要、收据和 successor bundle。实验把候选参数放入下一实验状态以比较优化轨迹；这不是生产 adoption、独立评估批准或 RSI。特征 backend 是明确声明的数值 identity encoder，不调用真实 LLM 或感知模型。

每次更新核验全部头的因子字节、未激活头不变、诊断预测、更新前后损失、数据与 bundle 摘要。实际 provider 调用、输入行数、候选次数、活跃参数写入量成对相同。全头诊断 forward 单独计数。没有生产时延、外部 encoder 显存或能耗结论。

Dense、rank 1、rank 2 每头参数分别为 10、8、14，仅每个 rank 内等容量。它们之间不是等容量实验，不据损失评选 rank。

低秩头是 xAB+b。必须保留相同 A、B、b 因子及更新；仅 AB 相同不够。A→2A、B→B/2 保持预测函数，却通常改变普通因子 SGD 的下一步函数。回归测试包含该反例。

## B. 独立 AdamW 代数对照

这是新增的短 NumPy reference，不声称 Hepta 生产路径已有或已验证 AdamW。每头四个系数加偏置，共 35 个参数。私有头和 bank 调用相同逐块算术；第一步另用标量公式核验。

公平条件匹配 m、v、每块 local step、bias correction、epsilon 放在校正后二阶矩的开方之后、无 AMSGrad、包含偏置的 decoupled decay、常数学习率，以及未激活块的 None 语义。未激活块不推进参数、moment、clock 或 decay。逐步保存完整轨迹，不只比较最后损失。

负对照分别只改变全局 bias-correction clock、对所有块执行 decay、或将未激活梯度当零张量并推进所有 moment/clock/decay。预声明要求破坏相应不变量，不要求某一准确率方向。另一优化规则在合成任务上更好仍不是布局优势；它也能同时用于两种布局。额外 moment/decay 操作单列，不隐藏更新资源差异。

## C. 解析对照

加法共享头 w·x+c_task 缺少任务与特征的乘性交互。七个斜率 −3,…,3 和平衡输入域下，其最优残差 MSE 是斜率方差 4；正确 block interaction 可精确拟合。把加法头补零到 35 个名义参数，不会把设计矩阵秩从 11 提升为 35。

独立保留诊断的旧任务是 y=3*x0，不包含主实验其它公共系数。该头永不被选中，连续 200 次只更新另一头。公平规则保持斜率 3；全局 decay 将其变为 3*(1−0.02*0.1)^200。不需要旧头梯度受到新任务干扰就能产生旧任务误差。

## D. Owner 成功与恢复

当前 PopulationPlan 硬路由允许 PERC/MEM/VERIFY 使用 shared_semantic/shared_head，PRED/CTRL/ACT 使用 stateful_temporal/{gru,diag_ssm}，deterministic 可供全部角色使用。不能把七个合成语义任务当成七种已获准的角色训练。owner probe 采用合法三语义、四确定性、全部 frozen 的七角色 plan。

七次执行必须 committed、state_applied=true、requires_recovery=false。语义 logits 等于真实 head 预测，SQLite 的 bundle、partition、steps=1、observations=1 一致；四个数值组件 dot=23、calls=1。关闭再打开 SQLite 后，同一请求返回完整相同收据，state/sequence 不变且 provider 不再执行。

冷恢复仅是同一 OS 进程的新 SQLite 连接，不是 daemon 重启、跨机器恢复或新进程加载训练 artifact。它防止测试只回放失败收据，不证明完整工具观察→训练→评估→批准→下一任务使用链条。VERIFY 没有充当独立 EVAL；probe 不进行 qualify/adoption。

## 选择分化度

区分职责标签、执行模板、独立参数函数和运行实例四种数量。七个职责可以保留，参数共享组数、adapter rank、状态粒度、更新时钟和实例数应分别变化。真正要测试的是共享约束、持久状态隔离、异质学习规则或容量如何影响真实任务保留、迁移及资源。

比较双方应获得同样信息、路由机会、有效函数类、数据访问、调参次数和完整优化预算。若只是存储布局，普通条件 bank 应复现同一行为。下一层需要预先定义真实任务分组、合并/拆分规则、保留与迁移指标、时延/显存预算和不劣界，再做跨任务与跨阶段留出评估；此校准研究不能推出最优分化数。

同一 CPU job 的 switching exact-math study 有独立源 hash、六项测试和结果，不合并为模型案例或训练样本。
