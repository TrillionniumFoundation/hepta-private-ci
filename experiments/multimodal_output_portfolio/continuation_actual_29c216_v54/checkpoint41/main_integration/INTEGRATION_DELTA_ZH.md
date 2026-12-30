# 当前 main 的 NDU 语义整合：已存在定理、实际增量与最小实现接口

## 0. 结论与审阅边界

当前 main 已具备本项目最重要的几条理论连接：随机 encoder 的信息损失到 NDU 损失；随机抽选与同时组合的区别；固定任务测度下的 law 梯度；有限递归伴随；共同值盒上的条件算子、连续生成元和模型误差界；固定 critic/law 下的 Merton 型凹子问题。本次整合不能把这些当前 main 已有结论计成本包新增定理，也不就各研究线首次发现的时间顺序作主张。本线程可保留的实质增量，是把这些条件逐一接到实际字值、当前物理状态、现金/Reset/输出历史、原 hard 评价与独立保存消费者，并在明确的有限子问题上取得真实运行结果。两个层次尚未合成已验证的全模态 foundation 训练系统。

本报告固定 main commit `9733f3e4a13727dbd92070086aef744519ab544d`、tree `c8655531f0920dc3f8bd5eb07eb5a2dc89ed59de`，不声称该提交仍是未来时点的最新 main。全文阅读了选定的 23 件原文：`stochastic_encoder_ndu_v1` 六件、`output_portfolio_law_v1` 九件、`continuous_ndu_portfolio_v2` 八件。它们来自根已取回的 46 件映射；本包重新核对这 23 件的完整 bytes、SHA256 与 Git blob 身份，保留原字，不修改父映射的审阅标志。完整读集为 `READSET.json`，正文用以下短标签指向本包的原件。

| 标签 | 本包保全的原件 |
|---|---|
| SE | `provenance/main/stochastic_encoder_ndu_v1/THEORY_SOURCE_ONLY_V1_ZH.md` 及同目录审阅/发布文件 |
| OL2 / OL1 | `provenance/main/output_portfolio_law_v1/OUTPUT_PORTFOLIO_LAW_THEORY_V2_ZH.md` / `source_history/v1/OUTPUT_PORTFOLIO_LAW_THEORY_V1_ZH.md` |
| CO | `provenance/main/continuous_ndu_portfolio_v2/CONDITIONAL_NDU_OPERATOR_V1_ZH.md` |
| CL | 同目录 `CONTINUOUS_LIMIT_AND_RESET_V1_ZH.md` |
| LM | 同目录 `LOCAL_MERTON_OUTPUT_PORTFOLIO_V1_ZH.md` |
| ME | 同目录 `MODEL_ERROR_AND_POLICY_REGRET_V1_ZH.md`，blob `d3f4159eaff7d0d9bd7cdd51d7d9109ce5895619` |
| CD / DA | 同目录 `independent_review/CRITIC_DOMAIN_ADDENDUM_V1_ZH.md` / `DOMAIN_AND_ACTIVATION_ADDENDUM_V1_ZH.md` |
| E | `provenance/thread/ENCODER_CONTROL_ABSTRACTION.current.md`，11,069 B / `b41216bb4182223af7916411a20b80a6571e3e961c44ac9466d4c575fc359a44` |
| L | `provenance/thread/CONTINUOUS_OUTPUT_CONTROL_LIMIT.frozen.md`，27,833 B / `9ea39f6d2349cd90b5f4d46c663c2d08d88e0ffcfd12635ce731e39b714aa7a6` |
| J9 | `provenance/parent9e/source/` 下七份完整原源码，父 MF `9e731129c35b742e47ba71fda401d5ec81ca6f5f69192d2525d32bf5d42a806b` |
| CP39 | `provenance/cp39/` 下四份完整根报告/准入原件 |

本轮没有调用项目函数、模型、数值求解器、H、native 或 cloud，没有更新 Git refs。CP39 数值和 HIA 状态是根已完成准入的原件所述事实；本轮只读这些小原件，没有重新下载或复核其全部大归档。OL 发布清单提到的原 `REVISION_V2.patch` 不在这次 46 件选定映射内，本包没有取得它；已经全文读 OL1、OL2 和两份同行意见，足够审阅语义差分，但不宣称原补丁字节核同。main 文稿引用的 `qualified_implicit_ndu.py` 原实现本轮未读、未执行。

## 1. 四种随机性和三个不同优化对象

完整的有限模型可以写成

\[
X\sim\mu_{\rm task},\quad Z\sim\kappa_W(\cdot\mid X),\quad
A\sim\pi_\theta(\cdot\mid I),\quad
\Omega\sim P_W(\cdot\mid S,A),\quad S'=f_W(S,A,\Omega).
\tag{1}
\]

这里的随机性各有不同角色。外部任务测度 \(\mu_{\rm task}\) 规定评估哪些请求；输入内 encoder law \(\kappa_W\) 规定同一输入如何变成初态；actor law \(\pi_\theta\) 规定在可见信息 \(I\) 下怎样选择动作；条件联合事件 law \(P_W\) 规定同一次实际输出过程中的共同扰动。\(I\) 必须包括真正可读的 context、cache、raw pointer、seed、历史与资源字段；若它们提供额外信息，不能一边让 actor 使用、一边只对较小的 latent 证明信息不足。[SE §1、§4–5；OL2 §6–7；E §4、§6]

