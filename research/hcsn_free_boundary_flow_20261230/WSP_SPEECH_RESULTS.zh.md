# WSP 固定特征语音末层：唯一 v1 训练结果与审查

日期：2026-12-30。状态：**一次已批准运行完成，原始结果保留；没有追加拟合或修改超参数。** 本文讨论固定特征上的真实监督训练，不把 ridge 记为“零训练”。原始记录为 [WSP_SPEECH_RESULTS.v1.json](WSP_SPEECH_RESULTS.v1.json)，SHA-256 `c86a33dd51547e8402a0121466c82b767636e784980d8e2f5b5776b1a8e00d2f`，476,436 bytes；[写入回执](WSP_SPEECH_RESULTS.v1.json.write.json)报告 exit 0。实验严格绑定先于拟合冻结并发布的 [v1 协议](WSP_SPEECH_EDIT_PROTOCOL.zh.md)，不根据结果重设规则。

## 1. 结论及其范围

在同一固定 H、同一 64 例语音训练支持、相同有效 logit 方向归一和 25 点训练目标网格下，一次加权 ridge/SVD 方向加原目标搜索，确实完成了**不调用 backward/GD 的实际训练**。其训练 speech MSE 从 `0.005446502619066591` 降到 `0.004484550712718157`，原 128 原子 NDU 的 F/U 同时改善；8 步 GD 的训练 MSE 为 `0.004836507606514160`。本次所配置训练阶段的 wall time 分别为 0.197219 s、1.299571 s。这验证了一个可执行的局部训练方法，不是完整模型训练优势的证明。[原始记录](WSP_SPEECH_RESULTS.v1.json)

更重要的开发结果是：**零输出在 validation 和 test 的每个 64 例上，都严格优于 parent、ridge、GD 和训练均值基线的逐例 MSE**。它不仅在两个开发集的均值上最好，也具有更高的联合 F/U。Ridge 的训练胜出没有转化为这两个开发集上的方法胜出；GD 的开发均值还略好于 ridge。所有这些负结果都保留在报告中，没有据此改选候选或重调参数。[逐例审查及数值汇总](WSP_SPEECH_RESULT_REVIEW.json)

Ridge 的末层总参数改变量为父末层范数的 **63.8629%**，GD 为 **4.30293%**，两者相差约 **14.8417 倍**。本协议统一的是训练有效 logit 方向尺度，不是参数改变量；因此不能把两臂称为相同参数编辑预算，也不能把 ridge 称为微小权重修补。[数值汇总](WSP_SPEECH_RESULT_REVIEW.json)

本次没有新建 Call/Put 神经元、重新训练上游表示、训练图像分支、比较 Transformer/SNN、直接把语言模型的内部知识写入权重，或调用 native HIA。它关闭的是“真实固定表示上能否构造无 backward 的受限训练方向并以原目标选择、回退、保存”这一接口缺口。[协议](WSP_SPEECH_EDIT_PROTOCOL.zh.md)、[运行器说明](../../tools/hcsn/wsp_speech_line_20261230/README.md)

## 2. 实验对象和原目标

唯一父模型是冻结 `original_ndu` 分支。只调整 speech 最终 `Linear(64,4096)` 的 W、b，共 266,240 个参数；上游、第一 decoder 层及图像模型保持固定。每个 split 都是原顺序的 64 例，保留原 8×8 batch layout 和有效长度；图像的 64 个原子照常进入同一个 128 原子 NDU。完整来源、父 checkpoint/generation 和支持身份保存在原始 JSON 的 `provenance`，没有用文件名替代身份。[协议](WSP_SPEECH_EDIT_PROTOCOL.zh.md)、[原始记录](WSP_SPEECH_RESULTS.v1.json)

使用原目标：

\[
\ell_i=\frac1{m_i}\sum_{j<m_i}(\tanh z_{ij}-q_{ij})^2,
\qquad Y_i^{speech}=-\frac14-\frac12\ell_i,
\qquad Y_i^{image}=-\frac14-MSE_i^{image}.
\]

