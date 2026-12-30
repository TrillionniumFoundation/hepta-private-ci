# fixed-task peer §5.3：独立排版勘误

本文件只修正同行报告中的一个漏写加号；不改旧冻结文件，不改 root 原理论，也不改变任何源代码、目标、科学结果或数值准入。

被勘误的原报告：

`/workspace/library-files/hepta_private_ci_29c21622_work/ndu_theory/fixed_task_conditional_initial_law_peer_v1/PEER_REVIEW_ZH.md`

原字节数 16,731；SHA-256 `654f67d111bd38d1b1ce87fd8d6d2352110585ec41f8129b0ddf1863350f81a0`；该旧包 manifest 为 `e2f660456cf29b908165fb50646b0378a5ed99942c24eb2df582f48c04acf5b5`。本包另保全完整原报告 `FIXED_TASK_PEER.original.md`，原目录及原 immutable 身份均保持不变。

§5.3 中，在显式拆分复合状态依赖的公式里，`∂W` 项的 `dW` 与下一行 `Dz` 项之间漏写了 `+`。应完整读作

\[
dV_W^\pi(x,j)=
(\partial_W\widetilde V_W^\pi)(x,E_W(x,j))\,dW
\; + \;
D_z\widetilde V_W^\pi(x,E_W(x,j))\,dE_W(x,j).
\]

两项分别是固定状态时的显式 W 依赖，以及 encoder 输出状态随 W 变化的链式路径。它们相加，不相乘；若左侧 V 已包含 E 的复合依赖，应直接使用完整 dV，不能再把第二项重复加入。

漏号属于该独立 peer 新增的展开式。root 原理论及该 peer 在展开式前给出的完整 `d𝒥=Σq_out[Σq_in dV+Σg_in dκ]` 没有此错误。原 peer 的定理审阅结论、反例、canonical h0=1/2 与所有原实际边界不变。此次勘误没有科学执行或重新拟合。
