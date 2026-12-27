# 新 Colab 探针：正式调度、绑定阻断与专属实例清理

已保持原CPU600私有输入协议、账户与资源profile，完成原样调度。第一次plan在backend construction报TLS失败，已在7962ff74c04e3d7d2a365b2278aae3243eee0dc8保留。一次新的官方readiness成功后，对同一request/source/input/intent重新plan，得到PLANNED；未改账户、TLS或资源门。

| 阶段 | 原H | 原结果 |
|---|---|---|
| readiness | 1a2b96562b1-49c7-1497 | H0，ready/can_create/profile_supported |
| 同intent plan | 1a2b96673c4-49c7-14a9 | H0，PLANNED；13项绑定核对通过 |
| execute | 1a2b9672e4f-49c7-14c1 | H0表示控制器完整返回；实际RECONCILIATION_REQUIRED |
| close-unstarted | 1a2b969e328-49c7-14f2 | H0，原owned runtime确认released |
| 正式inspect | 1a2b96ae2c1-49c7-1504 | H0，看见released，Router仍保留reconciliation与原错误 |

本任务key为 `hc-06e549192a4c00ca4cd96a15ab2391a7ededec2d`。分配一次成功，绑定时报 `TOO_MANY_PROVISIONING_RECORDS`，kernel_submit_attempts=0。现行源码 `Journal.records()` 在历史文件数量超过1024时拒绝；`Manager.bind()` 在创建第一个kernel前调用该完整扫描，以排除同endpoint未决kernel。实际错误与此明确门一致，未凭空给出准确文件总数。

官方close-unstarted保留原account ledger范围，在事务和实时kernel检查下确认该endpoint matching_jobs=active_jobs=dispatch_events=0，never_bound=true，随后仅释放本任务的新实例。runtime_submit_attempts=1、release_submit_attempts=1、kernel_submit_attempts=0；未删除/移动历史记录，未代管其他任务实例。

原allocation回执与后续released观察同时保存。Router inspect仍为RECONCILIATION_REQUIRED，并将allocate效果标unknown；该历史状态不能手写成科学任务成功。此探针未启动cloud child、没有诊断产物，不构成云端来源门修复或模型实验。当前待解决的是历史记录检索与现行writer一致性，再以正常新任务验证；原探针不重复执行。

完整原控制器回包见证据包。清理回包中的账户邮箱从发布投影省略，保留原日志bytes/SHA、H标识与可重读定位。主机日志原时间戳原样保存，不转换为用户当前时间。
