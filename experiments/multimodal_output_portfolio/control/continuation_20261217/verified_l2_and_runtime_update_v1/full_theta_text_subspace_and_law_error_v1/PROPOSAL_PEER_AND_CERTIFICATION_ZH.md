# 已保存 L2 proposal 的独立审阅与有限可行证书设计

## 1. 结论

不能把本次真实不回退失败归因于“清理后代理不回退已经为负”。对完整保存的 96 个 after-cleanup nonregression F64 word，只作反序列化和标量计数，结果是：**24 个文本零、72 个正、0 个负**。

另 96 个完整质量 residual 有 22 负、24 零、50 正，最小为 \(-8.189110368714572\times10^{-8}\)。这说明保存的最终线性预测仍未达到全部目标缺口；它不证明原科学问题不可行。

16 个 Hildreth iterate 的保存 minimum_residual 均为负，最后为 \(-2.3181015701271603\times10^{-9}\)。这些是缩放后的 291 行、清理前 iterate 的残差，不能与清理后原单位 nonregression 残差混为一谈。原代码明确 finite_not_converged_solver=true、local_optimality_claimed=false，没有宣称收敛。

可在同一 represented 线性约束下构造一个可独立核对的弹性可行输出：确证最终 \(c\) 的 \(\ell^1\) 与 \(Ac\ge0\)，再用精确最小必要 slack 重设 \(\tau\)，并重构 canonical 正负系数。这个证明不改变实际质量要求，且**不把弹性可行 t>0 当作科学恢复成功**。

本文仅静态推导；没有重算 GᵀB、执行求解器或生成新候选。

## 2. 读取身份与具体保存事实

源：L.l2_restoration.py，Git 542e83a7e44e3110876f9c5a929a052cbdde7fcc，新增复核 315–566；完整源码已有此前独立 source/contract peer，正文不修改。

实际 FINITE_PROPOSAL.json：

- 1,127,358 B；
- SHA256 4b5d0c140f0dbe3477b3c83ee8a419aae017f7f9ef1a317337e8ee4ccc4994b3；
- Git 097aae73d35cf00db210e857c769408d5d3bf2f7。

整文件只做字节身份；本轮语义读取集中于保存标量、192 个 after-cleanup residual、16 个 iterate 的标量与源码。不声称独立重建 2,304 个收缩或 39,701,904 个 native gradient word。

| 保存字段 | 实际值或含义 |
|---|---|
| gamma | \(2^{-10}\) |
| exact_scaling_checks | 2,401：原程序保存声明 |
| outer_steps / sweeps_each / rows | 16 / 16 / 291 |
| row_visits | 74,496 |
| nonzero_row_updates / zero_row_visits | 68,352 / 6,144 |
| cleanup exact \(\|c\|_1\) | \(16816223817095483385/2361183241434822606848\) |
| normalization_divisor | \(1/1\) |
| post-cleanup nonreg violation | 0 |
| post-cleanup full quality violation | \(8.189110368714572\cdot10^{-8}\) |
| solver global/local optimality | false |
| endpoint menu | 1、1/2、1/4 |

记录8b8fa6只解码保存 word，没有计算 \(Ac\)。因此“保存的 72 个数为正”不等于已精确证明 represented 矩阵与系数的 72 个点积为正；两者之间仍需独立的有限数据证书。

保存的 continuous 与 fine 代理 change 完全复用同一行，是源码预先声明的 fine_uses_continuous_proposal_only，不代表实际 fine gate 被省略。保存 legacy 的线性预测使用旧固定 counts。

另在 ROOT 已保存的端点诊断中，\(\lambda=1\) 的三 law \(\kappa\) 通过数为 24/24/31，不回退通过数为 30/30/29；原 baseline 的 \(\kappa\) 通过数为 16/16/32。三个端点均保留 CELL_EXIT、PARTITION_UNCHANGED、thetaF=null。此处沿用 producer 保存事实；独立 data receiver 是否正常通过由 ROOT 另行记录，本文不预填。

## 3. 原 represented 约束的精确定义

