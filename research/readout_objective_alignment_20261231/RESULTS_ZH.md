# 冻结读出目标对齐：九臂消融、单次官方确认与数值审计

## 结果与适用范围

本轮针对既有 PenDigits 冻结读出在历史开发集上从 75.92% 降到 68.16% 的退化，完成了预先冻结的九臂对照。预指定主候选为“最小 logit 边际投影 + 原训练锚点的半边际保护”，没有根据确认结果换臂或追加调参。

主候选在完整官方 test 的正确数为 **2524/3498**，原模型为 **2520/3498**，净增 **4**，即 **0.11435 个百分点**。配对变化为 **25 个修复、21 个回退**。它通过了事先约定的“正确数严格增加”的弱确认门；这个结果不能证明显著、无偏的泛化增益、PoUW 净收益或生产采用资格。确认结果里的 production_adoption_or_reward_authorized 仍为 false。

该实验只涉及同一个冻结的神经算子 body、256 条有标签拟合记录及 90 个线性读出参数。它没有训练新的 foundation model，没有改变 Agentd，没有实现用户轨迹接入，也没有证明全面替代 BP。

## 1. 固定输入、协议与实际读取顺序

独立研究树固定在 hepta-private-ci 的 **6cfe32e45411b6d7b7e9c7492ea76f368d882252**。原 64 组数学控制与 12 个 Autograd 成本进程没有重跑。原样本顺序、8 个 body 特征、bias=1、166-value initializer、256 条拟合标签和已有划分保持不变。

| 身份 | 固定值 |
|---|---|
| 原研究归档 | RAW_RESULTS.zip，21,510,946 bytes |
| 原研究归档 SHA256 | 68004d36837b091dd4c0f6cf22163d8ba66438f7d8488cb4d6b1048f90b0725f |
| 复用的批量 one-hot 解 NPZ SHA256 | 18fba889954f0640d880cb95ddb02dc8c5910631ffb3aaa3b19a6a3ccdcc82e1 |
| 最终冻结协议 SHA256 | 3dbf84851d8437f6a6cdcfbd39bbd55c2ad0824154e4f240c761b7fed777a4f8 |
| 审查前协议 SHA256 | be369f93857c9ff9e004e1251dcfd434b433f8d6b87c9d3664f71fcbb2e6d5f1 |
| 九臂候选封存 SHA256 | 5186c666d0b65881f8337f36deda49b333bf54c9fab948fd8e87e3742aebe0ae |
| 官方 test 源文件 SHA256 | 8bd03229c5c5291fefe43e45465dd948d2645bf23328b9d993e0b777666b2015 |
| 单次确认 RESULT.json SHA256 | 0f85bc74698fe70d21f1f927eb526a92496466ce47fbcdae863f2de2882f695c |

候选在 **2026-12-31 13:57:33.032708 UTC** 全部封存；随后取得官方训练源，只用于验证既有 fixture 的逐字节编码与归档 body 的原生输出。验证在 **14:06:07.234269 UTC** 完成，官方 test 下载在 **14:06:07.241513 UTC** 才开始。全部 3498 行保持官方顺序，无筛行、重采样或 seed 搜索。

两版协议的 confirmation.secondary_endpoints 都事先写明 “all predeclared arms shown”；其余八臂官方 test 分数是描述性机制控制，不是额外的主候选筛选。selection.other_arms 禁止根据开发集或 test 结果换臂，因此报告九臂 test 并非协议偏离。该 test 的结果确实参与唯一主候选的确认/采用门，不能同时称它完全不参与采用决策。

1495 条历史开发记录已经曝光，只作为诊断。原训练顺序的前 128 条仍是训练样本，不能称独立 retention 集。早期归档声明官方 test 未打开，但全仓历史是否曾使用它没有得到证明，故称“本轮未参与候选构造和臂选择的官方 test 单次确认”，不宣称全研究历史从未见过的数据。

官方 UCI 元数据将 30 名训练 writer 与 14 名 test writer 区分；文件不提供逐行 writer ID。本轮不作无条件 row-IID 显著性推断。事后仅对已保存原文件核对坐标完全重复：test 与官方 train 的完全重复坐标行数为 0，test 内重复为 0；没有据此删除任何行或改变分数。