这四个分布不能都以一个“portfolio probability”替代：

1. 改变不同请求的 \(\mu_{\rm task}\)，通常改变了问题本身。固定 \(\mu_{\rm task}\) 后学习同一请求内的 \(\kappa_W\) 或动作 law，才有同任务比较的基础。
2. 随机抽选某个输出 kernel，是对候选 law 的混合。它不等于在同一场景内同时投入多个输出份额。
3. 同时份额 \(\alpha\) 必须进入真实共同 forward：例如同一 \(\Omega\) 下的联合增量、驱动、路由或资源。仅给四个标签再随机选一个，并没有得到 Merton 的分散化结构。
4. 共享参数 \(W\) 可以同时改变 \(\kappa_W,P_W,f_W\)；全导数必须包含所有实际变化路径。把其中一条路径冻结后得到的是相应条件导数。[OL2 §2–7]

还须区分初始评价的三个定义：

\[
J_{\rm mean}(W)=\sum_x\mu_x V_W(x),\qquad
U_{\rm init}(W)=G_{h_0,\beta_0,\mu}(V_W(x)),
\tag{2}
\]

以及 SE 定义的一次 ex ante \(H^{-1}\Phi(Y)\)，其中 encoder 与决策随机性共同进入终端随机量 \(Y\)。后者与“先逐任务做条件 NDU，再在任务之间做一次 NDU”一般不同：非线性风险不是无条件的 tower property。最简单地，\(\beta=\lambda=0\)、\(\Delta=\rho=1\) 时每次 \(H^{-1}(y)=y/2\)；同一终值增加一个递归层，会从 \(EY/2\) 变成 \(EY/4\)。这不是某个定义错误，而是时间/偏好合同不同。真正插入初始风险层，必须声明它是否新增时间、折扣或费用。[SE §1、§7；OL2 §1；J9 `jw_law_risk.initial_value`]

当前 J9 的两个 initial 权重由两个不同参考请求的实际投影词生成，源码明确“不声称人口或语义锚点”。因此它们不能被改称同一个输入的两个随机 encoder 场景。固定任务版本应保留两个请求的真实 \(W\to S_0(x)\) 及之后的 law/物理梯度，只取消这条跨请求重权路径；若另做输入内随机编码，则需要新的 \(\kappa_W(z\mid x)\) 来源与条件实验。[J9 `jw_law_risk.initial_law`、`jw_value.endpoint_value`；E §4(6)]

## 2. main 的随机 encoder 结果已经解决什么

SE 的严格问题是正确回报 0、错误回报 \(-d\)、共同成本与动作可行性，以及固定的逆偏好算子。设错误率为 \(e\)，则

\[
F_d(e)=-de-\beta\Delta\left(\sqrt{1+d^2e(1-e)/\Delta}-1\right),
\quad U=g(F_d(e)),\quad g=H^{-1}.
\tag{3}
\]

