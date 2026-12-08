# 真实十四调用前的精确进程与状态分配

本补充在新 world 执行任何工具调用之前冻结，保持原环境预算 14 = 4 probe + 两任务各 5 调用不变。三次独立冷 owner worker 分别处理训练 probe、目标26、目标27。每次实际工具动作之前持久写入完整原请求、opaque source/world/episode/context ID、对应 fresh read intent（如适用）以及上一个实际公开 decision SHA；新 request/source ID 在 PLAN 生成时全部分配，不能在看到结果后选取。

训练 worker 完成四次实际 probe 和逐 SQL journal 准入后，启动一个独立公开 fit child，完整当前输入恰为四个新公开 body。它产出 ARTIFACT-04：四个真实功能支持、条件双射集合与完整四条原公开记录。子进程只读公开七文件 copy 和 stdin，不接触 owner 数据库、私有环境承诺或后续目标。

任务1冷 owner 从 ARTIFACT-04 的实际完整原字节与本地 handoff SHA 恢复。五步 read/stage/read/commit/read 每完成一步，另启一个公开 decide child，传入同一当前 artifact、四个当前有权读取的来源，以及截至当时的完整实际 task prefix；只有 child 的实际 next_action 被转换成下一原工具请求。owner 不通过固定映射选择 token。该任务只收到当前目标26，不收到未来目标27或私有 PLAN。

任务1的五个实际 body 完整保留后，再启动独立 continue child，把来源集合更新为前九条公开记录；生成 ARTIFACT-09。这里新增五条是 read/ACK/回读曝光，不能被称为五个新函数标签；功能支持仍为原四条 probe，条件函数集合应保持相同。这个更新检验的是完整曝光的持续保持，不冒称已获得额外技能收益。

任务2的新冷 owner 使用实际 ARTIFACT-09 原字节，重新发起自身初始 fresh read，从实际 owner 恢复当次 world version/stage_revision。它不能复用任务1结束 read。目标27的五步也各通过一个新的公开 decide child；既有九条来源与新的 task prefix 均为完整公开字节。任务结束后，独立 continue child 保留全部十四条曝光为 ARTIFACT-14；再由另一个独立 restore child 重算全部原公开记录，要求完整 artifact SHA 与 ARTIFACT-14 相同。

预期公开 child 数 14：fit1、decide10、continue2、restore1；owner worker 数3，合计17个实际 OS child。实际启动、返回、失败、超时按原始 PROCESS/STDOUT/STDERR 报告，不能以计划数冒充已发生。任一原调用或 child 失败则保存 UNKNOWN 与全部已有原件，停止该阶段，不重抽、不补新 key、不增加工具预算。未完成原 run 不产生伪成功的当前 artifact。

所有工具的 handler、公开准入、owner 自身和公开 child 的成本分别记录。根进程的 reaped-child rusage 是完整 owner 子树的 OS 累计 CPU；nested public child 的实测 CPU 单列为其中的归因部分，不再加一次。最终报告用根自身 CPU + reaped subtree CPU 计算实际总 CPU，内部 process_time 是已包含的细分，wall 为完整根调用时长。若某 worker 未返回，其子步骤实际成本仍从原 PROCESS 文件保留，不填造缺失值。

pre/post 报告完整源码/声明运行时身份和原件 SHA。期望 final a=27/v2/r4、stage为空，所有14条新请求、14次曝光，无重放、隔离或 UNKNOWN；实际不符就报告失败。两个目标的 observed stop 分别来自当次独立工具 read。任意一条私有环境承诺/数据库路径/owner审计材料进入公开 stdin，或 child copy 含额外文件，都是边界失败。

本地 ARTIFACT 文件和 handoff 是普通工程入口，不称 native CURRENT。原生 ToolObservation owner 类型当前未实现；运行结束后向 runtime 工作线交付实际公开 body/manifest/ABI，把接线缺口作为下一实质工程任务。强 ordinary 可使用完整相同函数、记忆、学习、预算和环境；本阶段 N=0 科学、NO_ADOPTION，不能作为 Hepta 超越范式或 RSI 的证据。