全部 128 个原子各概率 1/128，令

\[
F=\mu-0.1(\sqrt{1+\operatorname{Var}(Y)}-1),
\qquad 1.02U+0.005\log\cosh U=F.
\]

F/U 都以更大为好。试探调用冻结原 `training_law.moments` 的 rhs；父点、最终候选、两个无状态基线调用原 `ndu_backup`，仍是原 80 次二分和原残差门。没有改为 proxy MSE 评分，也没有裁剪原 MSE 的目标。Ridge 的 atanh 裁剪仅用于构造方向；bias 与 weight 同罚，唯一正则为 `2^-10`，加权线性系统的对角项为 `2^-22`。[协议](WSP_SPEECH_EDIT_PROTOCOL.zh.md)

图像每例 MSE 在全部方法之间逐项相同。其 train / validation / test 均值分别为 `0.0662211519500803`、`0.0653122813917075`、`0.06444847026694914`。因此本次联合 F/U 的变化来自 speech 项及其在原联合分布中的影响，不能称为图像性能改善。[原始记录](WSP_SPEECH_RESULTS.v1.json)、[审查汇总](WSP_SPEECH_RESULT_REVIEW.json)

## 3. 唯一运行和事后只读核查

运行环境为 Python 3.12.3、NumPy 2.3.5、PyTorch 2.9.1+cpu、CPU float64；Torch intra-op 为 1，interop 配置为 32，OPENBLAS/OMP/MKL 线程环境变量均为 1。这里只报告实际配置，不据此猜测操作系统的活跃线程数。原始记录中三个 split 的父 Z、完整 prediction、逐例 MSE、F、U 重放差全部为 0。[原始记录](WSP_SPEECH_RESULTS.v1.json)

另新增只读 [wsp_result_review.py](wsp_result_review.py)，它只读取公开结果与冻结源码身份，不读取私有 H/目标/权重，不执行 SVD、梯度或模型前向。产生 [WSP_SPEECH_RESULT_REVIEW.json](WSP_SPEECH_RESULT_REVIEW.json)，**323 项检查全部通过**：

- 6 项原始文件、回执、完成状态与来源检查。
- 15 个最终“方法×split”记录各 3 项支持、固定 image、原目标复核，共 45 项。
- 9 次训练选择各 4 项网格、父点链、最佳点及 slab 检查，共 36 项。
- 所有 225 个 trial 的原 F，由保存的逐例 MSE 独立重算，共 225 项。
- 每臂 4 项最终 F、预算/缓存计数、重算与实际 head 调用一致性，共 8 项。
- 训练选择锁、15 个原根/1,200 次标量迭代、父重放，共 3 项。

独立浮点重算的最大差：F `5.551115123125783e-17`，原 U 方程残差 `5.551115123125783e-17`，逐例 MSE 重算均值差 `1.0842021724855044e-19`。这是结果一致性的浮点诊断，不是向外舍入证明；原 2e-12 诊断门和训练接受裕量的数学含义没有升级。[审查汇总](WSP_SPEECH_RESULT_REVIEW.json)

## 4. 训练与开发结果

下表都是原有效长度 masked speech MSE 的逐例等权均值；每个 split 64 例。Image 均值如第 2 节所列，保持固定。数字由原始记录直接提取，未按开发成绩删选方法。[原始记录](WSP_SPEECH_RESULTS.v1.json)

| 方法 | Train MSE | Validation MSE | Test MSE | Train 相对父点下降 |
|---|---:|---:|---:|---:|
| Parent | 0.005446502619 | 0.000897347193 | 0.000752214748 | 0 |
| Ridge + 原 F 搜索 | **0.004484550713** | 0.000395071798 | 0.000250841135 | **17.6618%** |
| GD，8 步 | 0.004836507607 | 0.000387852589 | 0.000243520077 | 11.1998% |
| Train coordinate mean | 0.004856520916 | 0.000393854248 | 0.000249486670 | 10.8323% |
| Zero | 0.004929705530 | **0.000306504550** | **0.000162656508** | 9.48860% |

