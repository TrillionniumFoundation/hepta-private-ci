# 同 source / unused manifest 的 native 拟合去重

## 已定位的范围

原 `CellOwner.step` 按 `(partition, request_id)` 重放完整旧回执，pending 不重复调用；`ToolCell` 的 operation ID 也包含 request ID。`population_closure.WorkflowPort` 已持久化原工具回复并支持 lost-ACK readback，但没有把 source/unused observations 变成稳定的拟合请求键。原 C 夹具捕获 manifest 后直接调用 estimator；新输出目录限制是一次性实验约束，不是长期 owner 的批次去重机制。所有 C 冻结源、原始数据、结果保持不变。

## 新增的最小边界

新增两模块只承载一个固定的 wide-LS 参数辨识 profile。LEARN 使用现有 registry 已支持的 `ToolCell`；不增加 registry kind，不伪造参数 Bundle。学习器身份包含两个实际 Python 源文件 SHA、native transport SHA、library SHA、明确 ABI/整数规则。拟合键包含 source 参数工件与组件身份、logical epoch、population identity、完整 exact unused manifest（含 dataset 绑定）和学习器身份。

一个有界 SQLite 表保存不可变大请求与原 native 回复，最多 64 个 job；ToolCell 的 16KB 参数上限不放宽，其参数只含 fit_key。大请求来自现有 owner 的原始 session/payload/committed receipts，在创建 job 的同一事务里捕获全部未消费观察。超出 512 行或出现没有外部 H/Z 监督的 serving 观察即拒绝；绝不用 source 自身输出充当 Z。这个 profile 尚不覆盖延迟补标签或任意稀疏监督。

原 owner 的 intent、预算、pending、settle、reconcile 全部复用。稳定管理 LEARN partition 上的 request ID 是 `fit:` 加语义键。重复触发映射回原完整 receipt，不新增 fit/native 调用或预算扣除；仍会发生有限的 host 校验，不能称零总成本。新增已提交观察使 manifest 与键改变，可以产生新一次拟合。

触发 PRED partition 必须属于当前 source/epoch，但不进入不可变语义请求；同一 cell 的另一合法当前 session partition 仍得到同一个拟合 job。这个版本只支持每个 owner 的一个固定管理 LEARN partition，不能通过换 LEARN partition 创建重复拟合。

在真正调用 native 前，operation ID 先持久化；同 operation 没有原回复时只保留 unknown/pending，不能自动重算。完整原回复持久化后丢 ACK，可由原 `reconcile` 读取回复与原 invocation elapsed；不重新拟合、不补造未知耗时。job 创建以后是有来源的历史 snapshot；并发新增观察不会改变已创建 job 的内容，后续采纳仍须原 owner 同事务核对当前 exact set，不能用缓存证明当前可采纳。

若硬崩溃发生在原 invocation elapsed 持久化前，即使已知 native 回复，原 owner 仍可能保持 pending。native_ns 只计内核调用，不能冒充完整 invocation elapsed 以强行结算。本夹具的 lost-ACK 是可捕获的连接异常，原 owner 实际记录完整 elapsed；不覆盖该硬崩溃窗口。

拟合输出仅是 `NoUpdate`、`Candidate` 或 `Rejected`，qualification 始终为空。NoUpdate 与后续独立 EVAL 判为 HOLD 的候选都可复用原拟合结果；缓存不保存或授予评价资格。evaluation profile 用于后续原 owner 资格判断，不能把一次旧资格跨 profile 继承。

## 冻结后才执行的功能协议

`protocol.json` 固定三案，所有案都保留成本。no-update 用 64 个 T=0 外部观察，原 native 回复保存后故意丢 ACK，再实际 reconcile；hold 用预定跨 teacher 评价产生真实 owner 拒绝；unknown 在 native port 调用前注入连接错误，检验原 pending/reconcile 不重算。后者不是“native 已执行但回复丢失”的实验声明；该不可观察窗口由 operation latch 的拒绝语义覆盖。

前两案各增加一个新的、实际 owner committed 的有外部 H/Z 的观察，必须产生不同 job 键和各一次新 native 拟合；不据新候选声称预测质量改善。已有三次同批次触发及后续真正冷进程重放都必须返回原完整 receipt，或保持明确 pending；新观察后的候选若未新评价，不予采纳。

host 教师继续使用已发布且不修改的 Fraction BE→Q24 源；新训练/评价/额外观察的来源、参数与规则在生成前固定。HOLD 的 source 正好等于评价 teacher，属于有意设置的拒绝路径，不是泛化实验。预期 warm 226 次 BE、4 次 LS、258 次输入行验证、194 次 wide fold、210 次目标计算；cold 新增模型/目标为零。D=0 的 64 行在原 native 完整验证后提前返回，不进入 wide fold。真实各阶段耗时、原 native 耗时、完整 reply/receipt、reserved 与 actual cost 分别保留；失败不覆盖、不能改预设重选成功。

本功能夹具为两个外部调用阶段：root 发布并固定完整源码后才运行 warm；root 另外固定 WARM_INDEX SHA 后才启动真正新进程 cold。warm 内的 HOLD 使用未用于拟合的独立数据、独立评价函数及严格 source/candidate/EVAL SHA 的资格映射，在同一进程里调用原 owner.adopt 并实际拒绝；它不是另一次跨进程、外部 EVAL seal 的研究验收。既有 C 的四阶段验收证据保持原样。四份完成的拟合回执各有两次 warm 同批重放及一次 cold 完整重放；unknown 的两次 warm 重试及 warm/cold readback 都不得执行 native。

本切片证明固定 LEARN 候选产生程序的可恢复调度与去重，不证明学习器自我改进、七类细胞均可学习、Rust Agentd 接线或 RSI。PRED 执行实际 native 时序前向，LEARN 执行固定 native LS；另外五职责在此夹具中仍是 `NumericAlgorithm("dot")` 占位，不据其角色标签声称已实现相应能力。
