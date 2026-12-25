# Q147 V79：保存语义响应的严格幅度阈值

本轮唯一实际计算成功。V78 已保存的十个精确响应中，八列给出有限的单列严格幅度阈值；在原十个 tap 坐标、明确采用 (H=I) 时，联合系数的必要下界为 \(\lVert z\rVert_2^2>0.0000129397857255\)（此处数字是显示近似）。这回答了“破坏保存对偶阻碍至少需要多大新增读出系数”，尚未构造旧头系数、新参数槽或实际模型候选。它不等于有效权重预算或端到端收益。

客户端日期标识为 2026-12-20。原控制记录中的设备时间戳保留原值。科学 key 为 `wsp601614-q147-saved-semantic-thresholds-workspace-20261220-v79`。事前协议、请求及源文件保持冻结字节；协议中的“未执行”是其冻结时状态，实际完成状态由本报告、原始结果和终态回执补充。

## 1. 实际结果

从六件已保存输入中，程序只解码原 O 层 gap 与十个 V78 响应；没有重新计算任何状态特征、响应均值、原约束、rank、LU、模型前向或求解器。

\[
g_O=\lambda^\top b\approx0.000277522511694,
\qquad
\sum_{j=1}^{10}\mu_j^2\approx0.00595208808946.
\]

八个非零单列的结果如下。表中系数必须取所列符号，且绝对值必须**严格大于**阈值。所有小数均是保存精确有理数的 12 位有效数字显示；决策应读取 `THRESHOLD_RESULT.json` 的精确分子、分母。

| 固定特征 | 通道 | 系数符号 | 严格幅度阈值 \(g_O/|\mu_j|\) |
|---|---|---|---:|
| `remaining_ticks` | Q1 | 正 | 0.0754641221903 |
| `remaining_ticks` | Q2 | 负 | 0.0758865842451 |
| `information_age` | Q1 | 负 | 0.00497388559425 |
| `information_age` | Q2 | 正 | 0.00523380258811 |
| `completion_next_boundary` | Q1 | 正 | 1.88077391060 |
| `broken_remaining_ticks` | Q1 | 负 | 3.06406669139 |
| `remaining_latency_charge` | Q1 | 负 | 0.690506094128 |
| `remaining_latency_charge` | Q2 | 正 | 0.692909785388 |

`completion_next_boundary / Q2` 与 `broken_remaining_ticks / Q2` 的响应恰为零，没有进行除法。V78 的来源语义说明：Q2 对应合法 READ；合法 READ 的已有状态没有 pending 且不 broken，而这两个冻结 tap 分别描述已有 pending 的下一边界完成、已有 broken 的剩余时间。这里的零不否认“新发起 READ 的未来完成”可能有价值；那属于另一种动作条件特征，不是本轮冻结的两列。

联合十维原坐标得到：

\[
\lVert z\rVert_2^2>
\frac{g_O^2}{\sum_j\mu_j^2}
\approx0.0000129397857255.
\]

相应范数下确界的显示值约为 **0.00359719136626**。`RESULT_DISPLAY.json` 仅为显示做了一次 Decimal 平方根；精确科学产物保存的是有理数平方下界，没有把显示平方根冒充新的有理数或区间保证。两个零响应坐标仍保留在原十维轴中，没有替换特征或压缩为事后选择的轴。

## 2. 必要性、严格性和条件充分性

沿用 V78 已冻结的记号，99 个支持 group 的旧比较矩阵为 \(A\in\mathbb R^{99\times147}\)，129 个原成员约束为

\[
a_i^\top q+z^\top c_{is}\ \triangleright_i\ b_i,
\]

其中 12 个支持行是严格不等式，其余是闭不等式。保存的原正权重满足

\[
\lambda_i>0,\quad \sum_i\lambda_i=1,\quad A^\top\lambda=0,
\quad g_O=\lambda^\top b>0.
\]

V78 实际验证五个特征在每个原 group 内恒定，故十列均有 \(c_{is}=c_i\)，且每列精确 \(L_j=\mu_j=U_j\)。对约束作正权加和，旧头项消失；至少一个正权严格行保证总和严格：

\[
\mu^\top z>g_O.
\]

因此，只有第 \(j\) 列非零时，\(z_j\) 必须与 \(\mu_j\) 同号并满足 \(|z_j|>g_O/|\mu_j|\)。联合坐标由 Cauchy–Schwarz 得到

\[
g_O<\mu^\top z\le\lVert\mu\rVert_2\lVert z\rVert_2,
\]

从而得到上述严格平方范数下界。该必要性不依赖旧头 \(q\) 无界；给旧头增加限制只可能使可行性更难，不会取消必要条件。

若进一步**条件性承接原支持矩阵 rank 为 98**，并允许旧 \(q\) 完全无界，则 \(\operatorname{im}A=\lambda^\perp\)。当 \(\mu^\top z>g_O\) 时，令 \(r_i=b_i-c_i^\top z\)、\(\delta=\mu^\top z-g_O>0\)。由于 \(\sum_i\lambda_i=1\)，有

\[
\lambda^\top(r+\delta\mathbf1)=0.
\]

于是存在 \(q\) 满足 \(Aq=r+\delta\mathbf1\)，所有 129 个成员均获得正余量。对单列，这说明表中的阈值是在这些前提下的可行幅度下确界；对联合十维坐标，可沿 \(\mu\) 方向取 \(z=(g_O+\varepsilon)\mu/\lVert\mu\rVert_2^2\)，并令 \(\varepsilon\downarrow0\)，得到平方下界的条件紧性。这里仅给出推导，没有构造或计算该方向的实际候选。

