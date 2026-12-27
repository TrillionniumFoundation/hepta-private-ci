# 原 Colab 释放与回收：实际恢复结果

固定任务为 `ndu-20261227-d6cb-scanfit3b-v1`，原 provision key 为 `hc-5eaceb5171c4ffe464e66a7f06ffaaf9b021b1b0`。本次保持原科学任务、运行时身份和请求不变。

## 实际调用与结果

| 调用 | 原 H 身份 | 实际结果 |
| --- | --- | --- |
| 原 release observer | rog / 1a2b861efdd-49c7-80 | 完整 H2，原 manager 返回 FIXED_RUNTIME_NOT_FOUND |
| 正常 Router.collect | rog / 1a2b868fa51-49c7-ff | 完整 H0，Router 状态仍 RELEASE_PENDING |
| 正常 account inventory | rog / 1a2b86ad585-49c7-129 | 完整 H0，认证有效；assignment 列表为空，consumption 计数为 1 |

原 release 请求实际 digest 为 `09b6eff40d87614e0c1f720a40d177c88a6617120765057d041ac8d79cdcbb16`，使用原幂等 key。reused=false 不把早先传输超时改写成成功。观察器仅进入一次原 launcher；原源码四项首末 pins 相同，观察完成、子进程正常回收，原 release_observed=false。错误位于 `_assignment`，尚未进入本次 provider unassign。

Router.collect 的实际 digest 为 `c97c3e52a5ca0ec40004d587438f19f1f73f01e3c803c11405410efe8cca6b31`。原已验证结果 result.json 仍为 23431 B / `ee2bc6a1fffd2284e213dae87e01d7f83e65b496eb52893de3b5547a7c1fa7c5`，stdout/stderr 均为完整空流；没有重新执行科学任务。旧 release effect 的 BOOTSTRAP_OPERATION_FAILED/unknown 历史保留，新 release_blocker 为 FIXED_RUNTIME_NOT_FOUND。

## 为什么没有宣布已回收

当前正常 reservation retirement 要求同账户的新鲜 assignments 与 consumption 计数一致，原 endpoint 不在列表，原执行终态与保留输出仍匹配。新 inventory 的两个读数为 0 与 1，故现有正路径没有得到全部回收证据。空列表单独不能被写成账户空闲；H0 也不等于 Router 已 COLLECTED。

这里保留原件和不一致状态，没有直接编辑 journal/SQLite/effect，也没有调整原门、重复 unassign、重分配旧任务或把旧错误抹掉。CPU600 v3 的已冻结源码与 272 原输入仍单独保留，当前记录不表示其已运行。

ORIGINALS_BUNDLE.json 包含十件完整原 UTF-8 文本及各自字节数/SHA；数字身份保留原 JSON 文本，未通过浮点重新生成宽整数。
