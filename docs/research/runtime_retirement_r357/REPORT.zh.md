# 正常资源回收：原 reservation 的终态

原 Colab profile 探测 `ndu-r355-runtime-profile-sunfo-282018-v1` 已由正常 `hepta-compute inspect` 转到 **RETIRED_REMOTE_ABSENT**。这次操作没有新增分配、没有重发实验，也没有再次请求远端 unassign。

原任务已确认终止，ENVIRONMENT.json 和完整双流日志已留存。当前安装的 retirement hook 要求原绑定身份、终态和已回收产物成立，再核对新鲜、完整且数量一致的 Colab assignments / consumption；原唯一 endpoint 不在该清单中，才结束本地过期 reservation。

H 作业 `1a2c59c7290-49c7-1df5c` exit 0；stdout 10560 字节、stderr 0 字节，完整持久化与双流 EOF。正常记录明确 `remote_mutation_performed=false`、`original_request_must_not_be_replayed=true`。原 release effect 的 `FIXED_RUNTIME_NOT_FOUND / unknown` 原样保留，没有改写成先前释放成功，也没有把新状态叫作 COLLECTED。

## 与仍未解任务的区别

R353 recenter 原任务 `ndu-initial-recenter-r353-282018-v1` 的已收取 post-cancel 观测仍是 **RECONCILIATION_REQUIRED**，cloud execution stopped 为 false，IntegrityError，未收回科学产物。这里不能推出 0 次科学计算，也不满足该 retirement hook 的“原任务已终止且产物留存”前提。该原任务没有被自动重发或强行标记结束。

## 运行环境与下一轮

已保留的 profile 探测为 Python 3.13.18 / Torch 2.14.1+cpu / NumPy 2.4.6，与旧 R354 原 profile 不同。reservation 结束只恢复正常调度资格；新实验仍须正常 readiness / plan，并绑定实际环境和同环境比较基线。

INSTALLED_SOURCE.json 封存本次读取的现行 bootstrap、retirement hook、manifest 原文及工具回执；没有修改运行时源码或本地状态文件。ACTUAL.json 保存完整正常 inspect 输出及另一未解任务的原 post-cancel 记录。宿主时间戳保持原字，未替换为聊天端日期。