训练原 NDU：

| 方法 | Train F | Train U | ΔF，相对父点 | ΔU，相对父点 |
|---|---:|---:|---:|---:|
| Parent | -0.284543380699651 | -0.279152664101699 | 0 | 0 |
| Ridge | **-0.284303630524330** | **-0.278917301079348** | 0.000239750175321 | 0.000235363022351 |
| GD | -0.284391360008261 | -0.279003425185228 | 0.000152020691390 | 0.000149238916472 |
| Train mean | -0.284396349670801 | -0.279008323542024 | 0.000147031028849 | 0.000144340559675 |
| Zero | -0.284414594452433 | -0.279026234463656 | 0.000128786247218 | 0.000126429638044 |

开发原 NDU：

| 方法 | Validation F | Validation U | Test F | Test U |
|---|---:|---:|---:|---:|
| Parent | -0.282950585097639 | -0.277589019552101 | -0.282482923867195 | -0.277129919483277 |
| Ridge | -0.282825423923334 | -0.277466149525799 | -0.282357982517604 | -0.277007265513799 |
| GD | -0.282823625004823 | -0.277464383538038 | -0.282356158133277 | -0.277005474530133 |
| Train mean | -0.282825120535833 | -0.277465851692066 | -0.282357644987322 | -0.277006934162989 |
| Zero | **-0.282803354172954** | **-0.277444483782144** | **-0.282336007234451** | **-0.276985692553097** |

两个编辑臂在 train/validation/test 都改善了父点。但“胜过父点”不是“胜过合理基线”：ridge 的 validation/test MSE 分别比 zero 高 28.8959% / 54.2152%；GD 分别高 26.5406% / 49.7143%。开发集上原 NDU 排序也支持同一结论，不是只由 speech 均值单独产生的表象。[审查汇总](WSP_SPEECH_RESULT_REVIEW.json)

训练集逐例看，ridge 有 56/64 例比 zero 好，GD 46/64，train mean 44/64，父点只有 1/64。开发集则每种非零方法在 validation 的 64/64 例、test 的 64/64 例均输给 zero；没有并列。这是本次样本内的描述性事实，不据此推导总体显著性或确定失败原因。[审查汇总](WSP_SPEECH_RESULT_REVIEW.json)

尾部指标同样保留，便于排除均值掩盖错误的情况：

| 方法 | Train p95 / max | Validation p95 / max | Test p95 / max |
|---|---:|---:|---:|
| Parent | 0.014638193 / 0.020398300 | 0.002539797 / 0.008336709 | 0.000881157 / 0.001014754 |
| Ridge | 0.012710921 / 0.016650325 | 0.002029627 / 0.007827699 | 0.000386831 / 0.000491757 |
| GD | 0.013785441 / 0.018779320 | 0.002033867 / 0.007824698 | 0.000383013 / 0.000472356 |
| Train mean | 0.013745562 / 0.019785835 | 0.002028225 / 0.007830022 | 0.000392723 / 0.000474656 |
| Zero | 0.013986350 / 0.020526517 | 0.001961523 / 0.007742571 | 0.000305993 / 0.000380255 |

完整 p50、p90、p95、max 及全部逐例 MSE 在原始 JSON 中，本文没有替换或重定义 metric。

## 5. 零预测直接量化了 train/development 能量差

当预测为 0 时，原 MSE 就是目标的有效样本均方能量：

\[
\ell_i^{zero}=\frac1{m_i}\sum_{j<m_i}q_{ij}^2,
\qquad E_s=\frac1{64}\sum_{i\in s}\ell_i^{zero}.
\]

