# Inverse-force v2：实际结果与下一处方法瓶颈

## 结论

v2 的执行、失败计账和最终评估完整结束，但**没有产生参数编辑**。第一轮的四个预注册轨迹 scale 全部在可达性检查中被拒绝，尚未进入正增益约束回归；最终 checkpoint 与原 raw checkpoint 的 SHA256 完全相同。零次 body BP/JVP 是实际执行事实，零次成功更新也是实际执行事实，二者必须一起报告。

固定头的下降特征目标在全部 256 个 fit 样本、全部四个 scale 上均降低了假设目标的 CE，保存的数值诊断也满足含求解残差修正的下降界。阻塞发生在把特征目标展开成指定 80 步边界轨迹时：要求的逆 sigmoid 值超过 1。全局边界范围及 `|v| <= 0.6` 均未被违反，因此只检查这两个粗约束不足以保证逐步可达。

同 32 个 raw 坐标的 VJP-SGD 参照实际进行了 24 次更新，fit 和 development CE 均小幅下降；fit 正确数减少 1，development 正确数不变。这不是编辑训练成功的证据，也不是两条路线达到相同质量所需时间的比较。

本报告只读取已保存的 JSON、CSV 和 checkpoint 身份；附加分析仅对保存数值做算术，没有重跑 forward、回归或训练。证据索引见末节。

## 数据、执行位置与封存身份

fit 面板为原始 5999 个训练样本中的固定 256 例：索引 `(37*i+17)%1000`，`i=0..255`。1495 个 development 样本仅用于各路线最终模型的一次评估，已是此前研究中暴露的开发集，不是独立测试集。未读取 official test。v1 从未执行；其 margin 目标因解析 CE 反例在执行前修订为 v2 的 `e_y-softmax(logits)`，旧协议和源码保存在 `preexec_v1/`。

实际运行位置是当前 workspace CPU：Intel Xeon Platinum 8573C、Linux x86_64、Python 3.12.16、NumPy 2.3.5、Rust 1.95.0。desktop 上传 SSH 超时，远端训练未启动；随后在 workspace 执行同一冻结输入包。不能将此次计时标作 desktop、Colab 或 Kaggle 结果。

| 对象 | SHA256 |
|---|---|
| `INPUTS.zip`，459603 字节 | `f4b4aa025ba6e36f494ef4fb39f28f7bd356643e59caad0e0dae65ea3a2e9056` |
| `RESULTS.zip`，850524 字节 | `fb59a7aa13244c79c9b1281063090a52ff76f00eeae32cf9681a122eaca5d113` |
| 执行的 v2 `PROTOCOL.json` | `ab052311814c8dadefea996b0bf5af6b47ea78e908f9b49ad4371375615f4925` |
| 原 raw 模型及 inverse 最终模型 | `143327a76405958b17ccf3ea6f7c3db50b5f4f9efca4c7f339104562a7b39299` |
| 原 5999 fit 输入 | `02158986a9070faad0c03ff6ccc6528bad5d745b3b0f1b7b997efa7cafef025b` |
| 冻结 1495 development 输入 | `ea7433fb6da645255eabed3b2ef3540fdb44fcc0e01ddad47335bb6cbd8430d6` |
| VJP-SGD 最终模型 | `77bafd9e6c1d2b396b4add78cc6073a4631d7f26b6eee0b268e58640151bb1af` |

## 实际自由前向质量

| 实际模型 | Fit CE，256 例 | Fit 正确数 | Development CE，1495 例 | Development 正确数 |
|---|---:|---:|---:|---:|
| 原 raw / inverse v2 最终 | 0.8309538351994313 | 195，76.171875% | 0.8831986418328500 | 1135，75.919732% |
| 32-raw VJP-SGD 最终 | 0.8303602765773316 | 194，75.781250% | 0.8825206903201478 | 1135，75.919732% |

inverse 的 `final_fit` 是未变模型的已保存初始结果，不是额外一次评估。候选在回归前失败，因此没有 candidate free-fit CE 或 accuracy，不能以假设目标 CE 填入空缺。

VJP-SGD 的 fit CE 变化为 `-0.0005935586220997`，development CE 变化为 `-0.0006779515127022`。保存 logits 显示 fit 有 1 例从对变错；development 有 5 例类别变化，其中 2 例从对变错、2 例从错变对、1 例仍错误。正确数不变不等于预测相同。32 个 raw 参数更新的 L2 范数为 `0.011856210415206136`，最大绝对更新为 `0.009579114558325608`。

