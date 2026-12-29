# 有限 K 的实际 greedy 策略损失与穷举实验：补充独立 peer

## 结论和审阅范围

本报告补充上一份 `finite_commit_and_current_parent_readiness_v1`，不覆盖或改写其报告、来源快照和 ready draft。全文审阅根新 `FINITE_COMMIT_RESET_ZH.md` 的新增第5节及其上下文，并全文静读 `finite_commit_experiment.py`。

| 原件 | 完整字节身份 |
|---|---|
| 新理论全文 | 9,470 B / `9cde36856d97263c6a92a482ac843df639e84c7c2fc59c26394da73f7cd88236` |
| 实验脚本 | 11,091 B / `e4e547ba338cab68e1ccad27c528de2b426dcf0145e03137b0558a257ae3e7b5` |

结论是 **ADMIT_CONDITIONAL_SOURCE_ONLY_NUMERICAL_DIAGNOSTIC**：在脚本固定的四个有限案例和明示浮点诊断范围内，未发现需要修改数学或枚举路径的确定阻断。新增的策略损失界成立。这里没有运行脚本、导入其模块、调用任何算子或做新科学实验；仅有完整文本阅读、AST、字节 pin 和文件复制。所有 actual 保持 null。

实际运行还需外围的既定 private CPU600 carrier 提供硬截止、资源限制、完整正常请求/源码身份/日志及实际产物收回。脚本本身没有这些全部职责，本报告不把它的合作式计时和普通文件 close 说成严格独立运行、断电耐久或失败前缀完备的载体。

## 1. 新第5节的证明完整成立

令 `F_k` 为完整选项最大备份，`T_k^π` 为固定部署策略实际选出的备份，二者使用同一冻结概率律、费用、状态图及盒。候选在所有有限状态上满足

\[
\|\widehat V^k-F_k(\widehat V^k;\widehat V^{k-1})\|_\infty\le\varepsilon_k.
\]

在候选值处，固定策略的完整选项差距为

\[
0\le F_k(\widehat V^k;\widehat V^{k-1})
-T_k^\pi(\widehat V^k;\widehat V^{k-1})\le\eta_k.
\]

因此，不论候选残差的符号如何，三角不等式给

\[
\|\widehat V^k-T_k^\pi(\widehat V^k;\widehat V^{k-1})\|_\infty
\le a_k:=\varepsilon_k+\eta_k.
\]

固定策略真实值 `W^k` 仍逐层定义。对 Stop，选中算子不依赖延续值；对 reset，只依赖低层且为1-Lipschitz；对 flow，只依赖同层且为 `γ` 收缩。故令 `D_k=||Vhat^k−W^k||∞`，有

\[
D_0\le a_0+\gamma D_0,
\qquad D_k\le a_k+\max\{D_{k-1},\gamma D_k\}.
\]

与上一节同样的分支反证得到

\[
P_0=\frac{a_0}{1-\gamma},\qquad
P_k=\max\{P_{k-1}+a_k,a_k/(1-\gamma)\},
\qquad D_k\le P_k.
\]

真实最优值对该可容许策略有 `V^k≥W^k`，而候选至最优值误差不超过 `B_k`。逐状态相加得

\[
0\le V^k-W^k\le B_k+P_k.
\]

若 `ε_k≤ε`、`η_k≤η`，两条层递推分别给

\[
B_k\le\frac{\varepsilon}{1-\gamma}+k\varepsilon,
\quad
P_k\le\frac{\varepsilon+\eta}{1-\gamma}+k(\varepsilon+\eta),
\]

所以原新增式 `(2ε+η)/(1−γ)+k(2ε+η)` 正确。这里的 `π` 在从候选提取后必须固定；不能一边求它的真实值一边重新 greedy 并把新结果仍称同一策略。

Stop、flow、reset 都是必要选项。只对 flow 做最优化而遗漏两个障碍，不能用该 `η_k` 合同。候选、最优值、部署值必须同在前文共同盒，状态和条件律保持冻结。共享 θ 是否能自由拼接不影响对一个已经实际生成、可容许且固定的策略进行这个验收；但网络拟合误差或少量样本平均误差不能冒充这里的统一 `ε_k,η_k`。

上一份 peer 的实际接触反例和分层盒条件仍保留。新第5节没有解除连续验证的接触/可测选择/闭环适定条件，也没有把此有限模型等同于 ordinary paid-cubic J。

## 2. 原实数一步备份的实现关系

