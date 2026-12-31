# 最终 RAII 候选独立功能审阅

已审阅完整三文件补丁及其相对上一候选的增量，核对冻结来源 hash。成功取得 namespace lock 的下一条语句即构造私有 NamespaceLockGuardV2；其后打开 journal、权限与身份校验、写入及同步等可返回错误的路径均由该 guard 覆盖。没有再次等待重试或放宽错误判断。

Guard 持有 File 与获取时 PID，只有当前 PID 等于获取 PID 才显式 unlock；移入 authority 后保持相同生命周期。实际 fork 子进程析构不会显式解锁活着的父 owner。公开文档明确该 API 不提供 fork 后 serving 或所有权转移。

保留活 owner 互斥、保留同一 open-file-description alias 不续租、关闭旧 alias 不解锁新 owner 的控制。新增真实 0644 journal 拒绝与同一校验函数的构造前错误早退控制；移除 guard Drop 的负控真实失败。原截断/改字节 InvalidLog 判断保留，仅增加错误诊断。

原外部计数 checked_mul/checked_add 边界修复与 absent-parent 控制仍在，未改变持久化格式、journal 内容验证、生产资格或激活状态。本轮只核对功能和来源，没有分析密码学算法弱点。

Linux 是实际执行平台；Solaris alias 控制明确排除，非 Unix fork 入口为 NOT_RUN，不是跨平台通过。Drop 的 unlock 错误不传播，不能据此宣称所有系统调用故障下均有释放延迟上界。原始并行失败已确认锁获取阶段 errno 11，但没有识别具体持有 descriptor 的进程。

此前 b0/1c4 source/metadata 与 authority-Drop-only 候选及其测试均冻结保留，不能改记为本次最终 source 的测试。正式 source 的完整 crate 与源码门另存真实回执。
