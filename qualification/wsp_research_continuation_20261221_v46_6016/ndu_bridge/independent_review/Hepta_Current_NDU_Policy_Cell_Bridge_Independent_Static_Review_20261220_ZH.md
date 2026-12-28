# 当前 NDU 到策略区间规划的独立静审

## 1. 结论与所审范围

已全文阅读 main `7e6060e2290d126527565933ba74a50836990ed0` 的五个 NDU Rust 源文件、`RECURSIVE_UTILITY.md`，以及 root 的《从原生策略区间到当前 NDU 全局目标的数学接口》。固定 Q32 非负权重且和为1时，一般分数误差界及“每最终轴只量化一次”的收紧界成立；有限路径递归误差界也成立。

需要补充的是策略 cell 常值命题的接口前提：**完整参与 organ 集合、贡献结构、FeasibilityPosture、其他硬门结果必须固定**，不能仅固定 required organs 和数值贡献的策略依赖关系。当前代码并不由策略值自动生成这些字段。

本报告只做完整源码静读、字节身份核对和符号推导。没有编译、运行参考函数、测试、创建候选、调用模型／head／DP／native、求解器或重跑旧实验。下述反例都是解析反例。

## 2. 真实消费者顺序及分支细节

`evaluate_candidates_with_policy` 先检查 profile、贡献集合及完整聚合规则，按候选聚合；每候选同一 organ 不能重复。集合必须共享 objective/generation，贡献的 support digest 不得为零。每候选先检查 required organs，再收集硬失败、risk ceiling 和 resource ceiling 的拒绝原因；缺器官是调用错误，不能以零补齐。只有未拒绝候选才进入完整 utility/uncertainty 轴检查。`abstain` 必须存在且可行。

`dominates` 要求所有 utility 轴不退化，并且至少一轴严格改善超过 tolerance。容差不允许其他轴发生小幅倒退。之后若仅剩 abstain 则显式 abstain；若前沿唯一则直接给 advisory；只有前沿多于一个且有 scalarization 时才评分。最高分并列返回 slow-path，源码没有按候选 ID 或最小 L2 自动解并列。

重要分支边界：`canonical_scalarization_digest` 只排序并拒绝重复轴，随后计算内容身份。权重非负、≤1、完整轴对应及总和恰为1，是 `score_frontier` 内的检查。因此成功回执含 scalarization digest，不代表唯一前沿分支也执行过权重合法性检查。桥接定理须直接绑定合法权重原字，不能从未走到的分支倒推前提。

`normalize_axis_values` 也只规范排序和唯一性，不进行数值归一化。单位、尺度、clipping 由外部 normalization manifest 声明；本次五文件没有计算或认证该变换。非零摘要是身份绑定字段，不是来源真实性、数据准确性或登记授权的独立证明。

uncertainty 要求完整并按规则聚合，但当前 Pareto 与 scalar score 只读取 utility；risk/resource 通过各自 ceiling 参与硬门。它们不会自动变成加权惩罚。参数距离若只作为低于 ceiling 的 resource 值，不会自动获得最小距离优先级；若作为明确 Minimize utility 轴，则是另一个须事前冻结的目标。

## 3. Q32 误差证明与条件

令 \(q=2^{-32}\)、\(h=q/2=2^{-33}\)。目标 \(u_i\) 必须是经过同一冻结单位、规范化和 clipping 后的精确值，存储轴 \(\widehat u_i\) 满足 \(|\widehat u_i-u_i|\le\varepsilon_i\)。方向 \(\sigma_i=\pm1\)，实际固定 Q32 权重满足 \(w_i\ge0\)、\(\sum_iw_i=1\)。

`mul_q32_ties_even` 用 i128 精确乘 raw 整数，按绝对值的余数和商奇偶舍入，再恢复符号。因此成功返回时，每项乘法误差 \(|\delta_i|\le h\)。成功的 checked Q32 加减是同一格点上的精确加减，无额外舍入。故

\[
S=\sum_i\sigma_iw_iu_i,\qquad
\widehat S-S=\sum_i\sigma_i\{w_i(\widehat u_i-u_i)+\delta_i\},
\]

