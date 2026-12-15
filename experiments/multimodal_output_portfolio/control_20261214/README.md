# 联合多模态生成的 NDU 动态控制

研究日期：2026-12-14（America/New_York）。审计基线：`7f467abbd6d64bf4c939010d2f0863499f3fd09c`。

## 结论与交付范围

用户提出的方向可以严谨地构造成**资源约束下的联合条件生成随机控制**。编码器给出生成状态初值；NDU 评价完整输出及其后续生成过程；控制器动态决定 Neuron、细化、同步、计算分配和停止。Merton 提供动态规划与资源影子价格的思路，控制方程须从实际生成过程推导。

仓库具备部分 NDU 数值、状态、预算和评估接口，尚未形成完整的四模态基础模型训练与推理。本轮增加有限模型求解器、独立策略树 oracle、已执行的反馈接口集成、真实策略参数学习、质量约束优化和 HIA 原生预算核。各层证据分别记录，有限模型成功不自动完成真实生成、一般递归 NDU 或分布式训练。

| 资料 | 内容 |
| --- | --- |
| [THEORY.md](THEORY.md) | Bellman/HJB、递归 NDU、Merton 类比、训练梯度、证明与发表文献 |
| [REPOSITORY_AUDIT_ZH.md](REPOSITORY_AUDIT_ZH.md) | 全树清点、关键链路、历史实验和固定版本源码 |
| [RUNTIME_HIA_AUDIT.md](RUNTIME_HIA_AUDIT.md) | 初始计算通道、HIA 原语与已有 CPU 数值核 |
| [CONTROL_REVIEW_ZH.md](CONTROL_REVIEW_ZH.md) | 独立求解器审阅、预算、owner 兼容范围与模型误差界 |
| [LEARNING_REPORT.md](LEARNING_REPORT.md) | 冻结协议下的期望效用学习原始报告 |
| [LEARNING_REVIEW_ZH.md](LEARNING_REVIEW_ZH.md) | 独立重建转移、正向路径复算与结果口径 |
| [NATIVE_VALIDATION.md](NATIVE_VALIDATION.md) | 原生协议与命令；真实状态以执行记录为准 |
| [RISK_REPORT.md](RISK_REPORT.md) · [独立复核](RISK_REVIEW_ZH.md) | 非线性递归风险梯度与六次训练 |
| [COST_REPORT_ZH.md](COST_REPORT_ZH.md) | 同 cap 与随机化预期工作量前沿 |
| [RESOURCE_DUALITY_ZH.md](RESOURCE_DUALITY_ZH.md) | 强对偶、有限支持混合、CE 对偶间隙与分布式条件 |
| [QUALITY_REPORT_ZH.md](QUALITY_REPORT_ZH.md) | 输出质量概率的可行性与不可行性 |
| [CONSTRAINED_REPORT_ZH.md](CONSTRAINED_REPORT_ZH.md) · [独立复核](CONSTRAINED_REVIEW_ZH.md) | 质量约束最优控制与保存策略 |
| [DYNAMIC_RISK_BUDGET_ZH.md](DYNAMIC_RISK_BUDGET_ZH.md) | 动态失败预算与逐路径验证 |
| [TRANSITION_ROBUSTNESS_ZH.md](TRANSITION_ROBUSTNESS_ZH.md) | 固定支持转移误差、稳健质量可达性与完整路径误差界 |
| [GENERAL_NDU_SENSITIVITY_ZH.md](GENERAL_NDU_SENSITIVITY_ZH.md) | 条件矩、Z 求解、参数全导数与表示残差 |
| [MONOTONE_NDU_RECURSION_ZH.md](MONOTONE_NDU_RECURSION_ZH.md) · [数值核验](MONOTONE_CE_REPORT_ZH.md) | 单调条件 CE 递归、完整导数及 528 对差分 |
| [COVARIANCE_ADMISSION_ZH.md](COVARIANCE_ADMISSION_ZH.md) · [静态审阅](COVARIANCE_REVIEW_ZH.md) | 完整协方差的精确半正定准入；crate gate 尚未观察到结果 |
| [HIA 原生预算核](hia_reserve/README.md) | HIA 源、机器码和实际执行证据 |
| [CI_OBSERVATIONS.md](CI_OBSERVATIONS.md) | 已观察的 CI、原作业回收状态和未确认事项 |
| [INTEGRATION_REVIEW_ZH.md](INTEGRATION_REVIEW_ZH.md) | 实际调用者、动作/单位契约与尚缺的真实生成 collector |

