# Contact-region V2 与新内核独立静态审阅

## 结论与范围

未发现理论 V2 或新两模块中的确定数学、接口或覆盖事务阻断。可以继续完成后继固定规格及正常资格准备。本次仅审源码与纸面代数；没有 import、AST、Fraction 数值运行、solver、资格、H、Rust、模型或 CI 执行，没有普通 ref 写入。

| 全文来源 | Git blob 或 packet member | bytes | SHA256 |
| --- | --- | ---: | --- |
| 理论 V2，121 行 | 12302026c47dd1060d29e6e2f83840982ffe0578 | 7070 | 4f6965c9cfcbc3cbf9daf38cdd479bd392c269d18986bb9dfee4bf1af4e236d7 |
| 原 solver，393 行 | e794f2888901e088dd6d03d7b705d2129dd5a4b9 | 17505 | 9e7061985d7877b0fcbe4c476b379992276378b1a6d0162bbe4581a14f9eb044 |
| 新 helpers，169 行 | c6f254788ac04a21f07cd88912e69f364e3513a9 / source/contact_region_helpers.py | 9070 | 0151c695891499cbac4c7fa9aeafa12df6fa8d8aa98f99a6dcae8a489828aba1 |
| 新 control，161 行 | 同 packet / source/contact_region_control.py | 8991 | 4da07f58b204ae3dcfdced1d30ec321f6b4872db695d75126905693d768e888a |

c6f254 完整包为 51130 B / 2685bcf7bfaa26aa64c7a9c7b5be5a8a2caa15e82b2fb6becc43c09f3fea1b72，四成员针脚全部独立核同，包内原 solver 与 e794 全字相同。原七例没有重放；没有逐例重新阅读并声称接受。新资格菜单不属于本次已审范围。

## 1. 同一策略类的矩界

对同一非空完整有限历史策略类 Π，m-=minΠ EY、m+=maxΠ EY、q+=maxΠ EY²。a=min[m-,m+]m²，跨零时 a=0。任意策略满足 μ²≥a，因此 v≤q+−a；同时有 v≤(μ−L)(U−μ)。后者在均值区间的最大点为 clip((L+U)/2,[m-,m+])。再与支持直径平方/4 取小，得到稿中 vbar。

三个极值可以属于不同策略。不能将均值最优策略的二阶矩充作 q+：确定终值 −2 与 +1 两动作使 m+=1，而 q+=4。非空同一 Π 保证三上界非负；不得用截断为零遮蔽错误外来矩。当前 helpers 71–107 确实拒绝负候选界，并以完整原树产生的三个记录作唯一输入。

完整历史随机策略的线性矩亦由纯历史策略界覆盖；不推广为任意风险测度必有确定策略，也不把共享参数网络、缺动作样本或期望预算当成该 Π。均值区间不能替代原终值支持。共同随机费用必须保留在同一净终值 Y 内，不能因费用 digest 相同删除。

## 2. 接触与 cell 量词

对 λ>0，J−G=β/(2λ)[(η−μ)²+δ(λ−sqrt(1+v/δ))²]。G≤J，各策略接触点落在新域且那里相等，故 supremum 等式成立。β=0 不要求接触坐标唯一。

B_C=M_C+β/(2λ_C)(h²+δk²) 只上界接触点属于 C 的策略。中心 Bellman 返回策略可在 C 外接触，故单 cell 的 B_C 可以低于该返回策略的 J。新 helpers 143 仅检查 G≤J_upper，没有错误的单 cell 上界检查；control 22–41 只在完整 cover 上检查 U≥全局 incumbent，量词正确。

全局 lower 必须与实际可行策略绑定。control 12–19 保留取得较大 lower 的 cell、choices、atoms、G 与 J_band，后续较差 cell 不替换其身份。它没有用不可行松弛或其它策略的上界制造 lower。

## 3. 覆盖事务与失败前缀

control 114–134 在 pending_split 挂载父、旧 cover 和孩子索引。两个孩子分别完成后才构造 new_cover 并一次替换 active_cover；第一孩子成功、第二孩子触发工作帽时，父仍在完整 cover。两次 refresh 可先改善 incumbent，同时仍使用父覆盖上界。

helpers 140–141 将孩子上界取 min(父上界, 自身上界)，安全且保证提交后 U 不增加。control 37–40 检查 U 非增、lower 非减，保 last_valid_bounds。精确 split_boxes 保父区间两闭半区之并、非退化中点和原两坐标；没有浮点面积或抽样覆盖判定。

run_cell 在尝试前先挂载 row 和 pending children。超过 cell-call 限额的行记 NOT_STARTED_WORK_LIMIT，不伪装成返回值。原 scopes 中异常对象、first_error、partial traces 及全局已计操作保存，solve 最终重抛；不会把 UNKNOWN/异常当低值。根 cell 尚未成功时 active_cover 为空且 partial_bound_available=false。根完成之后的失败保留最后完整 cover 与有效 bound 历史。

