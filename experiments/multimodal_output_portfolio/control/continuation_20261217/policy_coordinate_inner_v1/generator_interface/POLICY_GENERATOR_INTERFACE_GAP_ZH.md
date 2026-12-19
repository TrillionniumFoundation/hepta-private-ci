# Policy 内层接回生成器：接口差额与可测接受条件

状态：静态接线报告。当前冻结包 e13a3560d94be2b1697d5d2f9e245fb07b755029、旧 V2 四臂及 B 门均不修改；不启动新扫描、不填写未来结果，也不把准备视为已完成交替训练。

## 1. 已有接口与真实缺口

固定生成器的 policy 内层可成为同一有限 NDU 目标的一个改进块，但当前代码未接成外层训练。缺少的是连续的已接受 checkpoint、显式参数块写权限、生成器变化后的全树重建，以及两个质量测度各自的提交谓词；不缺另一份一般改善证明。[J §3–6；L §2–4]
内层 I 已输出 selection.json、selected_checkpoint.f32le、selected_policy.f32le、baseline_policy.f32le、bias_update_policy.f32le、policy_word_diff.json 和选后 evaluation.json。selection 含完整训练 counts、严格区间、policy_weighted_quality 和 fixed_mu_quality，后继可消费这些实际原件，不必为接线重新搜索 920 项。[I 514–532、665–736]
旧 worker W 在 291–297 行重新初始化，340 行调用联合 propose；current/old_report/previous_checkpoint/old_content 只按旧四轮提交逻辑更新。旧 model M 693–718 行对全部 SHAPES 求梯度和更新，包括 policy_w/b，再修复文本；没有接入 I 的选中 checkpoint 的分支。[M；W]
旧 parent P 精确要求 485 子文件、四臂四轮、224 树/28 批及原 CE∧B 决策。新 inner 不能冒充旧 round 接受；必须另立后继方法版本/调度/接收合同，保留旧原件。[P 92–113、333–402]

## 2. 三个量、两个更新类型

记 φ 为 827,008 个非 policy 参数及固定 codec/实际生成过程，θ 为 policy_w/b 的 115 个 F32 词，避免与递归 driver g 混淆。共同固定 bank、八 train context、73 规范路径、η=1、H=2、count/16、评分、费用单位/计费时点及 STOP/FAIL 版本。
叶四质量为 q_im∈[0,1]、净收益为 r_i、整数概率质量为 n_i，八 context 混合 Σn_i=8192。所有零计数规范路径保留，正概率失败不删除。
J(φ,θ) 是完整混合 law 的 entropic CE，不是八个 context CE 的平均。μ_m(φ)=Σ_i q_im/584，C_m(φ,θ)=Σ_i n_i q_im/8192。固定 φ 保持条件输出/chance 核、逐叶内容和计费规则；policy 的 counts 改变整树概率 law，C 与费用可变，不能写成“整个 law 固定”。[T；I 408–425；F §1]
原严格谓词 D(new,old) 是 L_new−U_old>2^-32。端点来自同一严格 core；减去该余量才是本有限未量化收益的有效改进下界，不覆盖模型、评分或总体误差。[T 193–214；J]

| 拟议块 | 参数/状态条件 | 提交谓词 | 不能由此宣称 |
|---|---|---|---|
| policy_only | φ 原字不变，θ 实际 F32 变更；逐叶内容/费用与 μ 不变，重算 actor/counts/law | D，加明确声明的可行域条件；否则保当前状态 | 原 strict-positive B 通过；全共享策略类最优 |
| generator_only | θ 全部 460 B 固定为刚接受的 policy；φ 可变，重新产生 h/bytes/反馈/菜单/质量/law | 原 D∧B，加明确声明的可行域条件 | θ 不变就使 p/counts/收益不变 |
| 旧 joint_ungated | 保留原对照与结果 | 按历史无条件提交解释 | 新有约束交替链中的已认证改善块 |

B 仍要求全部 584 规范路径完成且四个 μ_m(new)−μ_m(old)>0。policy 块的四个 μ 增量为零，原 B 会拒绝它；必须标不同更新类型，不给 B 换名或改其正阈值。[T 332–355]
真实比较顺序应为 S0=(φ,θ)→S1=(φ,θ⁺)→S2=(φ⁺,θ⁺)。第二次相对最近接受的 S1，不能退回最后一次 outer 的旧 θ。两次严格改善下界可相加；HOLD 是完整状态不变，有限改善不证明共同全局最优。[J；L]
φ 可改变 initial/advance、实际字节反馈和 completion，因而改变 22 维 actor 输入、菜单及 counts。旧树/指数端点缓存只适用于本来固定的逐叶值和支持；φ 改变后必须重建并重核，不能将旧 critic 或旧缓存直接授予新条件核。[M 76–101；J §4–6]

## 3. 质量底线是额外明示约束

