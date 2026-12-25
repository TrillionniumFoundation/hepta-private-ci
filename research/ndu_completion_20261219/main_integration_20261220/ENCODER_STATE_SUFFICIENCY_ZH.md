# Encoder 状态充分性：原仿射 NDU 的折扣推前与误差分拆

日期：2026-12-20。本文补充有限控制模型的数学接口，不报告新的模型训练、媒体生成或云实验。

## 0. 查重结果与本次增量

已有 [MODEL_AND_STATE_ERROR_ZH.md §§1–4、8](../conditional_bridge_20261219/MODEL_AND_STATE_ERROR_ZH.md) 给出了 entropic 目标的统一联合核 TV 界、encoder 纤维直径、部署损失和硬预算反例；[TERMINAL_SEMANTICS_ZH.md §3](../candidate_seal_20261220/TERMINAL_SEMANTICS_ZH.md) 已有同 field mask、不同内容需要相反 stop/refine 选择的例子。[AFFINE_NDU_FORMATION_ZH.md §§1–4](../conditional_bridge_20261219/AFFINE_NDU_FORMATION_ZH.md) 已明确原始仿射目标、联合时钟和费用时点；[最优策略训练章](AFFINE_OPTIMAL_POLICY_TRAINING_ZH.md) 已把充分状态列为训练定理前提。这些结论并非本次首次发现。

本次只补三个仿射特有接口：

1. 对**每一个共同动作和所有有界 continuation**，编码前后 Bellman 备份交换的必要充分条件是平均净收益与**折扣推前次概率测度**一致；完整联合律一致是更强的充分条件。
2. 以明确的测度 L1 误差比较原仿射值，并分拆为 reward、discount 和**概率联合核** TV 误差。
3. 给出联合时钟边际都正确而控制仍不同的有理数例子，以及五组小型 Fraction 算术核对。

