# Hepta 去中心化在线学习：源码审查、实修、证明与剩余闭环

日期：2026-12-04。研究资料核对至该日。本报告对应下列固定候选，不把未合并候选算成主分支已有能力。

| 仓库 | 本轮实现基线 | 对应候选 | 当时 main |
| --- | --- | --- | --- |
| hepta-private-ci | `3a001eaa79bdfc149d42afbd3120a327c80a1939` | [#8000](https://github.com/TrillionniumFoundation/hepta-private-ci/pull/8000) | `494689d10dde0883f9140b9ed6c42f1c97833fac` |
| Trillionnium-Chain | `74f36e5b7cfbce13dd73e98f25dd37bef06d7a94` | [#1064](https://github.com/TrillionniumFoundation/Trillionnium-Chain/pull/1064) | `59bd6ae4223caff6695dc9cf2ee2cdcdc6df5e88` |

## 1. 核心判断与本轮实际完成的事

“用户使用已有 agent 时，经过授权采集可见交互，在本地训练有界 Cell，再通过可组合接口、独立评估及当前版本采用构成分布式学习系统”是可实施方向。现有仓库已经包含若干必要组件，但尚未把同一个真实候选贯穿采集、训练、持久化、冷加载、采用、最终使用和净收益验证。当前代码及论文均不能推出“增加用户和 Cell 就必然形成新 foundation model”或“权重编辑可以普遍替代 BP”。

本轮没有创建每小时任务，没有启动 20–24 小时训练，没有用等待充当研究，也没有把之前完成的实验重新计为新增成果。完成的新增工作是：

1. **Neuron 多源当前贡献扣除。** 新增 `CellHeadActionOnlySourceSetV1::subtract`，沿用精确来源上下文和完整行承诺，规范重建剩余来源；新增五项原生测试。真实原整包入口通过 **380 项，零失败、零跳过**。编译、源校验及 runner 总计 43.843 秒，其中测试执行 11.749 秒；`just fix` 与严格 Clippy 均通过。详见[实现与原始回执](../cell_source_set_withdrawal_20261204_3a1d/README.md)。
2. **Chain 评估结果在生成费用输入前校验。** 原 `execute` 浅查 RESULT 后就生成 COST、DELIVERY，完整行、请求、路由和分数检查只在后续 reader 执行。新增九行生产逻辑把原校验器移到发布前，另在 worker 前拒绝已有发布文件。新增回归在原代码得到八个断言失败、两个晚到的文件创建错误；修复后 **86 项相关测试和 18 项源控制通过**，50 个原 capture JSON 字节不变。该实验显式使用 synthetic worker 和计量边界，没有冒充原生账本或模型执行。证据在 Chain 的 `evidence/paired-execute-validation-20261204/`。
3. **当前贡献扣除与历史遗忘之间的精确差距。** 推导父权重残留公式、符合实际 one-hot 目标的 Q24 反例，以及逐轮 Q24 冻结不能合并为一次实数映射的反例。432 组有理数检查全部满足，耗时约 0.080 秒。完整[证明](WITHDRAWAL_SCOPE_PROOF.zh-CN.md)、[脚本](verify_withdrawal_semantics.py)和[回执](withdrawal_exact_results.json)随本报告保留。
4. **真实入口审查。** 固定候选的生产调用检索没有发现 dense `CellHeadUpdateLearnerV1` 或多源 SourceSet 的外部生产 caller。既有 action/moment learner 的训练上下文 base、head scope，与外层 `propose_cell_update` 要求的 bundle base、Cell scope 不相同。已有 learner 单元与集成测试不证明它已通过真实 state owner。独立审查的 13 个固定 blob、函数入口和具体待接组件见 [OWNER_ADMISSION_GAP.zh-CN.md](OWNER_ADMISSION_GAP.zh-CN.md)。
5. **原生 HIA 未知操作复查和候选 CI 诊断。** 使用原请求键重观测原 HIA job，仍为 `HIA_OPERATION_UNKNOWN`，没有创建替代 job。Hepta 基线两个 Bazel job 的直接错误为远端 OCI 镜像拉取 401；它们不是已通过测试，也不是新增源码断言失败。

审查方式包括完整 tracked 路径清单、相关符号的固定版本搜索、关键训练/采用/评估/支付调用链逐文件检查、原始测试与 CI 日志核对。**路径和哈希盘点不是所有源码的逐行语义审计。** Hepta 原基线约 11,676 个 tracked 输入、Chain 对应完整源记录 42,585 个路径；不把这些数量写成“全仓每行已审”或“所有 blocker 已闭合”。

## 2. 当前各组件实际能证明什么

| 组件 | 当前证据支持的能力 | 尚缺的连接或证据 |
| --- | --- | --- |
| Agentd 可见 replay、terminal capture | 可记录本地可见事件和相关身份 | capture 本身不是训练授权；不能推定可取得其他 agent 隐藏思维链、logits 或内层状态 |
| Neuron action-only ridge / moments | 固定表示、明确监督、同父版本下的有界拟合与统计合并 | 无完整外部生产训练 owner；多源 constructor 尚未连到产品 adapter |
| 新增 SourceSet subtraction | 从当前固定上下文中精确移除承诺一致的原行，保留其余来源 | 不撤销授权、不落盘 lineage、不失效已发布后继、不去除父模型历史影响 |
| PFT selected readout | 特定线性读出 family 与当前 selected-owner guard | 不能自动接收另一 family 的 Cell head 或 Circuit bundle |
| ordinary paired / Circuit 评估 | 冻结任务、模型、路由及逐 Cell 记录；部分 verifier 可独立重算 | 固定评估不等于真实独立用户受益；各 model family 尚未统一 |
| Cell adoption owner | 持久本地 selection、单调 revision、SQLite 当前选择 fence | 没有自动网络训练/采用策略；selection 不能替代 FinalUse 授权 |
| Chain development fee 路径 | 冻结评估服务成本结算；本轮加强其输出前置条件 | 真实代码明确 NoGain、training_units=0、consumer-use=false、bonus=false、chainwork=0 |
| HIA 有界原生 kernel | 类型、整数语义和特定受限 profile 的验证能力 | 全 Cell signed-Q24 native bridge 的原运行未确认终态；端到端成本收益未测得 |

关键固定源入口：

- [Neuron 模块](https://github.com/TrillionniumFoundation/hepta-private-ci/tree/3a001eaa79bdfc149d42afbd3120a327c80a1939/codex-rs/hepta-neuron/src)。具体 source-set、statistics、ridge core 的 blob、SHA256、函数位置见本目录 `withdrawal_source_review/SOURCE_IDENTITIES.json`；真实 caller 清单见邻接实现证据。
- [PFT selected readout](https://github.com/TrillionniumFoundation/Trillionnium-Chain/blob/74f36e5b7cfbce13dd73e98f25dd37bef06d7a94/trillionnium/crates/trnm-pon-node/src/pft_selected_readout_v1.rs)。
- [三专家 integer evolution](https://github.com/TrillionniumFoundation/Trillionnium-Chain/blob/74f36e5b7cfbce13dd73e98f25dd37bef06d7a94/trillionnium/crates/trnm-mvcc-fee/src/model_evolution_v5.rs)。
- [development native 费用控制流](https://github.com/TrillionniumFoundation/Trillionnium-Chain/blob/74f36e5b7cfbce13dd73e98f25dd37bef06d7a94/trillionnium/crates/trnm-pon-node/tests/native_task_operation_v2/circuit_evaluation.rs)。
- [Cell adoption 边界](https://github.com/TrillionniumFoundation/Trillionnium-Chain/blob/74f36e5b7cfbce13dd73e98f25dd37bef06d7a94/trillionnium/crates/trnm-data-availability/src/cell/adoption.rs)及[持久 owner](https://github.com/TrillionniumFoundation/Trillionnium-Chain/blob/74f36e5b7cfbce13dd73e98f25dd37bef06d7a94/trillionnium/crates/trnm-data-availability/src/cell/adoption/store.rs)。

## 3. 旁路在线训练应该怎样定义

### 3.1 采集能观察、也获准用于学习的内容

一条合法训练记录至少要绑定：来源及授权 revision、用户/租户与任务范围、behavior model 及版本、动作前观测、工具调用与结果、时间和因果顺序、可核验结果、编码器与 target recipe、原始记录承诺、撤回及保留规则。训练授权需要和“允许 agent 执行某个工具”“允许保存 replay”“允许把模型分享出去”分别表达。

决策特征只能使用作出该决策之前可得到的信息。把教师的最终答案、后续成功标志或未来工具返回塞进本轮路由特征，会造成标签泄漏。教师输出可用作模仿目标，但教师本身可能答错；通过任务结果或独立 verifier 评价目标，才有机会积累有用技能。

只观察教师轨迹会产生分布偏移：学生稍有偏差，就进入教师演示没有覆盖的状态。下一阶段应允许学生在有界环境内生成自己的 rollout，再获取授权教师反馈或真实 outcome。多教师优势需要在同一任务、状态和预算下比较；不能把不同教师在不同题目上的最好结果拼成一个实际模型的成绩。[MOPD](https://arxiv.org/abs/2606.30406)研究了多教师监督学生自己的 rollout；[TrustMOPD](https://arxiv.org/abs/2609.23697)进一步研究监督可靠性。这些论文的接口条件不一定存在于只提供文本结果的第三方 agent API。

### 3.2 Cell 应共享可组合的语义接口

每个 Cell 可以提供局部策略、分类、路由、校准、记忆检索、规划或 verifier 能力。角色区分不要求每个角色都部署独立大模型。共享 encoder、保留有界专用 head 和明确状态所有者，往往更适合初期设备与通信预算。必须显式绑定输入表示、输出语义、置信/拒绝行为、版本、依赖及预算，才能判断两个 Cell 是否能安全组合。

模型 family 不能靠共同叫“Cell”就互换。首先选择一个小而完整的 family，贯穿真实采集、训练、冷加载、采用和消费；其他 family 要有明确转换与同一任务上的等价性/退化检查。否则独立成功的 demo 仍然不能成为同一模型的进化历史。

## 4. 高效 Neural Circuit 的条件

需要分开两张图：**学习通信图**决定统计、参数或编辑提案怎样交换；**推理功能图**决定一个请求经过哪些 Cell、消息代表什么、谁有最终动作权限。gossip 连通、节点发现和统计汇总，并不证明功能图形成了有用认知组织。

建议首先限定稀疏、有界、多版本 Circuit：冻结一个请求的 graph/model generation，限制跳数、消息字节、活动 Cell 数及总预算，使用类型明确的消息和 current-owner fence。局部 Cell 独立更新不能擅自改变其他 Cell 所依赖的表示或语义；共享接口变化需要协调、版本转换及集成验收。

Circuit 是否真的有用，应做以下等预算比较：

| 对照 | 排除的伪进步 |
| --- | --- |
| 同数据与总预算的单模型/单读出 | 更多参数或更多计算本身带来的提升 |
| 同一批专家、固定路由图 | 专家能力被误记成学到连接的收益 |
| 训练得到的稀疏路由图 | 测量真正路由与互补性收益 |
| 删除边、打乱消息、置零中间 payload | Circuit 只留下日志、实际推理不依赖连接 |
| router/cell 冷加载与滞后版本扰动 | 只在热缓存或一致快照下才成立的提升 |

学习边是否保留，应看独立任务上的净边际作用，并计入路由、序列化、网络、验证和失败尝试成本。所有请求逐步经过越来越多 Cell 会使延迟和通信成本失控；按任务选择少量专家更适合先验证可扩展性。对 Cell 分化的主张，还需观察跨独立任务和时间持续的专长、可重复的分工，以及对边干预的功能响应，不能仅展示一张越来越大的网络图。

近期 [DiLoCoMoE](https://arxiv.org/abs/2612.01273)在特定 MoE 设置中观察到专家与共享部分不同步会损害效果，增加 router 同步频率也没有自动解决。它支持“更新相互耦合，必须实测”的判断，不能外推为任意异构手机群已经可训练通用模型。

## 5. HIA 有用，但作用边界要准确

HIA 的适当位置是确定执行的小 kernel、受限算子组合、类型与数值边界、原生 worker 和证据生成。对于 Q24 affine/readout，清楚规定乘法宽度、累加溢出、除法取整和版本语义，可以显著降低跨节点复现与验证的歧义。若相同 kernel 被大量复用，编译和校验成本可在明确调用次数上摊销。

HIA 不会自动产生正确训练目标、获得未授权轨迹、解决 teacher 错误、证明 Cell 间功能互补，也不能单靠语言设计消除通信成本。是否更快，要把编译、首次加载、缓存失效、数据转换、kernel 执行和验证都计入，比较相同输出语义与相同目标质量。

已有 Q24 bridge 工作证明了受限分解和若干 conformance cases，但其原生运行仍需终态证据。本轮以原请求重新观测：host `x230`，job `1a23fc0978a-e37d-81db`，request SHA256 `82d1ec106e883de6cfddd509bcf14a8993bfe4a9ef6f8881857135a5a11899ac`，返回 `HIA_OPERATION_UNKNOWN`，明确要求继续观测原操作、不能分配替代操作。manifest discovery 能成功，不等于该 emit/evaluate 成功；本轮没有把新小 kernel 成功当成旧原生失败的替代证明。

因此 HIA 是值得继续实现和测量的执行层，当前没有足够证据宣布完整 Cell 训练或推理已获得原生时间优势。[Chain #1061](https://github.com/TrillionniumFoundation/Trillionnium-Chain/pull/1061)的一坐标有界残差 kernel，也不能替代全系统闭环。

## 6. 权重编辑与 BP：可替代的部分、不可推出的部分

### 6.1 当前代码已具备真正不需要 BP 的局部训练问题

固定表示和同一个父权重 `W0`，可拟合带 prior 的线性读出。代码同时拟合偏置，因此使用增广特征 `z = (phi(x), 1)`：

\[
\min_W \sum_i \|Wz_i-y_i\|^2+\lambda\|W-W_0\|_F^2.
\]

设 `G = sum(z z^T)`、`H = sum(y z^T)`，则

\[
W=(H+\lambda W_0)(G+\lambda I)^{-1}.
\]

充分统计可以在完全相同的表示、监督、父版本和样本唯一性规则下汇总；prior 只加一次。平均各节点已经拟合出的权重，通常不等于对合并数据拟合。当前小维度、有限行数、已知监督的 head，闭式或受控 Cholesky 是有价值的无 BP 更新，不需要为了使用“训练”一词而强行改成梯度下降。

该结论依赖固定表示能保留所需信息。若 `phi(x1)=phi(x2)` 但两任务要求不同目标，任何只看到 `phi` 的确定读出都会对二者输出相同结果；增加 Cell 数、换求解器或精确算术都不会恢复被编码器丢掉的信息。要学习新表示、长上下文状态或跨步骤策略，需要改变可观测表示/模型结构，并重新评估其学习方法。

### 6.2 截至研究日期的新权重编程证据

- [Sparks of Intelligence in the Weight Space of a Language Model](https://rikiyat.github.io/blog/weight-space-programming/)（2026-11-02）报告了很小比例权重修改改善特定模型推理行为的现象。它说明一些行为瓶颈可以通过结构化小编辑改善；单个结果不证明任意能力都能直接写入，也不能把发现编辑所用的搜索和评估算力删掉。
- [WeightCode](https://arxiv.org/html/2611.25476v2)（2026-11，v2）研究显式权重程序。其附录中新算子独立成功并没有自动产生组合泛化：报告独立测试 100%，组合测试 5.95%。这正是 Cell 原子技能到 Neural Circuit 整体功能之间需要额外验证的差距。其主协议限制 target-label 导出的求解器、BP 和相应输出目标优化；Hepta 的有标签 ridge 是另一种无 BP 学习，不应冒称复现该严格协议。
- [WeightLoop](https://arxiv.org/html/2611.07319v2)研究学习可迁移的编辑程序，但具体编辑器仍会使用正则最小二乘或 L-BFGS 等方法。模型权重不经 BP，不意味着程序发现和局部优化没有计算成本。

因此建议把“权重编辑”拆成闭式读出、解析局部约束、跨模型可迁移编辑程序、搜索得到的编辑策略等可检验类别。选方法应以同任务的最终质量、保留能力、完整成本和真实 runtime 兼容性为依据，不能以“都叫算子”推断可互换。

### 6.3 端到端速度需要的比较式

\[
C_{\rm edit}=C_{\rm capture}+C_{\rm encode}+C_{\rm editor\ discovery}
+C_{\rm solve}+C_{\rm all\ evaluations}+C_{\rm communication}
+C_{\rm verify}+C_{\rm cold/adopt}+C_{\rm future\ inference}.
\]

基线 BP 也采用相同任务、数据、质量目标和保留门。应比较达到同一门槛的 wall time、CPU/GPU 秒、峰值内存、网络及 teacher tokens；所有失败候选和编辑搜索计入。可摊销发现成本，但要声明复用任务数量和失效条件。局部 solve 毫秒、测试无 GPU或更少可训练参数，都不能单独推出整体训练时间优势。本轮做的是有界正确性检查，没有提供这一速度对比。

## 7. 新证明：贡献撤回不等于模型遗忘

在相同保留 Gram `G`、RHS `h` 与 `lambda>0` 下，令 `p_s` 是已受撤回来源影响的父权重，`p_0` 为干净参考父权重。由 ridge 的一阶条件直接得到：

\[
\boxed{w_{\rm del}-w_{\rm clean}
=\lambda(G+\lambda I)^{-1}(p_s-p_0).}
\]

`G` 的零空间完全保留父权重差异。以两个 one-hot 动作、纯 bias、`lambda=1` 为例：干净父 `(0,0)` 经 A 标签 `(1,0)` 后变成 `(1/2,0)`；移除当前 A，只用 B 标签 `(0,1)` 拟合得到 `(1/4,1/2)`；真正从干净父只用 B 得到 `(0,1/2)`。两者都选择 B，准确率可以相同，但第一动作仍差 4,194,304 个 Q24 单位。

实际代码每轮 `.round()` 到 Q24 还带来额外边界。令 `q=2^-24`、`G=lambda=1,h=0`，每轮解为旧参数一半，但 `Q24(q/2)=q`，可以永久留住一个单位；两轮实数映射合成后才舍入却有 `Q24(q/4)=0`。因此干净重建必须遵守原逐轮求解、舍入和接受门，不能用一次未舍入矩阵乘积代替。

这并不否定当前新增 subtraction。它准确关闭的是**固定父版本下当前来源贡献排除**。更强的遗忘需要干净 anchor、受影响 encoder/targets/选择/超参/后继的依赖闭包、合法重建、旧 artifact 失效和真实 runtime 重载。现 Statistics 把 parent、binding、head scope 和 context 私有绑定，不能直接改 digest 在新 anchor 上套用旧统计。复用合法数值统计重放是有条件的优化方向，还需要受审重建入口。

这与[可审计算法级遗忘定义](https://www.usenix.org/conference/usenixsecurity22/presentation/thudi)一致：必须明确使用什么重建算法和参考历史，有限 probe 相同不能证明来源从未影响模型。在线世界还存在策略改变后续观测的因果依赖；“在固定保留日志上重训”不等于恢复一个从未使用该来源的反事实世界。

## 8. PoUW 的可执行定义

需要分别验证四件事：确实执行过工作、提交不是重复或搬运、工作提高独立任务的效用、该效用符合经济与共识规则。训练日志和 artifact hash 有助于身份与完整性，不自动证明物理计算量或有用性。[Proof-of-Learning is Currently More Broken Than You Think](https://arxiv.org/abs/2208.03567)展示了相关记录证明的廉价伪造问题。

较合理的初期做法是先把 useful-work 作为有预算的应用层评价合同：冻结任务、参考模型、候选、数据切分、成本规则和 verifier，锁定本轮候选后在独立 holdout 上检验，使用 retention 门及当前授权 revision，记录冷加载后实际使用。候选的重复提交、共享祖先、抄袭成果及重复统计需要归因与去重，不能按 Cell 或账号数量奖励。诚实完成但没有增益的评估仍可按事先合同支付成本；它不应领取学习增益奖励。

Chain 当前真实 development 路径正是后一种费用场景，明确使用 NoGain、training_units=0、actual_consumer_use_verified=false、learning_improvement_bonus=false、chainwork_awarded=0。本轮修复防止未完整验证的结果过早生成费用输入，没有把这些 false 改成 true。新的同步验证也位于旧 worker CPU counter 之外，所以完整成本计量仍有明确缺口。

将任意外部 benchmark 分数直接授予共识权重，还需处理可验证性、评估泄漏、Sybil、串谋、非平稳任务和评估者集中化；这些不能通过把评估记录上链来消除。当前证据只足以继续应用层闭环，不足以声称新的共识已具备 useful-learning 安全性。

## 9. 从 Cell 集合到 foundation model 的判定门

“综合所有模型长处”应先改写成可比较的有限任务域目标：在预先声明的域集合、保留门和统一成本下，学生或可独立运行的组合模型是否稳定接近或超过每域最优可用教师，同时保持跨域和未见任务上的泛化。推理时仍依赖调用教师的系统，应按其真实依赖报告；只有记录汇总或固定专家选择器还不能证明形成新 foundation model。

真正支持长期主张，需要连续看到：

1. **新贡献有效：**独立用户/任务增加后，去除重复及泄漏，未见任务质量提高。
2. **分布式扩展有效：**同时报告固定总预算下的系统效率，以及增加预算后的数据/计算扩展；不能把预算上升全部归因于去中心化。
3. **Circuit 功能有效：**边与消息干预导致可预测的功能下降，固定路由及等预算单模型无法解释全部提升。
4. **独立推理有效：**冷加载后学生自己的参数/状态提供能力，未隐藏实时教师代答。
5. **持续学习有效：**新域进步时旧域保留，版本、撤回、回滚和失效传播仍正确。

当前还没有这些条件一起满足的真实多用户实验，因而不能报告“自发形成组织”或“foundation model 已出现”。用户和并发 Cell 数是资源量，新增独立信息、兼容表示、正确反馈和可复用组合才是可能带来能力增长的机制。

## 10. 剩余 blocker 与严格关闭条件

| 优先级 / blocker | 当前状态 | 关闭它必须观察到什么 |
| --- | --- | --- |
| P0：真实 action-head owner admission | learner/context 与外层 state-owner 的 base/scope 不匹配；固定候选的相关符号检索未发现生产 caller | 独立训练 scope 与真实 Cell owner 同时被明确绑定；当前 Replay/ModelUpdate 授权、撤回、版本和持久 proposal 均经真实入口执行；不重命名 digest 绕守卫 |
| P0：统一 model family 的 Cold → Adopt → FinalUse | PFT、dense head、ordinary paired、Circuit 等仍分离 | 同一候选 artifact 与依赖在真实 runtime 冷加载，经当前 owner 采用并完成最终使用；过期、撤回、重启和错误 family 均拒绝 |
| P0：全链路真实成本与收益 | 新增校验成本不在旧 worker counter；已执行评估成本不是学习奖励 | 捕获到消费全过程计量，独立收益和旧能力保留过门；明确成功/NoGain/失败费用及去重 |
| P1：多源产品 adapter 与授权撤回传播 | 当前 subtraction 与单源数值 proposal adapter 可用；多源 owner 没有接通 | 保留全部来源的授权和上下文，不伪装成单源；撤回能持久化并影响所有派生版本及 pending adoption |
| P1：历史遗忘 | 已证明仅扣当前统计不充分 | 明确干净参考历史及依赖闭包，按真实逐轮算法重建、冷加载、失效；无法证明的基础预训练来源不扩张主张 |
| P1：原生 HIA 全 Cell 数值及成本 | 原 exact job 仍 UNKNOWN | 原操作确认终态、同语义 conformance、原始冷/热/编译成本；不能用另建更小 demo 抹掉旧状态 |
| P1：候选完整 CI / 原生 gates | 定向本轮验证通过，基线 hosted CI 仍有失败或取消 | 精确发布源的 required checks 真实通过；基础设施失败和代码失败分别解决，不跳过 gate |
| P2：真实跨用户迁移和保留 | 缺新鲜独立用户上的闭环结果 | 冻结验收、独立分割、充分重复、保留与成本对照；停止规则事先确定 |
| P2：自发 Circuit 和 foundation scaling | 仍为研究假设 | 上节的等预算对照、边干预、独立推理、跨域扩展与持续学习同时成立 |

本轮前两个代码缺口有具体补丁和真实回归，数学边界也已变成可复查命题。其余项保持可定位的未闭合状态，没有用“添加一个状态字段”“演示一条成功日志”或增加运行小时数代替证据。

## 11. 验证与资源纪律

Neuron 使用原 `just test -p codex-hepta-neuron --locked --offline --test-threads 2`，单 CPU、4 GiB、两个 worker；完整源输入前后不变。首次 native 准备因为旧缓存缺少基线最终 allowlist 条目而失败，已保留失败并恢复精确 published blob 后核对完整树，未替换源码。随后原 scoped fix 与严格 Clippy 通过；按仓库规则最后格式化后不做重复测试。

Chain 使用原 Python 四相关模块及原 current-source controls，不构建整个 Rust workspace。稀疏 checkout 第一次因缺少原 fixture 而失败；恢复与基线 Git blob 完全一致的 fixture 后原断言通过，失败记录保留。原四冻结 PQ 输入未改，source map 的计划条目及依赖摘要重新绑定，HOLD 未改变。

基线 Hepta `blocking-ci` run `47297137726` 中，job `144919540792` 与 `144919540951` 明确在远端准备 filesystem 时拉取 `mbolin491/codex-bazel` 的固定 OCI digest 得到 HTTP 401。Linux job 记载没有执行其 269 个测试目标，故没有将其当成新的代码测试结果。修复凭据/镜像供应或重新选择经批准的等价执行环境后，仍需原 gate 实跑；本轮未改凭据或放宽 gate。

所有新短实验都围绕具体不确定性，没有长时间占机来充当进度。当前证据不支持“连续运行二十小时”或“全目标完成”的说法。本报告及相邻回执保留精确源、失败、修复和验证范围，便于后续工作从真正未闭合的入口继续。