若要“提高 NDU 且满足规定的模态质量”，应在选择前声明 κ、measure、context 聚合及适用域，在两个块提交前核 C_m(new)≥κ_m，四项均用同一真实 law 的精确有理数。当前 I 只报告 C，没有 κ/floor gate，不能追溯说本次候选满足未声明的下限。[I；F §1、8–9；O §1–4]
最小后继无需新增搜索：可对本次已选候选做另行事先冻结的 floor 提交检查，失败即 HOLD。它只认证此候选可行，不声称找到 floor 约束下最佳 920 项。若扫描中就筛除不合格项，应另冻源和实际工作预算。
κ 必须区分外部绝对任务阈值、阶段开始固定的 baseline C、以及预声明的每次 C_new≥C_current 不减规则；后两者不是外部语义质量保证。初始状态若不满足绝对 κ，需要单独可行性阶段，不能把它假写为已可行改善链。
train 混合 floor、每个 context 分别 floor 与自然总体 floor 不同；八样本可直接算前两者，不能推总体承诺。eval 不能选 κ、候选或是否再扫描。φ 改变也不自动继承旧 floor/误差界。[F §1、3、8]
μ 四严格增益不替代 C≥κ，C 增长也不等于 μ 四严格增益。两者皆要保时 generator 取交集；policy 要求 μ 原字不变并单独核 C≥κ。交集可能为空；某 μ 已为 1 时原 strict B 饱和，保留 HOLD，不改旧门。
只有逐历史重规划才需增加条件质量承诺 k_h，且不能每步重置 root κ。完整有限树根 law 的验收不必先实现一般承诺 DP。O 的公开历史表/连续流是共享 NN 类的放松；history 摘要不等于完整历史，LP 可行表不能直接授予 115 词或新 φ 的质量/最优界。[F §3–4；O §2、6–7]

## 4. 最小接线差额及实际原件

| 接点 | 现成接口 | 后继最小核验 |
|---|---|---|
| accepted_state | I 的选中 checkpoint、word diff、selection、普通终态/收件 | 完整 3,308,492 B/layout/全部 F32 finite-box；绑定来源、基线/选中 SHA、最新 train law/区间、μ、C、费用和块类型；实际未到保持 null |
| 参数分区 | M.SHAPES；policy 字节 [57088,57548) | inner 核其外 3,308,032 B 全同；outer 核这 460 B 全同。联合 propose 不满足后者，须显式生成器参数列表与梯度/范数口径的新源码 |
| 模型加载 | M.checkpoint 仅序列化，W 走 initialized | 完整布局加载从刚接受的状态继续，不再重新初始化。当前无 Adam/momentum，无须虚构优化器状态迁移 |
| 固定 θ 的梯度 | soft_partition 内调用 policy | 排除 policy 参数更新，但不能 detach policy 对 h 的依赖。新增梯度块/范数口径准确记录；surrogate 不等于真实 byte 梯度 |
| 重建及基线 | build_tree→evaluate_tree→strict_batch→content_summary | φ 变后对同八 train/73路径实际重建，保原 FAIL/费用/评分/η；相对最近 accepted state，不沿旧 root/旧 Q 假定核未变 |
| 提交与失败 | W 420–422、P exact schedule | 类型化 policy_only/generator_only 决策；通过完整谓词才整体更新 checkpoint/law/质量基线；保所有失败和真实成本 |
| 选后 eval | I durable selection 后才读 eval；W 最后 eval | φ 变更后需新的同生成器 eval 原件，不能沿旧树；eval 后验报告，不反向选择 |
| 资源与产物 | I 180s/1GiB，W 600s/1GiB/旧四臂四轮 | 新串接总工作/输出需独立冻结，不能相加旧额度后称同一次旧预算；新 φ 增加的树/decoder 成本仍待算、待实际 |

上述 φ 仅是固定 4×768 bank 后的小型 adapter/flow/head；基础 encoder 未因此训练。离线搜索 CPU/wall 单独报告，原 depth-based fee 未包含新搜索成本。可串接的是这个明确有限 proxy 目标，不是已经闭合整个部署成本/大模型 BP。[M；W；I]

## 5. 十项可测验收，均未在本报告执行

1. latest accepted checkpoint/layout/law/receipt 全身份相容；准备态不得代实际，后继不可悄悄重置回旧 initial。
2. inner 的 φ 全字不变、outer 的 θ 460 B 全字不变；全部参数 finite/[-4,4]，不是仅摘要相同的声明。
3. actor 只读 h16＋remaining 两项＋mask4；target/participant/path/innovation/history ID 不增作特征。
4. 同实际输入别名的 p/counts 一致；每树1024/八树8192完整法则，失败正质量保留，零质量规范路径仍可审。
5. φ 变化重新实际生成/评分全部584路径；旧 hash-only metadata 不冒称可独立重评分的原媒体。
6. inner 的逐叶内容/费用/μ 相同且 D 通过；outer 相对最新状态按原 D∧B 通过。
7. 声明 floor 时核同 κ/scope/law 的四项 C；逐 context 与混合口径不得互换。
8. 最终用当前两状态的原 core 直接比较；相同 count law、区间重叠或预算耗尽不等于已改善或已证无改善。
9. HOLD 保完整 current；只认证实际候选，不把 oracle 放松/节点最优粘贴成共享 NN 全局最优。
10. 正常终态、完整输出与成本核齐后才进入后继；eval/自然总体/部署准入仍独立。

