# FIT64 冻结 law 的全图 Bellman 上界与实际 actor 最优性独立审计

## 结论与适用范围

本次独立核验覆盖原 3,368 个图节点、11 个预先承诺程序的两层公共 prefix、以及原实际 actor/owner 的 400 个可达节点。所有重新计算的有理区间与保存原件完全相同。没有运行新的 H、encoder、Reader、参数构造、训练或原科学入口。执行的是缓存内 BigInt 验证算术。

实际 baseline 的两个全局错误概率均为 0。其 NDU 区间与 queried scalar oracle 区间同字：

\[
L=-\frac{26542718995022976219458904749}{158456325028528675187087900672},\qquad
U=-\frac{53085437990045952438917809455}{316912650057057350374175801344}.
\]

近似值为 \(-0.16750810666752616\)。单由可行 incumbent 和有效上界可得
\[
0\le V^\star-V^{\pi_{\rm base}}\le U-L
=\frac{43}{316912650057057350374175801344}
=\frac{43}{2^{98}}
\approx1.3568407569801403\times10^{-28}.
\]

还发现了比上述区间夹逼更强的证据：全 240 个 choice 的所选动作 lower 均严格超过所有其他合法动作的 upper；baseline 实际可达的 72 个 choice 全部包含在其中。由第 5 节的倒向归纳，此冻结图内 baseline 的真实值已经等于 nodewise Bellman 最优值。其真实策略 regret 为 0；上述正的 \(43/2^{98}\) 是真实值的数值包围宽度，不是已观测的正 regret。两条结论分别依赖“有效上下界”和“严格动作支配”，不能互相偷换。

这一结论仅涉及已经接纳的 FIT64 均匀有限 law、固定 task heads/encoder 返回/P 表、原观察协议、合法菜单、费用、原公共时间轴和 nominal 成功服务 law。它不是完整多模态生成任务、未知数据分布、任意新模型或任意新程序类的全局最优性结论。

## 1. 原件身份与本次读取

完整 joint 原件来自 envelope blob eb48d890fcb1ed80693181ddb4672977cfb6b835。其 original_utf8 为 4,795,858 B / SHA256 a97cce7f51fc7b4e306f5e5bf6fcaba307d79c02231749a7d0ba39d366e0d82a。其中物理 science.frames 为 2,689,489 B / 90e51b3a5d82547f299758e00c7bcd406db52069b9540002bd5a9eb476d58e5a。

完整 frame decoder 原文为 6,153 B / 24266110da3f11ecc6793c5886163993e2f1e9bfad08a4f36c105454fae083c3。本次实际解出 25 个成员、19,373,985 B；逐件检查压缩 SHA、解压 SHA、Adler32、长度、规范帧头、完整成员集合与尾界。每成员上限 16 MiB、逻辑总量上限 64 MiB，物理容器保持原 4 MiB 上限。没有把这些逻辑成员当成新科学输入或重新生成的数据。大型 ADAPTER_RESULT 在全字节核验后不作为本次数值输入保留。

关键逻辑原件如下，完整 pin 见 INPUTS_AND_READBACK.json：

| 原件 | 字节 | SHA256 |
|---|---:|---|
| COMMON_CLOCK_GRAPH.json | 6,376,475 | 72ac930cb95684b97b782b80093c4a7b2b4072950cd2797a42981e2dceacb859 |
| COMMON_CLOCK_TEACHER.json | 1,063,257 | 8d32f661ac593197583f76a5c0a4b579b3ebdde813820dc924347eb19aa6c135 |
| SHARED_PUBLIC_POLICY.json | 1,465,478 | 8dff4c2527de9d82645137bffd3b3c7975ce97a087e0524787f0df71a07b9756 |
| COMMON_CLOCK_SELECTED_POLICY.json | 118,693 | 0ffd827ac71769fe29fc93ae6349a10b3a838a8f8137a9aa63e6889a88ae3b2c |
| ZERO_RISK_CONTINUATIONS.json | 53,913 | b945a81e9b201599315a3bb997c700f2e730b8b612f1a5874b39e525179f73c7 |

实际 owner 八输出原包为 blob 79803d36c814c38a4443c267cbdc9a198817a197，1,506,244 B / 14389ec6575117a63bd0f0b9ecd853743f335764e2e73ddb39a12519c4370f95。八件原文全部核 pin，manifest 的另外七件也逐项相符。其输入观察表确认实际 owner 使用的正是上列同一 science.frames、graph、shared policy、selected policy 和两 task heads。

