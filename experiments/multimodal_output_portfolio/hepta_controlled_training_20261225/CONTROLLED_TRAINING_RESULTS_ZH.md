# 16组真实控制训练与强静态验证

按照冻结提交 `f746b1f8ebd576985ffcb6067c7c1da3f47a78a1`，2个seed各运行joint及7个独立静态训练，共16模型，每个240步。32个120步段全部完成，未失败；第二段保留第一段的完整参数、Adam m/v、global step、归一化与历史。资源执行另在 `190da4900896b9f96ccc64e7d6b053acda12a931` 预先记录，本轮实际使用同一local CPU环境。

**两个seed都选中了静态输出；动态控制没有胜过完整静态候选集合。** 结果属于已经参与方法开发的256行validation，不是未触及数据的泛化结论。confirmation未执行。

## 验证结果

每个seed按预定顺序比较58候选：joint模型的7个固定路径、完整采样策略律和greedy策略，以及7个独立静态训练模型的各7条固定路径。每个终端图像均实际PNG往返，ten-token law精确积分；采样执行只验证路径、输出与费用，不用一次随机样本选赢家。

| seed | 候选 | root CE eta4 | 平均费用 | 是否选择 |
|---|---|---:|---:|---|
|17|joint模型，固定Emit|0.6372827925500755|3|否|
|17|joint模型，完整采样策略|0.6380623465995750|6.585232714626693|否|
|17|joint模型，greedy策略|0.6378849422993842|6.5234375|否|
|17|独立static_Emit模型，固定Emit|0.6825791330877564|3|是|
|71|joint模型，固定Emit|0.6280863306625306|3|否|
|71|joint模型，完整采样策略|0.6274867653951025|4.358318960787079|否|
|71|joint模型，greedy策略|0.6275863306625307|4|否|
|71|独立static_AA模型，固定Emit|0.6595781868312471|3|是|

seed17的采样策略超过同一个joint模型的Emit约0.000779554，但落后独立静态赢家约0.044516786。seed71的采样策略低于自身Emit约0.000599565，也低于全静态赢家约0.032091421。因此只使用joint内部的固定路径作基线会遗漏明显更强的独立训练模型。不同seed的方向差异和所有未选候选都保留。

seed71的赢家是在AA路径上训练、在Emit路径上验证表现最佳的模型；这是冻结规则准许的跨固定路径评估，不能把它误记成独立Emit训练。选中集合包含所有静态候选，故selected-vs-best-static的验证增益均为0；这个包含关系不会自动传递为新数据上的非负增益。

两次58候选使用的是同一组256个validation输入，不能作为512个独立样本。逐候选完整数值见 [seed17/selection.json](results/trained_v1/seed17/selection.json) 和 [seed71/selection.json](results/trained_v1/seed71/selection.json)。短表的原数值摘录见 [KEY_COMPARISONS.json](results/trained_v1/KEY_COMPARISONS.json)。

## 完整费用与原始记录

| 口径 | 实际值 |
|---|---:|
| 已完成模型/段 |16/32|
| 每模型更新 |240|
| 训练context访问次数 |1,966,080|
| 训练QVI tick-examples |62,914,560|
| 16个优化器累计计时 |1,522.4022874129823 s|
| 科学子进程累计墙钟 |1,533.4083079059874 s|
| 有限并发cohort墙钟 |782.72708 s|
| seed17验证内部计时 |8.159825145001378 s|
| seed71验证内部计时 |7.321495026000775 s|

这些口径不同，不能相加或相互代替。当前Python3.12/NumPy2.3.5的local环境不同于此前Colab环境，所以较短墙钟本身不是算法加速证据。所有候选的训练和搜索成本都保留，未只统计最终赢家。抽象在线费用3/19/35或4/21/38不是测量的MAC、FLOPs或延迟。

完整原ZIP为34,627,346 bytes，SHA-256 `71d4582f2204c8ac9a5844dc97d66806071f7b3d857e7ceb820934fb1e430e19`，605个payload加manifest共606项，保存于Library。包含32个原段ZIP、16个checkpoint、完整Adam/history、所有law和PNG以及日志/运行回执。Git保留全部16个原checkpoint字节、32个summary、原/发布相对路径manifest、两份selection及 [ORIGINAL_ARCHIVE.json](results/trained_v1/ORIGINAL_ARCHIVE.json)。发布manifest只调整文件所在相对路径，未修改原checkpoint、summary或selection；原manifest另行保留。

## 对下一轮方法的作用

该结果闭合了“没有分别训练强静态基线”和“联合训练尚未实际执行”的具体缺口，但没有关闭端到端收益缺口。旧profile的零步readout重复上层4个边界，仍存在已记录的表示容量限制。全八当前边界的新profile已经单独冻结，原16组结果不会随新profile出现而被删除或改名。

连续物理份额、全八边界、从真实direct权重作函数保持初始化分别对应不同假设，后续研究各自保留新来源、成本和选择规则。没有因本次负结果更换seed、费用或截取有利迭代。
