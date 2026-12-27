# 四模态真实执行与可见 critic：离散控制源码片 V1

## 1. 当前完成的内容

本片提供可调用的真实前向算子、局部连续 VJP、四动作 native C0 适配、完整硬输出表、目标释放门、两种全局目标及有限同时参数提案。所有新模块仅经过 AST/compile，未导入候选，未运行物理模型、codec、native、目标、VJP、FD 或新训练。

它不是旧 21 节点 Tree 的伪装。首片每行是一棵深度一的新有限图：一个原始 root，四模态动作各两个符号分支，共 9 个实际状态。两个输入合计 18 个状态，另由同一 root 的四个实际残差返回组成 16 个静态子集。每行 24 个完整四模态 bundle；两行 48 个 bundle、192 个 payload。离线分支枚举全部记账，不能当作部署时只走一个分支。

旧 23 块 829287 参数保持完整身份，包含旧物理 body、输入、四头、Walsh 初值、learned8 读出、actor 与 actor_mass。新增 T 6392、I/A/V 共 9728、四个物理 drive 共 20、可见 critic 115，合计 16255 个新参数，总计 845542、34 个块。本首片的有限提案只更新这 11 个新块；不称原 foundation encoder 或整个旧网络端到端训练。

当前 A/B 的旧实现只给全体物理状态提供两个 5 维 drive，并非四个模态资源动作。本片明确新增四个 drive 以及四个分别改变真实输出的 actuator。事件分布仍诚实复用旧两个 kernel 模板，映射为 T/I→1、A/V→2；这不是四个新学出的事件模型。

## 2. 实际动作、共同 root 与 Direct

原 input→Walsh initial→learned16→完整四头只在 root 计算一次。新 T 与三个数值残差按 T/I/A/V 固定顺序在这个实际 root 上计算，组成共同静态输出。四模态参数同时生效；不能因编辑槽不相交就推断联合行为正确。

随后一个 paid 动作首先以自己的 5 维参数和旧固定 DELTA 构造 drive，实际执行 16 次原 q.step。末状态经原 learned readout 和完整原四头，再执行所选模态的同一个 actuator。只有这个模态被采用，其他模态继承共同静态输出；实际输出并不被强制为同 context 的所有 path 同文本。

T 原字复用已冻结 text_block：前至多 4 个原 missing byte，每处 94 个 ASCII logits。数值 actuator 消费实际当前 readout16，以及完全可见的几何 hint 和 spread。I 使用中心缺失区两侧/上下可见边界，A 使用原缺口两端，V 使用可见首末帧。没有目标、目标长度、目标派生 mask 或目标质量输入。固定空间结构就是原 codec 的输入损坏结构。

数值参数槽数 I64、A256、V192 是共享参数数量，不是动作覆盖范围。一次相应动作覆盖原整个缺失区：I768、A8000、V6144 坐标。第 j 个缺失坐标使用 j mod slot_count 的参数；反向必须把所有重用的 slot 梯度相加。完整缺失区避免把一个很小的修复块误称足以覆盖 continuation 成本，同时它也显式限制空间表达力。

Direct 使用完全相同的 actuator 函数、参数、可见 hint 和 root 信息，不执行 actor、kernel、物理 ticks 或第二次 head。16 个静态子集是四次已经付费的 root 残差返回的组合，然后各自实际 compose/serialize/decode。它们是有力的同参数有限静态对照，不是全部可实现 Direct 网络的最优值，也不是独立优化过的 Direct owner。后者必须另给相同训练资源上限，并允许 Direct 不消耗无用 ticks；本片未声称已实现该额外优化消费器。

## 3. 连续反向与硬输出的界限

数值表达式为 r_j = raw_head_j + β(w_slot·[f,h,s]+b_slot)，u_j=tanh(r_j)。所选位置的 raw head bar 为 incoming_bar·tanh′(r_j)，残差参数和 feature 条相应乘 β。这里 raw head bar 已包含 tanh 导数，不能再次交给会重复应用该导数的旧 heads.pullback。

未采用位置和未采用模态的 bar 必须沿 previous_output 返回；这条边不是零。T 的 selected ASCII 条既流入原 head，也流入新 affine residual；其余条沿旧输出 carry。共同 root 的四次残差反向先累加全部 feature 条和原输出 carry，最后只调用一次 learned readout.pullback。paid 末节点各自有自己的真实 readout；其物理 q.pullback 返回父状态 carry，不擅自调用 initial 或 input pullback。

未来全局 reverse 必须先汇总所有兄弟分支 physical carry、root 输出 carry、critic/readout、kernel probability 及 C0 preference 的 state bars，再仅一次 initial.pullback，随后 input 桥及 initial 的 direct embedding/missing 条按实际图相加。当前提供的是这些可组合局部接口；没有声称新四模态完整全图 VJP 已实现或已通过。

