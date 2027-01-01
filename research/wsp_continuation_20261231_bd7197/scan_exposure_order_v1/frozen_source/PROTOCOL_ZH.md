# SCAN：教师暴露 × 批次时序的单次执行协议 v2

## 1. 问题与当前结论

本协议增加三个固定训练轨迹，补齐原主学习率 0.001 的 2×2 因子表。它要回答：在原父模型、相同 257 个可改 F32 坐标、相同 Adam 配置和 300×65 次样本槽位下，扩大到已保存教师样本的暴露，以及反转同一批次序列，各自改变了多少本 session 的最终正确数。

旧实际暴露实验已记录原主臂 lr=0.001、step300 的 new=2317/2568、old=996/1000；直接编辑为 2563/2568、996/1000。预声明的另一个学习率 0.01 在 step300 为 2489/2568、996/1000。它们的完整保存证据及原实验成功不因本增量而改变。原数据独审最初只核保存结果和字节；后来 Root 的独立 gold data-only 作业成功，现已由 Root 取得实际 GOLD_MASK_ORDER.npz（3694594 B，SHA256 e939a139f5cb173264145febad80096b72cee25c51d01a155f8127054bf5d59e）。本次只读该原件并核官方 sealed canonical identity，不重建数据。

这是已公开结果之后提出的机制研究，不能倒称原始预注册。新三臂的定义必须在任何新增轨迹执行前整体冻结；没有根据其测试结果的二次调参。

## 2. 两因子与四格

E1 使用原保存的 teacher_dataset.npz：13203 条旧文法父模型硬标签、964 条固定映射的含 jump 教师样本、尾部 65 条原官方 gold。总共 14232 条。不得重跑原教师 forward、重新排序、重新拟合标签或再生成文法。

E0 是一个明确、无标签依赖的“仅原 65 gold”折叠对照。对原 batch_row_indices 中的每个行号 i：
- 若 i<14167，替换成 14167+(i mod 65)；
- 若 i≥14167，保留 i。

E0 因而只取原 65 个训练 gold 的 x/y，但每步仍是 65 行，每条轨迹仍是 19500 行槽位。折叠后 65 条的次数由原保存 schedule 决定，必须保存 histogram。它不是完整均匀 full-batch 对照，也不声称每条 gold 完全等频。

O0 保留原 300 个完整 batch 的时序。O1 将这 300 个完整 batch 倒序，batch 内 65 行顺序不变。E 的行号替换逐元素作用，因此与 batch 倒序交换。

| 单元 | 暴露 | 时序 | 本次处理 |
|---|---|---|---|
| E1/O0 | 原教师 + gold | 原次序 | 继承原成功主臂，不重跑 |
| E0/O0 | 仅 65 gold 的固定折叠 | 原次序 | 新轨迹 1 |
| E1/O1 | 原教师 + gold | 完整 batch 倒序 | 新轨迹 2 |
| E0/O1 | 仅 65 gold 的固定折叠 | 完整 batch 倒序 | 新轨迹 3 |

step300 时，每个 E 水平下 O0/O1 的样本多重集合、batch 大小、步数和监督 token 数严格相同。step10/30/100 的前缀样本多重集合不同；这些点只作固定曲线，不能解释为同曝光量的纯顺序效应。所有行必须实查恰有 48 个原 OUT 监督槽，包括 END padding；每臂 936000 个训练监督 token 槽位。

E 的变化同时改变输入支持、硬标签来源和 gold 权重。这是一个暴露/重加权组合效应，不是独立的“父标签质量效应”。该限定不能在结果解释时省略。

## 3. 方法、环境与唯一数值路径

唯一学习率为原预声明主值 0.001；没有因 0.01 的测试分数更高而选它。三个新轨迹均从原父 canonical SHA 9cee872c639d5d419cf759c9cff80ec86462b5533fdb64252220efd0a93126bc 开始，Torch seed=0，300 步，检查点 10/30/100/300。

保留官方 SG.rebuild、SG.seq_parity、SG.token_loss、T.export_seq_params 与原 NumPy forward 原字。新循环和旧实际暴露研究一样是显式 mini-batch adapter，绝不称为原未改的 SG.adam_checkpoints。保持 eval 模式、Adam betas=(0.9,0.999)、eps=1e-8、weight_decay=0、foreach=False。无 clip、无投影、无 restart、无新增候选搜索。

实际模型共有 70 个数组、803975 个 F32 参数。可改位为 tok_emb.weight[7,:] 的 128 位、head.weight[3,:] 的 128 位、head.bias[3] 一位，总计 257 位。三个含这些位的张量共 3079 元素；二者不可混称。每个 snapshot 要逐 F32 原字核其余 803718 位保持，参数有限，变化支持不超过 257 位。

每个新轨迹独立重建同一父模型。保存检查点时额外复制导出的数组防止后续更新别名污染；复制不改变 F32 值，不增加 forward。首末步梯度诊断复用已返回的 backward，各保存 257 位和对应 batch 行号；诊断范数另计，不增加 loss/梯度计算。

