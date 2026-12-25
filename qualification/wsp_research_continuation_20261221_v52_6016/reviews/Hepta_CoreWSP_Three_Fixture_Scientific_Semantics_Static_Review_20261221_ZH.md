# CoreWSP 官方三例复现：独立科学语义静审

结论：在本次完整阅读的六份科学源、官方 evaluator/network/contract、三个固定 program、元数据及最终 METHOD 范围内，未发现阻止一次有界复现的科学语义缺陷。该结论不是实验已执行、不是独立云封套准入，也不是完整论文或 HeptaTrader 质量结论。本审阅没有 import 目标，没有执行 build、forward、AUC、fixture、模型、优化器或测试；没有改动任何源码。

## 1. 来源与审阅范围

官方 commit 固定为 `996acb066e45753a0e597afefd0709a8b194ee98`。`byte_binding.py` 逐个核 37 份原件和固定 38 成员 ZIP：25 个 Git 原件另校 Git blob，12 个 release fixture 另保留来源类别。原 manifest、完整 ZIP、总字节及命名空间均绑定。准备期间这里只读源和文件字节，没有调用 materialize 或 loader。

最终 cloud 版本中的 byte_binding、capture_official、compare_results、run_reproduction、evidence_parts 与首先阅读的版本逐字相同。最终 runtime_profile 为 5014 B / `15ecf87875b8c0bbb052ba258c1e3bb663c34984e368994700c355bff8fba59c`；已全文阅读其 os.uname 版本，没有沿用旧 platform.platform 的潜在派生 uname 路径。完整 19 份审阅文本的路径、长度和 SHA 在 SOURCE_SCOPE_AND_PINS.json。最终协议只读本任务相关元数据；云入口、正常提交与回收资格仍由根节点完整准入。

## 2. 真正执行的调用次数

官方 rounds.evaluate 的控制流是每个固定五折 task 先 load_program/load_task，再按原 folds 的顺序：一次 run_build 调用 build，紧接对应留出折的 network.forward。五折结束才计算五个 fold AUC、一个 pooled AUC 和一次 mean-fold 归约。full=True 再调用一次全 development build，记录结构和耗时，不再对这个末次模型 forward。

因此完整三例是 3 evaluate、18 run_build、18 真实 build delegate、15 forward、18 AUC，外加 3 次 mean-fold 归约。三个数据集为 3333、667、499 行；每行作为留出一次、作为五折 build 输入四次并参与最后全 development build 一次，所以留出行数 4499、build 行次 22495。这个推导来自固定调用结构，不是执行新数据计算。

capture_official 的方法替换只拦截原函数边界，再转发保存的原函数对象；官方 run_build 的 X/y copy、600 秒原内部限制及 network.check 都仍存在。新增环境的 45/46 秒进程硬限制更紧，不能用官方 600 秒作为追加预算。build 真实开始/返回与外围 run_build 开始/返回分开。三个 program 本身均没有 network.forward，也没有调用其他模型，因此15个包装 forward 覆盖本任务的全部新网络评估。

每次返回模型保存一次 NPZ并完整重读，共18次序列化、18次 readback；这不应再算18次build。三个 locked network只通过原from_npz加载和参数比较，额外 forward 为0。compare_auc 每例比较五折、mean及pooled，共21个标量比较，但没有再次调用AUC，不能混成21次评分。

失败前缀须区分 intent、started、returned。特别 locked_model_loads 在 from_npz 之前加计，异常路径只表示尝试加载，不能读成已成功加载；完整成功仍要求无异常、三个case完成及全部后验。原before事件已明确不证明目标调用发生。

## 3. 数据折分与程序含义

官方 folds.npy 原字不变，程序只收到对应另四折的 X/y copy。包装器绑定五个fold、标签类型、两类覆盖、列顺序和留出位置原字；OOF 和每次fold score逐字复用，不从锁定网络生成替代分数，不重分折或导出新数据。只核调用形状之所以可接受，是因为原 evaluator 的全部源字和这些原输入共同固定，原代码明示按同一 mask 分割。

churn 用固定四规则及类条件极值间隙、平滑概率构造网络；credit_g 用预定分箱和类别平滑 WoE；blood 用固定 donor/recency分组、分位中心及平滑 log-odds 构造门和折线。三份源未包含梯度、迭代拟合、矩阵求解、自动配置搜索或比较评分后择优。它们确实根据标签统计计算新前处理与参数，不能把零梯度说成零计算或零数据依赖。

这些是预先选定、已公开的 development fixture 程序。固定复现有助于核对方法和实现，但不是新未见测试集，不覆盖整个论文30任务，也没有重新运行LLM生成程序过程。其他研究的 Hepta 权重、177世界或Fresh6没有加入这个输入域。

## 4. 参数和质量比较

官方 network 使用原 preprocess 后的顺序层运算，隐藏层 ReLU，末层返回单logit。序列化完整保留所有W/b和preprocessing JSON；readback检成员集合、dtype、shape和全部数值字。最终比较分别报告完整结构/数值字相等与预定1e-12绝对容差。容差不能升级为位同；新的NPZ容器时间戳/压缩字节不要求等于官方容器。

前处理结构按解析JSON比较，数字按F64字及绝对误差比较，非数字字段和列表顺序保持。官方 params只计层W/b；它不等于全部统计表示的复杂度，类别表、边界、knots等仍在前处理内。正式结果同时保留原pre_values/完整pre；不得只用34/46/210个层参数把所有前处理容量隐去。

官方flags和ok原样记录；flags equality单列，不作为所有历史元数据等同的捷径。一次数值不一致会产生明确比较负结果而继续原固定三例；模型/资源/保全异常停止，不自动改变程序、容差、环境或选择别的例子。

## 5. 成本及完整保全

内层build计时包含于run_build_inclusive，全部阶段又包含于worker。官方CV timer在包装后包含序列化和证据I/O等开销。序列化/readback、forward、AUC、比较另留阶段记录，不能相加为互不相交的总CPU，也不能与原summary作者时间直接构造速度比。load/验证之外的包装开销最终在worker/source成本内；阶段表不是完整互斥分解。

before_import先核新Python原文件、五包完整分发元数据和真实资源上限，再import科学依赖。随后实测BLAS/OpenMP单线程和Arrow CPU/IO各1线程，记录选中镜像前后完整SHA。该选集不是整个OS闭包，RECORD也不是签名。没有用元数据成功预先保证45秒/1GiB必足够；失败应按实际前缀保留。

45个逻辑对象的原字上界20,840,448B，写到六个各≤4MiB且有32B头的连续分片。只有完整写入和fsync后才将对象加入索引，部分write产生poison并禁止继续该流；关闭错误和缺件会阻止完成。finish重读全部分片与逻辑对象，之后单独写INDEX/RESULT。模型容器、fold logits、OOF和比较结果均保留，未索引尾部不冒充完整模型。

运行结果必须联合entry/source/正常provider终态和完整产物判断。RESULT写入或回读失败可使返回状态失败，即使其先前构造的内存布尔曾为真；不能只凭一处字段推断完整复现。新冻结METHOD对此已作明确限制。

## 6. 静审结论

调用数、折分、质量比较、零额外forward、成本范围和失败前缀在已读源中一致。没有发现需要在执行前修改科学算法的阻断。执行是否成功、数值是否重现，仍需唯一实际任务的全部原件；本报告没有给出任何尚未发生的AUC、模型质量或速度结果。
