# NDU 与实际 HCSN 有限桥接：固定增量审阅

## 1. 结论及证据身份

本增量固定读取 `26686f182825bc04f05d9030b76ac55ed90c1e3a`。此前“`cd7b07de…` 的一般有限 NDU 尚未接 HCSN”只适用于该旧版本；当前已有两类真实桥接：非 entropic NDU 从实际 HCSN 输出表求未知价值与控制，以及 entropic 动态服务目标上的实际 HCSN 分配参数训练。不能继续将“尚无任何 HCSN 桥接”列为现状。

本次只读审阅固定原文、实现和已有执行回执，未重跑实验。取得的 21 个文本文件全部重新计算 Git blob 并匹配；其中 `finite_control.py`、`torch_bridge.py`、有限 NDU 理论、非正交基检查源码、动态 `torch_model.py`/`qualify_torch.py` 的 SHA256 均匹配相应资格记录。两项桥接的 upstream model/config SHA256 一致，实际模型源为 `1466940fc26191200410096cf40a2a9f9c02e963` 修复后的实现；动态理论保留的旧 `26b5…` 链接不能替代实际执行身份。

两项都使用四个固定 renewal 过程、`drive_pre=.825`、`time_pre=0`、初态 `(b,a)=(1/4,4/9)`，服务时钟为 `dt_min=.05s, dt_max=.8s`，故局部时间为 `17s/40`。其归一输出为 `g_B(x)=(1-exp(-51Bx/160))/(1-exp(-51B/160))`。每个 B 的标度在控制前固定；跨 B 的归一价值不能当作物理效率比较。upstream 的通道是已存 Erlang 特化，本次桥接没有运行本审计新增的 HX–Call/Risk、opposed 或 positive151 模块。[上游][upstream] [依赖修订][dependency]

## 2. 非 entropic NDU：新闭合的有限问题

有限模型包括两个日期、四个目标、独立截止事件、早期整数服务及晚期余额结转；早期不观察目标，未截止才揭示目标。七维创新加常数完整张成八事件空间，主基有 `Σ=ΔI₇`，但实现实际解 `zΣ=B_y`。完整基的理想正交余项为零；deadline-only 消融存在未计入 driver 的目标风险，不能称同样完整。[定义与证明][finite-theory] [实际求解器][finite-code]

主 driver 为 `f=r-ρu-λ log cosh(u)-β(sqrt(1+||z||²)-1)`，要求 `ρ>λ≥0, β≥0`。隐式根的斜率下界 `a_-=1+Δ(ρ-λ)>0` 给唯一根；另需 `Δβ max_e||Σ⁻¹ξ_e||<1` 的数值余量，才能使用逐坐标单调性。默认 `Δ=.5,ρ=.4,λ=.15,β=.3,δ=.35` 的门余量约 `.314956`。单步和固定策略递归效用的凹性成立；取动作最大值后不自动保持全局凹性。

对全部整数早期动作、全部可行晚期动作的 Bellman 枚举，结合上述单调性，给该信息结构下的有限反馈最优性。两层根残差的界为 `E₀≤C r₀+C² r₁`、策略差距 `≤2E₀`，`C=a_-⁻¹`；前提是终值及聚合精确，不能覆盖所有 F64 舍入或真实流误差。理论另给固定两日期问题连续份额最优值与整数网格的保守 `O(1/K)` 差界；未证明有限 K 已等于连续最优，也未证明任意神经网络全局最优。[定义与证明][finite-theory]

已存 NumPy/SciPy 资格报告 `all_passed=true`：256 个独立 Brent 根最大差 `7.99e-14`；3,072 个坐标导数最大差 `2.23e-11`；384 组单步及固定策略凹性检查；K=2/3/4 完整基及 K=3 deadline 基的独立动作树，最大动作价值差 `4.56e-14`。这次本地资格明确未调用 Torch。[数值资格][finite-qualification]

