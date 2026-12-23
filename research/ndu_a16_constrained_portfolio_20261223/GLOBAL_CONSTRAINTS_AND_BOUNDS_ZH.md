# a16 全局约束组合选择：显式 LP 接线与区间证书

## 1. 本次交付的范围

本目录新增 a16_occupation_lp.py，把旧 solver_lp.py 的占用测度导出及证书核验接到已固定的 a16 类型。只改文件头、两个 import 名称和五处 OccupationLP → ProposalOccupationLP；变量、行、约束、系数、投影、primal/dual/Farkas 核验方程逐字不变。完整旧原文、差分、old/new 字节身份和父闭包保留。

这是源码候选。未导入新模块，未构造真实模型，未执行 LP、模型、资格或训练。旧 a16 的 postcheck_current 不包含这个新增模块；旧 535294 的资格也不自动成为新 a16 接线的资格。下一步必须有新的来源准入、类型实例管理、矩阵绑定和完整证书审计，不能复用旧 PASS 标签。

固定源证据：

- [1e93d148 下的原 solver_lp.py](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/1e93d148da543359a26f706548eb7f2d866e8043/research/ndu_natural_portfolio_solver_20261223/solver_lp.py)：9802 B，SHA256 8ba153309841771157b2d9711fbee965d8beb6d89360aca918efa756f7ed5720，Git blob a210043056b6f14df63ed349517728ab74beb97a。
- a16 父闭包 bb557c6ff97394998647c44324e3f22f744a858cfcba8a8869d33d46ba778b6a；本文已读取其中 a16_model_types.py、a16_solver.py 完整原文。其模型限定训练批次、完整公开历史、完整来源叶和固定费用语义。
- exact LP 父闭包 535294e87ee814252c3c6ad76074cb521de6e68a20dac0b017beef31d8b3e0c0；floor_elimination.py 接收 generic Problem、变量名及行名，核实际矩阵后消元，没有依赖旧 OccupationLP 类。
- parent_manifests/ 保存父 manifest 原字节，不是完整父运行环境的重新封装。本目录不声称已经完成运行准入。

## 2. 更换公开策略为何不改变同一物理后验核

固定神经 checkpoint \(\theta\)、输入 cohort、先验、encoder bank、物理分支随机机制、反馈及序列化规则。令 \(h_t\) 是完整公开历史，包含初始可观测状态、此前动作、公开输出/反馈和剩余预算。令 \(z_t\) 为相容的隐藏来源前缀，例如输入来源及已发生的隐藏 sign；它不是 actor 输入。

记 \(w_\theta(z_t,h_t)\) 为先验和物理条件概率乘积，含产生该公开历史的相容条件，不含策略概率。对只依赖公开历史的策略 \(\pi\)，

\[
 \Pr_\pi(z_t,h_t)=w_\theta(z_t,h_t)\prod_{j<t}\pi(a_j\mid h_j).
\]

对同一完整 \(h_t\) 的所有相容 \(z_t\)，策略乘积完全相同。动作下界 \(1/16>0\) 保证它为正；物理来源总质量非零时可消去：

\[
 \Pr_\pi(z_t\mid h_t)
 =\frac{w_\theta(z_t,h_t)}{\sum_{z'_t}w_\theta(z'_t,h_t)}.
\]

因此在同一固定模型中，更换公开策略不改变这个条件后验，也不改变给定 \((h_t,a)\) 的物理条件核。原正计数 actor 的记录可以支持新策略的后验核，但原 actor 计数必须与物理条件质量分离；枚举质量不是经验 iid 次数。

这个后验允许多个来源/sign 产生相同公开输出时合并来源，不允许把来源、目标或隐藏 sign 添入 actor key。模型 seal 是整个策略制品的固定兼容身份，不是逐输入的隐藏标签特征。

**完整历史是必要前提。** 若两个等先验来源的初始公开状态分别暴露来源，而动作 A 后给出同一末端反馈，合法 floor 策略取 \(\pi(A)=12/16,1/16\) 时，忘掉初态后的来源后验为 \(12/13\)；两初态均取 \(1/5\) 时为 \(1/2\)。这个压缩状态的后验依赖策略，不能无条件复用。完整历史没有这个问题。

