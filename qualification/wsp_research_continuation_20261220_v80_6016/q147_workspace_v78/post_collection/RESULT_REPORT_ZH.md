# Q147 V78：五个语义特征的真实十列响应与严格结论边界

## 1. 实际结果

**本轮完整计算得到 8 个非零 exact 对偶响应、2 个结构性零响应。** 五个特征在每个原 alias group 内都恒定，因此全部十列都满足精确的 `L = mean = U`。这 8 个非零列会破坏原来保存的这一条正对偶阻碍；若同时承接原支持矩阵 rank 98 的证明前提，则每个非零列都能使这 99 组、129 条展开比较在“旧 q 完全无界”的实数子系统中存在可行方向。下面给出充分性推导，不把 mean 非零本身当作整体可行的充分证据。

这是原 18,545 条约束中的一个固定支持子系统。**尚未构造新 q、z 或 checkpoint，没有验证参数范数、原 box、RN32、全策略、真实模型质量、CVaR 或 NDU 改善。** 也没有重新训练、运行模型、求解 LP 或重做 LU。原 V75/V76/V77 失败均保留。

V78 唯一请求实际 exit 0，`scientific_completed=true`、`scientific_body_returned=true`、`runtime_qualified=true`；errors、runtime denials、poison 均为空。305 个逻辑对象完整输出并逐字解码，整个 4,778,026 B 证据流没有漏字节。原结果见 [RESULT.json](sandbox:/tmp/q147-semantic-workspace-v78-601614/science/actual/wsp601614-q147-semantic-support-taps-workspace-20261220-v78/RESULT.json)，实际十列见 [FEATURE_RESPONSE_SUMMARY.json](sandbox:/tmp/q147-semantic-workspace-v78-601614/post_collection/logical_prefix/FEATURE_RESPONSE_SUMMARY.json)。

## 2. 十列数值

下表是保存的 exact mean 的 12 位有效数字显示；完整精确分子/分母以十六进制保存在原响应 JSON。L 与 U 通过原规范对象逐项相等，而不是因为显示精度相同。方向表示在本报告第 4 节条件下，新增标量 z 的可行符号，不是已经通过质量验证的生产权重建议。

| 特征 | 作用头 | exact mean = L = U 的显示值 | 子系统方向 |
|---|---|---:|---|
| remaining_ticks | Q1 / WAIT | +0.00367754243526 | 正 z |
| remaining_ticks | Q2 / READ | −0.00365706948672 | 负 z |
| information_age | Q1 / WAIT | −0.0557959177860 | 负 z |
| information_age | Q2 / READ | +0.0530250247352 | 正 z |
| completion_next_boundary | Q1 / WAIT | +0.000147557614517 | 正 z |
| completion_next_boundary | Q2 / READ | 0，精确 | 此单列不能解除原阻碍 |
| broken_remaining_ticks | Q1 / WAIT | −0.0000905732608479 | 负 z |
| broken_remaining_ticks | Q2 / READ | 0，精确 | 此单列不能解除原阻碍 |
| remaining_latency_charge | Q1 / WAIT | −0.000401911748577 | 负 z |
| remaining_latency_charge | Q2 / READ | +0.000400517524137 | 正 z |

这不是按结果选择特征的搜索：五个特征、两个头和全部成员均在执行前固定，十列全数报告。显示转换只解码十个已保存标量；没有重新求和 mean/L/U。报告表格另见 [RESPONSE_TABLE.csv](sandbox:/tmp/q147-semantic-workspace-v78-601614/post_collection/RESPONSE_TABLE.csv)。各特征尺度不同，不能把这张表中的绝对响应大小直接当作实际权重成本、风险或收益排序。

## 3. 发现的机制：扩展跨组读出空间，没有拆开现有 aliases

99 个 group、129 个成员对应 495 个 group-feature mean。实际保存的 495 个 mean/min/max 对象完全相等，且逐一与全部成员的 645 个已有 feature 对象相等。因此八个非零列不依赖挑选 alias 中某个有利成员；也没有因按组取均值而掩盖组内最坏状态。

