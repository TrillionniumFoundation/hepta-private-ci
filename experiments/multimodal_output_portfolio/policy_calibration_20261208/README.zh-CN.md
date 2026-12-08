# NDU 条件分布拟合、递归信息层次与有限组合校准

这组独立研究补上“encoder → Hepta 条件生成过程 → NDU 输出组合”方案的训练目标问题。它只包含数学推导、有限精确参考实现、只读源码审阅和实际运行的 Fraction 算术检查。没有新增神经前向、梯度、优化器更新、模型数据集或性能结论；已封存的 7935 bridge、7a3 temporal 和 acb4 action-CV 科学源均未修改。

本目录保留工作区的相对路径，原文、原代码、原回执与格式后副本均可逐 SHA 核对。这是数学研究包，不是任何新神经实验的资格回执。

## 主要结论

**固定 observer payoff 不依赖声明概率分布时，最大 NDU 可以选择最优单个输出，不能据此识别完整目标分布。** 对固定输入，令目标观察 Y 的条件律为 q、生成输出的律为 p，并声明正值终端效用 G。若给定可见输入后生成噪声与目标观察独立，则单层 harmonic 逆值为

\[
W(p)=\sum_z p_z\,E_{Y\sim q}[1/G(z,Y)].
\]

这个目标对 p 线性。没有额外约束时，其最小值由最佳输出上的分布达到。结论限于上述固定 observer；不是“任何 NDU 都无法做 proper fitting”。

**NDU 可以明确承载 proper 目标。** 例如报告分布 p 并在之后观察 Y，定义 \(G(p,Y)=1/(c-\log p_Y)\)，则 \(E[1/G]=c+\operatorname{CE}(q,p)\)。在所声明的支持、正值域和可行分布类内，最优报告为 q。有限粒子的 proper kernel U-statistic 也可在正确的一层逆期望中给出 MMD² excess risk。概率支持、正下界以及不可预见的 Y 都是合同的一部分。

**非线性递归不能随意包在 proper score 外面。** 正确条件风险必须先在报告可见的信息层计算，再经过保持顺序的聚合；报告不应改变被冻结的观察与转移 law。若先按结果非线性变换，或者先根据生成粒子构造条件值再嵌套，新的最优报告可能改变。即使 conditional oracle 精确、生成粒子独立、终端 utility 处处为正，也不能自动避免这种改变。

**输出分布校准必须覆盖实际交付 law。** 只约束某个 decoder 的报告 p，不会自动约束由 action policy π、预算、STOP 和选择过程诱导的最终交付分布。输入 population μ、生成分布 p、控制政策 π 和目标观察 filtration 在本研究中分开定义。

**固定有限 whole-policy 家族可以形成一个明确的凸校准子问题。** 在根时刻抽完整政策编号、随后执行它；固定正值 payoff 与真实路径律时，根单层 harmonic 目标等价于最小化 \(m^\top w\)。若最终输出律为 \(Pw\)，则 MMD 校准约束 \((Pw-q)^\top K(Pw-q)\le\epsilon\)、simplex 和线性资源约束给出凸 QCQP。参考实现提供精确有理数可行性、KKT、残差下界、baseline 修复与已声明统一误差条件下的性能 gap 证书。这不是一般 nested NDU 或共享神经参数 θ 的凸优化定理。

## 文稿和证据

| 文稿 | 覆盖的结论 | 已实际执行的数学检查 |
|---|---|---|
| [固定 observer 与分布识别](research/portfolio_control_v5/FIXED_OBSERVER_DISTRIBUTION_IDENTIFIABILITY.zh-CN.md) | 模式选择反例、proper log/kernel 正面构造、forward-KL Gibbs 解与改变后的目标、递归正则位置 | 441 log 恒等式、162 sampler laws、1944 有序粒子/目标事件、46 Gibbs 恒等式；另有不导入作者代码的 root 独审 |
| [递归 properness 与校准](research/portfolio_control_v5/RECURSIVE_PROPERNESS_AND_CALIBRATION.zh-CN.md) | 信息层次的充分条件、结果层非线性反例、生成粒子层反例、target 依赖折现、基准校准证书 | root 以独立 binomial/二次重建与完成平方核验主要反例、27 tower 与 441 风险差恒等式 |
| [当前 harmonic 参数的反例](research/portfolio_control_v5/RECURSIVE_PROPERNESS_CURRENT_PROFILE_WITNESS.zh-CN.md) | 使用 \(i=1/4,\beta=3/4,G\in[1,2]\) 仍可改变 truthful 报告的精确例子 | 唯一最优 \(p^*=87/118\)，精确枚举/完成平方；root 独立重算 |
| [两个参数族](research/portfolio_control_v5/RECURSIVE_PROPERNESS_TWO_PARAMETER_FAMILIES.zh-CN.md) | 结果层的局部 mode 偏移；生成粒子层严格向 1/2 偏移；退化条件和 root 条件严格性 | 作者 486 profiles、3888 条件项、2968 平方恒等式；root 用 11 个不定元的稀疏多项式独立核 9 个全域通式，而非重复作者网格 |
| [有限组合的凸校准证书](research/portfolio_control_v5/FINITE_POLICY_CALIBRATION_CONVEX_CERTIFICATE.zh-CN.md) | 完整政策混合、交付 law、凸约束、KKT、残差 gap、baseline 修复、统一误差传播 | 作者 2 个 KKT / 44 残差 / 5 修复 / 12 误差世界；root 另核非平凡奇异 policy hull 和 455 全域平方恒等式 |

