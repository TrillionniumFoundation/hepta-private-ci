# Dynamic HCSN portfolio 主线增量只读审计

## 1. 固定范围与结论

审计对象固定为 **`79313411f9a102007b3eabbcbe57c38ea6cd6231`**，比较基线为 **`613d138b3ffeaf1e316ef00050c392cf33efefb9`**。只读 Git 对象核对结果：区间内 9 个提交、51 个变动路径，其中 47 新增、4 修改，没有 Rust 文件或 `codex-rs/` 变动。动态 portfolio 目录包含 28 个文件；本文聚焦该目录及其明确引用的 HCSN 依赖，不把同区间的 analytic/theta 增量混为本实验结果。[固定提交][head]、[比较范围][delta]。

**最新主线已经有真实代码实现的逻辑预算结转、因果晚期分配，以及实际 HCSN 计算图上的分配器训练证据。** 不能再用旧版本的“没有 budget carry 研究实现”概括这个固定 head。`torch_model.py` 将第五份额实际保留为余额，第二阶段使用早期真实 `(boundary, ready)` 状态并按揭示的目标分配余额；最终产物记录 12 次训练全部通过预定门限。[分配与状态传递][torch-rollout]、[最终训练记录][actual-training]。

闭合对象仍是 **四个冻结 renewal 过程、两期、八个终端事件、固定外生 law、固定标量特征质量、entropic 风险目标**。它支持这一有限问题中的全局最优控制归约及实际分配参数学习；不构成自然四模态生成、一般未知 NDU、真实硬件成本控制或七族生产运行时接入。[理论范围][theory-scope]、[root 科学审查][root-review]。

本次未发现推翻上述声明范围的 P0/P1/P2 实现缺陷，也未发现最终动态源码与 Torch 产物哈希不符。下文列明证据独立性、数值资格和接入边界，不能把这些边界扩大成已完成的能力。

**审计方式：** 仅使用 `git show`、`git diff`、`git ls-tree`、源代码阅读，以及 Python 标准库读取 JSON/ZIP、汇总已有数值字段和计算 SHA-256；没有导入或执行项目 Python 模块，没有执行模型、优化、实验或 Rust 测试。所有“通过”均指固定 head 中留存的既有执行结果，本报告不是一次新运行。

原 `validation/NDU_MAIN_INCREMENT.md` 保持不变，继续限定于 `cd7b07de328be75f9cf33b5c9ad877f31026e529` 的 general NDU 增量。其审计前 SHA-256 为 `0699789e471e561c4066057275c89c94ad3f73d2e785681b674fb51129f2f2b6`。本文用于补充最新事实，不追改旧提交上的结论。

## 2. 预算结转与因果输出：实际实现了什么

### 2.1 服务单位与物理状态

`actual_flow` 实际调用固定上游的 `affine_coefficients`，并计算 `b'=db*b+g*a+rb`、`a'=da*a+ra`。它不是用 oracle 的闭式值代替待验证的 Torch flow。该调用冻结 `drive_pre=.825`、`time_pre=0`，将逻辑服务 `s` 映射成 `dt_min=.05s`、`dt_max=.8s`，因而局部时间为 `.425s`。这里显式传入的 `.8` 不应被上游默认配置的 `dt_max=1` 替换。[实际调用][torch-flow]、[上游 affine 算法][upstream-affine]。

在这一 profile，初态 `a=4/9` 是 ready 平衡点，`b(0)=1/4`。理论给出 `b(τ)=91/144−(55/144)exp(−3τ/4)`；归一化服务输出为 `g(x)=(1−exp(−αx))/(1−exp(−α))`，`α=51B/160`。实际实现保留两种状态，而不是仅用归一化 readout 重新初始化下一期。[闭式与尺度][theory-flow]、[实际状态 buffer][torch-state]。

### 2.2 可逐项复核的预算和信息契约

| 契约 | 实际代码与含义 | 边界 |
|---|---|---|
| 早期分配 | `forward()` 对同一个五维 logits 向量做 softmax；前四份为通道服务，第五份为 carry。`early_service=B*shares[:4]`，`carry=B*shares[4]`。[源码][torch-rollout] | 当前是每个固定 profile 的静态早期分配参数，不是读自然输入的策略网络。 |
| 不提前使用目标 | 早期 flow 仅依赖固定初态、服务份额和冻结参数。目标矩阵不进入 `early_service` 或早期状态计算。[源码][torch-rollout] | 目标和 deadline 的 law 已知；这是声明的信息结构，不是对未知 law 的学习。 |
| 晚期因果分配 | `late_service=target*carry`，四行分别表示揭示四种目标后的动作；未命中目标的通道不再获得服务。[源码][torch-rollout] | 实现一次性枚举四种继续分支；因果依赖成立，但没有接入在线消息到达或 Agentd 调度。 |
| 跨期状态连续 | 第二次 `actual_flow` 接收 `early_b[None,:]`、`early_a[None,:]`。[源码][torch-rollout] | 证明和执行限于冻结 rate 的两期组合，不是任意状态反馈 rate 的 exact interval 解。 |
| 预算守恒 | 截止支出是早期服务之和；继续分支支出为早期之和加该行晚期服务。合法 simplex 在实数模型下给出截止支出不超过 `B`、每个继续分支支出等于 `B`。[输出字段][torch-cost] | 预算单位是逻辑时钟服务。最终图资格中继续支出的最大浮点偏差为 `4.440892098500626e-16`，不是硬件预算账本验证。[图结果][actual-graph] |
| 输出与评价 | 四个截止成本与四个继续成本均为固定 one-hot 特征目标的平方误差，概率为 `hazard/4` 与 `(1−hazard)/4`。[oracle 事件构造][oracle-events] | 四个标量通道没有因此成为自然文本、图像、音频、视频 decoder；不同 `B` 使用不同校准尺度，归一化成本不能直接比较跨预算物理效率。[尺度限定][theory-flow] |

