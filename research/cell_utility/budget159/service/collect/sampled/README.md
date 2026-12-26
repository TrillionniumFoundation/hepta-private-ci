# 代理能减少多少独立核验

[预设和代码](https://github.com/TrillionniumFoundation/hepta-private-ci/commit/50ccbcbe899e4a8b0948825c542a47ef521a39e8)先于[种子](seed.txt)。五台 Linux 设备共用七个预定条件。各端对每个条件先生成 199,249 次合成代理评分，按独立抽查位提供部分标签，并记录相同合成真值流上的直接标注基线。[第一轮](initial.json)与[补充量](allocation.json)先[封存](https://github.com/TrillionniumFoundation/hepta-private-ci/commit/dcff878043e9782d3447f2a31ca2960eec41de18)，再由五端分别实际生成所需的[补充标记](extra.json)。

|条件|首轮核验|含补充|直接早停核验|每次代理打平价格|随机核验路径|
|---|---:|---:|---:|---:|---|
|强正向|15,523|15,523|81,920|6.6647%|正|
|强反向|15,397|15,397|81,920|6.6774%|反|
|盈亏边界，代理偏高|15,506|15,506|133,340|11.8278%|弃权|
|公平位|15,580|15,580|640|无非负值|弃权|
|代理严重反向|15,639|133,340|81,920|无非负值|正|
|代理恒为一|15,530|133,340|81,920|无非负值|正|
|审核照抄代理|15,652 次伪核验|不合格|133,340|不适用|错误启用|

每个条件的全体和五种撤一选择都相同。合格六组与直接基线的方向逐一一致。每行只有一条多端联合样本路径，不能据此估计过关率。失准代理自身与失准审核者是不同问题。最后一行的目标恰在边界，伪审核者从未访问必要的独立结果。六个版本都误开。这个例子不满足[公开证明](https://github.com/TrillionniumFoundation/Trillionnium-Chain/commit/a9110e569957e0a411a99233a025182ffeb48082)的前提，始终排除在使用之外。

[打平价格](prices.json)为直接路径与抽查路径所需真实标签差额除以 996,245，单位为一个真实标签的代价。基线使用同一组已生成试验，在六个检查点提前停止。费用是按访问规则计价的反事实量，合成生成器本身有完整真值。无论是否抽查都要能生成代理。未计实际算力、取证或网络价格。初始五次和补充五次应用请求和回复共 3,726 字节，含基线汇总与换行，不含作业脚本和外层传输。控制端分别耗时 15.411 和 9.963 秒。两种策略共用一次生成，不能当成各自耗时。

[逐项复核](verify.py)从头生成全部 6,973,715 个代理试验和补充终态，重算每个实际请求与回复长度，比较[私仓](results.json)与公开整数状态机。未开启真实用户接入、付款或共识。

~~~sh
m=budget159.service.collect.sampled
export PYTHONPATH="$CHAIN/qualification/trajectory-useful-learning:$PYTHONPATH"
python -B -m "$m.verify" | cmp - budget159/service/collect/sampled/prices.json
python -B -m unittest "$m.test_policy" "$m.test_measurement"
~~~