上述是实数表达式的解析 VJP，用 F64 求值。不是 IEEE 舍入函数的导数，更不是 hard argmax、四舍五入、codec、字节 Levenshtein 或 MSE 硬质量的普通链式梯度。固定 mask、selected byte、slot 和事件支持是导数前提。数值残差为零时前向保留原 head 输出词；这个兼容分支不把实际舍入函数变成光滑函数。

## 4. 硬表、两种目标与四动作 native 接口

所有 192 个实际 payload 与 serializer/decode/visible-check 返回先完整保存、逐字身份闭合，然后才允许一次独立目标 reader。旧 Bank.reward_targets 的精确旧 Tree 门不修改。新 TargetRelease 是新 profile 的门；其 reader、真实输入/目标 manifest、暴露阶段、宿主权限及 durable typed store 必须由外层单独准入。调用方传入一个字典不能自行获得读取许可。

硬评分仍调用原 exact_reward：四个精确有理 quality，G=Σq_m/8+min(q_m)/2。源码将评分时重新解码的实际返回也保存，不能只保存最终分数。所有输入、所有最终同时生效输出都重新核对，不以 LP margin、软损失或分块正交替代实际行为。

新 modal_native_adapter 仅扩大明确 conditioning 的 action 域为 1..4、path 固定 root，并加入 actuator、critic、资源价格和共同输出身份。原 QVI、ψ、实际 raw weight→population moment→Z、隐式 cubic、当前费用位置和 fresh factor 算术原字保留；旧 adapter 不改。不复用旧 primal/handle，也不把普通 Frame 重新封为旧 Tree。每行 4 个新 LINEARIZE，全 N2 为 8，当前前向核心不执行 native VJP。

对动作 m，子值是两次实际硬 G 减各自终端费用；C0 在此之后计算，再扣该动作当前费用和动态 root 费用。Stop 是 mask15 的共同静态输出，使用自己的完整静态费用。根动作 CE 使用已实际返回的可见 policy log 词；critic 费用在此根 CE 后仅扣一次。两 context 再用原 context CE。另独立枚举 Stop+4×2 条 physical paths，按所有对应费用计算外部 CE。两者不是同一函数。

固定生成器、硬表、状态、事件 law 和费用时，NDU 的 log-policy seed 为 −context_posterior×action_posterior/4；外部 CE 的 seed 为 −global physical posterior 的相应后代质量之和/4。后者不能替代 C0 递归 credit。本片保存并返回这两组不同 seed。

native population 使用两支实际 F64 raw weights 的归一实数解释。机器 action/path CE 使用保留的 F64 log 词，其 exp 质量和未被假定精确为 1。已发表 raw-log/区间分析仍可作为另一个只读层，但本片机器值不声称完整生成图的 IEEE 外包或严格实数收益证书。

## 5. 全盒单调与误差递推

固定真实状态、系数、raw law、increments 和费用，令 p,q 是正 raw weights 精确归一的概率，d=x_plus−x_minus≠0，Z=(v_plus−v_minus)/d。隐式实数根满足

F(y)=(1+ρ)y+κy³=qv_minus+pv_plus−A tanh² Z。

ρ≥ρ_min>0、κ≥0 保证 F 在实轴严格递增并有唯一根。对子值共同盒 I=[l,u]，R=u−l，利用 |tanh z sech²z|≤|z|，右端两子偏导相对其概率的最大减量至多 2AR/d²。因此精确门

min(p,q)d²>2 A_max R

足以使整个 I×I 上两子偏导严格正，而不只是在当前保存点。源码 whole_box 用 Fraction 实施这个保守门。它不证明物理状态或整个网络的 IEEE 误差；不证明输入盒不变性。门失败只表示这一个充分条件未证明。

由于 Z 对共同平移不变，两子偏导之和恰为 1/F′(y)=1/(1+ρ+3κy²)≤1/(1+ρ_min)。现行 ρ_min=1/20 时 L≤20/21。此等式的变量是子 continuation 值；若 state/law/ψ 同时依赖被优化参数，其其他链式条不能删除。

同一正权重下 CE 的值梯度是归一指数 posterior，和为 1，因此对 sup norm 是 1-Lipschitz，即便保存 log-mass 未恰好归一。有限深度误差递推为

E_h ≤ max(e_Emit,h, max_a[r_h,a+L_h,a max_s E_child]) + e_aggregation,h + e_outside_fee,h。

提前 Emit 的误差不被剩余深度虚假折扣。r 必须包含 law、系数、局部数值求解及当前费用近似等相应项。只有同一 operator/domain 才能复用 L，不能把改初值、改生成器后的旧比较矩形自动沿用。

root 提供的更强全域条件可另作后续实现：min(p,q)|d|>A，或 27 min(p,q)²d²>16A²。它们来自 tanh 导数的全域上界，仍要求固定 law/系数。本 V1 保留已写全盒门，没有据此扩大成功范围。