复用旧 E1/O0 的前提是同一完整原输入闭包与实际环境。计划路径仅接受原 Python3.12.3、NumPy2.3.5、Torch2.9.1+cpu、4 intra-op / 1 inter-op，以及原 INPUT_FREEZE 的关键运行库身份。新的 Dec9 Colab Python3.13/Torch2.14 环境不是本次的等价环境。若实际环境不匹配，停止并另行预注册所有四格；禁止自动换环境后仍把旧格当同环境数据。相同库哈希与设置不构成全系统确定性证明；复用跨时间的旧格仍须披露单次运行、浮点后端/调度未完全可重复的限制。

## 4. 测试资料的使用顺序

新 train kernel 不接受测试 reader、测试数组或测试评分 callback。必须完成三轨迹、12 个坐标档和 fit 记录、三轨迹记录、计数核验与 ALL_TRAINING_AND_CHOICES_SEALED 的 create-only 写入和 fsync 后，才能调用绑定的保存 gold NPZ loader。

测试来源必须是已经成功的独立 SCAN gold audit 的原 GOLD_MASK_ORDER.npz；读取其实际 descriptor 和配套顺序证明。不得重新调用 test_rows / build_condition_splits、再做 Generator 或排列。应按 part/idx 恢复官方 new=2568、old=1000 的原排序，且与独立审查的 TEST_ORDER 逐项一致。

父模型和直接编辑不重评估：继承已保存 predictions.npz 与其独立 gold 核查。只给 12 新 snapshots 各运行原 NumPy forward 并保存 24 份 prediction arrays。整个 public grammar 曾被原程序枚举，新测试输入并非“从未见过”；冻结先后只能阻止本次用 gold 选参，不能恢复未知数据性质。

## 5. 预声明统计

主统计只取 step300。对 new EM/old EM 各报告四格整数正确数及各自固定分母，再报告：
1. 每个 O 下 E1−E0 的暴露组合差；
2. 每个 E 下 O1−O0 的 batch 时序差；
3. (E1O1−E0O1)−(E1O0−E0O0) 的交互项。

差以精确整数分子和分母保存，百分比只作显示。次统计保留官方 token accuracy、construction 分组、父模型 flip/retention 和所有固定检查点曲线。所有 12 新检查点均报告；不输出“测试选择赢家”，不把中间最好点代替 step300。

这是同一公开 session 的固定干预，不是多个独立 seed 或独立问题样本；不给独立重复试验的置信区间，不把配对测试行当多个独立训练实验。若某格失败，保留失败前缀，不补跑，不计算完整 2×2 因子结论。

## 6. 新增计算账

只计本次三条新轨迹，旧科学与教师生成成本分别继承，不相加冒称全部新测量。

- 训练 forward/backward/Adam update 各 900，58500 行。
- checkpoint loss forward 12，780 行。
- 原 65 行 Torch/NumPy parity 各一次；Torch 内部一次基于已读原 SG.seq_parity 源计，不说每条输入已全面资格。
- Torch 总模型 forward 913，59345 行；train+checkpoint 可逐调用记账，parity 的一次内部调用注明源码推定。
- Torch manual_seed 4、模型构造 4；构造器 RNG draw 未完整仪表，不能说 RNG 总成本为零。
- 梯度掩码 2700 次；6 个梯度向量，共 1542 个 F32 诊断词。
- 12 个新权重坐标 snapshot；新增 NPZ 20 件 = 1 schedules + 6 gradients + 12 coordinates + 1 predictions。
- NumPy 原 forward 49 次、42881 行；其 CHUNK=512 内部 97 块由返回行数与原源推定，不是新增插桩。
- 新教师 forward=0、新 test builder=0、新 schedule Generator/排列=0。
- 三个 schedule/histogram 的构造和验证、原字 hash、metrics、I/O、archive 全部属于本次总成本；不把 wall 减去模型区间叫纯 readout，也不把未知上游 LLM/program 搜索成本写成零。

建议沿原受审 owner 的 600 秒成功 / 604 秒清理 / H605 秒、CPU quota4、物理内存2GiB、线程4、AS8GiB与CPU2400/2401进行单次新任务。此为待 Root 绑定的资源上限，不是已运行时间或自动取得的执行许可。需在新 owner 内实际核 H/cgroup/环境，不允许通过扩大上限补救失败。

## 7. 与直接编辑比较的可识别边界

该对照能拆开特定教师暴露组合与 batch 时序，不能单凭结果证明“直接编辑比梯度更优”：
- 直接程序使用完整 logits、margin、centroid 与 floor 运算；硬标签 CE 不复现全部中间统计。
- 若同样给出父权重和全部输入，这些统计在数学上可由它们确定，故不能声称两方法之间存在信息论不可访问壁垒。差别在算法使用的统计、归纳结构及计算，不是凭空的信息不可得。
- 三轨迹与旧格的步数、batch 槽、监督 token、修改支持相同；计算图和实际 wall/CPU、历史搜索成本尚不相等。
- 固定 300 步 Adam 不是 257 维编辑域的全局最优，也不是所有梯度法上界。
- 结果不推导 Hepta checkpoint、交易收益、Call/Put、Continuation Q 或 NDU 的任何提升。

