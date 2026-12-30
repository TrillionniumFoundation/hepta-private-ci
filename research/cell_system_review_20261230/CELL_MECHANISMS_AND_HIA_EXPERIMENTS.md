# 七族 Cell 的机制选择、HIA 切片与验收顺序

日期：2026-12-30。本文根据固定 main、四个活跃分支及本轮集成提出下一步方案。已有能力见 [README.md](README.md) 及三个 integration 目录；本文的拟议接口和实验尚未成为 canonical 合同。现有模块、持久域与采用所有者继续有效。

## 1. 干细胞：共同生命周期，异质数值内核

干细胞的共同部分应是生命周期、材料身份、状态更新和分化规则。共享骨干负责表征，Temporal/HCSN 负责时间状态，精确记忆保存事实，小型 head/adapter 实现任务差异。每个 Cell 无须复制完整模型、优化器、进程和数据库。

| 问题 | 当前承接位置 | 下一项实现要求 |
|---|---|---|
| Cell 属于哪个运行快照？ | 原 scope、generation、bundle、role binding | 参数、状态、特征都绑定同一实际快照 |
| 状态怎样推进和恢复？ | `CellKernelV1`、typed journal、witness、population | HCSN 完整状态、模型时间、reset 接原持久路径 |
| 什么能被修改？ | update mode、parameter mask、mutation policy | parameter ID 到 head/kernel 地址唯一映射；拒绝别名 |
| 修改依据来自哪里？ | ledger、独立 outcome、冻结 dataset | 保留真实目标、缺失标签、修正链，不补造反事实回报 |
| 谁决定采用？ | artifact/evaluation/adoption owners | 候选、独立评价、采用及下一请求消费分别记录 |
| 怎样分化或分裂？ | role、migration、genesis、parent fence | 真实源与路由接管；继承参数、资格迹、统计与资源状态 |

首批对象为现有 typed Temporal V2，以及本轮读取的两层、宽度 64 的 Direct Stem 小模型。后者有 37,212 个 F32 标量，是解析赋权/加载研究对象，尚无自然任务训练能力证明；其规模便于核对数值与继承，不是最终 foundation model 的容量决定。身份见 [checkpoint_gain_profile](checkpoint_gain_profile/)。

分化须表现为端口、状态结构、时间常数、可塑性范围、连接及信用规则的差异。仅改变角色提示词不能回答持续适应和继承问题。

## 2. 四个时间尺度

1. **状态步进**消费当前合法输入、更新有限状态；明确同事件依赖读旧态还是新态。
2. **资格迹与信用**在事件到达时累积；真实结果允许延迟、修正和撤回。模型时间、事件时间和计费墙钟分别记录。
3. **参数提案与采用**用冻结材料生成有限候选，独立选择后在下一快照生效；HOLD 不制造新的学习成功。
4. **结构变化**通过原迁移事务冻结父代、准备完整继承、激活子代和切流；失败由原 owner 恢复，避免双 writer。

数值 step、外部 effect、后继采用分别具有事务边界。HIA 数值结果不获得外部操作权限；动作仍归原 effect owner，状态快路径不改写采用身份。

下图是目标接线关系；当前各条边的状态见 BLOCKERS，而非宣称图中所有边已经部署。

```mermaid
flowchart TD
    O["目标与任务材料"] --> C["CNS / TaskFlow"]
    C --> W["Typed Worker / Cell step"]
    W --> E["原 effect owner"]
    E --> R["独立环境结果"]
    R --> L["原 ledger 与冻结数据集"]
    L --> P["有界学习候选"]
    P --> V["独立评价"]
    V --> A["原 artifact / adoption"]
    V --> H["拒绝或 HOLD"]
    A --> N["下一运行快照"]
    N --> W
    H --> W
```

## 3. 七族的具体切片

### PERC / Representation

已有 multimodal projector、shared encoder 与 immutable feature/source binding。下一步分离稳定感觉通道和快速上下文 adapter，冻结输入形状、缺失模态与实际 encoder generation。HIA 按 projection→归一化→gate→encoder step 推进，每段明确布局、舍入、溢出和错误返回。

对照全冻结、仅上下文 adapter、少量共享层更新；在噪声、缺失模态、任务切换与旧任务重访上测任务效用、表征漂移和全部成本。Xiao、Yaeger 的 Nature 2026 结果支持提出通路特异可塑性假说，不替代 Hepta 的同预算验证。不可在 PERC 消融中同时删除输入信息。

### MEM / MemoryRead

