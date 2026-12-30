# 概率 law 稳定性 v1r1：LS-B01 增量独立闭合

## 1. 结论与固定正文

**固定新正文的数学结论：LS-B01 已闭合，条件数学准入。** 原 v1 的 HOLD、完整反例和原始字节均保留，不改写为原稿从未存在缺口。

新正文路径为 ndu_root/probability_ndu_law_stability_v1r1/THEORY_ZH.md，24,115 B，SHA256 e16563927e597f0f02d76fd9d3647365ce18a50fc419fe437cad98440278e3b7。

旧正文为 20,983 B / e24d55f9b82f6a9b9672bb0656aa1ead78beb0a31afccd331604c2369b34a76d。旧独立 peer 的 manifest 为 ef8efd8c9cb5c641b62d3f62f33aa22bc834c996149a962ac33f0707207f91c4，报告为 18,857 B / 861caae2d826a5278407cc02ca35e8d9091a610e3d85309136afd4635367e295，完整 16 成员 ZIP 为 170,247 B / 12e403aaad235f0e44c4248635ab6fff7d53bb844e4c66f5c3f853ca0c3333a9。

本轮已完整阅读旧稿，并逐字阅读新稿全部差分；未变部分由精确字节对应承接原全文审阅。新正文的完整 source manifest、来源 ZIP 和父原件连接另由 FINAL_BINDING.json 固定；在该文件完成前，这份正文结论不冒充整包来源闭合。

作者为 root，独立审阅者为 ndu_theory_resume。没有改作者文件，没有运行数学、项目、H、Git、云或模型函数；全部 actual 和根审批仍为空。

## 2. 实际差分范围

新稿的实质改动只有以下几处：

1. §6 对“任意固定策略的跨模型 own 比较”添加单侧 own 盒域条件，并明确另一侧可出盒。
2. 新 (21a) 要求全部状态、全部剩余时域上的合法 Bellman 动作 gap，η=0 为完整 Bellman 动作取得，排除仅初态最优。
3. 新 (21b) 以估计最优数组为固定 reference，完整列出三项比较，导出真实 own 值可出盒的损失界。
4. 新 §6.2 保存 root/bad/good 三状态反例及修订原因。
5. §7 将统一统计事件首先限定为全部盒内 reference 的注册单步算子，再分别引用任意 own 比较条件和 (21a) 选择器条件。
6. 末尾状态文字记录 v1r1 的修订，不预填执行资格。

原 β、primal/dual、α 下界、TV/Wasserstein、边界 cotangent、softmax 梯度、有限样本尾界、共同精确 reset 的模型误差和率误差公式没有被此次修订改变。精确逐字补丁随本 peer 保存。

## 3. 任意固定策略比较的正确范围

设固定策略的两侧 own 数组为 W_n 和 What_n，假定 What_n 始终在 K，而 W_n 可在 K 外。对其合法固定动作：
\[
\begin{aligned}
\|T^\pi W_n-\widehat T^\pi\widehat W_n\|_\infty
\le{}&
\|T^\pi W_n-T^\pi\widehat W_n\|_\infty\\
&+\|T^\pi\widehat W_n
          -\widehat T^\pi\widehat W_n\|_\infty\\
\le{}&\gamma_h\|W_n-\widehat W_n\|_\infty+\kappa_h.
\end{aligned}
\]
第一项是同一真实 law 的全域无穷范数非扩张，第二项只在盒内 What_n 处使用 C_(B,D)。另一侧作为 reference 时对称成立。因此“至少一侧完整 own 表在 K”足够，不需要两侧都在 K。

若没有任何一侧满足该范围，必须给相应策略自己的值域或另一个有效误差界，不能由两个 max 数组的盒域替代。新稿明确写出了这一条件，原反例因此不再满足修订后的前提。

## 4. 新 (21a)–(21b) 的完整证明核验