## 8. 完整 owner、来源预检与单次执行门

本 v2 将 v1 的数值 core 接入实际 worker、独占 supervisor 和 create-only metadata 物化器，保留 v1 未执行源字节。所有新增源码仍未做数值执行；只有编译前的静态制作。

物化器接受一个固定 SHA256 的 stdin 包，只在新 task 创建 15 份来源文件，fsync/readback，compile 6 份 Python 而不执行。它对原355项和13项保存输入共368个不重复路径逐SHA两遍核验；13项包括教师/schedule/旧 predictions、旧主臂坐标与实际终态、gold 原件。原 111636B INPUT_FREEZE 原字保留。92项运行库键（509530546B，含原 Python ELF）必须等于原冻结清单；通过 dist-info 查询 NumPy/Torch 版本，不 import 两个框架。metadata 预算为60秒成功/62秒硬尾、CPU30/31、AS256MiB；H65秒、1CPU、512MiB。不存在的或改变的原件使本次物化失败，不自行获取、修补、回退或重试。

正式数值配置必须同时绑定：新 SOURCE_FREEZE、原 INPUT_FREEZE、新 SAVED_INPUTS、真实 metadata receipt、独立最终 review 与 Root 的一次授权。模板 execution_admitted=false。Root 提供唯一 science key 和新 execution_once；存在即拒绝，不续跑 UNKNOWN。研究类型与固定编辑不会因为旧成功实验而自动准入。

supervisor 继承已实际运行过的 SCAN owner 的完整生命周期：
- 自身独占 subreaper，开始时无子进程；
- SIGALRM/SIGTERM/SIGINT/SIGXCPU 作为异常；Popen 与 PID 登记屏蔽这些信号；
- 只一次 Popen，新 session/PGID；子设置限额后恢复信号，worker 在入口安装 handler；
- WNOWAIT 留住 leader，先最终 PGID 清理，再直接 reap；任何本次收养子也用 pidfd 清理；
- 成功依赖真实子 exit0、全部子回收、无非预期子、源/原355/保存13字节保持；
- 600秒成功、604秒硬清理、H605秒；CPU quota4、MemoryMax2GiB、子AS8GiB、CPU2400/2401、自身20/21；
- 最终64MiB/4096文件上限包含 manifest 与 owner terminal。最终日志各≤1MiB，回执 fsync 后再检查成功时间/CPU门。

owner 不用 GNU timeout，也不改系统全局服务。H 外层由 Root 发出；本包不调用 H。输出包后续只读归档的成本另计，不把 owner 的 prefix elapsed 当含传输/归档的端到端总成本。共享原下载、旧暴露实验和新准备的重叠/缺失区间明确保留，cost_ledger_closed=false。

## 9. 主格复用的实际一致性

正式 worker 在任何新增训练前逐字确认旧 RESULT、旧 owner/worker 成功终态、原0.001/300主格，以及旧实际环境与本次配置相同。它只解码旧主格的3个坐标数组，在原父参数的私有副本中还原257位并核其 canonical SHA；此处没有旧主格 forward 或优化。

完成新12头与 seal 后，仅从既有 gold NPZ 解码7个数组、从旧 predictions 解码父/直接/旧主格的6个数组。gold 去除附加 mask 后须等于原官方 TEST_SHA；必须按官方 new2568后old1000的原序分割，idx严格递增，48个OUT与mask逐项一致。对父/直接/旧主格的完整官方 readout 用保存预测重算并与旧 RESULT 完全相等，不调用旧模型。

新12头的24个预测数组和上述6个旧预测数组额外作整数EM/token核对，共30数组、53520行、2568960监督槽位；这是保存数组算术，不是新模型调用。其结果用于精确四格差。新显式 np.load 共5次、22数组（teacher3/schedule3/oldcoordinates3/gold7/priorpredictions6）；官方 load_instance 的内部NPZ/导入工作单列，不能把5当所有库I/O总数。

旧 source、旧科学成功记录及旧审计仍原字保留。任何来源、旧主格一致性或资源门失败，都保留失败前缀与实际下界计数，不静默降级为“完成但无结果”。

## 10. 尚需真实前置的状态

源码/协议已足够送独立静审和一次 metadata 物化，但当前没有新 host metadata、没有最终独立 true review、没有 Root true 配置。new_science=0；源包不能自行签发执行。metadata 成功后 Root 再按绑定的独立 review 派唯一数值请求。原目录未执行，Root 对新请求保有唯一派发权。

本研究仅使用原公开 SCAN 合成资料；没有 Pocket 权重/行情/标签、金融订单或生产模型写入。绝不改动 Git refs。代码中的回调现在只由冻结 worker 注入原 forward/predict/metrics、create-only fsync writer 与固定保存 gold loader；这仍不是任意恶意调用者的 OS 沙箱声明。
