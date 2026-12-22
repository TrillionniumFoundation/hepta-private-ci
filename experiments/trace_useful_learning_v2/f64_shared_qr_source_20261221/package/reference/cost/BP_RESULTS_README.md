# Native226 / 同92坐标 BP：实际资格与固定24步训练结果

## 结论

本轮完成了同一226参数profile、同92个可训练坐标、同gain下限和同一组32条已曝光样本的真实BP对照。Q的484项检查全部通过；唯一T完整执行24步full-batch projected SGD，学习率0.01，未调整步长、样本或容差，也未按曲线选择最好模型。

| 固定比较对象 | 平均任务 CE | 正确数 |
|---|---:|---:|
| 原166的226零扩展、T第0步 | 0.9484320275065059 | 21/32 |
| 既有固定direct，面3/3/2/3 | 0.9382032984669352 | 21/32 |
| BP固定第24步 | 0.9275535873021395 | 21/32 |

BP第24步相对起点CE差为 **−0.020878440204366355**；相对固定direct为 **−0.010649711164795628**。所有25个保存检查点的平均CE严格下降；准确率没有提高。逐样本结果并不一致：BP相对起点19条CE下降、13条上升；相对direct则20条下降、12条上升。[完整保存数据汇总](analysis/SUMMARY.json)、[25点曲线](analysis/CURVE.csv)、[32条配对结果](analysis/PAIRED_EXAMPLES.csv)。

这是不同优化目标在一个固定训练面板上的条件比较：direct拟合内部teacher-forced驱动SSE，BP直接优化完整自由动态的任务CE。相同profile、可训练支持和约束不使两种目标等价。此结果不能证明BP或编辑在其他任务、规模、精度或预算下普遍占优。

## 实际执行与资格

### 编译原件与修订

第一次std-only Rust1.95/opt3编译在LLVM coordinator创建工作线程时出现EAGAIN、rustc101，原失败完整保留。第二次仅增加codegen-units=1，采用新create-only目录，实际exit0。未改forward、梯度、数据、编译优化级别或内存预算，没有第三次编译。

实际ELF为4,533,264B，SHA256为2f3624aa4845712bc73cbdd05efbcfda48c83030a7ef2cea588d766dfac81242。当前源码/input manifest为8681bb5a464107b9f7157d24964dd8690a9cc75bab1aa8470b37213a2cd7c652，12个文件前后全部一致。ELF及共享库的原ROG路径、device/inode和完整SHA保存在[RUNTIME_PIN](compile-codegen1/build-v3-codegen1/RUNTIME_PIN.json)；本包不嵌入4.5MB ELF或系统库，也不复原任何retired target。

candidate-v1、candidate-v2及所有历史协议按冻结时原字保留。其“SOURCE_ONLY”“未执行”等字样描述各自封存时刻；当前结果由后续权威运行记录提供。V2只补了80步长度先验检查及实际工作量完整性门，没有改变数值算法。

### Q：已完成的数值资格

唯一job 1a29e826651-d253-b6c3权威exit0，未取消或超时。484检查/0失败，实际763个226 forward、另1个166 forward、3个有效VJP和240 reverse steps。388条导数检查由368坐标、4方向、16个gain-floor单侧判定组成，两个预冻结h都判定，没有选最好h。原始结果、两个梯度矩阵和完整2015事件均保留在[Q记录](qualification/qualification-q-v1/science/RESULT.json)。

Q先核原/新输入和retained trace都为80，再逐步比对零扩展的初始、80步和最终位语义。额外覆盖新60系数在零初始化时仍有梯度信号、134冻结位、gain-floor投影及预定非法输入拒绝。这是固定已曝光position17、两个指定模型及floor模型下的数值资格，不能扩大成全参数域证明。same-piece检查明确限于源码枚举的clip、sigmoid/target、B3 floor与指定phase分支，并非枚举libm内部全部浮点路径。

Q V1运行器的既有目录错误落盘问题在执行前由root静审发现，V2仅增加run_created_here保护；V1未执行。实际Q采用V2 SHA52fc64e15299051c90cc4af386c4db5dd3f396c248fd8282ad2ce6136abaf3f0。首次main镜像请求的MCP超时及只读传输超时记录保留，未被写成科学失败或触发重复科学运行。

### T：唯一完整训练事件

