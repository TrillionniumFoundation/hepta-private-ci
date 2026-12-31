# 同一笔库存工作从 CPU 到另一台主机和 Android

模型文件、应用来源与执行入口见 [桌面明细](joinrun_zh.md) 和 [只读计算](joinrun_sql_zh.md)。这次提供一份实际合成的 [完整样例](joinrun_example.json)，39,250 字节。它包括三份工作簿、HIA 调用记录和对应回执，原始字节包括末尾换行。仅用于隔离测试。会话编号仅标记这一次合成事务。再次运行生产者将产生新编号和工件摘要。

1. 桌面从 STAR 实物中选出 K 分区，HIA V9 实际修正 52 次，共 21,840 步。核对 26 个城市对应的六个区域。合成工作簿经历初始、入库、撤销三个版本。各版本重复投递一次。应用侧读九次、写三次，临时链接和工作目录在返回前撤回。[生产端](joinrun_cpu.json) 与另一个 Linux 主机上独立 Python 3.14.4 的 [接收端](joinrun_remote.json) 对同一笔原件复验一致，含 25 种拒绝。后者只持有接收器、固定词表包和原件。
2. 两台主机分别用 [SQLite 3.45.1](joinrun_sql_a.json) 与 [SQLite 3.46.1](joinrun_sql_b.json) 在内存中执行同一个查询，每处执行 9 个 SQL 拒绝和 1 个宿主字节拒绝。两侧正文、权重、每代行摘要、库存与原件均相符。三代合计 600、860、600。另一个城市分配可有相同总和，所以也要检查逐行对应关系。
3. [Android 试验](joinrun_android.json) 通过同一 SDK 37、x86_64 测试通道。先在其 Linux 宿主验算，再向唯一已连接的测试环境发送仅查询的 SQL。SQLite 3.50.6 在内存中返回 49 行共 265,892 字节，包括 109,836 字节的 K 权重和 7,293、7,382、7,364 字节的三份工作簿。返回值逐字节等于期望，两端新建临时目录均清理。Android 侧执行的是正例，负例由 Linux 宿主执行。工作簿 XML 由宿主解析，Android 进行 SQL 计算与字节回送。

```sh
sha256sum -c joinrun_live.sha256
A=2a0c84eed3c67d4944b90f107a1b280a7563f1e990562a07c0fbe11e91c07773
python3 -IB joinrun_receive.py --test "$A" < joinrun_example.json | cmp - joinrun_remote.json
python3 -IB joinrun_sql.py --local "$A" < joinrun_example.json
# Only for the already authorized isolated SDK 37 test endpoint
python3 -IB joinrun_phone.py --sdk37-test "$A" < joinrun_example.json
```

第二台主机的复验属于独立进程接收，不能证明独立所有者消费。端内没有启动手机 App，也没有读写个人业务、对真实库存下单或更改模型。此次跨机传递经由测试协调器，并未验证真实服务的实时原子提交。业务成功与此处按协议收到合成数据是两种判据，接收回执本身没有被当作知识正确性的标签。
