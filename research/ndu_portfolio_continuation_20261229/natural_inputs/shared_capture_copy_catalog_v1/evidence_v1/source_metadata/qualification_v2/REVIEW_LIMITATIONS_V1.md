# Copy15 V2 审阅范围限定 V1

本文件是独立、非执行的审阅说明，不进入科学 source freeze，不修改候选、协议、阈值、预算或调用数。它绑定 SOURCE_FREEZE_V2.json（49,816 B，SHA256 57eb3ed6941be25031cd1b05297313d66882bfb1d11f814bc793f73dc902debe）与 QUALIFICATION_CANDIDATE_V2.json（30,411 B，SHA256 350ec5232fecd0dc03ae250b54190e2ba16420c91e81da877f45afb5a13fe83f）。V1 原件及 BLOCKED_R1 审阅保持原样；V2 只修复空 actions 的管理动作选择。

## L01：恢复计时范围

恢复路径最终 RESULT 的 host_whole_case_seconds 属于最后 fresh close 片段，partial_resume=true；它不是三进程整条恢复路径墙钟。完整恢复应分别读取 crash、resume_cleanup、resume_close 三份实际 child receipt。三个 child 时长的和仍不包含父进程准备 fixture、复制资产和协调开销；整次运行时间以 main entry 与真实科学树运输回执为准。V2 candidate/revision 已记录这一限定。

## L02：次要异常持久化范围

V1 协议第 8 节泛称 cleanup/log 失败只附 secondary，范围过宽。q_child、q_cases、q_fault、q_outputs 的简单 finally 在已存在 primary 异常时保留原 primary，不保证每个 hook 移除、flush、fsync、close 或其他清理次要异常都被逐项持久记录。内存中的 retention_error 也不能当作已经落盘的证据。

q_processes.launch 对它所负责的进程终止、等待与日志保留操作逐项收集并记录 retention_errors；这项较强承诺只覆盖该函数已实现的路径，不能外推到所有 simple finally。没有 primary 时，清理失败仍可能成为向外传播的错误。本说明不把 hard kill、无法写盘或任意清理故障称为完整可恢复取证。

ROOT gate、后续运输和出版说明应继承上述范围。该限定不是新的执行失败，也不改变 R1 是本轮唯一确定源码执行阻断的结论。没有新增模型、native、Decimal、科学资格或训练调用。

## 已有独立审阅

V1 独审：general_solver_reviews_v1/shared_capture_copy_catalog_qualification_source_v1/INDEPENDENT_SOURCE_REVIEW_V1.json，9,879 B，SHA256 2360ef79b50b7d82eebf226e0d0e1d28946e61c135454b8f3c691d92405f8fa8。

V2 差异审阅：general_solver_reviews_v1/shared_capture_copy_catalog_qualification_source_v2/DELTA_REVIEW_V2.json，4,558 B，SHA256 2f574076582753fc71fe7aa28201ad829567afc3d6118489bc49056a04538a4e。
