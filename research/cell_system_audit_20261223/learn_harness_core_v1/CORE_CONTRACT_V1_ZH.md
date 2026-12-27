# HAR 七臂实验的确定性基础实现 V1

本目录实现精确指标、固定随机流、两个消融的宿主适配及两侧扰动的有理数运算。它不读取HAR，不产生模型预测，不执行HIA，不授予参数采用权限。这里的人工资格不得写成公开任务训练或端到端学习通过。

## 1. 原合同及执行前补充

原研究设计仍固定为 DESIGN_FREEZE_V2，SHA256 54cfc72d3147ff3532396f8dbdaba47f00dc0e34684e3490c967fcf7032d20bd；原 PROTOCOL SHA256 8859070a3894b0fd78a80fe44a82280f35550120a46fbc2cad06a2c2eeea868b。六轴数据准入源码清单为818e71113ea0dc4b4a500e7534e6301d198e050e98c7c450031a0ca9fa2b6a88。原件不改。

以下是在0任务数据读取、0训练、0任务效用结果时固定的实现选择：

- balanced accuracy与Brier采用同一受试者—类别权重：先各受试者两类分别平均，再平均类别与受试者。它不是把数量不同的窗口池化后计算的类别recall。
- 初始Q/K严格取±Q/2，value/local严格取±Q/64，各坐标等概率独立抽取；bias=Q/2。没有连续均匀分布，也没有按标签初始化。
- NumPy固定2.3.5；PCG64及SeedSequence输入四元组严格沿原协议。role0/1的generation=epoch=0；role2/3用实际generation1/2和0-based epoch。所有臂共享同seed的初始参数及role2排列。
- role0一次24个int64 Bernoulli抽取，先12 query后12 key；role1一次24个抽取，先12 value后12 local。整数0映射−1，1映射+1。role2使用permutation(256)。role3每epoch一次shape(16,25)的int64抽取；仅两个epoch。
- box_lsq固定0次额外训练Reader预测；连续拟合只求一个最终candidate，V/E仍走实际R1/Reader/Cell。主效用不使用连续solver loss。
- E只评价theta0、adopted1、adopted2；三个预定model slots即使数值相同也分别完成真实消费，原始记录和成本各自计入，不复用原件改标签。没有未采用candidate的额外E查询。

前三个Python模块是可审查的实现，不是完整train/select/next-use/evaluate程序。科学数据准入、新科学JSON-reader、R1消费、完整source/依赖锁与新的科学GO仍是前置条件。原A1人工GO与人工默认身份不能直接用于此实验。

## 2. exact_metrics.py

评价接口接收独立冻结的expected IDs/subjects、label原件的最小投影及Reader/committed Cell实际预测原件的最小投影。V必须3名受试者、每人每类16..32窗；E必须9名、每类16..64窗；所有ID为原split的全局偶数行，不能临时减少subject或以幸存预测重建期望集合。

每个预测要求Reader整数和committed整数相等且都在[0,Q]。这只是数字一致性检查；调用者仍必须验证原文件、CURRENT、read-use、owner、时钟和真实提交来源。Python比较器不会仅凭两个相等整数宣称提交真实存在。

Brier用(sum(score−Q*y)^2)/(n*Q^2)。分类使用score≥Q/2，tie判上楼。subject/class的权重均为1/(2*S)，不依窗口数改变。输出所有组计数和精确Fraction，不在内部用float决定采用。

numeric_selection只输出NUMERIC_ADMISSIBLE或NUMERIC_REJECT。严格Brier改善>1/512与包含等号的BA下降≤1/50同时满足才过数字门。它没有采用权限，不能替代成本/currentness/next-use。parent/candidate必须绑定相同原评价集合，E不能进入选择器。

八seed结果必须全部在输入中。某seed缺E时输出INCOMPLETE和缺失列表，完整八seed均值为null；其余原每seed数据仍保留。学习失败但仍对真实parent完成E的行可有完整指标，优化失败状态另保留，不能因此改为成功学习。

## 3. exact_learning.py

该模块不提供forward。two_sided只消费真实Reader返回的两个batch16输出；目标是半平方均值加lambda/2到本代parent的距离。lambda=1/1024，c=1/128，eta=1/8。全部loss差、更新和格点投影使用Fraction；边界两侧可能不对称，不声称无偏梯度。

project_float64将实际float64的精确二进制数值转为有理数，然后nearest-even到Q24与同box投影，避免多一次浮点乘法改变临界量化。NaN/Inf直接拒绝；不换成零。

exact_phi_from_retained_weights从真实固定W与原X形成连续有理数phi，供后续AD/solver使用。它检查域和shape，不独立证明W属于该X/Q/K。科学sidecar和资格必须把原native返回完整W绑定到相同输入；不得把任意满足域的W当真实结果。

last_row先计算末行mu的nearest-even整数，再对mu/2和Xlast/2各做nearest-even；bias=Q。它是新宿主适配，不是原HIA已经直接返回末行信用。shuffled_credit保留residual_source_id与credit_source_id两种来源，按实际batch循环移位1，不能按label换排列。

## 4. 固定源与资格

人工资格在SOURCE_MANIFEST及明确GO冻结后才运行。预定核验涵盖严格阈值边界、BA等号、受试者宏权重、缺失/重复/不匹配记录拒绝、E失配与失败分母、格点tie、连续phi、末行二次舍入、shuffled双来源、两个方向的真实算术模拟和投影不对称，以及固定随机流结构。人工scores明确标为人工输入，不冒充Reader返回。

资格不导入生产Reader，不调用native或UCI，不改变A1/R1/CJ04源码。NumPy运行需同时固定包文件身份和版本；只打印版本不能替代实现清单。保存所有输入、预期、观察及原始进程日志。首次失败原样保留，修改只能新版本并重新冻结，不能覆盖第一次执行结果。
