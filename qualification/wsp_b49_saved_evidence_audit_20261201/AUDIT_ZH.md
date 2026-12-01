# B49 SIGN 编译：旧实验与剩余证书问题的只读审计

状态：**旧证据审计完成；新的可行性证书筛查尚未执行。** 本次没有生成候选，没有前向、DP、训练、优化器调用或新随机样本。

## 1. 结论

已有强 B49 方法和实际五父实验，不能把该思路重新记作新方法。五父均因同一个有限实现上限弃权：`dependent-row exact fallback support cap`。当时 active set 已为 49，精确依赖回退只允许 16 项，检查发生在 `exact_dependency_attempts` 递增之前，因此该计数为 0。五次均没有返回候选，后续序列化、原球和真实策略门没有执行；全部 KEEP。这个结果既不是严格不可行证明，也不是预算耗尽或“已尝试所有改进终止方向”的证明。[S01](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/24442e7696f601ca2c72ed2e3eae0fcd67e5ce90/qualification/wsp_renewal_b49_class_20261130/belief_cell.py) [S02](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/0f6146c05933447b62cc83e9686bdec146460a8f/qualification/wsp_renewal_b49_class_20261130/run.py) [S03](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/d5ac23486df84994db2f779a95e54da0455dc0fe/qualification/wsp_renewal_safe_q_active_20261129/active_projection.py) [S04](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/5598c8ebd6adaa8c6b535d537626d69d2ea649b6/qualification/wsp_renewal_b49_actual_results_20261130/SCIENTIFIC_RESULT.original.json)

保存物足以重新认证原线性代理的 RHS 和每一行来源，但没有保留 λ 或完整 active index 向量。不能将 trace 中很大的浮点 dual 标量当作 Farkas 或半径证书。本次已完整核验两个旧包的内部 25/326 成员，以及原 160 世界的 3,680 个 NPY payload 的 header、完整字节和 SHA。每父 `VECTORS.npz` 仅有 `rhs.npy`。详见 [BYTE_SCHEMA_READBACK.json](BYTE_SCHEMA_READBACK.json)。

新恢复的 fit53 H 来自另一个已完成的 attainment 原包，**不是 DRAW 包**。完整原 H 的 SHA 与原协议一致；其 NPY 为 C-order <f8 [29215,49]，旧32世界只选其中14,413行。本次尚未重建 A 或筛查证书；其他四父不能借 fit53 H 取得输入资格。

## 2. 五父究竟在哪一步停止

| 父 fit | 总行数 | continuation 下/上行 | terminal 行 | 全局扫描 | pivots | SVD | 最后 active |
|---|---:|---:|---:|---:|---:|---:|---:|
| 11 | 17096 | 4257 + 4257 | 8582 | 66 | 82 | 81 | 49 |
| 23 | 18030 | 4465 + 4465 | 9100 | 63 | 76 | 75 | 49 |
| 37 | 21738 | 5386 + 5386 | 10966 | 78 | 106 | 105 | 49 |
| 53 | 19060 | 4647 + 4647 | 9766 | 64 | 78 | 77 | 49 |
| 71 | 19936 | 4731 + 4731 | 10474 | 68 | 86 | 85 | 49 |

原统一上限是 scans 512、pivots 2048、SVD 2048；这五次没有因这些上限退出。SVD 后小残差触发依赖回退，但 support=49 超过 exact fallback=16，尚未进入精确消元。源码也明确对其他失败返回 `SolverAbstained`，不授不可行结论。[S03](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/d5ac23486df84994db2f779a95e54da0455dc0fe/qualification/wsp_renewal_safe_q_active_20261129/active_projection.py) [S04](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/5598c8ebd6adaa8c6b535d537626d69d2ea649b6/qualification/wsp_renewal_b49_actual_results_20261130/SCIENTIFIC_RESULT.original.json)

各父全部32世界的系统先完整构造，再调用一次 cold solver；不是发现一个难终止点便停止构造。每个系统都包含所有原状态，不限于正 occupancy 状态。其 solver 没有半径约束：若返回数值最小范数 proposal，才把实际存储后的 B49 放进原球复核。原球是

\[
  4\|\beta'-\beta_0\|_2^2\leq\|Q_0\|_2^2,
\]

其中右边来自受保护的原 Q147，不是原 B49 的范数。原 Q147 和全部非头字节必须不变。[S02](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/0f6146c05933447b62cc83e9686bdec146460a8f/qualification/wsp_renewal_b49_class_20261130/run.py) [S10](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/def96748960a30eaf917bd43a368cfddddfd547f/tools/hcsn/wsp_20261122_next/vendor/data_contract.py)

