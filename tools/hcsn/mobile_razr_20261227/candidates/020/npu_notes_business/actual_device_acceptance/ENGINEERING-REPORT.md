# Hepta 020：手机本地 NPU 业务与停止验收

## 已取得的结果

版本 `568766020 / 0.568766020.0-hcsn-local-bg` 的一次普通 App 备忘录任务通过了完整业务核验：创建、填写、保存、重新打开和内容回读完成，模型资源与后台显示资源均完成清理。NPU 配置通过 App 自身设置事务选择；业务路径实际采用 Qualcomm QNN 2.37 HTP 的数值输出，GPU forward 为 0，也未通过 CPU 或外部模型回退完成任务。[1]

这是 **4,092 参数的既有本地 HCSN 控制模型**，输入 32 维、连续状态 64 维、输出 28 个头。它有明确的 Notes 流程和特征表示边界。本次审计没有新训练或修改权重；这些结果不构成通用 foundation model、开放语言理解或所有 App 自动操作能力的验收。

## 完整业务与独立数值复算

完整任务保留了 73 份原始记录，其中 44 份为数值链记录。一个独立 readiness probe 不提交状态；随后 12 次业务 NPU forward 支撑 6 次决策和 5 个受控输入。原 typed-effect 门验证后发生 4 次连续状态提交，最终目标证明再发生 1 次提交。宏提案和 probe 均未提交状态。HIA 输入、输出守卫及原业务输入权限边界保持。[1]

离线复算使用与手机一致的、未修改的权重和既有 CPU 参考实现，对 13 次原始 forward 分别重算。CPU 结果仅用于验收，没有参与手机业务动作。[2]

| 检查 | 本次观测 |
| --- | ---: |
| 以每次实际 NPU parent 为输入，最大状态绝对误差 | 0.00040519237518310547 |
| 同一 parent 比较，最大输出头绝对误差 | 0.0102081298828125 |
| CPU 独立递推轨迹，最大 parent 状态差 | 0.0006791353225708008 |
| CPU 独立递推轨迹，最大输出头差 | 0.014464378356933594 |
| 6 次已声明动作选择与 CPU 是否一致 | 全部一致 |
| 最小 CPU 动作 margin | 2.1550629138946533 |
| 最小 NPU 动作 margin | 2.15234375 |

既有条件误差预算是状态 0.005、输出头 0.02。本次原始轨迹在预算内，所有已声明动作选择一致；这是对这条真实轨迹的检查，没有证明普适 FP16 误差上界。

## HTP 原始执行证据

普通 App 的原生回执确认 backend ID 6、174 个节点、212 个 tensor。13 次 graph execution 均返回 rc 0，均保留完整 profile 和正值 type 3004 加速器事件。QNN build 为 `v2.37.0.250724175447_124859`。[1]

| 时间范围 | 本次观测 |
| --- | ---: |
| 原生 open | 479 ms |
| host finalize | 55.395729 ms |
| 12 次业务 native bracket | 3–5 ms，中位数 4 ms |
| 12 次业务 host execute | 2.553125–4.833438 ms，中位数 2.639687 ms |
| 12 次业务 HTP type 3004 | 1,919–3,060 μs，中位数 1,966 μs |

各层时间没有相加。样本来自一条任务，没有完成长期稳定性、冷启动分布、能耗或热降频测量。驱动能力原件显示 abort=true、execute=true、finalize=false，原始 rc 为 [0,1000,0]。当前正式路径采用显式 retire-and-drain；这些能力值不等同于本次实际执行过硬中断。

## 第二条任务的普通 UI Stop

第二条 Notes 任务通过当前受控界面的“停止”按钮终止。它的目标未完成，不能并入成功任务数。停止前已经接受 5 个业务输入，因此可能存在已保存或修改的备忘录内容；该停止验收不声明回滚应用数据。[3]

取消原件的 `active_call_observed` 和 `active_qnn_call_observed` 均为 false；两项 in-flight evidence 也均为 false。最后一次 NPU 返回比取消自身开始早 **13.284 秒**。结论仅是 **idle retire-and-drain 已通过**，并非正在执行 QNN 时的并发取消，也不是硬件中断。

这条任务有 10 次业务 forward、5 次决策和 3 次已完成 typed-effect 状态提交。最后选中的 forward 9 已在停止前返回，其待提交状态随后没有写入连续状态；ledger 进入 retired，未出现 terminal-goal commit。没有观测到一个执行中的 NPU 晚返回结果，因此不将它写成“已实测丢弃 in-flight 输出”。

未改动的实际 020 JAR decoder 在 HOST 接受了 14 份原始 native 回执，并拒绝 6 个身份、期限或取消语义变异负例。[4] 原生取消、同 owner close、外层 cleanup 的 SHA 链一致；broker 真正 exit 0 且输出 EOF，两次独立 census 都确认该任务的后台显示、叶任务和根任务已不存在。取消自身开始/结束落在同一个 1 ms 时钟刻度，不能由此宣称零延迟或硬返回上限。回执通用 `started_ms` 保存的是上一数值操作开始时间，取消耗时必须用 `cancel_started_ms/cancel_finished_ms`。

## 保留的局限与下一验收门

正式 NPU 业务目前只对 NotallyX Notes 取得上述证据。JD、Flight 等 App 不能继承这一 NPU 合格结论。需要继续验证重复业务任务、更多状态轨迹、错误与设备压力，以及有真实 active QNN call 观测屏障的并发取消；不得通过固定延时、伪造 busy 标志或翻转结果字段代替驱动证据。若同步驱动调用无法中止，资源必须保持占用直到真实返回与 drain/close，不能提前宣布 cleanup known。

界面残留 GPU 显示字符串另有隔离候选，仅修正实际选定 profile 的文字，尚未作为本报告中的手机 UI 修复验收。旧成功回执和这条取消任务的原始失败状态保持不变。

首次离线取消审计曾将 physical power census 错连到 `power.txt`。更正后的审计使用真实 `power-inventory.txt`，并独立校验 `power.txt`。首个失败报告保留；没有修改手机证据或放宽取消检查。

## 原始报告摘要定位

本公开包只提供经过字段筛选的工程结论和 SHA 定位，不包含指令、备忘录正文、设备/任务/worker 标识、私有 UI 数据、原始手机 JSON 或私有绝对路径。完整原件保留在内部工程证据中。

| 编号 | 原始报告 | SHA256 |
| --- | --- | --- |
| [1] | INDEPENDENT-AUDIT.json | `63752c6437751d2461ced33064905a52800028b5a585de0928f044e1367e639b` |
| [2] | REAL-NPU-BUSINESS-CPU-REPLAY.json | `d98513ff0a2fe573e52fa83e8a6474e5d4f23bac91eebedc3552ce7314b75926` |
| [3] | INDEPENDENT-CANCEL-AUDIT-R2.json | `d40abfc5e4e4778ad9c0fb2f99d68d31a95fd5bd0d16b7ecae83a64f9f6d825d` |
| [4] | ORIGINAL-DECODER-RESULT.json | `11a3a29401b84f07c108f0b74307490de83d0e4f8d140d711961709c3da99071` |