`backup` 对两项完整 count 计算 `p_i=c_i/Σc`，均值和完整中心方差均使用两项。源码的右侧为

\[
m-\frac{\beta s}{\sqrt{1+s/h}+1}+hr.
\]

因为 `h>0`，精确实数恒等式

\[
h(\sqrt{1+s/h}-1)=\frac{s}{\sqrt{1+s/h}+1}
\]

成立，因此这里正确实现原风险项，而没有多乘或漏乘 h。该有理化通常避免小方差时直接相减，但本报告没有把它的机器值宣称与另一计算顺序逐词一致。

隐式左侧为 `(1+hρ)u+hλ logcosh(u)`；Newton 导数为 `1+hρ+hλ tanh(u)`，符号正确。下上端点为 `[−M_max,0]`，包含每层盒，根后再由 `one_layer` 检查本层盒。代码使用带 bracket 的 Newton，越界时回到中点，最多32步；没有发现选择方向或 bracket 更新相反的问题。

`logcosh` 使用 `|u|+log1p(exp(−2|u|))−log(2)`，与实数 `logcosh` 相同。它和 `sqrt/tanh` 都来自本机 `math`，不是向外舍入区间库。根残差 `2e−15` 是所计算浮点函数的停止条件，不是对真实超越函数误差的证明。

固定四案例的 `ρ>λ≥0`、`h>0`、`β≥0`、合法 reset 索引、两状态概率总质量正以及盒内 Stop 都可以直接从常量读取。`cases` 还检查 `βM_max≤1`、容量和费用界。这个实验不是面向任意外来输入的验证库；未要求它为未声明的状态数、负 beta 或变长 counts 自动提供通用拒绝协议。

## 3. 逐层不动点与所有平稳策略

`one_layer` 使用 Jacobi 同步更新：每个 state 的 flow 都读取同一个旧 `current`；reset 只读取固定的 `lower`，不会误读本层下一状态。每次从本层下界常量启动。未给 policy 时，对完整 options 取最大；给定 policy 时，保留该 state 的固定动作编号。每次迭代都保留 Stop 和 reset 值而不是把它们伪装成流时长。

原 action 编号逐字一致：0 Stop；1 flow0；2 flow1；正层额外的3为 reset 到 k−1。零层不生成编号3。

`evaluate_all` 枚举两状态上的完整动作选择。零层有 `3²=9` 个策略，正层每层有 `4²=16` 个。它对每个已有低层联合策略继续拼接本层16种选择，所以每例的联合策略数分别为

\[
9,\quad9\cdot16=144,\quad9\cdot16^2=2304.
\]

不是只在最优低层上枚举高层。它把低层策略求出的值缓存并作为该完整历史的 lower，故每个高层联合策略沿用正确的低层策略。每例评估2,457个联合前缀，四例共9,828个。按 state 分别保存的 maximum witness 可以不同；脚本没有把两个不同 witness 拼成未经求值的某个联合策略。

这里的“所有”只指该完整、两状态、rank0..2、固定动作/费用/条件律的平稳确定策略。前文条件定理解释其 Bellman 值为何覆盖相应可拼接历史策略类；数值枚举本身不证明真实神经策略或原 generator 的全域最优。

## 4. 有限 flow 深度展开

`finite_expansion` 的键为 `(k,depth,state)`。reset 减 k、不减 flow depth；flow 保持 k、减 depth。每条递归边严格降低这两个非负整数之一，不会形成同层零时长循环。depth0 仍比较真正 Stop 与剩余有限次 reset，因此尾部不是把未耗尽的 reset 强行删掉。

令 `U_{k,n}` 为展开值，`D_{k,n}=||V^k−U_{k,n}||∞`。相同盒和单调性给

\[
D_{k,0}\le M_K,
\qquad
D_{k,n}\le\max\{D_{k-1,n},\gamma D_{k,n-1}\}.
\]

按 n 和 k 归纳，`D_{k,n}≤γ^n M_K`，与源码使用的 tail bound 相符。脚本测试 depth 为0、1、4、16、48；最大递归链在本固定案例远低于通常 CPython 递归上限。

这是独立于 `one_layer` 的递归控制流和有限尾部定义，**仍复用同一个 `backup`**。因此不能据二者相符声称标量算子原实现或 libm 舍入已经得到独立实现认证。

## 5. critic 残差与真正固定 greedy 策略值

`residual_study` 为每个 rank 的两个状态构造并裁剪三个幅度的候选。候选的低层也是候选低层，而不是偷换真实最优值。`all_opts` 包含原所有选项；统一残差取两状态最大绝对值。

