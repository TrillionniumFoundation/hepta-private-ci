# JointOwner 的 pending／receipt 信息时钟与原递归 NDU

状态：数学推导与接口合同；尚未运行本稿的新异步控制器。读取基线为 `1eae859c89457baaaa51ecaa8a1913b37c08a3ee`。不修改旧实验、原始费用、原参数或冻结源码。

## 1. 本次增量与当前实现边界

已有条件 Bellman、有限树校准、encoder 抽象、随机时长的决策时刻目标及确定等待分析继续适用。本稿不把它们重新列为新定理。新增的具体问题是：**真实准入后到权威 receipt 之间，哪些事件真的进入控制器信息；如何保持原逐槽 `H^{-1}Phi` 目标来消去无动作的 pending 子树；恢复后怎样保持这一条件状态。**

当前 `PaidDecisionAdapter.execute_admitted → ConditionalSelector.select → QualifiedStochasticRunner.run` 是同步链。原生程序通过 `Popen.communicate(timeout=45)` 返回后才解析；`wall_seconds` 在退出路径记录。`ConditionalSelector` 明列 `no_intermediate_external_observation=True`。因此当前 owner 的 `pending` 是事务状态，不是一条已经采集的生存时间条件核。[S1–S3]

原 `CellLaw` 使用固定 past-feature cell、排除当前 capture 的 train 支持，保留同一 train capture 的四帧 video 误差向量；image 使用 cell 均值点估计且风险为零。原图只在最后 generation 槽揭示风险，其余计划路径确定。它没有“新生成内容、运行 age、失败和费用”的联合观测表。[S4–S5]

本轮真实适配器可先把这个原经验响应绑定到实际四成员状态、费用和恢复；这闭合的是接线和防陈旧使用。若新请求要求 generated-prefix conditioning 或 pending 期间重决策，而没有相应联合核，应返回 `UNSUPPORTED`。不能重用原 cell 分桶冒充动态校准。

## 2. 三类信息必须分开

| 时点／对象 | 可以进入控制状态的内容 | 不由此获得的内容 |
|---|---|---|
| 已准入 query | 该次允许读取的 past 特征、固定模型／law／objective 版本、真实预算、已提交前缀 | 当前请求的未来 target、未付费模型输出 |
| 权威 receipt | 已发生的完成／失败状态、被公开的输出特征、已结算费用、声明边界内的耗时、完整 owner successor | 未提交的私有中间 Tensor、尚未产生的未来反馈 |
| 新外部观察 | 在声明时刻确已到达的新帧、用户反馈或环境结果 | 离线 scorer 事后能读到但在线尚未获得的标签 |

已知完整初始输入 `X` 的确定性模型输出满足 `sigma(X, output(X))=sigma(X)`；这是已有条件设计的边界。若策略只获准读取付费粗特征，后续计算可扩充这个受限接口，但须记录成本和暴露时刻，不能叫作新的外部随机证据。[S6]

执行 checkpoint 的 PRNG 状态不自动属于策略观测。若控制器可以读 seed 并预测未来采样，那已经改变信息合同；不能同时把该未来噪声当作对控制器未知。

下文的完成时间 `T` 指**权威结果何时对指定 observer 可见**，而非 kernel 已在私有内存中计算完的时间。没有 commit 可能包括仍在运行、死亡而未对账、通信延迟等情形。除非监测合同逐项识别，不能将数据库中一条旧 `pending` 解释为“物理任务仍活着”。

## 3. 保留原目标的有限模型

固定有限网格 `t_0<...<t_N`，`delta_k=t_(k+1)-t_k>0`；这是已声明的 NDU 时钟，不能事后用 decoder microstep 数或观察到的平均耗时替换。令

\[
 H_k(u)=(1+\rho\delta_k)u+\lambda\delta_k\log\cosh u,
 \qquad \rho>\lambda\ge0,\quad\beta\ge0,
\]
\[
 \Phi_p(y)=\sum_jp_jy_j-\beta\left(\sqrt{1+\operatorname{Var}_p(y)}-1\right).
 \tag{1}
\]