唯一job 1a29e8f56fa-d253-b7cd权威exit0，managed/native均COMPLETE，未取消或超时。实际800 forward、768 VJP、61,440 reverse steps和64,000 forward steps，计数门通过。原始结果见[T原记录](training/training-t-v1/RESULT.json)，完整native文件位于training/training-t-v1/science/。

完整保存25份226参数、24份4×23梯度、768条训练样本记录、32条固定endpoint预测。只读回读另核：

- 25份参数中原134个冻结位置与原166 initializer逐位相同；
- 25份参数全部有限，原8个upper有效gain均不低于1e−8；
- 24份梯度的4×23形状与有限性全部成立；
- 第0份226参数与既有direct实验的EMBEDDED226逐字相同；
- 每轮原32条顺序、标签和全部已保存CE聚合与原记录一致。

[只读回读脚本](analyze_saved_training.py)没有加载模型、执行前向/反向、重新拟合或改变参数。它验证保存的原字与字段，不替代Q的实际数值资格。重放时应创建新的包副本，并把该副本的预生成analysis目录另行保留后运行；不得覆盖原封存目录。

## 成本与不能省略的部分

[成本台账](COST_LEDGER.json)逐项保留实际字段与范围。

| 本轮BP阶段 | 实际child CPU秒 | 实际child wall秒 |
|---|---:|---:|
| 首次失败编译 | 0.661939 | 0.672425938071683 |
| codegen1成功编译 | 1.104052 | 1.1229729319456965 |
| 唯一Q | 0.371765 | 0.38486751494929194 |
| 唯一T | 0.657969 | 0.7129618918988854 |

这些是不同事件的实际子进程计量，不能把T的0.657969秒写成完整研究或端到端系统成本。metadata检查、封包、网络、源码审阅和共同warm-start祖先不包含在这些child小计；它们没有被假定为零。

Q和T记录的children峰RSS分别为22,952/22,836KiB，但各自before_native已经相同，所以不称单独测得的native模型峰RSS。512MiB地址空间上限、外层MemoryMax与实际RSS始终分开。T使用1CPU/nice19、CPU120秒/wall180秒、科学单文件4MiB/总输出32MiB；没有扩大原合同。

既有固定direct的96次native forward验证child CPU为0.095638秒，**它不是direct训练总耗时**。原16面精确Fraction SSE事件另实测child CPU4.657355秒，包含该精确实现的矩、求解、验证和输出，但不包含更早target/feature/forced-state生成。二者原始台账在direct-reference中原字保存。原warm-start已用BP；P15目标生成还涉及标签CE解析输出梯度、固定读出逆问题和内部collocation目标。这条路径不能称全链gradient-free。

精确有理oracle与f64 BP的算术精度、验证内容及目标不同。当前记录支持定位实现成本，不能直接给出普遍训练加速倍数；后续普通f64共享分解必须保留对oracle的验证成本，并另行冻结同质量比较规则。不得把已看见的曲线中某一较早点事后当成预先约定的停止策略。

## 数据、目标与可推广性边界

32条样本沿用原round0 roster，所有输入、标签、initializer和direct面选择均已曝光。官方train/dev/test历史已参与更早工作；不得给同一文件剩余行改名成为“新盲测”。本轮没有新的确认样本。

P15的y不是已经实测的外部AI agent轨迹，而是内部标签CE解析梯度→固定读出逆问题→forced collocation所构造的驱动目标。完整来源审计见[冻结来源说明](provenance/NATIVE226_CONFIRMATION_AND_BP_20261221_ZH.md)。本轮还没有证明用户越多会自发形成基础模型、自动组织出有效Circuit、产生部署期收益或兑现任何链上支付。

## 包内容与完整性

- candidate-v1 / candidate-v2：原始源码、输入、两个候选、覆盖修订及全部冻结协议。
- compile-first-failure / compile-codegen1：失败与成功编译原件、资源和实际运行库绑定。
- qualification：Q所有原始事件、梯度、结果、权威H记录及历史运行器。
- training：T所有参数、梯度、曲线、预测、结果、原launcher及权威H记录。
- direct-reference：固定既有direct结果、原零扩展/编辑参数、64份原样本预测及原SSE/forward成本原件。
- analysis：只读保存数据汇总；不是新增科学运行。
- PACKAGE_MANIFEST.json：全部regular文件的路径、字节数、SHA256；归档另由成员逐字核对。

这里的完成状态只覆盖本次明确的Q与固定T合同。发布、生产安装、新任务泛化、f64优化器资格和多用户系统收敛仍是分别需要证据的事项。
