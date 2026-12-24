# V1→V2 限定修复

V1 SOURCE_MANIFEST: 7391e8189d4928838ef5c083306a519cff4560021cda4dec8af32216f1e6a706。
独立静审发现 RESULT 前裸 final_checkpoint 可直接退出，遗漏 state 中已有首次失败及费用的持久化。
V2仅修改入口自身源路径、上述截止锁存及失败RESULT后的非零返回；同步请求路径/文档。
核心11件、全部33输入、数学/计数/窗口/资源帽、实际输出root和唯一未使用key全部不变。
没有执行V1或V2，没有另建owner、重试任务或新科学。
保持原第一异常；late deadline追加到cleanup；初始无异常时才成为primary。
失败RESULT仍受原metadata总8MiB约束；超过收尾门时不尝试成功库存或H0，不自动后继。
Root实际H和原退出证据仍必需。新版本待独审与发表后才能授权。