根据候选选出的 `greedy` 在该层固定传入 `one_layer`。求部署值时使用 `selected_lower`，它是前一层同一部署策略的实际数值求解结果，而不是候选低层、最优低层或教师动作标签。这个接线使 `evaluated_greedy_policy_values` 确实对应整条选定策略。

代码对本机算出的选项用完整 `max`，所以本机选项意义下 `η=0`；B 和 P 此时数值递推相同，`value_plus_policy_bounds` 保存两者之和。它还检查两状态的实际策略损失与误差界，并允许明确的浮点容差。这里没有以共享 θ 学习或真实 actor 推理冒认数学枚举；输出相应字段为 null。

应在实际解释中保留这些边界：

- 本机 greedy 不证明对精确实数选项也有 `η=0`；近 tie 时需要另加经过证明的算子误差转换。
- 浮点残差和迭代差是数值观测；`2e−10`、`3e−10` 的断言余量不是已证明的统一 machine error。
- `optimal_values` 是迭代得到的数值近似，枚举值也使用数值不动点。报告已设置 `machine_error_bound_proved=False`，不能在外围 publication 中删除这条边界。
- 任一 coverage 或数值断言失败应保存为本次实际失败，不得自动删除该案例或扩大容差后把原任务重标通过。

## 6. 有限算量、资源与持久化边界

固定结构下，`one_layer` 总调用数为：主 Bellman12次，联合策略9,828次，三组 greedy 策略36次，共9,876次。每次至多3,000 sweeps，每 sweep 对两状态两流动作做4次 backup。因此脚本的结构上界为29,628,000 sweeps和118,512,000次这一路 backup；此外 residual 原选项评估144次、有限展开至多3,312次 backup。每个 backup 的循环最多32步。这些是源码计数，不是本次实测调用或时长。

实际收缩率最多为 `2/3`，所以精确实数迭代远早于3,000步终止；这不把某一云机器的时间或浮点停止行为预填成成功。脚本的 guard 在主 case 和每次迭代的32-step间隔检查 `START+240s`，但没有 OS signal、RLIMIT、CPU affinity 或强制终止子进程，也没有在每次超越函数调用内检查时间。硬时限必须来自外层已审 carrier。

成功产物用 `open('xb')` 创建，不覆盖已有 `FINITE_COMMIT_ACTUAL.json`，打印完整 bytes/SHA。它没有 `fsync(file)`、`fsync(directory)`、显式 source-before/after 或失败时的产物封存。因而：

1. 可以在既定 private CPU600 合同下作为有限数值 child 执行。
2. 它不能单独充当完整 durable 原 host normal/保存读回载体。
3. 外围必须实际保留源 pin、正常请求、环境/资源、完整 stdout/stderr、exit、成功文件完整字节及收回身份；若要求断电耐久 ACK，须由明确外层代码提供。
4. 本报告没有审阅尚未提供的新 carrier，不能把上述外围能力记为本脚本已实现或已运行。

这些是执行合同边界，并非要求改动本次冻结数学。任何后继外壳应保持这11,091字节源的身份，并区分数值诊断与原普通生成实验。

## 7. 16390 的最短前置仍按原 ready draft

上一报告的 ready 输入和 normal 在本包 `preserved_drafts` 逐字复制，并保存原来源 pin；原文件没有改动。

- draft input：470 B / `8494625d0f19562912cae8f8e1ac9ad358c69bffe8b5eab4e4af5e807768bfc6`。
- draft normal：1,099 B / `a022ad1bd0d0aa1b4b0b986afa35b2a32258972964d853ce16489e309bef067a`。
- 预期 producer identity：`bf23179d36c92798f242a2ef608e3262d7b4b3c316e6750d3a67c4f7c7fb9066`。

根可先实际 draft，随后按真实两 F normal/archive/frontier/ACK、当前环境、native 和源证据填写六个 root flags。四 evidence 槽各≤4 MiB；没有新增全局40aa硬门，也没有要求新跑 foundation F。真正 producer 后必须有原完整 consumer actual，再接 f150 五关系补充准入。根已接管实际 draft 与 f150 安装，本补充 peer 不启动它们，也不更新尚未读到的 actual 状态。

`READSET.json`、`SOURCE_REVIEW.json` 和 `HANDOFF.json` 给出原字、条件结论及 null actual。上一份反例、原准备材料与全部已保存原件继续保留。
