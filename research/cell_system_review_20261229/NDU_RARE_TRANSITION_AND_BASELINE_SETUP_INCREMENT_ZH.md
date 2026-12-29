# 主线增量：稀有 CTMC 矩界与四模态启动费比较

固定提交：57d41979821e437f08befe4de4116fc9aca30744。本稿只读核对两份新研究目录，不重跑自然输入、求解器、模型或训练，也不修改旧报告。旧 bfc 审阅的历史结论保留；当前状态按以下新增证据更新。

## 1. 必须修正的两项结论

**原 NDU A 仍未自己完成全启动费值审计，但独立的新比较阶段已经补上这项声明费用合同内的审计。** 新阶段实际执行 26 条预先固定的基线，复用已封存 A，共比较 27 条策略；不是重跑 A，也不是只有 source-only 的计划。NDU 的生成阶段继续值更高，计入已声明求解器启动工作费后，却严格低于三个简单优先级基线，严格高于其余 23 个。这一负结果完整保留。[S1–S4]

**“没有视频实际执行”只适用于原 A，不能继续概括全部最新四模态研究。** 原 A 与最佳基线均为 (32,2,2,0)，视频未初始化；新基线中有真实视频完成至进度 8 的路径，例如 image→speech→video→text 为 (24,2,2,8)。这些仍不关闭原 A 的 TAIL/coverage 缺口，也没有建立新内容质量、共同语义对齐或训练收益。[S2,S3]

## 2. 启动费比较：实际执行与计费范围

QUALIFICATION.json 明确记录 execution_complete=true、26 个新 baseline、27 个总策略、A_rerun=false、training_updates=0。26 个子进程返回码均为 0，无 timeout。ROG 权威回执为 job 1a2c39fde97-49c7-1a083，succeeded/exit 0，科学树 148.877692162 秒、运输总计 149.812262789 秒；实际 affinity=[0,1]，整树 cgroup 2 GiB，结束前子树已静止。本轮云兼容检查没有完成 Colab 执行，不能给这些结果贴云运行标签。[S2,S5]

固定币值为 10,000,000,000 ticks/CU。各基线声明启动费为 10,000,000 ticks；A 的既存 2,313,211 completed work units 按每单位 1 tick 计费，合计 12,313,211 ticks。基线的 native 工作费为零只表示没有部署期 native 求解器调用，绝不表示 Python 选择、构图、加载、模型前向、序列化或墙钟计算免费。这些观测在报告中另列，不能把当前 CU 合同称为所有研究、主机或能耗成本已完整货币化。[S2,S4,S6]

| 策略 | 生成阶段继续值区间 | 含声明启动费的值区间 |
| --- | --- | --- |
| 封存 NDU A | [-0.2994634281720289, -0.29946342817199584] | [-0.295009059358746, -0.29500905935871224] |
| speech→image→text→video | [-0.29950504936373223, -0.2995050493636991] | [-0.2948228173562272, -0.29482281735619353] |

值越大越好。两者最终进度、模型物理资源相同：2,532,864 dense MAC、20 个 neural root calls、171 events、19,536 logical output bytes、76 owner operations；费用和调度顺序不同。A 减最佳基线的完整值为严格负区间：

\[
[-52422463331/281474976710656,\;
 -1677518825985/9007199254740992].
\]

十进制显示约为 [-0.00018624200255246, -0.00018624200248507] CU。完整值经过额外一次递归效用备份，不能把表中两列差值简单当作线性启动费。另两条胜过 A 的顺序为 image→speech→text→video、speech→text→image→video。[S2,S3]

已读冻结源码确认：baseline_policy.py 固定 24 个排列、一个 completion/remaining-MAC 贪心和 all_wait；problem_contract.py 显式核对相同 payoff、预算、合法动作、holding、cleanup 与模型成员对应，同时保留各自不同的有效身份，未绕过 owner guard。evaluation_full.py 要求全部 27 路封存后才开启 value_audit；audit_graph.py 用各策略既存启动费构造三个 38 层、334 状态、333 边、宽 9 的固定链。value_audit.py 保留所有 27 区间，以 Fraction 对原 F64 端点作有理差，不把正优势作为实验成功门。[S6]

