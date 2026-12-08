# v5 三项撤销测试：精确入口与错误优先级

父线实际 v5 (`1f24adc3`) 的三项失败均为预期 `Revoked`，实际 `RevisionMismatch`。本补丁修改前，这两个测试文件与该实际快照逐字节无差异；未重跑测试或科学任务。

`authority_lease.rs::revoke` 实际 CAS 把 lease revision 1 改为 2 并持久化同一 epoch 的不可逆 tombstone。`verify_use` 先从 registry 取当前 rev2，再由 `validate_live` 比 expected revision，然后比 binding、tombstone、当前完整记录和时间。因此原 rev1 的重新使用精确返回 `RevisionMismatch`。对该次实际 revoke 产生的 rev2，精确返回 `Revoked`；先前已经取得的 rev1 token 则在 `with_verified_use` 用原 token 验证，并在查当前完整记录之前命中 tombstone 的 `Revoked`。

修复不改变产品或放宽断言：原 rev1 入点要求精确 `RevisionMismatch`；另核实际 rev2 tombstone、原 reason 和对该真实 revision 的精确 `Revoked`；continued 测试还核旧 opaque token 不能再次进入 callback。原 source 撤销前 0 scalar／算后保存 `[6]`、两 ModelUse/Update 分离、calls 计数均保留。不接受任意 Err，也不接受两种错误的 OR。

状态 PRETEST；本阶段仅源码与 `git diff --check`。父线保留完整旧失败原件，在新的冻结 epoch 重新验证这三个机制案例。