已有 typed checkpoint、历史查询、MemoryCellModel 和持久日志。精确事实继续由原 owner 管理；神经痕迹负责有限期上下文和预测。快写—慢巩固保留来源、冲突、修正及撤回，参数采用不隐式重写事实。

HIA 优先迁移有限聚合/readout，而非另造持久数据库。相同容量和总字节预算下比较精确表、Temporal、HCSN、组合；测 A–B–A、保留间隔、错误修正与重启一致性。历史 MEM128 的 HIA CPU 更高，端到端成本必须实测。开放输入状态衰减证明不能用来声称无限事实记忆。

### PRED / Predictor

已有 Temporal V1/V2、prediction/calibration、phase/renewal 核与研究用持久 HCSN session。首先将一个固定 profile 的完整状态、模型时间、近等速率分支、reset、checkpoint 接到生产 `CellKernelV1` 与 typed journal，验证冷恢复后的下一真实输出。

HIA 顺序为局部流→投影/归一化→跨层 step→原持久 owner adapter。比较 GRU、线性递推、选定状态空间核和 HCSN，使用相同信息和总资源封顶；在遮挡、延迟、不规则采样和切换上分别测预测、校准、下游 NDU 效用。Call/Put/Hit 和 first-passage/reset 必须对应实际目标。自然视频旧结果中 MLP 更好，不能删掉强基线后宣称优势。

### CTRL / Value、Decision、Planner、Router

已有四类角色、合法候选、NDU/预算和 CNS/TaskFlow。将来源明确的预测、记忆和 outcome 信用接到同一个任务，保留根目标与原 budget owner。HIA 先做有界 value/readout、候选排序和批量路由数值；选择概率、环境预测概率、校准分数保持不同语义。

固定展开次数、参数、信息和外部工具，比较均分、随机、功能相似图与任务信用图。记录净效用、错误工具调用、尾延迟和通信字节。MICrONS 支持功能连接的研究假说，不是语言/工具任务最优图定理。

### VERIFY / Evaluator

已有 metric profile、currentness 和独立 evidence owner。首先实现独立环境 outcome adapter，将观察、动作、结果绑定同一 objective/run/cell；评分的纯数值部分可迁移 HIA，真实来源与采用权限留在原 owner。

训练材料、采用选择材料、最终确认材料分开。候选冻结后才打开确认结果；已反复查看的数据不重新称未见。注入过期材料、错误结果、冲突来源及少数任务退化，测错误接受率和保持。失败、拒绝、撤销及未采用候选的评价成本全部计入。

### ACT / ActionProposal

已有 typed proposal、decision receipt、准入和重放。原候选经原 effect owner 执行，结果进入原 ledger；sequence、terminal/reconcile、取消与恢复保持一致。HIA 计算受限候选和数值参数，不新增私有 shell/browser 执行器。

用真实只读检索和受控工具任务覆盖延迟、失联、重复交付、重启和取消。分别报告任务质量、幂等性、总资源与尾延迟。历史 128 路流程完成不等于达到延迟目标，更不等于任务能力最优。

### LEARN / Plasticity

已有资格迹、时间信用、受限编辑、泛型提案及 population 更新入口；本轮又接入 head codec、值域分析、typed address materializer、单坐标 proposal 与实际 head loss 检查。

首段生产实现要把冻结材料转成真实目标行。当前 terminal 仅提供被选择 action 的真实终局值，必须使用单动作监督或取得独立完整目标；未观察动作不能补零。提供唯一参数坐标映射、实际 credit profile 内容、实测成本与原 artifact 发布；NoUpdate 也计成本。

HIA 顺序为固定点读出/统计→有界整数坐标求解→实际参数 bytes→原 candidate owner；随后才扩展多坐标与 HCSN 内核。当前 coordinate 仅支持 Action weight/bias，prior digest 不等于数值正则项。

同父代、同材料、同总预算比较无更新、坐标编辑、传统优化和组合策略；定位、失败候选和评价都计费。结合参数重要性/不确定性、低利用单元再生和 churn 控制，测新任务学习、保持、校准及净效用。是否退役 BP 由结果决定。

## 4. 族数与图结构的可辨识实验

七族是职责清楚的工程基线，11 roles/17 bindings 不表示 17 个大模型。K=1、3、5、7、可增长 K 比较中，逻辑监督、effect、adoption 边界即使共享数值核也保持独立。 此阶段 K 首先表示数值分组与共享粒度；结果不能单独决定 canonical family/role 的增减，后者还须明确端口、状态、更新规则和职责是否真正合并，并有对应消融证据。

