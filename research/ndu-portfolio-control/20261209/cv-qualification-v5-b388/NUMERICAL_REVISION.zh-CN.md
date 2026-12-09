# CV 资格的统一数值 v5 profile

本源是原 CV v2 的独立执行修订；原 v2 与原 151 源保持完整，已完成的 v2 资格继续归属于原 v4 核。此处不修改原结果或历史。`PROTOCOL.json` 保留原 `schema` 作为随机地址命名空间，所以三个公开输入、48 个四粒子 case、所有 core/emission/target seeds、195 条路径和96个完整梯度都不变。

唯一科学执行变动是采用已发表的 formal111 数值 v5 核：当直接存活公式舍入到 S=1，但正 hit 概率 F 在 (2^-54,2^-53] 时，计算 S=1−F，并将 survivor log mass 计算为 log1p(−F)。Gaussian 端点、Brownian bridge 事件、reset、hit 概率、fgrad 公式与所有其他拒绝门不改变。理想分布仍是同一个 (H,V) 核。

在原 v4 接受域上，上述 double_round 条件恒为 False；原算术和分支保持。旧原失败向量其余31坐标的历史原生证据是434个前向元素及372个一阶偏导逐位一致。我们还重新执行了原失败坐标的严格有理区间与独立100位正积分检查，完整输出与历史 JSON 逐字节相同。它证明这个原坐标的概率、score 和 survivor transport，不是新增整个浮点区域的统一误差证书。

新 parent 源同时包含未改的 v4 核和原 v5 核。原150个 source members 中148个在原路径逐字节不变；两处接线模块的原字节另存明确 provenance 路径。接线只将 core 的 import/profile 改为 v5，并把 v5 文件加入原模型快照 source pins。执行 manifest 为 `NUMERICAL_SOURCE_MANIFEST.json`；原151 manifest保留作来源证据，不能误称它仍是修改后目录的执行manifest。原模型类型、hook 禁止、全部属性/状态检查、数据3571原件、原codec和目标律检查均继续生效。

## 新资格人口

先执行原 CV 数学组件，再执行 `kernel_gate.py` 的固定数值门：原32坐标在未改v4中重现原拒绝，旧31坐标控制与新v5完整32坐标做全部tensor/一阶偏导逐位比较，并与原失败坐标的严格区间核对。另在同一参数点指定 Gaussian=16、uniform=0.5，验证新区域的 hit/reset 分支与其六项全局score。它是固定kernel单元检查，没有神经模型、随机抽样或额外媒体。

这部分共4个kernel API尝试、3个成功返回、6次autograd。成功的原31与新32坐标各有voltage/log-mass两次导数；新固定hit点也有两次。相对容差在执行前固定为概率/log mass 2e-10，score/transport 2e-9，精确零仍要求精确零；采用原研究数值门的量级。任何失败保留前缀并停止，不更换参考、随机流或kernel。

随后按相同原公开输入和种子完整执行195条真实路径、585次真实核心转移、780件媒体和96个完整generator梯度，仍然零裁剪、零优化器更新。上述4个单元kernel调用独立计数，不混入195条神经路径。3条父路径parity现在是同一已登记v5 profile内的父原路径与显式CV返回路径比较。

## 范围和成本

原CV v2在AI395单CPU线程的实际科学耗时为37.16秒；新profile资格预计为相近成本加固定kernel门的数秒，平台启动/归档/传输另计。严格误差证明的本地复算为纯数学计算，零神经。新profile只有完整资格通过后才允许进入后续训练。训练保持全部八臂同一v5数值profile、原两个训练replicate、原两档LR、30步与完整9×120确认人口。

v5不构成全尾稳定实现；hit下溢、极端高hit、近屏障helper或其它未支持域仍可明确拒绝。失败仍保存原seed和实际前缀；不得改seed、过滤样本或把失败终点替成祖先。