## 2. 退化原因审计与可证伪控制

本轮执行的是 reflected operator：固定归档 network.rs 的 step() 调用 reflected_law_step，PROFILE 为 hepta.hcsn.reflected-network.fixed-physics.8cell-166parameter.research.v1。166 个起始数值则来自已训练的 absorbing-profile 模型；source_refs/INITIALIZER_SOURCE.json 明确声明它不是新的兼容 checkpoint。前 608 bytes 是该来源的 76 个 body 数值参数，进入原实验的 reflected 执行语义；本轮九臂之间这些数值与 reflected 函数同时冻结，但不能把它称为与来源 absorbing 模型完全相同的 body 函数。本轮研究的是这一数值迁移初始化下的冻结 reflected 表示，不能据此宣称修复或保留了原 absorbing checkpoint，也不是两个 profile 的同等训练比较。

未发现标签错位、样本顺序错位、参数布局错位或遗漏原预处理。旧 initializer 的第 76..165 个 float64 按 C-order 组成 9×10 读出；前 608 个 body bytes 在全部候选中保持不变。原训练 logits 的 NumPy 复现最大误差为 3.55e−15。进一步重编译四个逐字节固定的归档 Rust 源文件后，256 条训练行及 1495 条开发行的特征与原 logits 最大差均为 **0.0**。完整官方 train 的重新编码与原 fit/development fixture bytes 完全一致。

原目标为 sum-SSE + lambda×prior penalty，lambda=1；实现没有意外把 mean loss 当成 sum loss。原 logits 的类别差分 RMS 比 one-hot 大约 **12.676 倍**，而特征 Gram 的特征值从 **0.04096935** 到 **312.96152**。原 one-hot ridge 对 prior 各方向的保留率 lambda/(eigenvalue+lambda) 因而从约 **0.96064** 到 **0.003185**，不是统一温度缩放。

两个预定控制给出明确的机制排除：

- 将 one-hot 减去所有类别共同的 0.1，在相同 isotropic ridge/prior 下不改变类别差分解。本次系数对比误差为 2.26e−14，开发与 test 的预测全部与原 ridge 相同。
- 正温度缩放不改变 argmax。用训练集拟合得到 T=0.1532819388，12 次标量 CE 求值；开发与 test 预测仍全部与原 ridge 相同。它显著改变 CE，但不能修复排序错误。

训练 RMS 目标缩放与固定 lambda=256 控制也没有恢复原准确率；这阻止了把退化简单归结为“把尺度乘回来就好”或“正则调大就好”。这些有限消融并不识别全部因果机制。可以支持的具体判断是：原平方最优点与有限表示下的分类决策并不一致，统一校准和共同分数平移不足以解释或修复该错配。

## 3. 目标兼容编辑及有限保护保证

完整推导见 [THEORY_ZH.md](THEORY_ZH.md)。对训练样本先把原 logits 欧氏投影到所有真实类别边际至少为 1 的闭凸多面体。原来已满足边际的 logits 不动；其余行采用排序水位的唯一最小改动投影。121/256 行目标改变，逐行投影的最大 stationarity 残差为 2.22e−15，最大 primal/complementarity 残差为 0。

令 R=T−XW0，再最小化

    f(Delta) = 0.5 ||X Delta - R||_F^2 + 0.5 lambda ||Delta||_F^2.

主候选另要求：前 128 条训练记录中原来正确的每条记录，对每个竞争类保留至少一半原正边际。这里有 **92** 个保护样本、**828** 条线性约束；Delta=0 可行，lambda>0 使目标严格凸。

对有限正边际集合，半径

    r = (1-rho) min_(a,k!=y_a) g0_(a,k) / (sqrt(2) ||x_a||_2)

的 Frobenius 球全部可行。本次保护特征 rank=9，仍有正半径 **0.01424831605**。实际编辑范数 **1.593301221** 在此充分条件的球外，但逐条线性约束仍通过。满秩保护特征不意味着边际保护必然强迫零更新。该结论只涉及已声明的有限保护样本，不保证未来数据或所有旧能力。