joint 原 H 为 rog / 1a2b923fa4f-49c7-1029，digest aac30907aac88b77191f5a6dcc514f5266f516f10a04c0cec1bbe33c44011493。baseline 原 H 为 rog / 1a2b99487ac-49c7-1727，digest 8caf7393132a8ea5c6fe7c7518e1a889e9093de8e81ca5aab7a1d4f303eb574f。均从原包检查 exit0、完整持久终态、双 EOF、stdout 完整和 stderr0。这里没有重发原 H，也没有改原包中当时的 pending Root acceptance 措辞。

## 2. 有限图、公开信息与 terminal law

全图为 352 个根的有限森林，有 3,016 条边，2,144 个 service、240 个 choice、984 个 terminal。11 个程序各有 32 个 mass2 的 I0 根；每个程序的支持恰好互斥覆盖同一批 64 个 world 一次。图内每个 phase cell 的质量为 1 或 2。全局混合起点的质量为 64，不能把“support≤2”套在这个起点上。

每个 service 的 children 是父 support 的完整互斥分割，边 count 等于子 support 长度；每个 choice 的所有 action child 保留完全相同的 support。所有边延续原 program，并只扩展原有可见事件前缀。全部非根恰有一个父节点，递归还保留深度界和环检测。

I0 事件确实保留两段 raw prefix 文本及 side 0/1。原左右 prefix encoder_return 的文本逐字接合 I0，level 为 0，输出为 384 个词。没有用确定性 encoder 凭空增加统计信息。事件 payload 的规范表示也无重复 ID 分裂。

240 个公开动作键按原 \([x_{800},legal_4]\) 逐字重建，全部互异。ID、support、标签均不进入这个键。全表每个 choice 恰有一行合法 binding，Root 已接纳的 baseline native actor 在实际访问时与这些绑定一致。最大化上界即使被解释为比原神经表示更宽的 nodewise 控制类也仍然有效；下界的可执行性来自已实际执行的原 actor/owner，不是给每个隐藏 world 独立选动作。

所有 terminal 使用原保存的条件风险与 payoff。缺失输出风险必须为 1，已完成输出风险在 [0,1]，乘 support 后为整数错误质量。费用独立从原 counters 重算：
\[
c=\frac{N_{\rm encoder}}{32}+\frac{N_{\rm head}}{1024}
+\frac{N_{\rm router}+N_{\rm critic}+N_{\rm preference}}{4096}.
\]
逐 terminal 检查 \(G=-r_L-r_R-c\)，且保存 value 为精确点区间 \([G,G]\)。本次没有另读标签、重新调用 task head 或改变 assessment。

## 3. 原 flow 的独立有理包围

原数学源 common_clock_reference.py 为 18,142 B / 7d846af8c44807b65ebc9185abc0c7034b2476107347d1daf61f13d9ceafeeed，与实际 owner SOURCE_OBSERVATIONS 完全接合。原源全文附入本包，仅作引用，未执行 Python 原核。

对 held P 和服务时长 \(d\)：
\[
a=\frac{4Q_{32}-P_L-P_R}{256Q_{32}}\in[1/128,3/128],\quad
E=e^{4ad},\quad
F_E(y)=\frac{4Ey}{4+(1-E)y}.
\]
在 \(y\in[-4,0]\) 上分母严格正，
\[
\partial_yF_E(y)=\frac{16E}{[4+(1-E)y]^2}>0,\qquad
\partial_EF_E(y)=\frac{4y(4+y)}{[4+(1-E)y]^2}\le0.
\]

独立 JavaScript 用 BigInt 分数重建 48 项正 Taylor 和，其余项以
\[
t_{49}/(1-u/50),\quad u=4ad
\]
包围。逐实际不同参数检查 \(0\le u\le27/32\)、\(1\le E_{\rm lo}\le E_{\rm hi}<3\) 及余项小于 \(2^{-192}\)。由上述单调性得到
\[
F_{E_{\rm hi}}(y_{\rm lo})\le F_E(y)\le F_{E_{\rm lo}}(y_{\rm hi}),
\]
再用真正的有符号 floor/ceil 向外舍入到 Q96。没有使用浮点 exp、中点或浮点 argmax。

本次有限图实际只需 5 种指数参数。完整 \((P,d,y_{\rm lo},y_{\rm hi})\) 相同的 flow 可复用同一次精确计算；logical flow 仍每次计数，命中次数另列。缓存不跨本次验证入口，不含训练候选或新的观测。

## 4. 全图 Bellman 与两层 prefix

terminal 为第 2 节的精确 payoff。service 使用
\[
V_n=F_{E_n}\!\left(\sum_c\frac{m_c}{m_n}V_c\right),
\]
即先以同一物理 law 求条件均值，再作非线性 flow。没有把它换成 \(\sum_c p_cF(V_c)\)。choice 使用所有原合法 action 区间端点各自取 max；非法槽必须为 null。原 root action0 仍是已收费的 charged_compiled_LR，后续 action0 才是 EmitPair。

