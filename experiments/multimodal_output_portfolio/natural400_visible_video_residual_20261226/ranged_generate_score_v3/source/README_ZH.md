# Generation V3：精确历史准入修正与分组保存适配

本版本是独立 source-only 候选，尚未执行生成、评分、模型、codec 或新目标读取。已发表 V2 的 53 个原文件及其首次 FAILED 均保留。V3 有两类明确分开的改动：历史失败凭据的精确 ABI 修正，以及已实际通过 pure10 V2 的分组存储接线；不改变数值算法、三个实验臂、参数、输入顺序或收费。

## V2 的实际失败与最小修正

V2 原正常作业 `1a2b4f9d842-d253-37154` exit 1、无超时，完整两流 517/0。原归档 2,267,547 B，SHA256 `8c86f27822b9db372bd67942bfbf9d19c84553df0de05856697f136510f33dd1`，177 成员已逐成员校验。它在 `range_recovered_prior.admit_prior` 检查旧 Encoder 失败凭据时退出，尚未进入 generation 或 scoring；实际两项计数仍为 null，private opens 为 0，不把 null 改写成一份虚构的零调用表。

旧 FAILURE 的 `RuntimeError` 与 `Before-next-operation resource boundary` 均正确，旧 PROCESS 的 `finalization_errors=[]` 也正确。但旧 RECEIPT 实际包含唯一一行：`RuntimeError / phase_finalization / Phase did not finish successfully`。这行表示原阶段没有成功完成，不能要求它为空。V3 仅将错误的 receipt-empty 条件改为与这一完整固定列表相等，其余旧正常终态、全流、控制文件 SHA、source、job、归档及输入门均不变。该修改单列 `MINIMAL_ADMISSION_FIX.patch`，不放宽为一般失败白名单，不修改原 FAILED。

## 保持的数值与新保存语义

`fresh_generate.py` 与 V2 逐字相同；相对最初 stage 423 的唯一变更仍是已发表的 recovered-embedding import。`fresh_score.py`、原 hard codec、16 个 anchor、三个臂和所有相关数值模块保持原字。20 个原继承模块继续逐字相同；其中包括原 `fresh_io` 和 Fraction helper。四个记录器模块被明确替换为实际 pure10 V2 已通过的原字模块，不再泛称全部旧 24 模块未变。

新存储 profile 为 `pure_research_group_commit_v4`。一次 capture 返回只表示完整帧已追加；它可能仍在至多 32 帧、8 MiB 的待同步组中。超过 8 MiB 的单帧独立成组，原单帧上限仍小于 64 MiB。每次实际数组字仍被读取和哈希；没有按对象 id 跳过内容。只有成功 fsync 和连续完整读回推进 durable frontier。实际 returned、recorded、durable 分开记账；进程突然终止时缺失的计数保持未知。

本阶段仅允许冻结名单中的纯计算或只读本地 callback。原 request capture 同时保留 intent，移除每个 callback 独立的 intent event；不允许由待同步 intent 推导任何外部副作用已完成。五个存储模块与成功 Encoder 及实际 pure10 V2 的身份必须完全一致。pure10 的 10 项 / 79 checks、原首败六报告及两次累计 16 项保持分开；本阶段不再执行资格。

## 全生成关闭后才开放目标

生成全部 48 bundles，保存 192 个原始硬 payload 后，先 flush 所有完整捕获、保存实际 ledger，再追加两个 final events，最后只调用一次 Store.close。close 返回必须与实际 `GROUP_CLOSE.json` 原字投影相等，且匹配完整 ACK。

随后使用同一已资格 reader 展开全部 generation typed captures，核对所有 request / return / final-index 身份及原数组、不可变 bytes。完整 cohort snapshot 的 48 行与 live 原返回一致，192 份 saved / live / exported payload 逐字一致后，才能写 `GENERATION_CLOSED.json`。评分 Store 的公开 release snapshot 还须先追加并 flush，才单向授权 16 个原 TARGET_RETURN 和 64 个原 target payload；不把私有描述符元数据当生成特征。

评分仍为原 64 target decode、48 joint quality、48 external exp、16 解析决策。最终同样关闭一次，完整展开 503 captures，比较两份保存的最终 scalar/Fraction 结果。子进程成功、外层原件全哈希/ZIP 校验和正常工具完整终态是不同门；任何一门失败都不能用于选臂或部署。

## 固定数量、成本和剩余风险

令实际 visible-only router 修复数为 r，0≤r≤16。生成调用仍为 560+18r，评分 176，合计 736+18r；captures 仍为 1723+36r。新成功路径只有两个阶段各两个 final events，总 frames 变为 1727+36r（最多 2303），不再是旧 2463+54r。实际数字必须来自运行；不得按计划填入失败 ledger。

如果忽略字节边界，只按每组 32 帧和显式 flush 计算，组数示意为 `ceil((1220+36r)/32)+19`，即 58–76；这不是实际组数或耗时保证。大帧、字节切分、目录同步与最终读回均会增加成本。192 个导出文件和其他 `Output.put` 仍各自同步。公共上游全 ZIP 哈希也仍计入本次工作时间。

保持原 300 s work/CPU、330 s child wait、450 s normal、1 CPU/nice 15，以及 3 GiB normal / 2 GiB child / 512 MiB post-spawn supervisor。原 raw、output、896 MiB prefix、1 GiB archive、4 GiB free 门均不变。原 frame 与 Output 预算基数为 834 MiB，两个最大 8 MiB close 元数据后为 850 MiB，剩余 46 MiB 留给 source/outer/失败控制。这是工程预留，不承诺任意 I/O 失败都能封口或本次必在时限内完成。完整 typed 展开还可能比旧选择性读回耗时更多。

新增实际阶段 wall/CPU/RSS、callback 时间和分层存储时间字段用于解释成本；嵌套区间不得相加，也不把未测量的旧 wall 全归模型。0 foundation、物理 tick、actor、innovation、C0 或参数更新。Hepta 和同策略直接路线仍是原解析对照。V2 失败不是时间预算失败，本版没有因此扩大预算。