这里每例先按自己的有效长度归一，再对 64 例等权平均；它不是把所有语音样本拼起来按总长度加权。Padding 不参与，因此不能把差异归因于本 metric 包含了更多 padding。以下均来自相同原 metric，没有引入新选择准则。[协议](WSP_SPEECH_EDIT_PROTOCOL.zh.md)、[审查汇总](WSP_SPEECH_RESULT_REVIEW.json)

| Split | E：目标有效样本均方能量的逐例均值 | Train / 该 split |
|---|---:|---:|
| Train | 0.004929705529560645 | 1 |
| Validation | 0.00030650454992974256 | **16.0836292** |
| Test | 0.00016265650779913750 | **30.3074595** |

在本归一化和固定支持上，开发目标能量明显低于训练目标，零预测因此是一个不可省略的强基线。Ridge 的 train MSE 比 zero 低 9.03005%，GD 低 1.89054%；但是两臂在全部开发样本上都未捕捉到足以超过 zero 的重建信号。Train mean 也在每个开发样本上输给 zero，说明训练均值本身没有解决这个落差。[审查汇总](WSP_SPEECH_RESULT_REVIEW.json)

这些统计没有识别唯一原因：切片选择、归一化/幅度分布、输入与目标对齐、表示能力，以及输出偏差都需要分别验证。本文不把低均方能量直接等同于音频内容静音，也不凭低绝对 MSE 宣称感知质量好。当前结果不足以通过“真实语音开发泛化优于简单基线”这一关；后续若改变支持、特征或评价，必须另行预声明并保留本次结果。

## 6. 全部 225 个 trial、选择链及参数幅度

Ridge 运行一次，25 个 grid 点，含 1 次零步分数缓存和 24 个新候选；GD 运行 8 次梯度/8 个网格，共 200 点，含 8 次零步缓存和 192 个新候选。没有重复 alpha、post-cast slab 拒绝或失败重试。每次都按照原 F 取最高分，同分取最小 alpha，并单独检查非零改进至少 8e-12。只读复核逐次重建了这些选择和 F 链。[原始记录](WSP_SPEECH_RESULTS.v1.json)、[审查汇总](WSP_SPEECH_RESULT_REVIEW.json)

| 方法/步 | 选择 alpha | 该步 alpha_max | 观察 ΔF | Grid 点数 |
|---|---:|---:|---:|---:|
| Ridge 1 | 0.320260196898 | 0.320260196898 | 2.39750175321e-4 | 25 |
| GD 1 | 0.094981080358 | 0.379924321430 | 1.39823297610e-4 | 25 |
| GD 2 | 0.023816197816 | 0.381059165057 | 7.42037793522e-6 | 25 |
| GD 3 | 0.011137737069 | 0.356407586201 | 1.31999570496e-6 | 25 |
| GD 4 | 0.010793163328 | 0.345381226503 | 4.44611712613e-7 | 25 |
| GD 5 | 0.004835274809 | 0.309457587748 | 4.05028939943e-7 | 25 |
| GD 6 | 0.020809064457 | 0.332945031317 | 1.52719981295e-6 | 25 |
| GD 7 | 0.009726088173 | 0.311234821537 | 7.62535806276e-7 | 25 |
| GD 8 | 0.005726161500 | 0.366474336006 | 3.17643867931e-7 | 25 |

Ridge 选中了所允许 ray 网格的最远端；这不是连续 ray 或原受限问题已达最优的证明。GD 的第 8 步仍有超过接受裕量的改进，停止状态为 `GD_STEP_BUDGET_REACHED`，不能表述为 GD 已收敛。Ridge 构造 proxy logit 与 hook Z 的最大差为 `1.1796119636642288e-16`；归一后方向最大有效 logit 存在约 1e-15 的浮点偏差，最终候选均经过实际 post-cast 检查。[原始记录](WSP_SPEECH_RESULTS.v1.json)

参数变化相对同一父点：

