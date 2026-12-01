# Hepta renewal 33-mass / 85-input → homogeneous circuit：源码桥接审计

状态：**SOURCE-ONLY DRAFT；本审查 0 私有输入读取、0 数值数组解码、0 forward、0 DP、0 编译、0 新控制。**

## 1. 结论与身份边界

已有公开两类、至多两 tick 的 exact circuit，以及后续 FP32/FP64 点态误差控制，提供了可复用的代数与计数构件。它们尚未证明原 Hepta renewal 33-mass、六 tick、85-input 执行链可以直接替换为该电路。本文件把下一步分成三个对象：

1. **checkpoint 自身表的实数加权 law**：把明确来源的有限 F64 系数解释为精确实数，并在新接口中保留独立常数坐标 \(b\)。该对象可用 homogeneous / PWLC 理论。
2. **原有 source-profile 的 F64 执行**：包含逐项减、乘、归约、Bayes 除法、charge 增量和 state canonicalization。第一项的证明不会自动给出其逐字相等或实际动作相等。
3. **真实环境与任务收益**：表和 confusion 的来源、拟合误差、真实 packet law、任务 target 与独立验证仍是外部前提。前两项不能替代真实交易收益或 Fresh5 质量。

这是一个新的结构化 policy / circuit family。它不属于原 48-tanh 表示下的 Q147 或 B49 weights-only edit；不改变任何旧模型、旧指标门或 UNKNOWN 请求。

## 2. 已完整读取的不可变源