因此，这里的 carry 是 **确实参与后续实际 flow 的可用服务余额**，不仅是一个报告字段，也不是 renewal channel 增益的别名。与此同时，CPU 为计算目标而枚举全部八个事件，不等于部署时只支付实际发生分支的 FLOPs；本结果未将逻辑服务换算成 MAC、时延、能量或货币成本。[模型声明][oracle-profile]、[运行前协议][protocol]。

## 3. 理论闭合与 NDU 使用范围

根目标是 `F_eta=log E[exp(eta*C)]/eta`，`eta=0` 时为期望成本，对应风险效用为 `−F_eta`。目标通过八个已知事件精确加权；没有在该实验中求未知一般 driver 的 U/Z，也没有调用旧 general NDU 的有限网格 Bellman/隐式根求解器。两者是不同的研究闭合范围。[目标定义][theory-objective]、[NumPy 风险聚合][oracle-risk]、[Torch 风险聚合][torch-risk]。

理论归约与实现吻合：

1. **晚期动作可解析固定。** 已揭示目标后，给非目标继续服务只会增大其平方误差；目标总份额不超过 1，给目标服务会减小其误差。因此全部余额给目标逐事件最优。此时将 late action 写死为 one-hot 有理论依据，不需要假装有限 softmax 精确到达边界。[命题 1][theory-late]。
2. **早期唯一性来自成本几何。** 对 `0<hazard<1`、`0<α<log 2`，截止成本严格凸，继续成本凸；entropic 目标的 Hessian 是倾斜权下成本 Hessian 的均值加梯度协方差项。置换对称性把唯一最优早期份额归约为四个相等的 `u`，而不是先限制为对称策略再声称所有策略最优。[命题 2][theory-convex]。
3. **标量根给出该信息结构下的动态最优解。** `solve()` 在 `[0,u_D]` 解一阶条件，返回 `[u,u,u,u,1−4u]`；晚期采用上述最优 recourse。理论还排除了独立外部随机化带来的改善。[标量理论][theory-root]、[实际求根][oracle-solve]。

全局结论依赖冻结四过程、单次独立截止、均匀目标揭示、固定质量与服务映射等假设。代码接受 `B∈[.25,2]`、`hazard∈[0,1]`、`eta∈[0,32]`；正 subnormal eta 在求值时明确拒绝。理论中“有限非负 eta”的范围比具体数值接口更广，不能把有限测试覆盖写成所有参数上的机器证明。[参数约束][oracle-profile]、[数值拒绝与稳定分支][oracle-risk]。

严格优于“等待全部信息”和“最佳无目标信息策略”的结论限于内部 hazard；`hazard=0/1` 单独处理。最优无信息基线的成本 `3/4` 来自平方误差下界，并且可达到，不是任意挑选的弱基线。份额最优唯一也不意味着 logits 唯一：五个 logits 有共同平移不变性。[两项基线][theory-baselines]、[边界与比较静态][theory-comparative]、[平移梯度检查][qualify-graph]。

Brent 残差、SLSQP 对照和训练 gap 均为普通浮点数值证据。这里没有产生区间舍入的机器误差证书，也不能沿用旧 general NDU 报告的根残差 budget 或 `2E` 策略界来认证本次 Torch 优化的全部浮点误差。[理论数值范围][theory-scope]。

## 4. 哪些对照独立，哪些只是同实现一致性