两条路线均保持其余 134 个参数逐位不变。inverse 全部 166 个参数逐位不变，原 upper 层 8 个有效 Call/Risk 增益均为正，范围约 `[0.40431693, 1.16836056]`。未进入回归，所以不能称“约束回归通过”，也不能把失败归因于正增益限制。

## 四个候选的不可达原因

sample、time、cell 均为零基编号。候选按固定面板顺序执行，在首个失败处停止。

| Scale | 首个失败 sample / time / cell | 下一步目标 b | 要求 v | 逆 sigmoid q | 成功 forced 步 | 已读取 trace 样本 |
|---:|---|---:|---:|---:|---:|---:|
| 1 | 17 / 64 / 7 | -0.217103484047 | 0.255445752340 | 1.000001530690 | 64 | 1 |
| 0.5 | 17 / 68 / 7 | -0.205087692685 | 0.237430038958 | 1.000577811165 | 68 | 1 |
| 0.25 | 17 / 73 / 7 | -0.191237934822 | 0.216045760721 | 1.000230000792 | 73 | 1 |
| 0.125 | 793 / 77 / 6 | -0.175717362765 | 0.192244759946 | 1.000106877582 | 3917 | 49 |

原模型为 `v=lambda*(LOW+SPAN*sigmoid(d)-b)`、`b_next=b+DT*v`，其中 `LOW=-0.45`、`HIGH=-0.05`、`SPAN=0.4`、`lambda=1.5`、`DT=0.0125`。给定当前 b 后，实际可达速度严格满足

\[
\lambda(\mathrm{LOW}-b)<v<\lambda(\mathrm{HIGH}-b),
\]

等价于下一步边界满足

\[
0.98125b+0.01875\mathrm{LOW}<b_{\mathrm{next}}<0.98125b+0.01875\mathrm{HIGH}.
\]

四个目标虽然都在全局边界盒中，且速度小于 0.6，却越过了依赖当前 b 的局部上界。最小 `q-1=1.53e-6` 也明显大于双精度舍入量级，不能通过 clip 或解释成噪声令其通过。

对四个已保存失败行作仿射算术，分别得到该行 scale 的严格上限约 `0.99985145`、`0.45271586`、`0.23439218`、`0.11826015`。最后一个已低于协议最小 scale 0.125。这只是四个记录行的约束，未扫描全 256 例，不能据此断言更小统一 scale 一定足够。

forced law 中下层状态误差为 0，符合固定 lower 参数且不存在 upper→lower 边的结构。前三个候选未完成任一完整 80 步样本，其 `max_target_feature_error=0` 是核验尚未运行时的初始化值，不能作精确实现特征目标的证据。scale 0.125 完成前 48 例，其均值/终值目标最大误差 `4.03e-16`；第 49 例在末段被拒绝。

本轮没有 `law_step` 自身拒绝：4122 次调用均成功，失败发生在下一次调用前的目标检查。因此 `forced_law_attempts=forced_steps=4122`；后续未执行工作没有混入计数。

## 固定头下降目标诊断

目标使用输出解析误差 `r=e_y-softmax(logits)`，再作固定 8×8 求解、整向量 cap 和轨迹映射。它没有对 body 求 BP/JVP，但使用了 CE 对 logits 的解析导数，不能称为全流程零导数训练。

256 例中 213 例触发 0.02 整向量 infinity cap。头部系统条件数约 283.19，最大相对求解残差 `1.0494e-15`。下表只衡量假设精确实现 `f+alpha*d` 后的固定头 CE，未衡量编辑 body 后的网络质量。

| Scale | 假设目标平均 CE | 最大逐例 CE 变化，即最弱下降 | 大于 1e-12 的 CE 上升数 | 观测变化超出残差修正上界的最大值 |
|---:|---:|---:|---:|---:|
| 1 | 0.7871912913464534 | -0.00012910656724 | 0 | -0.00002872395717 |
| 0.5 | 0.8088271386846704 | -0.00006474428849 | 0 | -0.00000718060508 |
| 0.25 | 0.8198288763415065 | -0.00003242003943 | 0 | -0.00000179510314 |
| 0.125 | 0.8253759222804193 | -0.00001622201155 | 0 | -0.00000044876976 |

1024 个目标均实际下降，未出现超过 `1e-12` 的界违例。这验证了本次固定头数值目标行为，没有越过“轨迹可达”和“共享系数可拟合轨迹”两道额外条件。

## 完整成本与速度解释

