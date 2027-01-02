# Digits V1：共享 Gaussian 解析输入场的冻结实验结果

本次完成真实手写图像上的一次预冻结实验：共享解析场在独立 test 上正确 **492/497（98.993964%）**，validation 选出的最强基线 RBF-SVC 为 **495/497（99.597586%）**。共享场通过预设 2 个百分点非劣性门；这不等于分类质量、概率质量或端到端成本优于 SVC。

## 1. 冻结顺序与可追溯来源

| 冻结对象 | 已存在的 GitHub 提交 | 对本实验的作用 |
|---|---|---|
| Gaussian 场实现 | [469485c3](https://github.com/TrillionniumFoundation/hepta-private-ci/commit/469485c3f54dca0588107ddccf00bd956819f2f1) | 固定 `GaussianField`、`fit_readout` 与 NumPy binary64 profile |
| 协议、split、中文协议 | [13020cbc](https://github.com/TrillionniumFoundation/hepta-private-ci/commit/13020cbca9045033f9c9b0c0b8372d88e4b6cf4c) | 在模型拟合及 validation 选型之前固定数据边界、网格、指标、门槛 |
| 五模块 runner | [a29c5e7b](https://github.com/TrillionniumFoundation/hepta-private-ci/commit/a29c5e7b67d569e7227198642e903787cfcc380b) | 在执行之前固定准备、拟合、独立测试与成本记录源码 |
| 完成选型的候选及数据包 | [230edfb1](https://github.com/TrillionniumFoundation/hepta-private-ci/commit/230edfb1d57710c279d0c2196425d57ca0e1ecbf) | 在最终 test 开始之前固定 PCA、中心、readout、基线及温度 |

`DIGITS_V1_PRETEST_FREEZE.json` 记录阶段为 `complete train_validate; final test not started`，当时 test 标签解析数与 test 评价数均为 0；最终 test 外层 receipt 明确绑定 `230edfb1…`，且实际命令传入预期 candidate/protocol SHA。首次执行的 `TEST_STARTED.json` 为 create-only 标记，首次 test 只执行一次，无重新拟合或 test 引导的调参。随后执行环境重置导致原始 post-test 文件丢失；固定模型恢复性重放是第二次物理预测执行，仍属于同一个冻结实验，详见第 8 节。

| 原始工件 | SHA256 |
|---|---|
| `protocol.json` | `991d2f5535951f6c6eee5bdd48fcf567c57751b0ebeaa25b7968b93b79e217e4` |
| `split.json` | `afb75c181ea4ea95ff69850b322fa7ab03abecb3901149da787f1374d9225bce` |
| `CANDIDATES.json` | `383f616232cc0a668f7ff9bf8a569d244c1657531e0a56dc12cc2d74bf710089` |
| `TRAIN_RESULT.json` | `443f7a5855d0fe03607c2f002127467ee59033f987ece89566950a2553e0956d` |
| `TEST_RESULT.json` | `30484c5a9c6fc3ba97b8920b9329006de76eb1b1721ee4402b7930ca6f84d686` |

以上身份来自原始执行记录；其中原始 `TEST_RESULT.json` 当前未恢复，保留其已观测 SHA 不等于声称持有原文件。不能在保持旧 SHA 的同时重新排版 JSON。预冻结 ZIP 为 `PFT_Digits_V1_Pretest_Frozen_20270102.zip`，631,446 B，SHA256 `b1a7199c51d92bbfeaed7b9c839bcdf1fa51191e1ca9e7721f1c78877b06d0b9`。

## 2. 数据、encoder 与信息边界

数据来自 scikit-learn 随包提供的真实手写数字 `digits.csv.gz`：1,797 张 8×8 图像、64 个取值为 0–16 的像素、10 类。原压缩文件 57,523 B，SHA256 `09f66e6debdee2cd2b5ae59e0d6abbb73fc2b0e0185d2e1957e9ebb51e23aa22`；本次无需模型下载或合成标签。

split 只按图像字节分组及固定 SHA 顺序确定，不按标签分层；未发现完全重复图像，train/validation/test 为 **1000/300/497**。split 的原始 preparation provenance 保留在 `source_script_sha256`；之后只调整 compact 序列化，JSON 值与行号未变，现行 serializer 身份在外部 receipt 中另记。

输入先除以 16；PCA32 使用 full SVD、无 whitening，只 fit train。全部应用固定公式 `((pixels/16)-mean) @ components.T`。validation 用于候选和 decoder 温度选择；首次执行时，test 标签直到最终评价才解析；后续恢复性重放另行记录标签读取与成本。未合并 train+validation 重拟合。

中心只从 train row-id 的固定 SHA 顺序取前 64/128/256，形成嵌套集合；`d_med` 是最大 256 个 train 中心之间正**欧氏距离**的中位数，实测 `2.9526928406957946`。它不是平方距离，也不使用 validation/test 的几何统计量。

这是固定样本 holdout；随包数据没有本实验可用的逐行 writer 身份，不能称为 writer-disjoint、分布外或大模型数据评测。

## 3. 解析场、直接拟合与冻结选择

对 PCA 状态 z，用共享 Gaussian heat basis 得到 `Phi_j(t,z) ∝ m_j exp(-||z-c_j||²/(2w(t)))`，归一化后 `Y_s(t,z)=Phi(t,z) B`。同一个 B 供全部新输入使用；这里没有为每个 test 输入单独拟合 readout。

`w(0)=a*d_med²`，`a∈{0.25,0.5,1,2}`；`ell2=w(0)/2`、`sigma=sqrt(w(0)/2)`、`nu=sigma²`、horizon=1，因此 control lambda=1。所有基线核宽使用实际 binary64 的 `ell2+sigma²`，质量 m 全为 1，初始 B 为 0。

共享场 3 个中心数 × 4 个方差倍率 × 4 个 ridge（`1e-8,1e-6,1e-4,1e-2`）共 48 候选。每候选直接 SVD 求解 `0.5*mean(||Phi B-one_hot(y)||²)+ridge*||B||²/2`；没有显式矩阵逆、神经 BP 或梯度优化循环。

同 PCA 上另有 linear ridge 6 候选、RBF-SVC 16 候选、未归一 Gaussian RBF ridge 48 候选，共 118 次逻辑拟合。每方法先按 validation 正确数及预定 tie-break 选模型，再从 7 个固定温度中选 validation NLL 最低者；总计 28 次温度评分。分类始终使用原 score 的 argmax。

| 方法 | 冻结超参数 | 温度 | Validation 正确数 / accuracy | NLL | Brier sum |
|---|---|---:|---:|---:|---:|
| Shared field | K128；a=0.5；ridge=1e-8 | 0.1 | 296/300；98.666667% | 0.063326760 | 0.024943216 |
| RBF-SVC | C=10；a=0.25 | 0.2 | 299/300；99.666667% | 0.038378373 | 0.006671769 |
| Unnormalized RBF ridge | K128；a=1；ridge=1e-6 | 0.1 | 296/300；98.666667% | 0.057581825 | 0.023578913 |
| Linear ridge | ridge=0.01；截距不惩罚 | 0.05 | 279/300；93.000000% | 0.256207756 | 0.109533389 |

表中数据来自冻结 `CANDIDATES.json`。BSDE 的语义 Y 是原始 score；softmax/temperature 是后置 decoder，未声称解码概率仍满足同一 BSDE。

## 4. 独立 test 结果与预设非劣性门

| 方法 | Test 正确数 / 497 | Accuracy | NLL（nats/样本） | Brier sum |
|---|---:|---:|---:|---:|
| Shared field | 492 | **98.993964%** | 0.060093498 | 0.024323953 |
| RBF-SVC | 495 | **99.597586%** | 0.026701381 | 0.008926408 |
| Unnormalized RBF ridge | 490 | 98.591549% | 0.056368015 | 0.023969374 |
| Linear ridge | 472 | 94.969819% | 0.197169774 | 0.078166264 |

上述数值首先在原始 `TEST_RESULT.json` 的完成工具输出中观测到，并已由冻结模型恢复性重放完全复现。Brier 使用各类平方误差之和的样本均值，不除以类别数。首次 test 阶段四方法各预测一次；fit、温度选择与 test 引导参数变更均为 0。恢复执行的成本与次数另外列示。

预先指定的比较对象是 validation 最强基线 SVC。共享场减 SVC 的 accuracy 差为 **−0.603622 个百分点**；配对错误为共同正确 491、共同错误 1、仅共享场正确 1、仅 SVC 正确 4。

预设 paired bootstrap 使用 5000 次、PCG64 seed `2027010107`、percentile 95%、linear quantile；原始描述区间为 **[−1.609658，+0.201207] 个百分点**。下界高于预设 −2pp，所以 `noninferiority_gate_passed=true`，结合数值门得到 `bounded_test_acceptance_passed=true`。

这个区间按协议是近似描述区间；未把它升级为具有额外覆盖率证明的统计结论。它包含 0，点估计也偏向 SVC。共享场的 NLL/Brier 均弱于 SVC；相对未归一 RBF，accuracy 略高但 NLL/Brier 略弱，不能据此宣称归一解析场全面优越。

## 5. 成本：完整搜索与 winner 分开

下面是三个独立主子进程的外层 driver 计量，包含各自解释器启动与退出；不是相加内部嵌套 timer 得到的数值。

| 主进程 | Wall 秒 | Child CPU 秒 | 对应峰值 RSS 观察 |
|---|---:|---:|---:|
| prepare | 0.218816 | 0.187903 | 外层未登记 |
| train_validate | 25.982441 | 22.366086 | 265,048,064 B，252.77 MiB |
| evaluate_test | 7.860418 | 7.807800 | 208,302,080 B，198.65 MiB |
| 三主进程合计 | **34.061675** | **30.361789** | 峰值不相加 |

来源为 `digits_v1_prepare_driver_receipt.json`、`digits_v1_train_validate_driver_receipt.json`、`digits_v1_evaluate_test_driver_receipt.json`，并以各进程 receipt 核对 RSS。更早的标签盲 split 准备单独记录约 wall 0.203603 秒、CPU 0.203597 秒，不包含在此三进程合计。

| 方法 | 搜索 fit 次数 | 全部 fit wall 秒 | 全部 fit CPU 秒 | 被选 winner 单次 fit wall 秒 | 497 条 test 预测 wall 秒 |
|---|---:|---:|---:|---:|---:|
| Shared field | 48 | 6.958235 | 5.166142 | 0.045138 | 0.140747 |
| RBF-SVC | 16 | 1.175837 | 1.147827 | 0.079704 | 0.095887 |
| Unnormalized RBF ridge | 48 | 3.713296 | 3.318712 | 0.019101 | 0.012969 |
| Linear ridge | 6 | 0.014898 | 0.007154 | 0.001603 | 0.000069 |

上述 fit 子计时不含独立 audit、validation、encoder、校准及写盘；完整开销见外层表。共享场另有 audit wall 3.850241 秒、validation 0.790157 秒。winner 单点比 SVC 拟合快，并不表示完整搜索更快；本次 field 搜索和 test 预测反而更慢。test 的 field 调用实际 `evaluate`，包含 control/potential 计算，未进行仅 semantic 通道的性能优化。

实际分解为 **102 次 NumPy readout SVD + 1 次 SciPy PCA SVD**，无跨 ridge 缓存复用；PCA fit wall 0.010089 秒。SVC 16 次 fit 的二分类子问题累计 121,569 次 libsvm 迭代，不能把这些优化迭代写成“零计算”。共享场零 neural BP/零 gradient steps 仅描述算法，不表示无需 SVD、特征构造、数据读取或评分成本。

环境为 Python 3.12.16、NumPy 2.3.5、SciPy 1.17.0、sklearn 1.8.0；实际 native BLAS/OpenMP 均读回 1 线程，GPU 使用为 false。wall240 秒、CPU180 秒、峰值1GiB 是协议限额；实施方式为信号/soft CPU limit 加操作后检查，RSS 没有 OS 硬上限；外层 watchdog270 秒，本次均未触发。

内部进程 timer 结束于最后 receipt 写盘前，不能与外层重复相加。费用、能耗、物理网络字节未测，保留 null；源码开发、Git/Library 操作、云资源诊断、独立数学/Chain 集成检查不计入此 digits runner 成本。

## 6. Encoder、feature 与 readout 的实际尺寸

| 部件 | 逻辑尺寸 | binary64 标量数 / 原始数值字节 |
|---|---|---:|
| 部署 PCA mean + components | 64 + 32×64 | 2,112 / 16,896 B |
| 选中场中心 | 128×32 | 4,096 / 32,768 B |
| Gaussian masses | 128 | 128 / 1,024 B |
| 语义 readout B | 128×10 | 1,280 / 10,240 B |
| ell2、sigma、nu、T | 4 | 4 / 32 B |
| 选中场合计 | 中心、质量、B、4标量 | 5,508 / 44,064 B |

Encoder 与 field 必需数值合计 60,960 B，不含 decoder、结构元数据、解释器及运行时临时数组。`encoder.json` 实际 58,779 B，还保存 32 个 singular values 和 provenance；`selected_field.json` 实际 108,232 B。JSON 文本大小不能冒充裸参数字节或峰值内存。

选中模型每条输入产生 128 维特征、10 维 score。若把 Phi 存成 dense binary64，train/validation/test 的逻辑尺寸分别为 1000×128/300×128/497×128，对应 1,024,000/307,200/508,928 B；这是尺寸推导，不是实测分配峰值。

102 个 normal-equation 检查最大相对残差 `1.4271381955088582e-15`（门1e-10），48 个显式归一特征检查最大绝对差 `2.7755575615628914e-17`（门1e-12）。这些检查与分类质量分别记录；本报告只读取既有结果，没有追加拟合、重新评分或自动任务。

## 7. 反馈 H、Chain 接口与本结果的适用范围

本质量实验评估 base Gaussian family。另有 matched-feedback 包装，固定同一 basis 与 B 时仍有同一个 `Y_s(t,z)=Phi(t,z)B`，因此同输入的分类预测不因 H 本身改变；H 改变的是 forward drift `b=-nu*Y_c+H*Y_s` 和匹配 driver `f=-Z*H*Y_s/sigma`。不能用增加 H 声称已经取得新的 digits 质量提升。

另行完成的 Chain 应用层数值重现有真实证据：冻结的 1000 train 更新重现 B 最大差为 0，scalar stationarity 为 `3.9976990495087586e-17`；4 个无标签 validation 查询的全 u/Z 与反馈 driver 最大差为 `3.941291737419306e-15`；64 train、2 个保护锚点更新的保护变化为 `2.3256949751443434e-15`。

该记录是 `chain/integration/INTEGRATION_RESULT.json`，SHA256 `feda810e9b90f1efd80555810a929c1ec21d17949cbbc67123fcd63a49af79c2`，范围为冻结模型重现与指定点功能；其质量评价数、validation/test 标签解析数均为 0，额外 wall 6.305200 秒另记，未混入上述唯一 quality-test 或 runner 成本。

因此，本实验支持一个有限但构造性的结论：train-only encoder 后可建立一组跨输入共享的解析 Gaussian 场系数，用直接线性代数拟合并对独立输入计算输出，同时保留可审计的 FBSDE family 语义。它没有恢复历史大模型权重，也不需要以唯一恢复历史权重作为成功条件。

尚未由本实验确立的范围包括：foundation model/Transformer 全模型训练、token-level 语言任务、通用强耦合 FBSDE 的全局解、非平凡学习 H 带来的质量提升、跨 writer/OOD 泛化或稳定硬件加速。Chain 应用数值通过不等于原生模型采用、真实客户消费、资金支付、共识计费单位或新增 PoN 权重；集成 receipt 中 native payment=false、actual consumer use 未授权、additional consensus credit=0。

## 8. 执行环境重置、恢复重放与证据持久性

首次质量实验已经成功完成；随后 executor 重置，尚未上传的原始 post-test ZIP、原始 TEST_RESULT、逐样本输出和部分 Chain 集成文件从临时目录丢失。已经推送到 GitHub 的 pretest ZIP 与冻结源代码完整保留。原始完成工具输出另存为 ORIGINAL_TEST_TOOL_OBSERVATION.json；它保存当时观测，不能冒充丢失的原始文件。

基于同一个 pretest 提交 230edfb1… 恢复 25 个冻结文件后，执行了一个独立标注的恢复程序。该程序检查 candidate、protocol、encoder 和源代码身份，直接加载四个冻结模型；模型拟合、encoder 重拟合、超参数选择和温度选择均为 0。恢复执行额外读取 497 个 test 标签，四个模型各预测一次。

因此计数为：**1 个独立冻结实验、2 次物理 holdout 预测执行**。恢复结果没有增加一个新的独立实验，也不能用于再次选择模型。

| 恢复核对项 | 结果 |
|---|---:|
| 四模型整数正确数、配对计数 | 全部相同 |
| accuracy、NLL、Brier、bootstrap 汇总最大绝对差 | 0.0 |
| 新模型拟合 / 新选择 | 0 / 0 |
| 恢复 subprocess wall / child CPU | 4.159154 / 4.060115 秒 |
| 恢复 subprocess 峰值 RSS | 208,867,328 B |

恢复逐样本数组的 SHA 与原工具输出中报告的 test_arrays.npz SHA 相同，但原始逐样本文件本身已经丢失，未进行两个原始文件的逐字节比对。恢复文件均使用 reconstructed 或 RECOVERY 命名，不覆盖旧执行身份。

| 已持久保存文件 | SHA256 | 入口 |
|---|---|---|
| PFT_Digits_V1_Pretest_Frozen_20270102.zip | b1a7199c51d92bbfeaed7b9c839bcdf1fa51191e1ca9e7721f1c78877b06d0b9 | [GitHub pretest](https://github.com/TrillionniumFoundation/hepta-private-ci/tree/230edfb1d57710c279d0c2196425d57ca0e1ecbf/tools/parameter_field/gaussian_digits_v1/evidence) |
| PFT_Digits_V1_Recovery_Replay_20270102.zip | 2b32fc406ea7854cbc33db3ffcd43b2482858f0b2e3e39ae27c9789b2c2ce672 | [Library](https://chatgpt.com/library?file_id=libfile_fde3_f-84a2fb90e3688191b1e899b63886b995_8da960a3c0b48191a74898256d846263&account_id=personal) |
| DIGITS_V1_RECOVERY_REPLAY_RECEIPT.json | 3bd6f10a09701d0aaf6bc66037192250ecb5f9e38577860407b529f40722ab98 | [Library](https://chatgpt.com/library?file_id=libfile_fde3_f-6f50c38dbda48191912e416fae8c4005_8da960a3c0b48191a74898256d846263&account_id=personal) |

pretest 保存 118 个候选、PCA、场与基线模型、训练成本和源码；recovery ZIP 保存恢复的全部 score/probability/预测、bootstrap 数组、标准输出与 receipt。恢复成本不混入原先三主进程合计，也不把恢复过程写成首次实验的原始耗时。

## 9. 真实四分片聚合：相同全局目标与读出

使用冻结的 K128、32 维 encoder、10 维输出、ridge 1e-8，将 1000 个训练样本按原 split 分成四份，各 250 行。所有 worker 使用相同的零读出 parent 和同一固定基底。执行 4 次 worker QR、3 次 merge QR、1 次最终 ridge SVD；没有重新拟合 centralized 模型，直接与已冻结 selected_field.json 比较。

| 预定核验 | 实际结果 | 预定门槛 |
|---|---:|---:|
| readout 相对 Frobenius 差 | 2.922328981798724e-14 | 1e-9 |
| train score 最大绝对差 | 1.84297022087776e-14 | 1e-8 |
| validation score 最大绝对差 | 1.1532441668293814e-14 | 1e-8 |
| stationarity 验收残差 | 5.282397314198666e-16 | 1e-10 |
| 全局正则目标绝对差 | 1.3877787807814457e-17 | 如实记录 |

冻结模型目标为 0.06395758146625398，聚合结果为 0.063957581466254。所有门槛通过。四份 payload 共 618,478 B；功能计算 wall 0.459752487 秒、process CPU 0.393619954 秒。内部操作 timer 是嵌套项，不能与总 timer 重复相加。

这是单进程分片等价性计算，尚未测多机训练、网络性能或加速。只解析 1000 个训练标签；validation 标签、test 标签与 test 特征均不读取，新的质量分数为 0。QR 保留目标函数，不单独证明远端原始数据真实。

完整源文件、预定计划、四个 payload、合并 R、奇异值、合并模型和输出差已保存为 [PFT_Digits_Four_Shards_Equivalence_e4fed80a.zip](https://chatgpt.com/library?file_id=libfile_fde3_f-eb6b36b74d848191a30f001eeb247fd1_8da960a3c0b48191a74898256d846263&account_id=personal)，SHA256 8bdee27b83bb91736092ee96385fe5e48a7ce9e8e793238973ed92df42b8def5。对应 [JSON receipt](https://chatgpt.com/library?file_id=libfile_fde3_f-6a5fd3f01e7c8191b146df20c74e67b9_8da960a3c0b48191a74898256d846263&account_id=personal) SHA256 为 8c77cead0caa471f3e224623a70d0c0412b7a94135c389395ece3d4de7d6e75e。

## 10. 当前交付边界

本报告没有新增质量试验、重新选型或周期自动化。云资源发现显示 HeptaRuntime 资源 owner 停止，故本次数值实验实际运行在本地 CPU；执行环境中断与恢复均单独记账。已经存在的文件、已推送提交、Library 持久工件以及未完成的原生接入分别记录，不将研究型 Python 应用等同于链上采用、实际客户消费或真实结算。
