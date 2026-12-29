# 保留完整基线的可关闭记忆控制：条件不劣与误差预算

这是 useful_memory 负结果后的新设计推导，尚未训练或执行。原 hybrid 将 32 个 fast 通道换成 16 fast+16 slow，策略类不包含完整 32-fast 基线；将 slow 头初值设为零也不能修复少掉的 fast 通道。本阶段改为保留原完整冻结 fast 路径，并把记忆计算作为显式可选动作。下面的不劣结论是固定真模型中的可行集包含，不是经验质量已经改善。

## 1. 真模型中的基线嵌套

令历史 \(h_t\) 含用户输入、已观察/已生成事件、基线自身 recurrent cache、随机数状态以及精确资源余额；动作只能使用当时已有信息。固定基线策略 \(\pi_b\)、真环境与效用目标 \(M\)，其价值为 \(V_M^{\pi_b}\)。扩大后的可行策略集合为 \(\Pi_+\)。如果存在 \(\iota(\pi_b)\in\Pi_+\)，在同一外生随机输入与随机数耦合下逐步具有相同输出分布、截止/停止规则、预算消耗和交付义务，则
\[V_M^{*,+}:=\sup_{\pi\in\Pi_+}V_M^\pi\ \ge\ V_M^{\iota(\pi_b)}=V_M^{\pi_b}.\]
证明直接来自可行集包含；若还要用逐期 Bellman 求这个 supremum，则必须另有已声明的递归效用单调/比较门和信息结构。此包含论证不要求网络参数目标凹，也不要求记忆分支本身改善任务。

“关闭”必须是真控制分支：BASE 直接调用原基线并返回原 logits；不求值 memory，也不做 \(0\times\mathrm{memory}\)。后者遇到 NaN/Inf 不等于原 logits。BASE 路径保留完整 32-fast 模型、原权重、状态顺序与采样规则。多出来的控制器、读写、存储和初始化若消耗资源，必须计入预算或在 BASE 模式完全旁路；不能把原本刚好可行的基线变成超支后仍引用包含定理。

生成期间，基线 cache 必须独立于 memory cache，只按实际输入/输出历史更新。始终选择 BASE 时，用耦合归纳可复现整条原基线轨迹。曾使用记忆改变 token 后再切回 BASE，只能得到原基线对这个新历史的条件响应，不是原反事实基线序列的后缀。若系统承诺保留原反事实完整序列，须维护另一套独立历史、随机数、cache 与资源账；这份 shadow 计算也必须实际可行。只比较 teacher-forced 单步 logits 不足以证明上述完整生成条件。

## 2. 近似控制、模型与量化的相对基线下界

设抽象模型 \(\widehat M\) 的连续策略类也含一个能 lift 为 \(\pi_b\) 的明确 BASE 策略 \(\widehat\pi_b\)。候选连续策略 \(\widehat\pi\) 满足真正的控制损失上界
\[\widehat V^*-\widehat V^{\widehat\pi}\le D_{\rm ctl}.\]
部署转换 \(Q\) 给出可行整数策略 \(Q\widehat\pi\)，并有同一抽象目标下的一侧量化界
\[\widehat V^{Q\widehat\pi}\ge\widehat V^{\widehat\pi}-R_Q.\]
要求 BASE 已是合法整数动作且 \(Q\widehat\pi_b=\widehat\pi_b\)。假设两个实际执行策略的模型误差分别满足
\[|V_M^{\operatorname{lift}(Q\widehat\pi)}-\widehat V^{Q\widehat\pi}|\le E_Q,\qquad
|V_M^{\pi_b}-\widehat V^{\widehat\pi_b}|\le E_b.\]
依次使用量化界、控制界、抽象基线可行性与基线误差，得到
\[
V_M^{\operatorname{lift}(Q\widehat\pi)}-V_M^{\pi_b}
\ge-(D_{\rm ctl}+R_Q+E_Q+E_b).
\]
若统一误差为 \(E\)，右侧为 \(-D_{\rm ctl}-R_Q-2E\)；若基线评价在真模型下精确且与抽象绑定，才可令 \(E_b=0\)。这些误差项不会因模型集合嵌套而消失。严格改善还须有可验证的正收益超过全部误差；例如若直接评价得到 \(\widehat V^{Q\widehat\pi}-\widehat V^{\widehat\pi_b}\ge m\)，则真收益至少 \(m-E_Q-E_b\)。这条比较不需要再扣控制最优性误差，因为它直接比较两个已定策略。

## 3. 哪种 encoder/world-model 误差足够