这里发生的是**固定原表示加原线性 Q 头的约束列空间得到新方向**。新特征在每个已存 alias 内恒定，仍可能在不同 group 之间呈现原 147 维 Q 参数无法线性产生的响应。因为原保存的正 λ 满足 `Aᵀλ=0`，只要某新增列 c 满足 `cᵀλ≠0`，就有 `c∉col(A)`。这一“不在原列空间”结论只用已保存的零 adjoint 与本次新计算，不需要重新计算 rank。

不能据此断言所有这些信息都在隐藏表示中彻底丢失。它们可能被非线性编码，但当前线性头不能按原合同读出；也不能据此定位哪个现有隐藏神经元或哪组原权重已经可直接修改。新 tap 是因果可观测量，落到原 checkpoint 的真实参数槽位、代码 ABI 和权重预算仍需单独实现与验证。

所有方向都只来自这个固定合同。例如负 information_age→WAIT 系数单独看会降低较陈旧信息状态中的 WAIT 得分，正 information_age→READ 会提高 READ 得分；但本轮存在性定理还允许同时改变旧 q，**并不保证旧 q 固定、只添加该系数就会满足原比较或提升任务收益**。

### 两个零列的源码原因

原 `joint_task.py::legal` 对 READ 的必要条件包括 `pending is None` 且 `not broken`。本轮 `completion_next_boundary` 仅观察当前已有 pending 是否在下一边界完成，`broken_remaining_ticks` 仅在当前 broken 为真时非零。因此对于任何合法 READ 比较：

1. 若比较含 Q2，则 READ 必须合法，这两个特征必为零。
2. 若比较不含 Q2，该头的动作入射本身为零。

所以这两项 tap×Q2 的比较列在这一任务的合法比较域上结构性为零，而不只是十进制近似为零。保存结果中 92 个 READ 合法的选中状态均满足上述条件；59 条含 Q2 的支持行所涉及的 73 个成员也逐一吻合。整个选中集合有 12 个 pending 状态、2 个 broken 状态，但它们不能同时合法选择 READ。

这不意味着 READ 的新增请求完成时间没有价值。当前特征只看已有 pending，没有计算“本次 READ 若发出后将在何时完成”。后者是另一个动作条件特征，不应偷偷替换本轮冻结定义。本轮支持又完全没有 Q3/REPAIR 入射，不能用这里的 Q2 零响应推断 REPAIR/Reset 控制已解决。

## 4. 单列整体可行的条件与充分性证明

### 4.1 明确系统和继承前提

用 i=1,…,99 表示原支持行，S_i 表示其全部 alias 成员，总计 129 条展开比较。选择与原独立验证一致的 `≥` 法向约定：

\[
a_i^\top q+z c_{is}\ \begin{cases}\ge b_i,&i\notin J,\\>b_i,&i\in J,\end{cases}
\qquad s\in S_i,
\]

其中 q∈R^147 是**无任何范数或 box 限制**的旧 Q 参数；z∈R 是一个新增特征在一个头上的实系数；c_is 是该特征乘以原 target/opponent 动作入射；b_i 是原 O 层 RHS，同一原组展开到成员时沿用同一行，J 为保存的 12 条 strict 行。A 的第 i 行为 a_iᵀ。

承接原完成结果中的：

\[
\lambda_i>0,\quad \mathbf1^\top\lambda=1,\quad A^\top\lambda=0,
\quad g_O=\lambda^\top b>0.
\]

若还采用原 primary rank trace 对增广归一化矩阵的 rank 99 结论，则

\[
\operatorname{rank}\begin{bmatrix}D A^\top\\\mathbf1^\top\end{bmatrix}=99,
\]

其中 D 是原 exact refiner 为每个坐标清除二进制分母而采用的正二次幂对角矩阵。D 不改变 rank。增加一行至多使 rank 增 1，所以 rank(A)≥98；正的非零 λ 满足 Aᵀλ=0，所以 rank(A)≤98。故

\[
\operatorname{rank}(A)=98,\qquad
\ker(A^\top)=\operatorname{span}\{\lambda\},\qquad
\operatorname{im}(A)=\lambda^\perp.
\]