K=12 主配置早期计数 `[0,0,1,1]`，价值 `-0.38036925983944037`；等待价值 `-0.38112016857427977`，改善约 `0.000750909`。125,970 对动作枚举所得最优无目标反馈基线为 `-0.6716999941235293`，仍在同一评价 filtration 中比较。K=2/3/4/6/8 的等待最优及零增益保留；deadline-only 消融在共同完整目标上的策略增益为零。不能挑选非零结果或直接比较不同 driver 的原始价值。[数值资格][finite-qualification]

实际 Colab CPU 桥接另有 `TORCH_QUALIFICATION.json`：SHA 固定后调用真实 `affine_coefficients` 与 `renewal_scan`，生成所有整数输出，再运行未知 NDU 求解。五组 `(K,B)` 为 `(4,.25),(8,1),(12,1),(12,2),(24,1)`；训练参数数为 **0**。半群及顺序/并行 scan 最大误差约 `1.11e-16`，解析输出表最大差 `1.67e-15`，全动作价值最大差 `1.44e-15`，Z 最大差 `1.78e-15`。主资格体约 `6.823 s`，transport 约 `7.563 s`，不是大型训练耗时。[实际桥接源码][finite-torch-code] [实际资格][finite-torch] [执行回执][finite-receipt]

已有独立 NumPy 复演读取实际 Colab 表、数组和策略，五组动作价值差最多 `4.44e-16`；回执明确使用同一 Bellman 算法，不能将其冒称第二个独立动态规划 oracle。小预算独立动作树与这种复演属于不同证据。[复演范围][finite-review]

## 3. 真正非正交创新基：已补齐原缩放检查的缺口

原对角缩放仍保持基向量正交，只改变归一化。新增代码固定 `A=diag(.5,.75,1,1.25,1.5,1.75,2)+.15×超对角矩阵`，用 128 个事件收益向量检查 `Ξ′=ΞA`。因此 `Σ′=ΔAᵀA`、`Z′=ZA⁻ᵀ`，非对角协方差最大约 `.13125`。要保持原风险目标，必须使用 `||Z′Aᵀ||`，对应 Z′ 上的度量 `AᵀA`；直接沿用 `||Z′||` 会更换效用。[基变换源码][basis-code]

已存结果的重构误差 `1.33e-15`、变换 Z 误差 `4.44e-16`、修正风险度量后的价值误差 `1.11e-16`；不修正度量的最大价值变化约 `.110685`。这是一次真正的非对角协方差验证。它不证明任意病态基、所有浮点输入均合格，生产主 profile 仍固定标准化基。[非正交基资格][basis-result]

## 4. 动态 entropic 服务目标：实际 BP 分配实验

另一模型用风险成本 `Fη=log E exp(ηC)/η`，η=0 取均值，C 为四个归一输出相对 one-hot 目标的平方误差。`0<δ<1, η≥0` 有限、`0<51B/160<log 2` 时，晚期将全部余额给已揭示目标；早期严格凸目标及置换对称性给唯一相等份额 `u*`，由一维导数零点确定。该固定模型的策略严格优于等待及最优无目标信息策略；δ 端点不在严格优势范围，η→∞ 也没有统一正优势下界。这不是一般非线性 NDU 的解析解。[动态理论][dynamic-theory]

实际 Colab CPU/F64 结果已收取：48 组真实流对独立矩阵指数，最大差 `1.11e-16`；15 组图检查，最大梯度误差 `1.72e-12`；四种 `(δ,η)` 配置、三个种子共 12 次训练均通过，最大 oracle 价值差 `1.37e-14`，最大份额差 `1.08e-7`。实际结果 SHA256 `b22efae2d2df0be350c9009bb06bece12b396bd03ab36ece9966a9a670431f23` 与 `ROOT_SCIENTIFIC_REVIEW.json` 一致。[原始结果][dynamic-result] [根审阅][dynamic-review] [云端状态][dynamic-execution]