这是原 **unscaled** 方差族，不是方差率缩放族，也不是用二次方差取代平方根。改变时钟或风险族须另定 profile。

状态 `h_k` 保存完整的允许观察历史，或经过另证充分的压缩：内容特征、生成前缀、时钟／deadline、动作 phase、资源余额、管理额度、retained 状态、版本、当前票据和不明 pending。状态空间和合法动作集有限；一般连续 Tensor 只有在明确有限抽象后才能套用本稿有限取得性。

每个合法动作 `a` 有同一个冻结的联合条件核

\[
 p_k(h',\kappa\mid h,a),\qquad \kappa\ge0.
\]

`h'` 是实际可见的 successor；`kappa` 是本步在其声明结算时点已知的随机效用费用。父节点已知、非负费用记 `c_k(h,a)`。同次费用与 receipt、时长及内容保持配对，不能分别 shuffle 或用边际均值代替。硬资源向量与效用价格是不同字段；已预扣费用不能在 receipt 再扣一次。

取固定终端值 `G_N`；最后评分事件可以揭示 terminal label，但此后不再允许动作。若终端风险仍未揭示，必须把其定价节点预先写入同一树，不能将私有标签作为仍有动作的在线状态。

固定策略及最优递推分别为

\[
 V_k^\pi(h)=H_k^{-1}\!\left[
   \Phi_{p_k(\cdot\mid h,\pi(h))}
       \bigl(V_{k+1}^\pi(h')-\kappa\bigr)-c_k(h,\pi(h))\right],
\]
\[
 V_k^*(h)=\max_{a\in A_k(h)}H_k^{-1}\!\left[
   \Phi_{p_k(\cdot\mid h,a)}
       \bigl(V_{k+1}^*(h')-\kappa\bigr)-c_k(h,a)\right],
 \qquad V_N=G_N.
 \tag{2}
\]

允许执行的 `ready` 状态才有相应选择。没有取消／抢占能力的 `pending` 状态只有合同规定的 await／observe 转移。`STOP` 必须包含实际 cleanup、成员 stop、close 及费用；若目标仍是固定 `N` 槽，提前停止后的剩余价值路径也必须保留。把所有尾槽直接删除是另一个停止时刻目标。

### 有界域与取得性

假设 `G_N in [-G,0]`，各层 `0<=c_k<=C_k`、`0<=kappa<=K_k`，定义

\[
 M_k=G+\sum_{r=k}^{N-1}(C_r+K_r),\qquad \beta M_0\le1.
 \tag{3}
\]

则所有 (2) 的值在 `[-M_k,0]`。证明：若下一层值在 `[-M_(k+1),0]`，净子值 `y=V-kappa` 在 `[-M_(k+1)-K_k,0]`。在该盒上

\[
 \frac{\partial\Phi_p}{\partial y_j}
 =p_j\left[1-\frac{\beta(y_j-\mu)}{\sqrt{1+\operatorname{Var}_p(y)}}\right]\ge0,
 \qquad \sum_j\frac{\partial\Phi_p}{\partial y_j}=1.
 \tag{4}
\]

因常数向量的 `Phi` 等于该常数，减父费用后的右端在 `[-M_k,0]`。`H_k` 严格递增且 `H_k(-M_k)<=-M_k`、`H_k(0)=0`，故逆仍落在盒内。倒推即得。这个有限时域充分条件明确覆盖费用后的 **净子值 spread**，不能只检查未扣费的 value 域。

沿共同核的动作算子对 sup 范数的 Lipschitz 常数不超过

\[
 C_k^{\rm ndu}=\{1+\delta_k(\rho-\lambda)\}^{-1}<1.
 \tag{5}
\]

式 (4) 与逆函数导数给出 (5)。有限最大值取得，逐节点单调性允许拼接所有后继的最优策略，因而 (2) 得到同一信息合同下的时间一致最优反馈。这里的时间一致性属于**已经定义的递归目标**；不是原终端均值—风险目标在每次重算后自动不反悔。

若费用没有有限上界、隐藏风险超出盒、实际动作覆盖不全或条件核不明，(3)–(5) 不构成运行准入。源码 hash 与数值求根精度不能补出这些假设。

## 4. 消去 pending 子树的精确 survival 递推

先固定一个已经获准执行的动作和其开始时历史 `h`。它在最多 `D` 个后续槽内产生权威 receipt；若只能在 deadline 得到 `UNKNOWN`，应把该结果列为最后一个真实分支，而非伪造成功或零成本。等待期间暂设唯一可见事件为“本槽收到哪个 receipt”或“截至本槽仍无 receipt”，没有部分输出观察。

在开始时的**同一条件联合核**中，令

\[
 q_{d,r}=P(T=d,R=r\mid h,a),\quad
 \sum_{d=1}^D\sum_rq_{d,r}=1,
\]
\[
 S_m=\sum_{d=m}^D\sum_rq_{d,r},\quad S_{D+1}=0.
 \tag{6}
\]

`r` 包含该 receipt 实际允许暴露的内容／失败标志、费用和 owner successor；不得仅因模拟器持有未来真值就将它塞入 `r`。在第 `m` 槽开始仍无 receipt 的可达历史满足 `T>=m`、`S_m>0`。下一个观察的精确条件概率为

\[
 p_{m,r}=q_{m,r}/S_m,\qquad
 p_{m,\circ}=S_{m+1}/S_m.
 \tag{7}
\]

记 receipt 之后、同一全局槽上的合法继续值为 `J_m(r)`，该 receipt 的结算费用为 `kappa_m(r)`，本槽父节点已知费用为 `c_m`。令 `W_m` 为上述无 receipt 历史下的值，则

\[
 W_m=H_{k+m-1}^{-1}\!\left[
   \Phi_{(p_{m,r},p_{m,\circ})}
      \bigl((J_m(r)-\kappa_m(r))_r,\;W_{m+1}\bigr)-c_m\right].
 \tag{8}
\]

`S_(m+1)=0` 时 survival 边质量为零，不需要求一个不可达的 `W_(m+1)`。核合同若要求保存零质量边，应保留其标签，不能制造对 `0/0` 后验的求值。若无 receipt 分支也产生已知费用，该费用按其真实时点加入 `c_m` 或对应净子值，不能遗漏。

**精确性证明。** 给定开始时的条件核，`{T=m,R=r}` 与 `{T>=m+1}` 划分 `{T>=m}`，Bayes 除以 `S_m` 得 (7)。在第 `m` 层，收到 receipt 的孩子是 `J_m(r)`，未收到时的唯一孩子是下一 pending 历史；按 (2) 备份就是 (8)。从 `D` 倒推，替换每个完整 pending 子树都保持其入口值和随后合法策略。因此 (8) 是原逐槽树的精确压缩计算，不另添风险层，也不丢掉任何原风险层。证毕。

式 (8) 不等于“一次 `Phi` 加平均时长”。它保留了原来的全部槽，只是不用通用图结构重复保存单一路径的 pending 节点。若 `J_m` 已固定、每层 receipt 标记有 `R_m` 项，它需要 `D` 次节点逆及至多 `D+sum_m R_m` 个概率项；这些是算法工作量，不是已测 CPU 或原 native ABI 的自动资格。

若等待期间还可见部分输出或带信息的 heartbeat，应按实际 observation 对剩余原子再次分组，把单个 survival 子值替换为相应多个孩子；若只在同步函数返回后才有 elapsed receipt，则中间事件不在当前策略接口中，**不得使用 (7) 宣称在线观察或反馈能力**。

## 5. 完整 joint law 仍不足以允许任意压缩：精确反例

取两个槽，`delta=1, rho=1, lambda=0, beta=1/4`，所以 `H^{-1}(x)=x/2`。费用均为零。一个已开始的动作有两个等概率原子：

| 原子 | 权威 receipt 时刻 | 最终效用 |
|---|---:|---:|
| short | 1 | 0 |
| long | 2 | -1 |

第 1 槽未收到 receipt 时，`P(long | T>1)=1`，下一槽值为 `-1/2`。第 1 槽收到的 short 已进入零值吸收态，固定末槽的零值保持为零。因此 (8) 的精确入口值为

\[
 W_1=\tfrac12\Phi_{(1/2,1/2)}(0,-1/2)
     =-\frac{\sqrt{17}}{32}.
 \tag{9}
\]

现在保留**同样的**两个 `(T,G)` 原子，把每个原子的终值先乘 `2^{-T}`，再只作一次 `Phi`。结果为

\[
 \Phi(0,-1/4)=\frac{4-\sqrt{65}}{32}
              >-\frac{\sqrt{17}}{32}.
 \tag{10}
\]

严格不等式来自 `4+sqrt(17)>sqrt(65)`：两边正，平方后等价于 `sqrt(17)>4`。因此即使没有估计误差、没有丢掉时长和效用的相关性，**折扣后单次风险聚合仍不保持原逐槽递归 NDU**。仓库的具名 `D V-C` 决策时刻模型可以合法采用这种不同偏好，但不能作为 (8) 的恒等重写。[S7]

另将同一终端 `G in {0,-1}` 留到第 2 槽才揭示，第 1 槽完全无信息；相同两层时钟的值为

\[
 \tfrac14\Phi(0,-1)=-\frac{2+\sqrt5}{32}
                  <-\frac{\sqrt{17}}{32}.
 \tag{11}
\]

因为 `2+sqrt(5)>sqrt(17)`。这个严格差异在没有任何可选动作时已经出现；它反映原递归偏好对信息揭示时点的敏感性，不能全部解释成 encoder 改善或策略控制收益。观察消融应同时说明是否改变风险信息时钟；只让策略忽略一条本来已到达的 receipt，与改变效用的条件滤过，是不同对照。

本例只是有限模型的精确实数比较；没有新 native、模型、异步 owner 或自然质量实验。

## 6. 稀有 pending 历史会放大条件律误差

设真实与估计的同一有限原子律为 `P,Q`，总变差 `TV(P,Q)<=epsilon`。对**同一个**可见历史事件 `E`，`p=P(E)>0,q=Q(E)>0`。则

\[
 \operatorname{TV}(P(\cdot\mid E),Q(\cdot\mid E))
 \le \min\{1,\epsilon/\max(p,q)\}.
 \tag{12}
\]

证明：不妨 `p>=q`，在 `E` 上用密度或有限向量记限制测度 `P_E,Q_E`。

\[
 \|P_E/p-Q_E/q\|_1
 \le \{\|P_E-Q_E\|_1+|p-q|\}/p
 \le 2\epsilon/p.
\]

第二步利用 `E` 补集上的质量差至少为 `|p-q|`，所以该部分不能从总变差预算中消失。除以二得式 (12)；交换 `P,Q` 得对称形式。证毕。

这个放大是真实可能的：在 `E` 中给 `P` 的一个结果质量 `epsilon`，给 `Q` 的另一个结果同样质量，补集共同质量为 `1-epsilon`。全局 `TV=epsilon`，但两个条件律 `TV=1`。故仅有整体 bank／duration 拟合误差小，不保证尾部 pending 历史准确。

若所有实际使用历史有 `min(P(E),Q(E))>=s>0`，可用保守界 `epsilon/s`。取净子值域宽 `L`，已有 `Phi` 的 law 误差界给本节点值误差至多

\[
 C_k^{\rm ndu}\left(L+\frac{\beta L^2}{2}\right)
 \min\{1,\epsilon/s\},
 \tag{13}
\]

再按原有限树误差递推传播。这里的 `epsilon,s` 必须有独立依据；21 个 train capture、单原子 cell 的经验零方差及事后无失败都不提供它们。若新观察在冻结模型中的质量为零，应明确 `UNSUPPORTED`，不能重启先验或把缺失条件行补成确定性成功。

多次条件化必须对同一完整历史事件 `E=E_1 intersection ... intersection E_m` 一致进行。只按最新特征重新分桶而丢弃以前的观察，通常不是式 (7) 或 (12) 的条件律。

## 7. 对可微训练的直接接口

本稿不新增 finite-head 凹性声明。若后续拟合可微的联合原子质量，pending 行必须包含归一化分母的导数：

\[
 d p_{m,r}=\frac{S_m\,d q_{m,r}-q_{m,r}\,dS_m}{S_m^2}.
 \tag{14}
\]

对固定策略、固定有限树拓扑的一次备份，写 `u=H_delta^{-1}(Phi_p(y)-c)`、`mu=E_p y`、`s=sqrt(1+Var_p y)`、`D=1+delta(rho+lambda tanh u)`。在 `sum dp_j=0` 下，固定偏好参数时

\[
 D\,du=
 \sum_jp_j[1-\beta(y_j-\mu)/s]\,dy_j
 +\sum_j[y_j-\beta(y_j-\mu)^2/(2s)]\,dp_j
 -dc-(\rho u+\lambda\log\cosh u)\,d\delta,
 \quad dy_j=dV_j-d\kappa_j.
 \tag{15}
\]

已固定的网格有 `d delta=0`；离散完成槽改变、硬分桶改变、动作切换及 tie 不满足这个固定拓扑微分前提，不能擅自省略其影响后称完整梯度。`rho,lambda,beta` 若也训练，还须分别加入 `-delta*u*d rho`、`-delta*logcosh(u)*d lambda`、`-(s-1)*d beta`。这些偏好不是可任意移动的外部质量标尺。

式 (15) 的风险调整 cotangent 不是新的物理概率。它与 (14)、实际 state/encoder/decoder 路径、费用和初态导数共同组成递归训练链；单层训练中乘一个 `D` 所产生的消去，不能消去所有 pending／receipt 路径。

## 8. JointOwner 的持久化与恢复不变量

在一次真实 admission／completion 边界保存以下四组状态：

1. **语义身份与内容。** task/model/observer/law/risk-clock/price 版本，允许观察的有序前史、已取得内容特征和已提交输出身份。hash 绑定字节，不代替这些字节的可恢复性或充分统计量证明。
2. **执行身份。** 整个成员集合、Binding、revision、state digest、当前真实 epoch、batch/ticket、pending／failed／stopped、outbox 与 ack 状态。条件律不得授予执行权限。
3. **资源与时间。** 所有已经支付的成本、逐轴余额、管理操作数、retained 使用、剩余 deadline、时钟来源及 epoch。观察、规划、恢复、失败和拒绝在各自真实边界记账。
4. **策略继续点。** 已提交 policy/law 身份、当前动作／槽、已完成前缀、尚待结算项与明确的 fallback。恢复不是重新计划或免费重试。

原 `JointOwner.restore_portfolio` 在同一事务中为全体成员增加 epoch，保留已提交 revision/state/payload；它拒绝含 pending、failed 或已关闭状态的组合。`fail_batch` 保留此前准入扣费，不能靠恢复清零。[S8]

所以“相同条件状态”并不要求防重放 epoch 的数字永远不变。新执行必须绑定**本次真实恢复得到的 frontier**；语义历史与 law 可以通过明确的 restore receipt 保持相同。旧 ticket／旧 epoch 不能重新获准执行。

**恢复值保持的条件命题。** 若恢复前后在每个剩余槽具有相同允许观察历史、剩余时钟、合法动作、条件核、费用、终端值和已提交内容，只改变防重放身份，则按 (2) 倒推，两状态的固定策略值和最优值相同。证明由相同叶值及相同每层算子立即归纳。这个结论不假设实际重启没有耗时：若物理 deadline 已推进、恢复产生额外费用或 observer 丢失事件，前提不成立，必须更新状态并重新检查策略可用性。

特别是，仅持久化最初 query 的 digest 和最终 plan 不能证明 pending 子树可恢复。必须有真实计时／receipt 观察者及相应原件；当前同步合同没有这些在线观察，保留为未实现能力。

## 9. 最小可执行对照接口

| 对照 | 冻结输入与调用边界 | 必须读出的结果 |
|---|---|---|
| 精确两原子 | 式 (9) 的 q、两槽 profile、零费用；完整树与 survival evaluator 各一次 | 两者都包围同一 `-sqrt(17)/32`；式 (10) 被标为不同 objective，不能作为等价参考 |
| 时间揭示消融 | 同一终端 law 与两槽时钟；早 receipt／末槽揭示 | 分别为 (9)、(11)，无模型或控制动作收益声明 |
| 内容非预知 | 两个潜在原子在当前允许历史下完全相同，未来标签不同 | 在真正可见 receipt 区分以前，动作与查询字段完全相同；scorer 只在封存后读取目标 |
| 条件支持边界 | 初始 q、实际完整 observation prefix、可达／零质量历史 | 合法行按 (7) 更新；零支持拒绝；不重新混合先验 |
| 完整费用 | 成功与 charged failure、同次随机费用／时长／receipt 的配对原子 | 只扣各实际时点一次，失败不退款；无共同有限费用界时不伪造 NDU 区间 |
| commit 后恢复 | 原全部成员、内容／law／policy、真实 restore receipt | 新 epoch 合法；余量、语义历史和下一计划步保持；pending／failed 仍按原 API 拒绝 |

第一、二行可以由 bounded stdlib／独立区间参考完成，没有神经调用需求；其通过仅验证有限算子与数值。第三至六行需要实际 adapter 的原调用与 owner 原件，不能用模拟 JSON 充当真实 decoder／恢复资格。当前本轮初始条件接线不支持异步 receipt，相关能力应明确输出未实现，而非借数学例子填 `PASS`。

本稿闭合的是原逐槽目标下的 pending 条件消元、一个完整联合律仍不能任意换聚合次序的反例，以及条件误差与恢复接口。自然内容条件核、异步观测器、真实费用标定和全模态动态收益仍需各自的实际证据。

## 10. 读取来源与去重

以下均固定在前述基线；相对根为 `research/ndu_portfolio_continuation_20261229/`。嵌套发布源码根记为 `P=natural_inputs/shared_capture_conditional_selector_v1/actual/science_repo/research/ndu_portfolio_continuation_20261229/natural_inputs/`。

- [S1] `P/shared_capture_conditional_selector_v1/paid_decision.py`：真实 query、single-use、admission 和 receipt 保存。
- [S2] `P/shared_capture_conditional_selector_v1/conditional_selector.py`：固定 initial-past 目标、一次选择、无中途外部观察、progress/budget 反馈。
- [S3] `P/shared_capture_conditional_selector_v1/native_runner.py`：同步 communicate、返回后计时、失败工作量保持未知。
- [S4] `P/shared_capture_conditional_selector_v1/conditional_law.py`：固定 cell 经验律、当前 capture 排除、联合 video 误差、未知自然条件误差。
- [S5] `P/shared_capture_conditional_selector_v1/conditional_graph.py`：`risk_reveal=last generation stage`。
- [S6] `conditional_calibration_v2/basis/CONDITIONAL_STATE_TRANSITION_DESIGN_V2_ZH.md`，blob `a45aa00f4c03f7d6ea28d143432ab92d4a14e7de`；`conditional_calibration_v2/CONDITIONAL_CALIBRATION_V2_ZH.md`，blob `76cb088ef7ca76b831a0d8d9176aa1cc33f85d35`。已有完整历史、终端表不充分、数据分割和条件校准要求，本稿没有取代。
- [S7] `CONTROL_ARCHITECTURE_V2_ZH.md`，blob `5172f8a3cec386f4934b0e9f1544101cb5cf1699`，§4.2 的半 Markov `D V-C` 是另一个具名目标。
- [S8] `natural_inputs/joint_state_v1/frozen_source/joint_state_v1/joint_owner.py`，blob `e6dc8832cf47b1f58c2be869885d9b3fad0cedd3`：整批准入、完成、失败、恢复和 epoch。
- [S9] `physical_time_ndu_v1/THEORY_ZH.md`，blob `91d4d604b87f97dcaff7b4cb1472a9461a7a74ac`；`ndu_wait_translation_v2/ROOT_PAPER_V2_ZH.md`，blob `133dec0e6d9def0433c26d83f4d3684f5158ddcb`。已有平均时长反例、精确流候选、费用时点、负效用等待和停止取得性。本稿没有声称首次发现这些边界。

以上为选定相关原文的语义读取，不是全仓逐行再审。实际新源独审与运行结果应另列，不反写本稿为已执行证据。
