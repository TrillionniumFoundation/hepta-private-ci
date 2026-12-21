# 条件表示修复：真实可观测时钟与 Reset 边界的源码依据

本项只读取已冻结归档中的四份原 Python 源码并作 AST/字节核验，没有导入执行这些模块、解析模型或世界状态、计算门值、生成候选、重算 Actor/DP 或求解。它补齐 199 维时钟残差设计的输入语义，不表示已验证该设计有效；N1 仍优先。

## 决策时钟确实属于原观察

`joint_task.py` 的 schema 是 `joint-current-at-due-fixed-deadline-v1`。`validate_public` 固定 `deadline=6`、`target_tick=6`、初始 budget=3，公开未来六步的 duration、drive、reliability、read_price、read_delay 等字段。`initial` 明确产生 `tick=0`；`Owner.step` 将当前 state 交给动作状态转换。

`legacy_task.py::public_features` 的第 0 个公开特征就是 `state["tick"]/6`。后续第 1–11 个特征包括剩余预算、elapsed、charges、broken、是否 pending、pending 距 due 的时间、最后观测和公开费用/失败概率。其后追加六组公开 duration/reliability/read_price/read_delay，共 36 维。`joint_task.py::public_features` 再追加六个 drive 和 prior_distance，组成 43 维；`joint_deploy.py::predict` 将它们作为 85 维 head 输入的首 43 维。

因此，时钟残差是让已公开的时钟绕过固定 H48 压缩后直接影响三个 continuation 分数，不是引入原本不可观测的隐藏信息。它是否提供原 Q147 无法在保护门内表达的自由度，仍须实验判断。不得宣称原 H48 完全丢失时钟，也不得把现有失败直接归因于隐藏状态别名。

如下一协议选择剩余时钟门，应从原整数 `state.tick` 定义，例如 `g=RN64((6-tick)/6)`，明确整数减法、F64 除法顺序。`1-RN64(tick/6)` 不应在未经位字比较时视作同一实现。若选最后一步指示门 `g=1[tick==5]`，其 0/1 可精确存储，但这又是另一固定假设，不能见结果后在两门之间挑选。当前未选定实际新门、未计算任一真实状态的 g。

## READ、完成边界和终止

`due_request` 的 READ 使用请求时 `source_tick=t`，完成时 `due_tick=t+read_delay[t]`。只有该 due 恰为下一 tick 时，当前一步才读取完成内容。`successor` 要求 completion 恰在 due 边界出现；成功观测记录 `observation_tick=due`，并保留 source_tick 作历史元数据。新任务的 history 特征按 observation_tick 编码；不能借用 legacy history 按 source_tick 编码的旧语义。

每个合法 continuation（WAIT、READ、REPAIR）都将 tick 增加 1，并加上对应公开 duration 和 latency fee。READ 减预算、加 read fee 并建立 pending。STOP 和两个 SUBMIT 立即设置 terminal，并清空 pending；它们不会再推进 tick。终止奖励仍针对固定第六边界的标签，而不是早提交时的当前隐藏状态。

`legal` 在 tick=6 关闭全部 continuation，但保留三个终止动作。原 `frozen_value_core.py` 再对实际保存的 continuation 边核验 `child.tick=parent.tick+1` 和严格 DAG 顺序，并按保存的非负概率作精确行归一化。它的价值递推没有额外 gamma，费用位于 `p*(V_child-fee)` 内。

## 不混淆三种 reset

此任务的 REPAIR 只将 `broken=False` 并收取 repair fee；随后照常前进一步。它不把 tick、budget、历史或 mass 复位。完成时 pending 清空、失败时 broken 置真，都是另有明确定义的状态更新。源码中没有在同一个已冻结 DAG 内重开新 episode 的边。

`joint_deploy.py::represent` 每次预测都从公开 prior_mass 开始，按当前 tick 重放观察历史。GRU 分支内名为 `reset` 的量是 GRU 的门；解析 tables 分支则执行冻结转移和贝叶斯归一化。这里的源变量名不能被当作 Hepta Neuron First-Passage/Reset 数学算子的实现证据。底层 core/table 构造的 first-passage 数学语义仍需其自身冻结源码与模型合同；本项没有重解析该 core，也没有选择或执行某个模型 family。

## 扩展约束前仍须补齐的身份绑定

如果将 g 直接接入三个 Q residual bias，原完整输入组键必须追加 g 的实际原字；原组中的成员若 tick/g 不同，应拆为新组。**本项没有读取 76,984 状态或检查旧组中 tick 是否一致**，所以不报告新增组数或别名消解收益。

原 13,165 active 行的 origin 0/1 必须分别通过原 group→members→冻结 world/state 关联恢复可观测 tick，再扩展三列 ±g。仅凭保存的 H49、原 Q 分数或 group ID 不能反推一个时钟字。原 147 盒、完整 199 半径、原正 margin/常量/tie、required_allowed、49 目标和保护路径均需在扩展函数上保持。旧 H48 不变可让其缓存继续使用，但新 g 的来源、计算字序和每次读取仍要独立计数。

同一观察门的直接约束求解与真实 BP 必须共享目标、3 个可变参数、起点、数据、总半径和最终验证门。原公共 tick 已进入旧网络，因此恒 1 门控制主要检验新增 bias 自由度，时钟门控制检验绕过 H48 的状态依赖，不能将这组消融称作证明 GPT 已自动发现一般神经电路。

即使新门最终有收益，也需区分函数空间与参数预算：若在完整合同支持上 g 恰位于原 H49 列空间，则新增三列未增加这些点上的线性函数空间，但可能改变受盒/范数限制的可达参数集合。该列空间关系当前未检查。199 维是公开声明的新参数族，保持数值半径 4 不意味着它与原 196 维家族具有相同函数预算；不能把这个架构消融的收益归为原 Q147 同域直接修复。

## 原件定位

原归档：`e6_alias_preflight/inputs/INPUTS_FROZEN.zip`，9,645,767 B，SHA-256 `eeebbd0138dba41d2e0d197e66aad6e896e48d393054e8dfa5ef460e8e2a7e67`。只抽取以下源成员，完整字节与函数行号索引保留在同目录 `SOURCE_ONLY_MANIFEST.json`。

| 源码 | 字节数 | SHA-256 |
|---|---:|---|
| joint_task.py | 12,845 | `51139ba57004f2a5d69381af2f781b3717404318f122d8b6bec8416004efffa5` |
| joint_deploy.py | 4,445 | `c91ef40c484000e2a2b923425467c03fbbfb4e15a1f54856f6c850f9242c8e26` |
| legacy_task.py | 12,163 | `d8e88364932bb344e4df811f40163550e9c198b8e34778b5664c72367f4bde06` |
| frozen_value_core.py | 4,912 | `b98f3c44bbb181f348d9e25e593ad2d160afbfb6a9ccd1af3d6e3c328e4e1314` |