| 指标 | Ridge | GD |
|---|---:|---:|
| \(\lVert\Delta W\rVert_F\) | 23.6067452773 | 0.9586975780 |
| \(\lVert\Delta b\rVert_2\) | 1.3922631485 | 1.2726353336 |
| 相对父 W 范数 | 64.0263% | 2.60018% |
| 相对父 b 范数 | 40.6734% | 37.1787% |
| 相对父末层合并范数 | **63.8629%** | **4.30293%** |
| W / b 改变元素数 | 262,144 / 4,096 | 262,144 / 4,096 |

两臂都改变了整组可调末层参数，不是少数坐标编辑。统一有效 logit 尺度并不控制参数空间距离：相同训练支持下，不同方向的参数范数仍可很不同。此次 ridge 更强训练拟合同时伴随更大的参数变化，不能仅凭训练分数称为更局部、保持能力更强的编辑。[审查汇总](WSP_SPEECH_RESULT_REVIEW.json)

全部已保存有效坐标在 b_safe 内的比例均为 100%，但域余量和 logit 改动差别明显；这只是已评价有限支持上的检查。

| 方法 | Split | 最大有效 logit 改变 | 最大有效 \(\lvert z\rvert\) | 最小 b_safe 余量 |
|---|---|---:|---:|---:|
| Ridge | Train | 0.320260197 | 0.343386199 | **0.003186437** |
| Ridge | Validation | 0.076574742 | 0.045709539 | 0.300863098 |
| Ridge | Test | 0.075448054 | 0.044772944 | 0.301799692 |
| GD | Train | 0.081090127 | 0.069746372 | 0.276826265 |
| GD | Validation | 0.080365581 | 0.040434978 | 0.306137659 |
| GD | Test | 0.080358977 | 0.039949811 | 0.306622826 |

父 train 最大 \(|z|\) 为 0.094830024，b_safe 为 0.34657263660565624。Ridge 训练结果明显更接近 slab 边界；未证明新输入的全局域覆盖、邻域鲁棒性或参数编辑的分布外保持。[原始记录](WSP_SPEECH_RESULTS.v1.json)

## 7. 完整计数和嵌套成本

下表计数涵盖各方法的训练、最终复核、development 和私有导出。`head batch` 指缓存 H 上的最终线性层调用，包含方向归一的线性应用，不是完整 HCSN 前向。`original_F_calls` 只计显式原 `moments` 调用，包含 `summary` 内部调用；原 root 内部的 rhs 计算归入 root 工作，没有把它漏出计时，也没有混记为该显式调用计数。[运行器说明](../../tools/hcsn/wsp_speech_line_20261230/README.md)、[原始记录](WSP_SPEECH_RESULTS.v1.json)

| 项目 | Ridge | GD | Train mean | Zero |
|---|---:|---:|---:|---:|
| 实际训练运行 | 1 | 1 | 1 | 0 |
| 闭式 proxy fit | 1 | 0 | 0 | 0 |
| SVD / 线性系统 RHS | 45 / 4096 | 0 / 0 | 0 / 0 | 0 / 0 |
| 梯度 / backward | **0 / 0** | **8 / 8** | 0 / 0 | 0 / 0 |
| Grid 点 / 零步缓存 | 25 / 1 | 200 / 8 | 0 / 0 | 0 / 0 |
| 新参数候选 / 接受更新 | 24 / 1 | 192 / 8 | 0 / 0 | 0 / 0 |
| 已完成 head batch | 232 | 1752 | 0 | 0 |
| 显式原 F 调用 | 30 | 206 | 6 | 6 |
| 原 root / 二分迭代 | 3 / 240 | 3 / 240 | 3 / 240 | 3 / 240 |

另有共同父重放：24 个 head batch、6 次显式原 F 调用、3 个 root / 240 次二分。全程共 254 次显式 F 调用、15 个原 root / 1,200 次二分，所有 root 成功。GD 的 `supervised_fit_calls=0` 只表示没有调用该计数对应的闭式/均值 fit 函数；它的 `training_runs=1`、梯度和 backward 均为 8，不能读成“GD 没有训练”。Train mean 的均值估计也真实使用了训练目标并计为一次 fit。[原始记录](WSP_SPEECH_RESULTS.v1.json)

