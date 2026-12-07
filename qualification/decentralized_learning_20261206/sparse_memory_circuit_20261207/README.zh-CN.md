# 局部记忆与稀疏 Neural Circuit：已封存的合成任务实验

## 结论与确切范围

在六个固定但隐藏的源位置模板、两种时间分布中，预先冻结的监督选择器均选中真正相关的两条输入连接。独立生成的12,288个fresh episode上，normal与每流丢失首次事件包的24个主组全部达到预注册MSE≤0.05，最差MSE为8.000578400504156e-13。最终选择全部是gated_hold + rise1_retry；四个数值特征来自实际编码、认证、排队和解码后的接收状态。

主候选平均发送1,598.6061197916665应用字节/episode；同一选中表示逐步发送为9,280字节，减少82.77364095052083%。这不是网卡流量、独立机器吞吐或已部署网络测量。单包116字节，其中84字节body和32字节HMAC；丢失和迟到包仍计费。

固定三步延迟的12个压力组只有6个通过。late分布六组全部失败，MSE为0.1656736742340654至0.20630409758740081，均值0.18383136318400203；dense也有相同失败。消息在摄入当前输入之前发出，部分A直到step36才出现，其最早有效消息step37发送、step40到达，已超过0..39的截止时间。这个信息到达限制不能由扩大decoder或更换训练算法消除。

这是一种新的、明确写入归纳偏置的通信表示：本地保留原值并发事件消息。它不是原HCSN receiver未改变条件下的成功；没有自然语言生成、实际第三方模型、在线用户群体、自主组织演化或PoUW资格。局部规则库由研究者给出，连接、规则和ridge参数由有限的训练/验证搜索选择，不能称为已经自发形成foundation model。

## 实验设计与冻结顺序

源任务采样器original_policy.py逐字节来自已有wide/late任务，SHA256 bd9fe3668265f785c41d73bf9196511b669415e619e599f5479c655a500ae78e。七个源各只见自己的value/availability两维；两个相关源随机放到七个位置，另五个为独立派生采样流。sink只用选中两源的四个Q24 payload坐标和自己的query。target及隐藏role-map另存，训练允许读train/valid labels；fresh预测禁止打开fresh labels与owner metadata内容文件。

每个模板有两law各1,024训练episode和256验证episode；六模板合计12,288训练、3,072验证episode。程序库有instant、三种EMA、三种gated局部记忆；通信策略有dense、periodic8、rise1、rise1_retry；枚举21对连接和三种ridge。每模板1,764候选，共10,584候选、21,168个query条件化affine拟合。没有BP、GPU、外部模型调用。

每候选在normal训练视图拟合，四个验证视图为wide/late×normal/drop。四项MSE均≤0.02才合格；优先最少平均发送字节，再最坏MSE，再lexical ID。没有合格候选时保留最小最坏MSE并标失败。主候选和各policy最优候选都在fresh生成之前冻结。

| 阶段 | 不可变身份 |
|---|---|
| 七个原始源码冻结 | commit c0b36bde00721369681e0a1bfc33bb64e91e8c06 |
| 边界资格封存 | closure 416f157ce37245c89f3fa3128deb7f395c0c4d654be3d74b0dba874902e6b91f |
| 全部候选、拟合和选择封存 | closure 9d105dbb3988a88ba91dd826c01fdad05915b38f4ead54cfbede7df61a9d2bea；commit 40498e3a640af36078b32de83c9d2fd6aa890909 |
| fresh生成 | closure b886b5904c1e30b68bd3df4c22b579b00db4cc39a2129b877178843855541f41 |
| 新预测入口冻结 | commit 4226bc0c76c3e7903fffea039cb8735577d25aff；predict_only.py SHA b9d9820be8ed5dc5b8cccff48a2155432a8d1ae64e9cfcecb0d37b60d9640ed7 |
| fresh预测在评分前封存 | closure 42cb485163030bee89c48cfb558f01877577fcfad8e51905f257fc3b64e10646；commit 1302c2ac55dbe7613182feeba99a82c78d705890 |
| 独立评分 | closure e4b267dfa9203bb5fc17509e741e9aa3428c79c7f2cd4f5e23fbc5fbdbc7d653 |

六个主连接分别为65201:2-5、65203:2-3、65209:1-5、65311:5-6、65317:0-3、65323:2-5，均在评分时才与owner隔离的隐藏角色核对。没有按fresh标签重选。每模板四个不同policy候选×两law×三fault构成144视图和147,456预测行；不同视图复用12,288条原episode，不能算成147,456个独立样本。

## 主结果和保留的失败

表内MSE是六模板平均值；pass按每组MSE≤0.05。不同policy从自身验证规则选择，可能选不同连接，所以不能把表中policy差异归因为唯一一个控制变量。

| 预选policy | wide正常 pass / MSE | wide丢首包 pass / MSE | late正常 pass / MSE | late丢首包 pass / MSE |
|---|---:|---:|---:|---:|
| dense | 6/6 / 3.38949e-13 | 6/6 / 3.38949e-13 | 6/6 / 7.68612e-13 | 6/6 / 7.68612e-13 |
| periodic8 | 1/6 / 0.166715 | 0/6 / 0.171413 | 0/6 / 0.382124 | 0/6 / 0.382124 |
| rise1 | 4/6 / 0.058315 | 3/6 / 0.096103 | 4/6 / 0.131902 | 0/6 / 0.381746 |
| rise1_retry（主候选） | 6/6 / 3.38949e-13 | 6/6 / 3.38949e-13 | 6/6 / 7.68612e-13 | 6/6 / 7.68612e-13 |

