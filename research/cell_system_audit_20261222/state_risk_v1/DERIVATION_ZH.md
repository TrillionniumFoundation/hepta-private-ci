# MEM / PRED / CTRL：可检验的条件状态风险片段

日期：2026-12-22。状态：Python 浮点参考与 Q24 整数影子已经实现；尚无新正式 E，实际 HIA native 调用为 0。

## 1. 范围、输入与已知失败

原始 `gate.py`、`memory.py`、`observations.py` 来自固定提交 `cbae9bf26407225452148539dc1cacf6b4ceea1c`，原样保存在 `original/`，路径和 Git blob 身份见 `INPUT_IDENTITIES.json`。研究路径为 [reference_v1](https://github.com/TrillionniumFoundation/hepta-private-ci/tree/cbae9bf26407225452148539dc1cacf6b4ceea1c/research/cell_biomimetic_20261221/continuation_v2/learned_gate/reference_v1)。前置设计为 [GATE_CONTROL_RESEARCH_ZH.md](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/2bcb451d7c54bf8b2e858690ed86b30ed0263492/research/cell_system_audit_20261221/GATE_CONTROL_RESEARCH_ZH.md)。

本片段针对两槽 first/latest 记忆：HOLD 保留；WRITE 仅在 first 为空时写 first，同时覆盖 latest；RESET 清空两槽。payload 为合法可见的整数 code ∈ [-2048,2048]，计算时用 x=code/2048；0 是合法已写值，不能据数值 0 推断空槽。新增接口允许控制器读取自己的两槽状态及 payload，后续比较必须给强基线相同的信息权限。理想事件、理想记忆和未来输入只属于评估器。

既有观察不能抹除：旧 shared hold-suffix 上 learned 相对 fixed 的 NMSE 差为 +0.0442356030；旧 margin 相对 learned 的 mixed IID / shared 差分别为 +0.0091306706 / +0.0058307264。旧 8 个种子和已看过的 seed 0 native 运行不进入新的泛化确认。此次没有用这些结果调门槛。

## 2. 精确结论需要的概率结构

令 F(t-1) 为过去合法可见历史，G(t)=F(t-1) 加当前 observation 与 payload。E(t)∈{H,W,R} 是潜在真实事件，S*(t-1) 是理想旧记忆。以下结论要求：

1. q=(h,w,r) 是真实条件概率 P(E(t)|G(t))，非未经验证的置信度。
2. 条件联合分布可分解为 P(S*(t-1),E(t)|G(t)) = P(S*(t-1)|F(t-1)) · q。这个条件同时要求当前证据不改变旧目标状态的后验，并要求事件与旧目标条件独立。
3. payload 在动作之前合法可见，真实写入原语和下文代价定义成立，初始理想状态已知为空。

IID 事件与 IID 观测噪声、独立 payload 满足这里需要的结构。跨时间共享 nuisance 的未知隐变量通常不满足它：当前 observation 也会改变过去事件和旧理想记忆的后验。单独维护 6 个边缘矩不能修复这种缺失。shared / drift 情形中的因子化风险头只能标为近似；精确扩展需维护 nuisance 与目标状态的联合信念，或对每个 nuisance 假设分别维护条件矩再正确更新混合权重。

`test_conditional_independence_is_necessary` 给出明确反例：旧槽以 1/2 概率空、以 1/2 概率含 +1；仅在空时 WRITE，payload=-1。真实新有效概率为 1、新均值为 0；错用独立分解会得到 0.75 与 0.25。此测试的目的正是阻止扩大适用条件。

## 3. 六个矩及递推证明

每槽以 I 表示有效位，Z=I·V 表示零填充值。保存 v=E[I]、μ=E[Z]、ν=E[Z²]。两槽共 6 个有界量，初始全为 0。按 H/W/R 分情况并对上述条件联合分布取期望，得到：

\[
v'_f=h v_f+w,\quad \mu'_f=(h+w)\mu_f+w(1-v_f)x,\quad
\nu'_f=(h+w)\nu_f+w(1-v_f)x^2;
\]
\[
v'_l=h v_l+w,\quad \mu'_l=h\mu_l+wx,\quad \nu'_l=h\nu_l+wx^2.
\]

例如 first 的 WRITE 分支中，旧槽有效时保留 Z，空时写 x，因此期望为 μ+(1-v)x；HOLD 分支为 μ，RESET 分支为 0。二阶矩用同样的互斥分支计算，没有把 E[Z²] 错写成 E[Z]²。

这是充分统计量对指定损失的精确递推，不是对完整记忆联合分布的恢复。两槽从同样空态开始且同步 WRITE/RESET 时 v_f=v_l 恒成立。下文三个动作的风险都包含同一个 ν_f+ν_l；动作排序只需要 v、μ_f、μ_l 三个统计量。完整 6 个量保留给绝对风险报告与数值资格验证；未来 HIA 可另做 3 统计量实现，但不能省掉对齐验证。

## 4. 固定损失与当前动作最优性

对动作 a，先用实际拥有的记忆 M(t-1)、当前 payload 计算候选实际结果 (y_j,u_j)，其中 y 为有效位，u∈[-1,1] 是候选数值。每槽损失为 (y_j u_j-Z*_j)² + 1[y_j≠I*_j]。两槽总损失除以 **10** 后位于 [0,1]；数值误差和有效位误差权重均为 1。

按原 owner 记账规则，H/W/R 的 MEM 调用数投影分别是 2、4+1[first 空]、4。固定 λ=167772/2²⁴≈0.009999990463256836，每步目标加 λ·calls/5，故总目标位于 [0,1+λ]。这些是 Python 内的 native 工作量投影，不能冒充实际 native 调用或 CPU 时间。

条件风险为：

\[
R_t(a)=\frac1{10}\sum_{j\in\{f,l\}}
\big[y_j u_j^2-2y_j u_j\mu'_j+\nu'_j+y_j+v'_j-2y_jv'_j\big]
+\lambda\,\mathrm{calls}(a)/5.
\]

展开平方并使用 y∈{0,1} 即得此式。因此，在第 2 节条件成立且候选原语准确的前提下，argmin_a R_t(a) 是给定当前合法信息、实际旧记忆的**条件当前损失最优动作**。并列按 H、W、R 顺序选取。

这不证明有限时域总损失最优。实际动作改变之后的 own memory；没有把未来状态和损失纳入 Bellman 递推，就没有有限时域最优性结论。学习后验错误、shared nuisance 模型遗漏、浮点到 Q24 概率替换，也不由该命题自动覆盖。下一步强基线至少应包括同信息有状态的后验 MAP / nuisance 滤波基线，不能只比无状态分类器。

## 5. Q24 影子与数值边界

Q=2²⁴。payload 转为 x_Q=8192·code，平方为 x²_Q=4·code²，两者在完整合法范围上精确。概率采用最大余数法转换，非负且总和严格为 Q，并列按 H/W/R。所有有符号整数除法向 0 截断；不静默裁剪。越界 payload / 状态立即报错。

first 更新先计算 e_Q=trunc(w_Q(Q-v_Q)/Q)，再算截断后的 ((h_Q+w_Q)μ_Q+e_Q x_Q)/Q。latest 使用截断后的 (h_Q μ_Q+w_Q x_Q)/Q；二阶矩对应替换 x_Q→x²_Q。实现使用 NumPy int64，输入矩绝对值≤2Q 时中间乘积和保持远低于 int64 上限；目标部署仍需由真实 HIA 指令验证该乘法、截断与有界状态语义。

这里的误差边界比较“使用**完全相同 Q24 概率**的精确实数递推”与整数影子，不包含后验模型误差或初始 float→Q24 概率替换误差。令 ρ=1/Q，δ 为绝对误差界，则：

\[
\delta_v'=h\delta_v+\rho,\quad
\delta_{\mu_f}'=(h+w)\delta_{\mu_f}+w|x|\delta_{v_f}+(1+|x|)\rho,
\]
\[
\delta_{\nu_f}'=(h+w)\delta_{\nu_f}+wx^2\delta_{v_f}+(1+x^2)\rho,\quad
\delta_{\mu_l}'=h\delta_{\mu_l}+\rho,\quad
\delta_{\nu_l}'=h\delta_{\nu_l}+\rho.
\]

每动作风险绝对误差界可取 ε_R=Σ_j(2δ_μj+δ_νj+δ_vj)/10+3ρ，覆盖风险乘法、除以 10、成本项除以 5 的整数截断。实现的浮点边界递推额外加 32 个 machine epsilon 并向 +∞ 移一个浮点值，覆盖当前有界 512 步核验中的边界计算舍入。若整数最优动作与次优动作的差严格大于 2ε_R，精确同概率动作必与其一致；其余动作保留为数值不确定，不能算作已证明稳定。

## 6. 独立资格验证与当前证据

运行 `python test_belief_kernel.py`。5 个测试覆盖：精确潜事件路径穷举、数值边界/有效零、拒绝越界而非截断、必要概率假设的反例、前缀因果性。穷举使用独立标量状态机与 Fraction 有理数，12 组、每组 6 步，对每个前缀枚举全部 3^t 路径并核对矩、三种动作损失和局部最优动作，未复用被测转移函数。

另有 32×512=16,384 次数值资格决策，包含完整 ±2048 payload、合法零、无 RESET 长保留、极小 WRITE 概率。结果在 `qualification_result.json`：最大矩误差 3.045750873314118e-5，最大风险误差 1.2254529066987006e-5，最大风险界 3.3748152789315924e-5；16,381 次具有足够风险间隔，3 次间隔不足保留为不确定；整数/同概率浮点动作差异为 0。5 个测试全部通过；此轮 wall 2.1308 秒、CPU 2.1128 秒。投影 MEM 调用 40,281，实际 native 调用 0。

这些种子 970021–970023 是实现资格数据，永远不能改名为新科学 E。尚未进行任何独立泛化确认，也未证明优于强有状态基线、有限时域最优、RSI 或跨任务迁移。新 T/C/S/E 的生成器、参数搜索、归一化、预算和统计单位必须在看 E 前固定并送根代理复核；所有失败和开发成本必须累加记录。
