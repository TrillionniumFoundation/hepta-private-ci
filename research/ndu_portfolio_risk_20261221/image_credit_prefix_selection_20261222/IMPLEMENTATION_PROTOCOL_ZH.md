# 前缀分组选择：候选接口与最小验证协议

当前阶段只交推导、有限算例源码和保存记录分析；没有新训练、模型 forward 或资格运行。已发表 shared 三 fit 与此前所有 negative 原样保留。

## 1．不可含糊的 estimator 身份

固定 β=5、λ=5e-6、K=4、原 selected-only utility、独立 critic、零额外score baseline。最初实现只支持 iid_grid + midpoint_q_integrand；不靠 gate 修复有限proposal与p的偏差。

模式 full_partial：选中T组使用当前B+E[C|H]，其它用完整B+C。只承诺同核均值保持。

模式 image_block：其它18张量仍用原 selected 部分梯度；四个image_refiner张量用原梯度加选中组[条件均值−原sampled T贡献]。只在THEORY P6条件和固定块对角度量下承诺二阶矩非增。

## 2．数据接口与可见性

PrefixView 是新建不可变数据对象，只持更新前版本/预算标识、输入row标识、初始token、根动作、live draft句柄、T概率表、prefix score句柄、根T/I计数。实际训练label/target可由信用层另传；不得进入生成器动作选择。

完整PRNG内部状态和种子仅进入AuditRecord，不进入PrefixView、selector参数或闭包；不得从其推演suffix。数学证明使用抽象独立p/q创新，固定PCG的记录与重放不等于严格条件IID证明。

禁止向selector传整条path/batch/Work对象；这些对象已能读取suffix、最终route或实际完成费用。禁止通过闭包、日志、RNG cell、全图梯度、correct-TI缓存存在性绕过allowlist。

GatePlan包含每row一个布尔选择、被选T-lane映射、selection probability（确定门为0/1）、独立gate RNG首末状态、预留selected/critic MAC、声明gate费用、CF上限及prefix身份。gate张量/概率都detach，不加入portfolio路径score。

按row选择时，同row全部T-lane共用I；非T-lane不受修改。一般部分lane选择须另证明其联合信息集，不能按真实suffix来节约image开销。

独立Gate RNG不能改变原4个语义随机坐标。可预生成原table，但selector不准读取坐标2/3；仅“已在内存”不代表可见。prototype即使在完整rollout后调用selector，也要让纯函数仅消费PrefixView并保留准入记录，不称旧程序已实现在线硬预算。

## 3．执行与反向合同

准备阶段先记录已有费用、预留后缀最坏费用，再选组；任何后缀不能令准入失败后临时改I。budget不足则选空组，仍完整执行已准入的原selected路径；若连原路径也未准入，应在抽样前拒绝整步。

选中row的correct-image按union计算；correct actor仍逐prefix。CF成本=4928×选中row数+288×选中T-prefix数。总账还包括critic、原selected、选择器和所有尝试/失败调用；backward只记录实际耗时，未知MAC不补造。

image_block先用显式VJP拼接：基线全22张量；四图像张量减去选中sampled-T部分，加条件图像均值部分；其它18逐值保持基线。不能把image output整体detach，不能将CF全图反向传播给encoder/actor后再声称“只图像块”。

shared图像的输入/输出与原子表达式必须同义；筛组选中row改变F64 GEMM批形的差异按固定数值资格保留，不用逐叶归一化掩盖概率树差异。

## 4．独立有限算例候选

finite_examples.py 仅stdlib/Fraction，计划46例/260个命名检查；当前只AST，不执行。27例比较独立coin的均值与带B-C协方差的闭式二阶矩；9例比较两IID lane的块对角度量；6例保留THEORY反例；4个gate配置各枚举16条真实suffix，核先预留后展开的费用上界。

它不调用任何旧oracle/模型/生成器，不读取训练数据；有限向量是抽象梯度积分项，不冒称已验证神经网络梯度。输出cases.jsonl、RESULT.json、MANIFEST.json；失败保存FAILED.json和已经完成的cases，首失败停止。

任何实际资格执行须使用另行固定的入口/来源/真实退出合同。本阶段不创建正式科学freeze，也不调用新云科学任务。

## 5．后续固定模型资格需回答的问题

不重复旧24树“均值已经合格”的结论来代替新block路由；必要的同状态梯度对照应覆盖非零root-I支持与TI正确/错误token、空/部分/全gate、所有22张量和独立critic、字节不变的未改块，以及真实费用/RNG。

数值容差、输入checkpoint及新增forward/VJP上限应在执行前单列固定。保存日志不能恢复缺失的全向量对照；当前不因旧matched负结果擅自延长训练或选择seed。

训练比较若随后开展，主端点仍为实际已闭合的相同费用预算；600步只可单列。优化计算成本不等于方差、收敛、质量或wall已改善。
