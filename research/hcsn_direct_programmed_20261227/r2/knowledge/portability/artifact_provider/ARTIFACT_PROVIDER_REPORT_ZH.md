# 已发布参数 artifact 的跨机器 provider 部署

## 本阶段结论

本阶段闭合的是一个具体的运行时缺口：原来的独立 portable loader 可以接收异机参数表，但冻结的 v2 provider 在恢复状态时仍要求“本机重新编译的全部参数字节相同”，因此不能实际部署这些参数。新增的独立 `artifact_provider.py` 把已限定误差的导入路径接入真实 SQLite journal、九维 Q24 shared-encoder 输出、精确预算账本以及目标编辑生命周期。

没有修改已资格通过的 v2 provider，也没有替换全局函数。新 profile 复用冻结依赖和接口；现有 v1/v2 运行目录保持原样。新 profile 的内部状态 schema 与旧 v2 不同；本阶段没有实现旧 v2 数据库的原地迁移。

机器 A 使用 Python 3.12.16、NumPy 2.3.5 写出真实参数 artifact 和三次事件后的真实 SQLite checkpoint。Pocket4 对传输包及 11 个冻结依赖逐项验证 SHA 后，在独立运行目录中初始化新部署、加载并续接该 checkpoint，随后完成目标价格编辑、adopt、实际事件和 rollback。资格任务 `1a2ba4f6df3-49c7-269f` 退出码为 0，服务返回日志完整且已持久化。Pocket4 的旧 strict skill 和 budget loader 均拒绝这份机器 A 参数，新的组合 provider 则成功消费其原始表。

## 三种身份分别绑定什么

| 身份 | 绑定范围 | 回滚时的语义 |
| --- | --- | --- |
| `parameter_identity` | bank 系数与布局、动力学和事件/预测表、budget alpha/拓扑/精确成本 | 恢复历史参数字节后与历史值相同 |
| `artifact_identity` | 完整发布文档，包含组件身份、generation 和 v2 接口声明 | 新一轮发布会得到新的 artifact 身份 |
| provider `model_identity` | 部署源码契约与已固定的 artifact | 绑定当前实现和当前发布，不能静默切换实现 |

首次初始化要求调用者显式给出 `expected_artifact_identity`。读取文件自身声明的 hash 不能代替从发布清单或部署配置取得的独立 pin。adopt 也要求候选发布 pin；rollback 要求历史发布 pin。hash 和本地 scope 都不是调用者认证。本阶段保留本地 advisory 权限边界。

实际部署使用的机器 A artifact 身份为：

`5a2036f88cfc7dfa4452e10dc240f7b263ddeca00b1d8a56c507f5ae02221d1d`

其参数内容身份为：

`876d618ac524fad0ef2fabd993e4b7c4ea75f2409709becf5556378f8834a1a3`

## 导入不是重新生成参数

读取器先验证完整 artifact pin，再恢复其 typed bank、skill 和 budget 表。已有 portable loader 使用独立的 Fraction 递推检查每个 alpha 系数；本阶段仍对声明输入、物理张量、事件权重、拓扑和精确成本进行严格检查。新增 provider 另外把导入后的所有输入/物理张量与当前 typed 价格对应的已知定律逐张量比较，拒绝“bank 价格已改、模型表未改”的自洽 hash 文档。

仅 alpha 系数允许既定绝对误差上界 `2^-40`；它不是身份舍入。参数推理使用导入的原始数组，保留它们原有身份。对于归一化非负 belief，系数误差给出精确数学点积误差不超过该上界；精确 argmax 选择的策略 regret 不超过其两倍。运行时浮点点积、后验更新和 Q24 量化另有误差，不能把这项系数验证报告扩展为整个系统的精度保证。

## 目标更新和物理状态

价格提案仅接受四个明确书写的 `execution_cost` 系数；没有样本拟合或优化器步骤。提案生成候选 artifact，尚未改变活跃参数、后验、时间或历史开销。adopt 验证父代、候选身份、发布 pin、受保护 bank 列和物理张量，随后原子发布。

rollback 恢复历史系数和历史 alpha 原始字节，仅重新发布 generation 元数据。它没有在接收机器上重算历史 alpha。publication 和 bank generation 继续增加；session 的代际标识也更新。已发生的事件、后验、时间、log evidence、精确支出和预算不会倒退。资格运行结束时 publication 为 3，真实物理事件为 6，journal 已提交记录为 10。

预算沿用 v2 的精确定义：成本是每次已实现 binary64 值所代表的 dyadic Fraction，已支付成本不因后续改价而重估。未来策略的可行性依据声明动作 profile 的各条件分支最大无折扣成本，horizon 不超过 3。实际 resource 与 profile 不同时仍可记录和扣账，并增加 profile mismatch 计数；这不是任意未知实际成本下的预算保证。

## 实际资格范围

完整记录见作者、同机接收和 Pocket4 接收的原始 JSON 报告，以及 Pocket4 执行回执。Pocket4 同时通过以下检查：

- 从机器 A 参数初始化新部署，三次冷进程前缀响应与作者报告逐项相同；加载机器 A 的实际 SQLite checkpoint 后，两次冷进程续接响应与作者参考续接相同。
- 精确预算账本与作者一致；参数身份与原 artifact 一致，物理后验满足声明比较界。
- 明确价格提案 `[0, 0.125, 0.03125, 0.0625]` 的 adopt 和随后 rollback 均保持实时物理状态与历史支出。原系数和历史 skill/budget 表恢复为原始字节。
- 错误 adopt pin、过期 encoder 身份和错误 rollback pin 均被拒绝；持久化 head 与 state 保持不变。
- 对已改价但未同步修改物理/成本输入表的 artifact，即使重新计算整份文档 hash，也拒绝初始化且不创建 session。
- 在 adopt 之后和 rollback 之后，可只读取回同一历史请求的原响应。未知请求返回未找到，指纹不符被拒绝；数据库 hash 和逻辑 head 均未变化。缺失数据库不会被恢复命令创建。
- rollback 后重试旧 adopt 请求返回当时的原响应，不产生新记录，也不改变当前 publication。

回执中旧 strict loader 的两次拒绝是保留的对照结果，并非新 profile 资格失败。本阶段作者、同机接收和实际 Pocket4 接收运行均通过。最终交付还保留实际机器 A 输入包和 Pocket4 最终 SQLite 数据库的压缩证据，便于复现。

## 可复现入口和剩余边界

`ARTIFACT_PROVIDER_README.md` 给出 Python API 和 CLI。资格脚本有 `--mode author` 和 `--mode consume` 两个模式；接收模式必须提供发布 pin。复现需要发布树中的冻结依赖；`TRANSFER_MANIFEST.json` 固定本次运行使用的精确依赖文件 SHA。新 profile 不接受不同源码契约对既有存储的静默继续，部署升级需要明确迁移设计。

本阶段演示的是有限已知定律算子、typed 价格编辑与真实持久化执行。没有证明自然语言理解、开放域知识、任意新动力学发现或 0.1B/0.5B/1B foundation 能力。尚未证明任意硬件都产生相同的物理张量；物理/input 数值不一致时仍拒绝。这个独立 provider 本身也不授予外部动作执行权限、服务器调用者认证或生产 admission；原生 CellOwner 的新增 artifact 路径接入由独立资格阶段验证。
