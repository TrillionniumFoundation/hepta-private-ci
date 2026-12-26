# 五端压缩检查点使本地读写减少 89.59%

同一批五台设备、30 次作业，重新执行 [计划](CHECKPOINT_PLAN.md)。按原次序转发每条应用消息。实验结束前五端各自清理专用临时目录。另十次目录准备与检查不计入六轮时间。

|计量|完整历史投送|只传当轮，JSON 落盘|当轮投送，整数落盘|
|---|---:|---:|---:|
|应用字节，含返回换行|67,365|3,890|3,890|
|新测量字段及封装|0|0|330|
|统计检查点读写|0|77,074|8,020|
|单个最大检查点|0|2,531|244|
|按字节一比一合计|67,365|80,964|12,240|
|控制端六轮秒|148.799|207.535|92.256|

[五端回执长度](sizes.json)由每个进程实际读入和写入的字节数给出。每次运行沿用[之前的输入和输出](exchange.json)，另加读取与写入两个整数。控制端逐条确认主体一致，合计省下 55,125 个一比一计价字节，较初始值降 81.83%。若给通信与本地读写分别定价，改动后合计更便宜的条件为每个通信字节的价格超过每个本地字节价格的 8,020/63,145 倍。忽略编解码、目录标记、底层传输、程序投送、文件系统分配和调度。六轮时间只是一条运行记录，运行顺序未交错，不能把时间差归因于压缩。

[核验](measure.py)逐项从原始应用消息重新生成所有状态。每台五个检查点均依次为 50、104、182、244、222 字节。最终检查点使用四份记录，排除指定成员。公开版按分隔符二分搜索，独立版末两分隔符以整数平方根恢复。25 个检查点合计 1,025 个计数槽，包括重存的历史。每个槽位的还原值与原始输入一致，混合进位数据逐字节相同。这里没有给早停策略可达子集的最短编码证明。第三种表示仍是中转协作，服务收益和失准反例同[首次五机实验](../README.md)。

固定 [Chain 版本](https://github.com/TrillionniumFoundation/Trillionnium-Chain/commit/09c8660e25e6e230fe9209a70510790b61757b57)，在 research/cell_utility 下执行。

~~~sh
m=budget159.service.collect.paired.devices.stream
export PYTHONPATH="$CHAIN/qualification/trajectory-useful-learning:$PYTHONPATH"
python -B -m "$m.measure" | cmp - budget159/service/collect/paired/devices/stream/compact.json
python -B -m unittest "$m.test_checkpoint" "$m.test_measure"
~~~
