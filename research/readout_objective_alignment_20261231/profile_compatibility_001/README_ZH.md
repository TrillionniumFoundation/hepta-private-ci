# 166 参数来源与吸收／反射 profile 兼容性清单

## 结论与本次范围

九臂读出研究的 166 个初值来自 seed 271 的原始坐标、吸收边界 QVI 模型第 20 轮检查点。该模型由 Adam 和真实自动微分／BP 训练；它不是从零训练的无 BP 模型，也不是 anchored 模型、通过验收的 inverse 编辑结果或 reflected pilot 的训练终态。

本次用 Python 标准库读取原 NPZ 的 NPY 数组字节，独立验证七组 float32 参数逐项精确扩展为 float64 后，得到的 1328 字节与本轮 initializer 完全一致，也与原生吸收模型 trained_raw.hcsnq 的参数段完全一致。该检查未导入 Torch、NumPy 或模型代码，未反序列化 pickle；零次模型前向、零次拟合，没有重新读取官方测试数据，没有调整候选或采用门。

**参数来源一致不等于前向函数兼容。** 本轮实际执行反射 profile，改变了上边界处理、Call 尺度、局部相场和部分边界算术。九臂内部固定的是同一组数值及同一个反射函数；不能称为对原始吸收 checkpoint 的修复。

## 来源链

| 环节 | 来源／成员 | SHA256 |
|---|---|---|
| 原训练包，287343B | 历史 c3a090 提交的 training_seed271_initial.tar.gz | 1ab993099dd0be33c78316837a4edd29f5377957fa7f7ae4f188a9eae40f4fd6 |
| 选中 checkpoint，4107B | training/results/qvi_271_selected.npz | c896435c592be5eab59f12d0045c684af2dae93dc6b34a7f454ae5dc67bbfaa2 |
| 第 20 轮 checkpoint | training/results/qvi_271_epoch20.npz | 与 selected 完全同字节 |
| 原生吸收模型，1526B | codex-rs/hepta-neuron/fixtures/hcsn_qvi/trained_raw.hcsnq | 143327a76405958b17ccf3ea6f7c3db50b5f4f9efca4c7f339104562a7b39299 |
| 无头 initializer，1328B | tools/hcsn/reflected_network_20261221/fixtures/initializer.f64le | a009c7ad20d62c2f179f429fa87ac59add1a40bd5bfb8432aa4a48a2d186e0e9 |
| 冻结 body，前 76 个数／608B | 同 initializer 前缀 | dfce2c3f80e6793d78ef035ef38160c1ae807c221dad642eacb2fc656f8edae0 |
| prior 读出，后 90 个数／720B | 80 个矩阵项及 10 个偏置 | 63ea26ad79e265f990c8e3992e21f6760534a36d93b9054f82a757607fc6fadc |

固定来源：[原训练包](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/c3a090dc05ece8a6c821cd9fc39fd489ec33d38b/research/hcsn_continuous_boundary/experiments/primary_training/archives/training_seed271_initial.tar.gz)、[SUMMARY](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/c3a090dc05ece8a6c821cd9fc39fd489ec33d38b/research/hcsn_continuous_boundary/experiments/primary_training/SUMMARY.json)、[逐成员清单](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/c3a090dc05ece8a6c821cd9fc39fd489ec33d38b/research/hcsn_continuous_boundary/experiments/primary_training/ARCHIVE_MANIFEST.json)、[原生导出记录](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/6cfe32e45411b6d7b7e9c7492ea76f368d882252/codex-rs/hepta-neuron/fixtures/hcsn_qvi/TRAINED_EXPORT.json)、[initializer 来源记录](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/6cfe32e45411b6d7b7e9c7492ea76f368d882252/tools/hcsn/reflected_network_20261221/fixtures/SOURCE.json)。

中间转存经 reachable_inverse_20261221 原始模型 inspect 的 raw_parameters.json；目录含 inverse 不表示采用了编辑候选。本次直接比较最早训练 checkpoint 与最终 initializer，避免只从中间目录命名推断身份。

| 数值下标，左闭右开 | 原 checkpoint 字段 | 形状 | 本轮角色 |
|---|---|---|---|
| 0–20 | input | 4 × 5 | 冻结 body |
| 20–28 | bias | 8 | 冻结 body |
| 28–44 | raw_gains | 8 × 2 | 冻结 body |
| 44–68 | links | 24 | 冻结 body |
| 68–76 | initial_boundary | 8 | 冻结 body |
| 76–156 | readout | 8 × 10 | 可编辑读出 |
| 156–166 | offset | 10 | 可编辑偏置 |