| 证据 | 具体实现 | 可支持的判断与限制 |
|---|---|---|
| 实际 flow 对矩阵指数 | 48 个随机初态/服务量；上游 Torch affine 对 `scipy.linalg.expm` 的显式三角生成元。[源码][qualify-flow] | 独立计算路线验证固定局部生成元，不验证完整多层 stem 或自然输入模型。 |
| 实际 flow 的分段组合 | 同一个 `actual_flow` 比较一次服务与拆分服务。[源码][qualify-flow] | 半群数值一致性；这一部分本身不是独立 oracle。 |
| Torch 八事件成本对 NumPy 闭式 | Torch 使用实际状态演化，NumPy 使用独立 `expm1` 闭式和事件构造。[图资格][qualify-graph]、[闭式实现][oracle-events] | 实现路线不同，但共同采用同一理论模型与常数，不构成独立的自然任务有效性证明。 |
| 早期/晚期/blind 独立优化 | `qualify_oracle.py` 另写 `gain`、`risk`、事件目标；SLSQP 分别优化四维早期、四维晚期、八维无信息动作。[独立目标][qualify-independent]、[早期优化][qualify-early]、[晚期与 blind][qualify-late] | 没有把 Brent 解直接代入同一目标函数充当独立优化；但仍是共享科学假设的浮点交叉验证，SLSQP 成功不是全局证明。 |
| 标量一阶/二阶导数 | 对另写的 `reference_early` 做五点差分，与 `scalar_terms` 比较。[导数检查][qualify-derivatives] | 有独立目标代码作为参考。 |
| `du/deta`、`du/dhazard` | 对 `solve(Profile(...))` 的输出再做五点差分，与隐函数公式比较。[导数检查][qualify-derivatives] | 差分仍调用同一个 Brent/`solve` 实现，属于隐式导数一致性，不能将整组导数检查都称为独立求解器验证。 |
| 72 个 oracle profile 与两个边界 | 直接调用同一 `solve`，检查 gain、曲率、根残差和边界。[grid 构造][qualify-grid] | 是参数覆盖与内部一致性，不是额外 74 个独立 oracle。 |
| 五个 logits 的实际 autograd | 15 个 profile，全部五个坐标；对独立 NumPy 闭式风险目标作五点差分。[图资格][qualify-graph] | 验证分配器路径导数，不覆盖学习事件 law、截止概率或停止边界时新增的 law/边界导数。 |

固定 ROG oracle 产物记录：72 个 grid、24 个独立早期优化、12 个晚期、4 个 blind、9 个导数 profile、2 个边界均通过。早期目标差最大绝对值 `7.394085344003543e-14`，份额差 `1.1423197814053321e-7`；二阶导数最大差 `5.5675890564543806e-8`。这些是既有 JSON 字段的汇总，未在本次审计重算目标或优化。[ROG oracle 产物][rog-oracle]。

## 5. 梯度资格与实际训练：均有证据，不能互相替代

### 5.1 最终 Colab 结果

最终 `ACTUAL_HCSN_QUALIFICATION.json` 报告 `passed=true`；环境为 Python `3.13.18`、NumPy `2.4.6`、SciPy `1.16.3`、Torch `2.14.1+cpu`、CPU、float64。提供者也记录请求 CPU、实际 accelerator 为 `NONE`。不能将这次 Colab 执行写成 GPU 加速资格。[环境与协议][actual]、[公开执行回执][public-receipt]。

| 检查组 | 既有执行规模 | 从最终产物汇总的结果 |
|---|---|---|
| 实际 affine flow | 48 例 | 矩阵指数最大误差 `1.1102230246251565e-16`；组合最大误差 `2.220446049250313e-16`；通过。 |
| 实际图与梯度 | 15 个 profile，覆盖 `B=.25,1,2`，包含 `eta=1e-12,1e-8` | 事件成本最大误差 `3.608224830031759e-15`；梯度最大误差 `1.717154196612114e-12`；全部通过。 |
| 实际分配器训练 | 4 个 profile × 3 个固定 seed，共 12 次 | 全部通过；最大 root gap `1.3655743202889425e-14`；最大份额差 `1.0814760748045771e-7`；末梯度最大值 `3.1139389633418325e-8`；所有物理 buffer 保持不变。 |

数据分别来自 [flow 结果][actual-flow]、[graph 结果][actual-graph]、[training 结果][actual-training]；`ROOT_SCIENTIFIC_REVIEW.json` 的汇总与这些原始字段一致。[root 汇总][root-review]。

### 5.2 实际训练的归因范围

`train_case()` 从独立种子的随机 logits 初始化，只允许名为 `logits` 的一个五元素可训练张量，保存物理 buffers。每次实际执行 300 次 Adam 更新，再调用 L-BFGS（最多 80 迭代/100 次评价）；结果保存中间轨迹、闭包评价、初末损失与最终份额。最终记录中的 L-BFGS 闭包评价次数为 1–17，不能将最大许可次数写成每次实际迭代数。[训练实现][qualify-training]、[最终训练记录][actual-training]。

训练损失是实际 Torch flow 的完整八事件目标；训练循环没有调用 `solve()`。oracle 最优值在优化结束后才用于评估 gap 与份额误差，因此结果并非用 oracle 标签初始化或直接复制最优分配。早期训练不观测每个事件的目标/截止，但离线损失依法枚举后续事件；这是固定外生 law 下的全期望路径导数。[优化后评价][qualify-after-training]、[运行前协议][protocol]。

四个训练 profile 均为 `B=1`；下表给出每组三次执行所接近的 oracle 值。三次训练均在上表 gap 范围内，不是挑选一个成功 seed：

| hazard | eta | 动态最优成本（约） | 等待全部信息成本（约） | 最佳无信息成本 | 最优 carry 份额（约） |
|---:|---:|---:|---:|---:|---:|
| 0.1 | 0 | 0.098656822339 | 0.100000000000 | 0.75 | 0.954105464828 |
| 0.1 | 2 | 0.219808481721 | 0.247014354022 | 0.75 | 0.797520028878 |
| 0.25 | 2 | 0.400313181828 | 0.477229296397 | 0.75 | 0.644817278802 |
| 0.5 | 8 | 0.676515650351 | 0.913398528227 | 0.75 | 0.242785352996 |

