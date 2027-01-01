# R14 当前源码族的独立恢复候选

## 结论与状态

这是待审源码候选，未安装、未导入、未执行。原 R14 逻辑请求仍为 `RECONCILIATION_REQUIRED`；科学完成、字段数、ODE 次数和运行结果仍为未知，不能填 0。原一次分配、一次绑定、一次运行提交及所有管理层 UNKNOWN 保留。没有提出再次执行 R14 科学任务。

既有正式关闭计划在任何提供方调用前返回 `ORIGINAL_SOURCE_CHANGED`。该拒绝有效且永久保留。本候选没有修改该 v1 入口、原任务源码、既有科学路由注册、原观察白名单或正在运行的配置。

## 已查明的版本接线

冻结审计提交为 `71269a13d2c28ead5f25c9873eaa12df0f05faad`。该审计保存四份完整源码和两份精确差量，所有原件逐字回读。

| 对象 | 既有关闭 v1 的精确绑定 | 原任务实际绑定 |
| --- | --- | --- |
| adapter | `88cd82b7cf72fe78644b87246a14e0b123224358f9d6f53a560eb3fef0d9a00c` | `491247ea4b3c57d1df63227badc12176eb8567ad290e10d3a829e2b06fe44756` |
| runner | `80b94654b31fb659a1468f4ffa634ce31f99f13308275684da6c0ed74fa37171` | `2943b41378097ca035410fd9d60b1f8e9b565ab390236b19e0af86ce4fa766b3` |

adapter 的唯一差量将失败刷新写入改为 SQL `COALESCE(error_code, ?)`，从而保留已存在的首错。runner 的唯一差量同步其上传捕获中的 adapter SHA。私有输入协议、阶段收据和上传诊断源码均未变。

COALESCE 只将 NULL 替换为新值；空串及已有错误均保持原样。这里不把空串解释成 NULL，不将保留的首错冒充最后一次观察错误。候选继续从源绑定的原事件首错、原阶段链和完整类型化诊断建立失败对象；不依靠当前 `jobs.error_code` 判断云资源是否已停止。

正式 dispatcher 已按原作业 ledger 中的 runner 选择当前科学注册族。这是正确的原任务路由。既有 v1 关闭合同随后要求旧源码族，故拒绝。现有 schema3 观察入口只覆盖另一明确账户、另一明确作业及另一 runner，不能用于本任务。

## 候选的最小功能范围

新增五个独立 `current_v2` 模块，精确绑定上述当前 adapter/runner。保留 v1 所有文件、命令、目录和拒绝判据。另给三个上层模块的完整候选副本，仅增加新命令注册和新维护 envelope 的保留处理。

新命令为：

- `plan-close-private-stage-cpu600-current-v2`
- `close-private-stage-cpu600-current-v2`
- `inspect-close-private-stage-cpu600-current-v2`

新命令只映射到对应的新 manager 命令。新 phase/field 为 `cpu600_stage_close_current_v2`，新资源终态为 `CLOSED_CPU600_PRE_SCIENCE_CURRENT_V2`；新的目录和 schema 与旧版隔离。新合同明确拒绝承载旧版维护 envelope 的原记录。

`SOURCE_REVISION.diff` 是完整 8 对文件的统一差量。`MANIFEST.json` 列出全部原件和候选的字节长度、SHA256，以及 40 个按顺序执行、精确计数的文字变换。`original/` 和 `proposed/` 提供完整原文，不需要从缩略片段重建。

## 保留的准入和终态含义

所有非版本准入原样保留：原 request/intent/code/private-input/archive/account/job/kernel/session 完整关联；原来源注册和完整源码校验；精确阶段语言及无缺失事件推断；完整原上传类型图及时间顺序；本地 worker 的 PID/启动身份已结束检查；原表、事件、原输入文件再次检查；正常账户授权；正常 manager 与 router 的 CAS；最多一次先持久化的 unassign 意图；当前提供方类型化观测与两个相隔至少 2 秒的独立缺席观测。

原 schema 的 `scientific_wrapper_not_reached_by_original_invocation` 只有在完整原阶段链经原精确 decoder 验证后才可产生。本文对已读阶段文件的展示不是这一正式验证，不提前把该字段当成实际结果。

若提供方仍存在该资源，候选要求原独占 kernel/session、空闲状态、原 stage claim、科学命名空间的类型化缺席等全部成立才允许一次正常 unassign。返回成功本身也不能证明缺席。若任何身份、现态、源码或文件改变，必须拒绝并保存部分收据。

即使新维护最终正式关闭，原科学 ledger、历史远端效果和原错误仍保留 UNKNOWN。资源终态只说明经检查的当前资源已不存在、该原请求不得重放；它不证明历史远端写入不存在，不提供科学结果，不授权重新提交。

## 没有进行的动作

截至本候选冻结，未创建新 release、未改 release-map、未改科学 registry、未改 observation 白名单、未修改 launcher、未执行新维护 plan/close/inspect、未调用提供方、未重放科学。用于精确构造源码和差量的 JavaScript 只处理已读取文字；候选 Python 尚未 AST、导入或执行。

旧关闭拒绝、正常 collect 拒绝和原三层 UNKNOWN 已分别归档。一个纯源码差量运输 helper 的历史 UNKNOWN 也独立保留；它不是科学请求，不被本次候选当成已执行或未执行。

## 后续审阅边界

请先独立核对精确差量、保留的 v1 行为、当前源码族的语义差异，以及所有终态判据。源码只读复核可用随附检查器；其执行须单独记录。

若候选获审阅通过，下一步应先构造新的完整 control release 和正常 compute 包清单，保留原科学 registry、解释器、runner 和全部不变依赖；不能就地替换旧 release。完整包和具体配置差量仍须审阅，随后才能正式计划并只对原逻辑请求执行新维护操作。本文未包含或授权任何配置安装操作。
