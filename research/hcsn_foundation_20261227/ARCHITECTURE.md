# HCSN 可编程干细胞基座：架构与直接赋权

日期：2026-12-27，America/New_York。

## 0. 最新分支补审后的选择修订

补审 `research/hcsn-rsi-stem-20261227-49878@143a05e75e0c2bc3bb2b7d23196316dff5968eb0` 后，完整干细胞骨干应优先采用该分支已有的 **事件 / 潜变量 HCSNStem**。它包含真实的 input projection、每层 drive/time/gate/out 矩阵、完整共享隐状态、typed heads 和两状态 renewal scan，已有三档训练工件、共享运行接口和保留负结果的角色任务实验。本轮没有首次发明或首次物化三档 HCSN stem。

后文的固定上壁三状态相位核、四维参数场及紧凑 / 稀疏规则程序属于可复用的数值组件，不能覆盖完整输入表征、共享 latent 和长期记忆需求。因此早期基于这些组件的选择，仅适用于本文件明确的数值任务。本轮进一步对原事件骨干构造纯解析赋权版本，保持其状态方程和真实 tensor 布局；该版本与分支中的数据驱动局部 ridge / finite-difference 学习工件分开记录。

两种 HCSN 方程必须区分：原事件骨干采用输入条件化的 Erlang / phase-type renewal，两状态为 boundary / ready；同层率不依赖前一 boundary，才得到精确仿射扫描。下面三状态 x/v/b 核属于固定上壁、移动边界的隐式相位模型。两者的证明、数值资格与性能不能互相替代。详见本目录最新分支补审和直接事件骨干报告。

## 1. 当前架构选择

本轮数值组件选择仓库已有的 **固定物理上壁、移动边界、三状态隐式 HCSN** 作为持续计算核心。该组件向七类细胞提供有类型的数值端口，角色差异由独立可编辑读出承担。参数与私有推理状态分别管理；后续知识容量应增加在有任务含义的稀疏残差、关联记忆和技能块中。

这一选择基于直接赋权、可逆控制、Cell 分化及 HIA 执行需求：指定下一状态可以反解为实际 drive 和边界控制，再用真实隐式动力学回放。候选之间的通用语义比较尚未具备同任务证据；当前选择是最有工程依据继续实现的底座。

本轮构造的 0.1B、0.5B、1B 完整 F32 参数场用于验证规模、持久化、按需读取、实际前向和编辑。三个场是同一组紧凑解析规则的离散表示，扩容提高数值分辨率。最适合部署的实现由紧凑解析核心与三档格点场在同一冻结任务上的实测结果决定。

## 2. Cell 需求与当前实现

| 家族 | 当前 role tag | 基座职责 | 本轮实现 |
| --- | --- | --- | --- |
| PERC | Representation | 表征、信号质量、上下文 | 有界结构化数值信号 |
| MEM | MemoryRead | 知识读取、长期记忆寻址 | 独立角色参数与显式短期状态 |
| PRED | Predictor | 预测与未来结果 | 指定数值预测和 continuation 分量 |
| CTRL | Value / Decision / Planner / Router | 价值、预算、路由 | 数值效用与预算分量 |
| VERIFY | Evaluator | 约束与候选验收 | 类型、范围、编辑和重载检查 |
| ACT | ActionProposal | 有权限约束的动作建议 | 有类型输出，外部执行归原 owner |
| LEARN | Plasticity | 产生、验收和撤回编辑 | 保护子空间编辑与真实动态回放 |

Communication 是跨家族功能；当前 wire tag 映射到 CTRL。完整语义 encoder、可寻址长期记忆、根 NDU 与实际 owner 采用仍是后续接口工作。

当前 `CellDefinitionV1` 接收受限 Q24 序列，SparseConfig 没有独立 role 字段。本轮提供十四维 drive / prediction 的显式 Q24 投影，超出 [-8,8] 时拒绝。采用需要绑定 encoder、preprocessing、projection、runtime、device、generation 和 weights 身份。具体源码见 [CELL_REQUIREMENTS.md](CELL_REQUIREMENTS.md)；跨仓实际消费者见 [CROSS_REPOSITORY_SCOPE.md](CROSS_REPOSITORY_SCOPE.md)。

```mermaid
flowchart TD
    I[有类型的观测与目标] --> E[共享表征与版本身份]
    E --> F[可编程参数场与角色头]
    F --> H[HCSN 三状态核心]
    H --> O[预测与动作建议]
    O --> V[真实结果与独立验收]
    V --> P[局部参数编辑]
    P --> F
    M[持久知识与任务记忆] --> E
    M --> F
```