来源为四组的最终训练记录及其内嵌 oracle：[第一组][training-p1]、[第二组][training-p2]、[第三组][training-p3]、[第四组][training-p4]。每次还用实际 flow 运行等待基线和最佳无信息基线，而不只读取 NumPy 基线数字。[实际基线代码][qualify-after-training]。

据此可以承认 **固定任务中五个分配 logits 的实际学习已发生并达到数值 oracle 邻域**。不能扩展成训练了 HCSN body、readout、初态、自然 encoder/decoder、事件 law、在线记忆或通用学习算法。训练也没有证明 Adam/L-BFGS 对任意初始化或任意大网络都收敛；全局解的数学依据仍是第 3 节的有限问题归约。[参数与范围][qualify-run]。

## 6. 源、产物和执行回执对应

### 6.1 最终动态源与上游依赖

以下 SHA-256 均由固定 Git blob 重新计算，并与 `SOURCE_FREEZE.json`、执行回执、最终结果及公开 ZIP 内对应源逐字核对一致：

| 源 | SHA-256 |
|---|---|
| `oracle.py` | `54896932d5d0e26a206adfeed3c0fb03e2c1ee069914ed514015e6be79ca0161` |
| `qualify_oracle.py` | `1d6199942d2812e60582982a91cbab48fceb280cde46819ca07dfc440e3ce11d` |
| `torch_model.py` | `2f0d4436ddca603f15f3368ee4c0fef25e425cabab7ce44cbde47ab9ed5d4eaf` |
| `qualify_torch.py` | `a8cd368ed32ed207202d92a358666e7a80ba7e56650fa1956d358503d8a91008` |
| `tools/hcsn/direct_stem_20261227/upstream/model.py` | `3e9df1af745713b8f974836a91a2ef3c7a95ead66229235cc796e9143de1b8e3` |
| `tools/hcsn/direct_stem_20261227/upstream/config.py` | `82686f883b18754989cf09ed63f972168576a2bf2967073e4793eeb0f4da909e` |

上游 `model.py` 的最终身份对应记录的 `1466940fc26191200410096cf40a2a9f9c02e963` 数值稳定性修订；loader 在导入前检查两项依赖 SHA。不要仅凭理论文档中的“原始实现”旧链接认定这次执行用了旧 model。[冻结表][freeze]、[依赖修订][dependency]、[loader 检查][torch-loader]。

### 6.2 已完成的产物交叉核验

- `ARTIFACT_MANIFEST.json` 的 **27 个条目**全部与 `79313411…` 中的字节数、SHA-256 相符；manifest 自身单列，不算入这 27 项。[manifest][manifest]。
- `PUBLIC_RESULTS.zip` 为 **39,507 字节**，SHA-256 为 `032b9a998f72b8b8f341030febb8297d60e86632a2c767ed1b7adb7263f12ba8`，与公共回执和 bundle 回执相符。[ZIP][public-zip]、[公共回执][public-receipt]。
- ZIP 含 **19 个条目**：8 个冻结科学源、6 个步骤日志、1 个 long-duration driver、3 个结果 JSON、1 个 run receipt。8 个源全部与冻结表匹配；其余 11 个条目全部与仓库展开版本逐字一致。
- 最终动态结果为 **64,644 字节**，SHA-256 为 `b22efae2d2df0be350c9009bb06bece12b396bd03ab36ece9966a9a670431f23`，与 root 审查和 manifest 相符；最终结果内四个动态源 SHA 与本次审计源完全一致。[最终结果][actual]、[root 审查][root-review]。
- `PRE_RUN_PROTOCOL.md`、`DEPENDENCY_REVISION.json` 与冻结表记录的 SHA 相符；两项 provider 日志及六项步骤日志均与各自回执 SHA 相符。`BUNDLE_RECEIPT` 去掉新增的 `artifacts` 字段后与 `RUN_RECEIPT` 内容一致。[冻结表][freeze]、[bundle 回执][bundle-receipt]、[run 回执][run-receipt]。

两个附属 affine 资格源在固定 Git tree 中没有同名展开路径，但 **确实保存在公开 ZIP**，不可误报为源码遗失：

| ZIP 内路径（前缀 `source/science_repo/`） | SHA-256 |
|---|---|
| `research/ndu_portfolio_continuation_20261229/natural_inputs/text_models.py` | `a2f3f7593ef6db19eb5e5da38350c163e1d6111eb28fdd8ff3ddebe044b5d699` |
| `research/ndu_portfolio_continuation_20261229/natural_inputs/qualify_affine_precision.py` | `00f83c1fef9932d1070b0f482f2227a9ee8c44306d0475356d6058857d5ee47f` |

它们与冻结表中的字节数和 SHA 完全相符。需要复查这两项时应使用上述 ZIP 条目，不能构造不存在的 GitHub 源路径。[冻结表中的两项][freeze-aux]、[公开源归档][public-zip]。

原始执行输入 bundle 的 `9861b3d5f6784d8448ca756b1ad718feebc02aadf6ccf2de53af7479cc9acc80`（42,958 字节）在 freeze、run、bundle、公共执行回执中一致；本次没有取得该原始打包文件的独立副本，故这一项是**回执之间的一致性核对**，不是对原始输入包或完整 transport/supervisor 字节的重新哈希。公开八项科学源和结果归档的哈希则已实际重算。[执行包与 transport 身份][freeze-bundle]。