**这一 rank 前提是继承结果，不是 V78 的新计算。** 当前包保存的 primary 结果为 rank=columns=99，最后一个 pivot 的 `original_equation=147`，并有独立原字节验证保存的全部 147 个零 adjoint、正 λ、归一化和 O 层正 gap。本地旧 `exact_support.py`（9,626 B，SHA `8f3b3b2ebe4d6172c57d14e08771a5dc0670d18a509a55a700e1b0470262060e`）明确将 147 个缩放后的 Aᵀ 方程与全 ones 归一化行拼接；其哈希已有 V69 admission/proposal 绑定。不过，本次固定语义输入包不含这个源，现有本地定位也尚未恢复 distinct `ipm-farkas` 原运行 PROTOCOL 对该源码的直接连接。此处不补造连接：强可行性结论显式以已保存原 rank trace 为前提；V78 没有重算 rank/LU，独立 verifier 原件本身也写明 `rank_recomputed_by_independent_verifier=false`。

### 4.2 全成员极值与必要条件

固定 z 后，某组必须满足的最大 RHS 为

\[
r_i(z)=\max_{s\in S_i}(b_i-zc_{is}).
\]

定义

\[
L=\sum_i\lambda_i\min_{s\in S_i}c_{is},\qquad
U=\sum_i\lambda_i\max_{s\in S_i}c_{is}.
\]

那么

\[
\lambda^\top r(z)=g_O-m(z),\qquad
m(z)=\begin{cases}zL,&z\ge0,\\zU,&z<0.\end{cases}
\]

任何可行 q 都有 Aq≥r(z)；由于 J 非空且 λ 的每个分量严格为正，至少一个组必须严格，因此

\[
0=\lambda^\top A q>\lambda^\top r(z)=g_O-m(z),
\]

即 m(z)>g_O。这一步只是必要性，尚不能仅靠它宣称可行。

### 4.3 用 rank 98 补足充分性

若 m(z)>g_O，令 δ=m(z)−g_O>0，并定义

\[
y=r(z)+\delta\mathbf1.
\]

利用归一化，有 λᵀy=g_O−m(z)+δ=0。由 im(A)=λ⊥，存在实数 q 满足 Aq=y。于是对每个组的每个成员，

\[
a_i^\top q+zc_{is}\ge b_i+\delta>b_i.
\]

它给所有 129 条约束都留出严格正 slack，因而同时满足闭行和原 12 个 strict 行。**只有加入这一满像性质，必要条件才成为充要条件。** 若没有 rank 98，mean 非零最多说明这一条已保存 λ 不再正交，其他独立对偶阻碍仍可能存在。

因此本子系统在旧 q 无界时：正方向存在当且仅当 L>0；负方向存在当且仅当 U<0。若规定 |z|≤ρ，则充要条件为

\[
\rho\max(0,L,-U)>g_O.
\]

等号不够，因为仍有正 λ 质量的 strict 行。对某非零、组内恒定的列 μ=L=U，新系数的可行条件为 zμ>g_O；其绝对幅度的严格下界是 g_O/|μ|，只是可行幅度的下确界，不是可取到的最小值。本轮没有计算这个数值比值，也没有选择 ρ 或 z。

### 4.4 与本次八列结果的关系

本次五个特征在所有原组内恒定，故每列 L=mean=U=μ。八个 μ 非零使相应符号方向满足上一节的存在性判据；两个精确零列无论取何实 z 都不能解除原 O 层正 gap。报告中的“八个单列可行方向”严格限定为上述条件系统。

“破坏保存的一条对偶阻碍”与“整个支持子系统可行”是两层不同结论：前者由本轮非零响应和已存零 adjoint 得到；后者还承接 rank 98、原 group 展开语义、严格正 λ、归一化及旧 q 无界。两者都不是原 18,545 条约束、有限机器参数或端到端收益的可行性结果。

## 5. 严格范围、真实成本与复核

本轮完成 236 个原输入与 8 个原源码绑定、99 个正权重解码、61 个世界解压/JSON 解析、15,414,744 B 原解压数据、427 个公开 F64 原字、129 个状态、645 个特征值、99 行响应和 10 列结论。命名 exact 操作实际 10,344，低于事前保守 10,834 与硬限 16,384；最大规范分子 5,483 bits、分母 5,490 bits，最大 preoperation 位数界 10,979。