改变 \(\theta\)、bank、反馈、cohort、目标先验或物理核也不得沿用旧核。每个 checkpoint 必须重新分组并重建自己的完整公开模型。当前中间奖励为零，路径费用在终端一次计入；若未来隐藏中间收益参与递归风险效用，需要重新定义相应信息状态，不能把本证明当作任意部分可观测 NDU 的解。

## 3. 有限 DAG 上的物理占用测度

公开决策状态集合为 \(S\)，动作 \(A=\{\mathrm{text,image,audio,video,STOP}\}\)，根分布 \(\rho\) 总质量为 1。\(K_{sa}(t)\) 为下一决策状态质量，\(K_{sa}(\ell)\) 为完整终端叶质量，并且

\[
 \sum_tK_{sa}(t)+\sum_\ell K_{sa}(\ell)=1.
\]

记录的物理原子为正，非终端转移严格降低剩余预算，STOP 吸收。当前 a16 类型最多两次决策；不把二次 refinement 与额外一次 STOP 决策任意混算。

状态到达质量 \(d_s\) 与动作占用量满足

\[
 d_s=\sum_a x_{sa},\quad
 d_s-\sum_{t,a}K_{ta}(s)x_{ta}=\rho_s,\quad
 x_{sa}\ge d_s/16.
\]

给定公开策略，沿 DAG 前向传播得到唯一 \(x,d\)。反过来，任何满足全部流等式、非负及 floor 的解都给出

\[
 \pi(a\mid s)=x_{sa}/d_s.
\]

当前类型要求所有状态从正根先验可达。沿拓扑顺序利用物理原子和 action floor 的正性，可归纳得每个 \(d_s>0\)。再次归纳得该策略的真实前向占用量就是 \(x\)，无需填充不可达状态。

这是连续公开表策略。只有所有 \(16x_{sa}/d_s\) 均为整数时，才在原 count16 类内。新 count_policy_from_primal 保留精确拒绝条件并重建全部流/slack；不静默舍入。旧 a16_solver.project 接受 CountPolicy，不能把连续小数塞进该类型。

\(\sum_{sa}x_{sa}\) 是期望决策次数，一般不等于 1；有限 DAG 只给它不超过决策上限 \(H\)。下面的完整终端总质量才严格等于 1。

## 4. 全部流等式相加得到终端质量 1

定义 \(\lambda_\ell=\sum_{s,a}x_{sa}K_{sa}(\ell)\)。对全部状态流等式求和：

\[
 \sum_{s,a}x_{sa}
 -\sum_{s,a}x_{sa}\sum_tK_{sa}(t)=\sum_s\rho_s=1.
\]

利用每个完整动作核的归一化，得到

\[
 \boxed{\sum_\ell\lambda_\ell=1,\qquad\lambda_\ell\ge0.}
\]

这是物理终端概率，不是风险倾斜概率，也不是事后把所有占用量再归一化。

这个结论依赖完整源模型到矩阵的绑定。只构造字段合法的 ProposalOccupationLP，或只让一个向量满足任意一组 \(Bv=b\)，不证明它来自上述物理核。新准入必须验证完整模型、终端系数，并逐字段核对：

    occupation_lp(model, constraints, coefficients) == sealed_LP

这包括所有行、列、右端、目标和系数证据；只比较 model_identity 字符串不够。后面的 min-leaf 下界和区间宽度证明也依赖这一前提。

## 5. 全局模态与完成机会约束

每个完整叶保存四个原评分 \(g_{\ell i}\in[0,1]\) 和完成标志。预先固定下界 \(q_i\) 与失败预算 \(\beta\)：

\[
 \sum_\ell\lambda_\ell g_{\ell i}\ge q_i,\quad i=1,\ldots,4;
 \qquad
 \sum_\ell\lambda_\ell{\bf1}_{\{\ell\text{ 未完成}\}}\le\beta.
\]