较大的完整结果以无损原件 [RISK_RESULTS.json.gz](RISK_RESULTS.json.gz) 和 [COST_RESULTS.json.gz](COST_RESULTS.json.gz) 保存，遵守每个 blob 的 512000-byte 限制，未改变限制或 allowlist。`RESULT_ARCHIVES.json` 记录原始 bytes 与压缩件的长度、SHA-256。解压后逐字节恢复原始记录，没有重新格式化、删样本或改变参数。

克隆后先在本目录执行 `python result_archives.py restore`，再执行实验或 replay，即可保留原有 attempts。`verify` 检查压缩件与原件哈希，`pack` 打包追加结果并拒绝改动之前的 attempt；恢复不会覆盖变化后的本地结果。

独立复核程序原文保存在 replay 记录内。`python replay_saved.py expected`、`python replay_saved.py risk` 和 `python replay_saved.py constrained` 在核对其哈希后，仅替换本目录路径和复核输出文件名，重新执行同一套独立数学核验；原始复核和训练记录不变。可移植复核的执行结果见 `PORTABLE_REPLAY_VALIDATION.json`。

## 仓库现状

清点基线 **12,578 个跟踪文件、约 176 MB、6,864 个 Rust 文件**，深入检查相关 NDU、Neuron、多模态状态、资源组合、训练、运行时及 CI 路径。这是全树清点加关键路径审阅，不代表逐行审阅或运行完整仓库测试。四十个模块目录存在，registry 标志的数量不能作为完成百分比。

| 链路 | 基线实情 | 本轮补充或缺口 |
| --- | --- | --- |
| 输入编码 | Q24 特征投影与缺失掩码 | 真实四模态编码器与共享时间对齐待接入 |
| 控制 | MP1/feedback owner 比较外部候选值、扣款 | 新增联合转移模型的有限预算 Bellman 求解 |
| 递归效用 | Q32 标量零噪声路径递推；独立条件协方差部件 | 一般学习型 FBSDE 与权重训练待完成 |
| 输出评价 | rollout adapter 接收已完成联合输出 | 真实生成轨迹及独立观察者待连接 |
| 参数学习 | 线性 continuation fixture | 实际训练 581 参数控制器；环境和生成器固定 |
| HIA | 有界整数/缓冲区原语与部分原生核 | 张量、反传、优化器、设备及分布式链待完善 |

历史工程门通过、实验门失败的结果保留：历史动态决策只有 2–3 个，risk weight 为零，covariance 消融在 62 个共同完成组未改变联合输出，成本匹配仅 18/64。新有限模型实验不覆盖这些历史结论。

## 推理与训练的连接

`h=E_theta(C)`、`X_0=H_theta(h, required_outputs, noise)` 定义生成初值。完整状态还包括 token、各模态进度、对齐、偏好、剩余资源、时间及必要历史。仓库的 `P` 是偏好状态，不能直接改称语义 embedding。

控制动作作用于联合转移核；文字细化可能影响随后声音、图像或视频。必需输出种类是任务约束。有限期望 profile 对完整 Emit 价值和各 refinement 的后续价值做 Bellman 比较，每个访问状态保留立即完成联合输出的预算。无合法动作返回不可行。最优性限于该保守准入集合及给定有限模型。

推理时固定所选模型权重，在线分配计算与停止。训练时建立联合表示和生成模型，再以冻结的外部效用训练策略及实际生成器参数。参数改变后应重新识别转移和 continuation 值，缓存绑定模型、目标与单位版本。仅训练路由器不等于训练生成器权重。完整推导见 `THEORY.md`。

目标链路如下；图中完整 encoder/生成器训练仍是待实现部分。

```mermaid
flowchart TD
    A[多模态输入] --> B[编码与联合初值]
    B --> S[联合状态与剩余资源]
    S --> C[NDU 续行价值与可行动作]
    C --> N[Neuron 生成或细化]
    N --> S
    C --> D[完成要求的联合输出]
    D --> O[独立任务评价]
    O --> T[训练候选参数与 critic]
    T --> Q[固定版本资格检查]
    Q --> B
    Q --> N
```

