# Target genesis 合同 R1 补充：时钟域与完整私有比较

本文追加于 R0 合同 af7a031c4197c6ab146598d79967bc6fad6a32b6；R0 原文不改。状态：设计/源码小块 A，所有 Rust/native/owner 执行 0。

## 原时钟实际能力

已完整读固定 63760bf8 的：

- cell_gaussian_worker_port.rs，Git e2fdac9f926816a7662ce726ec875a48cb281f51；
- hepta-infer-worker-host/src/gaussian_pairwise_cell_port.rs，Git 678fbd039771b4ce7a5e6408fb38e8d7635ac0c2。

CellGaussianHostClockV1 只有 now_micros() -> Result<u64, CellExecutionError>。原注释要求 host 保持 journal 的单调 epoch，但 trait 没有可重开验证的 boot/host/epoch identity。原 port 用同一个 Arc clock 采样，并把剩余 deadline 映射到本地 Instant；它没有提供跨重启的认证时钟域。

所以初版迁移只允许原 host 能独立证明一致的同一已绑定单调时钟域。同一进程中复用对象、cold process、host reboot、cross-host 是不同事实；同值 u64、递增 writer_epoch 或相同公开 clock 标签不能证明同域。当前缺可验证的恢复接口，B/C 正向 cold-adopt issuer 继续未接；不通过添加自报字段伪装已解决。原 File 的 cold replay 可以核数值 clock 字节，但不能因此授予重新发送或采用的时钟资格。

A 的迁移 checkpoint helper 仅保存原 clock 数据，注释明确不证明 epoch。它既不接受 deadline 放宽，也不调用 clock 或任何 owner write。

## 私有 lineage 必须完整核对

新增私有状态的完整比较包含 root checkpoint、当前 checkpoint、cursor、E，以及 Returned / Migrated 的完整原 operation / semantic / predecessor / proposal / genesis 来源。不能因为当前数字 checkpoint 一样就忽略 E 或 root-origin。

现有 source-pair 的完整 replay 路线将 live private lineage 与 replayed private lineage 一并 Eq，比对失败沿原错误处理 fence owner；公开 source-pair 数据仍无持续权限。未来 B/C 的 origin-aware 读者沿同规则处理。

所有新的 checked_add、prefix 检查、来源验证和 lineage 生成，必须在原 append 前的 check 阶段完成；原 install/replay 再执行同一检查，并在最后一个可失败点之后才同时更新 checkpoint、lineage、revision、receipt和pending。不能先改变 checkpoint / E 再在下一步失败。拒绝/UNKNOWN 不重建 Fresh，不重置 E，不假装已恢复。

A 不提供 genesis writer，不安装 migration lineage，不做任何 target adoption。B/C 尚未实现及资格；不能把 A 的结构测试描述成完整 cold-reopen 已通过。
