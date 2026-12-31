# 消费入口资格证据

此目录保留一次已执行的原资格证据。入口位于上一层 consume_saved_history.py，原 history_readout.py 和 BINDING_V1.json 字节不变。原执行根为 /tmp/a053-owner-restored/readonly-history-consumer-v1；计划的绝对路径、输入SHA与TERMINAL保留原字节，不把发布路径冒充原执行位置。

三个资格脚本是原源码快照，依赖冻结包的目录结构与31项受保护文件。这里的发布选择不是可自动重放的完整目录。完整原件见 SOURCE_ARTIFACTS.json 的固定完整证据包；不得改写原计划来伪装新运行。

consumption.json.gz 是完整原消费报告的确定性无损压缩副本，mtime=0、compresslevel=9。SOURCE_ARTIFACTS.json 同时绑定压缩前后SHA。原TERMINAL仍引用未经压缩的 consumption.json，其原输出pin未变。

三阶段完整TERMINAL、stdout/stderr、STARTED、DISPATCH_INTENT和PLAN副本，以及控制和独立验收的完整RESULTS都保留。五个错误输入fixture和sentinel的原身体保存在完整Library包，Git中保留原pin及结果，不将缺省正文声称为已纳入Git。

固定八软件控制、一次1536旧行数值消费和独立验收通过。没有新seed、训练、准确率选择、Owner/Stem或自动adopt；原130修复、16损失保留。只读入口通过不等于普通Owner消费者已接入。

新源码的实际just fmt及研究分支发布由合并协调者完成；本包不自行写分支。原V35/V36格式化不覆盖这些新源码。