## 独立有限控制验证

参考程序枚举完整条件策略树，再展开终端收益分布，独立于 Rust 的表递推，以 80 位 Decimal 计算 entropic CE。实际 **12/12 Python 测试通过**，覆盖互补、负终端价值、STOP、罕见超支、立即输出预留、联合依赖、极小概率、条件决策、不同协方差控制语义、generator 分布变化、表示混叠、policy-KL 和模型误差界。

`CONTROL_CASES.json` 保留 **35 个模型、1,224 个原生查询**的独立期望值。随后在 desktop 上使用 Rust 1.96.0 实际编译并完成全部查询，**1,224/1,224 通过、0 失败、最大绝对误差 `1.5266e-16`**，见 `DIFFERENTIAL_RESULTS.json`。初始受阻及执行数量为零的记录保留在 `DIFFERENTIAL_ATTEMPTS.json`。完整 crate integration 单独验证。

完整 workspace 的 `just fmt`、`just test --locked --offline -p codex-hepta-ndu`、`just fix --locked --offline -p codex-hepta-ndu` 均实际 exit 0。**166 tests 通过、0 skipped**，含新增 6 个 solver unit tests 和 1 个公开 feedback integration。工具链为 Rust 1.96.0，scoped fix 未改变源、锁或清单；见 `RUST_GATE_RESULTS.json`、`RUST_FIX_RESULTS.json`、`RUST_FIX_DIFF_AUDIT.json`。GitHub required CI 另行记录。

## 已执行的期望效用参数学习

实验采用固定的 16 状态联合质量模型。四个 bit 是质量状态，不是媒体文件或模态存在掩码；每个状态均可完成要求的输出。效用包含单模态、两个跨模态 pair 及四模态互补项。细化既可能成功，也可能干扰其他模态。

协议在执行前冻结：64 个训练情境、128 个同分布独立测试情境，三个种子分别训练 1,200 步 Adam。581 参数 MLP 的梯度来自精确策略评价和 occupancy adjoint，不使用 oracle 动作标签，不优化效用定义。全部训练完成后才访问测试情境，三个种子均用最后参数。

| 策略 | 测试净效用 | 平均 modeled work | 距精确 oracle |
| --- | ---: | ---: | ---: |
| 精确 Bellman | 0.274050 | 4.8036 | 0 |
| 每步重新执行一步展望的贪心 | 0.192998 | 4.1393 | 0.081052 |
| 固定轮转 | 0.220880 | 5.0000 | 0.053170 |
| 学习 greedy，seed 11 | 0.257245 | 5.0000 | 0.016805 |
| 学习 greedy，seed 29 | 0.261236 | 4.8924 | 0.012814 |
| 学习 greedy，seed 47 | 0.261373 | 4.8452 | 0.012677 |

三个学习策略平均 **0.259951**，比贪心高 **0.066953**；固定这三个模型后按独立情境重采样的 paired 95% 区间为 **[0.056745, 0.076512]**，不包含完整训练随机性，也不是分布外或真实媒体泛化结论。

原始严格 `<0` 比较记录 6/128 退步；其中一个差值仅 `-5.55e-17`，为浮点 tie。事后以 `-1e-12` 检查是 **5/128 实质退步**，不是预注册剔除规则。各种子单独存在 10、8、8 个实质不利情境，均保留。所有模型仍有 oracle gap，seed 11 没有学全提前停止。

**同预算上限不等于同实际成本。** 学习 greedy 平均 modeled work 为 4.91254，贪心为 4.13925；注册效用成本分别约 0.22925、0.16989。现有结果支持同上限、同带 price 目标下净效用更高，尚不单独证明相同工作量下的效率提升。

原训练初始/最终各 32 个梯度差分检查通过，最大误差约 `1.07e-12`、`5.32e-12`。实际 wall time **27.032 秒**、process CPU **20.894 秒**，并未进行二十小时计算。五单位预算为四次细化加一次输出，不是物理 GPU/MAC/时延。

独立复核另做 **1,920 次 policy/context 正向路径回放**，不调用原策略评价函数；所有保存指标最大偏差 `2.665e-15`。独立目标上的 64 项梯度差分也通过。参数、protocol、源码及原始结果的哈希均核对，复核训练更新次数为零。