这是后继接口草案，不修改旧九源、B 或资源，不额外提出执行。需要实现的是上述数据/类型边界，而不是另造一次数学放行。

## 固定来源与阅读范围

J：6925356adbc596d4a3f064b65b810f79d42e5338，JOINT_MODEL_POLICY_IMPROVEMENT，190 行全文读。
L：c268834fd0ff8c61260dbb7e1b2330cbf3486b06，LOCAL_POLICY_SWITCH_GLOBAL_NDU，123 行全文读。
F：9d380d1b4cd3ccf9bf42aaef28d087e217df1b6a，质量承诺附录407 LF 行全文读；仅使用此处所列条件，不冒称本次逐式重审全部 Brownian/PDE。
O：4ef0d8b8fd43e93c0803b8e4fe1d1bb6729f2717，公开历史 occupancy/离散计数151 LF 行全文读；其历史未实现状态不代表后续 LP 实际状态。
I：1aa2b4939347819ecc38388c1aa908db726eac60，789 行 policy-only；本次复读 quantities、selection、eval、patch/output，沿既有全文实现/静审。
M：9c47234440eebd7d399b041f74fb47a5571bd6a1，741 行 V2 model；本次复读 SHAPES、整个类、propose、最终 repair，沿既有全文。
T：a7a224d1490d709f61f760cd1213bbcb05403793，359 行 tree；本次复读评分/记录/strict_batch/improvement/content，沿既有全文。
W：a7e901fa7fa4546aee798c36ef16d050a97bdc60，580 行 worker；本次复读240–455的init/train/commit/eval，沿既有全文。
P：ae470c33d31e04f5cfa6350786b864bd8752cba7，561 行 parent；本次复读 output_schedule 与完整 inspect_child，沿既有全文。
control_theory 对三条件互补核明确支持同域结论，并要求区分固定条件核与变化的整树 law、使用 φ 避免混淆 driver、共同绑定 η/费用/时点/Q32/H2/STOP-FAIL/cohort；正文已纳。
全部为纯文本/身份/数据核，无 AST、候选/模型/H 执行或 ref 修改；未来组合方法 source/实际请求和结果仍未产生。

## 本轮 ROOT 实际摘要补充（原始60件未由本报告独立接齐）

ROOT 随后报告正常 job 1a28eba4313-774e-8da4 succeeded：920/920 全在盒内，66,600 actor、6 原 reference；wall32.1166s、CPU28.1227s、峰 RSS341,381,120 B。此处仅转录 ROOT 摘要；normal status/result/完整60件的本报告原件针仍 null，不冒称独立重算或已收齐。
best-all 为索引855／coordinate106，即 policy_w[4,18] 加1；best-bias 为索引919／coordinate114，即 STOP bias 加1。106=4×22+18，而原输入18维是本固定 cohort 恒为1的 text mask；114是五个 bias 的最后一个。索引也符合原 word×step×sign 预序：106×8+7=855、114×8+7=919。
在实数加法模型中，对恒1特征的权重加1与 bias 加1都是同一 STOP 预激活常数偏移。实际 F32 的系数加法及 linear 累加路径可有差异，不能预言逐位相同，也不能未查完整原词就把差异全归于某一个舍入步骤。两者都保原非零 W，仍有原状态依赖；新编辑本身未增加 h 的依赖或新的反馈输入。
摘要报告两选择在 train 的完整 count law 相同，CE 增益约0.03113842096；eval all约0.0203871332、bias约0.0204593790，后者略高。这不能反改本轮按训练和固定预序选中的 best-all=855；bias 仍只是事前声明的对照。主要 STOP 份额由4到6，fee由0.25到0.2294921875。不能把 CE 增益全部分解为费用下降，或把模式差异当作新增反馈贡献：本来不同 h 可能在同一常数偏移后跨越不同整数边界。
ROOT 另报 all 的 eval 文字 policy 加权质量相对 baseline 约−9.398×10^-6。这具体说明有限 CE 增长不推出逐模态 weighted quality 不降；不说明当前训练 κ 违反，因为此版本没有声明 κ，也不允许据 eval 反选阈值或修改已完成扫描。
因此接线建议保持原样：这次可作为单独 fixed-generator CE 改善候选的实际来源，待完整原件核验；不能据此填原 strict-B、同生成器静态策略优势、全类最优、自然总体或新的质量底线。未来 outer 若接入，应使用选中完整 checkpoint 和其最新 law 作基线，不再用旧 θ；是否加入 floor 要在新阶段事前声明。
