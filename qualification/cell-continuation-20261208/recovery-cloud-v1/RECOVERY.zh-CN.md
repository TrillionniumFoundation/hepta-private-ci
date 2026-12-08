# 中断后的恢复边界

2026-12-07 约11:09–18:28 UTC 的工作，和 2026-12-08 05:56 UTC 起恢复后的工作分开记录。中间约11小时未执行研究，不能计入连续工作时长。没有建立小时自动续研任务。

工作区维护清除了原 scratch checkout；原 Git v1/v2/v3、Desktop/ROG 的 durable jobs 和部分原始归档仍存在。新工作树保留 v3 原 commit/tree，并按缺失文件的原 Git blob 恢复；没有新造替代 v3 root。

- 根分支恢复了原 prospective SDK 三文件，SHA与94文件原manifest吻合；没有重跑原抽签或真实程序。
- paired IPS 是明确的新源码阶段；旧本地源码和数学审计归档未找回，不能以重建文件替代旧原件。
- 完整 checkpoint 53d73457b8365511452e2a642221e3b2f474a452606572d35dd64203244c5f99 从原 Git blob 恢复，231929 bytes；四个核心记忆源码未改。
- 本目录保存原 Colab/Kaggle 请求的最新只读回执。provider 新提交为0，独立科学样本为0。

云端原请求当前仍不具备可用新结果：Colab ALLOCATION_NOT_OBSERVED_NO_RESUBMIT，allocation_unknown、原分配尝试1、kernel提交0、未拥有runtime；memory_v2和checker_v2返回kernels.get的403；source_memory读取遇到TRANSPORT_ERROR。这些错误不证明原提交未发生，也不授权更换账号或再次提交相同实验。原确认队列继续UNKNOWN；本地不生成其保留任务域/种子。

原 H 进程读取回执、实际 stdout、完整原 launch 参数均保存在各 JSON。接续时只回读原 request/operation，不用新的请求ID制造重复执行。
