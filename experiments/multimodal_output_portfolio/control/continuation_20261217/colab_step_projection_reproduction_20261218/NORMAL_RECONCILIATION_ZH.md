# 同一 Colab 任务的正常对账入口

本说明仅基于已读安装源码；未调用 H、未执行 collect、未更改 provider/profile/记录/锁/凭据。

已读基类原文 Git blob 7b440647992d6a19747b72552a3be602a9542584，115383 B，SHA256 bd9096289d9e1a8612488f96fb0c91c984e504fef07c0a77d5e7c3050c5ee5e9。本地来源 colab_recovery_0747/read_only_sources/installed_compute_base.py.txt。外层入口及 adoption parser 也已读；hepta_compute_adoption.py 的部署清单 SHA256 是 b4251002dccb3721c02baed34bf8308fe78b8bb88e8fb594ca2ea0ca619d86e3。普通 Colab collect 委托给基类；未审的 batch 扩展不在本结论范围。

正常命令是 hepta-compute inspect --request-id ndu-generator-step-projection-20261218-reproduction-v1。普通 execute/inspect/collect 没有 --json 参数，它们本身输出 JSON。当前已知 adapter job 是 a21fb569-6f02-4442-bbbf-7edd99090b06；ROOT 提供的 execute 返回 RECONCILIATION_REQUIRED / PROVIDER_OBSERVATION_TIMEOUT。外层 exit 0 不等于科学成功。

inspect() 在原 request/account locks 下先执行正常不存在对账，再调用 observe_locked()。已有 adapter job 时沿原 provider binding 正常 status 同一 job。只有实际 terminal 且 cloud_execution_stopped=true 才置 REMOTE_TERMINAL，并根据实际状态记录 compute_succeeded；不确定则保留 RECONCILIATION_REQUIRED，不重发原提交。

内部 manage reconcile --key provision_key 只属于没有 adapter job、但已有 allocate effect 的恢复分支。当前已知 job 不属于该分支。已读普通单任务 CLI 没有独立 hepta-compute reconcile 命令；不能改记录、移除 job ID 或调用私有方法强行进入另一分支。

正常 try_retire_absent_locked() 需要协议认可、年龄0–60秒的远端不存在证据，保存 prior state/evidence、remote_mutation_performed=false、original_request_must_not_be_replayed=true，置 RETIRED_REMOTE_ABSENT。它不恢复历史字节，也不证明科学交付。

ROOT 先正常确认同一 ID 真实 terminal 后，才可使用已审42行 owner：Git 31afb76c15f1c580202ec3cf5c2f8aac37485589，2354 B，SHA256 60faeaad6d946f6bc51cb4ecdb2cb1198d12ee1510012b842afa37e190160e52。该源绑定原 request/job/source bytes 与 SHA，观察两个既知路径各有2GiB free，再 exec 普通 collect --request-id <同ID> --max-bytes 536870912。空间观察不是预留，同文件系统的两次观察不相加。

基类 collect 重新正常观察原 provider，逐原manifest核日志和19产物，在保留文件后正常 release。外层 exit 0 可能返回 RELEASE_PENDING、退休状态或失败部分集合。完整归档需实际 COLLECTED、原source/provider身份一致、完整17ZIP+2JSON和正常释放证据。普通失败的缺件清单照实保留。

PLAN.json 固定输出路径、三个既有验收源和181件完整文件集合；实际 router receipt SHA、transport report SHA、当前ROG NumPy及所有真实读后验收仍待完成。既有源 scientific_source_reexecuted=false 保留原字节，由外部本次事实说明独立新执行。新run不能冒充旧20261216-attempt2缺失19原件。