沿用完整条件方差 NDU：\(T_r(Y)=H^{-1}(EY-\beta\Delta[\sqrt{1+\operatorname{Var}(Y)/\Delta}-1]+\Delta r)\)，\(H'\ge1/C\)。两个系统须在同一已证明保持的效用范围中满足单调门。预算、动作合法性、基线 cache/历史接口精确保留，不能作为近似损失随意压缩。

对一个给定的抽象策略 \(\sigma\)，若其后继价值 \(\widehat V_{t+1}^{\sigma}\) 有已证明的 Lipschitz 常数 \(L_{\sigma,t+1}\)，且逐状态/合法动作统一的奖励、终值、推前转移误差分别为 \(\varepsilon_{r,t},\varepsilon_G,\varepsilon_{P,t}\)（后者用 \(W_2\)），则耦合与逐期比较给
\[E_H^\sigma=\varepsilon_G,\quad E_t^\sigma=C_t[E_{t+1}^\sigma+\Delta_t\varepsilon_{r,t}+(1+\beta_t\sqrt{\Delta_t})L_{\sigma,t+1}\varepsilon_{P,t}].\]
分别对 \(\sigma=Q\widehat\pi\) 和 \(\widehat\pi_b\) 使用该式，才得到第2节的 \(E_Q,E_b\)。近似策略的价值函数不自动继承最优抽象价值的 Lipschitz 常数，尤其不能把离散 greedy 策略的跳变忽略；可统一证明所有所用策略的常数，或单独分析这两条策略。

若需要进一步分离 encoder 与 world model，设理想表征 \(\phi_t\) 和实际表征 \(\widetilde\phi_t\) 的非资源坐标距离统一不超过 \(e_t\)。假设 \(W_2(\phi_{t+1\#}P_t,Q_t(\cdot|\phi_t(x),a))\le w_t\)，且抽象核关于该状态度量为 \(K_t\)-Lipschitz。三角不等式及同一真实后继的确定耦合给
\[W_2(\widetilde\phi_{t+1\#}P_t,Q_t(\cdot|\widetilde\phi_t(x),a))\le e_{t+1}+w_t+K_t e_t.\]
奖励、终值分别加上 \(L_{r,t}e_t\)、\(L_Ge_H\) 后可代入上述递推。这里的理想表征、核 Lipschitz 与统一误差是额外假设；一个 embedding 的欧氏误差或重建误差本身不能提供它们。若压缩丢掉决定正确动作的输入 bit，即使下游控制完全求解也不能恢复信息。更新 encoder/decoder 或记忆路径后，上述条件必须重估。

## 4. 控制残差与整数误差不能跨模型套用

有限时域抽象算子若各期 sup-Lipschitz 为 \(C_t\)，给定 critic \(\widehat v\) 的全域 Bellman 残差 \(r_t\)、所选策略 greedy 残差 \(g_t\)、终端误差 \(\epsilon_H\)，已有递推给
\[D_{\rm ctl}\le\sum_{t<H}(\prod_{s<t}C_s)(2r_t+g_t)+2(\prod_{s<H}C_s)\epsilon_H.\]
动作值若另有统一误差 \(\eta_t\)，相应项需再加 \(4\eta_t\)。这要求真正全域上界；抽样差分、训练 loss、少量样本 greedy gap 不自动满足。对固定四流凹参考模型可以改用完整策略 \(\Gamma+8\varepsilon_g\)；新自然文本 residual 模型没有因此继承该凹性。

`ndu_budget_rounding_20261229` 给定流模型中的 \(R_Q\) 可取
\[C[d\epsilon_x+\max\{2L_g\epsilon_x,C(2L_g\epsilon_x+(2L_g+d)\epsilon_y)\}],\quad C=8/9.\]
它只用于相同的固定四流/两日期效用，不适用于未经证明的自然 decoder。一般新模型须单独建立动作连续性/量化误差；若可选动作和其成本本来就是整数则量化可取恒等映射、\(R_Q=0\)。BASE 固定成本先精确保留，再分配剩余整数预算；不能向下取整掉必需的基线计算。若 BASE 本身也被近似量化，应显式计入其损失，不能再宣称精确嵌套。

## 5. 可用 critic 正则性的替代推导

若无法证明候选策略价值的 Lipschitz 常数，但 critic \(\widehat v_{t+1}\) 的常数 \(L_t^v\) 已知，可直接对同一 critic 的真/抽象备份界定
\[a_t=C_t[\Delta_t\varepsilon_{r,t}+(1+\beta_t\sqrt{\Delta_t})L_t^v\varepsilon_{P,t}].\]
lift 后 critic 的真 Bellman 残差至多 \(r_t+a_t\)；部署动作若相对候选的 critic 备份下降至多 \(b_t\)，其真 greedy 残差至多 \(g_t+2a_t+b_t\)。于是用第4节递推可直接得到相对任何真可行基线的下界
\[-\sum_{t<H}(\prod_{s<t}C_s)(2r_t+g_t+4a_t+b_t)-2(\prod_{s<H}C_s)(\epsilon_H+\varepsilon_G).\]
此替代界更保守，但只使用 critic 正则性；不能再叠加第2节的整套 \(E_Q+E_b\) 当作同一次误差分解。两种界都需统一有效的核/奖励/终值误差，尚未在自然长前缀任务上取得这些界。