\[
|\widehat S-S|\le\sum_iw_i\varepsilon_i+dh.
\]

若每个最终轴先精确聚合后仅 RNE 一次，则每个 \(\varepsilon_i\le h\)，得到 \((d+1)h\)。两个候选的分差误差至多误差界之和，即该条件下 \((d+1)2^{-32}\)。严格排序需要严格超过相应界；包络相接不证明严格胜者。较小差值也不证明实际并列，应保留原整数结果或未决区间。

若原目标使用另一组实权重 \(w_i^*\)，须另加 \(\sum_i|w_i-w_i^*|\,|u_i|\)。独立舍入各权重不能保证和恰为1；修正/分配规则也必须预先冻结，不能根据候选结果调整。

当前 `Sum` 接收已经是 Q32 的每 organ 贡献。其轴误差一般为各 organ 误差之和；`Maximum`/`Minimum` 是最大范数 1-Lipschitz，可以用最大输入误差。`RequireEqual` 是精确存储词相等的域检查，不能当均值或容差融合；不同实数可能量化为相同词，真实相等仍须上游验证。

**分别量化反例。** 单轴权重1，三个 organ 的真实贡献各为 \(h\)。ties-even 分别舍入为0，Sum为0，而精确总和是 \(3h\)，超过单轴 \((d+1)h=2h\)。一般界仍成立，失败的是遗漏“最终轴只量化一次”前提。

**溢出反例。** 令两轴 raw 值均为 \(M=2^{63}-1\)，权重各1/2，均最大化。每个乘积的理想 raw 为 \(2^{62}-1/2\)，ties-even 舍入到 \(2^{62}\)；相加为 \(2^{63}\)，实现应返回 Arithmetic，尽管理想平均 \(M\) 可表示。权重和为1不免除逐步 checked 门。跨 organ 有符号 Sum 还可能最终和可表示但部分和溢出；应绑定贡献顺序或证明全部所用部分和安全。

## 4. 常值命题需要补齐的结构条件

固定完整正概率闭包、策略、world/law、reward/fee，确能通过有限 DAG 逆拓扑归纳得到对应根值恒定。但这不自动固定模型位移、工件大小、测时、校准、其他世界的值、uncertainty 或全部硬门。

原命题二中的“数值字段都是固定策略行为的确定函数”还不足以推出当前 API 的完整可行性和聚合恒定，存在两个直接反例：

- 数值完全相同，只有一候选的一份贡献标为 HardConstraintViolation；代码仅拒绝该候选。FeasibilityPosture 是枚举字段，不在“数值字段”条件里。
- required organ A 对两候选都贡献0，但其中一候选还收到 optional organ B 的常数1。每个贡献的数值仍是策略的常数函数；相同 required set 并不禁止额外 organ，Sum结果不同。

建议把命题前提写为：相同且完整的贡献 organ 集合/结构，每 organ 对应相同轴和聚合身份，数值贡献均由固定行为确定；feasibility posture 和独立硬门结果固定；所有调用具有合法 envelope，实际顺序的 checked 算术成功。若贡献顺序不同，应另证明成功和聚合结果不受其影响。此时数值向量、可行性和对其他固定合法候选的 Pareto/适用 scalar 关系相同；候选ID和完整工件、support、receipt摘要仍可不同。

## 5. 规划器容量与不可跳过的阶段

当前上限是4096贡献、128候选（其中须有abstain）、8 utility轴、各32 risk/resource轴、32 required organs。4339 个字或大量 policy cells 不能直接变成无上限候选集合；177世界/76984状态保护也不应各占一个 utility 轴，应由独立完整硬门消费后报告。

由于实际 dominance 是严格偏序，有限集合满足

\[
\operatorname{Max}(A\cup B)=\operatorname{Max}(\operatorname{Max}(A)\cup\operatorname{Max}(B)).
\]

弱不退化可传递，链上超过 tolerance 的严格改善仍保留，因此未来可设计精确分批前沿规划器。但前沿本身可能超过128；须保全并明确返回容量/slow-path，不能为适应原 API 静默删点。该证明不表示现有 API 已实现流式消费者。

