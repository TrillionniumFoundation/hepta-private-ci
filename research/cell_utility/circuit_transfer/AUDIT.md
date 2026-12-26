# 两仓联合审计与实验结论

2026-12-26 UTC。主要问题是另一位用户加入训练后，**没有外部教师帮助的学生能否以可接受的成本，在新任务上稳定超过正在使用的策略**。本轮结果支持把 Hepta 用作可撤回的本地学习和试验平台。暂不支持按训练次数结算、默认合并来源、默认开启专家路由或宣布产生新基础模型。

## 实际覆盖范围

[分支清点](branches.json) · [四棵完整目录树](trees.json) · [复核程序](inventory_check.py) · [增量](incremental.json) · [增量算法](incremental.py) · [运行快照](ci_snapshot.json)

首次清点约 05:27–05:44 UTC，分页读取全部可见分支。主线增量和研究进展复查到约 06:06 UTC。两仓在读取时均公开。新增内容只包括公开数据的标识、测试、聚合结果、方法及代码。分支观测跨多次分页，期间可能变动，时间边界在本次发布前。非原子快照不代表后来实时总数。

| 仓库 | 可见分支 / 不同提交 | 主线文件 | 研究起点文件 | 仅研究 / 仅主线 / 同路径变动 |
|---|---:|---:|---:|---:|
| [Hepta 主线](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/49b9125c1ada1a8ecf43be6065442b668c28d937/docs/STATUS.md) | 5,904 / 5,900 | 19,611 | 21,790 | 3,464 / 1,285 / 0 |
| [Chain 主线](https://github.com/TrillionniumFoundation/Trillionnium-Chain/blob/660e56ddb933c9a30740599d86ea932d07dc6f5e/PROJECT_BOUNDARY.json) | 403 / 401 | 41,872 | 42,484 | 612 / 0 / 4 |

以相同的顶层对象复用内容，分别展开变化子树，再按 Git 长度、模式、路径字节顺序和对象标识从底层核对每一层，最后验证根。行数只统计非目录路径。[Hepta 研究起点](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/3de12b23387b5f40aa7c5dadafa63a1a75b669e3/research/cell_utility/ROUND7.md)与主线已分叉，静态差集不能解释为本轮删除了主线代码。[Chain 起点](https://github.com/TrillionniumFoundation/Trillionnium-Chain/blob/a274332bda924f0296b45383e1a2964884ecf5d7/qualification/trajectory-useful-learning/README.md)的主干节点实现和研究脚本分开统计。其主线 evidence 占 36,222 条。其后 [Hepta 新主线](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/1ff179725961c5d5ddff85e402868ece00ecab0e/research/wsp_continuation_20261225_3b67/README.zh.md)又新增 100 个文件、修改 2 个，全部位于 research，重建根与 GitHub 一致，共 19,711 个文件，6,970 个 Rust 路径，25 个 HIA 路径。

这是完整的四棵目录结构及一次主线增量核验，代码语义复核聚焦观测、神经元、读出、路由、训练、证明、采纳和证据边界。未逐行审查所有历史版本，未在本环境编译完整 Rust 工作区或运行全部多平台 CI。用包含所列固定对象的两个本地仓库即可独立运行下列命令。

~~~bash
python3 -B inventory_check.py "$HEPTA_REPO" "$CHAIN_REPO" | cmp - trees.json
~~~

CI 快照记录固定 PR 头和观测到的运行。Hepta [#8811](https://github.com/TrillionniumFoundation/hepta-private-ci/pull/8811)、[#8781](https://github.com/TrillionniumFoundation/hepta-private-ci/pull/8781) 及 Chain [#1107](https://github.com/TrillionniumFoundation/Trillionnium-Chain/pull/1107) 仍有失败，涉及平台测试、拼写、体积或仓库一致性等不同作业。无运行记录、待处理或较早头的失败均不能代替对本提交的 CI。未更改主线或发布权限。

## 从会话到采纳，中间还缺哪些环节

| 层 | 已有实现或实验 | 对实际使用的限制 |
|---|---|---|
| 事件 | [外部会话观测](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/1ff179725961c5d5ddff85e402868ece00ecab0e/codex-rs/app-server/src/external_agent_migration/session_observation.rs)和[本机 Controller](../host/controller.py)可限制来源、用途和有效期 | 迁移、影子预测、训练、传输、执行分开授权。可读会话不等于获得外发权。真实生产宿主尚需明确的回调和消费记录 |
| 学习 | [原生头](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/1ff179725961c5d5ddff85e402868ece00ecab0e/codex-rs/hepta-neuron/src/cell_head.rs)允许最多 4,096 输入和 16 动作。[统计契约](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/1ff179725961c5d5ddff85e402868ece00ecab0e/codex-rs/hepta-neuron/src/head_learning_contract.rs)限 64 维、65,536 行，整数矩与全局先验分离 | 两个上限不同。不同编码器、动作顺序、先验或目标不能直接相加。BFCL 的 78 动作不能直接套用 16 动作的入口 |
| 回路 | [冻结路由](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/1ff179725961c5d5ddff85e402868ece00ecab0e/codex-rs/hepta-intelligence/src/cell_circuit_route.rs)计算真实头输出。[前轮](../ROUND7.md)已有多进程撤回、重启和结构比较 | 路由本身不授予执行权。单机并发不证明跨拥有者协作、独立反馈或自发组织 |
| 权重 | [现有编辑](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/1ff179725961c5d5ddff85e402868ece00ecab0e/codex-rs/hepta-neuron/src/weight_edit.rs)和[新 WSP 记录](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/1ff179725961c5d5ddff85e402868ece00ecab0e/research/wsp_continuation_20261225_3b67/README.zh.md)包含可复算的小型优化 | 159 参数固定 λ 原生求解误差小，不代表策略有效。128 TRAIN 世界七时刻组合 NDU −0.13277 → −0.06960，依旧为负，尚属抽象策略表，未写成共享权重。286 个终端目标中有 23 个超出冻结 belief 的 Q-only 范围 |
| 链执行 | [固定 Cell](https://github.com/TrillionniumFoundation/Trillionnium-Chain/blob/660e56ddb933c9a30740599d86ea932d07dc6f5e/trillionnium/crates/trnm-pon-node/src/cell_native_v1.rs)限定 int257、M00/M04/M10。[采用边界](https://github.com/TrillionniumFoundation/Trillionnium-Chain/blob/660e56ddb933c9a30740599d86ea932d07dc6f5e/trillionnium/crates/trnm-data-availability/src/cell/adoption_boundary.rs)绑定指定环境 | 验证工作执行和验证有用性是两项独立义务。现有节点不能直接接收上述教师策略。主线 [移植清单](https://github.com/TrillionniumFoundation/Trillionnium-Chain/blob/660e56ddb933c9a30740599d86ea932d07dc6f5e/config/portability-inventory-v1.json)与项目边界未确认整套运行时和生产共识启用 |
| 独立效用 | [研究门](https://github.com/TrillionniumFoundation/Trillionnium-Chain/blob/a274332bda924f0296b45383e1a2964884ecf5d7/qualification/trajectory-useful-learning/useful_learning_gate.py)冻结参照，预留挑战，保留中止及消耗过的暴露。已有[固定采用集合归因](https://github.com/TrillionniumFoundation/Trillionnium-Chain/blob/660e56ddb933c9a30740599d86ea932d07dc6f5e/formal/pon-nakamoto-v1/ADOPTED_ATTRIBUTION.md) | 新鲜任务、诚实执行、用户许可、独立控制者与真实使用仍需外部事实。研究程序没有付款权 |

[最新链侧七进程比较](https://github.com/TrillionniumFoundation/Trillionnium-Chain/blob/679cfd74935fc9c3dec0dfdb85f9b15330ce22b8/qualification/trajectory-useful-learning/public_fit_compact.md)在 189 个公开文件、1,601 行上支持双模型重建。若协调端可缓存整数行，首次 70,102 字节。若只重算并传矩与专家，七次退出的传输从 2,704,466 降至 1,632,281 字节。二者数据保存条件不同。[早期撤回](https://github.com/TrillionniumFoundation/Trillionnium-Chain/blob/a274332bda924f0296b45383e1a2964884ecf5d7/qualification/trajectory-useful-learning/public_fit_withdraw.md)说明保留旧路由会改变最终类别。删除局部训练行后必须失效其依赖。三分区[文件等权实验](https://github.com/TrillionniumFoundation/Trillionnium-Chain/blob/a274332bda924f0296b45383e1a2964884ecf5d7/qualification/trajectory-useful-learning/public_fit_quality.md)均未过原门。

### 60 个源文件的独立性缺口

对 403 个分支的 401 个提交分别读取根，共 399 棵不同根树。排序后按分支、提交、树逐行计算的摘要与[同时期观测](https://github.com/TrillionniumFoundation/Trillionnium-Chain/blob/1590733031bd07cf77306f4341cb342989dda100/qualification/trajectory-useful-learning/public_fit_heads_403.json)相同，见[本轮核算](incremental.json)。[上游匹配程序记录](https://github.com/TrillionniumFoundation/Trillionnium-Chain/blob/1590733031bd07cf77306f4341cb342989dda100/qualification/trajectory-useful-learning/public_fit_next.md)给出最多 31/60，至少还差 29 个位置。排除 387 分支时已见的路径或内容之后没有新增合格配对。这里独立核对到分支、提交与根的一致性，未重跑全部路径匹配。该上限只约束此文件面板，不能拿模拟教师会话抵扣，也不能当作系统整体完成百分比。

## 新证据如何改变技术选择

1. [跨模型实验](TEACHERS.md)在同机四个进程回放 51,493 次训练回调。训练和影子预测分权，先建议后见标签。三源合并与校准单源比，全动作 3 胜 5 负。按同任务同角色同总量匹配后，混合只在 3/8 轮超过事后最佳单源。[链侧独立计算](https://github.com/TrillionniumFoundation/Trillionnium-Chain/blob/d4ce4d422137473ead25424bae4783676f99ed8d/qualification/trajectory-useful-learning/circuit_transfer/COALITIONS.md)发现 11/24 个工具目标来源平均贡献正、加入实际完整组合却下降。每个来源都应和当前服务组合比较。
2. [自解码](README.md)只给用户文本和此前自己生成的动作，整段函数名及顺序按组命中率为统一岭 39.50%、两层 BP 37.33%、稀疏回路 27.21%。[Chain 独立复算](https://github.com/TrillionniumFoundation/Trillionnium-Chain/blob/d4ce4d422137473ead25424bae4783676f99ed8d/qualification/trajectory-useful-learning/circuit_transfer/README.md)三项均未过门。固定入口、固定八头和平均规则即使事后任意换边，[上限仍为 38.08%](FRONTIER.md)。[逐请求置信度门](REQUEST.md)纠正 2 次但改错 5 次。下一步最值得投入的是专家训练、错误互补和学生实际接管后的反馈。
3. [原生 HIA](NATIVE.md)两种分片都在 26,364 个分数、338 次选择上完全匹配整数参考。[展开和投影缓存](FUSED.md)把配对耗时改善 5.319 倍，同轮混合路径为 164.70 ms，稀疏数组缓存为 8.96 ms。HIA 可用来锁定定点语义、指令与边界，当前不适合仅凭语言选择推断速度。
4. 在冻结表示 X 和平方损失下，A=XᵀX+λI 为正定矩阵，唯一最优读出为 A⁻¹XᵀY。加入一个样本 (x,y) 时令 u=A⁻¹x，直接改动为 u(yᵀ−xᵀW)/(1+xᵀu)。乘回新法方程即可验证。训练时间收益需要同时测特征、求解、更新、检查、撤回和同误差停止。任意编辑都只改变 X 所能表达的输出子空间。若两个需要不同标签的前缀具有相同特征，任何固定读出都不能兼顾，必须增加状态、改编码器或改任务。不存在从线性结论推出整体网络免 BP 的逻辑。

## 可实施的架构和验收条件

- **设备内**由用户主动连接允许的宿主 SDK。只读获准的可见事件，禁止默认采集隐含推理、原文、凭据和工具参数。按来源和用途分别授权、限定保留期。先预测再见答案，失败、取消和未接管均保留分母。成功回合可提议学习，不能据此推定因果价值。高维统计仍可能透露个人特征。跨端前须验证数据最小化、删除和用户级隐私预算，参照[用户级隐私学习](https://research.google/blog/fine-tuning-llms-with-user-level-differential-privacy/)。
- **设备间**以共享版本、特征、动作单位和先验区分兼容组。同契约读出可加矩，不同表示的小头先在许可锚点比较行为。保留全局默认和按需本地专家。只在候选带来的质量下界覆盖通信、调用、延迟及旧任务损失时加边，撤回时沿依赖重算。设置固定扇出、冷却期和失联回退。比较同预算随机图、集中模型、动态选源和图消融，同时记录边稳定性、专业化、负载集中和故障后恢复。预设拓扑和频繁连接不能作为组织涌现的证据。
- **证明有用性**先承诺父模型、候选、比较对象、数据时窗、计价、指标和失效规则。独立方在未曝光任务上随机分派或成对运行，不允许用教师成功率充当学生成功率。组差 d∈[−1,1] 独立时，单侧 Hoeffding 半径为 √(2 log(1/α)/n)。第 t 次分配 α总/[t(t+1)×层数×对照数]，因 Σ1/[t(t+1)]=1，可用并集界控制家族误报。各目标增益下界须越过预定门槛，旧域满足保持条件，并另过成本预算。中止照占额度。上线后还需独立消费和延迟反馈，才能谈经济结算。
- **独立基础模型**需同一个无外部教师调用的可部署学生，经历多轮新用户、新任务、旧任务保留和可逆升级。按独立拥有者数量、有效新样本数、训练总预算分别扩展，报告泛化曲线与跨域迁移。复制同一批轨迹只重加权，无法增加可辨识状态。固定数据和固定总算力下，重复来源、容量冲突和选择偏差足以破坏规模单调性。

## 外部研究如何约束这些判断

[DAgger](https://proceedings.mlr.press/v15/ross11a.html)与[多轮前缀重放蒸馏](https://arxiv.org/abs/2607.04763)说明应在学生访问的状态上评估纠错。重放只是降低采集成本的一条路。[DiLoCo](https://arxiv.org/abs/2311.08105)提供低通信分布式训练参照，需要可对齐的模型与优化过程。[稀疏多任务模块化](https://arxiv.org/abs/2610.32153)给出受限任务上的现象，应通过上述图消融检验是否适用于异质智能体。[TRIP-Shapley](https://arxiv.org/abs/2505.23246)刻画传播路径对贡献的影响，不能替代真实消费。

[WeightLoop](https://arxiv.org/abs/2611.07319)针对带实验反馈的科学预测器做受限编辑。[ALTER](https://arxiv.org/abs/2612.16706)先做任务适配再局部编辑以缓解遗忘。两者支持局部编辑与表示学习协作。当前最可检验的方案是固定读出快速更新，保留慢速表征训练及回滚对照。所有论文与上游研究各有自己的数据和比较条件，未用其报告数字充当本次实测。