## 3. 三个已有对象不能混称

| 对象 | 可改变什么 | continuation / STOP | terminal 目标 | 状态与成本 |
|---|---|---|---|---|
| 原160-world SIGN | 按 oracle 方向交换已保存的两枚 F64 terminal score words；保留其幅度 | 每个 continuation action 及 STOP 都保持 | 有非零偏好时换向；它是外部 oracle 分数干预 | 实际已完成；SIGN 0/160 负值。不是共享线性权重 |
| 强 B49 / PR7651 | 一个共享 B49，Q147/H/nonhead 保护 | 保留每个 continuation action；只要求 terminal/nonterminal 类相同，允许 STOP→submit | 所有原 terminal 都要达到真 terminal payoff 最大值 | 实际五父因 support cap 弃权；没有候选 |
| 已有弱 safe-cell / PR7672、7677 | 预选一个原有正 occupancy 错向 terminal，其 exact-H 等价类共同翻；其余按预设安全 cell | 保护 continuation；正确 terminal 保持正确，其他错向可保旧边；部分 m≤0 状态无约束 | 只要求固定安全改进子族，不把所有 terminal 都推向 oracle | 纯核/接口控制已有；保留的 actual adapter 仍未执行 |

原 SIGN 使用 `policy_class(a) = 4 if a >= 4 else a`，因此 STOP 与两个 submit 分开；强 B49 用 `old_term == new_term`，其中 terminal=(0,4,5)，两者严格不同。SIGN 不是给每个状态独立选择任意新置信度。共享 B49 也不自动实现它的逐状态 raw-word 交换。[S05](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/e5a0071454991f8ebb9a0522e11d8b870150bef4/qualification/wsp_renewal_sign_confidence_20261130/score_decomposition.py) [S07](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/2c9c8972f19f8c7ae0a6ba15d5db268e27a58e8e/qualification/wsp_renewal_b49_safe_cell_20261130/safe_belief_cell.py) [S08](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/aea1ec8da92a1b565edf0781919ea6cf08238ac8/qualification/wsp_renewal_b49_safe_actual_20261130/PROTOCOL.json)

原160世界实际均值为 KEEP 0.2377466527289763、SIGN 0.2383131793284697、CONF 0.23735753747879315、FULL 0.23831429802046555；负值世界数分别 SIGN 0、CONF 24、FULL 21。FULL/SIGN 使用图的 oracle posterior；这些是历史研究 DAG 上的干预结果，不是部署时可用标签或新世界确认。[S06](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/8036d6cafafe86ce1dd02b1698c6ccc41b0e4fc0/qualification/wsp_renewal_posterior_factorial_20261130/evidence/actual_20261130/ACTUAL_SUMMARY.json)

## 4. 原运算与可编辑参数的边界

原六 action 顺序固定为 STOP、WAIT、READ、REPAIR、SUBMIT0、SUBMIT1。头为4×49：前三行是 Q147，第四行为 B49。H 的前48列来自 w1/b1 和 tanh，第49列为常数1；严格 raw4 readout 之后，仅第四个 logit 决定两个 terminal scores：

```python
belief = 1 / (1 + np.exp(-np.clip(logits[:, 3], -700, 700)))
scores = np.column_stack((np.zeros(len(H)), logits[:, :3],
                          1 - 2 * belief, 2 * belief - 1))
```

mask 后 argmax 使用最低 action index；STOP 与三个 continuation 都早于两个 submit。[S09](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/def96748960a30eaf917bd43a368cfddddfd547f/tools/hcsn/wsp_20261122_next/vendor/value_graph.py) [S11](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/def96748960a30eaf917bd43a368cfddddfd547f/tools/hcsn/wsp_20261122_next/semantic/joint_task.py)

在这一冻结 own-law 路径中，state→85 features、H、物理转移、观察噪声、合法性、费用和 true terminal reward 不依赖网络 B49；B49 不反馈进 OwnTableLaw。因而 B49-only 编辑可以复用同一 H 与图。这个结论限于原被冻结的表示/环境代码，不能推广到另一种 belief 会反哺状态构造的在线系统。原代码位置还包括同 def96748960a30eaf917bd43a368cfddddfd547f 的 `semantic/joint_deploy.py`、`semantic/planning.py` 和 `semantic/run_head_edit.py`。

## 5. 立即可排除的误解

