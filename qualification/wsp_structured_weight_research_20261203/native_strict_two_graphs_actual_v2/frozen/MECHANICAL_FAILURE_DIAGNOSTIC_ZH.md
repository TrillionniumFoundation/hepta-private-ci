# 第一轮 strict 资格的执行器失败及机械续接

原唯一 job `1a23aaf8c43-e37d-2f91` 明确 exit1，RESULT SHA `a574dd2b596c62ad9767be1ffeb0389ef9d4bf9d2491eab6e6d1c85b9c06c131`。六项 native admission 拒绝按预注册理由通过；随后首个科学请求在 `Popen` 构造中得到 `SubprocessError("Exception occurred in preexec_fn.")`，原生 stdout/stderr 为空，第二图没有调度。原 owner 完整保留 FAILED_OR_EXECUTION_UNCONFIRMED、cost_partial=true 和 cleanup_incomplete=true，观测成本 .124095 CPU/.14195791399106383 墙秒；这些字段不被后续诊断重写。

机械原因是 owner 已把自身 RLIMIT_CPU soft/hard 都降为22，随后 child preexec 原样尝试设置25/25。Linux 继承的hard22禁止该子进程提高到25，所以异常发生在应用程序 exec 之前。预拒绝控制的child上限是2，因而可以完成。没有观察到任何新候选质量、规划结果或收益。

与实际解释器绑定的 `/usr/lib/python3.14/subprocess.py` 全90732字节 SHA `6628ffdd65c093a6c08cae01ffe82877d3ced515aac9e7be0cff16512c30a7d9` 已读相关完整块并保留原件。该文件1939–1959行先等待exec错误管道，并在收到错误后 `waitpid(self.pid,0)` 再处理异常；1961–1993行才构造并raise子异常。因 `Popen` 构造尚未成功赋值给owner的proc，owner自己的保守记录没有pid/returncode，不能把这一字段直接解释为操作系统中实际留下了未回收进程。这个源码说明与最终children=[]一起澄清旧失败范围；它不伪造原本缺失的native工作报告或把原receipt改成PASS。

根授权的一次纯资源继承探针 `1a23ab41364-e37d-2fe7` 已exit0。完全相同的Python3.14.4，父(soft22,hard25)/AS2GiB；唯一child执行Python读取自身limits后退出，实际得到CPU25/25、AS768MiB、FS16MiB、NOFILE64、CORE0；reaped=true，无残留，.034592 combined CPU/.02724792482331395墙秒。没有读模型、图或执行NN/DP/QR。完整RESULT SHA `ec55eed8dffa205fabce776384c907ed0170ac3f2436e3a182aa94956ae7ba38`。

拟议v2仅把owner父进程hard22改成25，soft仍22，成功验收仍owner20/combined65/主墙100，原child25与全部数学、输入、native/checker/source、阈值不变。已知的父硬限制变化明确登记，不能称原hard22不变。每个版本及准备/探针成本分别保留；没有自动重试旧ID。新科学执行仍等待根审阅具体delta和协议后，采用一个新的明确机械续接版本。