## 6. 可见 critic 与入口 Stop

critic 输入为实际 root readout16、原 missing fractions4、剩余 q_step 与显式 scalar_multiply 预算比例2；新参数 22×5+5=115。它不接目标、硬收益表或 target-derived oracle。输出是有界近似值，不是误差区间证明。

单路径预算与离线表账本分开。modal_path_budget 用 actually executed common-prefix 的 ledger 差核对 prefix 工作，再给一个预先固定的单路径资源上限。controller、完整 codec 和所选一个分支都必须有余量。之后的 8 分支离线枚举仍进入更大的实际账本；不能拿这个单路径上限掩盖全部真实运行量。

当前 soft_policy 是单独的有限温度 full-support 近似控制类，不继承旧 1/16 routing floor；但有限 logits 也不等于可以精确实现任意 simplex vertex。强制 Stop 可由独立 deterministic 判据或常量静态基线实现。事件 kernel 的正支持界与 routing 域是两件事。

若可证明 |Qhat_a−Q_a|≤e_a，则在入口额外费用之前，仅当

Qhat_a−e_a−entry_fee−critic_fee > Qhat_Stop+e_Stop

时，才可给出这个候选相对免费常量 Stop 的正值余量。若退回 Stop，critic 已经执行，其费用仍然发生；不能声称有偿 router 无条件弱优于免费 Stop。常量 Stop 应始终保留在整体部署候选菜单中。外部 CE 风险门另行保留，不能由 NDU gain 代替。

本片没有已证的自然数据 uniform critic error。完整枚举一个有限表只能证明该表上的误差；训练 MSE、有限联合 FD、模型 rank、插值 margin 或少量测试均不提供整个状态域的 e_a。若要以覆盖网推广，必须另证目标函数的模数，而 hard codec 跳变通常不允许凭空假设 Lipschitz。测试集只能支持其预先声明的统计结论，不能冒充确定性全域证书。

## 7. 高质量区域、训练与接受

若所有 child gross≤1，child terminal fee≥c_T，ρ≥ρ_min>0、κ,A≥0，则 y≤max(0,(1−c_T)/(1+ρ_min))，继续值还要扣当前和 root 费用。这个 perfect-terminal ceiling 不需要猜测新算法能达到的质量。如果真实 Stop 已在此上界以上，合法最优控制就是立即输出；不能调低 ρ、移动费用或改效用尺度制造动态胜出。

首批 workload 必须由输入身份、固定损坏/mask 与已审 metadata 决定，排除旧已证明高质量 Stop 的 observation；不得先读新媒体、embedding、target 或新质量挑样。P17/P37 相关前瞻设计保留 whole annotation CSV 曾被读取的历史边界，只能称尚未用于特定拟合/选模/评分，不能声称标签从未见过或 n=2 人群泛化。

modal_proposals 同时投影所有 11 个新参数块，保留 raw 提案和 projected 返回。方向来源必须标为连续 surrogate VJP 或预注册有限方向；不自称硬 NDU 梯度。每个新 owner 必须重新生成完整实际输出表、重新硬评分、用新子值求 fresh C0，不能复用旧 M/G 或旧因子来接受生成器更新。

可接受一个有限参数更新的充分条件是：同输入/目标 law、同 ψ、全费用与预算绑定下，新的严格实数 NDU 区间下界大于原上界加固定 margin，且独立 CE 下界满足原风险基线。仅普通 F64 endpoint gate 则必须如实命名数值门，不能当作实数定理。源中 interval_endpoint_gate 实施的是给定有效区间和完整 provenance 后的标量判断，不认证调用方凭空给的区间。

若只变化生成器、而根物理状态/ψ、事件 law、policy、费用保持固定，全盒门覆盖所有旧新子值，并且实际每个硬 terminal 净值非降、至少一个正权分支严格提高，则可由 C0 与 CE 严格单调得到实数 NDU 严格提高。这个条件也不保证胜过新 owner 的 Direct；Direct 全部 16 个同时输出仍需比较。

## 8. 实施边界

本片只闭合有限离散动作算子及上述前向/局部梯度/接受接口。四个动作或其 π 不自动成为 Merton 的连续资源 α。relaxed time-sharing 与 simultaneous portfolio 的不同生成元和 KKT 由 root_portfolio_generator_models_v1 单独定义，本片不重复或扩大其结论。

正常科学执行前还必须补齐：真实完整旧 owner/cohort 的原字恢复与来源准入；新 Frame/Owner/Tape 的 bounded typed retention/close/streaming archive；独立真实目标 reader 的路径及 operator staging IO；原费用精确映射与新增操作的预先固定 normative 价格（不伪称硬件标定）；新普通进程资源/源发布/成功门。当前没有用一个 mock retainer、伪造 Tree 或任意费用字典跨过这些门。

本次交付没有新增实验、生产权限或 Git ref；没有使用旧两个高质量样本重新搜索 continuation。
