# 原 Colab reservation 正式退役

正常 `hepta-compute collect` 对原 request `ndu-20261227-d6cb-scanfit3b-v1` 完成现有退役逻辑，状态为 `RETIRED_REMOTE_ABSENT`。本次 H `rog/1a2b87bc664-49c7-328` exit 0、日志完整持久、双 EOF、无超时，stdout 11258 B，stderr 0 B。

此前 assignments 列表 0 与 consumption count 1 的不一致已经消失。正式 Router 的新观察同时确认 account identity、assignment count 0、旧 endpoint absent，以及原 run terminal/stopped、原输出已保留。退役证据的观察时刻为原日志 `2026-12-27T17:10:58.208827+00:00`；这是执行环境时间戳。

原 release effect 的 unknown 历史仍保留；退役是当前远端已不存在的正式结论，没有伪装成旧 release 调用成功，也没有新 unassign、旧科学任务重放、手工改账或放宽 inventory gate。原 result.json 23431 B / ee2bc6a1fffd2284e213dae87e01d7f83e65b496eb52893de3b5547a7c1fa7c5 与空 stdout/stderr 继续保存。

这闭合旧任务的资源占用不确定性。已经完成 source review 和原 272 输入打包的独立 v3 任务随后通过正常 plan 路由；其科学执行与结果验收单独记录。
