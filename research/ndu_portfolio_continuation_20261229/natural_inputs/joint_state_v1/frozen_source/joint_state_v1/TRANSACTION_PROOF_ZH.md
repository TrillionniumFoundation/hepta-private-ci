# 联合状态协议的不变量

以SQLite事务提供全有或全无、隔离读写及成功COMMIT的持久性为前提，结论适用于冻结源码和可信调用方。实际文件系统断电语义不由前提陈述自动取得，资格使用OS退出验证部分窗口。

**预算。** admit_batch在一个写事务内计算所有cost的扣减，并把操作数增加成员数。任一检查失败使事务回滚；剩余余额为初值减去全部已准入cost之和且非负。完成、失败、输出读取/确认和恢复都不退资源。

**共同提交。** batch保存完整有序tickets。complete_batch先验证整个集合及每个pending、前驱revision、state digest和payload完整性；新的payload、frontier、outbox和结果在同一事务中写入，存储净差统一检查。失败或中途退出不产生部分完成；成功后所有成员结果同时存在。后续合法batch可更新其中部分模型与coordinator，不要求不同模型永久具有相同revision。

**旧worker隔离。** batch必有coordinator，准入将其从active改为pending，因此同一run不能同时准入另一batch。整体恢复先验证全部注册成员和实际snapshot，有pending/failed或coordinator关闭则拒绝；全部验证通过后在一个事务中增加所有epoch。旧frontier不再匹配，验证失败则任何epoch都不动。首次准入后trigger冻结成员集合。

**存储。** retained等于全部最新snapshot与未确认outbox的字节数。共同完成的净差为Σ(new_snapshot−old_snapshot+new_emission)，一个成员释放的空间可补偿另一个增长。统一检查/调整和实际行更新属于同一事务，失败不留下部分计数或字节。确认只释放outbox存储，不释放计算预算；物理SQLite文件大小不等于retained。

**调用约束。** owner验证不透明字节完整性，不解释控制器语义。adapter须给出同一真实模型步与对应控制迁移，在准入后计算、共同提交成功后才暴露输出。此时才能把数据库不变量提升为控制一致性。提交结果未知须查询原batch/operation并冻结本地执行，禁止再次神经计算。标准库夹具本身不证明该真实adapter整合。