| 原求解器保留的检查 | 结果 |
|---|---:|
| SLSQP 迭代 | 57 |
| 目标 / 解析梯度 / 约束函数调用 | 142 / 58 / 144 |
| 最大原始约束违反 | 6.2394534e−14 |
| scaled stationarity | 3.1183031e−8 |
| scaled complementarity | 2.2389436e−15 |
| dual 最大负值违反 | 0 |
| 最小原保护边际 | 0.05388905136 |
| 最小要求的半边际 | 0.02694452568 |
| 最小实际保护边际 | 0.05821138480 |
| 92 个保护样本实际 argmax 全部正确 | true |

最小边际三项只是摘要；逐约束通过由完整 A、b、slack 核验，并不是只比较三个最小值。常量约束 Jacobian 的返回次数未单列计数，其时间仍包含在更新窗口内。

SLSQP 使用解析二次目标梯度与常量约束 Jacobian，不对神经 body 反向传播；它仍然是迭代数值优化，不是“完全无优化”。

### 原乘子留存缺口与独立浮点证书

原运行保存了 KKT 汇总数值，但未逐项保存 SLSQP 的 multiplier 向量。这是已公开的原始留存缺口。没有重跑求解或覆盖原结果。

certificate_001/ 是后续只读验证：对固定保存的 primal 与其两个活跃约束构造新的非负 dual 向量，并保存全部 X、标签、目标、A、b、slack、梯度及新 dual 数组。这个向量不是伪称恢复的原 SLSQP 内部状态。

新证书的 scaled stationarity 为 3.1183031e−8；primal=98.01138419894723，float64 dual=98.0113841989474，signed gap=−1.7053e−13，较稳定恒等式给出 −1.4330e−13。微小负号与约束的 float64 微小不可行/舍入一起原样保留，不能据此声称区间算术证明的精确可行或精确最优。

## 4. 所有九臂结果，包括失败

训练和历史开发结果均保留；官方 test 只运行一次共享原生前向，再对九组已封存读出作描述性评分。

| 方案 | 训练正确 /256 | 历史开发正确 /1495 | 官方 test 正确 /3498 | test mean CE | 相对 prior 的修复 / 回退 | 预定数值资格 |
|---|---:|---:|---:|---:|---:|---|
| 原 prior | 195 | 1135 | 2520 | 0.972613 | 0 / 0 | 保持原状 |
| 复用 one-hot ridge | 181 | 1019 | 2333 | 1.875852 | 128 / 315 | 通过 |
| 中心化 one-hot | 181 | 1019 | 2333 | 1.875852 | 128 / 315 | 通过 |
| ridge 正温度 | 181 | 1019 | 2333 | 1.218609 | 128 / 315 | 通过 |
| 训练 RMS 尺度目标 | 175 | 1001 | 2216 | 1.300626 | 118 / 422 | 通过 |
| one-hot，lambda=256 | 180 | 1066 | 2303 | 1.076603 | 49 / 266 | 通过 |
| 无硬保护的边际投影 | 196 | 1136 | 2514 | 0.972437 | 24 / 30 | 通过 |
| **预指定：边际投影 + 保护** | **197** | **1135** | **2524** | **0.970122** | **25 / 21** | **通过** |
| softmax CE 最后迭代 | 200 | 1127 | 2506 | 0.981068 | 67 / 81 | **未通过，保留诊断值** |

主候选在历史开发集上与 prior 同为 1135 正确，但有 10 个修复及 10 个回退；不能称逐样本能力完全保持。无保护边际编辑的 test 净变化为 −6，说明这个样本上的硬保护有影响，但不能把有限实验推广为所有分布上的保留定理。

### CE 对照的失败应如何解释

CE 臂是相同 90 参数、相同标签/表示/prior 上的 sum-CE + 0.5 lambda ||W−W0||²，使用 HIPS Autograd 真正的 reverse-mode 梯度与 L-BFGS-B。原始梯度与独立解析表达式初始对照误差为 1.06e−15。

它完成 47 次迭代、52 次目标求值、54 次 reverse-mode 梯度求值；优化器报告相对目标变化收敛，但最终 scaled gradient **6.6948955e−7** 大于预定 **1e−7** 门，因此资格为 false。没有为它追加迭代或调整门限，表中只是原固定末迭代的描述性分数。