### 6.3 不同执行批次必须保留区别

早期本地 oracle 结果只登记 `oracle.py`、`qualify_oracle.py`。ROG oracle 结果登记了目录中的四个 Python 文件，但其中 `torch_model.py` 为旧 loader SHA `608fb3c43445d0d66d9472b9dc537b6616d444603f8a9ac7297a94ea1d055578`，不是最终 `2f0d4436…`。[本地结果][local-oracle]、[ROG 结果][rog-oracle]。

这不使闭式 oracle 结果失效：`qualify_oracle.py` 不导入 Torch loader；两个实际执行的 oracle 源与最终源相同。`DEPENDENCY_REVISION.json` 保存了旧 loader 全文，本次复算旧文哈希吻合，且将其中旧 upstream model SHA 替换为新 SHA 后，字节恰好等于最终 loader。该记录同时明确旧 Torch 执行尚未尝试。**ROG oracle 结果仍不能充当最终 Torch 图或训练的执行证据**；后两者应引用最终 Colab 产物。[依赖修订记录][dependency]、[oracle import 与实现][qualify-independent]、[最终 Torch 结果][actual]。

公共执行回执中的 `scientific_artifact_review_pending=true` 是 provider 收集阶段保留字段；它只报告 compute 成功和产物收集。后来科学层面的接受依据另见 `ROOT_SCIENTIFIC_REVIEW.json` 及原始资格 JSON，不应仅凭 `compute_succeeded=true` 宣布模型资格完成，也不应因旧 pending 字段忽略已保存的 root 科学审查。[公共回执][public-receipt]、[root 科学审查][root-review]。

### 6.4 附带 affine 资格的准确范围

这次归档也保留同一 `3e9df1af…` 上游源的实际 affine 数值执行：默认/小 dt 各覆盖 F64、F32，共四组，每组 34,830 点；另有 `dt=10000` 的 F64、F32 两组，每组 34,830 点，结果均 `passed=true`。它们比旧“只有静态翻译、尚未执行 Torch”的记录更新，但属于本次保留的 CPU 资格，不替代旧 HIA profile 的独立硬件/任务验收。[常规与小 dt 结果][affine-precision]、[长时结果][affine-long]。

两份结果明确将 `exact_real_semigroup_claim`、`universal_floating_point_proof` 设为 false。浮点网格、近零分支余项样点、长期稳定性检查不能写成所有浮点输入或整个堆叠网络的统一收缩证明；也不能把附属 affine 网格数量加到 12 次分配器训练数量中。[长时 driver][long-driver]、[root 数学范围][root-review]。

## 7. 七族 / HCSN stem 进度应如何更新

| 方向 | 本增量已支持的事实 | 尚未由本增量闭合 |
|---|---|---|
| CTRL 研究控制 | 有明确余额状态、一次跨期 carry、揭示后因果 recourse、有限事件 entropic 目标和全局最优归约，并在实际 flow 上优化。 | 多期/未知 law/一般 NDU，真实成本观测与预算执行，Agentd operation owner 接入。 |
| ACT 输出分配 | 服务分配确实改变实际 HCSN 状态及固定 readout，动态策略优于两项有理论依据的基线。 | 自然媒体 decoder、对外输出工具和真实质量指标。 |
| LEARN 研究训练 | 12 次真实分配器训练，物理参数、初态和 readout 冻结，oracle 只用于训练后评价。 | 通用训练算法、body/head 学习、在线 credit、proposal/commit/journal 与学习准入的端到端生产闭环。 |
| PERC / MEM / PRED / VERIFY 接入 | 该实验提供可复查的固定任务、内部状态与数值资格材料。 | 没有因这 51 个非 Rust 变动就新增自然感知、检索记忆、学习预测或运行时 verifier kernel；carry 也不能直接记作 MEM 产品能力。 |

建议后续总表采用的准确表述是：**“固定四过程的动态 HCSN portfolio 已实现逻辑预算结转和后续信息驱动的输出分配；已有源绑定的实际 CPU Torch 梯度资格及 12 次分配器训练结果，在声明的两期八事件 entropic 模型中达到已知全局解的数值邻域。一般 NDU、自然多模态与七族生产接入仍需各自证据。”** 本结论不改变已冻结的 typed Rust 或 E 阶段源码与测试身份。

## 固定源索引

下列链接均固定到审计 head；行锚点用于定位具体实现或证据，不指向会继续移动的分支。

