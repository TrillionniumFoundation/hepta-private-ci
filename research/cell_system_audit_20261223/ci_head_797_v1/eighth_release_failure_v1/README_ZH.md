# 当前 7974473 第八个 release 失败的原始记录

这是已发布七份失败日志的增补，未改写旧归档。18:01:23 UTC 原始快照显示 62 个检查，其中 8 个 failure；本目录新增的 job 158800321561 为 ptrcomp-sandbox aarch64 GNU。完整日志将失败定位到 V8 repository mapping/download_and_extract 调用时的 BuildBuddy capabilities UNAVAILABLE，最终 exit 37，尚未到目标编译。

这条因果定位仅适用于这一个原始 job；先前七个 job 已分别核查并保存在 ci_head_797_v1。未完成、取消项和旧 Windows 失败保持各自状态，没有根据共同名字推定同因，也没有改 RBE 设置或重跑 CI。完整 check snapshot、原日志和独立分类一并保存。
