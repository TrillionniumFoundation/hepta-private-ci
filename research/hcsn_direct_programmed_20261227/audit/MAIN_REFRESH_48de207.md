# main 固定增量复核：48de207

本补记只复核 `beab161a409ec0c621d016065c632a7af905cae3` 至 `48de20776b0e0cd863f6112b2c2295774f020d38`，不追随更晚的 main。新 head 提交时间为 **2026-12-27 12:13:25（America/New_York）**。此前报告的仓库、路径及分支计数继续表示其原固定快照，不被本补记改写。

## 1. 增量范围与结论

GitHub compare 返回 **ahead 11 / behind 0 / total commits 11**，merge base 正是原审计 head。新增 **86 个文件，全部为 added**：57 个位于 `research/hcsn_foundation_20261227/`，29 个位于 `tools/hcsn/foundation_20261227/`。没有修改或删除原有文件，亦没有改变原生 Cell、Neuron、PFT 发布器或 canonical owner 的既有源码。[固定比较](https://github.com/TrillionniumFoundation/hepta-private-ci/compare/beab161a409ec0c621d016065c632a7af905cae3...48de20776b0e0cd863f6112b2c2295774f020d38) 的完整文件清单和连续父链保存在 [MAIN_REFRESH_48de207.json](MAIN_REFRESH_48de207.json)。

**这一增量具有实质相关性。** 它新增了另一套直接赋权 HCSN stem：真实 moving-implicit 动力学、七族四维数值参数场、0.1B／0.5B／1B 存储实现、1,438 参数紧凑实现、真实局部编辑，以及 Q24 HIA 插值。新增同任务对照明确支持紧凑实现，因而应收紧“最优架构”的表述：当前固定数值任务应优先选紧凑已知算子；不能由本轮或新增主线的大参数工件推导规模收益。整体“共同状态、类型化技能、保留约束、私有状态与可逆代际”的设计方向仍成立。[新增架构](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/48de20776b0e0cd863f6112b2c2295774f020d38/research/hcsn_foundation_20261227/ARCHITECTURE.md)；[新增独立裁定](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/48de20776b0e0cd863f6112b2c2295774f020d38/research/hcsn_foundation_20261227/INDEPENDENT_ARCHITECTURE_VERDICT.md)

本次逐项读取核心实现、资格及比较记录，并重新计算七个核心文件的 SHA-256；全部与所保存执行回执一致。该检查绑定当前源码与已有回执；本补记没有重新执行大模型、访问远端完整权重或重跑 HIA。文档、JSON、源码阅读清单与摘要校验均保存在伴随元数据，避免把保存的执行结果称作本次新增运行。

## 2. 新增可直接利用的构件

### 2.1 真正进入状态方程的解析控制

`HCSNCell` 复用原 `MovingImplicit / MovingPhase`，状态为 `(x,v,b)`。接口包括 `initial_state()`、`step(state, drive, boundary_logit)`、`analytic_control(state, next_margin=..., next_boundary=...)`；另有 `AnalyticHCSNBank.step_many`。反解先检查目标边界单步可达，再由指定下一 margin/boundary 推出 drive 与有限 logit；恢复变量 v 的下一值由动态决定，不是第三个可自由指定的终点。

其保存资格为：15 个直接目标最大误差 **8.881784197001252e-16**，104 个场点与标量参考误差 **1.1102230246251565e-16**，31 cells × 9 steps 的最大状态误差 **3.1086244689504383e-15**，实际隐式方程最大残差 **4.440892098500626e-16**。这使先前“因果物理逆算子可直接构造”的建议现在有一个明确的 typed adapter。[适配器源码](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/48de20776b0e0cd863f6112b2c2295774f020d38/tools/hcsn/foundation_20261227/hcsn_adapter.py)；[最终资格](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/48de20776b0e0cd863f6112b2c2295774f020d38/research/hcsn_foundation_20261227/ADAPTER_QUALIFICATION_FINAL.json)

需要保留物理语义：该核的 reset/refractory 已进入 Risk 场，**相位状态没有 hard-reset 事件**。它不能直接替换本轮 first-hit、renewal count、有限信念更新的事件模型；应作为不同 profile 的技能组件并明确状态和时间单位。原标量 Call 的一个 ULP 上界超出量被记录，初次失败回执保留，最终资格使用明确的舍入预算。

### 2.2 持久化紧凑程序与格点参数场

`StructuredStem` 和 `CompactProgrammableStem` 共用四坐标输入 `(signal,target,uncertainty,budget)`、十四个数值通道、七族映射、状态快照和 head patch。信号/目标范围为 [-1,1]，不确定性/预算为 [0,1]。只有 drive 与 boundary_logit 直接驱动当前状态方程；其他十二通道仍需真实消费者。`belief_score` 是人为 logistic 分数，`running_utility` 是声明的局部二次效用，不是经验后验或根 NDU。[直接规则](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/48de20776b0e0cd863f6112b2c2295774f020d38/tools/hcsn/foundation_20261227/program.py)；[加载、前向与状态接口](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/48de20776b0e0cd863f6112b2c2295774f020d38/tools/hcsn/foundation_20261227/model.py)

大场在 signal/target 上采用局部四点插值，在 uncertainty/budget 上采用两点插值；非光滑绝对误差由两个 ReLU 单元及九个真实系数单独表示。单族事件最多读取 **1,103 个系数**，并非每次执行全部 1B。紧凑实现则持久化 35 个家族系数、20 个共享系数、9 个 ReLU 系数、1,372 个 head 系数及2个物理系数，共 **1,438 个 F32 参数**、163 个非零值、5 个文件，合计 **6,392 字节（含 .npy header，不含 manifest）**。其前向读取这些实际权重，并不调用编译器的参考公式。[紧凑源码](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/48de20776b0e0cd863f6112b2c2295774f020d38/tools/hcsn/foundation_20261227/compact.py)；[紧凑工件与早期 smoke 记录](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/48de20776b0e0cd863f6112b2c2295774f020d38/research/hcsn_foundation_20261227/COMPACT_CANDIDATE.md)

## 3. 已保存的三档结果与紧凑对照

以下是新增主线的**另一组模型**，不是本轮 `direct_programmed_stem_20261227` 的 GPU 工件。它们的精确参数量、输入与执行方法均不同，两个系列不可混为同一 checkpoint。

| 新增主线标签 | 实际 F32 参数 | 实际文件字节 | 最大场误差 | 最大状态误差 | 场中位 μs | 完整 step 中位 μs |
|---|---:|---:|---:|---:|---:|---:|
| compact | 1,438 | 6,392 | 5.3644180431e-8 | 9.5676703449e-8 | 11.950 | 241.065 |
| 0.1B | 99,550,567 | 398,203,548 | 6.4388063605e-4 | 2.6719994675e-4 | 587.347 | 853.507 |
| 0.5B | 498,550,119 | 1,994,205,340 | 2.7122350384e-4 | 1.7710999103e-4 | 628.3005 | 882.1405 |
| 1B | 998,191,653 | 3,992,775,060 | 1.8853204939e-4 | 1.1610379557e-4 | 670.984 | 913.135 |

比较使用相同 **1,694 个字段输入、56 条轨迹／2,688 步**；每种场计时三遍，共5,082次调用。所有最终误差门通过。直接解析源码基线的场／step 中位耗时为 **14.660／244.130 μs**。环境是 AI MAX 上 CPU、单线程 BLAS、Python 3.14.4／NumPy 2.5.5／SciPy 1.18.1；完整文件校验和预热已经影响缓存，没有 GPU 或能耗比较。不同设备、任务及批量设置下不能拿此表与本轮 GPU 延迟作速度比。[最终同机比较](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/48de20776b0e0cd863f6112b2c2295774f020d38/research/hcsn_foundation_20261227/results/implementation_comparison.json)；[三档资格摘要](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/48de20776b0e0cd863f6112b2c2295774f020d38/research/hcsn_foundation_20261227/results/qualification_summary.json)；[实际构造记录](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/48de20776b0e0cd863f6112b2c2295774f020d38/research/hcsn_foundation_20261227/results/build_report.json)

同任务结果支持：**网格扩容降低插值误差，但紧凑图在此任务上更准确、延迟更低且存储显著更小。** 当前差异不是新知识增长。三个大场实际保存位置记录为 `/home/qq/workspace/hcsn-foundation-c7da57679085/models/{0.1B,0.5B,1B}`；Git 保留 manifests 和结果，本补记未重新读取这三个远端大工件。[最终结果及存储身份](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/48de20776b0e0cd863f6112b2c2295774f020d38/research/hcsn_foundation_20261227/RESULTS.md)

### 实际编辑

三档均执行 `LEARN W[0,6] += 0.0625`，使 drive 增加 `0.0625 × uncertainty`。128 个输入检查输出差异，64 步独立状态推进产生约 **0.1063401** 的最大状态变化；其他 LEARN 通道与 CTRL 保持、冷加载、满秩冲突拒绝、旧快照拒绝和精确撤回均通过。1B 的 drive 增量误差 **3.8347883133e-9**，线性保留残差0，实际只改一个系数。它补强了“编辑会改变真实动态”的证据，尚未证明该改变改善外部任务。[受保护局部求解](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/48de20776b0e0cd863f6112b2c2295774f020d38/tools/hcsn/foundation_20261227/editor.py)；[实际编辑验收路径](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/48de20776b0e0cd863f6112b2c2295774f020d38/tools/hcsn/foundation_20261227/qualify.py)；[1B 编辑回执](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/48de20776b0e0cd863f6112b2c2295774f020d38/research/hcsn_foundation_20261227/results/1B/edit_qualification.json)

## 4. Cell、PFT、HIA 合同增量

新增的 Cell/PFT 审计补充了具体限制，但本次 diff **没有实现这些生产合同的变更**：

- 现有 Cell V1 的 drive/prediction 投影每路宽度1..256，Q24范围[-8,8]；新代码提供十四维投影，仍标记 `runtime_owner_call=False`。共享 encoder 身份、scope/frontier、canonical provider、真实 outcome 到下一代采用未因此闭合。
- 原生 PFT V1 为2..16个逻辑 owner、每owner一个分片、每分片至多64 MiB，只支持 F32LE/F64LE。按其容量上界，F32最多268,435,456个标量；0.5B/1B仍需显式新版发布/准入合同。新增研究存储把逻辑 owner 与物理 chunk 分开，不能把它当作原生 V1 已兼容。
- PFT 仍用于参数、学习记忆、数据上下文、边界可达性与代际成本。有限零空间解和最小能量准则没有证明从少量端点唯一识别未知全网，也没有关闭共享表示与未来任务验证。

以上均可定位到 [Cell 合同审计](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/48de20776b0e0cd863f6112b2c2295774f020d38/research/hcsn_foundation_20261227/CELL_REQUIREMENTS.md)、[HCSN/PFT 审计](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/48de20776b0e0cd863f6112b2c2295774f020d38/research/hcsn_foundation_20261227/HCSN_PFT_AUDIT.md)、[跨仓范围](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/48de20776b0e0cd863f6112b2c2295774f020d38/research/hcsn_foundation_20261227/CROSS_REPOSITORY_SCOPE.md)；这些是新增审计与研究实现，不是原生 owner 接入回执。

HIA 新增的是归一化 Q24 插值 `floor((a*(Q-t)+b*t)/Q)`。保留 ELF 13,712字节，189个有效整数输入精确一致，服务端7个超界 trap，本地wrapper拒绝9类非法输入。它以每次查询6次真实native调用连接 Call/Risk 查表，1,000点经验最大误差分别 **1.1145600915e-4／2.4551577583e-5**。baseline与candidate是同一artifact，回执为 `unchanged`、`adopted=false`；当前profile不支持独立全输入native refinement证明。该构件与本轮Q30状态更新互补，完整浮点、矩阵、隐式相位和Cell全链路的HIA资格仍然开放。[HIA 说明](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/48de20776b0e0cd863f6112b2c2295774f020d38/research/hcsn_foundation_20261227/hia/README.md)；[本地原生资格](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/48de20776b0e0cd863f6112b2c2295774f020d38/research/hcsn_foundation_20261227/hia/LOCAL_QUALIFICATION.json)；[服务端回执](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/48de20776b0e0cd863f6112b2c2295774f020d38/research/hcsn_foundation_20261227/hia/EVALUATION_RECEIPT.json)

## 5. 对本轮架构结论的具体修订建议

这是基于新证据的选择建议，尚未实施组合或取得跨实现共同任务结果：

| 层次 | 新证据后的优先方向 | 原结论保留范围 |
|---|---|---|
| 已知数值函数 | 优先新增主线1,438参数紧凑HCSN程序，作为直接规则任务的强基线 | 不以稠密展开量代替知识量 |
| 物理持续状态 | moving-implicit的可达目标逆控制、renewal/first-hit分别保留为明确profile | 不混同连续Risk修正与硬reset事件 |
| 信念与有限规划 | 保留本轮真正Bayes/alpha-vector控制种子，与logistic score区分 | 当前仍是有限声明模型 |
| 参数保护与生命周期 | 组合受保护语义坐标、局部技能head、实际字节回滚和私有状态身份 | 保留约束只覆盖已声明域和锚点 |
| 可增长容量 | 优先新增有来源的知识、长期寻址记忆和任务残差 | 当前两套大模型都未证明容量带来迁移收益 |

因此，新增 main **强化了紧凑算子优先的工程判断，并提供了新的可复用动态适配器**；没有推翻本轮受保护语义通路的数学性质、实际 GPU 资格或有限控制结果，也没有把生产干细胞／通用 foundation 的剩余阻塞项自动关闭。最终选择仍须在相同可见信息、外部任务真值与总预算上，比较 compact、直接解析、记忆检索和必要的大模型构件。

## 6. 可追溯性

- 本次读取使用固定 SHA 的 GitHub 只读接口；不更改 main、工作分支、源码、权重或既有报告。
- 比较API返回86个文件，低于300文件上限，11个提交的父链连续回到原base；完整清单保留于JSON。
- 七个源码重新计算 SHA-256 后与已保存执行身份一致：`program.py`、`model.py`、`compact.py`、`editor.py`、`hcsn_adapter.py`、`benchmark_reference.py`、`qualify.py`。
- 这是固定增量的源码／执行证据复核；既有物化、CPU资格与native结果明确归属新增主线保存回执，不计为本轮重新运行。