后续解析梯度核验给出 ||gradient||₂=5.1614e−6。由于全部参数具有 lambda=1 的二次正则，目标是强凸的，其目标最优性差距上界 ||gradient||²/(2lambda) 约 **1.3320e−11**，只是 float64 诊断。原失败资格保持不变，但这个数值说明，不能把“未过这条缩放梯度门”解释成离 CE 最优点很远，更不能作为 BP 优化不足的证据。CE 训练准确率最高而 test 减少 14 个正确样本，同样提示训练目标改善不保证确认集收益。

## 5. 预算、计时和遗漏成本

每臂在固定顺序的一次新进程中运行，BLAS/OpenMP 线程均为 1，每臂相同 60 秒 wall 上限。没有重复计时或择优选速度。NumPy 2.3.5、SciPy 1.16.3、HIPS Autograd 1.8.0。独立科学 Python 路径与准确 argv 保存在进程回执中。

| 方案 | 完整子进程 wall 秒 | 完整 owned-child CPU 秒 | 目标构造/更新/求解验证窗口 wall 秒 |
|---|---:|---:|---:|
| prior | 0.524224 | 0.391991 | 0.000039 |
| cached ridge | 0.320931 | 0.314011 | 0.000035 |
| centered | 0.331018 | 0.311924 | 0.015198 |
| temperature | 0.315510 | 0.311712 | 0.000673 |
| scale matched | 0.254958 | 0.253482 | 0.000425 |
| lambda=256 | 0.289919 | 0.287524 | 0.000393 |
| margin projected | 0.347291 | 0.336698 | 0.005418 |
| protected primary | 0.356450 | 0.353964 | 0.060433 |
| CE last iterate | 0.448083 | 0.400712 | 0.172952 |

完整进程 CPU/RSS 来自 Linux wait4 对该 owned child 的记录；wall 包含启动与不超过 5ms 的完成轮询粒度。worker 内部另有导入、输入读取/身份验证、更新与训练诊断/写盘窗口。单次进程成本受导入、系统调度与文件缓存影响，不能据此给出稳定速度比。cached ridge 和 prior 没有重新拟合，它们的本轮加载时间不能拿来冒充原训练成本。

所有候选构造复用既有特征，新增 body 前向/反向均为 0；这不表示特征获取免费。确认另用 Rust 1.95.0 编译原生 exporter，完整官方 test 进行了 3498 次 body 前向、279840 个步进，无 body backward，子进程 wall=2.151775 秒，user CPU=2.141507 秒，system CPU=0.008013 秒。编译、旧特征精确复现、数据下载与整次确认的回执独立保留；整体确认 wrapper wall=21.156355 秒。

后续固定权重证书是单独验证成本：完整子进程 wall=0.540829 秒，owned-child CPU=0.393659 秒；不混入原训练窗口，也不宣称它是生产认证器的成本。未测量功耗、用户轨迹采集、隐私治理、跨节点通信、激励结算或长期回滚成本。

## 6. 与 native Cell、去中心化训练及 PoUW 的距离

固定6cfe的仓库已经有 [task_margin_edit_20261230_r3](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/6cfe32e45411b6d7b7e9c7492ea76f368d882252/tools/hcsn/task_margin_edit_20261230_r3/DEVELOPMENT_ZH.md)：二类动态旧符号保护、L1/LP预算及F32精确dyadic存储准入，其旧开发结果没有得到同时满足静态增益与动态保持的字段。本轮不是仓库首次引入边际保护；增量是原PenDigits十类平方目标退化的固定九臂机制消融、多类最小logit投影QP与单次官方确认。这里的float64残差诊断也不冒充该旧模块的精确定点准入。该文与实现的补充核对发生在本轮候选和确认结果已封存之后，未据此改候选。

共享完全相同的 encoder、prior、目标构造、单位及动作坐标时，二次部分的 XᵀX、XᵀR、目标能量可相加，prior 只加一次。但硬保护还依赖各锚点的特征、类别与原边际，不能从 Gram/RHS 独自恢复，摘要开销会随约束增长。

本次绝对投影目标最大绝对值为 **11.5461**，有 **94** 个目标元素超过现有 native V1 目标输入的绝对值 8 上界；残差目标最大绝对值为 **4.4433**，本数据无残差元素越界。这说明“改用残差合同”是可进一步设计的工程方向，不证明已能直接接入。目标单位/语义、定点舍入、统计合并和版本均须显式匹配；本轮的 166-value float64 initializer 不是 CellHeadV1 wire payload。

