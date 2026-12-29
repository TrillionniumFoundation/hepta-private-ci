# METHOD 静态数学审阅

日期：2026-12-28。审阅者：theory_sources 子任务。

## 对象与结论

本次只读完整审阅同目录 METHOD_ZH.md：26916 字节，SHA-256 为
`5a43e159a029fcb2698e0d80fc5fd9db7de54e44b8a4cb5aea8dcf1bd75f96c6`。
审计起点 dcf21de7635ae7f295f87748bee040bc49f62bd5 不代表该新增文档的 Git commit 身份。

**结论：在文稿明确列出的条件范围内，以下数学主张与接口区分通过复核。**
没有修改 METHOD，没有运行新实验，也没有把公式审阅当作自然媒体质量、全部仓库事实或机器误差合同的验证。
以后修改 METHOD 须重新绑定其字节身份，不能将本记录当作新版本的审阅。

## 1. categorical、Gaussian 与控制语义

混合指数矩 sum(w_a M_a) 不小于 min(M_a)，负对数单调递减，故随机选一个动作的 CE 不超过最佳单动作。
等号恰要求所有正权重落在最小指数矩的动作上。
所声明的有限时域、充分状态、可测固定 kernel、有界效用、非空可测有限动作集合及完整反馈策略类下，
固定编号打破并列给可测确定反馈。文稿没有把它误写成受限神经 actor 的 argmax 必然最优、
全部请求必须用同一模态，或包含跨路径约束时仍无条件成立。

Gaussian 数值正确：单个 N(1,1) 在 eta=1 时 CE=.5；两个独立收益的 .5/.5 线性组合方差为 .5，CE=.75；
事先独立随机选一个的 law 仍为 N(1,1)，CE=.5。
独立 Brownian 共享时钟、固定非负份额和为 1、单位时长时，均值与方差均为 1，CE=.5。
兼容单位、组合评分与不同物理消费的限制已保留，没有冒作自然媒体实测收益。

## 2. BSDE/跳跃约定与连续 HJB

BSDE 负 driver 漂移与候选 HJB 中生成元加 driver 的符号相容。
b 表示未补偿前向跳跃之间的漂移时，有限强度重置生成元项 lambda*integral[V(R)-V]Q 正确；
补偿前向表示须同步改漂移。first-passage reset、STOP obstacle 与不完备 martingale 表示没有被自动包含。

连续 entropic HJB 的风险项为 -eta*|sigma^T grad V|^2/2，符号正确。
sigma=sum(a_m sigma_m) 时，M=D^2V-eta*grad V grad V^T 给出
(1/2)sum(a_m a_n tr(sigma_m sigma_n^T M))；不能删除 Hessian。
在 b、r 对控制仿射的范围内，M 负半定是凹性的充分条件，实际必要条件只涉及可行方向与 sigma 张成的方向。
额外成本曲率须另计；标准 QP 的说法只适用于二次目标和相应 QP 约束。
新增非二次成本或非线性约束后，单有凹性并不足以继续称为标准 QP。

独立时钟块 [sqrt(a_m)sigma_m]_m 的协方差对 a 线性；漂移和 reward 亦仿射、可行集紧多面体时存在极点最优，
平局可形成最优面。相关 Brownian 不能沿用无交叉项结论。
Y=exp[-eta(V+integral r)] 的漂移为 -eta*Y 乘该动作残差，任意可行控制下残差非正，
在可积条件下为 submartingale；最大化反馈为 martingale，分别给价值上界和取等。
充分 Markov、C^(1,2)、适定 SDE、边界/终端、可测可行 selector 与积分/UI 条件均不可省略。

## 3. root 聚合与完整训练梯度

固定原始输入 law 的 root 指数矩不同于平均 conditional CE。
encoder 参数依赖放入路径及策略 law，不能将编码后的变化分布当成固定输入 law。
有限正路径 law 的完整梯度为 tilted expectation of [grad C+grad log q/eta]；遗漏 score 会丢掉 law 导数。
eta=0 是另立的期望 profile。

