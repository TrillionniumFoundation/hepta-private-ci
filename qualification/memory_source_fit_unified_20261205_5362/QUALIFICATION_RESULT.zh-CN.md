# Memory → 精确 source rows → 原 ModelUpdate strict fit：实际原生资格

本切片已完成三组原生门：Memory 26、Neuron 50、Agentd 9，共 85 个实际通过用例；37 个预先指定用例是其中子集，包括 20 个新用例和 17 个旧用例。三份原始 JUnit 的 UUID 不同，完整 suite/name、零 failure/error/skipped/rerun 与原日志及执行 receipt 一致。Memory / Neuron 的 nextest 选择器分别过滤 277 / 372 项，过滤项未作为执行通过或 JUnit skipped 计数。

## 已闭合的代码切片

实际 Memory consumer 在原 owner 的真实数据库事务窗口内消费当前授权数据；来源按 owner/payload 分组，每个 entry 都需完整匹配，所有共同授权 grant 的条件同时成立。精确 typed rows 对照原 strict learner 的真实行，数值覆盖不能替代来源权限。既有 ModelUpdate owner 的准入和完成窗口包围真实 fit 与持久化，预算传入原 Memory consumer。测试包含真实 SQLite 锁的第二连接观察、当前授权变更、来源修订、丢失或重复分片，以及真实完成记录的冷读回。

本资格仍是有界训练消费桥。它不证明最初 AI agent 轨迹捕获、fresh worker dispatch、在线生产采用、学习出的 circuit 拓扑、dense 表征训练、全局防回滚、PoUW 估值、奖励或 foundation model。Identity/source fixture 的通过不能追认之前处理数据的权利。

## 冻结输入与父提交

父提交 8663927d75e653dd1c329a25e9eed623b1a04b67，父树 5a5d549ee79985ad7f2816ec59960d22e2826bba，完整 11844 叶。原实际已发布分支为 fix/cell-source-set-model-update-audit-20261204-5362，原 receipt 的 33 个 blob 与原 payload、原 commit、完整父树均独立复算。当前远端分支状态未在此离线准备中访问，后续 publisher 必须重读并核对；固定 parent 不随分支漂移。

本次通过和最终原生树 c2da9f2ada3b11e3f1e83922513e9055097e513f，共 11861 叶。26 份冻结文件包括 18 Rust 和 8 历史 qualification 文档；全部 bytes/modes 同时匹配 V2 ready、V3 三组实际门和最终 export。原历史文档保持原文，其草稿阶段措辞由当前 final 与本报告补充，不改写历史。最终发布只增加资格档和报告。

## 原始失败与恢复保留

V1 初始 fix 实际 exit 101，保留原 E0432 日志、缓存诊断与原 failure。受控恢复采用已审测试 shim 和对应入口的缓存新鲜性处理，生产源码未借此降级；相关原脚本、配置、准备前后全树及精确来源包均收入控制档。

V2 原 fix/fmt 命令成功，但原 source fence 因测试 shim 的 UFCS 机械改写而拒绝整个 initial 阶段。独立审查确认 `.and_then(sqlx::error::DatabaseError::code)` 与原闭包语义等价，随后 V3 以显式 adopt-reviewed-ready 采用已审 ready。采用动作不重跑 Rust，也不把原 initial 失败改称成功。

最后 fix 的原 receipt 明确保留 source_unchanged=false：只临时产生两处预先限定的无关 Clippy 改写，随后恢复原父文件，完整机械字节也存档。最终 fmt exit 0、source_unchanged=true，完整 11861 叶与通过输入一致；final 之后没有重测。原 finish job 为 1a245e4ecd5-e37d-f314，root 已实际确认 succeeded / exit 0 / 完整终态，并对原始读回作 60 项一致性检查。

## 证据与计时

保留 67 份原生原件和 106 份控制原件。tar.xz 按 262144 字节分片；seal 给出顺序、长度、SHA256 与 Git blob，members 给出每份原件的路径、模式、字节数和 SHA256。

Memory / Neuron / Agentd command wall 分别为 347.89310819795355 / 38.32297582807951 / 808.3566337539814 秒；JUnit test elapsed 分别为 20.444 / 14.723 / 23.024 秒。编译和门禁耗时与用例执行耗时分开记录，这些数值不是训练算法加速对照实验。

当前发布材料由既有通过证据离线构造，未运行新的 compiler/test、未访问编译 target、未调用 GitHub。候选提交待 root 独立审查后统一发布；本报告不宣称已创建分支或 PR。