主候选wide平均1,573.2122395833333字节，late恰为1,624字节。periodic8为1,160字节，但节省伴随关键信息缺失。rise1的late为1,392字节，但首次有效事件被删除后不能及时恢复。

全部144视图实际编码4,264,020包，共494,626,320字节；仅codec段wall总计13.793154962999994秒。这是研究执行成本，不是选中模型单次部署的通信量。资格阶段另有336视图、310,884实际包和36,062,544字节，不能遗漏，也不能并入独立fresh样本数。

## 已证明的边界

局部状态value保持在[-3Q/2,3Q/2]、marker在[0,Q]，Q=2^24。EMA最大中间分子加舍入偏置小于2^30，因此int64运算和int32落地有明确界。gated_hold在唯一常值脉冲出现后精确保留量化值。事件发于首次观测后一步，重试再晚一步；即使与心跳合包，两个时刻仍不同。最晚onset36、零额外延迟、每流至多丢一包时，最晚step38可获得有效值。这证明信息可用，拟合质量仍由实际评分检查。

periodic8最后一次发送是32，晚到A出现于35/36。在理想独立随机law和仅四个payload坐标+query的decoder视图下，总体MSE至少Var(A)/2；连续均匀[-1.5,1.5]给出0.375。三步延迟对应至少Var(A)/4，即理想连续值0.1875。当前采样器输出FP32，严格写法应使用其方差；实际固定PRNG seed和有限fresh误差不受“每次必≥总体界”的限制。

独立review进一步给出真连续均匀U经精确RN32后的半方差：
Var(RN32(U))/2 = 3/8 + 2^-48/7 + 2^-424/21。
这是精确积分，不是对实际NumPy double格点/PCG固定流作出独立性证明。

旧包scope绑定整份source文件hash，其中包含未来输入。因此上述信息论下界只覆盖实际head的受限payload视图，不能扩大到自由读取所有header的decoder。H.predict没有读取scope/hash/flags等旁路。后续原生profile应把episode scope改为与未来内容无关的身份，这一改进不能倒写到本次封存结果。

一般到达约束为s+1+L+D≤deadline，其中L为最多丢包数、D为固定额外延迟。s=36、L=1、D=3要求deadline≥41，即至少42步。当前40步任务中不存在满足这些假设并始终恢复信息的纯消息策略。

## 标签边界修正与数值警告

首次预测之前发现原run_study.predict会对完整prepare closure逐文件hash，从而打开fresh labels，虽不解码为训练目标也违反严格“不打开”约定。该入口没有执行；原七源码未改写。新增predict_only仅核对允许的source及manifest，并注册实际open audit hook。两次故意打开label/owner文件均拒绝，实际预测0个私有内容文件打开。这个guard是冻结调用路径的应用边界，不是抵抗任意symlink/路径别名/fd的通用OS沙箱。

实际heads.py matmul产生divide-by-zero、overflow、invalid三类warning，所有预测有限。本次保留原stderr，没有改参数、重训或隐藏警告。独立numeric_warning_review对144视图全部147,456行以Python float64逐项乘加及math.fsum复算，最大绝对差2.220446049250313e-16，低于预设1e-10。只读原matmul重放捕获864次warning，未重新评分或选择。

运行时探针确认Apple M5、macOS26.6.2、Python3.9.6、NumPy2.0.2、Accelerate BLAS/LAPACK。4/14阶单位矩阵没有warning；15/32阶也出现同样三种warning，结果uint64逐位仍为单位矩阵。NumPy官方issue28687报告M4、NumPy2.0.2/Accelerate的同型现象，维护者将其与SME浮点状态标志联系起来；后续issue29820讨论更广backend处理。当前观察与该已知问题一致，但本实验没有指令级追踪，不能称已证明这台M5的精确底层根因。独立标量验证证明的是保存的输出在给定容差内，而非所有BLAS操作均正确。

官方资料：
- https://github.com/numpy/numpy/issues/28687
- https://github.com/numpy/numpy/pull/29223
- https://github.com/numpy/numpy/issues/29820
- https://numpy.org/doc/2.0/reference/random/generated/numpy.random.Generator.uniform.html

## 成本、复核与剩余工作

每阶段的完整argv、stdout/stderr、wall/user/system/RSS和来源hash保留在results；COSTS.json汇总不重叠的outer phase费用。fit的4.750641166秒包括21,168个affine拟合和离线候选评估；predict的14.444436833秒包括所有预选视图实际通信模拟。训练候选搜索没有为每个候选都实际pack/HMAC所有消息，不能借fresh codec计时伪造完整搜索网络成本。CPU测量没有核实电能、独立主机、网卡或整个研究设计/编译/重试费用；full_cost_completeness保持false。

INDEPENDENT_REVIEW_20261207.zh-CN.md由另一代理完整核对十个不可变源码，独立推导整数/因果/方差边界；该审查者没有读fresh数据或评分结果。数值复核是单独实际执行的证据，二者不能混为同一项证明。

下一步是原生流式本地状态、原生消息校验、现有CellHead Q24读出与训练的接线，以及不同拓扑/新样本上的独立封存预测。授权轨迹接入、持久ParentUse、独立Evaluation owner、对真实客户任务的收益、全成本和奖励结算都仍是其他阻塞项。当前代码与结果不能把这些false字段改成true。