三次实际离线 native audit 的工作单位为 465,776、466,040、465,450，合计 1,397,266，单列为审计费用，不倒灌到已部署策略。全部原生输出封存后才做 Decimal100 参考：999 次请求、633 个不同根、54 个生成/完整值比较通过。本文读取存储结果与该顺序的源码，没有重新求根，也没有将 Decimal 点值变成形式化浮点包络证明。[S2,S4,S6]

原独审报告记载 21,012 项通过；这属于该独审的既存执行，不是本稿重新完成 21,012 次检查。其 V1/V1.1 对 identity 包装与合法 stopped 终态的 schema 误读、修订和失败原件均保留，科学输入、参数、阈值与唯一实际执行未改。[S4]

## 3. 稀有跳转：新增条件性理论已经补齐什么

稀有 CTMC 正文与 ROOT_REVIEW_V1.json 已逐段核读。正文保留写作时“待审”字样；后续独审状态为 PASS_SOURCE_ONLY，不能继续把它写成尚无推导，也不能改记为实际采样资格。[S7,S8]

假设同一个已固定有限生成元 Q，最大离开率的可靠上界为 \(\bar q\)，真实离散转移严格为 \(P_\Delta=I+\Delta Q\)，\(\Delta\bar q\le1\)。另须 M>0、ρ>λ≥0、β≥0、βM≤1，真实/经验 rate 与终端满足原共同不变域条件，继续值共同处于 [-M,0]；给定未来阶段信息，当前各条目的 n 个联合后继仍需条件 IID，两个继续值表满足未来可测性。预先声明 J 项，\(\ell=\log(8J/\alpha)\)。

中心化 \(Z=Y+M/2\) 后，利用“未离开源状态时值固定”，得到

\[
\operatorname{Var}(Z)\le M^2\bar q\Delta,\qquad
\operatorname{Var}(Z^2)\le(M^4/16)\bar q\Delta.
\]

条件指数矩展开给出 Bernstein 型半径

\[
a_\Delta=\min\{1,\sqrt{2\bar q\Delta\ell/n}+\ell/(3n)\}.
\]

\(\bar q=0\) 单列为半径 0。两个未来可测值表×两个矩×双尾×J 项产生 8J 尾并合；不要求各模态边际独立。中心矩 m=E[Z]、q₂=E[Z²]，经验方差分母 n。原风险扰动常数 \(L_{\rm mom}=M+5\beta M^2/8\) 与 \(C_\Delta=(1+(\rho-\lambda)\Delta)^{-1}\) 的收缩给出

\[
E_{\rm stat}=L_{\rm mom}a_\Delta\sum_{k=1}^H C_\Delta^k,\qquad
0\le v_0-J_0^{\pi_\Delta}\le
\min\{M,\gamma+2E_{\rm stat}+2E_{\rm time}\}.
\]

这里 \(\gamma\) 必须是完整策略/求解误差；\(E_{\rm time}\) 依赖原固定 Q 时间定理及区间内响应当前状态的 Markov 反馈。固定时域和参数时，\(n\Delta/\log(8J/\alpha)\to\infty\) 是此统计上界消失的充分条件。它不是最优样本复杂度，也不是实测样本效率。固定 α 只给逐网格的高概率界；依概率、几乎处处和跨网格同时保证分别还需 α→0、可求和失败概率或预分配总预算。[S7,S8]

该改进不能套在 H36 确定推进图、未知自然 Q、任意相关在线轨迹、改用 exp(ΔQ) 的不同离散化或删去稀有失败的后继上。可靠 \(\bar q\)、真实采样接口、语义状态和抽象误差仍须建立。新目录实际采样、求根、native、模型与训练计数均为 0。[S7,S8]

## 4. 对七族研发顺序的影响