主要 wall time（秒）：

| 阶段 | Ridge | GD | 解释 |
|---|---:|---:|---|
| 训练臂总计 | **0.197218853** | **1.299570970** | 包含各自 fit/梯度、归一、搜索、复核与记录 |
| Ridge fit / GD gradient | 0.020618686 | 0.039127437 | GD 为全部 8 次梯度总计 |
| 方向归一及半径 | 0.010962351 | 0.072796805 | 各 1 次 / 8 次 |
| Grid search | 0.147266934 | 1.166434952 | 含评分、逐例统计与日志 |
| 最终 train 复核 | 0.009656024 | 0.010530812 | 含内存序列化回读与原 root |
| 两个开发集评价 | 0.015581221 | 0.015803467 | 训练选择冻结后 |
| 私有候选导出 | 0.032794709 | 0.015561013 | 包含逐数组回读身份检查 |

这些阶段计时有嵌套关系，**不能相加整张表**。例如 ridge fit 已包含 SVD factorization 0.010210996 s、SVD solve 0.005314273 s；训练总计已包含 fit/search/recheck；`original_root_confirmation` 跨 train/development 记录，又嵌套在各相应阶段。统计和审计输出也是真实费用，未从搜索时间剔除。[原始记录](WSP_SPEECH_RESULTS.v1.json)

训练阶段的 GD/ridge wall 比为 **6.58949**。但这里是一条 ridge 方向/25 点，对八次 GD 方向/200 点，并非等算力。GD 约 89.8% 的训练阶段时间在 grid search，全部 gradient 阶段约占 3.01%；因此这个时比没有隔离“是否执行 BP”的因果作用，更不能外推为完整大模型的训练加速比例。只有一次运行，没有重复测量方差、跨设备统计或同等计算预算的最终最优比较。[审查汇总](WSP_SPEECH_RESULT_REVIEW.json)

共同准备成本也保留：真实特征提取/父重放为 wall 0.859204247 s、CPU 0.782593603 s，包含 24 个完整模型 batch / 192 例；NPZ 纯格式转换为 wall 0.709519223 s、CPU 0.629670830 s，没有新增前向。编辑运行器自身在最终 public JSON 写入前为 wall 2.293692011 s、CPU 2.227654480 s；加上述共同准备是 wall **3.862415481 s**、CPU **3.639918913 s**。JSON 写入回执另计 wall 0.005866096 s、CPU 0.005866792 s；原始合计未包含后续独立完整 checkpoint 回放。进程峰值 RSS 为 329,613,312 bytes。编辑器/agent 推理、源码研发、理论与审查成本未计量，早期传输耗时不可得，不能把这些未知写成实测零成本，也不能把该合计当作完整 WSP 系统或完整模型训练成本。[原始记录](WSP_SPEECH_RESULTS.v1.json)、[写入回执](WSP_SPEECH_RESULTS.v1.json.write.json)

## 8. 真实完整 checkpoint 回放：独立于缓存头部结果

后续独立回放把两臂的已选 W、b 分别装入新私有完整 candidate checkpoint，再从真实原始输入执行完整 HCSN speech 前向。它没有重新拟合或改变候选，训练时选定的三 split 结果不因回放而重选。公开证据分别为 [ridge 回放](WSP_SPEECH_REPLAY_RIDGE.json)、[GD 回放](WSP_SPEECH_REPLAY_GD.json)及 [44 个参数张量身份审计](WSP_SPEECH_PARAMETER_IDENTITY_AUDIT.json)。