把保存 F64 矩阵逐 word 视为精确二进制有理数，展开到 96 行，记为 \(A\in\mathbb Q^{96\times48}\)。文本行是结构零；fine 行采用原 continuous 代理行。记原保存 F64 deficit 的精确解释为 \(\widehat\delta_i\ge0\)，\(t_0=\max_i\widehat\delta_i\)，\(\gamma=2^{-10}\)，\(\tau_0=t_0/\gamma\)。

原局部模型为

\[
\begin{gathered}
c=u^+-u^-,\quad u^\pm\ge0,\quad
\sum_j(u^+_j+u^-_j)\le1,\\
Ac\ge0,\qquad Ac+\gamma\tau\mathbf1\ge\widehat\delta,\qquad
0\le\tau\le\tau_0.
\tag{9}
\end{gathered}
\]

它对应原 291 个半空间。零系数与 \(\tau_0\) 是显式可行锚点。模型缺口 \(\widehat\delta\) 是原 represented deficit；原 exact \(\delta=\max(\kappa,Q_0)-Q_0\) 和实际 96 行验收仍是另外的对象。若新版本改用 exact deficit 或向上包围，也须明确新合同，不能把它说成原矩阵未变。

清理只证明了 represented \(c\) 的 \(\ell^1\) 上界，没有保证质量不等式。它还涉及 RNE 的 \(c_j=\operatorname{fl}(u^+_j-u^-_j)\)，所以不能把这个 \(c\) 无条件替回旧保存 parts 的实数差。

## 4. 保持原约束的精确弹性可行证书

对一个最终 represented 系数 \(c\)，先用精确有理数验证

\[
\|c\|_1\le1,\qquad v=Ac\ge0.
\tag{10}
\]

定义

\[
\tau_{\rm req}
=\max\left(0,\max_i\frac{\widehat\delta_i-v_i}{\gamma}\right).
\]

由 \(v_i\ge0\) 和 \(\widehat\delta_i\le t_0\) 立即有 \(0\le\tau_{\rm req}\le\tau_0\)。取最小的、不小于 \(\tau_{\rm req}\) 的非负 finite F64 \(\bar\tau\)。由于 \(\tau_0\) 本身是可表示的上界，必有 \(\bar\tau\le\tau_0\)。

再取 canonical parts

\[
\bar u_j^+=\max(c_j,0),\qquad
\bar u_j^-=\max(-c_j,0).
\]

这些数在 F64 中精确可表示，其实数差正是 \(c_j\)，和为 \(\|c\|_1\)。因此 \((\bar u^+,\bar u^-,\bar\tau)\) 精确满足式 (9) 的全部 291 行。最后把每行 rational margin 全部保存，可独立逐行验收。

这只是系数表示与必要 slack 的修复，不修改原方向 \(Bc\)。若 \(\bar\tau>0\)，完整目标仍未满足。即使 \(\bar\tau=0\)，结论也仅是 represented 代理；实际原门仍须独立验收。

若某个精确 \(v_i<0\)，单纯沿零方向缩小不解决硬不回退：任意 \(s>0\) 都有 \(A_i(sc)=s v_i<0\)。因此不使用未经证明的二分单调性或“足够小自然可行”说法。零方向可作弹性模型 fallback，却不能在 baseline 有原 \(\kappa\) 缺口时称为完整科学恢复点。

## 5. 固定预算下的可行返回规则

下一独立版本可以保持原 16×16×291 数值 proposal 轨迹，另维护一个“已被精确证明的最佳弹性点”，不把未认证 iterate 当作约束满足：

1. 初值为 \(c=0,\tau=\tau_0\)。
2. 对预先固定的每个 outer iterate，执行相同有界 cleanup，保存完整系数。
3. 精确核 \(\ell^1\) 及 96 行 \(Ac\)。若有负 nonregression，保留拒绝记录。
4. 对通过者按第 4 节重构 canonical parts 和向上 \(\bar\tau\)，逐行核 291 个不等式。
5. 按最小 \(\bar\tau\)、固定最早 ordinal 决胜，保留整个有限家族。没有更好认证点就返回模型锚点，并明确其 t>0 和实际未恢复。
6. 此后才进入预先固定的三实际端点与全部原门；不能把代理证书替代它们。

