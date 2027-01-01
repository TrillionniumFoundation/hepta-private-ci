# Pocket4 单次只读 profile：完成观察，未授予模型准入

唯一事件 `wsp0b80-pocket72-readonly-profile-v1`，H job `1a29c7262e3-d253-8533`，已核原 durable succeeded/exit0、完整同步stdout与空stderr。此事件只读取固定源、包METADATA、原资源字段和锁metadata；0 Torch/NumPy/模型导入、0 forward、0 lease acquisition、0 broker操作、0生产写入。

Python3.14.4；torch2.13.0+rocm7.14.0、transformers5.20.2、NumPy2.4.1、safetensors0.8.0、tokenizers0.23.1的METADATA/version一致。三份Laya代码blob、五份选定runtime源及五份guard源匹配各自既有pin。没有读取643MB模型文件，没有观察实际GPU架构/loaded HIP，也不声称整个wheel逐字固定或当前服务PID已绑定。

该时点 MemAvailable=7,680,958,464 B，比原8GiB=8,589,934,592 B少908,976,128 B；full PSI avg10/avg60均0。manual HOLD未见、该inode未见flock、固定priority plan已过窗口。这些字段只是一组非原子观察，不能据此提前保留资源或推断后来准入；任何模型事件仍必须原门、原owner/锁与当时实际cgroup重新核验。

原程序共读348,437 B、22个regular file和3个proc文本；包目录计103项。终末打印前process CPU0.021084657s、main CPU0.002274073s、main wall0.007092267s、峰值RSS20,956KiB。计时是源码所声明的快照范围，另有postflush预算门和H原终态；H请求限额不当作已读kernel cgroup证明。

冻结协议SHA `fffe9a82a9d45a23b34428776449d59f2d4d75101ce8392ce07f07effbf7f5d6`；源码11,794 B / SHA `26d0568645867e7bf0a7fc9ddc10c798e5c786421e28c808b81b9dd8e0fbfa7d`；stdout5,446 B / SHA `e40369a486c2707a9f41aedbc8ab377ae9c120f7c8e3848be42e4c510b7381eb`。原请求、状态、读回、stdout/stderr及验证摘要完整保留。

原552 CPU/NOOP失败不改。原开发72的固定三行×两次完整前向仍是另一个待正式准入的事件，不把本metadata成功算作科学模型成功。Library总额已满，此小档案先Git/持久工作区保存，未重复上传或删除用户既有文件。