“当前参数反例”是数学 law，不是已执行 Hepta 生成核的性能测量。参数相同不使两个条件 law 相同。对某个 root 条件值宣称严格改善，还要求该 root 下严格差事件具有正条件概率；无条件正概率不能推出每个 root 都严格。

## 可复用参考模块

格式后、AST 与原件相同的模块位于：

- portfolio_math/formatted_distribution_proofs_v1/：分布识别、递归 properness、当前参数见证。
- portfolio_math/formatted_policy_calibration_v1/：参数族与有限组合参考实现。

finite_policy_calibration_qp_v1.py 只接受明确的 int/Fraction 输入，拒绝隐式二进制浮点、无效分布、非正终值、非 PSD kernel 和未通过 binding 的派生系数。它暴露：

- make_problem：绑定完整输出律、target、kernel、目标与 population identity。
- certify：给出可行点的 Lagrangian 下界、simplex 一阶残差、互补残差与逆值/utility gap 上界。
- repair_to_baseline：通过与已知可行 baseline 混合，恢复声明的凸约束；不声称修复量最小。
- certify_under_uniform_errors：在明确给定的真实目标、校准与资源误差界下给出证书，不自行从样本产生总体置信界。

对可行 \(\widehat w\)，令 \(\lambda,\gamma\ge0\)，\(v=\nabla L(\widehat w)\)，\(\rho=v^\top\widehat w-\min_jv_j\)。则

\[
L(\widehat w)-\rho\le m^*,\qquad
m^\top\widehat w-m^*
\le \rho+\lambda\{\epsilon-h(\widehat w)\}
+\gamma^\top\{d-C\widehat w\}.
\]

这里 L 使用原问题的约束 cap。数值稳健化为了保证候选可行，可以收紧候选验收；不能把收紧问题的最优值直接冒充原问题的下界。若要把逆值 gap 转成 utility gap，还需要真正严格正的共同下界。

## 如何重复纯算术检查

从本包根目录运行，给每次运行选择新的输出文件。检查器拒绝覆盖已有回执。

~~~bash
python -B portfolio_math/formatted_distribution_proofs_v1/verify_ndu_distribution_identifiability_v1.py --output /tmp/ndu-identifiability-new.json
python -B portfolio_math/formatted_distribution_proofs_v1/verify_recursive_properness_v1.py --output /tmp/ndu-recursive-properness-new.json
python -B portfolio_math/formatted_distribution_proofs_v1/verify_recursive_properness_current_profile_v1.py --output /tmp/ndu-current-profile-new.json
python -B portfolio_math/formatted_policy_calibration_v1/verify_recursive_properness_parameter_families_v1.py --output /tmp/ndu-parameter-families-new.json
python -B portfolio_math/formatted_policy_calibration_v1/verify_finite_policy_calibration_qp_v1.py --output /tmp/ndu-policy-calibration-new.json
~~~

两轮正式格式检查实际通过 Ruff F、Ruff format、再次 Ruff F 和仓库 just fmt。原始 Python、原始回执和 root 原始 verifier 保留；格式后 6 个模块与原模块的 AST 全部相同。格式后 5 个检查器已经实际重新执行，回执中除脚本字节 identity 外的全部数学结果和 scope 字段与原件相同。两份 EXACT_REEXECUTION_REVIEW_V1.json 记录了逐字段对比。

四份 root verifier 的原始字节保存在其原相对层级；它们默认写入固定且禁止覆盖的审阅文件，已封包的回执不能被重写。它们的作用是保留独立算法、复算结果及来源，不应把再次执行同一个 checker 称为一次新的独立验证。PREPARATION_INVENTORY_V1.json 保留最初暂存时尚未收到参数族独审的状态；最终文件人口以本包最终 manifest 为准。

## 实现与研究边界

这里给出三条可以分别实现的目标路线：明确的 proper 生成分布拟合；基于固定质量 observer 的风险控制；有独立 baseline calibration 证据的约束组合控制。它们可以组合，但组合后目标及权重必须重新声明。固定 .05 anchor、KL penalty 或梯度归一化不证明已经满足硬校准约束，也不保证生成分布仍等于 q。

当前包不证明自然多模态语义、任意分布的泛化、连续核的 full-law 数值稳定、未知 conditional critic 的无偏性，或神经训练的全局最优。有限样本相对 baseline 的 proper risk 不劣，仅能给出相对 calibration；若要保证绝对 \(d(p,q)\) 小，需要 baseline 的独立 calibration 上界或 target-pair/reference 常数等额外证据。

这些结论为全模态训练与推理提供可以检查的目标和约束接口；实际模型证据仍由独立冻结的科学实验给出。