| 检查 | Ridge | GD |
|---|---:|---:|
| 完整 speech 模型 batch / 例数 | 24 / 192 | 24 / 192 |
| 三 split 全坐标 prediction 最大差，含 padding | 0 | 0 |
| 三 split 逐例 MSE 最大差 | 0 | 0 |
| H 与原 cache 逐位相同 | 是 | 是 |
| 其他参数张量 SHA 保持 | 42 / 42 | 42 / 42 |
| 对 actual/cache 分别调用原 NDU | 6 roots / 480 iterations | 6 roots / 480 iterations |
| 三 split 原 F / U 最大差 | 0 / 0 | 0 / 0 |
| 本阶段 backward / 优化步数 | 0 / 0 | 0 / 0 |
| 本阶段进程内 wall / CPU 秒 | 1.178689590 / 0.838021980 | 1.338647190 / 0.869520357 |

这里的 U 一致来自真实原 `ndu_backup` 再求解，不是仅因 MSE 相同而推测。两个候选各有独立的新 generation；源 CURRENT 保持原哈希，没有覆盖或替换生产模型。回放报告中的“接受步数历史”继承父 checkpoint 历史，不应拿它代替本次 ridge 1 次/GD 8 次更新的独立账本。[ridge 回放](WSP_SPEECH_REPLAY_RIDGE.json)、[GD 回放](WSP_SPEECH_REPLAY_GD.json)

这些证据把缓存头部选出的候选连接到了真实模型运行，并验证了此次限定的两张量改动边界；它没有增加新独立确认集，也不改变零输出在原开发支持上的胜出。回放的 `pristine_holdout=false`、`strict_numerical_budget_proof=false` 原样保留。

两回放进程内部 wall 之和为 **2.517336780 s**、CPU 之和为 **1.707542337 s**，不含 MCP 调度或代码传输，不是外层任务 elapsed。若仅将第 7 节已测准备、运行器、public JSON 写入和这两次回放作会计加总，得到 wall 约 6.385618357 s、CPU 5.353328042 s；同样不包括未测研发、推理、传输等成本，也不是单个方法的端到端时比。

私有工件只公开身份：

| 工件 | SHA-256 |
|---|---|
| Ridge head NPZ | `87de7e70b111dfe3d67db7864c030420f26126bc82c14cebf716d1035996e8a1` |
| GD head NPZ | `b0733f19d0b540c91736afa55e4c5b00ccebf25680e4cbd4e4c26685f41b61a1` |
| Ridge 完整 candidate checkpoint | `7ebcbe0ec6b62e0881ad5809248b1dd9514e385acfcf7f3da9490ef97f819d7c` |
| GD 完整 candidate checkpoint | `fc77fa2cca3d8c358efca1c79ae1033cf06920b72f3acf58d2d61f12e3bc58b6` |

公开 JSON 不含原始 H、目标、预测或权重，也不泄露私有绝对路径。公开逐例 MSE 依照协议保存，但不附样本标识。

## 9. 对 WSP/PFT 与原始 HCSN 目标的实际推进

**已得到实证支持的范围。** 对这次固定表示和支持，可以把受限参数编辑写成“数据生成的方向 + 原目标有限选择 + 完整状态身份 + 回退”的实际训练接口。Ridge 的原目标改进由真实执行、序列化复核和完整模型回放共同支持；零步及最终复核逻辑保留了不采用失败候选的能力。这为 parameter-field 方法的局部可达方向、参数变化量和保持检查提供了一个具体可度量对象。

**仍然没有关闭的结论。**

1. **开发语音重建超过强简单基线：本次未通过。** Zero 在全部开发样本上更好；train/development 能量差需要在数据生成和预处理层面解释。不能通过删除零基线、改 metric 或复用已见 development 选新超参数来补写成功。
2. **相同计算或参数预算下的训练优势：尚未测得。** 两臂方向数、trial 数和参数改动幅度不同；单次测量没有隔离 BP 成本。真实 GD 仍在预算终点改善，不能据其截断结果宣称 GD 的可达极限。
3. **全部末层或全模型的原目标闭式解：没有证明。** Atanh ridge 解的是 proxy；有限网格只选预声明候选。固定特征、slab 凸域和零步选择的数学性质不把该方向变成原目标全局解。
4. **“直接利用助手知识写权重取代训练”：没有发生。** 本次权重来自真实训练目标与已有 H 的数值拟合，不是从语言知识无数据生成正确神经参数。Ridge 无 backward/GD，仍是监督训练。
5. **新自由边界神经元、全模态 Hepta cell 和架构优势：本实验不覆盖。** 图像端固定，上游固定，没有 SNN/Transformer 同任务对照，也没有验证跨模态新表示形成。当前证据不能承担这些结论。
6. **HIA 的独立加速或必要性：本次未测试。** 此次路径使用原 Torch CPU NDU；native HIA 调用为 0，只能说明本次受限比较没有用到该路径，不能据此判断其在其他构造中的收益。

