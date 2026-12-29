# 多目标初态候选的紧凑 ROG owner（SOURCE_ONLY，未派）

科学源唯一绑定 `766a6488a0e6fec82a02c8eaf64cdf1cd6981284`，370818 B / SHA256 `8e22f4a3cdf92830e1b56b39ec3998f4ab15ae914366fbdf45f237d6649677ab`。11 源、固定 12 cases、12 candidate solves、8 SLSQP、68 阈值方法尝试及所有容差保持不变。

owner 从已审/已执行的 H5 补充 owner `df6425d9ff7762c16ad82a64ff589a62d7c3b48b` 派生。只改新目录/schema、包成员与 freeze 字段、12 项源身份数量、固定 29 输出 allowlist、入口模块及与这次菜单相符的保存结果核对。原 before、完整 patch 和逐函数继承检查随包。新 owner 没有再次调用原 one-hot、旧 80-case 或 H5 入口。

新目录与 idempotency key 都是 `ndu-multitarget-initial-afw-282018-v1`。原源包作为精确 stdin，帽 1 MiB；每个包成员先核 size/SHA，再 create-only 写 11 源与 source freeze，完整读回并记录 9 字段物理 metadata。读取原解释器完整字节并保留前后身份。准备期不导入候选或参考；无模型、安装、网络获取或旧目录写入。

一次 fresh child 使用 `/usr/bin/python3.14 -I -B`，显式核 Python3.14.4 / NumPy2.3.5 / SciPy1.16.3，线程环境均 1。只有一次 `Popen`、一次 `runpy.run_module(multitarget_control.qualify)`；没有外部重试。科学 main 的 480 秒从其 started 开始，前导导入由父 H600 覆盖。

预算沿原 owner：H600 秒、CPU100%、2GiB、nice15；准备绝对45秒；child 观察截至 min(parent535秒, child_started+490秒)；归档绝对570秒，receipt绝对590秒。观察到期且 child 未结束，先保留 `CHILD_UNFINISHED`，父继续监督至原 child 终态或原 H600 硬帽，不能提前退出遗留进程。继承 H 进程组、不发 kill、不刷新截止。

科学输出仍由源码限单文件16MiB、累计96MiB。父自身读640MiB/写192MiB、压缩归档128MiB、解压上界128MiB。子 stdout/stderr 各1MiB是终态完整读取帽，没有截断为成功的路径；子写量以终态物理文件计，父 `own_write_bytes` 不虚计为子输出量。

成功正常收取29个科学 JSON、3个子日志、源包原文和 source freeze，共34必需成员；仅观察超时前缀1件可选。再加 ARTIFACT_INDEX，总归档至多36件。所有已出现的失败文件也按同一允许列表保存，缺项明确记录，不补造。固定目录出现未声明文件则失败，不悄悄省略。

完整源码及 freeze12件、launcher、解释器都作终态前后身份核对。归档是单 gzip 成员、固定 tar allowlist、每件 size/SHA/完整字节回读；CRC/尾部/整包/全部成员核对后才称 capture_complete。outer complete 还要求原 child、科学 RESULT 和本次语义门全部通过；capture 完成与科学通过分开。

Root 是唯一 dispatch owner。该包现在 H=0、import/scientific entry=0、普通 refs=0。实际开始前需 Root 全文审 exact request。结束后只读回收 OUTER_RESULT、ARTIFACT_INDEX 与 `artifacts/MULTITARGET_INITIAL_COMPLETE.tar.gz`，保留原 request/start/status/双流/metadata/version；不能由 transport 重试引入第二科学入口。
