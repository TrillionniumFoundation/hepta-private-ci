# Twig transformer 原公开轨迹重建：资源 v2 独立静审

已完整只读 wrapper、bootstrap、冻结协议、原 replay.main 与原 editor.apply 的重 plan 调用。未导入或执行任何目标模块、云任务、构造器、优化器或模型。

结论：对本次明确的权重构造/原 artifact hash 重建范围，未发现执行前阻断。v1 原稿保留；v2 的改变集中于输出预扣、原字归档与终末观测。独立 AST 比对表明 main 的整个科学 try body、verify_inputs、sparse_roundtrip 与 v1 相同。

46 次原 compile_edit 各产生一次初始 plan 和一次 apply 内部重 plan，故92次物理plan；46次apply。compile内部两次bank加51次轨迹bank为143，最终sparse读回另一次bank单列。全部51个既有artifact SHA是硬门，兼容Python/NumPy范围不是已测试所有版本的声明。u32原字稀疏回建保留正零/负零且再次核最终artifact身份，未把浮点近似等价代替逐字身份。

输出修订闭合先前两点：save与增量log在write前按单写者输出目录累计预扣1.5MiB；manifest自身同样被预扣；ZIP_STORED先在内存形成，核≤2MiB每文件以及logical+ZIP≤3MiB后才发布。archive经save执行flush/fsync和原字读回，随后fsync输出目录和archive父目录。终末stdout记录after-archive-fsync的CPU以及main/跨bootstrap wall，并显式flush。此目录是本任务专用单写者，若并发他人写入或非隔离目录则不能援用此总量合同。

同PID os.execv保留CPU175软/180硬、AS1GiB、1 CPU affinity、nice15及预声明单线程变量。210秒计时延续bootstrap已保存的进入时点，直到归档/终末输出仍保持生效；正式240秒为外层。AS上限是进程地址空间上限，不能改称cgroup/RSS上限。资源字段是明确时点观测，不冒称包括进程退出后所有成本。

完成须同时满足原科学门、正式durable terminal exit0，以及完整archive fetch/SHA核验；单独内层RESULT.status或H路由控制exit0不足。拒绝、资源错误、部分构造和未知任务均保留，不自动重试/改账户/改黄金hash。首次qiqian固定路由须由新正式plan重新绑定当时registry/profile和ready/no-blockers；其他账号历史成功或active0不能关闭费用原UNKNOWN。

本静审没有真实科学运行，亦不证明Go推理语义、游戏收益、LLM自主权重质量或BP对比。精确文件pins另存 TWIG_TRANSFORMER_V2_SOURCE_PINS.json。
