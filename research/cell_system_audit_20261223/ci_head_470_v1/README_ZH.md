# 470 原始 CI 失败及状态记录

固定产品头47067a56e3dfdb2196e694e8fbbd7bf5037cd43c，原工作流51404265285（.github/workflows/v8-canary.yml）。

18:45:27 UTC 原61项状态为21 success、4 skipped、8 failure、1 neutral、17 in_progress、10 queued。8项失败各自原完整日志已经取回，均在v8+外部仓库download_and_extract阶段报RemoteExecutionCapabilitiesException / grpc UNAVAILABLE，exit37；尚未进入目标编译。此观察不诊断服务端认证根因，不将其它取消/未完成项归入相同原因。

原日志、完整61项API快照、逐job分类、两批留存回执与封包脚本/输入全部保存在CI_HEAD_470_RAW_V1.tar.gz：154299字节、16成员，SHA256 901fdc93def3c886a9cfe7ee80997689b04dc48deb56cab2714575f1d74cb429。封包核对了每项原文件身份、8个job对应的470失败check，以及原诊断文本；它不重新构建或重跑CI。

19:14:54 UTC 的后续状态为62项：26 success、4 skipped、8 failure、10 cancelled、1 neutral、13 in_progress；失败仍是同8个job。旁附该响应的必要字段子集，省去重复app权限元数据。没有全绿、合并或Windows原因结论。

本片仅保存原证据。未修改远端服务配置、认证路由、测试范围或发布目标，也没有自动重试失败工作流。