**训练确实使用 BP**：每次 300 步 Adam，随后最多 80 次迭代的 LBFGS；源码调用 `backward()`。仅五个 early-allocation logits 可训练，实际 12 次记录的物理 buffer 全部不变；风险、事件 law、初态、readout 和单元源均固定。完整八事件期望而非 minibatch 估计，晚期最优动作由证明固定。主资格体约 `20.625 s`、动态子进程约 `25.703 s`，不能称“无梯度训练”或基础网络已学成。[训练源码][dynamic-train] [动态执行回执][dynamic-receipt]

## 5. 对本审计的状态更新与剩余限制

应把 blocker 改为“扩展并验证已有有限 HCSN–NDU 桥接”，不再写“任何桥接尚未实现”。两项进展提供固定过程、明确事件 law、可验证控制目标与实际动态图的接口样例：一项直接枚举求解未知 U/Z/策略，另一项用有独立最优参照的 BP 训练少量分配参数。

仍未由这些证据闭合的范围是：本次新增 HX/opposed/positive151 与这些控制器的实际集成；自然模态 encoder/decoder 与媒体质量；可学习通道、转移 law 或停止边界的总导数；一般多期/高维随机反馈；神经 allocator 的非 entropic 训练与表格压缩误差；完整参数场或全模型直接权重求解；HIA/native 执行及相同质量下物理成本。逻辑服务预算不能换算为 MAC、时延或能耗优势。这里的外生随机截止也不是金融 first-passage 自由边界。

## 6. 固定来源索引

下列链接均固定到同一审阅提交；blob 是 Git 文件身份，数值均为该提交已有回执报告并经本次只读核对。

| 文件（目录缩写 F=finite_ndu_hcsn_bridge_20261229，D=dynamic_hcsn_portfolio_20261229） | Git blob |
|---|---|
| F/README_ZH.md | `d680fe77edcec903b3b2d6621fe9685a39938965` |
| F/THEORY_ZH.md | `a027ccd11054a6cce00555d4f9909a5dcf93afca` |
| F/results_local_v1/QUALIFICATION.json | `c6d53564dc38d7cad6b47c66e3a2f5bad7b6b89d` |
| F/results_colab_v1/TORCH_QUALIFICATION.json | `d114db5ad45434e0ef610b83ab44f9c8e61c6477` |
| F/results_basis_local_v1/BASIS_QUALIFICATION.json | `869885e8ea5db606aae4717c425a8a3706a7cf14` |
| F/basis_change_check.py | `1871b2f17b1111b702b197333b10b9103f7b8079` |
| D/THEORY_ZH.md | `ed369be6a0e0256d7ba601e41d36b3c7568afbb1` |
| D/ROOT_SCIENTIFIC_REVIEW.json | `4a3bf8768e83445d949c4f95ad5e81f8249a6586` |
| D/colab_v1/results/dynamic_results/ACTUAL_HCSN_QUALIFICATION.json | `4bd1c58ea3f26ad56af02b59cd8c4ea57cc264fd` |
| D/qualify_torch.py | `9bc19c1eac57a023e681493fd5cd4535dd44a718` |
| tools/hcsn/direct_stem_20261227/upstream/model.py | `36f6c71d0b01cfab16bb28f2d6e22041587444cd` |

