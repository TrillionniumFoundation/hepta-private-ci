# 阶段 2：真实同 Registry 的两项权限联合入点

状态 **PRETEST，0 执行**。新增 `AuthorityLeaseVerifier::with_dispatch_pair_v1`；原单 token 方法和所有 wire 不变。

新 retention 必须同时具备原 Memory owner 权限与另行实际签发的 retention operation 权限。嵌套同一个 `with_dispatch_boundary` 会重入原 Registry mutex；先验两次后缓存 Ok 又不能声称同一原子入点。因此这个窄 API 只接受两个不同 lease ID、来自同一实际 `Arc<Inner>` 的不可克隆 opaque token：一次原 owner lock，锁后 protected clock，同一 state 内逐个重新核 epoch/revision/完整 binding/撤回/时间，然后在该锁内进入一个有界本地 Pending CAS。

完整两个非授信 witness 具有同一实际 store revision 与实际时间。先完成 binding 序列化和 SHA，之后才获取锁和 fresh clock；最后没有远程 I/O 或任意工作负载。回调的原返回 T 完整保留，包括 T 自身是错误的情况。

该方法不签发 lease、不续期、不合并两个 owner、不授予旧七操作 lease 新语义。callback 严禁 Registry 重入、await、启动 worker、等待远端返回；它是短 dispatch fence，不是持锁的训练或 SQL 生命周期。

三项新增测试源码覆盖真实并发 revoke 的锁次序与原错误保存、第二项撤回/异 owner/重复 token 拒绝、实际锁等待期间过期后不进入回调。当前未运行；根下一冻结门需包含 `codex-hepta-contracts`。后续 Host 使用这个联合边界，仍须保存 Pending/SQL ACK/外部 Current 与 source/authority postcheck 的不同结果。