它们都是同一物理终端 law 的线性约束，不是风险倾斜 law 的约束，也不是各状态/context 分别优化后平均。未启用的条件明确记为 None，不能留下事后可调阈值。

原导出器加非负 slack 得到精确标准形式 \(Bv=b,v\ge0\)。failure 的 slack 符号为 \(+1\)，modal-lower 和 action-floor 为 \(-1\)。最多 72 状态、5 个全局约束，列至多 \(10\cdot72+5=725\)，行至多 \(6\cdot72+5=437\)；新类型保留原上限。

这里的机会约束仅是固定 cohort/物理核的精确失败概率，不是新输入的统计置信保证。8 个 context 的大量路径不变成独立训练样本；当前 Levenshtein/SSE 分数的均值也不等于已验证的人类语义质量。

## 6. 一次终端费用与两个外向有理 LP

为说明数学定理，先写一般 \(\eta>0\) 和全局常数平移 \(K\)：

\[
 R_\ell=G_\ell-\mathrm{fee}_\ell,\quad
 a_\ell=e^{-\eta(R_\ell+K)},\quad
 M(x)=\sum_\ell\lambda_\ell a_\ell,\quad
 C(x)=-\eta^{-1}\log M(x)-K.
\]

最大化 CE 等价于最小化正 moment。费用在每个终端 \(R_\ell\) 内仅计一次；不能在 CE 后再扣平均费用，也不能把随机路径费用移出指数。\(K\) 是对所有策略/叶相同的常数，不是第二笔路径费用。

**当前代码只实现 \(\eta=K=1\)。** a16_solver.coefficient_intervals 调用固定 exp_negative(1+reward)，区间接受域为 \([1/8,1]\)。本模块没有新增 \(\eta\) 或 \(K\) 参数，不声称支持一般风险偏好。

完整终端的外向有理包络满足

\[
 0<a_\ell^-\le a_\ell\le a_\ell^+.
\]

动作目标系数为 \(c^\pm_{sa}=\sum_\ell K_{sa}(\ell)a_\ell^\pm\)，slack 系数为零。两端 LP 共用完全相同的 \(B,b,v\ge0\)，只改变 \(c^-,c^+\)。记 lower、真实和 upper 最优 moment 为 \(v_-,v_*,v_+\)，则 \(v_-\le v_*\le v_+\)。

模型的 terminal reward 是保留的精确评分/费用有理数。旧 native Q32 CE 是另外的比较对象；单 CE 的既有 \(2^{-33}\) 量化界和两策略差的 \(2^{-32}\) 界，不是这里的指数区间宽度。

## 7. Primal/dual 证书、正下界和候选 regret

对 lower LP 的可行自由符号 dual，

\[
 B^\top y\le c^-,\qquad L_0=b^\top y,
\]

弱对偶给 \(L_0\le v_*\)。对任意完整 primal 可行向量 \(v^{(+)}\)，令 \(U=(c^+)^\top v^{(+)}\)。其公开策略可行，真实 moment 不超过 \(U\)，因此 \(v_*\le U\)。

若 \(0<L\le v_*\le U\)，则

\[
 \boxed{C^*\in[-\eta^{-1}\log U-K,\;-\eta^{-1}\log L-K].}
\]

同一个保存的 primal 候选满足

\[
 \boxed{0\le C^*-C(v^{(+)})\le\eta^{-1}\log(U/L).}
\]

这里不需要假定 simplex 已最优终止。完整原矩阵上的合法 witness 就能支持这个候选界；声称最优则需要相应证书，或通过预定的外向 gap 门。

**非正 dual 值的合法提升。** 令 \(m=\min_\ell a_\ell^->0\)。完整终端流为 1，故每个可行 moment 都至少为 \(m\)，可取 \(L=\max(L_0,m)\)。当前固定 profile 中 \(m\ge1/8\)，使对数处在原区间域。

不能用 \(\min_{sa}c^-_{sa}\) 替代 \(m\)：只转移到下一决策的动作，聚合终端系数为零；所有 slack 目标也为零，尽管每个终端指数系数严格为正。提升必须绑定完整 terminal 证据及第4节的归一化，不能从任意字段合法 LP 推断。

