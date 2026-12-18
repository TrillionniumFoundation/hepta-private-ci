# 等步长递归 NDU 对照：实际完成

唯一实际任务：mac `1a286f6fe48-774e-3f9f`，正常终态 exit0。
原请求 digest `69aae500a06e0d0997d90420579f68308c68413e6be7eb7987fd2332bdb0eecc`。
已冻结源码与实际输入位于同级上游；未重跑原五组实验、未搜索学习率、未训练模型。

## 结果

三组均通过：原结果准入、原概率空间相同 L2 位移对照、新声明共享参数类对照。
原正确更新保持不变；仅把遗漏递归乘子的方向缩放到与它同长度。
精确二次域算术证明正确更新的 gain 高于同长度遗漏方向，差约
`2.0764846524e-7`，已证明的严格正下界约 `2.2875541721e-8`。
两者各自 gain 约 `9.5308075425e-5` 与 `9.5100426960e-5`。

原实验采用相同学习率、不同实际位移，遗漏方向的 gain 约
`1.4022192912e-4`，仍大于原正确方向；这个原负面对照保留。
相同步长澄清方向比较，并未推翻旧结果。

另外，预先声明的共享参数一维类中，正确方向 gain 约
`+2.0888684079e-7`，遗漏方向约 `-2.0873219467e-7`；
两者在原概率空间中的 L2 位移相同。
这个共享类是由已知精确梯度构造的检验，不是当前大模型的实训成功。
所有严格符号来自原 rational / Q(sqrt(s)) 输出，本文近似数仅作阅读展示。

## 资源和执行

实际父进程约 0.129655 秒，子进程观测约 0.116884 秒、CPU0.107968 秒；
父子观测峰值之和43,466,752 B，进程组已退出。
原 outer15 / parent10 / child5 / child CPU6 / cleanup2 秒及总输入输出2 MiB未扩大。
Mac没有伪造 Linux RLIMIT_AS/affinity保证；完整实际receipt保留平台差异。
accepted=false，adopted=false，model_training=false。

## 原件范围与回收方式

15 个 producer 文件全部以原 Git blob身份归档：verification、runner receipt、
artifact inventory、实际child-start、两段child日志及9份source_snapshot。
四个结果/receipt和两段日志从实际 run_01 完整读取，原字节直接建 blob；
9份source_snapshot复用此前已完整读过的同字节源对象，
逐件与实际runner inventory的bytes/SHA256/Git blob和执行前后source身份一致。
没有把一次未返回的大批量snapshot读取当作成功，也没有为同内容重新运行程序。
这种source恢复保持逐字相同，但不冒称重新通过H读取过9个post-run路径。

完整输入248,362 B，producer输出278,021 B，总计526,383 B。
三个正常H launch/status/logs保留原文本，尤其u64 fingerprint及资源整数不经JS Number重写。
`rounded_display.json`是事后展示字段求值，不参与任何通过判断，不替代精确原输出。
