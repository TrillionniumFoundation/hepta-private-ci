# 固定保存数据提取的资源界

本包沿用原3c6d独立reader的全档和typed检查，不只读取一份RESULT。实际输入只有固定87,029,385字节J-priority ZIP及其固定小型来源文件。没有新的生成、hard评分、native或严格区间调用。

## 输入和活跃内存

原Archive限制256MiB、20,000成员、单成员32MiB，并核whole SHA、全部成员SHA/CRC/EOF。原CAS一次解压不超过16MiB，LRU96MiB；单逻辑图的ordinary node不超过2MiB，独立array/bytes不超过32MiB，外部stencil另沿原128MiB节点门。值缓存最多六图。这些是分项界，不声称其和就是RSS；进程AS3GiB仍是硬门，normal cgroup4GiB是外层门。

mapper没有大模型owner或新数组。新增完整literal最多4MiB、source map最多1MiB；两者必须全部编码成功后按原Writer门保存。源包展开不超过2MiB、成员不超过128的安装门保持，不依赖压缩率决定运行保全上限。

## 工作和关闭

工作1500秒，关闭最多180秒，总绝对1680秒；work handler先武装关闭deadline再抛出。deadline不因后续finally重新开始。到期不可捕获退出，最后stdout flush仍在该deadline内。CPU软1200/硬1440秒，正常外层1800秒，单核、nice15。任何限额触发只保证之前已fsync前缀，不能承诺完整ZIP或receipt。

## 输出

沿原Writer累计128MiB、8192文件、单文件32MiB，不增加原门。新增保存为两个baseline原件、完整trial literal、完整来源map、root review草稿，以及独立source before/after四件。STORED archive最多129MiB，成功必须核完整EOF/CRC/SHA，不以预计压缩比保证大小。启动需512MiB可用磁盘；输出目录create-only，原ZIP只读。

旧完整reader的graph_checks、CAS/ACK关系与native39原回调照常保存；不删除报告换取此预算。若原报告加新增文件超限，结论是本次提取失败，不能裁剪、覆盖原档或自动重试。源码/AST核验不证明实际墙时或内存足够。

后继三个corner的138记录/角、数学600+120秒及320MiB记录预算属于另一个已冻结数学包，在本提取中没有消费或预先取得资格。
