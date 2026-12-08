# Catalog 已记录 root phase 的独立后处理设计

状态：设计稿，尚未运行 native、读取实际新资格张量或派发任何 provider 任务。本设计不改原 catalog 源、协议、梯度、人口、资格结论或账本，只声明一个未来可独立预登记的同轨迹辅助分析。

## 1. 同一无限目标、两种有偏截断

原 frozen catalog 目标是 global zero-flow data aggregation 加 H=2、`i=β=1/2` 内容递归，single-output `G=1+k`。它是既有偏好控制目标，没有 distribution-proper 声明。固定 encoder/生成器/条件 leaf law，仅 actor 最后一层可导。无限目标记为 `g_*=∇φ logU_*`。

原 engine 先拒绝完整 data roots 直到成功，然后丢弃成功内部 future、运行 fresh outer。原已注册输出为

\[
G_{outer,64}=G_{outer,\infty}\,1\{W_{root}+W_{outer}\le64\}.
\]

新的分析对象是 **root-phase 单独 R=64** 的完整成功树输出

\[
G_{tree,64}=-S_{accepted\ root}\,1\{W_{root}\le64\}.
\]

S 包括该 accepted public root 的整棵内部 DFS 查询树中所有原 action scores，包括失败的 child query 和同一父节点的重试；排除先前被拒绝的完整 data roots，也排除全部 outer proposals。完整失败 roots 仍全部计入 W_root。

两个无限后端的期望都是 g_*。两个 R=64 截断都只承诺各自偏差界，不宣称存在共同 scalar 截断目标、共同缩放或同 optimum。它们也不同于限制独立完整根次数 N 的 geometric cap。当前原执行在 root 接受前没有做任何 outer 工作，因此已记录 root phase 正好支持上述独立 R=64 设计；这不是从原 outer 成功样本中筛选一批数据。

## 2. 必须使用完整原任务集合

分析预登记应先列出原始四个 task key 与每个两个 estimate identity，总分母固定为 8；不增补样本，不换 seed，不因结果或覆盖不足重抽。先按原 sealed 科学源及运营账本验证每个任务的全部原始文件、hash、exact set 和声明 scope，再执行新的只读变换。

逐 estimate 使用下列互斥分类：

| 原 trace 的事实 | 新 root-phase 输出 | 原 outer 输出 |
|---|---|---|
| 根完整接受，outer 正常结束或 auxiliary kill | accepted-root 全树负 score 和 | 保持原值 |
| 根完整接受，outer 后来耗尽共享 64 cap | accepted-root 全树负 score 和 | 保持原整零 |
| 根尚未接受，trace 明确以 primitive cap 结束 | 明确的整零向量 | 保持原整零 |
| 普通 callback/数值错误、墙钟超时、UNKNOWN、缺件或未完成资格 | 不可准入；保留失败/未知状态 | 不重分类、不推断为零 |

如果任何预登记任务无法完整准入，整个分析人口的完整性仍未通过。可保存已有可读前缀作审计，但不能删除缺项再宣称无偏、将缺项置零、或只报告成功子集的均值。原 root 成功后的外部异常也不能默认为一个整体合格样本；需要完整声明并独立证明的恢复/准入规则，不能在看过结果后放宽。

## 3. 从原文件抽取整棵树

现有 `native_catalog_callbacks_v1.py` 的每个内容 `POLICY.pt` 保存 `analytic_score`；inner 的 `outer_score` 和返回 token 为 None，这是原注册计算图范围。新分析使用已保存的解析末层 score，不能回写或声称旧程序已对 inner 执行 autograd。

必须读取完整连续 `EVENTS`，核查序号、primitive call id、结束 status 与原资格文件一致。对唯一 `public_root_accepted.call_id`，从 `primitive_started.parent_call_id` 建立完整祖先图，选取该 root 的全部 `oracle_proposal` 后代。不能只取最后成功 spine，不能用“最后 H 个 proposal”近似，也不能把之前 rejected root 的 score 混入。

新变换应对每个选中节点再次绑定原 query `RESULT.json`、`POLICY.pt` hash、action、hidden、legal mask 与 actor 参数身份；解析 score 是 `((e_a−p)⊗hidden,e_a−p)`。形状、CPU FP64、有限性、合法支持及原 declared tolerance 都必须按预登记验证。其他节点只读保留；原完整媒体、target 条件质量和 native transition 资格不由本后处理重新生成。

accepted-root 子树必须是闭合的：所有开始过的 descendant proposal/leaf 都有原结束 receipt；完整 return/retry/leaf coin 与 root accepted 事件相容；没有记录外的节点或跨 root parent；root accepted 之前的 primitive 计数是 W_root。没有 accepted root 时，只能在原 trace 的真正 primitive cap 路径输出零，不能把无法解析当成 cap。

## 4. 成本、依赖与可报告结论

每个结果同时保留：原完整任务 actual ledger、原完整 estimate 的 r/C/O/L/coin/media/cpu/wall 记录、截至根阶段结束的观察 prefix 计数，以及之后实际发生的 outer 费用。后两者可以分解但不能从原账本扣除。root-prefix 工作是“若采用另一个后端可省掉的已观察后缀”的分析依据，不等于已在新后端完成一次实际独立运行，也不是未来 wall-time 预测。catalog 构造、输入、封装、验证和运输固定费用需要另列，不能因不属于 primitive 而遗漏。

两种梯度来自同一原 estimate，是一对相关观测。最多可描述八对值、范数、差值、符号/方向和相应完整成本；不能把它们算成 16 个独立样本，不能以八对记录认证训练效果或稳定方差降低。任何经验均值、样本方差或成本×方差都应标为这个固定小人口的描述量，保留所有 cap 与覆盖状态。按源/祖先分别报告，不能跨不同冻结模型混为同一随机变量的样本。

理论上 `E||G_tree,64||²≤B²S_H`，当前 H2 的 `S_H=7/2`；原 fresh outer 的理论分析及 R64 PGF 尾界独立保留。不同有效上界的大小不构成经验方差支配。两种 primitive cap 的具体偏差不同，比较时必须列出，不得把近似梯度比较写成精确同目标优化比较。

## 5. 新产物与不变量

新分析应另有 source/protocol/schema/manifest，逐个绑定原 task/estimate/模型/协议/全部文件的精确身份，产物保存 accepted root id、完整选中节点 id、原 score packet pins、两份梯度、两种 cap 状态及费用分解。全部原文件只读；新结果是派生分析，不升级原 qualification、不填补旧 UNKNOWN，也不改变任何被拒绝或失败的原实验。

发布前应明确预登记时间相对于实际原资格结果的关系；如果曾看过任何新人口的值，应按真实情况标记 exploratory，不倒称 prospective。只有 root 对该独立范围封印并授权后，才可运行只读文件分析；本稿本身不发起它。