不能直接在全部候选中取最大 scalar score 来代替 Pareto。权重可为0，RNE也可能令严格被支配者与支配者分数相同；原 API 先删除前者，跳过该阶段可能改变唯一建议与并列结果。

在一个 cell 内按距离选代表点，只有在其他相关硬条件与各类贡献的恒定或支配关系已证明时才可代表该 cell 的 NDU 比较。对预冻结的 \(C_\pi-\lambda(t-t_0)^2\)、\(\lambda>0\)，最近可表示值确为精确最优；父值不在格点时应先限制到允许区间，再比较允许的相邻格点/端点。\(\lambda=0\) 时全域同值。±0数值与距离相同但原字不同，须沿既有“原坐标为零则保原零字，否则固定+0”等显式约定，不能从最优实数自动推出唯一工件。

## 6. 硬门与区间界的建议接口

桥接须绑定父完整工件、参数族、原46686/R4/box等域、完整 H/mask/固定分数/native profile、world/law/参考策略/价值原件，以及 objective、generation、完整 organs、profile/policy、实际权重与各层误差预算。还要区分真实部署 law 与共同评价 law，不能仅由相同策略推成所有来源相同。

若某根的值在整族恒定且低于预冻结 hard floor，可排除整族对该 floor 的可行性；这不等于在所有新 NDU 目标下都无用。若 \(V\in[L,U]\)，通过保护用 \(L\ge floor\)，通过上限用相应上界不超过 ceiling；不能用最近舍入掩盖真实小幅下降。

若用区间作 Pareto 排除，一份已过硬门的候选须在每轴的正确方向覆盖目标 cell 的最坏情形不退化，且至少一轴严格超过 tolerance。包络交叠保留未决。每个失败 cell、未决区间、容量超限、缺器官、Arithmetic及同分结果都应保留，不事后更换权重/目标。

规划器输出仍为推导和 advisory。现有函数既不认证外部观测，也不发布模型；参数采用另由 owner/generation、完整质量门与失败inverse处理。

## 7. 有限路径递归界

`recursive.rs` 是1…512事件的固定路径合同，discount在[0,1]；每步 Q32 RNE 乘法后作 i128加法及clamp，authority固定为DENY_ALL。root使用同一已量化instant、discount、terminal、bounds，仅取消乘法舍入的比较递推，故

\[
e_k\le\gamma_ke_{k+1}+h,\quad e_n=0,
\qquad e_k\le h\sum_{j=k}^{n-1}\prod_{r=k}^{j-1}\gamma_r\le(n-k)h
\]

成立。若instant另有误差 \(a_k\)，逐步界还要加 \(a_k\)；discount、边界近似也另计，不能直接沿用同输入界。

路径递归不是固定 law 随机价值或 FBSDE solver。作为语义反例，随机值0和2等概率、clip到[0,1]时，先clip后期望为1/2，先期望后clip为1，不能交换。有限路径允许discount1也不证明无限时域收缩。

## 8. 完整已读来源

本地源根 `/home/agent/wsp601614-root-recovery-v46-20261221/current_ndu`，仓库路径 `codex-rs/hepta-ndu`，固定提交如首段。仅下列源码身份经过本次完整静读和字节核对，不声称重新资格整个依赖闭包：

| 文件 | 字节 | SHA-256 |
|---|---:|---|
| src/model.rs | 5862 | 591fffc141af50e5a4e7a184484603545c0208f2f075277b5ce204244f333cd8 |
| src/scoring.rs | 5450 | 84b3d8c6ba7daefd67b6676ffebe5234a125c5bdbc38def9e38a7d175202d9a7 |
| src/evaluator.rs | 26365 | 910644ee9c4e90e6859dc746c8a441424909fff68e55a070b7827724a0c3df81 |
| src/recursive.rs | 5219 | 8f5b71cbbc217d4b07a0d4797944eedf5d3c3bd3884cd6fbcb304a48318102fb |
| src/fixed.rs | 935 | f400db811f757422339f5800de2451a7250bc582726c70c617138461ea52ead2 |

新增模型、Actor、DP、native、优化器、训练、候选、功能测试、编译和 Git ref 修改均为0。