由 terminal 和 flow 的保序性倒向归纳，computed lower/upper 包围 nodewise 最优真实值。所有 3,368 个节点及 240 套 action Q 区间与 scalar teacher 原件完全一致。teacher 的 constrained_risk_optimum=false 原语义保留；没有先把 scalar teacher 冒称成风险约束最优。

graph.roots 是 T2 的 postprefix 根。对每个 program，先按完整 I0+L-return 组作 prefix_R 的条件均值与 duration1/P0 flow，再按完整 I0 组作 prefix_L 的同一运算，最后按各组原质量除 64 混合。两层累计 duration2，postprefix 上限9，episode 上限11。prefix 的 reserve/settle 三态 ledger 全部核对；原费用已在 terminal counters 内，不重复收费。

11 套程序全部核出原 postprefix、prefix_L、prefix_R 和 episode。不是把两个 prefix 省成普通均值，也不是在一个尚未准入的 duration11 调用上近似。

## 5. 严格动作支配给出的更强最优性证明

令 \(Q^\star(n,a)\) 是同图最优 continuation 的真实值，已证明
\[
Q^\star(n,a)\in[L_{n,a},U_{n,a}].
\]
实际表选 \(a_n\)。本次逐个检查了严格不等式
\[
L_{n,a_n}>\max_{b\ne a_n}U_{n,b}
\tag{1}
\]
且 240 个 choice 无例外；不存在 action 区间重叠而无法判断的 choice。最小 margin 位于 gid140、slot2：
\[
\frac{826340174603834822619533}{19807040628566084398385987584}
\approx4.1719517322142086\times10^{-5}>0.
\]

(1) 保证 \(a_n\) 是 nodewise 真实 Bellman 值的唯一最优动作。进一步，从 baseline 的真实 terminal 向前归纳：terminal 相同；service 的每个正质量 child 都在实际 closure 中，因而若 child 已达最优，原同一 flow 后仍达最优；在 choice，实际 owner 选择的正是 (1) 的最优动作，且其 continuation 已按归纳达最优。故 baseline 的全部 400 个可达节点及两个 prefix 和根均等于 nodewise 最优真实值。

这个证明不靠“两份数值区间相等⇒真实值相等”。相等区间单独只够给 \(43/2^{98}\) 的 regret 上界；真正将 regret 收紧为 0 的额外前件是严格动作支配和实际 closure 接合。

实际可达 72 个 choice 的选择为 slot0=48、slot1=8、slot2=16。全 240 行为 slot0=184、slot1=24、slot2=32。不可达 counterfactual 行不必由 baseline 访问；“唯一最优动作”不意味着任意改动不可达行都会改变根值。保留 baseline 实际可达动作已足以继承根值；保持全 240 行是更强的充分条件。

对于原注册、同图合法动作类 \(\Pi\)，原 native baseline 属于 \(\Pi\)，而 scalar Bellman 是 \(\Pi\) 的有效上界。所以在该类中也有
\[
V^{\pi_{\rm base}}=\sup_{\pi\in\Pi}V^\pi.
\]
只有当 encoder/task/P/law/menu/clock/cost 的不变前件满足时，才能作这个归类。更宽或改变 law 的模型训练不受本结论约束。

## 6. 两个风险约束与预承诺 program 比较

baseline 的原 64 world 轨迹、56 个 terminal cell、每 world 唯一 terminal 和逐 world 二元错误都重新接合；两侧总错误质量均为 0。风险只沿原 count 概率求均值，未乘 utility 的 Riccati/secant 权重。

因此，对任意非负风险预算 \(b_L,b_R\)，baseline 都是风险约束可行点。约束类是无约束类的子集；结合第 5 节，可得其值也达到这一注册有限类内的风险约束最优值。这里没有再执行 risk oracle、资本 DP 或新增随机化选择器。

另十个固定程序的 upper 都严格小于 baseline lower，完整精确差见结果。最接近者是 fixed_RL_emit，其差仍为
\[
\frac{2678189846364857465194971859}{158456325028528675187087900672}>0.
\]
所以允许在采样前预先选择这 11 个完整程序的确定性并集，也不能改善当前 baseline。没有把依 I0 免费切换 fixed program 的新 hybrid、随机完整程序 lottery 或未收费 selector 偷渡进这个并集。

## 7. 原 zero-risk continuation 的辅助核验

对所有 240 个 choice，按公开 history 逐支核原合法零风险 continuation：初始 n=0 选已收费 compiled_LR，剩四个服务；单侧已 refine 时先补另一侧及原 preference/critic 再 Emit；两侧已 refine 后直接两 head。共检查 1,592 次辅助节点访问和 168 个 terminal cell；逐条 suffix 的末 clock≤9、原 total terminal cost≤525/4096、两风险为 0。没有为此求新的 flow。

