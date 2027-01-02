# R5 静态接线清单：有限 dominance → 新 owner 目标 → 输出后恢复

状态：可审查实现草稿；尚未装配 source freeze、运行模型、求根或执行新 owner。R4 `10b06c7…` 及其实际证据保持原样。新源位于独立 `implementation_r5/`；原 102 个依赖继续按原 `BASIS_PINS.json` 的精确内容恢复，另外绑定根代理 `dominance_selector_20270101/{dominance,evaluation}.py` 的审阅字节。后两文件须在 R5 冻结前与独立数值资格的最终版本再次核对。

## 接线替换表

| 原 R4 接口 | R5 改动 | 保留的不变量 |
|---|---|---|
| `EmpiricalVersion` / `hepta.live-content-decimal-objective.v1` | `DominanceVersion` / `hepta.live-content-dominance-objective.v1` | 原 task/profile/价格、训练 bank、模型、source、四成员 bindings 与 request context；不接受自洽但改变 rho/beta/价格的版本 |
| 全目录 `CriticResponse/PlanPrediction` | 新 `DominanceResponse` 绑定 query、target、witness 和完整 evaluation 摘要 | response 元数据仍 `DENY_ALL`；没有把未计算计划填零、编造 F64 或补成旧数组 |
| `hepta.content-empirical-value.v1` | `hepta.content-dominance-value.v1` | 选中计划必须等于当前合法目录；保留所有 feasible keys、严格 dominance margin、只计算选中计划 |
| `DecimalPredictor` 80+1 根 | `DominancePredictor` 调根代理原 `evaluate`，8+1 根 | 首次完整 bank 字节与行合同验证、query capture 自排除、同 capture 四帧配对、原八槽时钟和量化、无失败回退扫描 |
| 内层独立数值结果 | 原 `hepta.dominance-evaluation.v1` 原语义嵌入 | `owner_commit_eligible=false`、`original_owner_run_mutated=false`、`authority=DENY_ALL` 保持；执行权限来自新实际 pending tickets、freshness 和 joint commit，不能由旗帜升级 |
| 仅 `CellLaw.report()` | 新 `law_witness.py` 保存有序 capture 的原 1 image+4 video F64 words | 不是只存协方差，也不独立重混四帧。初次验证完整银行后提取；恢复沿已提交 state/receipt 的来源链，不声称 witness 子集认证整个银行 |
| `hepta.content-decision-state.v1` | `hepta.content-dominance-decision-state.v1` | 原 plan/stop 单次 action set、0 神经报价、真实两票 admission；更换 objective 使旧 R4 DB 不能作为新运行恢复 |
| controller 通用 schema | 继续 `hepta.joint-controller-state.v1`，profile 改为 `hepta.content-dominance-execution.v1` | 原 `JointForward.validate_control` 只接受通用 schema，不能随意改它；绑定新 objective/source 和响应 receipt |
| crash 前只有内存 paid history | 完整 `paid_work_receipt_json` 与其 digest 在 plan 的 controller 事务中提交，再持久化 `PAID_WORK_RECEIPT.json` | 两次读取的尝试、完成、逐次时长和 query/response 身份从故障点前保存；浮点记录以 canonical JSON 字符串进入旧 state codec |
| slot 0 后、无输出 crash | 新 slot 1 输出提交后、局部 frontiers 更新前 crash | DB controller slot=2、旧内存 slot=1；image/video action_index=2。没有重执行前缀、重读 past 或重预测 |
| normal/recovery 全 value 与全 member digest 相等 | 恢复自身原完整响应严格保持；独立 normal 对照比较明确语义投影及 image/video state | 内层 `host_seconds` 属实际审计。仅排除此字段，并将派生 response evaluation digest 重绑定到投影；其余全部字段保留比较，不任意忽略失败差异 |

## 已有输出后的恢复路径

两正常请求保持原 bear、blackswan。第三条轨迹先真实 setup/plan/slot0，再执行 slot1。原 `complete_batch` 将 controller、image/video 状态及两条 outbox 同一事务提交后，新钩子在 `JointForward` 更新本地对象前介入。它只读已提交 outbox，持久化 15,424 B 前缀和 SHA，确认 ledger 与神经调用不变，再保存边界并 exit 77。

此时目标数据 frame 3 的图像和 frame 4 的首视频已由生成 **slot 1** 产生；不是把数据 frame 编号当生成槽。前缀费用对应 slot0+1：4 次神经根、1,271,296 MAC、284 events、15,424 B。新进程只得到原模型资产、policy manifest 和原 owner DB；不提供 raw past、image 或 train bank。真实 restore 将四成员 epoch 各加一而保持 revision/state/payload 等语义状态。之后只读重放同一 15,424 B 前缀，核对先前两个输出身份、未增加生产/费用，再执行 slot2..7 的 6 次神经根、1,234,944 MAC、192 events 和 36,864 B 新输出。

前缀在 crash 前没有 ack；恢复后的重放仍不声称外部已收到。完整输出后继续原两次重放、local ack true/false，external acknowledgement 保持 false。此场景覆盖已持久化媒体的恢复，不证明网络端 exactly-once 投递。

## 费用与失败边界

每次新预测 9 根、2,547 residual evaluations，setup 1,302,547 ticks。三个实际路径的成功上限是 27 根/7,641 residual evaluations；神经总上限继续 30 次根、7,518,720 MAC、1,428 events、156,864 B。新的有理验证、序列化、witness 和 outbox IO 在固定成本规则及真实 walltime 内记录，不称为免费；验证函数计调用、成功/拒绝及累计 host_seconds，记录其不求逆根。该时间会与预测器/整段 host 时间嵌套，不能相加当互斥成本。

根代理 backend 若在返回前异常，不会暴露内部部分 root 列表；新 predictor 将该段 completed roots/residual 标为未知，保存异常和开始标志，不填零、不重试或转全扫描。若已成功返回但后续边界失败，保留实际 9 根原件与已知工作。owner 继续原 fail-closed 行为；未确认提交或失败 batch 不可借恢复绕过。

本轮仍是同一冻结有限目录；已有理论表明给定该目录和支持界，最优动作是 image 加最大可行 video 前缀。新方法节省的是标量求值工作及其声明费用，不能据此宣称内容引起动作切换、跨 cell 泛化、输出质量提升、条件校准、动态生成反馈或产品自动采用。
