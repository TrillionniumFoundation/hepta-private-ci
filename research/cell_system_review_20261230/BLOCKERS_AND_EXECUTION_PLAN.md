# Cell / RSI 剩余依赖与执行计划

固定审计基线、分支与已执行证据见 [README.md](README.md)。本文件是研究建议与可验收队列，不改变 canonical owner、发布规则或用户目标。状态按实际源码和执行区分，不使用主观完成百分比。

## 1. 已解决或已纠正的局部项

| 项目 | 当前状态 | 本轮作用 |
|---|---|---|
| typed/mixed、Temporal V2 Q61、typed 历史查询 | main 已有 | 纠正旧报告，保留现有实现 |
| 精确 V2 genesis、durable parent fence、相应冷恢复 | main 已有；具体角色路径在活跃分支继续扩展 | 不再从零排期 |
| generic update 只支持 Sparse | 已是过时描述，main 已泛型化 | 检查真实调用和状态 |
| 已运行 population 无原 journal 的更新提案入口 | 本轮新增 `propose_update` | 四个真实持久化行为回归；395 项限定 crate 回归通过 |
| 冻结有限比较图只有数学映射、没有原生闭环回放 | 本轮已执行 | 32 轨迹、53,760 次原生调用；下一事件消费实际返回状态 |
| GOV-02 回执路径误判 | 主干已有严格分类修复 | 原字节材料恢复后 12 回归及 development gate 通过 |
| 认为全项目没有产品学习链 | 判断已纠正 | robust-credit 有 opt-in factory/learning-owner 和受控两轮记录 |
| Direct Stem V2 来源与加载兼容 | 推送前新 main 已应用工具修复与有限 CPU 资格 | 4 次加载、6 次 forward、导出重载及 fresh-child 续算；没有训练/native 增量 |
| NDU 只有标量求根，没有组合后的时间理论 | 新 main 已有固定有限模型的条件证明 | 闭域/保序/收缩/时间误差与策略取得；真实模型抽象与数值资格仍开放 |

## 2. 尚未闭合的工程与研究项

| 优先级 / ID | 当前实质缺口 | 可复用起点 | 关闭条件 |
|---|---|---|---|
| P0 / E1 | 默认 ordinary invocation 与 typed Worker 消费 | main owner + `147d79f7` 泛型 bridge | 发布入口安装完整配置；普通请求实际使用 typed kernel；不能只由测试 fixture 构造 |
| P0 / E2 | 同任务原始材料和独立 outcome 连通 | `0cc431a7` objective handoff；原 learning ledger | 同一个 objective/run/cell 的观察、动作、环境结果、信用与冻结数据集可追踪，允许延迟修正 |
| P0 / E3 | 泛型 CellUpdatePort 的真实 learner | 本轮 population seam；已有 head/weight-edit；robust learning owner | 原 frozen 数据训练/编辑、实际参数工件、mask/资源校验、失败保持；生产实现而非 RecordingLearner |
| P0 / E4 | 后继采用与下一普通请求精确消费 | 原 artifact/adoption owners；`0cc431a7` model-pin | 独立选择集接受/拒绝，下一真实请求消费所选参数，重启后身份与状态仍正确 |
| P1 / E5 | HCSN 研究 session 接生产 CellKernel | 已有 Q24 session、phase/renewal 核、typed journal | 完整状态/参数/时间/量化 ABI，跨请求连续性，持久恢复，更新和迁移归同一 owner |
| P1 / E6 | 真实 split 源/路由 ports 与失败切流 | main 精确 genesis/fence；typed-worker role 扩展 | 源冻结、后继激活、路由接管、失败恢复均由实际运行 owner 完成 |
| P1 / E7 | 完整 HIA kernel/图/学习路径 | 已资格 scalar 与本轮有限 native 图 | buffer/循环/矩阵的独立 lowering、批处理、实际 owner 接口、更新及恢复逐项完成；现有 borrowed-byte 拒绝不绕过 |
| P1 / R1 | 七族的功能和分化净收益 | 已有七族合同与研究任务 | K 和角色合并消融；同参数、数据、工具、总成本下有保持与新任务收益 |
| P1 / R2 | 稳定/快速可塑性与状态耦合 | 资格迹、误差比较理论、本轮双通路推导 | 真实有效增益或更合适分析，reset/切换/迁移明确，额外控制开销计入 |
| P2 / R3 | 改进器本身的可识别递归增益 | 原 improver 研究与已存 controlled loops | 共同父代、同信息/预算，旧新求解器×旧新改进器 2×2，新任务上重复代际收益与保持 |
| P1 / G1 | compiled-use crate owner 不明确 | 现有 40 模块与 CARGO_BINDINGS | 明确完整生命周期与实际消费者，再作唯一登记或职责拆分；strict registry 通过 |
| 验证 / V1 | 原完整 workspace 回归未完成 | 原锁固定的三包限定 harness 已通过 | 原 workspace 的实际 `just test -p codex-hepta-neuron --locked` 完成，随后受影响消费者与 CI 必需检查通过 |