更强的 exact-slab 理论讨论见另立的 [WSP_EXACT_SLAB_SOLUTION.zh.md](WSP_EXACT_SLAB_SOLUTION.zh.md)。它没有被加入本次 v1 为第三个实验臂，本报告的成绩、预算和排名仍完全对应既定 ridge/GD/两基线。

## 10. 工件与复核方式

| 工件 | 作用 |
|---|---|
| [WSP_SPEECH_EDIT_PROTOCOL.zh.md](WSP_SPEECH_EDIT_PROTOCOL.zh.md) | 先于拟合冻结的唯一 v1 协议，SHA `45d680fb649544ca866d704440e2ad99f19f3a292394f7a11a90348e4aef9aa7` |
| [runner.py](../../tools/hcsn/wsp_speech_line_20261230/runner.py) | 冻结运行器，SHA `78b8b4df185d36c9b7972cd69befaca5809c6ed3487bfeb9cbb586d083312fd1` |
| [PROTOCOL.json](../../tools/hcsn/wsp_speech_line_20261230/PROTOCOL.json) | 机器协议，SHA `d8e3c5002c889a2c29373edc47b57c5140a3ebba9049f33cd9c0d3347c80cb40` |
| [WSP_SPEECH_INDEPENDENT_REVIEW.zh.md](WSP_SPEECH_INDEPENDENT_REVIEW.zh.md) | 拟合前独立源码/数学审查 |
| [WSP_SPEECH_RESULTS.v1.json](WSP_SPEECH_RESULTS.v1.json) | 唯一原始训练记录；含全部 225 trial 和所有逐例 MSE |
| [WSP_SPEECH_RESULT_REVIEW.json](WSP_SPEECH_RESULT_REVIEW.json) | 323 项事后只读核查、比例、能量与选择链汇总 |
| [wsp_result_review.py](wsp_result_review.py) | 可复现上述只读计算，不重新拟合 |
| [WSP_SPEECH_REPLAY_RIDGE.json](WSP_SPEECH_REPLAY_RIDGE.json) | 真实完整 ridge checkpoint 回放，SHA `3c836b8189a5a74c55bdbb3fbb256f1992af10d7d1902a8a3a6574eda1ba11c4` |
| [WSP_SPEECH_REPLAY_GD.json](WSP_SPEECH_REPLAY_GD.json) | 真实完整 GD checkpoint 回放，SHA `e3c7b53e091d265af2567445f945483ceb357f23f5d4b3d540f71c08057b5be0` |
| [WSP_SPEECH_PARAMETER_IDENTITY_AUDIT.json](WSP_SPEECH_PARAMETER_IDENTITY_AUDIT.json) | 44 张量完整身份对照，SHA `2bd5037d7af7d2668782d04167d81bfdc50372dd81b21eac719e119bf16062f7` |

只读复核命令（必须指定新的输出位置，拒绝覆盖）：

```bash
python research/hcsn_free_boundary_flow_20261230/wsp_result_review.py \
  --output /operator-supplied/new-result-review.json
```

本次记录足以发布为受限训练方法的正负结果并存的研究结果；它不构成自动替换父模型或宣称整体目标已闭合的依据。训练候选、原始失败边界、简单基线和开发能量差都应随代码一起保留。