所有原语义源均来自 [def96748960a30eaf917bd43a368cfddddfd547f](https://github.com/TrillionniumFoundation/hepta-private-ci/tree/def96748960a30eaf917bd43a368cfddddfd547f/tools/hcsn/wsp_20261122_next)。

| 代号 | 相对路径 | 字节 | SHA256 |
|---|---|---:|---|
| J | semantic/joint_task.py | 12845 | 51139ba57004f2a5d69381af2f781b3717404318f122d8b6bec8416004efffa5 |
| P | semantic/planning.py | 12785 | 2fbd9b00861d3ff932c81b975b60e39dc9d4e9138e160a99222e6fdc6eb0a687 |
| V | vendor/value_graph.py | 11788 | a668aacd64cd11b5642387f8eab26e647187329079f32e8fabede5b7dd86b118 |
| D | semantic/joint_deploy.py | 4445 | c91ef40c484000e2a2b923425467c03fbbfb4e15a1f54856f6c850f9242c8e26 |
| L | semantic/legacy_task.py | 12163 | d8e88364932bb344e4df811f40163550e9c198b8e34778b5664c72367f4bde06 |
| A | semantic/checked_replay.py | 2614 | d0922ab0c458d9d382e1f9c851c52731c4a71256870000862dbebf5d38366b24 |
| H | semantic/run_head_edit.py | 18348 | fe0681ef732b660db0b195bda21cf9ab40b0d6cd8b7fe0c69ade7b9e67198b6f |

L 只为核 J 所借的 public_features 布局；其旧 source-at-request 观测时序不能替代 J 的 current-at-due 时序。H 只用于核 loader 的数据来源，不运行它的旧实验。完整来源对象见 SOURCE_BINDINGS.json。

既有理论为 [63d573e… / THEORY_ZH.md](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/63d573e1fc6058064a877d61aa7626abe8419e67/qualification/wsp_homogeneous_belief_circuit_20261201/THEORY_ZH.md)。本审计不声称发明有限时域 PWLC、alpha-vector 或 incremental pruning；也没有实现新的 pruning 算法。

## 3. 85-input 的真实组成与可观察性

D.NumpyPolicy 要求 joint-policy-v1、public_dimensions=43、head_dimensions=[85,48,4]。renewal 分支返回 mass、bank、pub；V.semantic_inputs 明确按 [pub,mass,bank] 拼接。由这个维度合同，目标 mass 长度为 \(85-43-9=33\)，即 n_grid=31。**新 loader 仍须逐件验证这个关系、coordinates 长度和 33×33 表形状；本审计没有重新读取私有 checkpoint 来替其验收。**

| 输入块 | 下标 | 来源及依赖 | 可否直接当真实环境 oracle |
|---|---|---|---|
| public | 0..42 | J.public_features：L 的36项，加六个 drive 和 prior_distance | 否；这是公开 schedule 和已发生 controller 状态 |
| mass | 43..75 | D.represent：checkpoint prior、stored transition tables、已完成观测和已存 confusion | 否；它是模型自身 law 的过滤状态 |
| bank | 76..84 | 同 mass 向三个 horizon 推进，对三个阈值取质量 | 否；它是同一自身 law 的 forecast |
| deadline / threshold0 | x[83]，即 bank[7] | horizons=(min(t+1,6),min(t+2,6),6)，thresholds=(-.5,0,.5) | 它可在 policy 接口内合法获得，但不等于未知真值 |
| learned hidden | H[0..47]，另 H[48]=1 | 85→48 tanh，旧表示与 roundoff profile另行认证 | 本审计不证明其保留所有决策充分信息 |

mass 不读尚未完成的 packet，也不读 evaluator-only fixed_deadline_label。GRU 分支则使用 learned recurrent state、softmax mass_decoder 和 learned bank；本桥接明确拒绝把它混成 renewal own-table filter。

P.WorldPolicy 已有 structural='P'：它保留 learned continuation 三分数，直接用 feature 返回的 bank[7] 作 \(1-2p,2p-1\)。因此“可以读自身 law 的 terminal forecast”已有明确源码先例，不能把新接口描述成首次发现的 Bayes 修复。这个源码先例也不证明该 arm 的效果、全域正确或原 B49 线性头能够实现它。

在实数代数下，bank[7] 与 J.Oracle.posterior 指向同一自身 law 的 deadline-positive quantity；原 F64 实现使用的 masked sum / matmul reduction 可能不同。**源码含义一致不是已经完成逐字 parity 的证据。**

## 4. 过滤、due 与费用必须逐项对应

J 的 schema 是 joint-current-at-due-fixed-deadline-v1，deadline=target_tick=6，初始 budget=3。动作 ID 固定为 STOP=0、WAIT=1、READ=2、REPAIR=3、SUBMIT_0=4、SUBMIT_1=5。

### 4.1 无观测区间并不重新归一化

D.represent 与 J.Oracle._uncached_mass 都先作 mass @ T。当且仅当本 tick 有完成的成功观测时，才乘 emission 列并除以其 sum。P.OwnTableLaw 只要求存表有限、非负、形状正确、F64 行和偏差≤5e-11；这不是精确行随机性。

所以不能在新编译器中：

- 每 tick 自动把 mass 归一化；
- 将常数坐标 \(b\) 替换为 \(\sum_i m_i\)；
- 把 failure 的权重从 f 改成 f·sum(m)；
- 把 fee 一律在 outcome 总和外扣一次。

这些改动会改变原加权 recurrence，尤其在行和不精确1时。

### 4.2 pending 和 completion 顺序

READ 请求创建 (source_tick=t,due_tick=t+delay[t])；due_request 只在 due_tick=t+1 时要求 completion。每个 continuation 都先完成本 interval 的物理 transition，然后在 interval 末读取 due 观测。emission 使用 reliability[due-1]。J.Owner 实际读取 packets[due-1]。

这与 L 中按 source_tick 取 packet/reliability 的旧任务不同。不能因两者动作名称相同而复用旧时序。pending、due_tick、budget、broken 以及完成观测 history 都应保存在 controller 身份中。

### 4.3 REPAIR 与 history

REPAIR 只在 broken 时合法，清除 broken 并加 repair_price；它不重设潜在物理 mass，不清空成功 observation history。失败会清 pending、置 broken；成功才追加带 observation_tick 的历史。该 law 的 terminal target 是 deadline-six 的状态方向，不是“曾到达”事件。

因此：

- sensor REPAIR、潜在过程的物理 reset、first-passage hit memory 是三个不同接口；
- 既有独立三状态 hit-memory 原型或事件反例不能直接作为此85-input checkpoint修复；
- 若真实目标改为 first-passage，则必须新增目标状态/law/schema 或给出充分统计证明；不能悄改 target 文字而沿用当前 terminal 向量。

### 4.4 完整 charge 前缀

J.successor 按原顺序：READ/REPAIR fee 加到 charges，再推进 tick/elapsed，再加 latency_price*duration。Bellman edge fee 是返回状态 charges 减去旧 charges，位于 probability*(child_value-fee) 内。

P.markov_key / J.Oracle.key 不保存 charges；J.Oracle._state 从该 key 恢复时 charges 默认为零、elapsed 用 sum 重建。V.build 却枚举 full canonical states，并从真实完整前缀计算 fee。实数中相同 fee 可合并，不足以证明两条 F64 路径的 fee 字相同，因为加到不同前缀后再相减会舍入。

**最小新桥接先保完整 controller prefix 或显式保原 fee 字；在证明之前不得用旧 Markov key 的相同来合并费用身份。** elapsed、last_symbol/reliability 也属于原 public input，恢复或删去它们必须有对应范围证明。

## 5. 同 source law 的 homogeneous 对应

使用列向量 \(z=(m,b)\)，\(m\ge0,b>0\)，并令当前自身过滤质量为 \(p=m/b\)。固定 public schedule 和完整 controller 状态 c 后，T、due emission、f、fee 是有来源的系数。下列等式是**精确实数层**，不是原 NumPy 每条指令的同字声明。

| 分支 | 子坐标 | 说明 |
|---|---|---|
| 无 due | \(m'=T^\top m,\ b'=b\) | 不自动 normalize |
| due failure | \(m'=fT^\top m,\ b'=fb\) | failure 独立权重 f；不添加成功历史 |
| due success y | \(m'=(1-f)D_yT^\top m,\ b'=(1-f)\mathbf1^\top D_yT^\top m\) | Bayes 分母与成功分支权重共同进入 b' |
| 精确零权成功分支 | \((0,0)\) | 由非负性推出 m'=0；不作0/0 |

对 deadline-positive 向量 \(g_c=T_tT_{t+1}\cdots T_5\,1_{\mathrm{coordinates}>0}\)，terminal 线性形式为
\[
L_0=0,\quad L_4=b-2g_c^\top m,\quad L_5=2g_c^\top m-b.
\]
每个 continuation：
\[
F_{c,a}(z)=\sum_o\left[F_{c_o}(M_o z)-\mathrm{fee}_{c,a,o}\,(M_o z)_b\right],
\qquad F_c(z)=\max_{a\in legal(c)}F_{c,a}(z).
\]
由于 branch map 线性、费用线性且 horizon 有限，有限 alpha / affine-ReLU 表示成立。非随机行和不破坏这个代数，但会改变权重和价值幅度；不能使用概率 contraction 简界。

把该值叫概率期望还需原 admissible domain：后验/terminal quantity 位于允许区间、系数非负、归一化分母正、所有实际路径有限。该代数在更大锥上的延拓不自动有这些物理解释。若 b=0 而 m≠0，不得按“零质量状态”删掉；可安全删掉的显然情况是整个子坐标为零，或已有严格全域零支撑证明。

## 6. 真正缺少的三道数值桥

### 6.1 系数来源闭包

T 可以直接来自 authenticated checkpoint 存表字。emission 则包含 reliability、1-r、confusion 以及原 checked_mm；它不是只看模型文件就自动取得的既存结果字。新 capsule 必须逐系数说明：

- STORED_F64_EXACT：把某个原存储 word 作为精确实数；
- DERIVED_EXACT：用有来源的精确实数按新规则构造，明确与旧 F64 派生过程不同；
- DERIVED_SOURCE_F64：一次声明且计费的旧算序派生，保返回字和 numeric profile。

三个来源不可混写。没有保留的 emission/fee 字不能声称“从旧结果恢复”。缺少 private input 时不重造。

### 6.2 原 F64 不是全域齐次函数

原 filter 内有舍入归约、除法与成功观测归一化，fee 有舍入前缀差。RN 也不是全域正齐次映射。例如最小 subnormal 的一半在 ties-to-even 下舍入为零，乘2后的精确数却舍入为最小 subnormal。

所以“把原 F64 constants 当精确系数”的 circuit 证明覆盖新的实数 law，不覆盖原完整 F64 函数。要连接原图，必须另做：

- 原输入/存表字与 source-profile 的完整认证；
- 系数/输入误差 \(\rho,e\) 的来源和实际执行顺序；
- 每个 actual node 的 finite/roundoff 前提；
- 同一全 legal Q*、mask、fee、edge、state 对应；
- 严格 gap 或保守 loss certificate。

原 float v2 的3项点态控制只验已声明算子的实际残差界；它不是33-mass law 或 H49 的资格，不能代替上述条目。

### 6.3 exact 数值类型与容量

原公开 exact compiler 的 i128 Rat 对简单2类有理 fixture 足够，但并不能容纳任意 binary64 系数，包括2^-1074，以及稠密33维、六tick的乘积和 alpha-vector增长。当前 nonnegative dyadic bound 也不能被当作已经实现了带符号 alpha coefficient 的 exact arithmetic。

最小扩展需要明确的 signed wide-dyadic / arbitrary rational 实现与逐操作位长/节点/策略 cap；或明确返回 OUT_OF_DOMAIN/RESOURCE_ABSTAIN。不能把合法输入的 overflow refusal写成“law不可编译”。没有新实现和边界推导前，不启动实际33维编译来碰容量。

## 7. law 可观察性与 loader 的隐含依赖

P.OwnTableLaw 只消费 checkpoint stored tables、coordinates、initial_mass 和 confusion；不读取 raw/nominal truth parameters。D.represent 的 renewal 分支只使用合法已完成的 history。这给出一个可以设计的 observable-own-law接口。

但 **P.load_context 不是无truth的进程入口**。它 exec H.run_head_edit 顶层，后者载入 joint_protocol.json 与 truth_transitions.npz，并构造全局 TableLaw。虽然指定 OwnTableLaw 函数不使用这些对象，不能由此声称那个进程从未接触 truth 资产。当前读取的 semantic 目录也不是该 legacy bootstrap 的完整独立依赖包。

最小 native adapter 应直接白名单解析：

- 自身 checkpoint 的 schema/family/n_grid/coordinates/confusion/core.tables；
- 原 public schedule；
- 已发生的完整 controller state / history；
- 明确 provenance 的 fee 与已存参考对象。

它不需要载入 w1/w2/bias、GRU、truth_raw、truth_transitions、私标签、未读 packet 或教师 qstar 才能执行自己的 law。若后续参考检验另需 oracle/图，应与 policy入口分离、先固定源和输入，不把参考值输入到待验 circuit。

这是**接口设计约束**，不是已完成的 sandbox 或访问控制资格。

## 8. 限制展开的安全方式

以下只是可实现方向，不宣称已编码或给出多项式复杂度。

1. **系数/结构 hash-consing**：相同 exact coefficient、相同 controller+law 身份和相同子结构可以共享不可变定义。实际 activation 必须由 (function_node, actual input z) 区分；同函数在两个 branch map 后收到不同 z 时不可共用一次值。
2. **逐动作保留标签**：不同 action 的同值 alpha 不能丢掉最低ID tie语义。先输出全 legal Q，再按固定 action IDs 选最大；max(x,y)=x+ReLU(y-x)的值电路并不独自编码 action winner。
3. **exact 重复与简单支配删除**：同动作内完全相同 alpha 可去重；在完整非负输入锥上，分量不大的 alpha被分量不小的alpha支配是一个充分规则。更窄可达域上的支配需要额外准确证书，不以近似LP或sampling当证明。
4. **正支持剪枝**：只对声明域中 identically-zero 的 branch，或一次固定点上已经证明完整子坐标为零，剪去对应项。不能从 rounded occupancy=0、当前样本零概率、m.sum≈0推出全域零。
5. **预算先于爆炸**：每个跨分支策略组合、系数乘加、返回节点都计数；先保前缀再 cap 拒绝。共享可以降低工作，不改变最坏指数增长的事实。

## 9. 最小后续资格路径

详见 QUALIFICATION_PLAN.DRAFT.json。建议先关闭实际接口而不是再增加无关toy：

- 第一阶段只为单个原 renewal checkpoint / 固定 public schedule 构造 LawCapsule33，先核全字和合法字段，保原表/derived coefficient来源。所有原件与 execution identity 在执行前封存。
- 最小科学点选择一个**事先按结构键固定的原可达 tail controller**，remaining horizon≤2，含原33维mass与本任务真实due/fee语义。不得用价值/成功率选择 tail，也不生成新随机world。该点只为实际接口与算序作资格，不是六tick全政策或泛化结果。
- 新 signed exact arithmetic 与维度一般化先由源码计数推导最大合法工作，再一次 native compile/evaluate，和独立 normalized finite-policy recurrence比较。原公开2控/float3控不重跑。
- 如目标是原 F64 graph 而非 exact-law，必须增加原完整状态/edge/fee对应与误差门。可复用已存图/参考，不重算 encoder 或旧 heads来制造缺失参考。
- 只有该接口闭合后，另预声明六tick compile资源和policy selection；是否有容量完成需要真实报告。任何 old exact-word gate失败仍失败。
- 最后，真正收益比较另需同数据/同目标/同law权限的对照、完整准备成本和独立新样本。旧6592阴性、旧8192未完成和当前Fresh5协议都不改变。

目前执行资格仍 **DRAFT / NOT_AUTHORIZED**。缺少输入wholepins、signed算术实现、实际状态/派生系数适配和预算推导，不能以本文件越过这些门。

## 10. 不可变 gap 图

```mermaid
flowchart TD
  S["已pin自身law与原source"] --> C["LawCapsule33与完整controller"]
  C --> X["signed exact编译与容量"]
  C --> N["原F64派生系数与状态对应"]
  X --> R["actual-input circuit / Q*"]
  N --> E["误差与finite前提"]
  R --> A["动作gap或NDU损失证书"]
  E --> A
  A --> V["独立任务质量验证"]
```

S的函数来源审计已完成；C及之后为明确待闭接口。该图没有把原研究DAG变成真实交易环境，也没有把公开算术控制变成checkpoint效果。

## 11. 已补的最小适配源码（仍未执行）

本快照另含 source/law_capsule.py 与 source/law_adapter.rs，具体接口、52927字节上界和未闭权限列于 ADAPTER_SPEC.md。它们只认证/投影原字节及声明branch/fee recipe；没有调用旧bootstrap、过滤、H、DP、compiler或任何private input。signed exact系数、actual mass来源、费用算序资格和容量仍未关闭，不能把‘源码已写’更新为实际通过。