这是经典 state abstraction / simulation lemma 思路的项目特化，不主张数学首创。Givan–Dean–Greig 的 stochastic bisimulation 与 quotient policy 结论，及 Li–Walsh–Littman 的 model-irrelevance abstraction，提供了经典背景；本文的有限仿射、随机折扣和费用约定以下自含证明。[原作者论文](https://cs.brown.edu/people/tdean/publications/archive/GivanetalAIJ-03.pdf)；[Li–Walsh–Littman 原论文](https://www.microsoft.com/en-us/research/wp-content/uploads/2016/02/camera-ready-9.pdf)。

## 1. 固定模型、时钟与停止的型别

固定最多 \(H\) 个决策阶段。每层完整状态集 \(S_k\) 有限；它可以是完整**公开**历史的有限标签，或已证明 Markov 的状态，不能含在线不可见的参考答案。动作 \(a\in A_k(s)\) 在结果产生之前选择，菜单有限非空。一个动作可表示整个多模态资源分配向量，无需将模态转移拆成独立分布。

取原 driver \(g=r-\delta y,\ g_z=0\)，前向偏好状态若影响收益或转移就纳入 \(s\)。固定外部任务评价、模型版本、费用单位、初始任务分布及本次控制问题；不在本定理里优化它们。

每个状态 / 动作的联合结果标签集也有限。单次真实联合结果 \(e\) 有概率 \(p_k(e\mid s,a)\)、后继 \(s'_e\)、本步起点单位的净收益 \(R_k(s,a,e)\)，以及 \(0\le\beta_k(s,a,e)\le1\)。定义

\[
r_k(s,a)=\sum_e p_k(e\mid s,a)R_k(s,a,e),\qquad
(T_{k,a}V)(s)=r_k(s,a)+\sum_e p_k(e\mid s,a)\beta_k(s,a,e)V(s'_e).
\tag{E1}
\]

这里的 \(r_k\) 是**已经按收费时点换算后的本步平均净收益**，不要与连续 driver 的收益率混同。真实连续区间可用 \(\beta_e=e^{-\delta\Delta_e}\) 和区间内已折扣收益；固定步长的隐式 Euler profile 则用 \(\beta=(1+h\delta)^{-1}\)、运行项 \(h\beta r_{\rm rate}\)。二者不是同一个精确时间模型。

开始收费 \(C_{\rm start}\) 应以 \(-C_{\rm start}\) 进入 \(R\)，结束收费以 \(-\beta C_{\rm end}\) 进入 \(R\)；开始费用即使是随机结果记录的一部分，也不能因此改成 \(-\beta C_{\rm start}\)。费用、耗时、输出和下一预算可以相关，均由同一执行核产生。资源扣账不是效用费用；用其均值代替实际下一预算会改变菜单，违反下文合同。

状态使用明确的活动 / 已完成型别。STOP 当步结算其真实费用和耗时，进入锁定已有载荷的终态；它不能偷偷再调用生成器。已完成态只有 NoOp，后续 \(R=0,\beta=1\)，直到共同第 \(H\) 层支付一次终值 \(G\)。不得同时在 STOP 的 \(R\) 和 \(G\) 重复计同一质量。后续填充不再折扣、不生成、不收费。编码保留活动 / 完成型别和相应菜单；不能把一个仍有 refine 的活动状态与一个已完成记录当作同一控制状态。

因此，若把这些 NoOp 也包括在统一折扣上界内，通常只能取 \(\gamma=1\)。正的时间折扣率并不自动使整个含 STOP 的图严格收缩。有限 \(H\) 已足以支持以下归纳。

终值可为固定外部评价在公开终态下的条件期望，未知评分不必泄露给 actor。数学中使用正确的条件期望，不等于生产 critic 已经获得它。

## 2. 折扣推前是原仿射控制需要的对象

令 \(E_k:S_k\to Z_k\) 为编码，\(Z_k=E_k(S_k)\)。对 \(z'\in Z_{k+1}\) 定义

\[
M_k(z'\mid s,a)
=\sum_{e:E_{k+1}(s'_e)=z'}p_k(e\mid s,a)\beta_k(s,a,e).
\tag{E2}
\]

\(M_k\ge0\)，总质量为 \(E[\beta\mid s,a]\le1\)，所以它通常是**次概率测度，不是归一化转移概率**。对任一编码 continuation \(v:Z_{k+1}\to\mathbb R\)，

\[
T_{k,a}(v\circ E_{k+1})(s)
=r_k(s,a)+\sum_{z'}M_k(z'\mid s,a)v(z').
\tag{E3}
\]

**命题 1：逐动作交换的必要充分性。** 同一编码类的 \(s,\tilde s\) 有相同合法菜单。固定其中一个共同动作 \(a\)，则

\[
T_{k,a}(v\circ E_{k+1})(s)=T_{k,a}(v\circ E_{k+1})(\tilde s)
\quad\text{对所有有界 }v
\tag{E4}
\]

当且仅当 \(r_k(s,a)=r_k(\tilde s,a)\)，且对所有 \(z'\)，两者的 \(M_k(z'\mid\cdot,a)\) 相等。

**证明。** 条件充分性由 E3 直接得到。必要性先令 \(v=0\)，得到 \(r\) 相等；再逐个令 \(v=\mathbf1_{\{z'\}}\)，得到对应的 \(M\) 系数相等。有限状态上的这些测试函数都有界。证毕。

这里的必要性是对**逐动作算子及全部 continuation**而言。仅要求某一个固定终值下最优值相等，条件可以更弱；仅要求动作最大化后的算子相等，也可能容许永不最优的动作分支不同。不能将命题 1 误称为“所有最优 encoder 的必要条件”。

同类内 \((R,\beta,E_{k+1}(s'))\) 的联合概率律一致，加上菜单与终值一致，显然推出命题 1 的条件。反向不成立：仿射期望可以只依赖 \(r,M\)。例如

| 同一类下的核 | 概率、折扣、下一编码状态 |
| --- | --- |
| 核 A | \((1/2,1/2,g)\)、\((1/2,1/2,b)\) |
| 核 B | \((1/4,1,g)\)、\((3/4,1/3,b)\) |

两者都给 \(M(g)=M(b)=1/4\)，但 \((\beta,z')\) 联合概率 TV 为 1，下一状态概率边际也不同。若 \(r\) 相同，它们对每个 \(v\) 的仿射备份完全一致。这只说明该控制值算子的等价性，不能据此替换真实耗时、资源账本或 owner receipt。

## 3. 精确编码的有限 Bellman 定理

假设每层、每个有关状态及动作均满足：

- \(A_k(s)=\bar A_k(E_k(s))\)，包括 STOP、失败及逐路径硬预算准入；活动 / 完成型别保持；
- 同一编码类中的 \(r_k\) 与 E2 的 \(M_k\) 精确一致，定义其共同值 \(\bar r_k,\bar M_k\)；
- \(G(s)=\bar G(E_H(s))\)。

定义抽象 Bellman：

\[
\bar V_H^*=\bar G,\quad
\bar Q_k^*(z,a)=\bar r_k(z,a)+\sum_{z'}\bar M_k(z'\mid z,a)\bar V_{k+1}^*(z'),\quad
\bar V_k^*(z)=\max_{a\in\bar A_k(z)}\bar Q_k^*(z,a).
\tag{E5}
\]

**命题 2。** 完整状态模型与抽象模型满足
\(V_k^*(s)=\bar V_k^*(E_k(s))\)，所有共同动作的最优 continuation 值相等，故最优动作集合也相等。任意抽象最优 selector 的 lift
\(\pi_k(s)=\bar\pi_k(E_k(s))\) 合法且在原有限模型最优。

**证明。** 在 \(H\) 层由终值条件成立。假设 \(k+1\) 层成立，代入 E1 后用 E3，各共同动作的值恰为 E5。对同一菜单取最大保持相等及 argmax 集。有限菜单允许逐状态选取达到最大值的动作；逆向归纳构造的同一个 selector 同时达到所有状态的值。任意历史依赖或随机策略不能超过该值，因为每个首动作后的 continuation 已受归纳上界约束，且 \(p\beta\ge0\)；随机首动作只做凸组合。证毕。

固定初始分布 \(\mu\)，抽象分布必须是 \(E_{0\#}\mu\)，于是两者初始期望目标也相等。不能换一组更容易输入后称初始编码无损。

这要求每个决策阶段的编码都充分。只给输入 \(x\) 一个 \(z_0=E_0(x)\)，却没有后续编码状态的更新和联合条件核，不能推出定理。结论保存的是指定效用下的控制值和动作，既不要求恢复每个像素，也不证明当前四模态 encoder 已满足条件。

已有同 mask 反例可在原仿射目标下最小化为两个控制状态、两个动作、一步：候选质量分别为 \(3/4,1/4\)，STOP 封存它；REFINE 都得到 \(5/8\)，开始费 \(1/8\)，折扣 1，净值都是 \(1/2\)。最优动作分别为 STOP、REFINE。两状态等概率时，任何只读相同 mask 的随机动作混合均值为 \(1/2\)，完整信息策略为 \(5/8\)，差 \(1/8\)。这是既有信息丢失结论的有理数说明，没有重新执行旧模型或旧反例；它违反同类终值 / 收益或 STOP 推前一致性，因而不是定理的反例。

## 4. 近似条件：先区分两种测度

抽象模型现允许有误差，但合法菜单及逐路径硬可行性仍精确保持。终值与平均净收益误差统一满足

\[
|G(s)-\bar G(E_H(s))|\le\epsilon_G,\qquad
|r_k(s,a)-\bar r_k(E_k(s),a)|\le\epsilon_{r,k}.
\tag{E6}
\]

直接的折扣推前误差记为

\[
\sum_{z'}|M_k(z'\mid s,a)-\bar M_k(z'\mid E_k(s),a)|
\le\eta_k.
\tag{E7}
\]

这里另要求 \(M,\bar M\ge0\)，且两者总质量均不超过统一的 \(\gamma_k\le1\)；只使用直接 E7、而不采用下面的核分拆时，也需要这个条件。

E7 明确是有限测度的 **L1 范数**。它不在未说明约定时称为 TV。对于不同总质量的次概率测度，\(\tfrac12\sum|M-\bar M|\) 一般不等于 \(\sup_A|M(A)-\bar M(A)|\)。只有一个终态、质量分别 \(3/4,1/2\) 时，两者分别为 \(1/8,1/4\)；常数 continuation 1 的真实差就是 \(1/4\)。因此不能因为 continuation 的 span 为零就丢掉折扣总质量差。

若需要把 E7 分拆为可解释的误差，使用共同辅助结果标签 \(w\)，保留真实耗时等足以确定折扣的信息。令

\[
K_k(w,z'\mid s,a)=
\Pr(w,E_{k+1}(s')=z'\mid s,a),\qquad
\bar K_k(w,z'\mid E_k(s),a)
\tag{E8}
\]

为两个**概率联合核**，总质量各为 1。真实及抽象的折扣函数分别为 \(b_k(s,a,w,z')\)、\(\bar b_k(z,a,w,z')\)，在两个支持的并集上均定义，并满足

\[
0\le b,\bar b\le\gamma_k\le1,\quad
|b-\bar b|\le\epsilon_{\beta,k},\quad
\operatorname{TV}(K,\bar K):=\tfrac12\sum_{w,z'}|K-\bar K|
\le\epsilon_{P,k}.
\tag{E9}
\]

这里 \(M(z')=\sum_w K(w,z')b(w,z')\)。如果 \(w\) 本身含实际 \(\beta\) 且两模型都用同一读出，则 \(\epsilon_\beta=0\)，折扣差异已由联合核覆盖；不应把同一误差再算两次。

对每个 \(z'\) 加减 \(\sum_w K\bar b\)，取绝对值再求和，有

\[
\|M-\bar M\|_1
\le\sum_{w,z'}K|b-\bar b|
  +\sum_{w,z'}|K-\bar K|\bar b
\le\epsilon_{\beta,k}+2\gamma_k\epsilon_{P,k}.
\tag{E10}
\]

所以可取
\(\eta_k\le\min\{2\gamma_k,\epsilon_{\beta,k}+2\gamma_k\epsilon_{P,k}\}\)。
如果直接测度误差更小，使用 E7 的直接上界。E9 比较的是联合 \((w,z')\)，不能用“折扣均值误差小 + 下一状态边际 TV 小”替代。

## 5. 值误差与 lift 损失：完整递推证明

设抽象终值绝对值不超过 \(G_{\max}\)，抽象每层平均净收益绝对值不超过 \(R_{\max,k}\)。令

\[
B_H=G_{\max},\qquad B_k=R_{\max,k}+\gamma_k B_{k+1}.
\tag{E11}
\]

非负测度质量至多 \(\gamma_k\)，故 \(|\bar V_k^*|\le B_k\)，任意固定抽象合法策略的值也有同一界。已证明的更紧统一界也可替代 E11。

定义

\[
e_H=\epsilon_G,\qquad
e_k=\epsilon_{r,k}+B_{k+1}\eta_k+\gamma_k e_{k+1}.
\tag{E12}
\]

**命题 3。** 在所有有关状态、全部合法动作都满足上述统一误差条件时，

\[
|V_k^*(s)-\bar V_k^*(E_k(s))|\le e_k,\qquad
|V_k^{\operatorname{lift}\bar\pi}(s)-\bar V_k^{\bar\pi}(E_k(s))|\le e_k
\tag{E13}
\]

对任意固定抽象 Markov 策略 \(\bar\pi\) 成立。因此

\[
0\le V_k^*(s)-V_k^{\operatorname{lift}\bar\pi^*}(s)\le2e_k.
\tag{E14}
\]

**证明。** 固定动作，首先把真实 continuation 换为 \(\bar V_{k+1}\circ E_{k+1}\)。由非负权重及归纳假设，误差至多 \(\gamma_k e_{k+1}\)。其余两步分别替换平均收益及折扣推前，误差不超过 \(\epsilon_{r,k}\) 和 \(B_{k+1}\|M-\bar M\|_1\)。相同菜单上的 max 是 sup 范数 1-Lipschitz，得到最优值的 E12。固定 lift 策略只需选择相同动作；随机编码策略做同一概率混合也保持上界。终层由 E6 开始，逆向归纳得到 E13。最后在真实最优值和真实 lift 值之间插入同一个抽象最优值，两项各至多 \(e_k\)，得 E14。这里不是把每一步的 \(2e_k\) 再累加；未来模型误差已经进入 E12。证毕。

展开式为

\[
e_0=\Big(\prod_{i=0}^{H-1}\gamma_i\Big)\epsilon_G
+\sum_{j=0}^{H-1}
 \Big(\prod_{i=0}^{j-1}\gamma_i\Big)
 [\epsilon_{r,j}+B_{j+1}\eta_j].
\tag{E15}
\]

空积为 1。初始分布及其编码推前相同时，对初始期望目标同样成立。

例如 \(\gamma_k=1\)、\(R_{\max,k}\le R\)、误差各有共同上界时，E10–E15 给出

\[
e_0\le\epsilon_G+H\epsilon_r+
(\epsilon_\beta+2\epsilon_P)
\left[H G_{\max}+\frac{H(H-1)}2 R\right].
\tag{E16}
\]

这是充分误差界，可能很宽；它不证明误差小或不存在 encoder 信息损失。signed payoff 下的 \(2B\,TV\) 常数不能普遍改为 \(B\,TV\)。单步双动作例中，模型预测两动作都为 0，真实动作值为 \(\pm3/8\)，每动作模型误差 \(e=3/8\)；选择模型并列最优中的较差动作，真实损失恰为 \(2e=3/4\)。检查器保留这项边界。

精确 hard menu、资源和停止合约是前提。小 TV 不能使一个偶尔超预算的动作合法；不能把不合法动作赋一个很小概率后套 E14。若另有跨轨迹质量期望约束或受限神经 actor 类，需要单独保持相应可行集，不能自动沿用无约束 Bellman selector。

## 6. 联合时钟：相同边际仍不充分

考虑两个同类状态下的 refine，\(r=0\)，后继 \(G(g)=1,G(b)=0\)：

| 核 | 两个等概率联合结果 \((\beta,z')\) | \(E[\beta G]\) |
| --- | --- | ---: |
| A | \((1/2,g),(1/3,b)\) | \(1/4\) |
| B | \((1/3,g),(1/2,b)\) | \(1/6\) |

两者的折扣边际、下一状态边际及平均折扣都完全相同，但 \(M_A\ne M_B\)，L1 差为 \(1/6\)。错误的 \(E[\beta]E[G]\) 对两者都给 \(5/24\)。若同一个合法 STOP 值为 \(5/24\)，A 应 refine，B 应 stop。

折扣标签可以对应 \(\delta=1\)、真实时长 \(\log2,\log3\) 的指数折扣；算术核对只对有理数概率、折扣和效用做精确计算，没有数值近似这些时长。固定步长 Euler 的代数仍见 §1，不能把随机时长先换成均值后套同一个分母。上述错误即使在原仿射目标、没有 entropic 风险项时也成立。

## 7. 本地数学核对、身份与尚未闭合的现实条件

脚本为 [check_affine_state.py](encoder_state_sufficiency_20261220/check_affine_state.py)，只使用内嵌有理数和 Python 标准库；输出采用 exclusive-create，拒绝覆盖。五组内容是：不同联合律但相同 \(r,M\) 的算子一致；相同边际而时钟相关不同；signed TV 系数及 \(2e\) lift 界达到；不同总质量的测度约定；两步 reward/discount/terminal 误差递推。没有读取任何已有科学数据、checkpoint、自然评分或模型输出。

本次只执行一次，五组均 **PASS**，结果在 [RESULT.json](encoder_state_sufficiency_20261220/RESULT.json)：

| 数学核对 | 精确结果 |
| --- | --- |
| 联合律不同但折扣推前一致 | 联合 TV 为 1；9 个 continuation 向量的备份均逐分数相等，refine 值均为 \(3/8\) |
| 相同边际、不同联合时钟 | 两个边际 TV 均为 0；refine 值分别 \(1/4,1/6\)，以 \(5/24\) 为 STOP 值时选择相反 |
| signed TV 常数及 lift 系数 | 每动作误差 \(3/8\)，lift 损失 \(3/4=2e\)，两个界均达到 |
| 不同质量的次概率测度 | L1 与单原子事件差均为 \(1/4\)，half-L1 只有 \(1/8\) |
| 两步 reward / discount / terminal 误差 | 真值 \(237/256\)，参考值 \(7/16\)，差 \(125/256\)；精确参考值上界给相同递推界，粗几何界为 \(141/256\) |

检查源为 **8,815 bytes / SHA-256 `13f95ebd21f7606ae5a2144bec2bed0b79828d8a7cd56d17700ddf44ced1fd2f`**，运行前后字节相同。Python 3.12.16；五组算术阶段 wall **0.000729607 秒**、CPU **0.000727603 秒**。这两个阶段计时不含进程启动及结果序列化/写盘；exec 工具对该命令另报告 wall_time_seconds **0.031052986**，不能将外层计时与内层计时相加。没有 GPU、云、模型调用或训练步骤；这是手工有理数 fixture 的数学检查，不是媒体实验、独立自然任务评估或既有科学数据的复现。代码在执行前写入本地，未声称执行前已外部预注册。

这些定理不要求像素可重构，也不证明当前 encoder 已经充分。实际连接仍需真实且固定版本的联合执行核、任务评价与成本时点，以及对所有有关历史和动作的编码误差覆盖；训练数据上的平均 reconstruction loss 不是 E6–E9 的统一界。更新 encoder、generator、偏好状态或菜单后，必须重新建立这些条件。条件成立后的有限内层最优性，与神经网络参数的全局优化，是两个不同问题；本文没有给后者新增保证。
