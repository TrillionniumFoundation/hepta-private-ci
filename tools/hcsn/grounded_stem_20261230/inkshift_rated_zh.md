# 两种手写变换在新库上未带来联合增益

[88a9818a 锁定方案](inkshift_protocol_zh.md)，[8507d4dc 封存](inkshift_seal.json)两库全部四档预测，回读后才打开评分。桌面通道间歇断开，切换至第二台 Linux 主机。Python 3.14.4，NumPy 2.3.5，单线程。V8 和 Python 独立生成的 Semeion 与 USPS 盲输入摘要各自一致。实际 HIA 完成 6,372 与 8,028 次排序，无拒绝陷阱。输入的 Git 对象与校准模板按原摘要固定。没有 GPU 和反向传播，也没有把手工图像变换算作 STAR 权重。

**预设新库指标失败。** USPS 的 joint 相对 base 少 41 项，改对 106，改错 147。旧 Semeion 反而多 71。两项交互差在新旧库分别为 −10 和 −19。USPS 单用形态多 2，不用这个事后最优项代替联合。门控后的 joint 在 USPS 少错 31 项，同时比 base 多拒 150，少完成 119 项正确判断。

|库|模式|变换|正确|错误|拒绝|相对基础改对|相对基础损失正确|
|---|---|---|---:|---:|---:|---:|---:|
|sem|always|base|1096|497|0|0|0|
|sem|always|align|1206|387|0|187|77|
|sem|always|morph|1076|517|0|30|50|
|sem|always|joint|1167|426|0|173|102|
|sem|selective|base|921|200|472|0|0|
|sem|selective|align|1022|189|382|193|92|
|sem|selective|morph|874|179|540|30|77|
|sem|selective|joint|956|166|471|164|129|
|usps|always|base|1518|489|0|0|0|
|usps|always|align|1485|522|0|107|140|
|usps|always|morph|1520|487|0|49|47|
|usps|always|joint|1477|530|0|106|147|
|usps|selective|base|1358|242|407|0|0|
|usps|selective|align|1321|252|434|119|156|
|usps|selective|morph|1324|225|458|37|71|
|usps|selective|joint|1239|211|557|98|217|

sem 是旧库 1,593 张。usps 是新库 2,007 张。always 要求全量输出，selective 采用预定义拒绝规则。所有比较保留相同分母。每档的混淆表、改对改错和拒绝编号见[评分记录](inkshift_rated.json)。这里只测手写数字，不能替代多模态交付。