| 工作量 | Inverse v2 | VJP-SGD 参照 |
|---|---:|---:|
| 保留 trace 的原 forward 样本 | 52 | 768 |
| 不保留 trace 的评估样本 | 1751 | 2007 |
| forced law 成功步 / 尝试 | 4122 / 4122 | 0 / 0 |
| forced phase observation 调用 | 16499 | 0 |
| VJP 样本 | 0 | 768 |
| 约束回归求解 | 0 | 不适用 |
| 成功参数更新 | 0 | 24 |
| 进程外层 wall time，含启动与输出 | 4.808201613 秒 | 5.549568622 秒 |
| 进程外层 CPU time | 3.834425 秒 | 5.074627 秒 |

inverse 因第一轮提前拒绝而未支付完整 collocation、回归、patch 和候选自由前向成本，也没有质量变化。将两次 wall time 相除不能得到训练加速比。baseline 是固定 768 样本的梯度查询参考，不是等 wall-time、等 forward-query 或等参数几何控制。

单次计时波动也明显：相同原模型的初始 256 例评估为 inverse 0.8319 秒、baseline 0.2139 秒；1495 例最终评估分别为 2.1036 和 3.4273 秒。无重复和交错顺序，不能推断差异来源。RSS 是包含编译器的子进程累计最大值，不是方法独立内存占用。

inverse 目标构造 0.05682 秒、回归 0 秒；baseline 训练段 1.28284 秒。owner 写完结果后的计时分别为 4.58926 和 5.37565 秒，仍不含外部启动，故主表用外层计时。编译另为 2.61596 和 3.34653 秒。公开 `phase_observations` 每次重建 PhaseFields，而原 forward 内部共享它；baseline 完整 VJP 也计算了随后丢弃的冻结坐标和输入梯度。两者均不是各自最优实现，不能推断算法速度下界。

## 下一处研究瓶颈

先把下降方向约束到逐例、逐时间的可达集合。当前 mean/final 目标通过固定 `phi/psi` 基展开；本次失败仅否定该展开下这四个 scale，没有证明相同特征目标不存在其他轨迹，也未否定所有结构化编辑。

可继续的方向是在原轨迹上计算 q 的仿射变化，对同一例全部 8 维特征使用同一个额外缩放，使所有 80×4 条严格区间约束保留裕量。整方向缩放保留固定头下降证明；逐 cell 任意缩放不能直接沿用该证明。若原 q 已浮点饱和到 0 或 1，须明确拒绝或未完成，不得 clip。

这是观察本次 fit 不可达后的 adaptive continuation，须有独立 v3 协议、源码及身份；不得回写 v2 或称为原始独立实验。本报告未执行该方向。可达性之后仍需依次检查：整个面板的非零有效目标与裕量；32 个共享 effective 系数的正增益 KKT 和轨迹拟合残差；真实自由前向的 CE 严格下降且正确数不降；最终开发指标及以后真正独立验证；达到相同实际质量所需的全部成本。当前证据尚未关闭这些问题。

## 原始证据

工作区结果根：`/workspace/scratch/da8d4b2df479/audit/inverse_force_v2/`；结果包保留对应 execution 树。

| 内容 | 相对于结果根的证据路径 |
|---|---|
| 主机、来源、外层时间和退出状态 | `execution/EXECUTION.json` |
| inverse 参数、指标和计数 | `execution/inverse_output/RESULTS.json`、`TIMING.json` |
| 候选失败与成功工作量 | `execution/inverse_output/round_0/candidate_{0,1,2,3}/COLLOCATION.json`、`CANDIDATE.json` |
| 固定头逐例 CE、界和位移 | 同轮 `FEATURE_TARGETS.json`、`feature_displacements.csv` |
| 参数不变和原增益 | `execution/inverse_output/raw_parameters.json`、`final_parameters.json` |
| baseline 更新、指标和时间 | `execution/baseline_output/BASELINE_RESULTS.json`、`BASELINE_TIMING.json`、`steps.csv` |
| 预测变化的只读比较 | baseline 的 `initial_fit.csv`、`final_fit.csv`、`final_development.csv`，inverse 的 `final_development_features.csv` |
| 归档身份与上传失败 | `INPUT_IDENTITY.json`、`RESULT_IDENTITY.json`、`UPLOAD_FAILURE.json` |

方程、协议及历史另见本目录 `METHOD.md`、`PROTOCOL.json`、`PROTOCOL_HISTORY.md`、`README.md`。本报告没有把假设目标 CE 当作已实现 network CE。
