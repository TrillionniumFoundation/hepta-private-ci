# Direct：完整36次运行及原Colab结果恢复

两环境分别执行同一个冻结18-run协议。表中是各环境内三个CPU测量的中位数，
“RLS÷Direct”是CPU中位数之比，不是三个配对比值的中位数。

|环境|批量|RLS A秒|Direct A秒|浮点重解秒|RLS÷Direct|逐次配对比范围|Direct÷浮点|
|---|---:|---:|---:|---:|---:|---:|---:|
|原Colab|8|4.454047|4.489145|0.498607|0.992182|0.751361–1.139907|9.003365|
|原Colab|256|1.304758|0.608558|0.049443|2.144017|1.514394–2.153859|12.308318|
|本地独立回退|8|3.564089|4.100682|0.443950|0.869145|0.744411–1.598961|9.236817|
|本地独立回退|256|0.529927|0.391854|0.032251|1.352358|0.881056–1.554358|12.149998|

没有计算跨主机速度比，也没有把其中最好的一次作为方法收益。原Colab批量256
三次Direct均更快；其他行的配对范围跨1。这个有限结果不证明普遍加速，Direct
仍明显贵于没有相同精确证书的浮点重解；这里也没有BP训练臂。

每个环境完整核验18个运行、42个数组、1,310,988个元素，与冻结参考零差异。
每个方法保留批量8的15次、批量256的6次拒绝。新/失去接受、提案和状态变化
都为零；这次观察结果不改变协议允许Direct候选产生不同覆盖的事实。

独立小系统oracle为108个系统、2,996个查询：2,806通过、190拒绝、错误认证0。
每环境报出的1,056次状态重建计数也核对一致。计数不替代一般数学证明。

## 成本边界

在线计时含实际整数更新、候选求解/递推、Q24转换和证书、实际fallback及循环
其他成本。Direct的复制、转型与Cholesky求解也计入，刚重解后的拒绝没有重复
求解。全部分项之和与总在线CPU一致。

Colab全部18个在线运行CPU合计35.651251秒，entrypoint CPU268.101738秒；
其余232.450487秒包括单元oracle、重建与本实验框架其他工作。本地对应为
26.049515、149.386831、123.337316秒。外层原执行回执另记录子进程及wall。
不能将在线时间等同于整个验证/研究支出，也不能从这组实验推断完整编辑搜索
和生产成本已经回收。

早先1.149/1.370的Amdahl式上界针对原Kaggle A的既定分项、且假设其他成本
保持不变；它不是新Colab或本地环境的普遍上限。新路径各阶段时间和环境都有
变化，本表不能用来证明超越那条条件性代数界。

## 原请求身份与恢复

先优先经HeptaRuntime提交Kaggle原请求，观测保持RECONCILIATION_REQUIRED；
未以新Kaggle请求重播未知执行。Colab原始源码超过已发布长度限制，被规划阶段
拒绝。随后冻结独立无损运输层，逐字节恢复同一个原输入包和原执行入口，再
按新的明确运输请求提交。它没有缩减18-run协议、放宽长度限制或改原始源码。

Colab v2原请求为`cell-r17-direct-colab-replica-f14e-20261214-v2`。
控制器超时不等于远端失败：原inspect后来返回succeeded和完整artifact manifest。
collect返回FIXED_RUNTIME_NOT_FOUND，但原owned outputs缓存已经有三份产物和
全部日志。使用固定文件version读取并验证后，全部与原manifest一致。没有
再次执行、改配置/账户或把collector状态伪写为COLLECTED。该错误的精确发生
调用点及运行时清理成功尚未由原日志证明。

本地回退在原云作业状态尚不确定时另行冻结，仍用原输入、入口和协议。两次
真实计算均保留，不因后来找回Colab结果而删除本地复现。

## 完整原件和独立分析

- [Colab原ZIP](colab/direct_artifacts.zip)、[原运行JSON](colab/results.json)、
  [成员清单](colab/collected_manifest.json)、[独立分析](colab_analysis.json)。
- [本地原ZIP](local/direct_artifacts.zip)、[原运行JSON](local/results.json)、
  [成员清单](local/collected_manifest.json)、[独立分析](local_analysis.json)。
- [Colab执行回执](colab_execution.json)、[无损运输回执](colab_transport_receipt.json)、
  [原缓存恢复](colab_recovery.json)、[本地执行回执](local_execution.json)、
  [回退前冻结协议](local_fallback_protocol.json)。
- [原请求与观测历史](../../cloud/direct_request_history.json)、
  [独立分析程序](../analyze_results.py)。每个ZIP含原始18份NPZ与所有其他成员。

```bash
python ../analyze_results.py --artifact colab/direct_artifacts.zip \
  --sha256 2797a551a46aa7f52b762658e3af561cf7e33f53b72b3afe09e7c39144ca44f0 \
  --execution colab_execution.json --environment heptaruntime_colab_original_v2 \
  --output /tmp/r17_colab_analysis_reproduced.json
```

命令从本results目录执行。它分析已有产物，不重新运行模型或云任务。
