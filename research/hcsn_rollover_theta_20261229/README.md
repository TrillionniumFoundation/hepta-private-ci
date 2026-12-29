# HCSN：Rollover 自由边界、theta 记忆与直接读出构造

日期：2026-12-29。目标是把 He–Xiong 的首达／最优停止结构接入有恢复动力学的连续神经元，并审计 theta、parameter field、HIA 和当前 Cell 系统的实际能力。

交付入口：[实际提交清单](GIT_DELIVERY.json)、[远端文件读回](REMOTE_FILE_VERIFICATION.json)、[计算与格式状态](COMPUTE_STATUS_ZH.md)。

**本轮已给出条件明确的 HX→renewal 单元、全局停止充分条件、任意共同输入下的状态收缩与输入增益证明、正谱记忆实现、相反 Call/Risk 极性的独立单元、重复随机发放的精确均值构造、随机卷积误差界、实际 HX 特征的无梯度读出构造、保留原失败数据的独立正则化选择，以及已知目标的解析正权重编译。** 多模态基础能力、任意层权重的直接求解和同质量训练成本优势仍有明确的验证缺口。

## 1. 审计范围与版本

全仓清点固定于 `26b5b860643ba82f8ce475b364257d4a92e355b2`：22,789 个文件条目；声明 UTF-8 后缀与大小范围内 19,777 个路径、18,902 个独立 blob 全部读取并校验 Git 身份。范围外 3,012 个路径完成元数据盘点，其中也有文本文件。主题索引共 3,132 个路径。此覆盖是固定树的清点、读取和索引，专项语义审阅另列，不将字节覆盖称为全仓正确性证明。

完整范围、SHA 与中断恢复记录见 [coverage](coverage/)，专项源码见 [HCSN_AUDITED_SOURCES.json](HCSN_AUDITED_SOURCES.json)。期间持续核对主干增量：可观测 readout API、合并式 QR readout、HIA/PFT R17、typed/mixed Cell 与 Temporal V2 按固定提交记录。后续固定 26686f182825bc04f05d9030b76ac55ed90c1e3a 的 19 个并发提交、195 个路径改动另作增量审阅，补查真实自然文本训练、有限 NDU–HCSN 桥接及 HIA limb Core；随后按各自固定提交补查条件矩 NDU、HIA 预算守卫和 f49b329c 的三配置自然文本记忆探针。c2ac0ba8 对随机外生性前提的并发修正已逐段核对并接受，保留联合外生与扩大滤过条件。初始扫描计数不随增量回写。

## 2. 本轮新增结果

