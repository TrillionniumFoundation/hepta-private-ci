# 隔离诊断资格 v3：OSError 子类分类

本版本保留已实际失败的 v2 全部 54 个文件，位于 prior_v2/，其原 Git 发布、原作业与失败字节均不改写。K03 原完整 RemoteError 已保存，11 行中前 10 行通过、K03 失败，31 条 RAW 连续。失败原值的 kind 是 unclassified，原固定期望 os_error 不降低。

唯一业务变更是普通与 sunfo Kaggle 两份同一分类函数的一条 fallback 表达式：已有名字类别优先；未列名但属于 OSError 的子类归 os_error；其他仍 unclassified。两副本同时改，维持原 AST 一致门。Colab 和 compute overlay 原字不变。26 用例、全部断言、64 正常 RAW 记录、异常前先保留的执行顺序与资源原界完全相同。

## 唯一实际入口（等待根发布后才可执行）

```text
/usr/bin/python3.14 -I -S -B /home/qian-qi/work/ndu-cloud-readiness-offline26-29c21622-20261226-v3/source/executor/execute_offline_once.py --source /home/qian-qi/work/ndu-cloud-readiness-offline26-29c21622-20261226-v3/source --publication /home/qian-qi/work/ndu-cloud-readiness-offline26-29c21622-20261226-v3/ROOT_ACTUAL_PUBLICATION.json --output /home/qian-qi/work/ndu-cloud-readiness-offline26-29c21622-20261226-v3/first_offline_qualification_v3
```

normal h key 为 ndu-cloud-readiness-offline26-29c21622-20261226-v3，90 秒/单 CPU/256 MiB/nice15；唯一 child 30 秒，CPU20/25 秒、AS192 MiB，原件输出1 MiB、ZIP4 MiB、完整源码2 MiB/128文件。所有 v2 原件保留，不能复用旧 key，也没有自动重试。

实际 publication schema 为 cloud-readiness-offline26.actual-publication.v3，包含 commit/tree/git_prefix/source_manifest_sha256/files；每个 files 项为 relative_path、git_path、bytes、sha256、git_blob_sha1，覆盖 SOURCE_MANIFEST 自身和全部 payload。Git 前缀为 experiments/multimodal_output_portfolio/cloud_readiness_20261226/failure_diagnostics_qualification_v3。由根真实发布并逐字回读后提供；本包不伪造该收据。

静态物化只允许在新的 v3 根复制已绑定原 v2 源、写新文件、AST/compile-only 和完整归档，不执行任何资格函数、不导入 provider，也不接触账号/凭据。当前 v3 仍未运行；真实失败由首次流程原样保留。normal 退出0、26/64完整通过、guard无阻断、完整归档均满足后，才可讨论独立新 release。它不会证明外部云服务已经恢复。