在 \(d\le M,\beta M\le1\) 下，\(F_d'(e)\le-d+\beta d^2/2\le-d/2<0\)。故这一个任务中，优化 NDU 与最小化 Bayes 错误率完全一致。对于等概率二元任务，SE 已得

\[
e^*=\tfrac12(1-\operatorname{TV}(Q_0,Q_1)),\qquad
V(Q)=g(F_d(e^*)).
\tag{4}
\]

总变差采用 \(\tfrac12\ell^1\) / 可测集合上确界约定。其有限码字、熵/Fano、Markov garbling 与 persistent context 论证均明确依赖实际可访问观察，而不是 latent 的名称或实数维度。有限步梯度衰减和信息丢失亦已被区分：\(S_t=1/2+q^t(Z-1/2)\) 在有限 t 且精确实数读取时仍可按符号完全区分；量化进同一格后才失去该区分。故“某 FD 弱信号未分辨”不等于 encoder 已经信息论地遗忘。[SE §2–5]

这组定理的已成立范围值得直接复用；不能直接把现有图像/语音 reconstruction MSE 或四种硬质量，塞进二元 \(-d\) 损失的等式(4)。SE §7 对嵌套有限时域给的是带 \(\prod b_t\) 的损失下界，而不是声称同一个一次性闭式跨所有 horizon 不变。输入升级费在 \(H^{-1}\) 内扣除时，成本比较也按这一位置定义；毫秒/MAC 并不自动是效用单位。[SE §6–8]

本线程 E 的不同增量是控制充分性：在原状态与压缩状态之间要求合法动作、现金/fuel、费用、Reset 和条件联合 law 的 push-forward 对齐，并控制收益误差；它不是重新证明一次 Bayes 定理。main 的 SE 给信息不足下界，E 给有明确充分性假设时的控制损失上界。两者正好约束同一个接口的两边，均未测出真实基础 encoder 的统一误差。[E §4–7]

## 3. 同一个平方根项，不等于同一个 NDU profile

为比较公式而不更改任何历史定义，写一般单步接口

\[
T_{p}(v)=\Phi^{-1}\!\left(G_{h,\beta,p}(v)-c_{\rm in}\right)-c_{\rm out},
\quad G_{h,\beta,p}(v)=p^Tv-h\beta(\sqrt{1+\operatorname{Var}_p(v)/h}-1).
\tag{5}
\]

| 合同 | \(\Phi\) | 值域/概率条件 | 费用与实际含义 |
|---|---|---|---|
| main CO / OL2 / SE | \((1+\rho h)y+\lambda h\log\cosh y\)，\(\rho>\lambda\ge0\) | 主要在 \([-M,0]\)、\(\beta M\le1\)；收益率/边界需保证不变域 | 流收益 \(hr\) 在逆算子内；不是现金可加整体算子 |
| J9 Flow | \(5y/4\)，即 \(\gamma=4/5\) | 原 \(K=[-1/16,1]\)，16 原子严格正，域内已证 \(G^+=G\) | refine+四个调用费在折扣内，首次 entry 与 decision 在其指定外层位置 |
| J9 initial | 恒等 | \(h_0=1/2,\beta_0=1/4\)，两 row 扣 root 费后仍须在 K | 无新增时间/费用；当前是可学习参考权重，固定任务后继需另立身份 |
| J9 Stop / Reset | 不套 Flow 逆算子 | Stop 要保留；Reset 消耗 fuel、保留输出/已付标记 | Stop 扣 emit；Reset 扣固定 reset 费，不能额外乘 \(4/5\) |

main 的整体算子 \(H^{-1}\circ G\) 不现金可加。即使 \(\lambda=0\) 且 \(\Phi(y)=2y\)，对常量子值 \(v=-1\)、费用 \(P=1/4\)，内扣给 \(-5/8\)，外扣给 \(-3/4\)。移动费用改变目标。\(\lambda>0\) 时平移与逆算子更不交换；把 \([-1/16,1]\) 平移到负盒也必须连同偏好/成本合同处理，不能只改数组范围。[CO §1–3；J9 `jw_budget.selected_values`]

main CO 使用的平方根公式在其值盒中保序；本线程 \(G^+\) 在全域带有概率约束语义，J9 则仅在已证正 q 的盒内使用相同闭式。两者在这一交集上相同，不授权盒外继续用同一公式。CD 的反例已说明：真值在盒内、critic 预测值越界，仍不足以使用盒内 contraction；必须合法投影或另证实现的全域算子。[CO；CD；J9 `jw_law_risk.point`]

对 J9 的固定 \(h=1/4,\Phi=5y/4\)，可代数写成 \(\lambda=0,\rho=1\) 的单步线性逆。但若减小 h 而仍保持 \(5/4\)，对应的 \(\rho=(1/4)/h\) 发散；它不是 main 连续极限的固定 \(\rho\) 家族。原 q.step ticks、控制 duration、风险 h 三种时钟仍须分别校准。[CL §1–2；L §3–4、§7–8；J9 `jw_transition.physics`]

## 4. 随机选择的顶点结论，不能删除真实同时组合

OL2 §2 已证明：给定各候选 law \(Y_j\)，随机抽选 \(J\sim w\) 再取 \(Y_J\)，其方差是候选内方差的平均加候选均值间的方差。平方根罚项对方差递增且凹，因而在共同偏好和正确归属的线性选择成本下

\[
G(Y_J)\le\sum_jw_jG(Y_j)\le\max_jG(Y_j),\qquad
g(G(Y_J))\le\max_jg(G(Y_j)).
\tag{6}
\]

证明用的是先比较逆算子内的值，再用 g 递增；不是把非线性 NDU 错当平均。有限矩形策略类、充分信息状态、固定 continuation 下，由此可以选一个确定动作。该动作本身可以是同时四模态的份额向量。公平性、熵奖励、跨任务约束、只允许某个共享 actor 的非矩形类，均不能从(6)自动删去。

相反，若有同一情景上的 \(R=(R_1,\ldots,R_4)\)，并且真实效用已经证明是 \(Y_\alpha=\alpha^TR\)，则风险由 \(\alpha^T\Sigma\alpha\) 决定。OL2 给出的二模态反例已经足够排除“边缘 law 相同就知道分散化收益”：\(R_1=-Z,R_2=-(1-Z)\) 与 \(R_2=R_1\) 有相同边缘，前者一半份额产生常量，后者没有消除波动。这个反例证明需要 joint law，不证明现实图片/语音/视频样本已经具有所假设的语义关联。[OL2 §3–4]

J9 确实不再只是随机抽 kernel：`jw_transition.physics` 对同一实际 current state 计算四个原 signed drive，按 T,A,I,V 顺序逐次 RN64 quarter 相加，再做 16 次 q.step；`active_child` 对随后真实 cache 使用 mask15，使四个 actuator 都实际参与。四个 kernel 调用复用原模板，源码明确不声称四个独立训练的 kernel。四路 joint law 描述该已声明有限生成过程；这与从自然多模态数据识别出真实世界联合条件 law 是两件事。[J9 `jw_transition.signals/physics/active_child`]

目前 quarter 是硬编码的同值常数，`jw_value` 也明确 `optimizes_continuous_portfolio=False`。已有四路 simultaneous forward 接线，不等于 actor 已学到状态依赖 \(\alpha(S)\)。更不能因为混合驱动对份额线性，就假定硬解码后质量对份额也线性：q.step、readout、head、codec 和硬质量会破坏 OL2 §4 线性情景组合的前提。

## 5. law、value、encoder 与策略导数的精确对应

### 5.1 先消除符号冲突

固定 h、β、偏好与可行支持，记

\[
\mu=p^Tv,\quad d_i=v_i-\mu,\quad S=\sqrt{1+\operatorname{Var}_p(v)/h},
\]
\[
q_i^{\rm child}=p_i(1-\beta d_i/S),\qquad
g_i^{\rm law}=v_i-\beta d_i^2/(2S),\qquad
D=\Phi'(\Phi^{-1}(G-c_{\rm in})).
\tag{7}
\]

main OL2 的 \(\alpha_i\) 是这里的 \(q_i^{\rm child}/D\)，而 main OL2 的 \(q_i\) 是这里的 \(g_i^{\rm law}\)。J9 保存字段恰好相反地用 `q` 表示 child seeds、`g` 表示 law seeds。直接按同名字连接会产生实质错误；字段必须以数学角色及源 ABI 连接。[OL2 §5；J9 `jw_law_risk.point/adjoint`]

对合法概率切向 \(\sum_i dp_i=0\)，完整微分是

\[
dT=\frac{\sum_iq_i^{\rm child}\,dv_i+
\sum_ig_i^{\rm law}\,dp_i-dc_{\rm in}}{D}-dc_{\rm out}.
\tag{8}
\]

固定 v 时，\(d\operatorname{Var}=\sum_i d_i^2dp_i\) 只在概率切向意义下成立，故 law seed 可加任何共同常量而不改变结果。固定 p 时，\(\sum_iq_i^{\rm child}=1\)；在合法值盒上 q 非负。main 的 D 位于 \([1+h(\rho-\lambda),1+h(\rho+\lambda)]\)，不能用 J9 固定 \(5/4\) 替代 main 的非线性 D。若偏好本身也训练，还需 \(\partial\Phi\)、h、β 项；本线程同目标比较并未授权改变这些参数。

对于每个固定任务 x 的 softmax actor 概率 \(p_{xa}=\mu_x\pi_{xa}\)，只变化 logits 时，

\[
\partial_{\ell_{xa}}T=
\frac{\mu_x\pi_{xa}}{D}
\left(g_{xa}^{\rm law}-\sum_b\pi_{xb}g_{xb}^{\rm law}\right).
\tag{9}
\]

这里 \(\mu,S,D\) 按该次所声明的整个聚合计算，baseline 则在同一个任务的动作行内中心化；不能任意改成逐请求各算一次风险的另一目标。成本若按 \(r=-\sum p c\) 进入逆算子，须将 law seed 改成 \(g-hc\)，并另保留可变成本的直接项。零概率支持的方向、改变 mask/支持的方向，不由普通固定支持 softmax 公式覆盖。[OL2 §5–6]

### 5.2 共享 W 必须同时传播哪几项

对于有限 DAG，节点 root adjoint 向 child 加 \(z_nq_{ni}^{\rm child}/D_n\)，本节点累积 law、费用及状态生成的直接导数；共享后继汇总所有 parent。若实际子状态为 \(s_i=f_W(s,a,\omega_i)\)，则

\[
dv_i=(\partial_WV)(s_i)\,dW+D_sV(s_i)\,\partial_Wf_W\,dW,
\tag{10}
\]

还须由初始编码 \(s_0=E_W(x)\) 和实际 Reset origin 把 state seeds 接回同一 W。当前 J9 Reset 把物理状态回到本 endpoint/W 的 origin，携带 reset 前完整 raw/output；它不重置 t、entry 或已产生内容，因此绝不能把 Reset 当一个与 W 无关的常数节点。[OL2 §7；J9 `jw_transition.reset`]

J9 `jw_projection_bridge` 把 conditional J 与 conditional U 的八个 embedding seeds 依固定顺序相加、转 F32 后只调用一次原共享投影 W 的 VJP。其报告明确 foundation tower VJP 为 0、硬质量和选定政策冻结、并非 binary64/argmax 的导数。这个接口是有用的局部改进建议器；只有候选重新完成原 hard endpoints 和两个同目标接受门，才能声称该有限端点实际改善。不能把一次正 conditional slope 当作完整 hard-J 或全部基础塔梯度。

若选定政策发生并列，固定某个最大动作的导数通常只是一个分支导数。有限光滑分支的包络方向导数应按 active set 取最大；共享参数可能跨状态耦合选择，矩形 Bellman 拼接的全局结论不再自动属于同一 actor 类。当前 max-lower 规则及有理区间重叠，甚至未证明选中了精确真 argmax；必须保留 `max_lower_policy_not_certified_true_argmax`，不得在反传时静默升级它。[J9 `jw_value.row_value`、`jw_budget.selected_values`；OL2 §2、§7]

### 5.3 早停叶与 Reset 不能套错层数收缩

OL1 的原同行意见提出了一个真实修正：不等深度 terminal leaf 的总伴随质量不能统一上界为 \(C^{H_{\max}}\)。OL2 已改成保存实际 \(S_{\rm leaf}=\sum_{\ell}z_\ell\)，或在全部内部边行和 ≤C 的条件下使用 \(C^{H_{\min}}\)。原三节点例的总导数是 \(3/8\)，不是错误上界 \(1/4\)。`LEAF_WEIGHT_CLARIFICATION_V1.json` 进一步明确路径权重是风险调整的 \(\tilde p_i=p_i(1-\beta d_i/S)\)，不是物理 p 的乘积。应继承修正后的 OL2 与该澄清，保留 OL1 的历史否定项。[OL2 §7；两份 OL 独立 review 与澄清原件]

此外，J9 Reset 边导数为 1，并不经过 \(D=5/4\)。因此即便所有 Flow 的行和为 \(4/5\)，也不能把含 Reset 的所有边都套一个 \(C<1\) 后按总深度收缩。需要用有限 fuel 的分层递推、实际边权，或分别累计 Flow 折扣和 Reset 非扩张。初始层 \(\Phi=id\) 的 child seed 行和也是 1。

### 5.4 经验精确梯度不是总体无偏梯度

main 已明确指出：完整有限经验 law 的精确梯度，不等于对真实总体目标的无偏估计。一次抽样的经验方差为 0，但总体风险可以非零；把普通 REINFORCE 乘一个含同样本均值、方差、S、D 的插件量，会引入归一化/条件值偏差。需要固定有限 law 精确求和，或给出独立条件估计与误差/一致性界；FD 对照只核数值局部一致，不证明总体无偏。[OL2 §8]

## 6. 哪些“新推导”其实 main 已经有

| 已存在的 main 结果 | 本线程对应工作 | 本次可正当保留的增量 |
|---|---|---|
| ME：共同值域宽 M 的 TV 系数 \(M+\beta M^2/2\)，同 S/A 模型误差至 \(2E+\eta\) | E 及其独立 peer；早先 finite-rank model-error 接口 | 跨原/压缩状态的 push-forward；合法 mask/cash/费用/Reset 精确对齐；当前有限 fuel 系数 \(12393/6400\)；实际可实现的策略 lift。相同 TV 常数不是首次发现 |
| CL：均值/方差一致矩极限、完整跳跃均值与平方增量、固定非消失方差反例 | L 连续极限稿 | 有界导数下明确余项、冻结时间与前进时间 jump 的修正、当前三时钟与原源码定位、有限 fuel/terminal 费用边界、jump comparison 的明确符号反例 |
| LM / OL2：固定共同 covariance 的风险 Hessian、局部凹性、强凹、约束 KKT | 四模态 allocation solver、R1、CP39 | 原输入字值、有理平方根包络、实际 conditional gap、独立 saved 检查和真早停；不扩大到完整 W 或硬 codec 全局最优 |
| LM：\(a^T\Sigma^{-1}a<\beta^2\) 的无约束解析解；等号可能不取得；奇异/边界不得强行逆矩阵 | 本线程 Merton 式子问题 | 明确选择何种实际 critic/law 后才能使用，不把真实 forward 非线性当线性质量组合 |
| LM + DA：四维固定激活成本的全部 16 个闭面比较 | 算法中的成本平面界、冻结更新规则 | 独立保存算术把旧 HOLD 的上界收紧并前移用于新运行早停；不是新证明“固定费用可以忽略” |
| OL2：value/law 完整一阶式、固定任务行内 softmax 链式、有限 DAG adjoint | conditional shared W、d2be initial G+、四路 9e | 原 q/g 字段到真实物理/VJP/费用的接线、同点字值、独立留档与 hard endpoints；不重命名为新的普遍 score 定理 |
| SE：Bayes/TV、Fano、有限码字、garbling、持久 context 与量化反例 | E 控制充分性、固定任务 initial 方向 | 下界与充分性上界的接口组合；没有把 toy 信息下界当真实多模态语义测量 |

ME 的常数可直接由变分式 \(\operatorname{Var}_p(v)=\min_aE_p[(v-a)^2]\) 证明：共同区间宽 D 给均值误差 ≤D·TV、方差误差 ≤D²·TV，平方根风险对方差的导数绝对值 ≤β/2，所以总系数为 \(D+\beta D²/2\)。E 沿概率线段的 law-gradient 振幅证明是另一条证明路径，所得同一个常数不应另计成一个新科学发现。E 已在本轮根修订中明确加入该 main blob 引用。[ME §2；E §1、§3]

LM 的闭面结果也不等于可以从物理执行中删去固定激活代价。它在激活只影响声明费用、其余模型按同一个连续 H0 定义时成立；若“激活”还改变可行性、输出、cache 或 kernel 模式，这些必须并入离散动作，而不能只把费项加在同一平面上。DA 已对此作出限定。[LM §4；DA]

## 7. CP39 的真实进展以及它没有闭合的接口

本轮 CP39 根记录的发布 commit 为 `37d9bf118cecd9bf0a81ec1445297c4db45d148e`，研究分支上的父为 `3c7d307f8ea5241a76e065d32c87145bd153b020`。它不是前述 main commit。根记录了完整远端子树核验；本报告没有重新调用 Git 或执行发布。[CP39 `ROOT_PUBLICATION_COMPLETE.json`]

**分配子问题。** 原 8 案、同输入/起点/更新、阈值 \(1/1000\)，R1 的实际记录点 333→98、更新 324→89，8 案全部达到目标；独立保存消费者完成 18,251 项检查，新增求解点为 0。根完整准入包括 80 / 76 成员归档和来源/normal/结果关系，实际 host 为 ROG；云优先尝试的不可用/所有权拒绝仍保留。把成本平面/强凹界放入循环产生了真正早停，而不是再给旧结果贴标签。不过，点数下降不等于基础模型训练加速，也不证明任意 critic 或 full W 的全局 gap。[CP39 allocation `ROOT_COMPLETE_ADMISSION.json` 与报告]

**HIA。** 四个明确 unsigned scalar 程序完成 37 个不同固定案例，两臂总计 74 次 native 调用，四次条件采用；各自 encoding 与受限 lowering refinement 原件、版本条件及成本 ledger 被根准入。两臂同 artifact，结果 unchanged；没有性能收益或全 HIA 语言安全结论。新的 retained outer 尚无 acquisition/scalar 实际，管理员 artifact-root 的实际 authority 仍未闭合。HIA contract snapshot 文稿与 CP39 的实际子集可以并列，不应把任一方扩大成完整 NDU/FP64 训练后端。[CP39 HIA `ROOT_FOUR_ADOPTIONS_COMPLETE.json`；main HIA snapshot]

**四路真实 forward。** 9e 修复的是默认 saved 模板的五个资源字段与 namespace；数学仍是固定 quarter 的 83-node 受限图。对比完整 818-node 树的 frontier 条件定理已同行审阅，但本报告不把 source-only future producer/reader 或未实现的 shared actor 填为 actual。root reset 等未展开合法动作必须仍在 full rectangular upper 中；同一已选 policy 的 own upper 不能改称受限或完整最优上界。[CP39 §3–4；J9 `jw_budget.structural_counts`、`jw_generate`、`jw_value`]

这些进展为“有界求解、可重读证据、实际算子接线”提供了基础；尚不能直接满足 main SE 的真实信息通道误差、ME 的 uniform law/critic 误差、OL2 的整个状态图 adjoint、或连续 PDE 的 comparison/稳定性条件。

## 8. 从现有源码到 main 定义的最小实质接口

### 8.1 先固定目标身份，不写一个含糊的“统一 NDU”开关

每个实际实验至少需要以下不可混淆的字段；`PROPOSED_INTERFACE.json` 给出本报告的静态接口提议，所有 actual/审批字段为空或 false，没有可运行 producer。

| 接口 | 必须提供的内容 | 当前具体接点与缺口 |
|---|---|---|
| ObjectiveProfile | h、β、Φ 及逆、值盒、Stop/Flow/Reset 费用位置、终点规则、外部任务测度 | J9 `jw_contract`、`jw_budget` 有固定定义；main 的 log-cosh 逆需新 profile 与相应数值/反向，不能用同 schema 替换 |
| ObservationState | 当前 physical400、encoder 初态、cache、raw/output、已提交前缀、cash、fuel、entry、实际可见历史与三时钟 | J9 已有 current-parent/Reset 持久输出接线；压缩 E 需证明或估计收益、law、动作/Reset 对齐，不能只报 embedding 距离 |
| JointEventLaw | 同一当前状态的支持顺序、全联合 p、边际/交叉项、条件 law 身份、所有对 W/控制参数的导数 | J9 `signals` 与 `joint_law` 已给固定 law；自然数据校准、输入内随机 encoder law 仍分别待做 |
| OutputAllocation | 实际份额 α、路由与激活 mask；改变哪条 drive/step/head，以及动作成本 | 当前 `_mixed` 写死四个 quarter，需新参数、前向/匹配 VJP 和保存原子对应；不能只增加 α 标签 |
| ComputeAllocation | 真正调用、迭代数、精度/路由/缓存占用与支付 | 当前 mask15 全部四路都会运行；drive 权重为 0 不代表省去该模态计算。compute share 必须另接实际执行与费用 |
| CriticControl | 同一目标与合法盒上的 critic、可行 actor、allocation gap 和 critic/law 误差 | R1 已能解条件凹子问题；真实 forward 是否满足系数近似、uniform 误差多大仍未闭合 |
| FullDerivative | child seed、law seed、初始 state 与 reset origin、费用导数、共享参数汇聚 | J9 已有 conditional shared projection 路径；其他塔及 hard-quality/codec 不可微项不能假定已包含 |
| Acceptance | 旧 ordinary paid-J、所声明新 U、原始字值/区间、固定任务测度与完整成本 | 原 J 函数不可随新 profile 更名；需要各自同目标重算和严格分离门，非分离保留 HOLD |

这个接口把 main 的定理条件变成可拒绝的输入，而不是凭一个 `passed=true` 让理论域成立。尤其必须分别保存 law 顺序 T,A,I,V 与 packet/actuator 顺序 T,I,A,V；当前 J9 用 `MODES=(0,2,1,3)` 明确排列，后继 α/梯度也要沿同一个排列接入。

### 8.2 份额进入真实 forward 的最小改动

把当前硬编码 `_mixed(dT,dA,dI,dV)` 的四个 quarter 改成显式 \(\alpha\in\Delta_4\)，定义并冻结逐词计算顺序。对应实数模型的 Jacobian 为

\[
d_{\rm held}(\alpha)=\sum_m\alpha_m d_m,\qquad
\partial_{\alpha_m}d_{\rm held}=d_m.
\tag{11}
\]

若 d_m、事件 p 或成本也依赖 α，则另加其导数；不能只保留(11)。原 q.step、readout、ActiveStep 的匹配 VJP 要沿实际 current state 链回传，所有 16 个原子的原字轨迹需能独立 join。若仍四路全执行，α 是输出驱动份额，不是四路计算量比例；这一个有限改动不必同时声称完成计算份额优化。[J9 `jw_transition`]

在单个 root 的条件 kernel 中，可先保持四个原 kernel 信号固定，让 α 通过(11)改变每个原子下的真实 S′ 和 hard output。此时 Ω 的离散权重 p 不变，但 S′ 的 push-forward law 会变化；不能据“p 不变”说 forward 没变，也不能捏造此处存在直接 \(\partial_\alpha p\)。到下一阶段，kernel 从新的当前 cache/actor features 重新计算，便必须保留状态导致的 law 导数。这与 main 要求的同场景联合控制相容，却不自动产生线性 \(Y_\alpha\) 或全局凹性。

### 8.3 一个能够区分“真实份额作用”和“标签”的有限诊断

若完整二层多动作树暂超预算，可另立一个更小的资格实验，而不能改名冒充原 83/818 任务。一个明确选择是：同一 W、同两个参考输入与全部原 16 个事件；检查 denominator-2 simplex 的全部 10 个 α（四个顶点、六个二等份边中点），再保留原 quarter 为第 11 个固定基线动作。10 点集合不含 quarter，不能声称它已自动保留原基线。

每个动作只实际展开第一层 physical Flow；所有子节点在看到 target 之前就声明 forced Stop。要保持原模型 clock/收费，root 与 child 的逻辑 t、k、entry、现金按原 successor 传递；不要把 child 的 `remaining_flows` 偷改成 0 以免去掉原 decision P。这个新强制停止策略的 quarter 值，只与同一受限图的其他 α 比；原 83 图 quarter 的 U 和原 ordinary J 另行保留，绝不能拿前者与新受限图直接混比。

在这项新合同下，最多有 \(2\times11\times16=352\) 个 distinct action-atom physical branches、\(352\times16=5632\) 个正向 q.step、1,408 个分支内模态 actuator 激活（外加两个 root 的 common 四路）。共享 root 时图节点最多 \(2(1+11\times16)=354\)。这些是纸面结构上限，不是实际已执行计数，也不含反向、编解码、留档/核验或双端点重新评价的全部成本。若加入 adjoint、trial 或完整二层控制，应另给新上界和正常资源合同。

生成与封存 11 个动作的全部 output 后才可读 target；保留所有合法 Stop、所有实际费用与四 H 诊断。预先指定一个子集观察差异并不准许删去不利结果。要检验的是同一原子下 S′/cache/raw/output 随 α 是否实际变化，以及这些变化对同一受限目标有什么影响；并非要求 11 个动作都必然有不同 hard score。量化/argmax 平台导致相同 hard score 是合法结果。

**这个诊断不允许宣称原双门训练成功。** 它只改变 α、保持 W 和原 ordinary pipeline 不变时，旧 ordinary paid-J 通常按定义不变，不能通过其严格提升门。它可以证明份额接口接通、比较同一受限 U，并提供后续可见状态 critic 的训练标签。真正 shared-W 训练仍需在固定 μ 下更新 W，完整重生成当前/候选的原 J 与新 U，保持两门；也不能把这 11 点最优称为连续 simplex 最优。连续 gap 只有在真实目标满足凹性或具备可验证的一致近似误差时，才可由 R1 转移。

### 8.4 把条件 allocation solver 接上 critic 的必要误差项

假设一处实际可行份额问题的真目标为 H，critic 子问题为 \(\widehat H\)，并有同一整个可行域上的 \(\sup_\alpha|H-\widehat H|\le E\)。若 R1 给 \(\sup\widehat H-\widehat H(\hat\alpha)\le g\)，则

\[
\sup H-H(\hat\alpha)\le g+2E.
\tag{12}
\]

这只是三项加减；误差只在有限采样点很小不足以使用(12)。若所用近似另有已证单侧误差，可以按相应方向收紧，而不能一概删掉一个 E。把这一局部误差传播到初始 NDU，还需要同一实际政策 continuation、共同值域、law 误差、有限 fuel 与可实施 actor；main ME 和本线程 E/L/动态 bridge 都是在这些条件下传递，而非用条件 solver 的一次 PASS 替代它们。

## 9. Stop、Reset、固定费用和连续极限的整合规则

J9 的实际节点目标是

\[
F=-d+Q_{a_{\rm own}},\quad Q_{\rm stop}=H-e,\quad
Q_{\rm flow}=\gamma[G_p(F_{\rm child})-f]-\iota,\quad
Q_{\rm reset}=F(Rs)-r.
\tag{13}
\]

其中 \(a_{\rm own}\) 依下游自己的值区间 max-lower 选择；不是把每个下游 optimal upper 拿来充当该政策的真实值。root 再扣公共前缀费；initial 对两 row 的值按自身 profile 聚合。现金沿选择路径扣未折扣的实际 tariff，不能把同一现金变化再次当额外效用项重复扣费。离线枚举许多分支所耗算力另外记账，不等同路径 tariff。[J9 `jw_budget.fees/successor/selected_values`、`jw_value`]

main 的正则流极限要求 \(\gamma_h\to1\)、每步运行费 O(h)、均值/方差增量分别匹配 h；本线程 L 明确稀有 O(h) 事件与固定概率 O(1) 事件不能混用。固定 setup/emit/reset 可以保留为点成本，但会进入停止/干预边界，不能当 h 倍的 running rate。固定有限 fuel 可以避免无限次 reset；它不自动解决允许/禁止终点 reset 的边界接触、measurable selector、受约束域 comparison 或数值稳定性。[CL；L §4、§7–9]

对于跳跃，均值中的 \(V(Rs)-V(s)\) 和风险中的平方增量必须共同保留。HCSN 的内生 first-passage reset 不能仅因为代码叫 jump，就赋一个外生 Poisson 强度。L 中 jump-BSDE 反例进一步说明生成元对 U 的 Lipschitz 本身不够保证 comparison；所需跳跃方向单调系数与其随机指数/可积性要单独证明。main CL 没有把这些条件当作已经由当前模型执行证明；本线程也不应扩大它。

多模态输出份额与计算份额应作为状态依赖控制共同列入 \(a=(\alpha,\kappa,\text{mask},\text{route},\text{commit})\)，但这只是所需模型接口，不是已实现的训练事实。若 R、驱动、协方差、费用或 critic 二阶项随 α 变化，就必须把它们全部留在 Hamiltonian。LM/OL2 的固定系数凹性与 R1 conditional gap 不提供任意 neural parameter 的全局凹性；对 W 的多阶段训练仍需真实同目标验收。

## 10. 本次独立核验结论与精确剩余问题

在所选正文及其修订后的适用域内，本次未发现新的确定数学必改项。重要的否定项在 main 已经被明确修正：OL1 的不等深度叶质量、原同行说明中的 physical-p/risk-adjusted-p 混淆、越出合法值盒的 critic，以及固定激活面的边界取得性。应保留它们的版本链，不能将旧 FAIL 改称从未发生。

需要在新实现前明确拒绝的条件有：

1. 以跨请求可学习 ν 的改善冒充固定外部 μ 的同任务改善；或把两个不同请求当成同一个输入的 encoder 支持点。
2. 只读 latent 而实际还泄露 target/cache/input identity，却仍套该 latent 的信息下界；或者让部署 actor 读取保存评价标签。
3. 将 main law seed `q` 接到 J9 child seed `q`，漏掉 Φ′ 或遗漏费用/Reset origin 路径。
4. 仅凭共同边际、同 seed 名称或 selector 混合，声称已经有同时四输出的联合分散化结构。
5. 在原 hard/word 输出上把条件 VJP、经验 law 梯度、FD 或某个正 slope 当作完整 hard objective/总体无偏梯度。
6. 用 own-policy upper 代替最优 upper；用矩形表格最优代替同一 shared actor 的可实现策略；忽略所有未展开合法动作。
7. 用局部条件 allocation gap 或八个合成案结果替代统一 critic/law 误差；使用 main 盒内 contraction 却让预测 continuation 越界。
8. 保持固定 γ、固定 decision 费、固定 raw/codec 跳幅和未校准 ticks，仅令名义 h 变小便宣称连续控制收敛。

下一步最小实质目标应是：先取得固定目标 profile 下的真实状态依赖输出份额接口及匹配反向/保存关系，再选择可声明的条件 critic 子问题与误差对象，并在固定 μ 上做有界 actor/共享 W 候选的同目标比较。它不需要再次证明 main 已有的 TV、Bayes 或一般局部 Merton 定理；需要把这些定理的输入条件变成可观察、可拒绝的实际合同。

本包的 proposed interface、有限诊断与误差连接均为 source-only/设计性结果，actual 全空。原 9e、7727、L、E 的冻结来源和所有历史运行保持原字；第二 frontier 算术 reader 由根独立实现，本报告没有把第一消费者自检充当第二实现。
