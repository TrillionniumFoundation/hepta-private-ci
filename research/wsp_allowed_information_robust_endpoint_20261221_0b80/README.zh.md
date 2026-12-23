# Hepta Neuron 允许信息域与原始校准证据

## 已完成的结论

本次恢复并核验了 fit53 的原始训练归档、64 个校准包和保存的真实解码记录：每类 32 次、零错误。平滑计数生成的 confusion 逐值等于原 renewal 模型和当前 E6 checkpoint。E6 的 core、coordinates、confusion、nominal_raw 等字段与原模型相同；network 的 w1、w2、b2 已不同，b1 相同。因此不能把 E6 描述为所有权重均保持原训练模型。

现有 learned/independent 两个评估 law 共用这个 checkpoint confusion。它们的差异来自转移 law，不能据此声称 decoder 校准不确定性已经覆盖。现有 177 世界上的最大后验差只是曝光样本统计，不是未来误差界。

新增产出是来源审计、数学证明、校准区间的精确算术和后续执行协议。未运行新候选、Actor、DP、优化器或生成新世界。Pocket4 保存矩阵的独立范数复核也通过，见 `POCKET4_FP32_INDEPENDENT_REVIEW.zh.md`。

## 1. 原始身份

原 J196/full-distribution 源码来自 private-ci 历史 [36e9ddd099e09688593bccf2c32d1dfabc39ac99](https://github.com/TrillionniumFoundation/hepta-private-ci/tree/36e9ddd099e09688593bccf2c32d1dfabc39ac99/tools/hcsn/digital_joint_20261102)，训练归档发布于 [5b69a046d886cf4c2a73c50e58197360ea15d8f5](https://github.com/TrillionniumFoundation/hepta-private-ci/tree/5b69a046d886cf4c2a73c50e58197360ea15d8f5/tools/hcsn/digital_joint_20261102/evidence)。这不表示当前 main 已集成全部历史 Python 实验；也不是当前 Pocket4 的 321M Laya 模型。

| 工件 | SHA256 |
|---|---|
| 原 fit53 renewal model.json | 608e4f54ebf89d85f9778a26034144c6c7cc3f5f8e0b988cbcd9a5ac57dcb937 |
| 当前 E6 压缩模型 | e6e85fcf88331ac130ac08ca2cd0afcf1482d8526abd6542664ee71360de7de4 |
| 原 fit53 data.json | 621dc94bb126aca8822037c5b8dafcbf2c7a34bc3f9eb8cd4f9960d59e5b4bbd |
| 14,316,376 字节原训练归档 | 87173e7699117f9870393832f428b9f3e0046efe7f92035be7b37f5348ad9124 |
| 原 protocol | 1c6ffc51d8d9df8f57bb350dd9d80a264b889a14882da553c63e60c547a18606 |

`parameter_count=4332` 指 4324 个 head 自由参数加 8 个 renewal raw 参数。33×33 stored tables 是导出的派生工件；改变表项不自动对应合法的 8 参数 CTMC。

## 2. 允许信息域

| 输入 | 当前候选资格 | 来源和语义 |
|---|---|---|
| checkpoint network | 允许 | public、mass、bank 到神经输出的读出 |
| checkpoint tables、coordinates | 允许 | 33 状态传播，包含该模型的 reset/refractory 结构 |
| checkpoint confusion | 允许 | 固定 TRAIN 校准点估计，不是 teacher posterior |
| public 排程、可靠度、费用、延迟、prior | 允许 | 已声明任务元数据；未来排程不等于未来观测 |
| 当前 tick/budget/pending/broken 与完成 history | 允许 | 仅 completion boundary 已完成的解码观测 |
| bank[7] | 允许 | 当前 history 下对绝对 deadline6 正号的无新增观测预测；forward word48 / byte384 / X85[83] |
| raw/physical/generators/nominal_raw | 存在，原 Actor 不读 | 原执行实际读取 stored tables，不能暗换 producer |
| truth NPZ、protocol.truth_raw | 禁止进入候选 | independent evaluator 环境真值；原 TRAIN 曾用作 teacher 不等于运行时可用 |
| teacher Q/mass/bank、真实终点 label、隐藏轨迹 | 禁止进入候选 | 训练标签或评价 oracle |
| 曝光 177/64 的收益和最坏误差 | 仅诊断 | 不据此定区间宽度、改 seed 或重命名独立 test |

`joint_deploy.NumpyPolicy.represent` 只纳入已完成 `observation_tick` 的 history，随后沿 public schedule 推至 deadline6。`joint_task.Oracle` 显式接受 law；该 teacher 对象不在 Owner 的 policy-facing state 中。fresh64 `build_graphs` 分别使用 `OwnTableLaw(E6)` 和 `ctx.law`，两个 Oracle 均使用 E6 confusion。

## 3. 校准来源与实际记录

[joint_data.prepare_fit](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/36e9ddd099e09688593bccf2c32d1dfabc39ac99/tools/hcsn/digital_joint_20261102/joint_data.py) 调用 [task.calibrate](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/36e9ddd099e09688593bccf2c32d1dfabc39ac99/tools/hcsn/task_value_factorial_20261030/task.py)。ContentAdapter 验证冻结 FullHX source/checkpoint；calibrate 在单独 RNG namespace 中生成平衡 64 包，逐包做实际读取与固定 decoder 推理，记录 symbol、observation、payload hash 和成本。

本轮没有重新运行 decoder。恢复程序核对 10 个 Git 分片、完整归档与全部 3550 成员，重计保存行并核对 64 原包，得到 `[[32,0],[0,32]]`。按 `(counts+.5)/(row_count+1)` 生成 `[[.9848484848484849,.015151515151515152],[.015151515151515152,.9848484848484849]]`，与原模型及 E6 一致。结论来自原始记录，不是从小数形状猜样本量。

“TRAIN only”指这些样本的用途，冻结 FullHX classifier 没有在这 64 包上训练。64 个包均唯一，且与原 train/validation packet hash 交集为零。身份不重叠不等于由哈希证明统计独立；概率覆盖仍条件于固定 decoder、独立同分布 packet 生成族及一致的特征/数值管道。

每类错误率 e 在 n=32 次中出现零错的概率是 `(1−e)^32`。单侧失误概率 δ 时，上界 `u=1−δ^(1/32)`；非零错误时退回 [0,1] 可组成保守覆盖规则。两类固定 fit53 使用 δ=.025 时 joint 95% 上界为 0.1088811606793529。若还需要覆盖从五个 fit 中选择的过程，对十行预分配 δ=.005，上界为 0.1525915063951609。两种界都已用精确有理二分向外包络并验证尾概率不等式。

后续主候选采用较保守的**五 fit × 两类**范围；fixed-fit 数值仅作理论对照。95% 是校准实验设计的覆盖水平，不是观察零错之后的条件概率。它不覆盖开放域内容分布、decoder 替换或未知状态转移误差。

## 4. 可认证的终点修复与未闭合条件

完整证明见 `ROBUST_ENDPOINT_PROOF.zh.md`。给定允许输入构造的 posterior 区间 [L,U]，只在父动作已经提交时改标：父标签0且 L>1/2 时改为1；父标签1且 U<1/2 时改为0。其他动作不变，因此 continuation、停止时机、任务费用与路径分布保持不变。单次毛收益下界分别为 4L−2、2−4U。

此处若固定 stored dynamics，保证也只条件于该 dynamics。当前没有真实未知转移 law 的可信集合；不能把 truth NPZ 填进候选后称为权重自修复，也不能用曝光世界的最大偏差代替集合证明。额外运行费用必须覆盖所有调用，即使没有改标；局部正优势不等于生产 NDU 通过。

## 5. Continuation 一致规划的真实入口

恢复的 `planning.py::compile_own` 已有 learned-model 全 Q Bellman 规划：OwnTableLaw 从 checkpoint 获取 tables/coordinates，再使用公共合法图、checkpoint confusion，枚举完成观测与 failure。纯计算不需要 independent truth 或终点 label，可以作为 B 的 continuation 一致性对照。

但是 `planning.load_context` 间接执行 run_head_edit.py 顶层，会加载 truth NPZ/参数。新构造入口必须只装载受审纯定义及允许输入，不能直接复用这个 loader。完整 planner 有额外 DP、世界专属表容量、编译/校验/序列化成本；它是程序修改，不是同容量的 4324 权重直接编辑，也不意味着真实环境最优。

## 6. 实际执行与后续状态

原训练恢复程序 CPU 0.879081015 秒；Pocket4 保存矩阵独审 CPU 0.69467449 秒。它们分别是局部程序计时，不是审计/下载总成本。本轮新 Actor、DP、梯度和世界生成计数均为零。原177、fresh64、语义A/B的失败结论不变。

后续协议将固定 E6/R3/point-A/robust-A/terminal-B/own-law-C，复用同 epoch 241 的 Actor 输出，先做开发机制检查，再在全部候选冻结后一次生成新64。校准区间、数据隔离、Markov 归一化与数值语义、原奖励 word 和二元支付 PMF 的区别、完整费用和停止门必须先明确。当前没有启动该评估。

保留 local Git 缺少二进制对象、UTF-8 blob 接口拒绝和 workspace ENOSPC 的恢复记录。未禁用 TLS、未改写正在训练的模型，也未覆盖旧结果。