| 项目 | 实际结果 | 完整依据 |
|---|---|---|
| HX 全局最优停止 | 正候选边界及两条现金流充分条件下，证明债券单调、股权全域非负、继续区严格正、停止区为零、停止区不等式、弱接缝与横截条件 | [数学推导](MATHEMATICS_ZH.md) |
| 非自治 renewal | `[0,1]^2` 不变；共同可测输入下收缩率至少 `1/2`；输入增益至多 2；条件梯度与时钟版本 | 同上；[数值核对](renewal_gain_check.json) |
| 实际 HX 特征 | 41 个 profiles 中 28 个满足本充分域、13 个标为域外或数值未决；金融 oracle、160 个矩阵指数/Frechet 对照与 24-token 敏感度通过 | [hx_renewal](../../tools/hcsn/hx_renewal_20261229/) |
| theta 正记忆 | 显式容差和正模式；精确常值输入步；区分原卷积与单位 DC 低通；修订 4 的本地 42 项通过；跨后端负对照修订 5 本地与 Colab 各 42 项通过，原记录保留 | [theta_memory](../../tools/hcsn/theta_memory_20261229/) |
| 实际浮点候选门 | 修复新原型将理想增量当实际候选的误用；大权重舍入与预算反例被拒绝 | [独立审阅](INDEPENDENT_REVIEW_20261229.md) |
| HX 特征 readout | PFT API 接到真实 HX 序列特征；完整概率复演误差约 `3.89e-16`；有限行保护、冲突/满秩拒绝与特征漂移检查 | [hx_readout](../../tools/hcsn/hx_readout_20261229/) |
| 正则化编辑 | 14 个固定候选，257 点验证选择，锁定后 1,024 点新留出；所选 MSE `2.03305e-14`，原无正则 MSE `1.27968e-2` | [实验](../../tools/hcsn/theta_edit_selection_20261229/)；[424 项复核](SELECTION_INDEPENDENT_REVIEW_20261229.md) |
| 相反 Call/Risk 极性 | 独立变体 c→1−c；360 组矩阵指数/Frechet、20-token 十方向总导数及 7 个非法输入检查通过；Colab 独立执行也通过 | [hx_opposed](../../tools/hcsn/hx_opposed_20261229/) |
| 已知目标解析正权重 | 151 个系数严格正、两个离散锚点保留；R1 本地 37/37；身份接口修复 R2 本地及 Colab 各 41/41；固定 2,002 点最大绝对误差约 1.195e-7，理想实数全时间 C0 界尺度约 1.42444e-6 | [实现](../../tools/hcsn/analytic_target_20261229/)；[证明](ANALYTIC_TARGET_POSITIVITY_ZH.md) |
| 随机 renewal lift | 原／相反极性 ODE 是外生输入下二态发放／恢复过程的精确均值；PGF、阶乘矩与方差共 1,195 项核对通过 | [证明](STOCHASTIC_RENEWAL_LIFT_ZH.md)；[原始结果](../../tools/hcsn/stochastic_renewal_20261229/RESULTS.local.v1.json) |
| 正权重 Q48 表示 | 精确整数总质量2^48、151项仍严格正；195项检查通过，实际L1扰动约1.278e-13；Q24负对照有2项归零；signed Q61聚合在i128范围内 | [表示与聚合参考](../../tools/hcsn/positive_weight_q48_20261229/) |
| 分段计数指数风险 | logMGF、tilted-ready与全序列总导数；1550/1550通过，432网格、72个80位子集、5条序列及错误状态拼接反例；原参考失败保留并修复 | [实现](../../tools/hcsn/renewal_risk_20261229/)；[推导](RENEWAL_RISK_PROPAGATION_ZH.md) |
| 随机 theta 记忆 | 由 Itô 等距给出固定时刻 L2 误差，说明同一 Brownian 驱动的模式协方差及无限时域限制 | [推导](STOCHASTIC_MEMORY_BOUND_ZH.md) |
| 长 duration 修复 | 原冻结流可能出现 `0*inf`；改用较慢衰减缩放并屏蔽未选 Taylor 分支；实际 Torch CPU 49/49 项通过 | [实现审计](IMPLEMENTATION_AUDIT_ZH.md)；[源绑定执行包](torch_qualification/) |

20261228 已有的金融 oracle、HAR 七臂训练、相位 continuation、二阶扫描与原 AtomicEditor 修复不计入本轮新增实验。

## 3. 模型身份

金融股权 `E` 满足 value matching / smooth pasting；有限期限首达概率 `F` 与贴现首达量 `G` 使用自己的边界数据。固定金融边界本身不随输入变化，当前实现通过安全距离 `x=log(V/b)` 及其 `E/F/G` 特征传递信息。

已测归一化通道为 `c=E/(E+b)`、`p=G`、`h=F`，状态方程为

\[
\dot a=\tfrac12-(\tfrac12+h)a,\qquad
\dot b_n=\tfrac34\left[\tfrac{3c+9p}{16}+\tfrac14ha-b_n\right].
\]

`b_n` 是神经读出状态，与金融停止边界 `b` 不同。`F` 被选作无量纲神经 rate；有限期限概率与物理瞬时 hazard 分别定义。连续期望计数为 `integral(h*a)`，可以大于 1；对应随机计数的精确 lift 见下文。当前三角系统在常输入下趋于平衡。恢复极性已通过独立 `hx_opposed_20261229` 变体实现：将右侧 c 替换为 1−c，同时对原始 c 返回正确的链式负号。原冻结模型仍保留。新变体保持盒不变、共同输入收缩和增益界；这是明确的新神经方程，不是运动金融边界或生理模型验证。

随机 lift 令 ready 状态以率 h 发放并转为 inactive，以率 1/2 恢复；在确定外生输入下，其 ready、连续读出和计数的期望精确服从上述 ODE。Poisson thinning 保证非爆炸，路径计数被率 1 的提案 Poisson 计数支配；计数不受物理时间的逐路径上界约束。随机输入的条件闭合要求初态与整条输入联合独立于整对发放／恢复噪声，或直接保证扩大滤过下的原补偿性质及可预测性；分别的边际独立不够。本轮进一步实现了外生分段 hazard 下计数指数风险的精确两变量递推；它传递 logMGF 与倾斜 ready，普通物理 ready 的错误拼接在负对照中被识别。一般随机反馈及联合任务 NDU 仍需要扩大状态或另行闭合。