- **m≥1 的 terminal 不可能压过先出现的 continuation。** 旧构造器明确拒绝这种原 terminal 情况；五父已走到 solver，说明该 guard 没有造成旧五次失败。旧 continuation 若 m≥1 则自动安全，不加这两条 slab。不能把这次 cap 弃权解释为已发现 m≥1 反例。[S01](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/24442e7696f601ca2c72ed2e3eae0fcd67e5ce90/qualification/wsp_renewal_b49_class_20261130/belief_cell.py)
- **terminal 必须严格赢。** 对应实数阈值使用“≥”而不加正余量，会把 STOP/continuation 的最低索引 tie 忽略。F64 中可直接用目标分数至少达到 nextafter(m,+∞) 表述一个严格比较门，但不能因此把 logit 的 libm 阈值变成已证明精确的逆函数。
- **clipping/saturation 不等于普遍可实现。** 实数理想阈值需要落在 clip 可达幅度内；对存储 F64 的 0≤m<1，理想 T(m) 小于54而远低于700。实际 F64 仍有零附近平台、sigmoid/加减舍入以及端点饱和；只凭 atanh 恒等式或固定1e−8不能覆盖。
- **margin 是额外限制。** 原 continuation 使用 T−min(1e−8,T/2)，terminal 使用 T+1e−8；RHS 再向+∞转换。它们构成一个保守数值提案 cell，不是整个 SIGN/terminal 选择族的必要条件。一个精确 Farkas 证书若只绑定这些行，最多排除这个 cell。
- **弱版本已有。** 不能通过增加 fallback cap、重跑同一 solver 或重新命名弱 safe-cell 来宣称新方法。是否执行新的有限证书筛查，应先固定其输入、见证族、范围与预算。

## 6. 保存物与缺件

| 已核对象 | 本次实际核验 | 能支持的结论 |
|---|---|---|
| 原 B49 scientific 包 | 外26成员、内25成员；五 RHS、SYSTEM、RESULT | 行数/来源/失败 trace 真实保留 |
| 原 posterior factorial 包 | 外41成员、内326成员；160×23数组完整字节 | 已存 KEEP/FULL/SIGN/CONF scores/actions/values/occupancy/raw_gap 等可复用，无需重演 baseline |
| 原 H 恢复 | attainment 外97成员、原 H NPZ、NPY header/payload SHA | 仅 fit53 whole-H 可用，原32切片仍须按原协议认证 |
| 原 DRAW | 外53成员及4内ZIP共372成员；没有 NPY 或原 H wholepin | DRAW 是输入/抽样桥，不是 H |
| λ / 完整 active indices / 候选 | 原 B49 包没有 | 不可从 scalar dual 猜造证书或候选 |

fit53 原 SYSTEM：19,060×49，A SHA `dc15b3b75649db6e50fe90a6494302183868e1b445221b9c6cbc89e5737a4e6b`，RHS SHA `ec96270709726cc64ba78587fb0ccb0dff3f03dbee5db8d6f28d2410bf2d3b72`。每行保留 ordinal、node、sign、kind、recorded_logit_lower；A 可由对应 H 行和 ±1 符号重新形成并逐字认证。该步骤不需要重算 log、头、DP 或求解。当前只确认其可重建，尚未执行重建。[S02](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/0f6146c05933447b62cc83e9686bdec146460a8f/qualification/wsp_renewal_b49_class_20261130/run.py)

## 7. 下一步的严格范围

[THEORY.md](THEORY.md) 给出实数策略条件和精确证书推论；[SCREENING_PLAN.DRAFT.json](SCREENING_PLAN.DRAFT.json) 仅固定 fit53 单行与同 H 反向成对见证族，不调用求解器、不产生编辑、不改变旧 margin/RHS/半径。它不是已执行实验，也不是完整可行性算法。

若找到非零相反 oracle 方向对应的同 H terminal 状态，可另以“同输入的确定性共享头不能同时输出两个相反正确提交”解释语义冲突；必须明确两状态的非零真 reward 和旧类，而不能把所有代理行冲突都套成此结论。若只找到 hard-margin 行的矛盾，仍只报告代理 cell 被排除。未找到严格排除见证只报告 NO_EXCLUSION，不报告可行；仍可另报不超过 R0 的精确必要半径下界。

本次字节审计的计时窗口在各 receipt 中单列；下载、导入、最终保存/退出尾段没有完整 wait4 计费，不拼接成虚构 whole-owner 成本。原五父真实科学成本保持原 RESULT/owner 原口径，不用新的只读 CPU 覆盖它们。
