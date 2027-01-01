# 任意先验 v3 原请求恢复记录

## 本次确认的事实

HeptaRuntime 连接已恢复，编排主机通过认证与健康检查。原计划任务的完整持久日志仍在；重新读取保存的 capsule 文件，得到 105599 字节、SHA-256 `a8f589ab146c540bbcb211bf49f50fd0666917287a724848907931c76dc8173b`，与原计划一致。

恢复原执行身份时，HeptaRuntime 返回 `reused=true`，对应原 durable job `1a2ce23360e-13a23-5f95`。其进程记录为 `succeeded`、退出码 0、stdout 完整。这说明编排命令正常返回了状态 JSON，不能据此认定云端科学实验通过。

原请求 `hcsn-f7fe-arbitrary-prior-colab-v3` 的实际路由状态是 **RECONCILIATION_REQUIRED**。原日志记录了 execution_claimed 和 allocate 意图，但 allocate 的副作用状态仍为 unknown；错误为 BOOTSTRAP_OPERATION_FAILED。最新只读 inspect 返回 PROVISIONING_REQUEST_NOT_FOUND，失败阶段为 record_validation；第一次观察失败阶段为 backend_construction。没有已确认的 adapter job、云端科学结果或释放回执。

因此，17 个本地头在 Colab 上的实际装载、云端 fresh qualification 与逐头全字节比较仍然未确认。此前本地验收与现在找回的编排日志均不代替这些云端证据。

## 已保持的边界

本次按原执行身份恢复，没有创建替代云请求，没有重新提交原科学负载。当前存在的会话没有可核对的本任务归属，本次没有接管或释放它们。日志中的原 allocate effect 缺少完成证据，不能由当前账户会话数反推分配成功或失败。

## 继续恢复所需证据

需要恢复或核对原 provisioning journal 与原绑定。只有原任务归属与完成状态可确认后，才收集原请求的 RESULT.json、portability.json、heads.tar.gz、execution_manifest.json，逐项验明 source 与 head hashes，并核对该任务自有资源的释放回执。此之前，云端资格状态保持 blocked_reconciliation_required。

另一次只读容量观察发现一个 Colab CPU 账户可用、两个账户各有一个现存 runtime；现存 runtime 均未改变。三个 Kaggle 账户的 refresh 均返回 HTTP 401 / UNAUTHENTICATED。新实验可以使用独立的冻结请求和可用 Colab CPU 账户；它不会覆盖或关闭本旧请求的不确定状态。容量观察不是分配保证。

## 证据说明

CLOUD_STATUS_RECOVERY.json 保存脱敏后的原任务时间线、请求身份、capsule 哈希与状态；RESOURCE_READINESS.json 保存容量观察摘要。带账户及私有运行路径的连接器原始回执仅留在工作目录，未作为公开附件。

