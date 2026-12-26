# 原运行后续观察

2026-12-24 12:05 UTC整理：Actions run 51529838132 的完整第一页 per_page=100 返回39/39个job，22 success、6 cancelled、5 in_progress、3 queued、3 skipped。Windows Bazel四个分片均成功，manifest/format/shear亦成功；新出现的benchmark和Windows汇总仍queued。该观察不代表全平台完成，也未从job总体成功推断六项锁测试的逐名称结果。期间没有取消或rerun。

正式V4原job1a2a6aec3fa-d253-18d85以exit1结束，未超时或取消，原完整持久stdout/stderr均零字节。root读回原request/start/exit/witness后将实际终态绑定到预先冻结的V2工程collector；collector job1a2a7eed215-d253-1bdd6当时running。此处尚未读取或判定科学结果；工程收档成功也不会改写原研究失败。

CI预算候选与独立补记位于 platform_snapshot_v19/ci_budget_followup_v1，尚未应用到当前平台运行分支。原三行最小变更只统一各hash shard的有限job预算，保留测试集、feature、重试和单测试期限。