图中共享表征、持久知识和真实结果闭环描述目标接入关系。当前实现在结构化四坐标输入、参数场、HCSN 状态、数值投影和局部编辑范围。每个实例持有私有 x/v/b，多个实例可共享只读参数。

## 3. 持续状态与可逆控制

沿用固定 H 的 Call 与 reset-corrected Risk 场，采用端点隐式步：

\[
b^+=qb+(1-q)t,\quad q=e^{-\lambda_bh},\qquad
v^+=\frac{v+h\epsilon x^+}{1+h\epsilon\gamma},
\]
\[
x^+=x+h\{u-\kappa x^+-Ac(x^+;b^+)-BP(x^+;b^+)-v^+\}.
\]

重置点 R 与不应期进入 Risk 解析场。本 profile 没有越界立即重置 x 的硬事件；离散 spike / first-passage 质量需要另外的事件模块。输出保留 margin、Risk、Call，避免仅使用饱和 Call 丢失状态信息。

给定 x*、b*，边界可达时先反解 t* 和 logit，再由方程直接得到 u*。这是真正无需 BP 的控制入口。共享权重在多轨迹上实现这些控制，还需检查秩、残差和真实自由回放。完整方程、原始源码及独立标量对照见 [HCSN_PFT_AUDIT.md](HCSN_PFT_AUDIT.md)。

## 4. 知识到实际参数

输入 `(signal,target,uncertainty,budget)` 的前两项在 [-1,1]、后两项在 [0,1]。十四个输出是 drive、boundary_logit、belief_score、innovation、forecast、running_utility、uncertainty、budget_gate、continuation、verify_margin、learn_gate、act_score、communication、abstain_score。

规则由设计者明示后编译为系数：误差是 target-signal；预测使用误差和不确定性；预算门使用饱和有理式；局部效用含二次误差与声明成本；角色具有不同增益、时间偏好和边界偏移。全部常数、公式和来源在 `program.py`，构造不使用标签、梯度、优化器或随机权重。

`belief_score` 是 logistic 分数，真实校准待评估；`running_utility` 是局部二次设计，根 NDU 需接入实际后果。四个结构化标量尚不能承载通用语言、视觉和音频表征。

### 实际规模与访问量

| 标签 | 四维格点 | 场参数 | 角色头 | 物理 profile | 折点权重 | 总参数 |
| --- | --- | ---: | ---: | ---: | ---: | ---: |
| 0.1B | 32×32×32×31 | 99,549,184 | 1,372 | 2 | 9 | 99,550,567 |
| 0.5B | 48×48×48×46 | 498,548,736 | 1,372 | 2 | 9 | 498,550,119 |
| 1B | 57×57×57×55 | 998,190,270 | 1,372 | 2 | 9 | 998,191,653 |

标签使用约数，实际计数从落盘 tensor shape 重新求和。信号和目标采用局部四点插值，不确定性和预算采用两点插值；预算节点按平方分布。每次事件最多读取64个角点，即896个场系数，加196个头系数、2个物理系数和9个折点系数，共1,103个。每个格点在允许域内可达，有限测试未逐项访问全部系数。

初步复核识别出 abs(target-signal) 的非光滑折点。最终实现用两个 ReLU 单元及9个实际权重显式构造绝对差，格点保存平滑因子后再组合相关通道。这个改动利用已知函数结构，最终输入摘要与容差保持冻结。

### 存储

每个物理 chunk 是不超过64 MiB的真实 F32 小端数组。manifest 记录逻辑 owner、shape、parameter / buffer 分类、非零数、块和全 tensor 摘要、实际字节数及来源。私有暂存目录写入后全量校验，再原子发布；读取先全量扫描，再以有界 mmap 缓存取系数。

研究 V2 将逻辑 owner 与物理 chunk 分离。现有原生 PFT V1 的单 owner 单分片和参与者上限不能直接容纳这些配置，生产采用仍需 V2 decoder / admission 与真实 owner 测试。

## 5. 直接编辑、保护与撤回

角色头 y=Wx，写入键 K、目标 V、保护键 A。令 N 为 A 转置零空间的正交基，X=N^T K，R=V-WK。候选：

\[
\Delta W=R X^\dagger N^T,\qquad R=R X^\dagger X.
\]

第二式是精确可行条件。保护键覆盖全部输入空间时，没有非零严格保持方向。实现先检验可行性，再把候选转换成真实 F32 并重算目标和保持残差；失败不修改输入权重。