## 非线性递归效用与风险学习

固定风险参数 `eta=2`，动作随机性与环境随机性均进入完整路径的 entropic utility。实现按指数倾斜后的策略与转移概率传播效用 adjoint，实际工作量仍用物理概率累计。48 个新训练情境、96 个新测试情境，三个种子分别从随机初值和对应旧策略暖启动，六次均训练 800 步；全部训练结束后评价最后参数。

| 策略 | 平均条件 entropic utility |
| --- | ---: |
| 风险目标 oracle | 0.204142 |
| 期望目标 oracle，在风险目标下评价 | 0.203465 |
| 风险目标的一步展望策略 | 0.158919 |
| 随机初值训练，三个 greedy 策略平均 | 0.186480 |
| 暖启动训练，三个 greedy 策略平均 | 0.193088 |

暖启动相对对应旧策略的平均改善仅 **0.000416**，seed 29 反而下降 **0.002598**。随机初值和暖启动相对一步展望的实质不利情境分别为 **25/96、17/96**；原始严格负值计数为 27、21，包含浮点 tie。这里平均的是各固定 context 的 CE，既不是把训练种子作为策略彩票的 CE，也不是把所有 context 合并后的 CE。

128 个梯度差分、完整路径指数矩恒等式通过；独立复核另执行 3,456 个 policy/context 回放、288 个初始策略回放和 28 个方向导数检查。该阶段实际 wall 42.685 秒，暖启动另使用此前 27.032 秒训练的参数。结果支持非线性梯度与递推正确性，尚不支持风险训练普遍优于期望训练。

## 一般 NDU 的条件矩梯度

仓库规定的条件回归满足 `Z Sigma = B`。当参数同时改变条件概率、未来效用和噪声坐标时，正确微分为 `dZ = (dB - Z dSigma) Sigma^-1`。只对 B 求导会漏掉条件协方差变化；目标中的显式 Sigma 也要单独求导。该式要求所选条件协方差可逆，奇异/正则化或离散投影 profile 须另定语义。

冻结的 `ndu_moment_gradient.py` 对 **32 个情境、384 对参数差分**完成检查。独立完整方差目标的梯度最大偏差 `7.45e-12`，直接矩求解目标偏差 `8.04e-12`；漏掉 `-Z dSigma` 的负对照在 **32/32** 情境被发现。另有多行 VJP、噪声坐标变换与奇异表示边界检查，见 `MOMENT_GRADIENT_RESULTS.json`。这完成一个明确有限 profile 的导数推导和数值验证，没有训练新的生成器，也没有实现通用 NDU 自动微分后端。

两个边界结果直接影响后续实现。四结果反例中可以同时出现 `Sigma=I`、`B=Z=0` 和非零未来效用残差：仅用 Z 无法表示完整 martingale innovation。另一反例中，显式 quadratic Euler 的未来效用偏导为 **-0.0366**，破坏单调性。一般递归求解因此还需要充分噪声表示及单调的离散方法；小回归残差不能代替这些条件。

为处理这个具体单调性问题，另行注册 `T=c+exp(-beta*dt) CE_eta,p(u)`。对固定当前条件，未来效用偏导为非负的折扣倾斜概率，sup 范数 Lipschitz 常数为折扣 d；嵌套条件算子保持递归时间一致性。原反例的第一分支偏导变为 **+0.023916**。它改变有限 dt 的目标，沿路径变化的 eta 或 discount 一般也不能沿用旧 terminal exponential LP。

该新 profile 的源码和协议在首次数值执行前推送到 GitHub。实际用 V8 JavaScript 完成 **24/24 情境、528 对中心差分**，完整梯度误差最多 `2.87e-11`，192 组排序及 192 组 Lipschitz 检查的违反量均为零。遗漏 eta 直接项或联合概率 score 的两项负对照各在 **24/24** 情境被检出。完整结果保存在 `MONOTONE_CE_RESULTS.json`，未进行训练或神经生成；这也不等于多步求解器或 PDE 收敛验证。

## 工作量前沿与质量约束