局部二次目标可验证、有限锚点可保护，与实际 PoUW 有用性是不同命题。当前 +4 的单次弱门结果没有扣除全链路成本，也不能支持奖励发放。继续推进需要在另一个预先冻结、与本次选择分离的真实任务/用户轨迹分布上验证有用性，并用确定的失败和回滚合同管理遗忘。不能在这同一官方 test 上继续调参，然后把新的提升重新称作独立确认。

## 7. 原件入口与复算

完整新实验原件包 **readout_alignment_raw_001.tar.gz** 包含 102 个文件，3,458,698 bytes，SHA256：

    60cdab3f89908ec1072982919b196b4d19bf4a1bf9b53e3b4dcd024b05879fc5

它是新增实验的归档，不包含上面另行标识的 21,510,946-byte 前序 RAW_RESULTS.zip。后续 certificate_001/ 与此报告另存，不伪称已经包含在较早封存的 raw_001 包内。

| 文件/目录 | 内容 |
|---|---|
| PROTOCOL.json；protocol_history/；PROTOCOL_REVIEW_REVISION.json | 冻结协议、审查前版本与审查修订记录 |
| run_001/CANDIDATE_SEAL.json | test 前所有候选的哈希与资格 |
| run_001/<arm>/ | 固定 float64 参数、NPZ、原求解轨迹、指标和进程回执 |
| confirmation_001/RESULT.json | 九臂确认结果、混淆矩阵、配对计数、确认门 |
| confirmation_001/official_test_predictions.csv | 全部 3498 行的真实标签和九臂预测 |
| confirmation_001/{fit,development,official_test}.csv | 原生 body 特征、标签与 prior logits |
| confirmation_001/PRE_TEST_INPUT_VALIDATION.json | fixture 逐字节与旧特征/输出完全复现 |
| native_original/；source_refs/ | 精确原生源和既有预处理/初始化来源 |
| certificate_001/ | 后续固定候选的原始约束数组与新 dual/CE 梯度诊断 |
| THEORY_ZH.md | 目标、投影、边际保护、合并条件和理论范围 |
| align_methods.py；run_alignment.py；confirm_official.py | 原实验实现；运行后未改原候选生成源 |
| feature_export.rs | 实际编译的格式化包装器，SHA256 69dabd2407fe24b2f0ecef0823c027d774c1f5b0225f470d8b5803fd83621b01 |
| verify_frozen.py | 后续只读证书，SHA256 664c4bac9aef5dd6bac20a69eb800648bffa7eee897c321ddb3d8015e88fce38 |

特征 CSV header 为 sample,label,f0..f7,l0..l9。构造 X 时按 f0..f7 后追加常数 1。各臂 WEIGHTS.npz 的 weights 和 original_prior 都是 9×10；CANDIDATE.f64le 为 166 个 little-endian float64，其中最后 90 个值按 C-order 还原读出。A、gradient 与 Delta 的约束计算则按 F-order 向量化，两个布局不能混用。

原复现实验、独立浮点诊断及根代理独立复算的证据身份分开保留。原始失败、原资格以及很小的负 signed gap 均不删改。

## 参考

- [UCI Pen-Based Recognition of Handwritten Digits](https://archive.ics.uci.edu/dataset/81/pen+based+recognition+of+handwritten+digits)，DOI 10.24432/C5MG6K，Alpaydin 与 Alimoglu，CC BY 4.0。
- [原官方训练文件](https://archive.ics.uci.edu/ml/machine-learning-databases/pendigits/pendigits.tra)与[原官方测试文件](https://archive.ics.uci.edu/ml/machine-learning-databases/pendigits/pendigits.tes)。
- [Crammer 等，Online Passive-Aggressive Algorithms，JMLR 2006](https://jmlr.org/papers/v7/crammer06a.html)：最小改动与分类边际约束已有成熟先例，本轮不声称新优化算法。
- [Guo 等，On Calibration of Modern Neural Networks，ICML 2017](https://proceedings.mlr.press/v70/guo17a.html)：温度校准的相关背景；本轮使用训练集拟合温度，不冒充独立校准评估。