真实资格编辑令 LEARN `W[0,6] += 0.0625`，drive 随之增加 `0.0625 × uncertainty`。128个独立输入核对预期变化、其他通道和CTRL保持；64步自由回放核对状态变化。随后保存实际系数、冷加载、拒绝旧状态和满秩冲突，再精确撤回。保护范围是声明的线性端口，新的表示或任务仍需独立测试。

## 6. PFT 的实际用途

PFT 的前向状态含参数、优化器或编辑记忆与数据上下文，后向对象记录未来学习后果。本轮将其落实为推理时间 t 和编辑时间 s：t 下固定参数推进 HCSN 状态；s 下参数与布局发生版本化变化，再检查未来推理。

最小范数局部边界问题提供明确的目标、保护对象、可达性与选择准则。多组可行参数之间的选择来自该准则，广泛知识需要新增有含义、可验证的目标或结构。后续优化需绑定真实根效用减去编辑、验证、存储和推理总成本；内部 utility 分量可被修改，单独上升不足以说明 RSI 收益。

结构改变还需处理表示、路由、缓存、状态以及低秩因子的运输。PFT 理论与工程分支的固定源、Q24局部求解器的准确维度见 HCSN_PFT_AUDIT。

## 7. HIA 与测试

本轮从 HIA 源码和规范化 Core 生成实际原生 Q24 插值核，并进一步生成有界的完整 moving-implicit phase step：原生表读取、32次隐式二分、边界松弛和x/v/b更新均在机器代码内完成。7条独立256步轨迹的最大x误差为8.9823e-4，另保留真实物理方程残差。详见 [hia_phase/README.md](hia_phase/README.md)。该可选profile属于本节三状态数值组件；完整四维场、角色头、参数加载，以及事件 / 潜变量骨干的两状态renewal仍有各自的HIA移植任务。子系统资格不能外推为整个大模型已原生执行。

冻结测试包含1,694个字段输入、56条轨迹共2,688步、16个非法输入。字段参考不导入构造器常数或公式；轨迹参考共用原物理求解器，主要隔离参数场误差，物理求解另有标量对照。字段 atol=0.002、rtol=0.002，轨迹 atol=0.01、rtol=0.005。

同环境比较包含直接解析实现，记录字段和完整 step 中位 / P95 延迟、预热、缓存、完整校验耗时与源版本。若紧凑规则实现更快且误差更低，应优先使用；新增能力容量应写入新知识与技能，而非反复离散已有公式。

## 8. 可检验优势与下一验收出口

| 性质 | 对 Cell 的价值 | 工程代价 |
| --- | --- | --- |
| 显式持续状态 | 持续证据、阶段与恢复 | 收缩遗忘初态，长期知识需独立记忆 |
| Call / Risk 双场与边界 | 风险和目标可解释、可反解 | 饱和可辨识性、特殊函数与求根成本 |
| 局部可编程端口 | 安装明确规则并保护指定行为 | 保护秩耗尽、未见任务漂移 |
| 有类型角色分化 | 共享核心承担不同职责 | 任务能力须经实际反馈验证 |
| 按事件选取参数块 | 活动计算量可与总存储分离 | 路由、寻址及缓存成本 |
| HIA 数值 ABI | 可重复机器执行与版本边界 | 量化误差和全路径资格 |

下一关键任务是同输入、同预算、同外部反馈的真实 MEM / PRED / CTRL 对照、长期关联记忆、渐进写入知识后的旧技能保持、未知组合，以及 canonical owner 的实际采用。

## 9. 重现

从仓库根在安装 NumPy / SciPy / mpmath 的隔离环境运行：

```bash
python3 -m pip install -r tools/hcsn/foundation_20261227/requirements.txt
python3 -m tools.hcsn.foundation_20261227.build_sweep --root /absolute/new-output-root
python3 -m tools.hcsn.foundation_20261227.qualify --model /absolute/new-output-root/models/0.1B --output /absolute/new-output-root/evaluation/0.1B
python3 -m tools.hcsn.foundation_20261227.qualify --model /absolute/new-output-root/models/0.5B --output /absolute/new-output-root/evaluation/0.5B
python3 -m tools.hcsn.foundation_20261227.qualify --model /absolute/new-output-root/models/1B --output /absolute/new-output-root/evaluation/1B
```

输出目录必须是新目录。三档完整数组约6.385 GB，脚本另要求至少1 GiB余量。GPU不参与权重构造；本轮数值资格和实现比较也在CPU进行。文献来源与无梯度协议见 [WEIGHT_PROGRAMMING_RESEARCH.md](WEIGHT_PROGRAMMING_RESEARCH.md)。最终指标以本目录实际运行结果为准。
