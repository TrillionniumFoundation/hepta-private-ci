# Colab 原请求状态

原请求 hcsn-f7fe-arbitrary-prior-colab-v3 已完成 PLANNED，23 个冻结输入身份核对通过，包含 17 个 Python 3.12.16 头。

历史执行调用与一次完全相同幂等身份的恢复调用曾超时；当时只读健康和控制器 host_list 返回 tunnel_client_not_connected。2027-01-01 已恢复并核实原连接健康、已认证且可达，沿原 execution idempotency key 找回 durable job `1a2ce23360e-13a23-5f95`，没有另开替代科学请求。

原编排进程虽返回 exit code 0，但返回的是待协调状态；这不能解释成科学计算成功。router 当前为 `RECONCILIATION_REQUIRED`，allocate effect 为 `unknown`。首次分配观察为 `BOOTSTRAP_OPERATION_FAILED`，最新原 provision key 观察为 `PROVISIONING_REQUEST_NOT_FOUND`，诊断阶段 `record_validation`。分配、科学执行、adapter job、产物回取和自有资源释放仍未确认。

机器状态见 [CLOUD_STATUS.json](CLOUD_STATUS.json)，完整公开恢复记录见 [recovery_20270101/CLOUD_STATUS_RECOVERY.json](recovery_20270101/CLOUD_STATUS_RECOVERY.json)，冻结输入仍见 [CLOUD_INPUT_MANIFEST_V3.json](CLOUD_INPUT_MANIFEST_V3.json)。下一步需要恢复或协调原 provisioning journal 与任务绑定；仅在原资源归属和执行能够证实时，回取原结果、核对 17 个头和 fresh 字节比较，再释放同一个任务所属资源。

本地新复验和 R19 v3/v4 的独立 Colab 成功记录都不能代替本请求的产物与释放证据。当前账户上的未绑定 runtime 不因账户相同而被接管或释放。