原 Torch state_dict 还含物理／网格缓冲区。导出按固定数学常数重建缓冲区，本次没有声称其 float32 与原生 float64 字节相同，也没有把它们计作学习参数。精确相同结论仅覆盖上述七组参数。

## 原始训练及预处理

原包 train_validation.py SHA256 为 69641247c449e522f3957e95eebf031d7283a426a234ecf15eedbc48cf7b3aaa。实际 raw 分支调用 neuron_fast.Network("qvi", 271, dtype=torch.float32, device="cuda")，交叉熵损失执行 loss.backward()，Adam 学习率 .02、batch 256、20 轮；全局梯度范数裁剪门 5。原回执记录 480 次更新、0 次实际裁剪。只在 0、5、10、15、20 轮按开发集交叉熵最小值选择，平局保留最早项，最终选中第 20 轮。

原回执记录 Tesla T4、raw 模型 elapsed 222.330452459 秒、开发正确数 1135/1495。这是历史观测，不是本次重新测量，也不能与本轮 CPU 读出时间直接作算法速度比较。initial 包 scientific_success=false 来自之后 anchored 模型的限时中止；raw qvi_271 自己已完成 20 轮，不能混淆整个启动器与单个模型的状态。[历史训练说明](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/c3a090dc05ece8a6c821cd9fc39fd489ec33d38b/research/hcsn_continuous_boundary/experiments/primary_training/README.zh-CN.md)

本轮没有使用 anchored checkpoint 664fb57393192de45959107c0549165ee41df953a629878f37801a0ab4be528a。anchored 分支另有训练特征缩放、动态空间零输入参考及读出折叠；也没有使用 reflected pilot 的 24 次更新终态。[比较协议](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/6cfe32e45411b6d7b7e9c7492ea76f368d882252/tools/hcsn/reflected_comparison_20261221/EXECUTION_PROTOCOL.json)

原数据只有官方训练侧 7494 行；按类别分层、拆分种子 20261208851，得到 5999 拟合／1495 开发。预处理是：

1. 前 16 个坐标转 float32，reshape 为 8 × 2，除以 50 再减 1。
2. 位移为相邻归一化坐标之差，第一个点位移为零。
3. 第五维是 8 点间从 −1 到 1 的 float32 等距位置。
4. 每点重复 10 次，共 80 个内部数值步，不能称为真实物理采样时钟。
5. 最后一列是 0–9 的整数标签；raw 分支没有 anchored 特征标准化。

原训练 NPZ SHA 为 f2fa113df27bcb7b79f8131e0477b7560b5d44c6788aeccd9bbe92bcb9e47160；split SHA 为 ebfc06efe1a440a93699e851fe9a31801e87290337905a02ad7781ef06732e20。后续恢复脚本保留该 float32 预处理，再用于原生 f64 输入。[恢复脚本](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/6cfe32e45411b6d7b7e9c7492ea76f368d882252/tools/hcsn/qvi_sensitivity_20261221/restore_training_inputs.py)

1495 开发集历史已经曝光；本轮 256 拟合行及 128 训练前缀锚点也不是独立 retention 集。官方测试已在九臂研究中按冻结协议用于主候选确认／采用门及描述性评分，不能在未来再次称为未触及测试集。对历史全仓是否更早使用过官方测试，仍不作保证。

## Profile 兼容性逐项清单