[upstream]: https://github.com/TrillionniumFoundation/hepta-private-ci/blob/26686f182825bc04f05d9030b76ac55ed90c1e3a/tools/hcsn/direct_stem_20261227/upstream/model.py
[dependency]: https://github.com/TrillionniumFoundation/hepta-private-ci/blob/26686f182825bc04f05d9030b76ac55ed90c1e3a/experiments/multimodal_output_portfolio/dynamic_hcsn_portfolio_20261229/DEPENDENCY_REVISION.json
[finite-theory]: https://github.com/TrillionniumFoundation/hepta-private-ci/blob/26686f182825bc04f05d9030b76ac55ed90c1e3a/experiments/multimodal_output_portfolio/finite_ndu_hcsn_bridge_20261229/THEORY_ZH.md
[finite-code]: https://github.com/TrillionniumFoundation/hepta-private-ci/blob/26686f182825bc04f05d9030b76ac55ed90c1e3a/experiments/multimodal_output_portfolio/finite_ndu_hcsn_bridge_20261229/finite_control.py
[finite-qualification]: https://github.com/TrillionniumFoundation/hepta-private-ci/blob/26686f182825bc04f05d9030b76ac55ed90c1e3a/experiments/multimodal_output_portfolio/finite_ndu_hcsn_bridge_20261229/results_local_v1/QUALIFICATION.json
[finite-torch-code]: https://github.com/TrillionniumFoundation/hepta-private-ci/blob/26686f182825bc04f05d9030b76ac55ed90c1e3a/experiments/multimodal_output_portfolio/finite_ndu_hcsn_bridge_20261229/torch_bridge.py
[finite-torch]: https://github.com/TrillionniumFoundation/hepta-private-ci/blob/26686f182825bc04f05d9030b76ac55ed90c1e3a/experiments/multimodal_output_portfolio/finite_ndu_hcsn_bridge_20261229/results_colab_v1/TORCH_QUALIFICATION.json
[finite-receipt]: https://github.com/TrillionniumFoundation/hepta-private-ci/blob/26686f182825bc04f05d9030b76ac55ed90c1e3a/experiments/multimodal_output_portfolio/finite_ndu_hcsn_bridge_20261229/results_colab_v1/RUN_RECEIPT.json
[finite-review]: https://github.com/TrillionniumFoundation/hepta-private-ci/blob/26686f182825bc04f05d9030b76ac55ed90c1e3a/experiments/multimodal_output_portfolio/finite_ndu_hcsn_bridge_20261229/results_colab_v1/INDEPENDENT_REVIEW.json
[basis-code]: https://github.com/TrillionniumFoundation/hepta-private-ci/blob/26686f182825bc04f05d9030b76ac55ed90c1e3a/experiments/multimodal_output_portfolio/finite_ndu_hcsn_bridge_20261229/basis_change_check.py
[basis-result]: https://github.com/TrillionniumFoundation/hepta-private-ci/blob/26686f182825bc04f05d9030b76ac55ed90c1e3a/experiments/multimodal_output_portfolio/finite_ndu_hcsn_bridge_20261229/results_basis_local_v1/BASIS_QUALIFICATION.json
[dynamic-theory]: https://github.com/TrillionniumFoundation/hepta-private-ci/blob/26686f182825bc04f05d9030b76ac55ed90c1e3a/experiments/multimodal_output_portfolio/dynamic_hcsn_portfolio_20261229/THEORY_ZH.md
[dynamic-result]: https://github.com/TrillionniumFoundation/hepta-private-ci/blob/26686f182825bc04f05d9030b76ac55ed90c1e3a/experiments/multimodal_output_portfolio/dynamic_hcsn_portfolio_20261229/colab_v1/results/dynamic_results/ACTUAL_HCSN_QUALIFICATION.json
[dynamic-review]: https://github.com/TrillionniumFoundation/hepta-private-ci/blob/26686f182825bc04f05d9030b76ac55ed90c1e3a/experiments/multimodal_output_portfolio/dynamic_hcsn_portfolio_20261229/ROOT_SCIENTIFIC_REVIEW.json
[dynamic-execution]: https://github.com/TrillionniumFoundation/hepta-private-ci/blob/26686f182825bc04f05d9030b76ac55ed90c1e3a/experiments/multimodal_output_portfolio/dynamic_hcsn_portfolio_20261229/colab_v1/PUBLIC_EXECUTION_RECEIPT.json
[dynamic-train]: https://github.com/TrillionniumFoundation/hepta-private-ci/blob/26686f182825bc04f05d9030b76ac55ed90c1e3a/experiments/multimodal_output_portfolio/dynamic_hcsn_portfolio_20261229/qualify_torch.py
[dynamic-receipt]: https://github.com/TrillionniumFoundation/hepta-private-ci/blob/26686f182825bc04f05d9030b76ac55ed90c1e3a/experiments/multimodal_output_portfolio/dynamic_hcsn_portfolio_20261229/colab_v1/RUN_RECEIPT.json
