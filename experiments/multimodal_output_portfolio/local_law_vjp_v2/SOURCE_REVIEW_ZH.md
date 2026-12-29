# SOURCE_ONLY 实施审阅与计数推导

这次只提供新的local-law资格。原moment_partials.py/proper_scores.py逐字复用，不改菜单外任何科学源码。新reference用unordered-pair variance及直接logcosh值方程求根；candidate仅被计划调用，不在制作期间导入。两个公开树和二原子law是明确合成接口实例，没有声称真实encoder或多目标solver通过。

## 独立静态计数

reference节点值=5 base +88中央FD +4边界/zero-atom +42共享树 +4伪增益 +4收益复合=147。
其中constant-linear与4伪增益为5线性根，zero-node为1零根，其余141为隐式根。每个隐式根最多96次更新及98次H评价，故H评价上界141×98+6=13824，更新上界141×96=13536。

候选正常VJP=5 base+3 cotangent+6共享节点+4伪增益=18；加8指定拒绝=26 attempts。proper log/Brier各8正常+2指定拒绝=10 attempts。指定拒绝计数表示预定拒绝菜单中的实际异常；类型或消息不符仍记失败。

FD坐标=44局部中央+1 law边界+1零质量Y+3共享theta+16logit-score+8Brier+2收益复合=75。共享树forward为1 base+6扰动=7，每次6节点共42。评分参考32log+16Brier=48。128个命名检查来自完整固定check_menu；检查数不是自然任务数或科学质量结论。

## 源审关注点

- law tangent使用e_i-e_last，不误把ambient partial当自由概率方向；softmax扰动是明确的概率变换。
- 归一化仅是softmax路径定义，base原law不偷偷修复；候选原质量和guard保持。
- 两层参数链同时重算两个公开树，child值用root传入的真实cotangent。root节点的child直接Jacobian为0，child链另接，避免重复或遗漏。
- k是独立加性项。primitive Delta方向固定k；另加2个固定reward-composition方向，在forward前实际组装k=Delta*r，分别核Delta*partial_k及partial_Delta+r*partial_k，不把两种导数混用。
- 固定true事件权重1/2与forecast q分离；Brier/log-score期望不按forecast权重评判自己。
- zero seed合法值返回零；zero seed非法root仍必须拒绝。
- 首因先登记，diagnostics清理失败进cleanup；传播同一异常不会冒充第二个cleanup原因。已返回candidate值先保入active，再检查返回计数。
- 外层create-only root如已存在，不扫描或改写旧root；新source目录只读。仅一个runpy科学main，无child/warmup/retry。
- 60秒是正常合作门；失败fsync/serialization/准备由H120硬帽覆盖。RESULT自身写由最后stdout receipt接合。

## 尚未建立的事实

没有运行128检查，没有FD数值，没有147个实际root，没有新训练/模型/H。静态计数是预声明上限或正常完成期望，不是既有回执。有限差分门不是机器误差证书；本资格不认证自然概率校准、真正encoder、神经全局最优或多目标solver。

Root之后可对唯一请求完整审阅并派发；异常或失败都应保留，不就地放宽门或自动补跑。