有一个保守行为需要准确解释：如果第一孩子已将现有父 cover 的 gap 降到容差内，程序仍尝试第二孩子；该次限额可能使此次调用 FAILED，即使前缀已含更好的有效界。它不构成错误的完成声明，也不是要求扩大菜单或必须修改的缺陷。

## 4. 有限停止与实际工程帽

令 s=max(h,sqrt(δ)k)。按 h²、δk² 较大坐标二分，每两次路径分割后 s 至多减半；退化轴跳过，λ≥1 给 e≤βs²。选 K 使 βs_root²/4^K≤ε。深度≥2K 有 e≤ε；若最大叶界 U−lower>ε，而 lower≥该叶 M_C，则被选叶 e>ε，只可能在有限个深度<2K 的节点。父界 clamp 不破坏论证。

固定 64-bit J 根区间不妨碍此理论，因为每个可行策略 lower 同时保留精确 M_C。只用较松的 J_lower 会丢失这一证明前件；新代码使用 max(M_C,J_lower)，正确。β=0 或双轴退化时根半宽误差零。

接口允许 tolerance=0，而理论只对 ε>0 保证无工程帽的有限停止。应在合同中明写零容差没有一般有限停止保证，不必为了这个范围说明修改算法或追加资格。有限数学停止也不保证256位、250000操作、256 cell-call、CPU或留存帽内完成。

原 Arithmetic 只创建一次，arithmetic_scope 仅切换 journal 目的地，未重置计数或 maximum_bits。原 admit 的节点32、动作4、边96及完整概率/单父历史树门仍执行。max_cell_calls≤MAX_GRID_POINTS=256；额外最后一行可以是未开始的预算拒绝尝试，不应计成已完成中心调用。

## 5. 原支持域与新接口

新入口是 solve_contact_regions(problem, *, contact_lambda_upper, tolerance, max_cell_calls, journal)。它保留原 Problem、admit 与净终值范围，三个线性 Bellman 在同一个已准入树上进行。helpers 的最小/最大分支比较和概率加权，与原 solver 的节点/动作顺序及 first-tie 行为接合；三矩来自独立实际遍历，不假设同一最优策略。

原 e794 admit 112–116 按完整支持直径检查 Problem.lambda_upper。不能把例中的27/25直接代入该旧字段。新独立 contact_lambda_upper 经过 [1,64] 与平方覆盖 vbar/δ 的原精确验证；其不会重写旧支持门。这一修复已落实，没有需要追加的最小代码改动。

helpers evaluate_cell 在自己的 arithmetic scope 内调用原 bellman、induced_law、objective_band。原两个 helper 会覆写“当前 journal”的 selected_law/objective_band；当前 journal 是此 cell 独有的 row.arithmetic，因此每个历史完整或失败对象均可留存，而非只留下最后一个 cell。

这不是具有真实环境 provenance 的新 law 认证；结果的 physical_law_admitted/statistical_error_admitted 仍 false，model_calls/old_solve_calls 仍零。实际费用、统计覆盖、HIA移植、学习参数族与 owner activation 仍需独立证据。

## 6. S/R 例的独立纸面代数

S=(-1,1/2),(0,1/2) 给 μ=-1/2、q=1/2、v=1/4；R=(-2,1/5),(0,4/5) 给 μ=-2/5、q=4/5、v=16/25。β=1/2、δ=4、支持[-2,0]时，a=4/25，三方差界依次1、3/4、16/25。Raux=27/25覆盖目标725/625。

中心 η=-9/20、λ=26/25，h=1/20、k=1/25。S/R的 E(Y−η)² 分别101/400、257/400，β/(2λ)=25/104；故 G_R−G_S=1/10−(25/104)(156/400)=1/160。固定常数−1/650，M=-23129/41600，误差89/41600，B=-36/65。

J_R=(8−2sqrt(29))/5，B−J_R=2sqrt(29)/5−28/13。sqrt(29)>70/13 来自4900<4901；(70/13+5/8192)²−29=−1/169+175/26624+25/67108864>0，因而0<B−J_R<1/4096。

若先按 lambda 对分，左子中心为51/50、半宽1/50；相同均值区间下其 B=-142/255，而R接触lambda=sqrt(29)/5>26/25，位于左子之外。所以该局部 B 小于 J_R 与定理兼容；完整父/两子 cover 才上界全部策略。这里只做纸面等式与范围检查，没有执行反例代码。

## 7. 修复建议与后续范围

本次没有要求修改新两模块的确定源码缺陷。需要在新规格准确保留两项限制：

1. tolerance=0 没有一般有限停止保证；工程拒绝不升级为 epsilon-complete。
2. 单 cell 上界不覆盖其返回策略的任意接触位置；只在完整 cover 上作全局一致性检查。

根要求不追加无关资格菜单，本独审不增新用例。原七例和原实际保持历史，后继固定对照由实现者在独立版本声明。已有 SOURCE_ONLY 矩/跨零/退化/中断设计不能计为运行结果。原数学源和新两模块都未被本审修改。