成本复核包含 6,400 个 policy/context 检查和 368 个独立两支持 LP 检查。学习策略的随机化预期工作量前沿高于所比较的基线；但其凸包只使用 B=1 立即输出与 B=5 完整策略两个端点。在平均工作量 2 时，约 **74.44%** 请求立即输出零质量结果，其余执行 B=5 策略。因此该前沿不能直接用于承诺每个请求质量的服务。同 cap 的 B=2 下，学习策略比一步展望低 **0.011357**；原始数据全部保留。

质量可行性按完整输出质量而非平均 NDU 单独计算。B=5、H=4、要求 `P(G >= 0.4) >= 0.9` 时，即使已知转移的最优 reachability 策略也只有 **11/128** 个 context 可行；三个现有 greedy 学习策略分别只有 **3、2、2** 个满足。全四项达到最高质量的最优概率平均为 **0.256205**。每次至多修复一项、每次成功率至多 0.95，所以四步全成功概率至多 `0.95^4 = 0.81450625`；当前模型不能保证以 90% 概率达到最高质量。

后续 `CONSTRAINED_REPORT_ZH.md` 在同一质量要求下，对全部 128 个 context 分别求解期望效用和完整路径指数矩 LP。两个目标均有 **11 个可行、117 个不可行、0 个失败/unknown**。可行解保存为可执行的随机反馈策略，并独立核验收益、指数矩、预算、质量概率和对偶残差；这是初始 context 的完整策略机会约束。

资源定价的适用范围由 `RESOURCE_DUALITY_ZH.md` 证明：有限合法策略的期望效用与平均资源约束构成 LP，满足强对偶；一个资源只需至多两个候选策略支持点。固定 context 的 entropic 目标可改写成指数矩 LP，而直接对 CE 减去资源价格可能产生对偶间隙。简单两策略例的 primal CE 为 **0.379885**，直接 CE 对偶值为 **0.5**。跨 Neuron 分解还需要目标、动态和信息结构满足分离条件，跨模态互补不能自动分解。

![冻结有限模型的效用、工作量与质量可行性](SUMMARY_FIGURE.png)

图直接读取原始结果；[SVG](SUMMARY_FIGURE.svg)、[数据与哈希](SUMMARY_FIGURE.json) 和 [绘图程序](plot_summary.py) 一同保留。

## 转移误差下的质量保证

对原条件转移每一行，固定原正概率支持并容许 `TV(q,p)=L1(q-p)/2 <= delta`，各时间/增广状态/动作的不确定行可独立选择，nature 观察实际动作。半径是预设敏感度，不是数据估计的置信区间，也不覆盖新支持。源码、协议和理论先推送，再执行全部 128 个 context 及 22 个保存控制器。

| 每行 TV 半径 | 稳健质量可行 context /128 | 原 expected 策略仍合格 /11 | 原 entropic 策略仍合格 /11 |
| ---: | ---: | ---: | ---: |
| 0 | 11 | 11 | 11 |
| 0.001 | 11 | 3 | 3 |
| 0.01 | 9 | 2 | 2 |
| 0.05 | 0 | 0 | 0 |

半径 0.001 时仍有 11 个稳健可行情境，原效用最优策略却各只剩 3 个满足质量约束，表明原策略所留余量不足。半径 0.05 时，在此歧义集合与五单位预算下，已没有能够保证成功率 0.9 的控制器。失败与收益各用自己的最坏转移，不把两个极值当成同一扰动的同时结果。

行极值通过有证明的概率质量转移求得，并与 **64 个独立小支持 LP** 对照，最大目标偏差 `1.11e-16`。固定策略及稳健质量动作表的前向见证误差最多 `4.45e-16`；原数据、全部不利半径和不可行情境保留在 `ROBUSTNESS_RESULTS.json`。本阶段没有重训或重解原约束 LP。

稳健失败预算把每行动作后的平均分配改为该行不确定集内的最坏平均分配。另已证明同一完整策略、共同状态空间和逐行 TV 上界下，路径事件概率偏差最多 `epsilon=1-product(1-delta_k)`；名义成功率至少 `0.9+epsilon` 是充分条件。这个全支持理论界需要扩展状态上的策略已定义，不能自动补齐运行时漏支持处理。

## 动态质量承诺与 HIA 执行

失败预算应沿反馈分支更新。随机动作和后继均进入条件：`pi_emit * failure(x) + sum_a pi_a sum_x' K_a(x,x') b(a,x') <= b`。预算超鞅且终端预算支配失败指标，保证初始承诺；任何可行策略也能用条件失败概率构造此预算。