这不是无界 active-set 或求解器自动重试；原 74,496 次 visits 不增加。新增最多 16 组 \(96\times48\) 精确点积，即 73,728 个有理乘积，另有系数转换、slack 与逐行验证，需在新数据/运行预算中单列。是否在固定实际时间帽内完成仍需 ROOT 审核后验证，本文不预填耗时。

该方案修复的是“返回对象有没有明确代理可行证书”，不保证找到 t=0。若最终旧 \(c\) 已满足精确式 (10)，第 4 节可直接为它提供证书；这不会消除本次实际不回退负项，不能声称已修复模型方法。

原科学结果和候选选择保持。对旧保存 iterate 作新选择若用于下一实验，也要作为预先冻结的新版本，不能后验改写原实验赢家。

## 6. 可审查的有限子空间下界

在式 (9) 中，取任意 \(\lambda,\mu\ge0\)，\(\sum_i\lambda_i=1\)。由质量及不回退约束，

\[
t\ge\lambda^\top\widehat\delta
-(\lambda+\mu)^\top Ac
\ge\lambda^\top\widehat\delta
-\|A^\top(\lambda+\mu)\|_\infty,
\quad t=\gamma\tau.
\tag{11}
\]

最后一步用 \(\|c\|_1\le1\)。所以

\[
L=\max\left(0,\lambda^\top\widehat\delta
-\|A^\top(\lambda+\mu)\|_\infty\right)
\]

是 represented 48 方向问题的有效下界。给出精确 primal \(t_{\rm cert}\) 和此精确 dual 下界，即得到可复核 gap；不要求先相信某个浮点 LP/QP 宣称收敛。

若 \(L>0\)，只能证明**这个固定 represented 基与约束**不含 t=0；不能证明全 θ 不可行，也不能证明原真实离散问题不可行。若 \(L=0\)，并不证明 t=0 可达。

Hildreth dual 是欧氏投影问题的 dual，不直接等于此 LP 的最优 dual。不过从其非负 quality/nonreg 分量构造任意 \(\lambda,\mu\) 并按上式验算，可以得到合法但可能很弱的下界；需要保存归一化、符号及实际有理结果，不能引用其名称代替证明。本文未执行这项数据计算。

## 7. 为什么代理可行不自动升级为实际可行

令 \(g_i\) 是某明确光滑实数代理在 \(\theta_0\) 的导数。若某方向 \(d\) 满足所有相关一阶不等式，并有已证明的 remainder 界，则可以给出局部充分条件。例如

\[
g_i^\top d\ge m_i,\qquad
|S_i(\theta_0+s d)-S_i(\theta_0)-s g_i^\top d|
\le \tfrac12 H_i s^2\|d\|^2.
\]

若还独立证明实际与代理的变化差 \(|E_i(s)|\le e_i(s)\)，则

\[
s m_i-\tfrac12 H_i s^2\|d\|^2-e_i(s)\ge0
\]

足以保证该实际不回退行。要跨过原 \(\kappa\) 缺口，右侧还必须至少为对应 exact deficit。文本等号通过结构保持，不要求不存在的统一正 margin。

当前没有这些全部 remainder 界。尤其实际 codec/Hamilton 边界使 \(e_i(s)\) 未必是 \(O(s^2)\)，全支持 text 对 adapter 也有真实约束。故不能从 \(Ac\ge0\) 推本次 actual 不回退应该通过。式 (1) 的 exact 数据分解是定位差异的下一步，不是更换阈值或事后挑 context。

## 8. 建议先验收的具体对象

数据层先独立证实三端点全部 288 个质量位置，分离媒体项和概率项，保留 unavailable 与所有负项；它不解因果参数来源。

数值方法层先提供 represented \(A,c,\widehat\delta,\gamma\) 的精确约束证书及 gap。需要改变方向时，采用已证明保持文本的坐标结构；投影基后重算 \(G^\top B\)，不沿用旧收缩。

模型层继续对真实三 law、全原阈值、θ0 不回退、完整文本字节、domain、动作和舍入后 L2 执行原门。旧 heldout 曝光不可用来扩展后验选择菜单。无完整共同 θF，继续保存负结果，不宣称 blocker 已关闭。