E1→E2→E3→E4 是最短真实任务闭环。E5/E6/E7 可按已冻结合同并行开发；研究 R1/R2 要使用实际结果决定内核与分化，R3 需要前面的闭环作为对象。记录“没数据→NoUpdate”是合理行为，但不能将其计成已产生新学习收益。

## 3. 首个完整实验对象

采用既有原方向的只读检索 organ，再接受控多步工具任务：输入带来源的资料与任务，环境包含过期/修正信息、部分观测、延迟反馈和固定工具预算。由独立环境程序给出事实命中、引用、矛盾、过期拒绝与完成结果。原始工具与任务轨迹归原 ledger；精确事实保持和神经痕迹分别评价。

训练/编辑集合、采用选择集合、最终确认集合分开。已有公开或反复查看的测试不重新称为未见。候选、参数和评估规则冻结后才运行确认集。所有失败候选、额外评测、迁移、回滚以及外部模型开销计入总预算。

第一组对照为固定单体、固定七角色编排、共享内核但冻结分化、冻结可塑性、仅权重更新、仅结构更新、完整系统；保持共同基础模型和外部工具。K=1/3/5/7 的合并对照保留总参数和预算，防止“删一族”只是删掉计算资源。先做便宜流式机制筛选，入选后才扩大自然模态与真实工具任务。

共同指标：任务净效用、前/后向迁移、新任务学习曲线面积、A–B–A 保持、校准、实际采用率、恢复正确性、全部墙钟、峰值内存、总调用数、通信量。任务失败与评价拒绝也进入分母。对不同任务分别给效果与不确定性，避免一个汇总数字隐藏系统性退化。

## 4. HIA 迁移切片

按语义冻结而不是文件扩展名统计原生完成度：

1. 复用固定 scalar 及精确读出/聚合算子，给每条输入路径绑定参数、profile 和 generation。
2. 为具体 HCSN profile 定义 buffer 长度、布局、整数/浮点解释、时间、trap、checkpoint 与状态迁移；将原参考和真实机器执行逐项比较。
3. 完成矩阵、归一化、gate 和循环后，再把一次完整 cell step 接到既有持久 owner；明确 host 与原生职责。
4. 增加有界 head 更新与真实参数工件，接原独立评价和采用 owner。
5. 最后迁移调度和结构操作；同步旧快照、HOLD、延迟、公平性、取消与背压需要保持。没有通过的独立 lowering 项继续阻塞相应执行，其他已资格路径可单独推进。

## 5. 计算与工程执行边界

本轮查询未获得可调用的 HeptaRuntime/Colab/Kaggle 连接。下一次获得实际 provider/worker 时，优先把配对模型实验发往该环境，保留代码、数据、参数、运行摘要及费用身份；不能把历史远端结果计为本次新执行。本轮局部 Rust、原生图与精确代数验证已在 CPU 完成，未创建定时续研任务。

main 有必需 CI 保护。新代码按普通 feature branch 推送并形成可审阅 PR；不绕过主分支保护，不因缺失原 workspace/ownership 检查而声称可以发布。已存原始失败可用于后续修复，源文件、原模型和旧实验均不为美化结果而删除。