科学入口实际 CPU 1.283488302 秒、wall 1.296916642 秒；子进程 rusage CPU 增量 1.678750 秒；监督器阶段 CPU 0.075221958 秒、wall 1.810029313 秒。不同边界分别保留。进程限制为 CPU 7/8 秒、AS 256 MiB、alarm 15 秒、FSIZE 4 MiB、NOFILE 64、CORE 0、单核、nice 15；合作 CPU 6 秒和原 wall 门未耗尽。没有扩预算、重试或新 metadata。

解码器只核对并恢复现有分包字节，child CPU 0.373812 秒；之后仅对已有对象做相等性核对和十个标量的显示转换，CPU 0.061924268 秒。这些事后工作单列，未塞回原 10,344 个 exact 操作成本。相等性检查为 495 个 group mean/min/max、645 个 member feature 对照；没有重算 mean、极值或特征。

科学 RESULT 没有独立 PID 字段，所以监督器继续记录 `child_identity_bound=false`。真实 metadata 的进程身份有其原 V76 回执绑定；不能混为 V78 科学终态 PID 已交叉核对。该限制未被成功退出掩盖。

## 6. 下一步的唯一建议

先冻结一个**只读已有十列响应与原 O 层 gap 的严格系数阈值核**，量化八个非零列的 g_O/|μ| 以及固定原特征单位、H=I 下联合系数的必要范数下界 g_O²/(μᵀμ)。它只解释在原 q 无界条件下需要多大的新增读出幅度；不把这个人为明确的坐标范数偷换成 checkpoint 的真实层/全局权重预算，不生成或写入候选，不跑模型。

此步骤使用目前已经完整保存的两个源对象，不再等待云元数据或重新训练。预定 stdlib、固定十列、最多 10 次平方/累加、8 个正分式阈值、1 个联合分式；CPU 1 秒合作/2、3 秒硬限、wall 5 秒、AS 128 MiB、单次调用。源码与具体输入 SHA 另以独立新版本交根节点审阅，当前尚未执行。

随后实际参数实验应使用真实物理参数布局和预算，固定原 checkpoint 身份，按任务优势、候选可达占用和风险目标筛选，而不是继续强迫复现原整套逐响应合同。当前八个新 tap-head 列并未自动对应现有模型的八个可编辑槽；原 q 的有限修改成本、完整状态上的策略影响，以及 NDU/CVaR 验证都还需要闭合。这里不把它们宣布完成。

## 7. 固定原件

| 原件 | 字节 | SHA-256 |
|---|---:|---|
| V78 SCIENTIFIC_ENTRY | 130,992 | `7838c5590e0854a282b0a3a1ec9c3578de3ed78941ec25406202efb5c0272a81` |
| V78 REQUEST | 1,748 | `aa18b347f6f5060c0eb634238c8f1f292b6b7586d78f890272c8ed1e95e9232b` |
| V78 RESULT | 5,318 | `6058afed3f50bd8bfb2e854ede2624720cec0df02cb40c09363e834feffa20d6` |
| SUPERVISOR_COMPLETION | 4,501 | `8ddb184d8eb52c28562461ab46ee24f35381e957e033c5fd3458d132d727cf1c` |
| EVIDENCE_INDEX | 120,384 | `58d5d74ee523f3afc06427e0aafeb7af79e07cbb6053b3d858c7d57842e73eee` |
| FEATURE_RESPONSE_SUMMARY | 76,519 | `b137336559f623eb12512a4eee85d39666f7d75e13af76128af15ad3e325b70f` |
| BYTE_VERIFICATION | 93,162 | `cdf2c1bae5bcee213306061a27f698827b3bbe2beb36b5221ebe3cb1be14c670` |
| 保存对象相等性与显示复核 | 44,680 | `9217a5365a53e14f6e9892d6f15b936c4fa3555580ee31445c4da73e2be75865` |

305 个完整逻辑原件保存在 `post_collection/logical_prefix/`。原 8 个 part、INDEX、RESULT 与所有控制回执继续保留；根节点统一负责 Library 和 Git 发布。本报告与全部原件的最终绑定另存结果交付清单。
