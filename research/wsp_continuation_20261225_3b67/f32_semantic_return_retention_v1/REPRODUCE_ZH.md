# 固定首资格执行说明

本候选尚未执行。root 完整发布后，以实际 freeze commit 和 EXECUTOR_MANIFEST 的 SHA 运行 execution/execute_once.py；新输出目录必须不存在。执行器先核自身、计划及完整 source manifest，再把原字复制进输出目录，只执行 QUALIFY.py 一次。

调用形式：

```text
/usr/bin/python3 -I -S execution/execute_once.py --executor-manifest <固定SHA> --commit <实际Git冻结commit> --output <新的绝对输出目录>
```

环境固定 rog 的 CPython3.14.4、/usr/bin/python3，外层 h 进程 nice15、60秒正常 supervisor 上限。子进程独立进程组；CPU soft10/hard12秒、AS256MiB、FSIZE1MiB、NOFILE64、CORE0、单CPU affinity；四个线程变量均1、禁止pycache。

从父进程首次 monotonic 采样计30秒 admission/wait deadline；source复制、日志I/O后，Popen紧前计算剩余量，拒绝过期。子 wait最多20秒且不超过剩余量。失败保留原异常及全部原件；已启动子进程至多一次SIGKILL及5秒终态等待，不重试。父I/O、调度、清理和归档不是硬实时30秒证明，不把deadline accounting当成所有系统停顿下的绝对上界。

源快照、STDOUT/STDERR原字、各case前置/返回后断言前记录、失败前缀、EXECUTION及FILE_MANIFEST全部封存。原件ZIP上限4MiB，超限仍保留原ZIP并报告transport失败，不缩包或重跑。TRANSPORT_RECEIPT在ZIP建立后产生，作为旁置收据，不冒充ZIP成员。终态未知时只能称已观察前缀，不能声称子进程已停止或原件全集不再变化。

这是新12纯夹具的首运行，不执行原12 loop tests、144 head、旧72回放、模型、Torch、NumPy或HIA。首次任何失败先交root审，不自动补跑或修改门。源资格只证明标准库保全次序与故障路径；原真实模型结果继续绑定旧源。未来实际模型调用需另冻结新helper/source身份及新增artifact布局，本片未授权它。