原 rank 为继承证据：V78 原件保留了原 rank trace 和独立对偶核验，独立核验明确未重算 rank；当前仍未恢复原 `ipm-farkas` 实际运行与本地 `exact_support.py` 之间的完整源码归档连接。V79 不补造该连接，不重新计算 rank。八个保存响应、单列必要阈值和联合必要下界本身不需要把这个来源缺口宣称已闭合。

## 3. 系数单位与真实权重的距离

阈值对应的是 V78 的**原始特征单位**。`information_age`、`remaining_ticks`、完成边界指标、broken 条件时间和 `remaining_latency_charge` 具有不同定义与尺度。将某列乘以常数会反向缩放其读出系数。因此不能仅凭表中数值较小就称某特征修改更便宜、收益更高或更稳定。

本轮 \(H=I\) 只衡量十个新增 tap 系数；没有计入为满足其余比较而变化的 147 个旧头系数，也没有推导 tap 系数到真实 checkpoint 张量的线性或非线性映射。即便承接 rank98，条件充分性的旧 \(q\) 也可能需要很大幅度，或者违反全量问题的原 box、保护约束和数值要求。

因此本轮结果不具有以下已实现含义：全量 18,545 条约束可行、实际权重全局/分层预算通过、RN/F32 实现正确、原生参数槽已经可写、HIA owner 已认证质量、First-Passage/Reset 或 Call/Put 已修复、策略 NDU 或风险收益已提高。后续需要首先确认完整约束的可恢复输入和语义列的真实实现路径，再冻结新的约束问题。

## 4. 输入与执行身份

输入闭合链为：V78 完成 RESULT 与 EVIDENCE_INDEX → 被索引的 BOUND_INPUT_IDENTITIES → 其实际 rebased manifest → manifest 所绑定的原 INDEPENDENT_FARKAS_RESULT；另一输入是同一索引绑定的 FEATURE_RESPONSE_SUMMARY。六输入共 381,166 字节，路径、长度与 SHA 均列于 `INPUTS_AND_SOURCE_FROZEN.json`。程序核对原 O gap，不使用 guarded E 或 numeric D gap。

| 对象 | 字节数 | SHA-256 |
|---|---:|---|
| 冻结 worker | 14,325 | `9262b78f23d6b9710d8ebd2d4227398a3b0bebda5699224ea8bcc5b5774c9294` |
| 输入及源码冻结 | 2,276 | `cb0b2f8942b94b432b27f615dfaa1093b37dd93ba4c362e5bee54feeb634abfe` |
| 冻结 REQUEST | 2,315 | `c0cbf40f23f8ff8c02a703d104cf5d2954b3331847417a2ea0aaf854bfa825e4` |
| 根节点执行前审阅 | 1,276 | `3b4c687b28af0353d59b4cdcb13a6d3f61f10663c563c2dd60e074cade6b4be7` |
| 原始 THRESHOLD_RESULT | 40,625 | `d12c879efa2f278e480dfa5be1bf61fd2d9628622f1fa7c9008e6fda7daafbb9` |
| 原始 TERMINAL | 597 | `53f0369aeacb6cabfe6638d8fe57c7edd9ce735dacc529392985cc54a877fb70` |

第一条工具调用在派发前被中止，`TOOL_ATTEMPT_01_NOT_DISPATCHED.json` 明确记录科学派发为零。随后唯一实际 worker 调用返回 exit 0，工具 chunk 为 `7a74ea`。没有科学重试、旧版本重投或失败结果覆盖。

## 5. 实际成本与完整保留

本轮解码 11 个保存有理标量，完成 11 次乘法、10 次累加、9 次除法，共 **30 次有名二元有理运算**；started 与 returned 均为 30。另有 8 次绝对值构造、1 次零初值。最大规范值为 11,342 bits，低于冻结上限。字段、字节、符号检查和 Python 运行开销均实际发生，不能把这 30 次有名运算描述为 30 条机器指令。

终态自报 CPU **0.037425621 秒**、wall **0.272587179 秒**；外层工具 wall **0.670230276 秒**。事后显示单独使用 CPU **0.003135009 秒**、wall **0.003133264 秒**，不混入原科学预算。合作 CPU 1 秒 / wall 4 秒、进程 CPU 2/3 秒、alarm 5 秒、AS 128 MiB 等原限额均未扩展。

INTENT、25 条完整 EVENTS、THRESHOLD_RESULT、TERMINAL 四件原输出全部保留，逐件 SHA 和长度收在 `OUTPUT_COLLECTION.json`；终态中的结果 pin 与实际字节一致。正常退出没有 FAILURE_PREFIX。事前源码/请求/审阅、派发前中止记录、唯一实际执行回执和事后显示均保留独立身份。

## 6. 后继工作边界

下一步是来源与实现映射：定位原 18,545 条约束及完整成员状态的已保存输入；区分原比较行、过滤后活跃行和世界成员轴；核对新增语义列能否通过真实模型参数族实现。原生 F32 工件事务的 existing-word 修改能力不自动建立新特征列，也不自动证明有效权重预算或行为质量。当前没有新模型候选、求解器请求或训练调用。