十进制 log 输出不是外向证书。数值 CE 端点须调用固定、纳入新闭包的区间 log，并保留原舍入证据；本文符号公式没有新增容差。

## 8. 区间宽度是 \(\varepsilon\)，不是 \(H\varepsilon\)

若每个完整叶的区间宽度至多 \(\varepsilon\)，则对任意同一个可行 \(v\)，

\[
 0\le(c^+-c^-)^\top v
 =\sum_\ell\lambda_\ell(a_\ell^+-a_\ell^-)
 \le\varepsilon\sum_\ell\lambda_\ell=\varepsilon.
\]

每条轨迹只有一个终端指数项，没有每步重复一个独立指数误差。用 \(\sum x\le H\) 推出 \(H\varepsilon\) 只是一个不必要的松界。

有限 DAG 的可行域是有界闭多面体；非空时两端最优解存在。取 lower 最优解 \(v^-\)，得

\[
 0\le v_+-v_-\le(c^+)^\top v^--(c^-)^\top v^-\le\varepsilon.
\]

这是两个真正最优 moment 的间距，不是两个未收敛输出之间自动成立的界。若上端 primal 候选和下端 dual 另有可验证 gap：

\[
 U-v_+\le\epsilon_+,\qquad v_--L_0\le\epsilon_-,
\]

则 \(U-L_0\le\varepsilon+\epsilon_++\epsilon_-\)。例如，upper LP 的完整 primal/dual 可行对给上端 gap，lower LP 的完整 primal/dual 可行对给下端 gap；二者都要实际保存并独立核验。迭代数、浮点 residual 或“接近收敛”不是这些不等式的证据。用 \(L=\max(L_0,m)\) 只会收紧差距。

resource_limit 本身不证明最优、不可行或 gap。若它另外保存了可独立核验的 witness，只报告那些 witness 实际支持的界。旧 lift_result 对 resource-limit 的默认记录仍为 original_proof_available=False，不得为闭环而改标签。

## 9. Floor 消元与完整 primal/dual/Farkas 提升

五动作下，

\[
 z_{sa}=x_{sa}-d_s/16\ge0,\quad
 d_s=\frac{16}{11}\sum_a z_{sa},\quad
 x_{sa}=z_{sa}+\frac1{11}\sum_bz_{sb}.
\]

每状态的 \(T=I+J/11\) 与 floor 算子 \(F=I-J/16\) 满足 \(FT=TF=I\)。旧 floor slack 恰为 \(z\)，不是另一组自由量；global slack 保持原值。

流行乘 11 后为

\[
 16\sum_a z_{sa}
 -\sum_{t,a}K_{ta}(s)\bigl(11z_{ta}+\sum_bz_{tb}\bigr)
 =11\rho_s.
\]

目标或任一全局期望约束的变换系数为
\(c'_{sa}=c_{sa}+\frac1{11}\sum_b c_{sb}\)。
变换前后可行向量双射、目标相同。旧 reducer 实际读取并检查全部 flow/floor/global-slack 行、DAG 及可达性，不只相信图 metadata。

记 kept 行缩放为 \(D\)，扩展提升为 \(\bar T:(z,u)\mapsto(Tz,z,u)\)，则
\(A'=DB_{\rm kept}\bar T\)，\((c')^\top=c^\top\bar T\)。

对 reduced dual \(y'\)，将 kept-row 乘子置为 \(Dy'\)，floor 乘子置为前 \(5|S|\) 个 reduced dual slack：