22 个保存策略已导出预算规则并独立展开 **7,136 条原始事件路径**。条件失败概率最大复现误差 `6.66e-16`，到达概率误差 `1.11e-15`。每个控制器都有 8–19 个可达非终端节点的条件失败率超过 0.1，某些达到 1；初始整体承诺仍成立。Context 15 的一个概率约 0.05677 的分支中，剩余资源下最高成功概率仅 0.68745。在线重规划必须保留分配到该分支的预算。

HIA 小核以 20 个 u32 参数检查当前输出及最多 16 个后继的预算余量，经过 direct x86-64 机器码生成、GNU ld 链接和原生 workload 执行。**126 个独立案例，两轮 252 次调用，零 mismatch**；117 个合法 Rust 模型一致，9 个非法 profile 被拒绝。源码、Core、构建与逐案例观察、完整 object 均保留。

当前独立 Safe Core refinement profile 不支持本例的 20 参数，编码检查来自同一实现，因此未取得独立编译语义证明。完整 shared image 已在 provider 执行；本地二进制最后一页和较大 raw measurement 的尾部仍在原读取任务回收，完整逐案例结果已取得。该证据验证了整数预算核，通用 NDU 数值、张量训练和 GPU 后端尚需实现。

## 接口限制与验收标准

另一个已实现的修复是 action covariance 准入：原测试的两项 variance=0.25、covariance=8 不能构成协方差矩阵。新增模块在原身份与 digest 检查后，对完整声明 profile 先做精确 Cauchy 检查，再用有界整数消元验证整体半正定性。它支持奇异矩阵，算术超界明确返回 `Arithmetic`；部分矩阵现在会更早被拒绝。静态证明与审阅已完成，相关 crate 的原始测试作业已启动但结果回收超时，故没有计作测试通过。该准入修复也不改变后续贪心组合的最优性范围。

solver 拥有不可替换的模型，接受概率质量容差后归一化。既有 feedback owner 只支持一个固定成本 refinement，比较带 `1e-12` margin；solver 支持多个状态相关动作和成本，用严格 `>`。integration 使用共同支持的子集。一般调用必须保留动作身份和版本，不能丢弃 `Refine(index)` 的 index。

MP1/feedback 的 tuple 顺序是 text/audio/image/video，rollout mask 位序是 text/image/audio/video，应按名称映射。caller 提供的 digest 不证明模型实际执行或输出质量，需连接 runtime receipt 与真实 artifact。

新增只读集成复核没有发现已经发生的 audio/image 交换；它确认尚未找到负责这条转换的真实 collector。新 solver 当前调用者是数值 driver、单测和共同子集的 feedback integration。一般 `Refine(index)`、联合状态变化、物理资源单位及比较容差，还需由真实生成 runner 明确定义，不能把测试反馈摘要视为实际生成轨迹。

| 未闭合目标 | 完成条件 |
| --- | --- |
| GitHub 主分支资格 | 原生 166 tests、differential、格式与 scoped fix 已通过；主分支 required CI 与合并资格单独核验 |
| 一般递归 NDU | 条件矩全导数和特定单调 CE profile 已推导并验证；通用 profile 的噪声表示、多步稳定求解与实际自动微分后端待完成 |
| 协方差修复资格 | 完整矩阵精确准入与静态审阅已提交；需追回 prompt-optimizer crate 的真实 fmt/test/fix 结果 |
| 生成器权重更新 | encoder/共享生成器/decoder 实际更新，同初值、同数据、同总预算对照 |
| 四模态生成 | 独立输入产出可读取的文字、声音、图片、视频，评价一致性、覆盖和同步 |
| 状态与成本 | 独立校验状态充分性、缺失后继、真实耗时/内存/能耗、罕见失败及超支 |
| 组合收益 | 固定、myopic、joint、去耦合与风险消融，统计单位为独立输入，报告成本前沿 |
| HIA 训练链 | 预算准入核原生对照已完成；通用效用、张量、梯度、设备与分布式核待完成 |
| 分布式 Hepta | 版本化模型/目标/状态/单位，联合外部评价、回放和真实通信成本 |

本目录按这些可核验条件推进。运行时恢复、追加实验和发布状态以相应执行记录为准。
