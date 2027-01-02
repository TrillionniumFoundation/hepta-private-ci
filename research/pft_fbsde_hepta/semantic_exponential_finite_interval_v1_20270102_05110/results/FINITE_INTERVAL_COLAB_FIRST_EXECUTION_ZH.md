# finite_interval_v1：Colab首次执行、实际训练终态与原件核验

## 1. 结果

冻结的7组功能测试在HeptaRuntime调度的Colab CPU runtime上首次执行，7/7通过。
源码没有在本地预跑，没有改变fixture、epsilon、cap或预算后重试。
完整停止case实际接受6次候选，经第7次当前parent检查停止；
另一项耦合case接受1步后达到预定cap，原样返回inconclusive。

本记录对应
request_id=pft-finite-interval-colab-20270102-05110-v1，
adapter job=e4fc911a-47c0-48c9-8122-221fd8832b9a。
云端科学脚本开始2027-01-02 14:53:19.715450 UTC，
终态检查点完成约14:53:22.278105 UTC。
任务已收集为COLLECTED，owned runtime于14:58:10.450732 UTC确认released。
这笔请求不改变早先另一个Colab请求的unknown状态。

## 2. 固定源码与执行来源

源码及独审先于首次运行推送：
https://github.com/TrillionniumFoundation/hepta-private-ci/tree/2bfe79623ddda08992b7f7c9765b58d335e5c2c0/research/pft_fbsde_hepta/semantic_exponential_finite_interval_v1_20270102_05110

| 对象 | SHA256 |
| --- | --- |
| 17文件科学SOURCE_FREEZE | 35d66e05eb55a7e1d226bda11d16b0b9d46617b9cb8a16f9c169a719d9a31433 |
| 已独审observer | 131e807dcf8b87e2e5f9459be4b92061763a4a97bb913ef0e657884ba4cd137d |
| 实际提交的86,014字节源码 | b5de75315b1b30dc292d956d8722932fdb35dff89714e458e8861eec71b5a468 |
| outer执行冻结 | d64b8d1608d85719bb14037b82e11c562c614991ec8a51397360bd96429be6fe |
| 原始ZIP，693,393字节 | 5d0c20c5b20bc4ae4ccf0efb8c9a97c34fe50ebf737c4f9ffff8dea8251761a2 |

源码通过17个原件身份、私有模块加载及逐模块立即安装observer；
全部源字节在实际运行后保持一致。
9个public API及merit、reader统计、reader振幅共12类边界纳入捕获。
原始ZIP保留512成员、474份完整before/after捕获、948个事件及真实训练文件。
未将原ZIP重新压缩或替换内容。

ROG的/tmp首次上传遇到EDQUOT；只读检查确认目标源码不存在。
随后在正常用户任务目录写入同一冻结源码，SHA一致，再执行plan。
这只是源码暂存路径修正，发生在科学首次执行之前。

## 3. 实际训练返回

| 固定case | 返回状态 | 接受更新 | parent检查 | 真实写入/读取 |
| --- | --- | ---: | ---: | ---: |
| H=(-1,1)，两basis，cap=1 | inconclusive / practical_update_cap | 1 | 2 | 3 / 4 |
| H=0，单basis，两类，cap=16 | stopped / fresh_reader_merit_upper | 6 | 7 | 8 / 14 |
| 初始A=7/8、epsilon=1 | stopped | 0 | 1 | 2 / 2 |
| 全零样本权重 | zero_weight_noop | 0 | 1 | 2 / 2 |

完整停止case预先固定delta=1/4、c=3/4、retention=1/2、epsilon=49/100。
最后实际保存B为
\[
B^s=(528155/1048576,\ 520421/1048576).
\]
独立reader当前一阶量上界为
\[
A_{\rm upper}=258277/528155<49/100.
\]
6个保存候选的原始gain_lower均严格为正。
实际接受次数6不是预设值；理论Nmax=6597与实用cap=16分别记录。

H=(-1,1)的case同时更新beta和B，并通过实际保存后的正下降与保留验收；
它的理论Nmax=148608，而固定cap只有1，所以正确返回未判定。
没有把这次正下降补写为已达到epsilon停止。
完整停止case的H=0、K=1也明确保留，不能据此声称已经完成大规模耦合模型的质量验证。

零权重返回mean_objective_undefined；V=1另有single_class_stop检查。
这些边界状态没有被当成新的模型收益。

## 4. 异常、真实bytes与成本

237次原始边界调用有222次返回、15次抛出，全部实际递送，证据错误为0。
15次边界抛出包含传播到上层的同一拒绝；14个不同Budget对象内的真实拒绝合计11次。
负例包括工作预算、指数项数前置门、bool/float、非规范bytes、重复key、
超长bytes、非dyadic B、错误行和、零权重非法label及超位数初值。

最大1,048,577字节负例在before和after均完整保存。
真实训练合计15次写入和22次读取；
归档文件逐字等于原io_log中的写入/读取值。
逆标签case重新计算当前Task，原候选被拒绝并保留parent，
没有复用producer的旧统计。

| 成本口径 | 实际值 |
| --- | ---: |
| 整个科学脚本wall，包括审计和归档 | 2.809293326秒 |
| 同进程CPU | 1.086673727秒 |
| 归档wall，已包含在上一总数 | 0.167471002秒 |
| 归档CPU，已包含在上一总数 | 0.167395218秒 |
| 进程峰值RSS | 111,768 KiB |
| 14个不同Budget的admitted合计 | 124,892 |
| 实际观察到的峰值Fraction位数 | 6,316 |
| 完整capture总字节 | 6,072,109 |

嵌套函数时间和累计Budget快照均不重复相加。
这些计数是显式有理包装操作与调用边界，不是原生指令数或PoN credit。
Colab分配、绑定、派发、取回和释放的墙钟另见PUBLIC_CLOUD_RECEIPT.json；
它们不包含在2.809秒科学脚本总数中。

## 5. 原件核验与范围

check_original_metadata.py只解析原ZIP、manifest、固定源、typed captures、真实IO及计数。
它没有导入科学模块，没有重算梯度、指数、目标或再次训练。
105,795个元数据断言包含每个编码节点、文件与身份检查，
不是105,795个独立科学测试。

核验通过：512个成员及其manifest全覆盖；
17个源文件与冻结身份一致；
237个调用与948个事件的嵌套关系、原返回/异常计数完整；
474个捕获无损；
原终态checkpoint与RESULT的7组状态一致；
每份真实训练文件与原捕获bytes相同；
全部独立Budget分类计数一致。
原始stdout及provider终态ZIP摘要也逐字核对。

此次闭合的是finite_interval_v1从真实同父统计、候选生成、
实际bytes保存、独立reader到有限停止/明确cap终态的首次功能执行。
更大任务、真实语言/行动质量、HIA原生执行与消费结算仍需自己的证据。
本次native_pon_eligibility=false，economic_credit=0。