设 Vhat_n* 是估计系统的全状态、全剩余时域最优数组，且 Vhat_n*∈K。所选策略满足新 (21a)：
\[
0\le
\widehat V_{n+1}^*-
\widehat T_h^{\widehat\pi_{n+1}}\widehat V_n^*
\le\eta.
\]
真实部署必须递推自己的 children：
\[
W_0=g,\qquad
W_{n+1}=T_h^{\widehat\pi_{n+1}}W_n .
\]
新稿确实保留了这个定义，没有把右边 W_n 偷换成 optimal child。

将 Vhat_(n+1)*−W_(n+1) 分成：

- 估计最优值与估计所选动作在同一最优 reference 上的 gap；
- 两个模型在同一 Vhat_n* 上的动作值差；
- 同一真实模型从 Vhat_n* 到真实 own child W_n 的差。

第一项非负且至多 η；第二项的绝对值至多 κ_h；第三项绝对值至多 γ_h‖Vhat_n*−W_n‖。三角不等式因此给
\[
D_{n+1}\le\eta+\kappa_h+\gamma_hD_n,\qquad
D_n=\|\widehat V_n^*-W_n\|_\infty,\quad D_0=0.
\]
尽管原三项是有符号等式，第一项的非负性以及后两项的绝对值界足以得到此无穷范数递推，符号没有遗漏。

结合两个最优数组之间原有的 E_N 界，
\[
0\le V_N^*-W_N
\le2E_N+\eta\sum_{j=0}^{N-1}\gamma_h^j.
\]
左边非负来自 W_N 是真实系统中一个合法策略的 own 值；右边无需 W_n∈K。新稿现在直接说明这一点。

如果某状态选共同提前 Stop，其值是同一已知常数，不读取下一层；第二、第三项为零，仍受上述统一界控制。若终端数组有误差但提前 Stop 完全相同，只在共同递推起点加入终端差；若提前 Stop 本身改变，则必须逐层计入其差，新稿保留了原来的正确警告。

## 5. 反例未被删除或偷换

固定反例 h=1、ρ=β=0、Stop/终端全 0、bad 的 Flow 收益 −1，真实 root 到 bad、估计 root 到 good。所有最优数组仍为零；全 Flow 策略的两步 root 值分别为 −1 和 0。

新 (21a) 在 bad 的最后一步检出 gap=1，故该策略不再被误报成 η=0 的全状态最优反馈。它仅在估计 root 初态最优的事实保留，正是这个区别导致原版部署外推不成立。

三状态拓扑、真实/估计 law、负 Flow 收益、两步 own-child 表及全部来源原件都保留；没有裁剪 bad 状态，没有把真实 own 值裁成 0，也没有用 optimal children 重算该固定策略。

## 6. 统计统一事件与 finite-fuel 范围

原有限样本同时事件首先保证每个注册上下文的 TV 误差，因此同时控制全部 V∈K 的算子误差。这个事件可以在同一冻结 law 上用于规划，但不会强迫任意策略的 continuation 留在 K。

修订 §7 准确分成：

- 盒内最优 reference 的算子/值比较；
- 满足单侧 own 盒域的任意固定策略比较；
- 满足全状态、全剩余时域 (21a) 的所选策略损失。

因此不需对每条规划策略再取并集，同时不再声称原反例也满足 E_N 的 own 比较。

共同精确 reset 的 §6.1 仍只延伸模型误差 (20)。同层 lower-fuel 分支复制新层误差，不多计物理时间步。它没有声明“每个 reset 都允许额外 η 但总界仍不增加”；若后续扩大到近似 reset 选择，应另记有限次零时长损失。这不是新稿的未闭合 must-fix，而是防止将本次修订再向外误用的边界。

## 7. 最终意见

固定新正文 e1656392… 已闭合原唯一 LS-B01。原 v1 HOLD 保持，后继取得的是带明确策略条件的数学准入；它没有改变核心对偶、TV 常数、风险 profile 或历史数值结果。

共同状态/动作、固定费用及 Stop、参考值盒、完整状态与剩余时域动作条件、冻结样本世代均不可删。真实 encoder 的充分性、共享 actor 可实现性、模型 law 误差、hard codec 和实际运行仍需独立证据。

本 closure 不执行反例或作者函数。完整 source 身份以 FINAL_BINDING.json 和 peer manifest 为准；根最终批准、模型实际、数学实验实际均为空。