采样条件包括冻结参数快照、输入 law、目标、正风险参数、共同支持和合法微分交换。
分区与其梯度的均值无偏，不推出有限批次比值无偏。
固定成本下界 l、上界 u 与 W=exp[eta(C-l)] 下，b=1 baseline 的范围改善成立，仍不消除随机分母偏差。
Z/L 的极小点与内点驻点等价已限定为固定 eta/l/目标/输入 law 与同一可行参数集；
添加相同正则或 weight decay 不自动保持等价。
评价估计、oracle 真值、通用统计资格和实际 HCSN 接线均明确分开。

## 4. HCSN affine map 与盒保持

三角 ODE 解给出所列 d_a、d_b、g、r_a、r_b；lambda=kappa 的差商极限为 Delta*exp(-kappa*Delta)，g 极限正确。
四个边界的导数分别为 .5、-hit、非负、至多 .75*(.75+.25-1)=0。
固定 rates、非负有限时长的唯一 ODE 流保持 [0,1]^2。
有限次依赖历史的 sample-and-hold 选择以归纳保持乘积盒，未选模态及合法 STOP 保持原值。
它不推出 encoder/readout 全部有界、反馈全局收缩、input-only 并行 scan 或 F64 精确盒保持。

## 5. HIA 局部误差与反馈损失

本审阅按 CE(x+k)=CE(x)+k 理解常数平移性质。
同一 x in [l,u] 下，TV<=delta 给指数矩差至多 delta*(exp(-eta*l)-exp(-eta*u))；
正矩下界 exp(-eta*u) 给文稿的 log 比值界，再用 payoff 方向 1-Lipschitz 加 epsilon_x。
相对矩误差 rho<1 的附加项 -log(1-rho)/eta 正确。
范围须覆盖 r+v，且对数、乘除、格式转换和 eta 表示误差需另行计入。

真实 action CE 非扩张，终端与局部统一误差给有限 H 的 E_t 累计界。
同一估计 action table 及一致规划/执行下，hatV 与最优值、所选策略真实值的误差分别至多 E_t，
故策略损失至多 2E_0。rho_t 近优选择只在一侧递推累计一次，得到 2E_0+sum rho_t。
独立的 max 数值误差不能冒充一致 action 选择的 rho。

这是递归 CE 价值差，不是逐实现路径收益差。
相同合法 mask、完整状态语义、全部可达状态及实际 continuation 的统一覆盖不可省略。
随机 action 需逐支持动作近优或混合风险算子的直接界；固定输入 law 的外层 root CE 保留同界。
滚动重规划或 kernel/目标/时域改变须重新满足合同；另给的新旧算子统一差可并入局部误差，
但这不会自动恢复失效的旧模型计数。

## 未覆盖范围

本记录不证明 learned encoder/belief 已足够 Markov，不证明一般 NDU 已有解或比较原理；
不证明自然连续输出具有已知完整有限支持，不证明 C2 计数可跨任意模型更新复用；
不验证部署速度、全部资源成本、自然 decoder 质量、泛化或神经优化全局收敛。
它不替代实际 qualification、源码独立审阅、Colab 回执及 manifest，
也不重新核验全部引用的历史归属或全仓叙述。固定 hash、显式条件与本节限制共同组成审阅结论。

## 最终措辞增量核验

最终版仅将 QP 条件明确为二次目标、相应 QP 约束和已验证凹性，并明确非二次成本/非线性约束应按实际控制问题求解。
已静态核对该增量；将这一处还原后，全文 SHA 恰为此前完整审阅版本 ea95b0dd6e826df84b2edc966a13289a378f188b77279a2e27ff3ddc4eee6aea。
因此本次更新有明确的差异核验，并非仅更改审阅对象 hash；未新增实验或修改 METHOD。