先连接稳定 renewal 与固定正记忆，再在实际冻结特征上构造 readout，可以分别验证数值、状态界、可达性和任务质量。若加入同层反馈、运动边界、硬 reset 或改变 backbone，需要相应的新方程和导数；已知系数 affine scan 与固定特征逆问题各有适用范围。

## 4. 专项报告

- [MATHEMATICS_ZH.md](MATHEMATICS_ZH.md)：全局停止、收缩、条件梯度、时钟与组合增益。
- [IMPLEMENTATION_AUDIT_ZH.md](IMPLEMENTATION_AUDIT_ZH.md)：实际模型、历史 HAR 对照与长期数值修复。
- [THETA_PFT_AUDIT_ZH.md](THETA_PFT_AUDIT_ZH.md)：正记忆、生成元时间变换、状态闭合、PFT 与编辑。
- [THETA_MAIN_DELTA_ZH.md](THETA_MAIN_DELTA_ZH.md)：theta 新主干的正谱和离线历史压缩增量；四个直接依赖 blob 未变。
- [OBSERVABLE_READOUT_REVIEW_ZH.md](OBSERVABLE_READOUT_REVIEW_ZH.md)：固定特征、完整概率、prior 与不可识别自由度。
- [HIA_INTEGRATION_REQUIREMENTS.md](HIA_INTEGRATION_REQUIREMENTS.md)：发布后端、分支 profile、数值域与原生接入。
- [LATEST_PFT_HIA_ADDENDUM_ZH.md](LATEST_PFT_HIA_ADDENDUM_ZH.md)：本次审计期间 PFT/HIA 进展与保留的质量失败。
- [LATEST_CELL_DELTA_ZH.md](LATEST_CELL_DELTA_ZH.md)：当前 typed/mixed owner、角色绑定和量化长期记忆。
- [ANALYTIC_TARGET_POSITIVITY_ZH.md](ANALYTIC_TARGET_POSITIVITY_ZH.md)：目标正谱、一般充分正性域、零时刻导数奇性、全时间 C0 界和保正锚点转移。
- [ANALYTIC_AND_POLARITY_REVIEW_ZH.md](ANALYTIC_AND_POLARITY_REVIEW_ZH.md)：新解析编译与相反极性的独立审阅。
- [LATEST_NDU_DELTA_ZH.md](LATEST_NDU_DELTA_ZH.md)：最新有限非线性控制求解，区分有限最优性和连续条件。
- [LATEST_CELL_V2_DELTA_ZH.md](LATEST_CELL_V2_DELTA_ZH.md)：后续 TemporalTrace V2 的实现与执行范围，旧 V1 审计保留历史身份。
- [STOCHASTIC_RENEWAL_LIFT_ZH.md](STOCHASTIC_RENEWAL_LIFT_ZH.md)：重复随机发放、均值闭合、PGF、Fano 与有限数值核对。
- [STOCHASTIC_MEMORY_BOUND_ZH.md](STOCHASTIC_MEMORY_BOUND_ZH.md)：随机卷积 L2 界、模式相关噪声和长期方差。
- [LATEST_TEXT_HIA_DELTA_ZH.md](LATEST_TEXT_HIA_DELTA_ZH.md)：真实字节训练与解码、363 项 typed-history 回归、HIA 完整数值核与实际验证阻断。
- [LATEST_NDU_BRIDGE_DELTA_ZH.md](LATEST_NDU_BRIDGE_DELTA_ZH.md)：最新有限 NDU 控制接入实际 HCSN 的范围及剩余条件。
- [cloud_analytic_portable](cloud_analytic_portable/)：R2 真实 Colab 41/41、原请求恢复、最终 151 权重身份及跨版本数组比较。
- [LATEST_MOMENT_NDU_DELTA_ZH.md](LATEST_MOMENT_NDU_DELTA_ZH.md)：条件矩风险的单调域、矩误差包络及无界计数限制。
- [RENEWAL_RISK_PROPAGATION_ZH.md](RENEWAL_RISK_PROPAGATION_ZH.md)：外生分段输入的精确指数风险、有序倾斜状态和总导数。
- [INDEPENDENT_RENEWAL_RISK_REVIEW_ZH.md](INDEPENDENT_RENEWAL_RISK_REVIEW_ZH.md)：新增风险算子的独立数学、实现与资格审阅。
- [LATEST_TYPED_UPDATE_DELTA_ZH.md](LATEST_TYPED_UPDATE_DELTA_ZH.md)：同一固定提交的 typed Cell 更新提案准入，独立源码审阅不冒充新增测试执行。
- [LATEST_MEMORY_PROBE_DELTA_ZH.md](LATEST_MEMORY_PROBE_DELTA_ZH.md)：固定f49b329c的三配置真实文本训练、配置绑定前缀探针及质量负结果。
- [LATEST_HIA_BUDGET_GUARD_DELTA_ZH.md](LATEST_HIA_BUDGET_GUARD_DELTA_ZH.md)：283 个唯一案例的原生整数预算守卫、完整调用结果与模块范围。
- [STOCHASTIC_RENEWAL_ENTROPIC_NOTE_ZH.md](STOCHASTIC_RENEWAL_ENTROPIC_NOTE_ZH.md)：常率计数的精确指数风险、均值极限与 Poisson 上界。
- [cloud_three_qualification](cloud_three_qualification/)：首轮实际 Colab，保留两个通过模块和解析 R1 输入身份失败。
- [ci_qualification](ci_qualification/)：原失败 CI、R4 资格源码、可移植负控制修复及后续执行身份。
- [figures](figures/)：三幅数据图的可复现源码及来源；原失败、固定验证选择与解析正权重构造分别保留。