[head]: https://github.com/TrillionniumFoundation/hepta-private-ci/commit/79313411f9a102007b3eabbcbe57c38ea6cd6231
[delta]: https://github.com/TrillionniumFoundation/hepta-private-ci/compare/613d138b3ffeaf1e316ef00050c392cf33efefb9...79313411f9a102007b3eabbcbe57c38ea6cd6231
[oracle-profile]: https://github.com/TrillionniumFoundation/hepta-private-ci/blob/79313411f9a102007b3eabbcbe57c38ea6cd6231/experiments/multimodal_output_portfolio/dynamic_hcsn_portfolio_20261229/oracle.py#L1
[oracle-risk]: https://github.com/TrillionniumFoundation/hepta-private-ci/blob/79313411f9a102007b3eabbcbe57c38ea6cd6231/experiments/multimodal_output_portfolio/dynamic_hcsn_portfolio_20261229/oracle.py#L49
[oracle-events]: https://github.com/TrillionniumFoundation/hepta-private-ci/blob/79313411f9a102007b3eabbcbe57c38ea6cd6231/experiments/multimodal_output_portfolio/dynamic_hcsn_portfolio_20261229/oracle.py#L75
[oracle-solve]: https://github.com/TrillionniumFoundation/hepta-private-ci/blob/79313411f9a102007b3eabbcbe57c38ea6cd6231/experiments/multimodal_output_portfolio/dynamic_hcsn_portfolio_20261229/oracle.py#L140
[torch-loader]: https://github.com/TrillionniumFoundation/hepta-private-ci/blob/79313411f9a102007b3eabbcbe57c38ea6cd6231/experiments/multimodal_output_portfolio/dynamic_hcsn_portfolio_20261229/torch_model.py#L12
[torch-flow]: https://github.com/TrillionniumFoundation/hepta-private-ci/blob/79313411f9a102007b3eabbcbe57c38ea6cd6231/experiments/multimodal_output_portfolio/dynamic_hcsn_portfolio_20261229/torch_model.py#L38
[torch-state]: https://github.com/TrillionniumFoundation/hepta-private-ci/blob/79313411f9a102007b3eabbcbe57c38ea6cd6231/experiments/multimodal_output_portfolio/dynamic_hcsn_portfolio_20261229/torch_model.py#L47
[torch-rollout]: https://github.com/TrillionniumFoundation/hepta-private-ci/blob/79313411f9a102007b3eabbcbe57c38ea6cd6231/experiments/multimodal_output_portfolio/dynamic_hcsn_portfolio_20261229/torch_model.py#L61
[torch-risk]: https://github.com/TrillionniumFoundation/hepta-private-ci/blob/79313411f9a102007b3eabbcbe57c38ea6cd6231/experiments/multimodal_output_portfolio/dynamic_hcsn_portfolio_20261229/torch_model.py#L78
[torch-cost]: https://github.com/TrillionniumFoundation/hepta-private-ci/blob/79313411f9a102007b3eabbcbe57c38ea6cd6231/experiments/multimodal_output_portfolio/dynamic_hcsn_portfolio_20261229/torch_model.py#L97
[upstream-affine]: https://github.com/TrillionniumFoundation/hepta-private-ci/blob/79313411f9a102007b3eabbcbe57c38ea6cd6231/tools/hcsn/direct_stem_20261227/upstream/model.py#L49
[theory-flow]: https://github.com/TrillionniumFoundation/hepta-private-ci/blob/79313411f9a102007b3eabbcbe57c38ea6cd6231/experiments/multimodal_output_portfolio/dynamic_hcsn_portfolio_20261229/THEORY_ZH.md#L7
[theory-objective]: https://github.com/TrillionniumFoundation/hepta-private-ci/blob/79313411f9a102007b3eabbcbe57c38ea6cd6231/experiments/multimodal_output_portfolio/dynamic_hcsn_portfolio_20261229/THEORY_ZH.md#L22
[theory-late]: https://github.com/TrillionniumFoundation/hepta-private-ci/blob/79313411f9a102007b3eabbcbe57c38ea6cd6231/experiments/multimodal_output_portfolio/dynamic_hcsn_portfolio_20261229/THEORY_ZH.md#L38
[theory-convex]: https://github.com/TrillionniumFoundation/hepta-private-ci/blob/79313411f9a102007b3eabbcbe57c38ea6cd6231/experiments/multimodal_output_portfolio/dynamic_hcsn_portfolio_20261229/THEORY_ZH.md#L53
[theory-root]: https://github.com/TrillionniumFoundation/hepta-private-ci/blob/79313411f9a102007b3eabbcbe57c38ea6cd6231/experiments/multimodal_output_portfolio/dynamic_hcsn_portfolio_20261229/THEORY_ZH.md#L69
[theory-baselines]: https://github.com/TrillionniumFoundation/hepta-private-ci/blob/79313411f9a102007b3eabbcbe57c38ea6cd6231/experiments/multimodal_output_portfolio/dynamic_hcsn_portfolio_20261229/THEORY_ZH.md#L105
[theory-comparative]: https://github.com/TrillionniumFoundation/hepta-private-ci/blob/79313411f9a102007b3eabbcbe57c38ea6cd6231/experiments/multimodal_output_portfolio/dynamic_hcsn_portfolio_20261229/THEORY_ZH.md#L125
[theory-scope]: https://github.com/TrillionniumFoundation/hepta-private-ci/blob/79313411f9a102007b3eabbcbe57c38ea6cd6231/experiments/multimodal_output_portfolio/dynamic_hcsn_portfolio_20261229/THEORY_ZH.md#L138
[protocol]: https://github.com/TrillionniumFoundation/hepta-private-ci/blob/79313411f9a102007b3eabbcbe57c38ea6cd6231/experiments/multimodal_output_portfolio/dynamic_hcsn_portfolio_20261229/PRE_RUN_PROTOCOL.md#L1
[qualify-flow]: https://github.com/TrillionniumFoundation/hepta-private-ci/blob/79313411f9a102007b3eabbcbe57c38ea6cd6231/experiments/multimodal_output_portfolio/dynamic_hcsn_portfolio_20261229/qualify_torch.py#L29
[qualify-graph]: https://github.com/TrillionniumFoundation/hepta-private-ci/blob/79313411f9a102007b3eabbcbe57c38ea6cd6231/experiments/multimodal_output_portfolio/dynamic_hcsn_portfolio_20261229/qualify_torch.py#L51
[qualify-training]: https://github.com/TrillionniumFoundation/hepta-private-ci/blob/79313411f9a102007b3eabbcbe57c38ea6cd6231/experiments/multimodal_output_portfolio/dynamic_hcsn_portfolio_20261229/qualify_torch.py#L93
[qualify-after-training]: https://github.com/TrillionniumFoundation/hepta-private-ci/blob/79313411f9a102007b3eabbcbe57c38ea6cd6231/experiments/multimodal_output_portfolio/dynamic_hcsn_portfolio_20261229/qualify_torch.py#L129
[qualify-run]: https://github.com/TrillionniumFoundation/hepta-private-ci/blob/79313411f9a102007b3eabbcbe57c38ea6cd6231/experiments/multimodal_output_portfolio/dynamic_hcsn_portfolio_20261229/qualify_torch.py#L171
[qualify-independent]: https://github.com/TrillionniumFoundation/hepta-private-ci/blob/79313411f9a102007b3eabbcbe57c38ea6cd6231/experiments/multimodal_output_portfolio/dynamic_hcsn_portfolio_20261229/qualify_oracle.py#L1
[qualify-early]: https://github.com/TrillionniumFoundation/hepta-private-ci/blob/79313411f9a102007b3eabbcbe57c38ea6cd6231/experiments/multimodal_output_portfolio/dynamic_hcsn_portfolio_20261229/qualify_oracle.py#L49
[qualify-late]: https://github.com/TrillionniumFoundation/hepta-private-ci/blob/79313411f9a102007b3eabbcbe57c38ea6cd6231/experiments/multimodal_output_portfolio/dynamic_hcsn_portfolio_20261229/qualify_oracle.py#L74
[qualify-derivatives]: https://github.com/TrillionniumFoundation/hepta-private-ci/blob/79313411f9a102007b3eabbcbe57c38ea6cd6231/experiments/multimodal_output_portfolio/dynamic_hcsn_portfolio_20261229/qualify_oracle.py#L120
[qualify-grid]: https://github.com/TrillionniumFoundation/hepta-private-ci/blob/79313411f9a102007b3eabbcbe57c38ea6cd6231/experiments/multimodal_output_portfolio/dynamic_hcsn_portfolio_20261229/qualify_oracle.py#L150
[root-review]: https://github.com/TrillionniumFoundation/hepta-private-ci/blob/79313411f9a102007b3eabbcbe57c38ea6cd6231/experiments/multimodal_output_portfolio/dynamic_hcsn_portfolio_20261229/ROOT_SCIENTIFIC_REVIEW.json#L1
[local-oracle]: https://github.com/TrillionniumFoundation/hepta-private-ci/blob/79313411f9a102007b3eabbcbe57c38ea6cd6231/experiments/multimodal_output_portfolio/dynamic_hcsn_portfolio_20261229/ORACLE_QUALIFICATION_LOCAL_V1.json#L1
[rog-oracle]: https://github.com/TrillionniumFoundation/hepta-private-ci/blob/79313411f9a102007b3eabbcbe57c38ea6cd6231/experiments/multimodal_output_portfolio/dynamic_hcsn_portfolio_20261229/results_oracle_rog_v1/ORACLE_QUALIFICATION.json#L1
[dependency]: https://github.com/TrillionniumFoundation/hepta-private-ci/blob/79313411f9a102007b3eabbcbe57c38ea6cd6231/experiments/multimodal_output_portfolio/dynamic_hcsn_portfolio_20261229/DEPENDENCY_REVISION.json#L1
[freeze]: https://github.com/TrillionniumFoundation/hepta-private-ci/blob/79313411f9a102007b3eabbcbe57c38ea6cd6231/experiments/multimodal_output_portfolio/dynamic_hcsn_portfolio_20261229/colab_v1/SOURCE_FREEZE.json#L1
[freeze-aux]: https://github.com/TrillionniumFoundation/hepta-private-ci/blob/79313411f9a102007b3eabbcbe57c38ea6cd6231/experiments/multimodal_output_portfolio/dynamic_hcsn_portfolio_20261229/colab_v1/SOURCE_FREEZE.json#L24
[freeze-bundle]: https://github.com/TrillionniumFoundation/hepta-private-ci/blob/79313411f9a102007b3eabbcbe57c38ea6cd6231/experiments/multimodal_output_portfolio/dynamic_hcsn_portfolio_20261229/colab_v1/SOURCE_FREEZE.json#L45
[public-receipt]: https://github.com/TrillionniumFoundation/hepta-private-ci/blob/79313411f9a102007b3eabbcbe57c38ea6cd6231/experiments/multimodal_output_portfolio/dynamic_hcsn_portfolio_20261229/colab_v1/PUBLIC_EXECUTION_RECEIPT.json#L1
[bundle-receipt]: https://github.com/TrillionniumFoundation/hepta-private-ci/blob/79313411f9a102007b3eabbcbe57c38ea6cd6231/experiments/multimodal_output_portfolio/dynamic_hcsn_portfolio_20261229/colab_v1/BUNDLE_RECEIPT.json#L1
[run-receipt]: https://github.com/TrillionniumFoundation/hepta-private-ci/blob/79313411f9a102007b3eabbcbe57c38ea6cd6231/experiments/multimodal_output_portfolio/dynamic_hcsn_portfolio_20261229/colab_v1/RUN_RECEIPT.json#L1
[manifest]: https://github.com/TrillionniumFoundation/hepta-private-ci/blob/79313411f9a102007b3eabbcbe57c38ea6cd6231/experiments/multimodal_output_portfolio/dynamic_hcsn_portfolio_20261229/ARTIFACT_MANIFEST.json#L1
[public-zip]: https://github.com/TrillionniumFoundation/hepta-private-ci/blob/79313411f9a102007b3eabbcbe57c38ea6cd6231/experiments/multimodal_output_portfolio/dynamic_hcsn_portfolio_20261229/colab_v1/PUBLIC_RESULTS.zip
[actual]: https://github.com/TrillionniumFoundation/hepta-private-ci/blob/79313411f9a102007b3eabbcbe57c38ea6cd6231/experiments/multimodal_output_portfolio/dynamic_hcsn_portfolio_20261229/colab_v1/results/dynamic_results/ACTUAL_HCSN_QUALIFICATION.json#L1
[actual-flow]: https://github.com/TrillionniumFoundation/hepta-private-ci/blob/79313411f9a102007b3eabbcbe57c38ea6cd6231/experiments/multimodal_output_portfolio/dynamic_hcsn_portfolio_20261229/colab_v1/results/dynamic_results/ACTUAL_HCSN_QUALIFICATION.json#L45
[actual-graph]: https://github.com/TrillionniumFoundation/hepta-private-ci/blob/79313411f9a102007b3eabbcbe57c38ea6cd6231/experiments/multimodal_output_portfolio/dynamic_hcsn_portfolio_20261229/colab_v1/results/dynamic_results/ACTUAL_HCSN_QUALIFICATION.json#L52
[actual-training]: https://github.com/TrillionniumFoundation/hepta-private-ci/blob/79313411f9a102007b3eabbcbe57c38ea6cd6231/experiments/multimodal_output_portfolio/dynamic_hcsn_portfolio_20261229/colab_v1/results/dynamic_results/ACTUAL_HCSN_QUALIFICATION.json#L294
[training-p1]: https://github.com/TrillionniumFoundation/hepta-private-ci/blob/79313411f9a102007b3eabbcbe57c38ea6cd6231/experiments/multimodal_output_portfolio/dynamic_hcsn_portfolio_20261229/colab_v1/results/dynamic_results/ACTUAL_HCSN_QUALIFICATION.json#L295
[training-p2]: https://github.com/TrillionniumFoundation/hepta-private-ci/blob/79313411f9a102007b3eabbcbe57c38ea6cd6231/experiments/multimodal_output_portfolio/dynamic_hcsn_portfolio_20261229/colab_v1/results/dynamic_results/ACTUAL_HCSN_QUALIFICATION.json#L810
[training-p3]: https://github.com/TrillionniumFoundation/hepta-private-ci/blob/79313411f9a102007b3eabbcbe57c38ea6cd6231/experiments/multimodal_output_portfolio/dynamic_hcsn_portfolio_20261229/colab_v1/results/dynamic_results/ACTUAL_HCSN_QUALIFICATION.json#L1302
[training-p4]: https://github.com/TrillionniumFoundation/hepta-private-ci/blob/79313411f9a102007b3eabbcbe57c38ea6cd6231/experiments/multimodal_output_portfolio/dynamic_hcsn_portfolio_20261229/colab_v1/results/dynamic_results/ACTUAL_HCSN_QUALIFICATION.json#L1773
[affine-precision]: https://github.com/TrillionniumFoundation/hepta-private-ci/blob/79313411f9a102007b3eabbcbe57c38ea6cd6231/experiments/multimodal_output_portfolio/dynamic_hcsn_portfolio_20261229/colab_v1/results/AFFINE_PRECISION.json#L1
[affine-long]: https://github.com/TrillionniumFoundation/hepta-private-ci/blob/79313411f9a102007b3eabbcbe57c38ea6cd6231/experiments/multimodal_output_portfolio/dynamic_hcsn_portfolio_20261229/colab_v1/results/AFFINE_LONG_DURATION.json#L1
[long-driver]: https://github.com/TrillionniumFoundation/hepta-private-ci/blob/79313411f9a102007b3eabbcbe57c38ea6cd6231/experiments/multimodal_output_portfolio/dynamic_hcsn_portfolio_20261229/colab_v1/transport/long_duration_driver.py#L1
