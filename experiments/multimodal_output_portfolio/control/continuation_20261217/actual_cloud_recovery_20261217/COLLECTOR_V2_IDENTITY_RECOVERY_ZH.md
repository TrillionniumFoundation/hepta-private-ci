# 原 collection v2：同身份管理重连

原正常收集预检源冻结在20409a1d1c6ff8ca672536574ba0bb4191635b3f，blob ef617b99314cfe758fb5f89ea264d9a0f5c3e5b2。初次 process_start 的工具执行会话在环境重连后丢失，未取得原 launch 回执。

root 先尝试普通 process_list；RPC超时。随后用官方 durable read operation 查询，同一只读 operation_id=0a215341c5e763b18439e06fc11a379b5ef182bd9a39b08faf1bf47e5c935d19 当时仍running。没有把这两次未完成读取判为原 collector 未执行。

随后按 process_start 的稳定 idempotency_key 合同，以完全相同 executable/args/stdin/资源和原key进行一次管理 reconciliation。返回 reused=true、retried_launch=false，未再次启动；恢复原 job=1a28754912e-774e-42ef，digest=1acbbae83666f3ce7bb62e206123ffc7945a648ed835f89b7490918d2e8284f0。原状态 launch_unknown，当前 status_unavailable/status_authoritative=false，仍不能宣称收集开始或完成。

原请求仍是 ndu-generator-step-projection-20261216-attempt2，原账号/科学job不变；没有分配或重启云科学任务，没有改锁、profile、route或凭据。后续只观察同一原job，未获明确结果前不换新key重发收集。回执为原H text，fingerprint保留原十进制整数。
