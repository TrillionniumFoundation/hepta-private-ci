# 两仓进度复查

第 55 次起的[后续主线、候选与分支清点](PROGRESS_2.md)。

2026-12-26 11:16–11:22 UTC。最初的[主线及研究分支审计](AUDIT.md)和[链侧审计](https://github.com/TrillionniumFoundation/Trillionnium-Chain/blob/984e9c48f3d3c491d9154bef586d7b9cea9a9450/qualification/cell-routing-20261226/AUDIT.md)保留原始时点。两条 main 仍为 da9e4800 和 660e56dd。这里另外读取四条正在推进的研究分支，以及六项集成或研究候选。不是第二次全量分支枚举。

## 六个候选

[固定头、状态分布与失败名称](followup.json)按提交读取并核对条数及编号唯一性。工作流是 Actions 运行，检查是该提交上 GitHub 返回的 check runs，一次工作流可包含多项检查。两个计数不能相加，观察也非原子。0 次失败但仍在排队不代表通过。

| 候选 | 提交前缀 | 失败工作流 / 全部 | 失败检查 / 全部 | 当前判断 |
|---|---|---:|---:|---|
| [Hepta #8811](https://github.com/TrillionniumFoundation/hepta-private-ci/pull/8811) | 3706286e | 1/3 | 5/47 | 阻断 CI 失败，目标为研究分支 |
| [Hepta #8795](https://github.com/TrillionniumFoundation/hepta-private-ci/pull/8795) | 77db76ad | 1/3 | 4/47 | 阻断 CI 失败，目标为修复分支 |
| [Hepta #8806](https://github.com/TrillionniumFoundation/hepta-private-ci/pull/8806) | 96bb8dfb | 0/4 | 0/9 | 新头，9 项排队 |
| [Hepta #8809](https://github.com/TrillionniumFoundation/hepta-private-ci/pull/8809) | cfdfe08e | 0/64 | 0/88 | 88 项排队 |
| [Chain #1107](https://github.com/TrillionniumFoundation/Trillionnium-Chain/pull/1107) | f1c354e8 | 8/20 | 33/136 | 涉及契约、外部证据和跨架构等失败 |
| [Chain #1118](https://github.com/TrillionniumFoundation/Trillionnium-Chain/pull/1118) | 56b7bce0 | 0/32 | 0/69 | 61 项排队、5 项执行中 |

这里核对的是状态与范围。处于不同基线、不同头的失败不能自动归因到某个 Cell 算法。所有六个候选在观察时均未合并。

## 研究分支的增量

- [Hepta e175](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/b18f33c543ab6511ab8921764ce558e4e630a546/research/cell_utility/circuit_transfer/JUST.md)保存了序列缓存 is_empty 的独立补丁和三库投影。报告为两台 Linux 端各两次 509 项，未修改产品源码。本机没有 Rust 工具链，未将这些运行记入本机复验。[同一分支的其他结果](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/b18f33c543ab6511ab8921764ce558e4e630a546/research/cell_utility/circuit_transfer/INDEX.md)包含四端试验、本地只读查询、条件图和隐藏层编辑，仍需独立受益证据。
- [Hepta e814](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/ff981fb6e67e6ce3a1f91f5535eddae17b902484/research/cell_utility/budget159/stopping/nonlinear/weighted/weighted.json)已记录归一化读出、撤回和恢复的候选摘要。对已有试验的拟合回放不构成新用户的外部评价。
- [Chain e175](https://github.com/TrillionniumFoundation/Trillionnium-Chain/blob/31b92f72e73cdffe0c56a73f07d9c2efb185b1e6/qualification/trajectory-useful-learning/circuit_transfer/README.md)在另一个四来源面板报告 4/24 的正平均贡献与负末次贡献，工具子集为 11/24。计价也暴露了与低查询成本规则并列的情况。这和本目录的三来源组合有不同分母。
- [Chain e814](https://github.com/TrillionniumFoundation/Trillionnium-Chain/blob/5887050e1158511e077e7ab46d2929d95e286a48/qualification/trajectory-useful-learning/public_fit_next.md)已把交叉检查扩展至 431 个分支头，51 个候选路径与对象组合仍最多覆盖 31/60 个位置，新增集合没有同时满足两项历史排除的材料。这个 431 属于该分支的后续清单，本目录初读为 429。把已公开过的回放复制到新分支无法补齐独立材料。

## 12:48–12:49 UTC 再查

[逐项记录](progress12.json)按同一口径保存。两条 main 均未变化，六项仍未合并。Hepta #8811、#8795 和 Chain #1107 的提交及失败数与上表相同。以下三项已换头。

| 候选 | 当前提交前缀 | 工作流 | 检查 |
|---|---|---|---|
| Hepta #8806 | cf0d2763 | 3 排队、1 取消 | 38 排队、2 跳过、1 成功 |
| Hepta #8809 | e3e6382c | 56 排队、8 等待 | 87 排队 |
| Chain #1118 | 800125f7 | 12 排队、19 等待、1 运行中 | 61 排队、5 成功、1 运行中、1 中立、1 跳过 |

另四项来自各自分支的源码或报告，未计作本目录的新实验。

- [Hepta e175 四端低秩合并](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/efdb28140c2c1cec27af125a1f0b8044e18222df/research/cell_utility/circuit_transfer/TRANSFER16.md)报告 16 组系数一致，16 维联合更新八轮均落后未压缩解。追加来源三升五降。共享表示下的低秩近似有可测损失。
- [Chain e175 接收方计时](https://github.com/TrillionniumFoundation/Trillionnium-Chain/blob/a213e3f9a52eadcb970b9b68b7422d3dd21b8d0e/qualification/trajectory-useful-learning/circuit_transfer/SELF_CHECK.md)指出接收方已持有统计和系数时可本地再生数值证据，比随包发送少 7,888 字节，耗时增加约 14–16 毫秒。没有测量实际端到端吞吐。
- [Hepta e814](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/3152a268abbc7085ed0605f519cc3ad4fca28daa/research/cell_utility/neuro_joint/student_teacher_continuation/verify.py)增加对吸收边界后继价值、预选上限与相邻值的复核。代码检查的是既定候选的预算边界。
- [Chain e814](https://github.com/TrillionniumFoundation/Trillionnium-Chain/blob/428c912e5ef95f53b3475158be56f861d7c8c4a1/qualification/trajectory-useful-learning/public_fit_next.md)将路径与对象联查扩展到 304,988 组，已分类组合没有变化。按乐观上界仍缺 29/60 个位置。

本目录的[独立账户约束复算](https://github.com/TrillionniumFoundation/Trillionnium-Chain/blob/6eca5e6d48dbd72bf3b44ea3f36c2c9ed3bdef2f/qualification/cell-routing-20261226/FRONTIER.md)表明即使给出任意共同混合概率，23 个既有策略在逐账户无退步约束下最多仍是文字规则的 203/284。下一步检验能否在决策前识别适用情形。

## 13:21 UTC 主线变动及本地复算

[Hepta 两笔追加](https://github.com/TrillionniumFoundation/hepta-private-ci/compare/da9e4800954dba524804a4e5ad93ca60c29af66e...f18f3635228b79e35f3406f5dd4fa98581dc9a39)共 42 个新增文件，没有改名、删除或覆盖旧文件。原清单 20,263 个文件据此增至 20,305。新增 12 个 Python 文件 2,157 行、三个 Markdown 文件 250 行，另含 24 份 JSON、两份许可证与一份补丁。每份文件均核对 Git 对象。[新增清单](main_delta_files.json) · [复算程序](main_delta.py) · [重跑记录](main_delta.json)。Chain 主线仍为 660e56dd。本研究分支的原始基线保留不动。

- [权重编辑的策略约束](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/d41e7663870ad0cdebbdacc98a1d11986b31911c/research/wsp_continuation_20261226_e044/root_theory/SAFE_ACTION_WEIGHT_EDITING.zh.md)固定基线在全局混合分布的风险阈值，再按候选实际到达的状态累加优势，给出原目标改进的充分条件。复跑两个小图的 81 和 64 对策略，满足给定条件的分别为 47 和 38 对，其中严格成立的分别为 26 和 18 对。只在旧策略访问过的状态约束更新可能漏掉新路线。
- [同一目标下的误差比较](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/f18f3635228b79e35f3406f5dd4fa98581dc9a39/research/wsp_continuation_20261226_e044/root_theory/HINGE_QP_DUAL.zh.md)对带半径限制的平方铰链目标给出可复核下界。3,328 对原始与对偶值以及三个紧界例子本机重算相符。有限惩罚下，训练目标的下界不保证所有实际动作满足约束。
- [LoopedWSP 预填充](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/f18f3635228b79e35f3406f5dd4fa98581dc9a39/research/wsp_continuation_20261226_e044/literature/looped_prefill/README.zh.md)从[固定官方版本](https://github.com/mbzuai-oryx/LoopedWSP/tree/8b97f86fd85db7d6cb9da4a80ef93d75098a9b17/weights/networks)另取 checker、hanoi、parity 三份权重，按协议摘要核对，未转发权重。重跑 11 项算子例子、6 项输入拒绝以及 8 个案例 40 次生成，生成标识一致，40 次对齐读出逐位相等。剔除运行环境和运行收据，其余结果与主线公开记录完全一致。计数仅限给定输入。训练、梯度、Actor 调用均为零。

复算使用 Linux、Python 3.12、NumPy，HEPTA_NEW 指向新提交的检出目录，NETWORKS 指向三份已核对的官方输入所在目录。下列命令在临时目录中执行固定的上游数值检查，保留其资源边界。

~~~sh
python3 -B main_delta.py "$HEPTA_NEW" "$NETWORKS" | cmp - main_delta.json
~~~

## 13:52–13:58 UTC 继续复查

[Hepta 三个新提交](https://github.com/TrillionniumFoundation/hepta-private-ci/compare/f18f3635228b79e35f3406f5dd4fa98581dc9a39...f36123c1ea558187fd893dab88b332d9dec0e718)增加 63 个文件共 417,948 字节，主线清单增到 20,368 个文件。没有改写或删除旧文件。Chain 主线仍为 660e56dd。[逐文件对象](main_files14.json) · [独立有理数计算](main14.py) · [两次复算相同的记录](main14_results.json)

- [递归编辑](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/f36123c1ea558187fd893dab88b332d9dec0e718/research/wsp_continuation_20261226_e044/root_theory/RECURSIVE_NDU_SAFE_EDITING.zh.md)的三张图各 64 对。约束全部状态时每图 27 对合格，其中 14 对起点严格改善。新增对照只约束旧策略会访问的状态，三图分别允许 41、39、41 对，其中 3、4、3 对起点退步。直接写入动作权重后，有必要重新检查新到达的后继。这里的策略枚举只是有限算子例子。
- Q32 六个折扣的 2,268 对乘法、6,804 对投影和九种双驱动的 729 个有序对均符合预期。格点上不扩大原距离不能推出距离按折扣同比缩小。折扣半数时，原值 1 和 3 取偶后相距 2。两个后继的非单调算子可把局部改善传成根部 −1/2，改短步长的给定例子为 +1/4。
- [v6 动作约束](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/f36123c1ea558187fd893dab88b332d9dec0e718/research/wsp_continuation_20261226_e044/safe_action_margin_v6/METHODOLOGY_AND_EXECUTION.zh.md)保护 4,177 个网络字，允许编辑 147 个字。本次核对 27 个科学源文件与协议，按七个小型平方铰链问题重新计算三种解的目标和对偶下界，用精确分数检验了全部 21 组证书。六项人工分布在两种精度下以所有损失断点求最小风险，48 项区间均包含点值。原 32 训练世界资格材料报告 8,969 个表示类，4,354 类含别名，1,327 类有其他安全动作，5,626 行约束。此处未重跑该 32 世界数据构建。预注册拟合和测试不能视为已完成，未见完整 1,024 世界新测试结论，未执行 Actor、变更授权或调用设备。

按提交检出完整文件后可运行下列命令。没有导入主线执行器。

~~~sh
python3 -B main14.py "$HEPTA_F36123C1" | cmp - main14_results.json
python3 -B -m unittest test_main14
~~~

[六个候选复查](status14.json)都仍开放。Hepta #8811 与 #8795 分别 5/47 和 4/47 项检查失败。#8806 有 9 项排队，#8809 两项成功、86 项排队。Chain #1107 有 8/20 次工作流失败、33/136 项检查失败。#1118 的 32 次工作流中仍有 31 次等待，87 项检查中一项 CodeQL 已失败。一次工作流的检查与整次运行可处在不同状态。

以下来自相邻四条研究分支的固定报告，本次未重跑其全部实验。

- [Hepta 同伴独立抽样](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/773ec8c2ca76ffe6ffc897bb4453954b905a3e24/research/cell_utility/neuro_joint/student_teacher_paired/README.md)覆盖 3,145,728 个配对窗口。两种同伴构成都有更多小幅获胜，均值却为 −0.000231409 和 −0.000466143。累计奖励不能只数获胜次数。
- [Hepta 按位原生推理](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/f6b4ed36b600005ab13833cd2e042295cd649cbd/research/cell_utility/circuit_transfer/PLANES.md)在 64 条满批报告相对宿主遍历快 2.17 至 2.33 倍。单条图访问与小域预展开另有优势。本文[重选](RESELECT_HIA.md)的对照是同算法 C++，比较对象和负载不同。
- [Chain 的 330 个混合界](https://github.com/TrillionniumFoundation/Trillionnium-Chain/blob/4fb37fd2d48fd0f74c88ba0509f91142e5f2a7b3/qualification/trajectory-useful-learning/circuit_transfer/RISK.md)显示相对全查在原构成获益约 0.146 的学生，在某种构成下可损失约 0.1807。
- [Chain 432 个分支头的后续清单](https://github.com/TrillionniumFoundation/Trillionnium-Chain/blob/545fcd8d03cd06427c07953c6264bea97d0ed084/qualification/trajectory-useful-learning/public_fit_next.md)涉及 305,100 个不同路径与对象组合，相关研究所需 60 个位置中独立容量乐观上限仍为 31。这个门槛属于该研究。

## 14:22 UTC 的主线与相邻研究分支

[三个新提交](https://github.com/TrillionniumFoundation/hepta-private-ci/compare/f36123c1ea558187fd893dab88b332d9dec0e718...9401953172233b11358783d826fc36e927664786)共增 34 个文件、193,976 字节，总数增至 20,402。无原文件覆盖或删除。Chain 主线仍为 660e56dd。[对象清单](main_files15.json) · [重跑与独立检查](main15.py) · [复算结果](main15_results.json)。主线还附带 threadpoolctl 依赖准备说明，不能用来证明训练已运行。

两次在临时目录从固定源码重跑以下两种人工检验，保留其资源上限。每次剔除处理器时间、经过时间、驻留内存后与上游结果逐项相等。未接触真实模型、候选选择或未来留出世界。

- [配对有限样本界](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/9401953172233b11358783d826fc36e927664786/research/wsp_continuation_20261226_e044/root_theory/PAIRED_NDU_FINITE_SAMPLE.zh.md)核对 151 个分布、729 项矩阵和 256 项方差例子。目标中有条件尾部风险时，离散网格的最大值仍有误差，例子中紧界为 19/80。需要固定完整条件分布和独立世界。不能直接套用到相关的示范位置。
- [自适应 eta 上界](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/9401953172233b11358783d826fc36e927664786/research/wsp_continuation_20261226_e044/root_theory/ADAPTIVE_ETA_GLOBAL_BOUND.zh.md)核对 70 种策略分布、192 组包络和 15,552 处不等式。策略之间取上确界后未必保持凹性。每个输入若只约束一项策略，不能推及整个模型族。

[固定表示的两根节点反例](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/9401953172233b11358783d826fc36e927664786/research/wsp_continuation_20261226_e044/literature/fixed_representation_bound/RESULT_REPORT.zh.md)另外逐项复算四组原始、对偶可行值。未读取原始 E6 权重。两等质量节点的最优动作相反。若必须共享一个动作，最优 J=49/100。能区别时为 31/25。把占用约束共同上界放宽为 M∈[1/2,1]，正确动作占用之和不大于 M(z₀+z₁)=M。取两动作比例均为 1/2，每个节点给正确动作 M/2、另一动作 (1−M)/2 达界。最大化完整损失支持的固定阈值函数得

    J_relax(M) = M − 1/100 + max(0,(20M−19)/4)

程序核对 51 个 M 值和每个 M 下 65 个阈值。这个上界针对人工例子，没有给 E6 的完整状态收益定值。由此可见，过松的占用上限会抹掉表示所致损失。在[对话调用时机](DIALOGUE.md)中直接按可见信息分组测算了另一类静态上界。

相邻研究分支还有三条与验收相关的更新，以下引用各自记录。Hepta 的[更正回放](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/896c120c574565879a51598fb962579d069fcf13/research/cell_utility/circuit_transfer/VERIFIED.md)排除三份相互冲突配置，两个迁入方向相对训练端最强对照改善 11 和 50 项。但一侧不及同入度随机重连，另一侧额外调用 4,180 次。Chain 的[增量计价](https://github.com/TrillionniumFoundation/Trillionnium-Chain/blob/ca2761b9216e7c6678a4ef3fa7bae55d817a05d4/qualification/trajectory-useful-learning/circuit_transfer/SUFFIX_PRICES.md)区分八个任务组的正确、改选与额外输出代价。[432 头复查](https://github.com/TrillionniumFoundation/Trillionnium-Chain/blob/0e23d9bb0046e3e12fc2da27100dc589154eee95/qualification/trajectory-useful-learning/public_fit_next.md)统计 305,144 个路径和对象组合，独立位置容量仍至多 31/60。

~~~sh
python3 -B main15.py "$HEPTA_94019531" | cmp - main15_results.json
~~~

## 14:44 UTC 复查与独立推导

[Hepta 新增的 17 个文件](https://github.com/TrillionniumFoundation/hepta-private-ci/compare/9401953172233b11358783d826fc36e927664786...3f5116a5208b63a2a667ed5c6d0dd9f3820d0ab7)共 52,381 字节，主线增至 20,419 个文件。[清单](main_files16.json)的每个 Git 对象都已核实。Chain 主线仍为 660e56dd。新材料涉及五类独立审查和 [Belief 保护条件](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/3f5116a5208b63a2a667ed5c6d0dd9f3820d0ab7/research/wsp_continuation_20261226_e044/root_theory/BELIEF_PROTECTED_REPRESENTATION.zh.md)。未重新执行其限定身份的资格协议。以下为[独立程序](main16.py)与[两次一致的结果](main16_results.json)，只从已发布的 E6 结构回执读出条件，未读取原权重或执行 Actor。

### 一条受保护的读出如何影响编辑

[Sussmann 1992](https://doi.org/10.1016/S0893-6080(05)80037-1)证明单输出不可约浅层 tanh 网络只存在排列和同时变号等对称。[Bioli 等 2026](https://arxiv.org/abs/2611.30553v1)研究固定宽度下的函数空间几何。若实数标量 logit 在非空开集完全一致，由实解析延拓和不可约性，同宽替代不会使全零输入列变成非零。E6 记录有 48 个非恒定隐藏单元、非零 Belief 读出，1,128 对仿射参数都不相等或相反，费用列全零。因此在这些前提下，4,324 个参数中仅剩 147 个其他线性头参数可自由连续编辑。增加一条单独读费用的通道并让它到 Belief 的权重严格为零，可在实数模型中保持原函数，同时让其他头利用费用。这样会增加宽度并使保护子网可约。共用预处理、浮点执行顺序和实际收益仍应分开验证。

有限输入即使是两列的笛卡尔积也不够。设 x,z 各取 ±1。旧输出为 tanh(x)+tanh(2x)。同宽新输出为 c[tanh(x+z)+tanh(x−z)]，c=(tanh(1)+tanh(2))/tanh(2)。两者都不可约。每个角点都有一项为零，另一项为 x tanh(2)，所以精确相同。新动作头 tanh(x+z)−tanh(x−z) 的符号却能区分 z，旧隐藏层无法区分。到 (1,0) 时，两个保护输出差约 1.000905。这是实数反例，无法据此判断真实可达域上的编辑是否可行。

### 同时写隐藏层与读出时的更紧界

对每项令 h=tanh(a)，t=|δa|，D=2 tanh(t/2)。tanh 的导数偶对称且在正半轴递减，因此长度 t 的区间上最大增量来自以零为中心的区间，故 |δh|≤D≤t。由二阶导数上界 4/(3√3) 及三角不等式，单元的一阶余项同时受两式约束，合计取

    B = Σ |v| min(2t²/(3√3), D+t(1−h²)) + Σ |δv|D
    |Δlogit| ≤ min( |L|+B, |δd| + Σ (|v|D+|δv|) )

L 为完整一阶项，δd 为偏置变化。此式不大于原 2/5 系数加交叉项的界。每个随机点使用单独的偏置抵消一阶项，五档各 4,096 例，全部满足数值检查。扰动尺度 0.1 时仍有 3,463 例真实变化超过 0.01。尺度 1 和 10 时新旧上界比值的中位数分别为 0.907 和 0.110。每点独立抵消只用来检查局部余项，未构造同时保护 20,480 点的一组共享参数。实数不等式来自推导，浮点测试没有区间证书。

相邻研究分支的[十端缩到两端](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/bb0c512f232e2588189e631230b5ff77fda28e92/research/cell_utility/circuit_transfer/HUB.md)报告最低保留约 98.15% 的净分，但十种状态均少救回任务。Chain [枚举转交](https://github.com/TrillionniumFoundation/Trillionnium-Chain/blob/0118e55f182ad7567ded92bb84aca1230e156144/qualification/trajectory-useful-learning/circuit_transfer/HANDOFF.md)报告另有 22、42 种重连同时多救回并少调用。另外两头为 [Hepta 学生回放](https://github.com/TrillionniumFoundation/hepta-private-ci/commit/39525389c26d448ad47199522947914fd4d7b05e)和 [Chain 分段成本](https://github.com/TrillionniumFoundation/Trillionnium-Chain/commit/69a5064c65929b458dafb470cc51ed63012e75ec)的程序或产物。相邻分支数值保留原作者证据级别。

~~~sh
python3 -B main16.py "$HEPTA_3f5116a5" "$HEPTA_94019531" | cmp - main16_results.json
~~~

## 14:59 UTC 复查，E6 真实运行与选择失败

[主线三个提交](https://github.com/TrillionniumFoundation/hepta-private-ci/compare/3f5116a5208b63a2a667ed5c6d0dd9f3820d0ab7...8d24b8251f8479faa90508191fabe05ff6869b4f)增 75 个文件、1,203,177 字节，合计 20,494 个。已核对全部新增 Git 对象，[索引](main_files17.json)仅存路径摘要与对象 ID。Chain 主线仍为 660e56dd。主线中标记为私用的运行配置不在本分支复制。原报告的设备运行与本分支的回执复算是两件事。

[原 v6 结果](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/8d24b8251f8479faa90508191fabe05ff6869b4f/research/wsp_continuation_20261226_e044/safe_action_margin_v6/execution_result/V6_RESULTS.zh.md)报告真实 ROG 主机、32 个训练世界、16 个选择世界。固定 147 个可写词，另 4,177 个受保护。五组方法各四种锚点，Head-Adam 和 APG 也只改同一组词。另有 FWSP 的受保护投影实现和旧编码器审查，准备文件本身不能说明新方法通过实验。

[本分支复算程序](main17.py)两次读取同一组 27 份科学记录，得到[相同结果](main17_results.json)。逐一核对 20 份拟合记录和训练、选择、物化、退出所引用的摘要。使用有理数复算候选与对照的 J、差值、约束球和原始值减下界。三个 Direct 的间隙和独立回执一致，最大约 2.25×10⁻²⁴。没有原始矩阵、实际权重或完整世界概率分布，不能据此验证执行本身或推导新的最优性证书。27 个阶段的子进程 CPU 合计 58.976854 秒。与本分支的二次网络速度没有可比性。

| 检查 | 公开回执复算 |
|---|---:|
| 保留原始候选 | 20 |
| 同一代理目标严格降低 | 15 |
| 训练域全状态安全且 J 严格提高 | 7 |
| 以上七个再过选择域全状态安全 | 0 |
| 选择域 J 胜 / 平 / 负 | 0 / 15 / 5 |
| 最终别名与原 E6 摘要相同 | 5 / 5 |
| 新测试世界 | 0 |

### 给候选随机分流能否修复这轮失败

若每个独立世界开始前按同一分布随机选一个候选、整段只运行它，且选择与世界独立，则终局损失分布为各候选损失分布的混合。CVaR 是关于阈值 η 的表达式 η+20 E[(L−η)₊] 的下确界。固定 η 时它对分布仿射，因此混合分布的 CVaR 大于等于各自 CVaR 的加权平均。对均值减非负倍风险再减调用成本，有

    J(Σ πᵢPᵢ) ≤ Σ πᵢJ(Pᵢ) ≤ maxᵢ J(Pᵢ)

原计价下全部 20 个选择集收益都不高于 E6，所以任何此类独立整段抽签都不能带来严格改进。若另收分派成本只会更差。条件选路、逐步联合动作、重新训练与新世界都不受这一结论直接约束。风险若按各候选单独算再平均，可能高估了有用性。

五个终止候选中，Adam、APG 和只看旧占用三者相对原模型同时降均值、增风险和增调用。另一个去掉安全项的候选在这三个指标上严格优于主 Direct 的终止候选，却有 27 个不安全状态，其中 1 个可达。对照原来的 0.01 调用单价，固定风险系数 1/4 得到它对 E6 的盈亏平衡单价约 0.070504。价格提高无法让它通过独立安全条件。这个比较用于解释差异，不能作为在见到结果后更改验收规则的理由。

相邻分支的[限额分派实验](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/f93c61d48264819fd676e2299f3ab6cd3bc932aa/research/cell_utility/circuit_transfer/CAPACITY.md)和 [Chain 上界检查](https://github.com/TrillionniumFoundation/Trillionnium-Chain/blob/191501cbd8f881558efdbe78d19c19ee57428e3b/qualification/trajectory-useful-learning/circuit_transfer/QUOTA.md)也保留了未胜过仅两端分派的结果。[另一项准入研究](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/17dc77c4c61e5a223844e3aee2c61778a8c89298/research/cell_utility/neuro_joint/student_teacher_overlap/README.md)将其特定二分布下的必要期数提高到 944，整个混合族尚有差距。[Chain 分段复查](https://github.com/TrillionniumFoundation/Trillionnium-Chain/commit/ef0c8d478e6586cf6db5737383d6d42e4462d3a4)为公开分段程序与记录。这些相邻结果均未作为新的独立复现实验。

~~~sh
python3 -B main17.py "$HEPTA_8d24b825" | cmp - main17_results.json
~~~

## 15:20 UTC 主线、动作许可与停止阈值

[新增 16 个文件](https://github.com/TrillionniumFoundation/hepta-private-ci/compare/8d24b8251f8479faa90508191fabe05ff6869b4f...d4f3532506da2951b5b8f04645e04063eaf97b05)共 54,598 字节，合计 20,510 个文件。Chain 主线仍为 660e56dd。[清单](main_files18.json) · [回执核对](main18.py) · [独立公式](terminal_box.py) · [两次一致的记录](main18_results.json)。

- 受保护 Fisher 方向的首轮固定资格完成 14 项。核对三次小矩阵误差、三次放弃编辑、五次输入拒绝和三次请求半径。实际保存参数、新世界、模型与原生调用均不在本次结果范围内。
- 新版 E6 注册按容器版本区分两种相同布局，固定了 32 项资格条件。本次固定头中可见设计、静审和协议，未把协议计划计成已通过。
- [终端效用推导](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/d4f3532506da2951b5b8f04645e04063eaf97b05/research/wsp_continuation_20261226_e044/root_theory/terminal_decoder_ndu_scope/TERMINAL_DECODER_NDU_SCOPE.zh.md)指出原来两项提交分数互为相反数。两项都合法时，只要 p≠1/2，零分停止动作就无法胜出。修改三个继续头无法解除这一约束。

### 独立推导，费用项可收紧到 5

仅考虑 STOP 与至多两个提交动作，STOP 总可用且在平局时优先。令 x=C−η，成功概率 t。对第一个提交 t=1−p，另一个 t=p。原文的阈值效用减去 STOP 的阈值效用可写成

    x≤−1           q = 2t−1
    −1≤x≤0         q = 2t−1−5(1−t)(x+1)
    0≤x≤1          q = t(7+5x)−6
    x≥1            q = 6(2t−1)

连续分段斜率分别为 0、−5(1−t)、5t、0。对 x 的全域 Lipschitz 常数是 5，对 t 是 12。前者在 t=0、−1<x<0 取等，后者在 x>1 取等。联合误差至多 12|δp|+5|δC−δη|。这里利用相对 STOP 的共同项抵消，优于对两个原始效用分别计入误差。浮点实现还须计入舍入误差。

若 p 和 x 的可能域为闭矩形，q 随 t 严格递增。最小值在最小 t 以及离零最近的 x，最大值在最大 t 和两个 x 端点之一。两个提交不可能同时严格为正，所以某个合法提交下界严格为正便确定提交。若所有合法提交上界均不为正便确定 STOP。其他情形保留不确定。对于有相关约束的非矩形可达域，外包矩形可能更保守。

对分母 8 的概率和费用偏移网格，从原效用有理数逐点评价 441 个点，以二维累计表单独检查每种许可下全部矩形，共 220,500 项。下表每格为能确定唯一固定动作的矩形数，不能解释为用户决策准确率。验证使用完整许可组合，未运行 E6 或对其增益作推断。

| 允许提交 | 矩形数 | 两项常数均取 12 | 改成 12 和 5 | 直接求极值 |
|---|---:|---:|---:|---:|
| 无 | 55,125 | 55,125 | 55,125 | 55,125 |
| 仅第一项 | 55,125 | 2,728 | 5,385 | 25,575 |
| 仅第二项 | 55,125 | 2,728 | 5,385 | 25,575 |
| 两项 | 55,125 | 1,981 | 4,157 | 15,058 |

相邻分支包括[32 次限额 HIA 方案](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/1c0b1dbd3c33f240891d1bba2234cbbff2e09139/research/cell_utility/circuit_transfer/LIMIT_HIA_PLAN.md)、[批量顺序上下界](https://github.com/TrillionniumFoundation/Trillionnium-Chain/blob/bbada8de1d1c3df656d134094933691908bd10cb/qualification/trajectory-useful-learning/circuit_transfer/BATCH.md)、[重启后的实际消费](https://github.com/TrillionniumFoundation/hepta-private-ci/commit/47801e5b52c8c551bc7f74e60e3b27bcf97717bb)与[保留前缀的回放](https://github.com/TrillionniumFoundation/Trillionnium-Chain/commit/bdcbea8da68410702cce159bdd1272b06c91a16c)。其中 54 次人工调用恢复后多拿到答复，却没有更多实际消费，不应按恢复次数结算。

### 15:05 UTC 六个关联 PR

检查按查询时的源头提交统计，包含取消、跳过和排队。工作流是另一层汇总，不能加到检查总数。全部仍未合并。

| 仓库与 PR | 源头 | 检查总数 | 失败 | 排队 | 工作流失败 |
|---|---|---:|---:|---:|---:|
| Hepta #8811 | 3706286e | 47 | 5 | 0 | 1 |
| Hepta #8795 | 77db76ad | 47 | 4 | 0 | 1 |
| Hepta #8806 | 28fe7090 | 9 | 0 | 9 | 0 |
| Hepta #8809 | 191525da | 88 | 0 | 88 | 0 |
| Chain #1107 | f1c354e8 | 136 | 33 | 0 | 8 |
| Chain #1118 | 800125f7 | 147 | 1 | 135 | 0 |

#1118 的检查失败项标记为 CodeQL。检查和工作流未显示相同失败数，不能据此认定它已修复。#8811 与 #8795 目标为另外的研究或修复分支。这些状态没有作为本分支的测试结果计数。

~~~sh
python3 -B main18.py "$HEPTA_d4f35325" | cmp - main18_results.json
~~~

## 15:40 UTC 注册容器与旧世界诊断

[三个新提交](https://github.com/TrillionniumFoundation/hepta-private-ci/compare/d4f3532506da2951b5b8f04645e04063eaf97b05...01bc80c8ef7d4fb28a38fddcfe5f33ec4b907d6e)增加 30 个文件、191,490 字节，累计 20,540 个文件。Chain 主线仍为 660e56dd。逐个核对[Git 对象](main_files19.json)和七个本次可见的执行源文件。另十项继承源只比较两个版本的绑定。[独立程序](main19.mjs)与[核对结果](main19_results.json)针对公开回执，无新模型运行。实验工作盘离线后在 JavaScript 中完成计算，复算入口使用 Node 内置模块。

1. [新版 E6 容器资格](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/01bc80c8ef7d4fb28a38fddcfe5f33ec4b907d6e/research/wsp_continuation_20261226_e044/registered_e6_profile_v1/RESULTS.zh.md)的 32 项全部记录为通过，含 27 项预期拒绝。两个方向各改变 147 个词、保护 4,177 个。原始和返回网络的摘要交叉相等，精确位移相同且在登记半径内。两个方向的返回容器均与对方完整基底文件不同，网络与容器有不同的版本边界。没有证明运行时授权、模型质量或实际采用。
2. [48 个旧世界诊断](https://github.com/TrillionniumFoundation/hepta-private-ci/tree/01bc80c8ef7d4fb28a38fddcfe5f33ec4b907d6e/research/wsp_continuation_20261226_e044/terminal_offset_development_v7)的首个请求在创建运行目录前因磁盘余量不足退出，科学子进程、Actor 和拟合都为零。第二份存储附录的协议只改执行身份和存储附录两个顶层字段。17 个源绑定、三种阈值和 48 个记录仍相同，六个分块恰好覆盖全部索引。不能把旧世界诊断当作独立测试。
3. 相邻分支分别新增 [HIA 浮点验证计划](https://github.com/TrillionniumFoundation/hepta-private-ci/commit/d90634d91cdd947a1ee59b6ee760e1d84c6225a4)、[流式接收程序](https://github.com/TrillionniumFoundation/hepta-private-ci/commit/990c9cc843dc5f467bb3d489bb6e30cc77f1b88d)和 [Chain 路径更新](https://github.com/TrillionniumFoundation/Trillionnium-Chain/commit/805eeec6ba2901d4440ae139eb96337c5fc721a8)。未将准备材料算作新运行。

~~~sh
node main19.mjs "$HEPTA_01bc80c8" | cmp - main19_results.json
~~~

## 16:22 UTC 旧 48 个环境的目标复算

[Hepta 主线](https://github.com/TrillionniumFoundation/hepta-private-ci/compare/01bc80c8ef7d4fb28a38fddcfe5f33ec4b907d6e...26eb2d635916be55600fdd1c47cc4d07d24e2805)新增两次提交、46 个文件、463,744 字节，累计 20,586 个文件。Chain 主线仍为 660e56dd。逐项核对 [Git 对象](main_files20.json)。[程序](main20.py)比对物理状态审计、执行回执与独立概率分布审计，复算 8 组目标值与价格条件。[精确分数](main20_results.json)保留原始精度。没有重新运行原 Actor、私有模型或生成新世界。

- P641 注册事务准备版本包含 13 个源绑定和一个 HIA 内核，全部相符。其来源清单登记零次资格执行。[另一研究分支](https://github.com/TrillionniumFoundation/hepta-private-ci/commit/10bfbef986e16d227553178469e5506ec6406fa7)报告两份真实登记 E6 的原生正逆补丁与回滚。两组证据的范围有别，不能推导出生产权限和质量改善。
- 旧 32 个训练与 16 个选型世界共 24,760 个物理状态和 74,280 项偏移比较。沿用原训练阈值的偏移程序改变了训练域 2,434 项物理决定，原策略正访问量上有 19 项变化。选型域改变 1,524 项物理决定，但两策略正访问量上的变化均为零。按原目标，训练 J 增加约 0.00375968，选型恰好不变。没有新增拟合和权重修改。
- 设收益为均值减 λ 倍损失 CVaR 再减 c 倍调用次数。固定 λ=1/4，原训练阈值程序在训练域的调用费盈亏点约 0.1163522，η=1 约 0.0029757，η=0 即使免费也低于原模型。选型域 η=0 即使免费仍低 0.0861283，另两项与原模型持平。三项调用数都不低于原值。因此固定 λ=1/4 后，对每个 c≥0，这三种指定程序都不能严格改善选型目标。若另改风险偏好，固定 c=1/100，选型域 η=0 须 λ 大于约 0.4429156 才能严格改善。调整目标不算在原指标上成功。
- 对事前固定、与世界无关的抽签组合，上述不可严格改善结论仍成立。损失 CVaR 是一族关于分布的仿射函数的逐点下确界，因而对分布凹。混合策略的 J 不超过成员 J 的加权平均。观察任务后再选不同政策不在这个论证内。
- [相邻 HIA 工作](https://github.com/TrillionniumFoundation/hepta-private-ci/commit/66032b1404f720fb0d959890394ae2cf75b68a3f)报告两机 39,095 次精确终端比较，批处理仍慢于主机整数参考。[机票协作](https://github.com/TrillionniumFoundation/hepta-private-ci/commit/d697289a67558a90196fe3e6064bbe2715251b1e)在交换角色后收益转负。[Chain 相邻复查](https://github.com/TrillionniumFoundation/Trillionnium-Chain/commit/cec8bd5db5d8138f245823c134f3b298605e62a2)覆盖 434 个头，扣除旧来源后可匹配证据仍为 31/60，未获得新增信用。以上为分支报告，不计为本项的独立重复。

[16:04 UTC 六条 PR 的提交与检查](checks20.json)按检查和工作流分开。Hepta #8811、#8795 分别有 5、4 项失败，#8806、#8809 分别 9、87 项排队。Chain #1107 有 33 项失败，#1118 有一项 CodeQL 失败、150 项排队。待执行、取消、跳过、不同基线均不能计作通过。没有改动这些 PR 的来源分支。

~~~sh
python3 -B main20.py "$HEPTA_26eb2d63" | cmp - main20_results.json
~~~

## 17:09 UTC 六条 PR 和并行验证

两条主线仍为 Hepta 26eb2d63 与 Chain 660e56dd。[检查快照](checks24.json)分别记录检查项与工作流状态。六条仍开放，均未合并。Hepta #8811、#8795 分别有 5 和 4 项失败，两者的基线均非 main。#8806 和 #8809 分别有 11、87 项检查排队。Chain #1107 有 33 项失败，#1118 有 7 项失败、102 项排队和 26 项执行中。工作流尚未结束时已有子检查失败，不能仅凭工作流状态判断。

[相邻 Chain 的 2,401 张图](https://github.com/TrillionniumFoundation/Trillionnium-Chain/blob/e8cb6b5c8bbf857a66ae4a62854c2afe8c9021d2/qualification/trajectory-useful-learning/circuit_failover.md)考虑一个提供者无法对外服务而仍能本地推理的情况。随机选边的保证要求故障先于抽签固定，并且旧的备选头可合法继续使用。这不覆盖训练许可撤回或整机下线。[另一组公开轨迹复算](https://github.com/TrillionniumFoundation/Trillionnium-Chain/blob/bb65f749593bf68a920cacefb374c98d14d05865/qualification/trajectory-useful-learning/circuit_transfer/README.md)中，40 组等权相对 BP 的平均差为 −81/800，相对单头为 −1/480，而按 142 个位置合计比单头多对 1 个。两项均为邻近工作，不能视为本研究的独立用户增益。

## 17:46 UTC 两条主线未变

Hepta 仍为 26eb2d63，Chain 仍为 660e56dd。相邻研究分支的[八方 Shapley 合并](https://github.com/TrillionniumFoundation/hepta-private-ci/commit/9f585551bfe8600cda22ee124e0919d1cbc2ee4b)报告 272 张效用表的四个实现一致，HIA 仍慢于 C，计算出边际并未省去产生 256 个子集得分的成本。[另一项](https://github.com/TrillionniumFoundation/hepta-private-ci/commit/98c18877093299bf624371e20e10c94f18c4485d)预先规定标识符交换、全词表和旧文保护的测试。尚未作为增益证据。Chain [17:39 UTC 复查](https://github.com/TrillionniumFoundation/Trillionnium-Chain/commit/141864f6b7589f831065eae0c15e0eab00c7edd6)对 434 个头增加 206 对路径与对象，按去重规则仍只能提供 31/60，新增信用为零。这些均为其他分支报告。

## 18:03 UTC 六条 PR 与相关分支

两条主线仍为 26eb2d63 和 660e56dd。[六条 PR](checks27.json)全部开放，未合并。Hepta #8811 与 #8795 各有 5、4 项失败，#8806 的 11 项全部排队，#8809 有 94 项排队、1 项通过。Chain #1107 有 33 项失败，#1118 当前头 7f00287d 的 166 项中有 159 项排队，3 项跳过，1 项中性，3 项通过。先前检查和当前检查属于不同快照，排队不代表原失败已解决。

[相邻 Chain 研究](https://github.com/TrillionniumFoundation/Trillionnium-Chain/blob/af35758df424ffce71df4c4d93a44e95117c3269/qualification/trajectory-useful-learning/common_omission.md)对本分支硬编辑的遗漏分析提出了新问题。若先固定同一批被删的试次，之后才选择价格，可用行列式极化给出排除证书。此处仅记录方法，不能与事前固定混合策略的保证互换。[相邻 Hepta 计时预案](https://github.com/TrillionniumFoundation/hepta-private-ci/commit/566d4d030bb64bcf82e76e5fed3790ef81a13d0c)固定原有选型并平衡测量次序。尚未把新计时当成独立质量证据。

## 18:27 UTC 中途检查

主线仍是 Hepta 26eb2d63、Chain 660e56dd。[相邻分支新快照](https://github.com/TrillionniumFoundation/Trillionnium-Chain/commit/8575e96cbc500ed6062a01fdc7ab1668f8b8327e)报告 434 个头中有 5 个变化，增加 193 对路径与对象后，仍只能匹配 31/60 个独立项，扣除旧快照后新增为零。[另一组预先规则](https://github.com/TrillionniumFoundation/hepta-private-ci/commit/0cbb449cdc07f6573c1d0782a91a8390f027fc43)把 15 个来源的两阶段读数和去一端结果交给 HIA。[相邻原生管道](https://github.com/TrillionniumFoundation/hepta-private-ci/commit/ab294fdea0d615a59b5c46d9d610260c4ef45ac9)报告两轮各 576 对中 HIA 各有 382 对快于 Python，配对中位数仍慢于 C。面向预先填满的管道，未计等待生产、完整训练和真实宿主授权。上述为相邻分支的报告。

## 18:45 UTC 六个候选仍未合并

两条主线未变。[最新六个检查快照](checks29.json)中，Hepta #8811 与 #8795 仍有 5 与 4 项失败。#8806 和 #8809 有新头，分别有 9 和 87 项排队。Chain #1107 仍有 33 项失败，#1118 与上次同一提交，当前有 6 项失败、109 项排队、26 项执行中。相邻研究对[19 个策略的历史信号](https://github.com/TrillionniumFoundation/Trillionnium-Chain/blob/a0d93b3aa610567c255824cb89293afb5268b958/qualification/trajectory-useful-learning/history_signal.md)指出，若不知道批次评价使用哪种历史，随机选择可降低最坏期望损失。在单位误调、漏调、整段失败价格且错目标计两份时，两种历史下的机会损失为 352 与 360。该计算使用已有汇总，信号可靠度为假设，不能声称能在运行前识别未来评价方式。

## 19:46 UTC 六项检查与学习证据的变化

[检查结果](checks32.json)仍为六个待合并 PR。Hepta 主线 26eb2d63，#8811、#8795 仍有 5、4 项失败，#8806 与 #8809 当前分别有 9、88 项排队。Chain 主线 660e56dd，#1107 仍有 33 项失败，#1118 已有 9 项失败、106 项排队、45 项通过，其余为跳过或取消。检查按 head SHA 读取，各分支查询时间略有差异。

以下为相邻分支自报的实验或方案，与本目录独立复算分列。

- [Hepta 计数直方图](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/016a3c764684c7f1d5492c46503136f8c1f4f953/research/cell_utility/circuit_transfer/HISTOGRAM.md)用 246 字节工作区在 HIA 内求秩。两台机器各核对 12,491 帧，第一台的中位耗时领先两种 NumPy 实现，第二台落后。[后续撤回计划](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/d4f93fcfd72d1655e60d4b91fe80c11a484ae784/research/cell_utility/circuit_transfer/CREDIT_PLAN.md)提出保留每回合的相对计数，尚需测量由此反推标签的风险。
- [Hepta 配对判定](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/05ce0e58b374b3d0d07677ded96da8b52d30a478/research/cell_utility/budget159/service/collect/paired/README.md)的 144,576 次转移中 HIA、C 与 Python 一致，HIA 未胜过 C。[Chain 记录](https://github.com/TrillionniumFoundation/Trillionnium-Chain/blob/5b3541100e470c77201c4cfa8cb4db3eed30ebc8/qualification/trajectory-useful-learning/paired_replay.md)中，对照没有跟随任务共同变化时，1,024 次无效样本试验全部一致启用正向。实现一致无法代替对照适用性。
- [Chain 434 个分支头](https://github.com/TrillionniumFoundation/Trillionnium-Chain/blob/5cf3eeb8d6b7417e10165db93fe7f84b2a994a87/qualification/trajectory-useful-learning/public_fit_next.md)新增 158 对路径和对象，仍最多覆盖 31/60 个独立项，排除上一快照后新增零。[另一组账目复核](https://github.com/TrillionniumFoundation/Trillionnium-Chain/blob/88e3af9c4ac2f2ecd80997c2304b5972e9a71735/qualification/trajectory-useful-learning/circuit_transfer/BAND_RECHECK.md)中，两个强信号组单任务平均分提升，三个环境总分下降，目标分母会改变参与判断。

## 20:32、20:56 与 21:19 UTC 复查

[20:32](checks34.json)、[20:56](checks35.json)和[21:19](checks36.json)的六个候选均未合并。主线保持 Hepta 26eb2d63 和 Chain 660e56dd。最后一次 Hepta #8811 与 #8795 仍分别有 5 和 4 项失败，#8806 新头的 9 项检查排队，#8809 有 89 项排队、3 项成功、1 项跳过和 1 项失败。Chain #1107 有 33 项失败，#1118 有 9 项失败、106 项排队。这里按检查项计数，另列工作流状态。时间取近似查询时刻。

以下是相邻分支的报告，仅作证据对照。

- [扩大名称表](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/2867645371c437793890725e39ef6137c749c5f4/research/cell_utility/circuit_transfer/EXPAND.md)在 32 个回合混合后，新模式平衡命中从 17.395% 到 22.077%，强制替换令旧模式从 60.740% 降至 12.366%。[768 次连续更新](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/c8ade329e7a127dc47f0c3293ec7cfec2494e0f8/research/cell_utility/circuit_transfer/ROLLING.md)四种解法均命中 6,606 / 11,352 个位置，活跃子系统直接重算中位 563.90 毫秒，完整逆矩阵递推 700.50 毫秒。活跃维度至多 127，全系统 257，不能直接解释为算法的普遍速度排序。
- [错误改派的价格](https://github.com/TrillionniumFoundation/Trillionnium-Chain/blob/f1f7e447cfb8526caf64dbb36d2ea5b47a6eb7f2/qualification/trajectory-useful-learning/circuit_transfer/TOOL_VALUE.md)估算新模式仅占 1%、零额外价格时，旧模式随机错误改派率约 0.130% 就可能抵消收益。任意混合下更低。该比例依赖指定模型和场景。
- [付费历史的规则](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/bd01950f370f761b9f15bc84051906d2c07fe77d/research/cell_utility/neuro_joint/relay/direct_flight_obscured/README.md)原序列最坏遗憾 4.836944，逆序为 6.898107，高于逆序的最佳固定值 6.697266。[434 个分支头的第 j 次核对](https://github.com/TrillionniumFoundation/Trillionnium-Chain/blob/c526a87a2d1094eb2f1f6fec0da14f41fc482833/qualification/trajectory-useful-learning/public_fit_434j.json)现有 327,282 个路径与对象对，4 个分支变化，仍只匹配 31/60，扣掉先前快照后新增 0，独立验证文件为 0。该项不等同于实际收款资格。

### 21:31 UTC 定位 #8809 的 CI 失败

[Windows 工作流](https://github.com/TrillionniumFoundation/hepta-private-ci/actions/runs/51996529604/job/160766566355)在合并预览 7bda5ca5 上以 Rust 1.96.0 检查三个包的格式。日志给出 6 个 codex-core 文件的 14 个位置。目标文件在 #8809 的 f83159b4 和合并预览上完全相同。主线只有其中 3 个，内容均不同。

[独立格式提交](https://github.com/TrillionniumFoundation/hepta-private-ci/commit/adddd1837046d8fb8b6f5d3f11f88b6e02ac4e1b)只有这 6 个文件，以 f83159b4 为父提交。两台设备使用同一版 rustfmt 和原始 justfile。稀疏副本第一次运行缺冻结清单。取回按清单及脚本绑定的 60 份原始文件，核对零长度夹具和登记的归档源码后，两台均先复现格式检查失败，再用 just fmt 生成相同差异、通过 just fmt --check。第三处重新应用差异核对 6 个输出文件、父提交及树。只验证所列文件。just test -p codex-core 在读取工作区成员 utils/yaml 时停止，未编译功能测试。独立分支当时没有远端自动检查，原 PR 和主线均未更新。

### 本研究分支的测量边界

[原生持久化](NATIVE_DISK.md)在第一台设备的 ext4 上两次完整核对成功。第二台早先一次超过时间上限，延长后再次运行的最后可见消息是第 9 个窗口。随后监督进程消失，未确认最终状态，重连时工作目录已不存在。两次均不计为完成，不据此判定数据是否损坏。另一个临时工作区失联后，直接按固定提交和树对象重建本研究目录，在替代环境复现[记忆试验](MEMORY.md)四份结果及单测。没有据此宣称完整工作区的全仓测试通过。

### 21:48–22:29 UTC 识别在线反馈缺口

[22 个候选的补查与 #8809 的复核](CANDIDATES.md)保留定版快照。两仓主线未变。#8809 另开修复分支完成三组格式调整，未干预原 PR。容量、依赖、冻结输入与工作区验证分别记录。

[模拟环境](TICKET.md)里，逐步模仿较高仍可能整题失败。[因果干预](TICKET_MATCH.md)在保持原 14,385 行分数不变的情况下双向反转长任务结果。[按需询问](TICKET_ONLINE.md)实测从学生实际走到的视图纠正问题，原始权重增量并发求和则会出现错误写入。[HIA 合并选择](HIA_INTERVAL.md)已逐步接入，两机完成同表重放。另一数值环境的独立训练仍有 12 个浮点数组不同。

### 22:32–23:17 UTC 复查与交叉验收

[六个集成候选](checks41.json)逐提交复查，两仓主线分别仍是 26eb2d63 和 660e56dd。Hepta #8811、#8795、#8809 的失败检查数为 5、4、9，#8806 已移动到 0ce0523d，9 项排队。Chain #1107 和 #1118 分别有 33、9 项失败。工作流数量不能与检查数相加。没有改变合并目标。

[相邻分支的 SDK 适配器](https://github.com/TrillionniumFoundation/hepta-private-ci/tree/7b1a0edd8f6e51e4d23aa25aa20d2d8af64a16f7/research/cell_utility/circuit_transfer)引入真实 Runner 与人工脚本。我们固定 15 个文件，在同一校验器上[独立复现并改用学生自己的历史](SDK_STUDENT.md)。相邻 Chain [另一份 SDK 计价](https://github.com/TrillionniumFoundation/Trillionnium-Chain/blob/2d2f8c2f765df2f8be830514fe0566a336fe9bda/qualification/trajectory-useful-learning/circuit_transfer/SDK_VALUE.md)区分接收方已经具备的示范及新增示范。其数据与我们的[四机端侧对照](PEER_TEACHING.md)和[转发价值](https://github.com/TrillionniumFoundation/Trillionnium-Chain/blob/c17c178d25b1685382642c0a6ba0bb3148758f7c/qualification/cell-routing-20261226/RELAY_VALUE.md)不能合并统计。

另一条研究分支的[五次派发反例](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/6ddc909bd1e0d4c64b90f6e728fc1064572f4821/research/cell_utility/neuro_joint/relay/direct_poll_gap/README.md)限定了按需询问的事后最优性。我们在[不同任务样本](PULL.md)核对了单轮配对最优和完成任务最优之间的差别。均未发现对任意需求都占优的静态拓扑。

### 2026-12-26 23:18 至 2026-12-27 00:48 UTC

[00:47 UTC 的跟踪组](checks45.json)仍是同两条主线。Hepta #8811、#8795 分别 5、4 个失败检查，#8806 已移至 b8758836、9 项排队，#8809 移至 83679ad7、1 项成功和 90 项排队。Chain #1107 有 33 项失败，#1118 有 9 项失败、106 项排队。原定四条研究分支和六个候选持续抽查，没有将重跑或不同提交的状态合并。

[Hepta #8809 新头](https://github.com/TrillionniumFoundation/hepta-private-ci/compare/f83159b4eebcf5ecf23a969fc4481e7ae3976226...83679ad7ca3ecd20d599a3c07d9c3b135bd67fd0)相对[旧补丁](CANDIDATES.md)起点有 4 个提交、184 个文件变化。原 43 个格式文件中 42 个路径未变，另一个 hepta-agentd/src/state.rs 的前两处格式差异已包含在新头，随后还有其他代码变化。不能把旧分支整批覆盖到新头。容量和来源依赖的七个相关文件没有变化，包括 ordinary_liability.rs、durable_control.rs 和 Cargo.lock。旧头的失败数字不移用到新头。

- 相邻 [Hepta 顺序实验](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/cb3a0a0f8862bff455a59accf898445580933d0c/research/cell_utility/circuit_transfer/ORDER_REPEAT.md)在已知所需函数及次数的 171 个案例中，上一步转移计数复现 113 个序列，32 遍 BP 三种子均值 113.67。该实验不负责推断要调用哪几个工具。[Chain 偏序定价](https://github.com/TrillionniumFoundation/Trillionnium-Chain/blob/f008314ab5511b2a3538014df3917f98f4899f84/qualification/trajectory-useful-learning/circuit_transfer/ORDER_VALUE.md)比较何时值得询问第二位示范者。
- [另一份 Hepta 计划](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/1bd9d281a58f63d292d2f8ace0e16336d52a3fc2/research/cell_utility/neuro_joint/relay/direct_poll_sequence/PLAN.md)研究多轮运行的取证价格。它没有在这次观察中带来生产验收。[Chain 的 434 个分支头](https://github.com/TrillionniumFoundation/Trillionnium-Chain/blob/819c8d3e4cb8850936d25b21436a94df89492656/qualification/trajectory-useful-learning/public_fit_heads_434o.json)包含 432 个不同提交及 430 棵树，按不同路径与未见对象去重后候选上限仍为 32。该次元数据盘点没有核实独立文件。三个官方证据入口在全部分支上各自只有一个版本。

本分支的[学到的方向](LEARNED_LINK.md)交由 Chain 做[最坏情景上界](https://github.com/TrillionniumFoundation/Trillionnium-Chain/blob/ab45d3cad81cc0306371cc565050c49c2773a339/qualification/cell-routing-20261226/ROBUST_EDGE.md)。[16 个原生 Cell](NATIVE_FOUR.md)和[固定选择](CIRCUIT_CHOICE.md)扩展到四个设备。[工具协方差](TOOL_COVARIANCE.md)与[联合重算](NATIVE_RIDGE.md)分开统计。开放权重实验另记录[小模型的空轨迹](OPEN_POSITION_S.md)，不把人工示范来源等同于两位真实模型。

## 12 月 27 日 01:34 UTC 更新

[六项候选](checks47.json)仍未合并。Hepta 主线仍是 26eb2d63，Chain 仍是 660e56dd。Hepta #8811 和 #8795 分别有 5 项和 4 项失败。#8806 前进到 1e5f5ab2，9 项排队。#8809 前进到 37a92859，两项成功、85 项排队。Chain #1107 仍有 33 项失败，#1118 有 9 项失败、107 项排队。此处按检查数，不能与工作流数相加。对应旧头的补丁检验保留原范围。

- [#8809 相对旧基线](https://github.com/TrillionniumFoundation/hepta-private-ci/compare/f83159b4eebcf5ecf23a969fc4481e7ae3976226...37a9285970c64df555c3e93b701c1e8943928428)有 6 个新提交、228 个文件。与[格式修正分支](https://github.com/TrillionniumFoundation/hepta-private-ci/tree/b85b77869be476cd04ffe79562946142256a0acd)相交的是 hepta-agentd/src/state.rs 和 hepta-supervisor/src/daemon.rs。第一项包含旧格式修正和新增修改，第二项的比较结果没有给出完整补丁。其余 41 个路径以及 [7 项容量与依赖输入](candidate_8809.py)未出现在这次差异中。没有直接覆盖新分支。
- [#8806 第 444 轮](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/1e5f5ab2039fd42b43124a0441edeb4f876d7b7d/experiments/multimodal_output_portfolio/PROGRESS_444_ZH.md)给出有理数重算及受限示例中的值误差条件。生成 V3 通过源码审查，未报告实际硬质量增益。与上次记录头比较时文件列表已到 300 项边界，仅读取了两个阶段说明与阻塞清单核对新增结论，不据此声称覆盖所有变更。
- 另一条 [Hepta 邻居选择](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/8f931bb665502ffcb6b1a5591210e8cbdf6136d6/research/cell_utility/circuit_transfer/ORDER_NEIGHBOR.md)在 756 条记录上从本地的 123 变为 121，新增 9、失去 11。按历史反馈选择单一来源，作决定只用到 125 组查询，更新仍需 1,641 组。仅观察选中的反馈则为 69。[Chain 对历史共享的独立界](https://github.com/TrillionniumFoundation/Trillionnium-Chain/blob/9399429b3f1fd72d3edb7680f656e0980d797115/qualification/trajectory-useful-learning/circuit_transfer/FEEDBACK_CREDIT.md)在另一项比较里，由已知同根历史再引入其他历史，完整路径重复组净减 13 条，至少失去 25 条，最多 87 条。两项的分母和干预不同。
- [Chain 434p](https://github.com/TrillionniumFoundation/Trillionnium-Chain/blob/be2b6f81f9a1627c140aedfd04ec389d35b84211/qualification/trajectory-useful-learning/public_fit_heads_434p.json)返回 434 个头、432 个提交、430 棵树，按新路径及未见对象去重后上限仍为 32，实际核实新增独立文件仍为零。三项官方清单各只有一个版本。没有取得结算或生产采用资格。

本分支新增两份[真实模型](OPEN_TEACHERS.md)和[四机接收结果](OPEN_NATIVE.md)、[真实末层编辑](LAST_EDIT.md)、[同请求双版本](LEXICAL_ROUTE.md)以及[正反提问](BALLOT.md)。均为公开权重、本地受限运行、合成请求。对第三个权重版本的[新流](THREE_TEACHERS_PLAN.md)仍需实际结果。

## 12 月 27 日 02:40 UTC 更新

[本次 6 个候选的提交和 CI](checks50.json) · [Hepta 主线两次增量的 Git 对象](main_files50.json)。按前次 20,586 个文件及状态差累计，Hepta 为 20,626 个文件。Chain 主线仍为 [660e56dd](https://github.com/TrillionniumFoundation/Trillionnium-Chain/tree/660e56ddb933c9a30740599d86ea932d07dc6f5e)，上次完整清单为 41,872 个文件。这里是主线增量及正在推进的工作复核。没有对所有旧分支重复扫描。

- [d2760e51](https://github.com/TrillionniumFoundation/hepta-private-ci/commit/d2760e51a39fd20a5e80d8f9bf9ef291d8ec3bf4)新增 11 个文件共 63,284 字节，绑定 Pocket4 的 Laya 检查点并验证 WSP4VLA 官方求解器。复跑 20 次再检查 672 个新增条件，见[翻转边界](WSP_BOUNDARY.md)。当前读取记录不意味着 Laya 正在训练或已达到升级标准。
- [8308c431](https://github.com/TrillionniumFoundation/hepta-private-ci/commit/8308c4311be34fd59997d52ecc6ed3e7db662fb5)的 30 项变动共读 253,226 字节，29 项新增、1 项修改。对 E6 的 [Direct 与 Adam 独立核算](E6_PRICES.md)验证内部成本与样本分量。18 项联合判定没有一项统计通过。E6 与 Laya 是两个对象。
- [#8809 的后六次提交](https://github.com/TrillionniumFoundation/hepta-private-ci/compare/37a9285970c64df555c3e93b701c1e8943928428...221c9728e59e83a6c8d6df670f928efd83bc9c06)涉及 94 个文件。与格式改动相交的仅 daemon.rs，7 项容量与依赖输入仍未改变。两段比较各低于 300 文件上限。当前 2 项成功、85 项排队。未将旧补丁强塞进新头。
- [#8806 第 446 轮](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/316842f40c4719b39180571e70905430775cbc4f/experiments/multimodal_output_portfolio/PROGRESS_446_ZH.md)报告 2,985 个调用与 6,602 帧接受。联合有限差分中两个新增块的贡献低于容差，需单独测试。16 个开发样本上固定修复都改善，路由器每次选择同样的修复而多付 1/2000。尚不能证明路由有效。此候选 9 项排队。#8811 和 #8795 还有 5 项及 4 项失败。Chain #1107 失败 33 项，#1118 失败 9 项且 107 项排队。
- [Hepta 顺序实验](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/9448a32010fcd25c82191b0ecf471c96c4fe1e47/research/cell_utility/circuit_transfer/ORDER_TIMELINE.md)中，共享学生只有 7/24 个次序同时达到总量和分组要求。[Chain 对照](https://github.com/TrillionniumFoundation/Trillionnium-Chain/blob/a92ba94b3daf3c88ce496e07dc8151c9b558b34c/qualification/trajectory-useful-learning/circuit_transfer/ORDER_MIX.md)报告固定域方案相对两个基准的最差净增 11，随机混合提高到 82/7，要求所有域所有顺序非负后最差为 −51。该项以公开模拟试验次序为变量，与[本分支的输入分布](https://github.com/TrillionniumFoundation/Trillionnium-Chain/blob/7d8b9775b6e05d6702567f0f93dfaab1443343cb/qualification/cell-routing-20261226/SHIFT.md)不同。
- [关联成本复算](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/70bbf47822993cec7261412bf9903d0ded368f47/research/cell_utility/recheck/OPEN_COST.md)从本分支开放模型的实测分项重算，直接解比交叉熵 BP 的单批组合估计在 SmolLM2 较慢，在 Qwen3 较快。证据中缺独立整批墙钟及相同成功集合，不能合并成统一的加速结论。[Chain 434r](https://github.com/TrillionniumFoundation/Trillionnium-Chain/blob/47679b9896d9dcdc631a13128061d9d37068865d/qualification/trajectory-useful-learning/public_fit_434r.json)相对 434q 没有新的合格文件对，核实新增独立文件为 0。

本分支已实际接入[第三个开放权重版本](THREE_TEACHERS.md)、[四端独立求解](COLLECTIVE.md)、[训练子空间与整数界](PROJECT_SPAN.md)。公开的模拟证据不包含真实用户授权、独立运营者、长期升级或代币结算。新一轮[可分支工具任务](DESK_PLAN.md)单列。

## 12 月 27 日 03:24 UTC 更新

[本轮 6 个候选及 CI](checks52.json) · [Hepta 主线增量](main_files52.json) · [原生时钟门复算](E6_CLOCK.md)。Hepta 主线 [0767cb07](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/0767cb0774c4ef2829f6b432d2f503ae95d9851e/research/wsp_continuation_20261226_29b5/clock_scope/audit/E6_Native_Clock_Ablation_Audit_20261226_ZH.md)，28 增、1 改，共 20,654 个文件。变动的 29 个 Git 内容标识全部匹配。Chain 仍为 660e56dd，41,872 个文件。这次核对变化和指定候选，没有将路径清单视为逐行审阅。

- 主线 E6 门控实验已从冻结方案走到 512 对新样本，10,240 份完整条件分布，15,390 份门控角色与完整预测一致性检查。30 个预设联合统计判断仍全部失败。只允许按 IID/OOD 分组固定随机选择、两种 law 合并均值都不能下降时，本分支算得最多保证少 0.006043 次任务调用。新的模型律支配条件仍需核实执行、辅助成本和独立分布。
- [#8806 第 447 轮](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/8bff6e715a365f39e899da537f7232f4304987a1/experiments/multimodal_output_portfolio/PROGRESS_447_ZH.md)两个小读出块的四项孤立有限差分通过。[第 448 轮](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/e3e707e0fbd0faead25a2484d099adc43a6e2995/experiments/multimodal_output_portfolio/PROGRESS_448_ZH.md)生成 44 组、176 个硬载荷后，原读回因字段层级错误退出 1，独立只读核对保留了有效的科学输出。两个输入各 21 条动态路径中，最好路径都落后同源静态 1/2000。归一化路由本身受上界限制，下一阶段必须改变条件输出、物理过程或成本。原计划的 35 次消费调用实际为零。候选当前 9 项排队。
- [#8809 五个新增提交](https://github.com/TrillionniumFoundation/hepta-private-ci/compare/221c9728e59e83a6c8d6df670f928efd83bc9c06...cca911a9d5b26c4f8697d0040b7a5820b2ce73a6)共变动 43 个文件，涉及恢复写入、监督和最终准入。与旧格式分支相交的是 hepta-supervisor 的 lib.rs 和 supervisor_tests.rs。七项容量与依赖来源未变。1 项成功、86 项排队。#8811 和 #8795 的失败检查为 5 与 4 项，Chain #1107 和 #1118 为 33 与 9 项。仍不能作为通过合并的证据。
- 相关[链侧算术核对](https://github.com/TrillionniumFoundation/Trillionnium-Chain/blob/0309c4a69d9c5fb7cef32d6f187766f5bbc48bbb/qualification/trajectory-useful-learning/circuit_transfer/CALC_OUTCOME.md)报告人工加四端虽总分提高，任一非负单价下至少一个参与者会退出。[Hepta 选择性接手计划](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/0bd43dc8e53e65745e3294af9221b8d09db8dc6c/research/cell_utility/circuit_transfer/CALC_HANDOFF_PLAN.md)冻结了接手后缺失示范的处理。[跨任务计划](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/7fe159e3442b05932d3804b6915ca2f45ee0e358/research/cell_utility/recheck/DESK_TRANSFER_PLAN.md)则将本分支的分流任务作为已知对照，尚未据此取得新成绩。

本分支[旧表达和新表达的顺序执行](DESK.md)由[Chain 单独重建](https://github.com/TrillionniumFoundation/Trillionnium-Chain/blob/5b821d2653aa55b909d2a6837b90fca4fdceb318/qualification/cell-routing-20261226/DESK_BUDGET.md)。保住新表达的 300 条具体成功至少需要额外读取 936 次提示。新开的[十种语言](DESK_SEMANTIC_PLAN.md)与[替换稳健性](DESK_SHIFT_PLAN.md)均使用合成面板。

## 12 月 27 日 04:04 UTC 的增量

[第 53 次候选核对](checks53.json)和[第 54 次](checks54.json)均未发现两条 main 改变。继续沿用[第 52 次记录](main_files52.json)的文件版本。这里只复核指定分支、检查状态和变动，不把其他研究分支的试验并入主线。

- Hepta [#8806 第 449 轮](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/a1c91a2a82cdc5f0dd1a816dab9b10aba1303f4c/experiments/multimodal_output_portfolio/PROGRESS_449_ZH.md)将原先缺失的 35 项消费计算放到独立作业执行，保留了原失败。两份接口提案对实际 Rust 类型编译通过 10 项测试。不能据此计作数值 worker 运行通过。
- [第 450 轮](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/ce01db2075f7aa5df4fa46527cc11813518caf0c/experiments/multimodal_output_portfolio/PROGRESS_450_ZH.md)在两个固定输入上给出的继续概率至少为 1/8，故两次继续的期望次数至少为 1/8+1/64。重算费用至少增加 1/2000+(18/2000)×9/64=113/64000。在动态毛质量都不优于静态且使用该风险厌恶目标的前提下，收益差至多 −0.001765625。候选给出更紧的有理数区间，约为 −0.00179341。这一结论要求固定实际生成内容与费用。换解码能力或改变费用后必须重评。当前 9 项检查排队。
- [#8809 增量](https://github.com/TrillionniumFoundation/hepta-private-ci/compare/cca911a9d5b26c4f8697d0040b7a5820b2ce73a6...e2afb5b21debef7a55479b6721a53965f5893feb)改变 19 个文件，与 43 个格式修订文件仅在 hepta-agentd/src/state.rs 相交。和旧版容量、依赖复算的七个固定输入无交集。87 项排队。#8811 和 #8795 分别仍有 5 和 4 项失败。Chain #1107 有 33 项失败，[#1118 增量](https://github.com/TrillionniumFoundation/Trillionnium-Chain/compare/7f00287d4b0a1a6af9bc55d33b002afc1de5556c...66585be5b018df47fcc005ea9cb9ef544dd3e88d)含 v11 来源记录，六项检查排队。
- 邻近分支的 [CogComp Aggregate](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/cb1b234f3035be92a037964b35a05c4a87fee6a0/research/cell_utility/circuit_transfer/CALC_REPLICATE.md)固定三端在线学习分别做对 402、364、455 题，冻结旧读出对 339 题。[独立补偿分析](https://github.com/TrillionniumFoundation/Trillionnium-Chain/blob/1f1275b2f37bca47af339f44ae5adbd4b24ba556/qualification/trajectory-useful-learning/circuit_transfer/CALC_POOL.md)指出即使核验免费，跨题库按每千题给固定补偿仍无解。按实测收益分配的 24 个期末余额为正，但过程中仍有资金缺口。不能拿期末正值承诺无垫资。