\[
 \mu=(c'-A'^\top y')_z\ge0.
\]

由 \(FT=I\)，原 action 列 dual 不等式饱和；floor-slack 列为 \(-\mu\le0\)；global-slack 列由 reduced dual 可行性保证。两边右端值相同，但仍要在完整原矩阵上重新核验。

对 Farkas，若 \(A'^\top y'\ge0,b'^\top y'<0\)，取
\(\mu=-(A'^\top y')_z\)。
提升后的 action 列为零、floor-slack 列非负、global 列合法，原右端负值不变。完整 \(B^\top y\ge0,b^\top y<0\) 排除连续可行域，也排除较小的 count16 类；不使用指数比较。

现有 reduce_floor_problem 接收 generic Problem 和精确 namespace。下一入口可把新 LP 的全部 sparse 行无损展开为 dense tuple 后调用，不需要把 ProposalOccupationLP 冒充旧类。再将完整提升 witness 交给本模块的新类型核验器及独立原矩阵 reader。各 Problem 和 a16 类型都必须来自固定的单一模块实例，不能装载多份同名 class 后绕过类型身份。

## 10. 连续解、count16 与 HIA 分开核验

全局约束可能使连续最优点不在 count16 grid。unconstrained DP 的12/1/1/1/1顶点结论，不能套到任意耦合 modal/chance 约束。连续可行不推出 count16 可行；连续不可行才排除 count16。

本次没有新增可部署的连续 actor 类型。reducer 返回的概率记录只是数学制品；下一 profile 须验证完整公开表、所有 floor、source/model/checkpoint seals，以及独立前向流、全部终端质量和全局约束，不能把普通返回字典当成 production policy。

若进一步转成 HIA 整数 counts，另用已冻结的 largest-remainder 推导和资格：五动作、M 为16倍数时单步 TV 至多 \(6/(5M)\)，固定物理核下的多步误差和约束余量另算。这些误差与 LP 的系数/求解误差分别报告；原 count16 策略嵌入更细 M 时误差为零。

量化界不覆盖未知输入、变化后的 \(\theta\)、shared NN 对表策略的近似、native HIA ABI/溢出或 RNG 条件独立性。当前 terminal fee 也不包含 phase 计算、LP 求解及执行接线的全部真实成本。

## 11. 下一 profile 的最低资格，尚未执行

后续入口至少绑定完整 a16 原件/audit/checkpoint/cohort、bb557 全源码、535294 标准 solver/reducer/verify、新增闭包、固定 interval 源码及预算。导入前验证所有字节，执行后完整复核来源，保存所有原/约化矩阵、primal/dual/Farkas、日志和失败前缀。最低 prospective 资格包括：

1. 新 ProposalFiniteModel → ProposalOccupationLP 的正向类型通路；旧类型、错模型 seal、未知/遗漏动作、错矩阵和遗漏/重复终端明确拒绝。
2. 完整历史下的后验可换策略；忘掉相关历史的反例不得准入为合法公共商。
3. 原 count16 baseline 的完整可行 occupancy/slack，以及全部原来源叶重建的四模态均值和失败率。
4. 非 count16 的连续可行点保留精确概率，count_policy_from_primal 必须拒绝，不静默舍入。
5. 全局约束的可行/不可行证书、消元、原矩阵提升；被改动的 witness 坐标由独立 reader 拒绝。
6. 非正 dual 只能用正 min-leaf 界提升；覆盖 action 聚合目标为零的例子。
7. 完整终端 law 的 \(\varepsilon\) 宽度恒等式，区分最优间距与未收敛 gap。
8. source/完整 namespace/真实进程退出的准入；合成 mock 不改称 actual a16 完整 PASS。

这里没有已执行用例、实测值或新的自然图求解。

## 12. 后续训练基线约束的建议

在同一固定 checkpoint 下，可将原 actor 精确四模态均值设为下界、原失败率设为预算，并保存原 count16 occupancy 作为可行 witness。约束冻结时便有非空证据，随后只讨论在这些现有评分不降、失败率不增条件下的 CE 改进。

cohort、checkpoint、费用、risk parameter、质量定义及阈值必须先固定，不能看 LP 输出后放宽。若各 checkpoint 各用自己的 baseline，应注明这是不同约束问题；若跨 checkpoint 统一阈值，也须预先固定，且不保证每个 checkpoint 自动具有可行 baseline。提高质量下界或降低失败预算后可能确实不可行，应保留证据。

相对 baseline 的门可能很弱，尤其当原失败率高或当前评分不能反映内容依赖。它不证明自然四模态生成质量已经达标，不替代独立 heldout、配对诊断、真实成本或新输入的研究。本文件没有规定任何实际 run，也未选择实际结果。
