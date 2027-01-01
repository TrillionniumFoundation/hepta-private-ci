# Hepta 风险规划：Colab 原请求失败与证据审计

日期：2026-12-21。本文省略云 endpoint、kernel/session 标识、账户及宿主目录；完整原件保存在同轮私有证据包。

## 已完成什么、仍缺什么

本轮已冻结一个只展开状态与累计费用支持的预检查，并按用户要求优先使用 HeptaCompute 的正式 Colab CPU 私有输入流程。唯一科学执行请求在**输入包上传阶段**遇到网络异常，未进入科学 wrapper。没有得到305个世界的增广图规模、风险最优策略或新的模型质量结果。正式 router 仍为 RECONCILIATION_REQUIRED/UNKNOWN；这个状态没有被手改或解释成成功。

这是后续 CVaR oracle 的运行前步骤。它只读取已经曝光的177+64+64世界，不计算Actor、策略价值、baseline CVaR或优化器，不把这些开发数据再称独立确认。之前完成的241世界与新64世界六臂结果保持原样，没有重算。

## 冻结材料及成本

| 项目 | 实际记录 |
|---|---|
| 世界/原状态 | 305 / 134211 |
| 允许逻辑文件 | 1220；每世界仅 ALLOWED_WORLD、C_RAW_OWN_GRAPH、E6动作、R3动作 |
| 允许包 | 2727560B；SHA256 c14c5c1da9b6f23afd55f48bfafeea1fe7143698cd52f96078d14da3e5ab1e74 |
| 私有合同总输入 | 4文件、3084294B；各文件owner0600；未超过16文件/8MiB总量/每文件4MiB |
| 冻结科学协议 | SHA256 00932a585a7b3f13d1088ee3d5e7ddd5f5ec92a1d48b991d26ac89c8ae9b8ab4 |
| 正式child合同 | CPU软/硬45/46秒、wall60秒、AS1GiB、单文件4MiB、nofile64、nice15、单核affinity |
| 科学输出上限 | 合计3.5MiB，预留1.25MiB给结果与失败记录 |
| 两次纯身份准备 | 本地CPU1.2344595秒，远端CPU0.153028665秒；第二次输入包与manifest逐字相同 |
| 增强只读核验 | CPU0.010444944秒；0 provider调用、0Actor、0DP |

第一次plan因未明确给出CLI的timeout60而拒绝，未派发。按原合同补齐该参数后，正式plan成功，原源及输入身份与主审所核版本一致；随后只执行该固定请求一次。未知状态出现后没有第二次execute，没有换账户，也没有在其他主机补跑同一科学步骤。

上述CPU数是已记录的对应步骤成本，不是完整研究总价。账户创建、绑定、网络等待、工具调用和模型推理未转换为经济价格；不把未登记成本视为零，不宣称通过生产NDU。

## 首错在上传，FileNotFoundError 是后续观察

36条原phase记录共50148B，SHA256为 `ac452c8c0d93b148a488fffc178ab1a0f8b376cda388ba0a05ce5f21d2a02055`。官方只读decode_prefix检查全部规范序列、引用及绑定通过；进一步用冻结源码和合同重建原adapter payload，也与原身份相同。所有观察到的ENTER都有RETURN或RAISE。

关键顺序是：prepare_execute正常返回，claim_verify正常返回，local_archive_verify正常返回；随后第一次archive_put抛出 `requests.exceptions.ConnectionError`，archive_upload同样抛出；再读取runner status才出现FileNotFoundError。原Iopub仅有私有stage claim成功及scientific_child_started=false。

固定adapter源 `hepta_colab.py` 的SHA256为 `0f6cd786bbe622fd3f45a9088cb5817cbaf098a6c19e296ebeebf31f65fb1417`。其Engine.run只有在_stage_private正常返回后才调用science_wrapper_execute；Recorder.call记录RAISE后重新抛原异常。因此结论依赖**明确的上传异常和已绑定控制流**，不只是因某条日志缺失而推断没有执行。原科学入口未通过这条调用路径到达。

异常类型本身不能确定具体网络原因、TLS问题、服务端是否提交过部分字节，或该PUT的哪一阶段中断。本轮没有关闭TLS验证、拼接任意下载地址或自动重传。完整包readback未建立，科学child/resource/terminal receipt也未建立。

## 一次正式stage观察与清理门

使用正式账户管理入口对同一个原provision key与job只读stage-inspect一次。它绑定原profile、原注册runner及完整control closure；不导入/执行原runner，不构造可变Ledger，不更新账户bootstrap或job状态。

本次stage claim、stage archive、runner request、runner status四个对象均为ABSENT_THIS_READ。这是四次非原子当前读取，不能抹去历史claim校验成功的记录，也不能证明远端任何字节从未出现。接口明确返回terminal_job_transition=false、historical_nonexecution_inferred=false、resume_authorized=false、release_authorized=false。

现有正常release在原账户SQLite锁下检查endpoint上的ACTIVE jobs，而ACTIVE包含unknown，所以会在unassign之前拒绝当前任务。close-unstarted还要求submit_attempts=0且无dispatch事件，本任务已submit1，亦不满足。allocation-absence退休合同只适用于尚无adapter job、没有owned runtime/kernel的allocation_unknown阶段；另三个stale-bound合同只覆盖明确旧请求，均不匹配本任务。

因此没有发出release、cancel或close，没有修改registry、已安装源码、合同或ledger。来源级“科学wrapper未到达”与正式状态迁移的授权合同仍需分开。完整控制审查见私包中的CONTROL_RETIREMENT_SCOPE_ZH.md和REVIEW_INDEX_ZH.md。

## 修复建议，尚未实施

首先，应保留首个archive_put错误为主要原因，给用户清楚区分输入上传失败与科学执行失败。后续读取不存在的status只是一条次级观察，不能覆盖首错。

其次，若完善上传诊断，应新增严格脱敏、预先列明的chunk序号、声明字节数、payload身份及允许的错误类别；不能直接输出任意异常字符串、URL、headers或凭据。当前typed错误不足以唯一定位传输原因，不能把猜测当根因。

最后，如需正式关闭“已claim但未进入科学wrapper”的任务，需要单独审阅的恢复状态机及证据合同：绑定原请求、原源码/输入和正向阶段证据，在原锁与执行栅栏内保留不可重放事实，再核endpoint所有权与其他任务。现有observational日志和当前对象缺失没有自动获得这种迁移权限。本次没有把旧固定scope改成通配入口，也没有用本地SQL补终态。

## 风险研究继续推进的范围

待验证的方法是：在allowed learned图上将状态增广为(state,exact cumulative fee)，终端按真实二元兑现±1拆分，固定alpha=.95、风险上限b为E6/R3的较小CVaR95；枚举完整损失支持中的eta，对每个eta最大化mean并约束期望hinge。精确支撑oracle以r−lambda·h做DP，必要时由两个确定性策略在根部混合；只有原始可行值等于exact dual上界才判最优。lambda是对偶斜率，不是随意设定的生产NDU偏好。

下一步先冻结合成小DAG协议，用枚举全部确定性策略及两策略根混合作独立对照，覆盖fee状态、eta、端点/对偶界和资源未完成状态。该验证将单独记录，不能代替仍blocked的305真实世界preflight。完整目标接口审计见NDU_OBJECTIVE_SOURCE_AUDIT_ZH.md：HIA性能目标和typed NDU是不同调用链，当前研究CVaR门不是已注册的生产NDU全局目标。
