# 旧风险差异的完整原件诊断

本目录完成固定祖先与原 FIT 选出的 `cv_fixed_risk-seed202612091801` 各 120 个确认案例的只读诊断。没有增加模型试验、参数更新、独立科学样本或 alpha。原确认与后来的正式主门使用各自已封存的人口与统计规则；本目录不改动任何原结论。

## 已取得的结果

旧 240 案的全部指定风险路径、完整目标支持集、原有限核表与保存的两头质量均已读回。先从原 `R` 与四粒子系数和 `C` 精确恢复 `PP=C−R+QQ`、`PQ=C/2−R+QQ`，再用原概率表和四种相等模式直接收缩进行独立对照；960 个原 joint/marginal 证书比较全部通过。

这里 `target_rb` 保留实际采样的学生文字、积分完整目标 Q；`target_text_rb` 还对保存的学生两头质量表求和。全部计算保留原 binary64 数的精确有理值，没有把概率质量强行重归一化。它是有限表的精确恒等式；不声称等于整个有限 PRNG、舍入和 `multinomial` 程序的精确条件期望。

| 固定端点 | sampled joint risk | 积分学生文字后的 joint risk | sampled−积分 | ΔPP | ΔPQ |
|---|---:|---:|---:|---:|---:|
| ancestor | 0.6895148848903911 | 0.6648994581825292 | 0.0246154267078619 | 0.0221463305430586 | −0.0012345480824017 |
| candidate 1801 | 0.6761708622825239 | 0.6277147317692733 | 0.0484561305132505 | 0.0529954680664475 | 0.0022696687765985 |

两个端点均有 `ΔQQ=0`，逐案严格满足 `ΔR=ΔPP−2ΔPQ`。候选端点的主要差异在 PP。完整表保留 image/audio/video/text/joint/marginal 六种 profile、两种 estimator，以及 PP/PQ 的四项多项式分解，不只展示有利行。表中的差异没有被归因为模型缺陷或采样偏差。

全部 120 个完整条件 Q 的两文字头 joint-vs-product TV 均恰为 0。因此，这个人口不支持“目标两头相关而两头独立发射导致不可达”的猜想。Q 的媒体与文字之间仍可能有关联，逐案 TV 范围为 0 至 7/10；这也不能直接证明共享随机隐状态生成器不可表达。保存学生头质量与 1 的最大偏差约为祖先 6.24e−16、候选 5.46e−16，原精确计算完整保留了这些偏差。

## 逐层排除的具体实现问题

1. **创新归属。** 读回全部 3,268 个 EDGE 与 1,146 个 DELIVERY 元记录，包含原指定路径之外已发生的分支。4,414 条双模型记录对应 2,207 个 owned coordinates；跨模型相同坐标是原方案有意的共同随机数。未发现 seed/tag/address 错配、跨坐标 63 位种子碰撞或保存 `rng_before` 不符。补充检查低 32 位后也有 2,207 个唯一值。它不构成确定性 PRNG 的 IID 证明。
2. **实际梯度模式。** 全部 3,268 个旧确认 CORE 和 14,672 个主门 CORE 都保存了 `training_gradient_representation_available=true`、完整有限 H log-mass，以及原 v5 profile。旧 104,576 个活跃坐标使用 transport method 0；主门 469,503 个坐标使用 method 0，另 1 个使用同一 v5 内的 method 2 稳定分支。主门全部 1,082 份模型执行快照核得 55 个 generator 参数 requires_grad、12 个 controller 参数冻结，并保持 eval 模式。旧入口每个 case 显式要求 grad enabled，其实际 ADMISSION 记录绑定同一 55 参数人口。保存 packet 的张量本身经过 detach，不能用保存后的 requires_grad 标志冒充原活图标志。
3. **前向内部导数资格。** 原 v5 没有独立的 `compute_derivatives` 开关；`_BridgeImplicit.forward` 在返回前计算并校验 score/transport。FIT/CONFIRM 和主门没有调用 autograd，仍走这一原前向 law。两阶段都没有使用后来新增的 common-primal profile。
4. **原发射 primitive。** 对全部 960 个指定 emission，从原 RAW_DECODER 与完整保存的 RNG-before 开始，重演原 `registered_emission_particle`。其原顺序为 image/audio/video 的三次 normal 调用，随后两头 `log_softmax(...).exp()` 和 `multinomial`；无温度参数或概率 clamp。9,600 项逐位比较全部通过，覆盖三种 raw_latents、四种 sampled、两头保存概率和完整 RNG-after。没有调用模型、读取 checkpoint、选择新种子或获得新独立样本。

这些核查排除了所检查的实现不一致。PP 差异仍未获得因果解释；不为追求事后解释追加随机试验或 p 值。旧固定 120 点 grid 与主门 fresh ν_seed 人口不同，且原 CPU 有限核值与主门向外区间估计器的数值对象不同；二者均值差不能直接解释成训练或 RB 改进。相应核与人口对应关系另见相邻 `joint-gate-kernel-mapping`。

## 原身份、成本与回收范围

| 只读任务 | 原 AI395 native job | wall 秒 | CPU 秒 |
|---|---|---:|---:|
| 240 案风险与创新表 | `1a25be7c866-e37d-2404c` | 26.1087 | 21.7944 |
| 全旧/main grad trace | `1a25bf02ede-e37d-240af` | 76.3590 | 37.1762 |
| 960 个原 emission 确定重演 | `1a25bf84c06-e37d-24130` | 4.9497 | 3.3892 |

三者均正式 succeeded/exit 0，无科学重试。原任务回执、完整 stdout 和所有新派生结果保留。grad archive 传输曾遇到一次 SSH 255；错误原件保留，随后只按相同文件 version 继续读缺失块，没有重执行科学或改换身份。

三个 `COMPLETE_READBACK.tar.xz` 分别完整保留本次风险分解、梯度路径读回、原发射确定重演产生的全部派生文件及对应源码，成员数为 6、22、9。它们不是旧研究所有科学大原件的替代品。原模型 checkpoint、原 960 更新研究全部大原件及正式主门全部 5.84 GB 原件仍在 AI395 原任务路径；本目录没有私有权重。

主风险 archive SHA：`fc51ba41f23e0e30587f8ac5190a0ab145e207d7232315f47fd01931fc16c32c`。

梯度路径 archive SHA：`584b77613471bcb41afe1276a75df81a1105b5bbb2095205221d78faf9d612a0`。

原发射重演 archive SHA：`e90b592a668785cb543f1ac0e442b57009bcab9db71561eeb128db81a6d85eb9`。

## 可重复的纯读取验证

在任何有 Python 标准库的环境运行 `python verify_delivery.py`。它不导入 Torch、不访问私有模型、不重放随机算子，完整核三个 archive 与成员 SHA、240 案的 2,880 个有限表恒等式、5,760 项精确差、2,207 个种子坐标和低 32 位唯一性、完整 grad 人口、960 行 emission 重演人口。原首次结果见 `PORTABLE_READBACK.json`；若指定 `--output`，必须给新路径以保留原读回。

这里没有证明旧数值 law 对所有可达状态全定义、自然数据泛化、全局最优策略或数学意义的确定性 PRNG 独立性。