| 项目 | 原始训练／原生吸收 profile | 本轮反射 profile | 判断 |
|---|---|---|---|
| 学习参数 | Torch f32，原生导出 f64 | 同 166 个 f64 数 | 全部参数字节一致，静态核对通过 |
| 拓扑 | 8 cell、4 下层，8 条自连接及 16 条下层到上层连接；仅下层直接读输入 | 同拓扑及索引 | 结构兼容，不证明函数兼容 |
| 固定常数 | 40 active 格、8 age 槽，dt=.0125、reset=.2、delay=.1 等 | 复用相同常数 | 该部分兼容 |
| 下事件／FIFO／reset | 下事件进入完整 age FIFO，在新移动坐标中 reset | 保留这些操作 | 结构复用 |
| 上边界 | 上界流失计入 escape 累积量 | 把原核新移除的上界质量还给最后 active 格，要求 escape 为零 | 动力学不同 |
| 局部 Call/Risk 场 | 原 local_fields／PhaseFields | 反射 Fields 重算，Call 尺度与场公式改变 | 控制器输入改变；逃逸量小也不证明同函数 |
| 边界算术 | 原 LOW + SPAN × sigmoid，训练 f32，原生吸收 f64 | 自身 bounded-boundary 算术与校验 | 数值路径不同 |
| 8 维特征 | 上层 4 个归一边界的时间平均及最终值 | 汇总形状相同，但状态来自反射动力学 | 不能保证特征值相同 |
| 90 参数读出 | 8 × 10 矩阵及 10 偏置 | 相同布局，本轮只更新此处 | 编辑对象明确；保护限于指定反射样本 |
| 格式／身份 | 带 HCSNQ001 头、常数和 shape 校验的 1526B 模型 | 无头 1328B initializer，构造器明确不承诺旧模型兼容 | 不能当作跨 profile 可部署 checkpoint |
| 九臂冻结 body | 数值先由吸收模型训练 | 这些数值与反射函数在九臂间都固定 | 内部比较成立；不是吸收／反射对照 |

训练 neuron_fast.py SHA 为 acbfa63df90ca2e8b88557a979b90b1d6262d3bda70d30abbdab70c0014617a2，继承 upstream/neuron.py SHA 为 fb9560c4d7d194a40c99e6728cd5a2f4c9161174c3db0b24dc0d76c30d8ac13c，均在原包中。fast-age 实现保留全部 FIFO hit 状态与梯度，只递推线性观察并周期重算；不是两矩状态闭包。

原生吸收源码：[hcsn_qvi.rs](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/6cfe32e45411b6d7b7e9c7492ea76f368d882252/codex-rs/hepta-neuron/src/hcsn_qvi.rs)。本轮反射源码：[network.rs](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/6cfe32e45411b6d7b7e9c7492ea76f368d882252/tools/hcsn/reflected_network_20261221/network.rs)、[reflected_ops.rs](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/6cfe32e45411b6d7b7e9c7492ea76f368d882252/tools/hcsn/reflected_boundary_20261221/reflected_ops.rs)。其 profile 是 hepta.hcsn.reflected-network.fixed-physics.8cell-166parameter.research.v1 与 hepta.hcsn.reflected-upper.fixed-L.research.v1；源码已明确旧布局仅为数值 initializer。

旧仓另有原生吸收对训练预测的回归记录；本次未重跑，而且该旧回归不能跨越到反射 profile。[fixture 说明](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/6cfe32e45411b6d7b7e9c7492ea76f368d882252/codex-rs/hepta-neuron/fixtures/hcsn_qvi/README.md)

## 对当前结论和 Cell 合同的限制

九臂结果只能支持：在固定反射表示与固定数据下，读出目标和有限锚点约束影响平方损失、分类决策及保护行为。它没有定位原始吸收 representation 的瓶颈，不能证明其已修复，更不能把生成这组 body 参数时的 BP 成本抹去。

实际 Cell 更新合同至少应绑定执行中的 body／encoder 摘要、runtime profile、预处理、特征顺序及目标单位。只查 608B body hash 或 166 参数 shape 不足以决定特征能否合并：同一参数在不同算子下可生成不同特征。若以后研究吸收 checkpoint 的修复，应使用对应吸收 forward，另行冻结协议及确认数据身份。本次没有启动该实验。

## 附件

- [CHECKPOINT_PARAMETER_IDENTITY.json](CHECKPOINT_PARAMETER_IDENTITY.json)：直接字节核对回执，SHA256 8c1bb8ca31754625e001ce19862720d3f591826483fe14891fbe29a2bf293838。
- [SOURCE_READ_RECEIPT.json](SOURCE_READ_RECEIPT.json)：原档案与源成员哈希；绝对路径记录历史保存位置。
- [check_parameter_identity.py](check_parameter_identity.py) 与 [CHECK_INPUT.json](CHECK_INPUT.json)：实际执行的标准库静态脚本及固定输入。脚本从记录的 Mac 目录读取原档案；异机复核需准备该目录或明确记录路径修改。脚本不执行模型、不读取数据集数组。
- [SOURCE_PINS.json](SOURCE_PINS.json)：固定来源身份。

这些材料追加来源说明，没有改写九臂协议、权重、失败门、结果或原始包。它们不是新训练实验。