公共 prefix 的指数总量为 \(2/16\)，postprefix 最多 \(9\cdot3/32\)，总和≤31/32。对 n≥2，n!≥2^{n−1} 且 n=3 时严格，故 e=1+1+Σ_{n≥2}1/n!<3。由这个 \(e<3\) 界及\(F_E(y)\ge Ey\) 对非正 y 的原界，零风险 tail 的 value 严格大于 \(-3\cdot525/4096=-1575/4096\)。图内 support≤2，任何有错误质量的 Emit 条件均值至多 \(-1/2\)，之后原负 flow 不会增加它；故有 \(473/4096\) 的严格间隔。辅助源逐项保留此原命题的前件，没有把全局 64-world root 也视为 support≤2。

保存命题中的端点误差写作 \(66/2^{96}\)，它是正确但未约分的说明性分数。本包保留原字，内部比较时显式规范化；没有放松实际 value 输入的规范分数检查。

## 8. 实际 baseline 接合与工作量

baseline 实际闭包为 272 service、72 choice、56 terminal，共 400 节点。每节点原 operational state、started reservation、P、service、duration、可见事件、support、正质量 transitions 都与原图一致。每个实际 query 输入 hash 从该 child 的真实800词+legal mask 重建，原 scores 正确传给 owner selector；按原唯一最大、否则 slot3 的规则复核 selected。没有重新求八 HEAD 或修改原 Reader。

这 400 个节点的 value/risk/mean-terminal-utility、实际两层 prefix 和 episode 都被独立重算；与 selected_policy 和实际 NDU_EVALUATION 同字。baseline 的整个可达节点集也与保存 selected closure 一致。原 H 的 112 次 query、128 次 task heads 是既有执行数据；本次验证的 service 节点数按条件 cell 计，不冒充新的 112/128 次物理调用。

完成版 verifier v4 的实际计数为：

| 项目 | 实际值 |
|---|---:|
| checked assertions | 1,706,187 |
| rational constructions/results | 152,596 |
| GCD steps | 3,450,710 |
| max reduced / intermediate bits | 2,175 / 4,345 |
| logical flow attempts/returns | 3,184 / 3,184 |
| full flow cache entries/hits | 116 / 3,068 |
| exact exp parameters / Taylor terms | 5 / 240 |
| conditional atoms | 4,208 |

其中 2,848 次 logical flow 为全图加 11 程序 prefix，336 次为 baseline 闭包加公共 prefix。另一个已冻结的 dominance 摘要核使用 6,868 个 checks、554 个 rational results、28,622 个 GCD 步，0 flow；原件身份补核为 54 个 checks。数字是验证算术计量，不是训练或推理性能。宿主毫秒记录仅作执行记录。

## 9. 未完成尝试与明确继任

前三次缓存 verifier 尝试没有被抹去，源码、固定 request、完整结果与计数均在 history 目录：

1. v1 在新 verifier 自设 1,000,000 checks 帽处停止；已尝试 1,031 次 logical flow，未完成全图，没有发布最优结论。
2. v2 只加入完整 \((P,d,lo,hi)\) 精确 flow memo，所有 logical 调用仍计数；同一 checks 帽在 1,630 次 flow 后停止。这个变更显著减少 GCD，但没有假记 full success。
3. v3 将**独立 verifier** checks 帽明确改为原 reference 已有的 4,000,000 guards 数值；原科学预算、flow4096、bit8192、Taylor196608等均未改。已完成 2,848 个 scalar backups，随后在把原命题说明性 66/2^96 交给规范分数 parser 时停止。
4. v4 只把上述已逐字核等的固定说明性常量在内部显式约分，其余源与 v3 caps 同字；完整通过。

这是独立审计实现及其计数接口的修正，不是重新采样、改变目标、重跑 actor 或提高原科学工作帽。所有失败和实际工作总数可由 HISTORY.json 汇总；不能把四次 verifier 尝试说成一次计算。

## 10. 对后续训练的含义

同一 frozen law、同费用和同合法菜单下，已达唯一最优的可达动作没有严格 NDU 改进余地。原 surrogate 下降但改变这些动作的候选，不能继承最优值；若在某个正质量、首次分歧的可达 choice 改选其他合法 action，(1) 及保序运输给出严格 value 损失。它是否破坏风险还须沿原物理 law 单独核验，不能只由 utility 推断。

因此，新 guarded surrogate 步可以在同 policy 下改善 surrogate、参数尺度或数值 margin；在本固定 law 中其 NDU 应保持，而不能称为严格 NDU 提升。要研究真正可能改善总体能力的训练，必须明确哪些被允许改变的模型/law/数据/预算/表示因素打开了新问题，并重新准入相应观察、费用、风险和评估。本文不预先断言那些新问题可行或最优。