| 条件 | 可预先冻结的数值分组 | 公平性要求 |
|---|---|---|
| K=1 | 一个共享核、多 typed ports | 原监督/执行/采用 owners 不合并 |
| K=3 | 表征/时间记忆；预测/控制/动作；评价/学习 | 相同输入、总参数和资源 |
| K=5 | PERC；MEM；PRED/CTRL；VERIFY；ACT/LEARN 的数值组合 | 这是候选合并方案，不宣称五族最优 |
| K=7 | 当前七族数值分工 | 不因族数增加而增加预算 |
| 可增长 K | 依任务干扰、利用率和成本规则分裂/合并 | 结构搜索、迁移、失败及回滚都计费 |

先固定图比较 K，再比较图结构，最后查交互。不可在同一小测试集同时选择分组、内核、图和学习器后把最高分当确认结果。合并方案可依据任务干扰修订，但必须在本轮独立确认数据打开前冻结。

## 5. HIA 发布切片

| 切片 | 本轮起点 | 后继关闭条件 |
|---|---|---|
| H0 标量语义 | 有限图核与本轮 19 操作小增益核 | exact Core/object/ELF 身份；不扩大至未验证 profile |
| H1 有界向量读出 | Rust/Q24 head、codec、bounds、地址 materializer | 长度、符号、累加宽度、trunc0、溢出与错误语义；真实 native 对照 |
| H2 HCSN 局部流 | 精确流、等速率极限、有限高精度检查 | 选定数值格式、exp/归一化及误差；合法盒和失败行为一致 |
| H3 完整 cell step | 共同下三角 T 与具体权重分析界 | buffer/循环/矩阵独立 lowering；实际状态进入 typed journal |
| H4 学习候选 | Rust 单坐标闭包 | 真实材料、坐标/credit、成本、工件、采用与下一请求消费 |
| H5 图与结构 | 有限 native 图、migration/genesis/fence | 真实调度、背压、取消、切流与失败恢复，跨进程/代际材料完整 |

Rust 保留为当前生产合同和数值参照，`.hia` 文件数量不作为原生完成比例。未完成 buffer/循环独立语义时，继续推进已支持的切片和宿主接线，不能跳过门限或将标量结果记为全模型通过。

## 6. 从本轮界到实际学习器 G

参数推导已覆盖 drive/time/gate/out 矩阵及 bias，包含跨层残差传播。64 个有理 profile 的独立增广展开一致；必须查逐层列，因为四类故意遗漏各有 41 个受影响 profile 的最终最大 alpha 不变。

真实小 checkpoint 的研究域给出 gamma≈0.987804626、alpha≈8.8875，同时普通范数换算 C≈48,304。879 是该保守包络首次低于 1 的阈值，不是实测收敛时间。研究 caps 按原权重范数冻结，零 out bias cap 也为零；它不是已部署的可塑性域。

实际 G 仍需同域、同单位、同快照顺序的 beta/p，以及更新后域保持。读取新状态的 G 必须组成相应顺序矩阵；含 optimizer、资格迹、延迟信用时把记忆加入状态。不能把单坐标 head 改善当整个 HCSN G 收缩。

HIA guard 只判断给定 Q24 上界的充分条件。HOLD 的 p=1、持久记忆和有限期学习均可能合法，不用统一严格收缩规则误拒绝。状态稳定、可追踪参数、训练行改善、独立任务收益、改进器效率分别验收。

## 7. 最短真实闭环和 RSI 验收

普通任务材料→typed Cell step→原 effect owner→独立 outcome→credit/冻结材料→候选→独立选择→artifact/adoption→下一普通任务精确消费。先在一个只读检索/受控工具任务族完成，再增加模态、持续时长和结构变化。

递归实验用旧/新求解器 × 旧/新改进器的 2×2 设计，各组合从共同父代开始。先检查候选确实不同，再打开独立结果；重置/交换改进器、冻结可塑性、仅参数或仅结构更新分别消融。REG125 外层多数决不变与 REG128 候选空间上界，是下一轮需要解决的机制问题。

预算包含定位、编辑、训练、评价、结构搜索、通信、失败和回滚。样本量按预先声明的最小有意义效应与配对方差确定，报告分组效应和不确定性；不能持续采样到显著才停止。

计算优先级保持 HeptaRuntime Colab/Kaggle。本轮未取得可提交的云 provider 回执，实际原 workspace 验证使用已连通 ROG，HIA 使用已连通真实服务。未来云实验绑定代码、数据、参数与成本身份，不把历史 Colab 记录计为本轮执行。具体关闭条件更新在 [BLOCKERS_AND_EXECUTION_PLAN.md](BLOCKERS_AND_EXECUTION_PLAN.md)。
