# 07:47 UTC 正常资源入口复核

2026-12-18通过已安装hepta-compute的evaluate查询，未提交新的云科学任务，未改变路由、凭证、profile或账户轮换策略。

| 路由 | 当前实际返回 |
|---|---|
| Colab qiqian / T4 | 07:47:32完成；authenticated=true、ready=true、profile_binding_ready=true，active_runtime_count=0，无返回blocker；资格不保证成功分配。 |
| Kaggle CPU | 07:47:23完成；qiqian/sunfo/tomas均authenticated=false、ready=false、HTTP_ERROR，无自动账户轮换。 |

两个H查询job分别为1a2881e2a91-774e-49f5、1a2881e722d-774e-49f9，权威状态均succeeded/exit0，stdout完整且stderr为空。这里的成功指资源查询，不指科学计算。

原始start/status/read文本逐字保存；request_fingerprint等大整数未经JavaScript Number重写。stdout另按原bytes_hex恢复并与原text的UTF-8逐字一致。REQUESTS.json记录实际查询参数：每进程外层timeout150秒、MemoryMax512MiB、CPUQuota100%、nice15；不把这些参数当已测GPU任务资源。

05:42的Colab AUTH_KEYRING_LOCKED是有效历史观察，现在被新的可用性观察更新。旧科学结果是否仍可取得、原runtime是否已正式release，以及新任务能否准入和分配，仍应分别检查，不能由active_runtime_count=0推定。

后续同一原科学job的inspect日志、execute三锚恢复、限定CAS目录遍历、原collector正式fence及正常collection-only v3另见[RECOVERY_OBSERVATION_ZH.md](RECOVERY_OBSERVATION_ZH.md)。逐文件原字节身份见RAW_FILE_INDEX.json；没有把正常收集请求当成新的科学试验。