CTRL 的下一项验收应包含自身规划成本和强固定策略基线：当前任务上“更精确求出生成阶段最优”不足以证明完整部署更优。若研究规划复用/缓存或选择是否调用求解器，必须给新合同、真实费用和独立结果，不能事后把这次额外费抹掉。

PRED 新增的是固定稀有跳转结构下的统计工具；应先取得有效 Q/率上界、条件采样和完整继续值资格，再谈样本优势。该界与本 PR 的 paired-risk 小更新界使用不同结构，不能未经推导直接拼成更强结论。

LEARN 仍缺真实内容参数改变后，对下游质量、风险/费用和后继收益的独立证据。最新基线阶段明确条件方差为 0、四个独立请求、无新训练或 holdout，因此它推进的是控制与费用可比性，没有闭合自然编码器学习或递归改进。VERIFY 的进展是保留负结果、固定身份、完整候选范围和独立审计顺序；这比把“实验 passed”解释成方法全面占优更接近原 RSI 评价要求。

## 5. 固定来源与本稿读取范围

本稿直接读取两份 README、稀有跳转完整正文及其独审、baseline QUALIFICATION/ROG/SUPERVISOR 回执、27 行表及独审摘要、完整 source review，并阅读全文中列出的六件冻结 Python 源。目录树来自这两个确定 subtree 的读取，不使用已截断的全仓 compare 列表。没有重新读取全部公共发布文件或私有 tensor，也没有重跑上游审计、自然任务或此前 CTMC 全证明。

- [S1：四模态新 README](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/57d41979821e437f08befe4de4116fc9aca30744/research/ndu_portfolio_continuation_20261229/natural_inputs/four_modal_baseline_setup_v1/README_ZH.md)
- [S2：实际 QUALIFICATION.json](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/57d41979821e437f08befe4de4116fc9aca30744/research/ndu_portfolio_continuation_20261229/natural_inputs/four_modal_baseline_setup_v1/actual_rog_v1/results/QUALIFICATION.json)，Git blob a07fb5c6af922d3120a54fa39dd4e843023b161b。
- [S3：27 策略原比较表](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/57d41979821e437f08befe4de4116fc9aca30744/research/ndu_portfolio_continuation_20261229/natural_inputs/four_modal_baseline_setup_v1/independent_review/ALL_POLICY_AUDIT_TABLE.csv)
- [S4：既存独立审阅](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/57d41979821e437f08befe4de4116fc9aca30744/research/ndu_portfolio_continuation_20261229/natural_inputs/four_modal_baseline_setup_v1/independent_review/INDEPENDENT_REVIEW_V1.json)
- [S5：ROG 权威运行回执](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/57d41979821e437f08befe4de4116fc9aca30744/research/ndu_portfolio_continuation_20261229/natural_inputs/four_modal_baseline_setup_v1/actual_rog_v1/ROG_RUN_RECEIPT.json)；同目录 SUPERVISOR_RECEIPT.json。
- [S6：本阶段冻结源码](https://github.com/TrillionniumFoundation/hepta-private-ci/tree/57d41979821e437f08befe4de4116fc9aca30744/research/ndu_portfolio_continuation_20261229/natural_inputs/four_modal_baseline_setup_v1/frozen_repo/research/ndu_portfolio_continuation_20261229/natural_inputs/four_modal_baseline_setup_v1)，本稿读取 baseline_policy.py、problem_contract.py、audit_graph.py、evaluation_full.py、value_audit.py、evaluate_baselines.py。
- [S7：稀有 CTMC 完整推导](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/57d41979821e437f08befe4de4116fc9aca30744/research/ndu_portfolio_continuation_20261229/finite_ctmc_rare_transition_moments_v1/THEORY_SOURCE_ONLY_V1_ZH.md)
- [S8：稀有 CTMC 已完成独审](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/57d41979821e437f08befe4de4116fc9aca30744/research/ndu_portfolio_continuation_20261229/finite_ctmc_rare_transition_moments_v1/review/ROOT_REVIEW_V1.json)