## 5. 资源与执行

原语和推导检查使用本地 CPU，部分冻结原语及 Torch 验证另在 ROG CPU 执行。按用户优先级经 HeptaRuntime 使用 Colab：早期 planning 曾因账户忙拒绝；后续固定 32528c1 的新请求已完成实际 CPU 执行并 collect。其相反极性 360 组和 theta R5 42 项通过，解析 R1 因跨 NumPy 版本重算末位差异被严格输入身份检查拒绝。原始失败和退出状态完整保留，随后 R2 以 SHA 绑定的冻结 151 个数值定义输入身份，正权重及实际锚点门不变。R2 新请求已在同一云端版本实际 41/41 通过并完成 collect/release；两次 RPC 超时通过原请求身份恢复。最后 151 个权重与本地逐位一致，具体数值、网格差异及时间见 [计算状态](COMPUTE_STATUS_ZH.md)。Kaggle readiness 返回访问错误，本轮没有可归属的 GPU 执行结果。

真实 Torch 长 duration 验证已在 Python 3.12.3 / Torch 2.9.1+cpu 环境通过 49 项检查，完整收据见 [torch_qualification](torch_qualification/)。GitHub Actions [CPU 工作流](../../.github/workflows/hcsn-numerics.yml)固定 Torch 2.7.1；首轮 52471737049 的原始四项 Torch 测试、HX 和 readout 通过，theta 三个舍入负控制失败。R5 修复的是负控制的可移植性，生产 memory.py 及准入阈值不变。后续 theta R5、六模块 R1 与最新 R2 工作流已实际完成并成功；最新 R2 artifact 下载后核对 digest 及 18 个输入源码身份，见 [成功 CI 审阅](ci_qualification/SUCCESS_CI_REVIEW_ZH.md)。该六模块运行未包含后续新增 count-risk 算子；八模块扩展已在科学快照 `67d1d8a` 发布，新运行 52490923799 的实际状态见计算记录。CPU 结果不继承为 CUDA、HIA 或 NPU 资格。

## 6. 剩余验收

| 问题 | 完成标准 |
|---|---|
| 动边界／reset 的完整模型 | 对选定边界、噪声和重置定义证明适定性、非爆炸及导数，并检查实际数值误差 |
| 解析核与 theta 的动态任务价值 | 按整条轨迹隔离数据，比较同状态预算的首达预测、长延迟与尾部误差 |
| 同质量训练和推理优势 | 固定 encoder、数据与预算，对 SNN、GRU、Transformer、现代 SSM 及通道消融计入全部成本 |
| 多层直接编辑 | 目标构造、表示变化后的重新观测、顺序保留、容量与新可达轨迹通过独立任务门 |
| 干细胞及普通宿主闭环 | 在已闭合的小文本接线和 typed-history 基础上接入 full-width provider、真实结果观测与学习采用，完成有延迟和恢复的 PRED+MEM 任务 |
| HIA 生产实现 | 指定算术 profile 下的 HX 特殊函数、导数、长期误差、源/映像绑定与各设备实际运行 |

交付按实际推导、源码和执行结果记账。上述剩余事项继续保留，不以已知标量目标的成功、参数分配规模、定时提醒或未执行时长替代。
