# 有限采样准入：有界精确算术 prototype

本包把已冻结的有限采样合同落实成一个纯 JS 算术函数和一次固定调用入口。它不采样、不使用随机数、不导入模块、不访问工具／文件／网络／时钟／模型，不写 ref。作者没有执行 kernel 或 fixed entry。Root 审阅并核完整源／输入身份后，可在 V8 单次调用 11 个预定边界例。

## 1. 这次接受到底表示什么

finiteSamplingAdmissionV1(raw) 只接受一个有界 JSON 字符串，返回精确字符串有理数、完成／拒绝状态、完整行记录和操作计数。accepted=true 表示**相对于输入中声明的完整目录、误差常数和资源 witness，算术门全部成立**。每个返回同时保持：

- scope="conditional_exact_arithmetic_only"；
- sampling_hypotheses_verified=false；
- protected_runtime_identity_verified=false。

它不从 counts 证明 iid，不从 alias 下界为零证明 encoder 充分，也不验证真实 operator 的全盒 Lipschitz／比较性或费用模型。实际训练必须另按冻结合同证明这些外部前件，并把目录、模型、decoder、目标、来源与操作证据绑定到同一 epoch。真实 15 维资源／paid mask／completion／clock 权威状态仍由原 session 管理；本 kernel 的 scalar cost+reserve witness 只是有限算术接口，不代替真实 session。

覆盖模式在这个最小 profile 中必须为 bidirectional。sound-only 的有效单向结论仍在正文，但本函数不输出其完整-menu regret，因此明确拒绝该模式。branch_defect 已由调用方把 E11 中非采样 branch／inline terminal 项合并，不能遗漏或与 terminal_error 重复。本 prototype 只验一列 conditional risk；实际多个逐输出／资源风险门必须各自有合法 capital／assessment 界，同一 TV 事件可复用，但不能把这一列通过当成所有门通过。candidate 的 rho+alpha 与 incumbent 的直接 selected residual 分开，避免双算 gap。

## 2. 精确计算的内容

1. 完整有限 action 表与 row 对应一一相接；所有 atom 的 id 与 count 表逐项同序，包含零 count；sum counts=n。
2. 每个 q_i=counts_i/n 以 gcd 约分为 canonical rational。输入 rational 也要求 canonical，零只能为 0/1。
3. 对 k>=2、delta_row=2^{-q}、beta=a/b∈(0,1)，核
   20*n*a*a>=7*(k+q)*b*b。k=1 只接已声明完整 singleton、beta=0、q=0 的较小 profile。
4. 所有 row 的 dyadic 置信额相加，不得超过声明的 delta_budget<1。
5. 对每个结构 atom（不看 count 是否为零），核 child_rank=rank+1 与 cost+reserve<=remaining。
6. 对给定已知 alias separation c，核 2*d_rep>=c。这是 uniform 表示上界的必要一致性门，不是仅凭该门证明真实上界。
7. risk 采用同一 q 的 child capital，算精确 mean、span、radius=min(1,beta+risk_rep_tv)、buffer=span*radius。仅当 mean+buffer<=risk_parent 才通过。
8. d_rank 为该层 max[d_rep+branch_defect+branch_span*beta]，L_rank 为该层最大非负 Lipschitz。核 Delta、candidate E、incumbent E 和严格 gain：
   Delta_t=d_t+L_t Delta_next；
   Enew_t=rho_t+alpha_t+d_t+L_t Enew_next；
   Eold_t=direct_residual_t+d_t+L_t Eold_next；
   gain=u_new-u_old-Enew_0-Eold_0>gain_margin。

n985 的拒绝只表示它未达到预先固定的保守 S7 整数充分式；不声称 986 是所有可能统计界的必要最小样本数。

没有 exp／log／sqrt 调用，没有新风险预测器、utility 更新或模型层调用。BigInt 的 q 位移仅产生精确 dyadic denominator，不是效用指数计算。

## 3. 有界实现与失败保留

kernel 限制每次输入 32768 UTF-16 code units、8 rows、每行 8 atoms、4 ranks；q<=16，整数字符串<=40字符。存储的整数结果和 rational numerator／denominator 采用最多 128 位 magnitude。一次乘法的两个合法操作数最多产生 256 位临时值；随后立即核结果位界。超界拒绝，而不是饱和或转成 F64。

计量分开记录 integer_ops、rational_ops、gcd_steps、comparisons、exports、checks，以及 rows／counts／atoms／rank_steps。每次受计量操作在执行前预约；每次 gcd 最多 256 steps，另有全局帽。Object/JSON 输入长度和数组先限长；没有把 JSON.parse 或整数位串转换伪称为零硬件工作。计数是声明的语义操作数，不是原生指令、wall time 或物理价格。

正常固定输入远小于输入／维度上限。全 shape-cap 的任意组合未被承诺必能完成；独立算术／gcd／check 总帽可先触发，原计数及 refused_reservation 保留。内层任何拒绝都返回 complete=false、accepted=false、first_error，保留完整已完成 rows 和当前行已经计算的字段。所有 exported summary 与最后严格 gain 检查成功后才设置 complete=true，避免晚期 arithmetic/cap 失败仍带 complete=true。

fixed entry 按固定顺序调用原核 11 次，逐件立即保存实际返回。期望拒绝是测试通过；任何非预期返回、语义字串差或计量差则停止，保留已返回前缀及 first_error。它既不自动重试，也不在失败后补造其余结果。最终总表序列化大小检查先于 complete/passed=true。

## 4. 全部固定输入和手列 oracle

FIXED_INPUTS.json 内保存每次调用的完整原始 input_raw、bytes/SHA256、完整预期语义对象和精确结构计量。输入表是人工指定的有理数例，**没有实际条件样本或观测 counts**。oracle 由如下已列分数手工展开后冻结，不调用被测 kernel 产生。

| Case | 固定含义 | 预期 |
|---|---|---|
| C01 | 每行 n986、beta1/16，保留两个零频率 atom | accept；Delta0=5/32，Enew0=95/512，Eold0=45/256，gain=7/512 |
| C02 | 第一行 n985，其 count 总数也为985 | ConfidenceSampleSize；19700<19712 |
| C03 | 零频率 a1 的 cost4+reserve1>remaining4 | PathBudget，仍必须查该 atom |
| C04 | 第一行经验 risk=-1/64，span1/2 | ConditionalRisk；buffer1/32，upper=1/64 |
| C05 | 第一行经验 risk=-1/32，span1/2 | accept；risk upper=0，非严格门允许边界 |
| C06 | coverage=sound_lift_only | FullCoverageRequired |
| C07 | d_rep=0，但已知 alias separation=1/16 | AliasDefect |
| C08 | 删除 count 为零的 a2 记录 | CountsAtomSet |
| C09 | 四行各1/256，但总 delta_budget=1/128 | ConfidenceAllocation；实际和1/64 |
| C10 | critic gap 恰等两误差和185/512 | GainNotStrict；下界0 |
| C11 | rank0 的 a0 直接给 child_rank2 | NonAdjacentRank |

预期 11 返回，2 accept、9 指定 reject。精确结构计量合计：
parses11、rows_entered22、rows_completed16、counts_checked63、atoms_checked57、rank_steps6。

每个 case 的全部数学字段、完整成功／失败行前缀都作精确 JSON 语义投影比较。低层 integer/gcd/rational 等实际操作计数逐值保留并核其固定帽；本包不把尚未执行的这些计数预写成实测。fixed entry 最多 11 kernel calls、48 JSON serializations、2048 checks；正常通过前要求完整 report<=262144 code units。该 report_chars 是完成准入门，不是失败时丢弃／截断前缀的动作；若最终大小拒绝，已计算的有界结构仍完整返回，本函数本身没有输出 I/O。固定正常路径预期 serialization47 次（44 次逐case语义／caps比较，2次总结构比较，1次最终report）；未实际运行，仍以原 counter 返回为准。

## 5. 相邻层修订和一般 DAG 的分开范围

### 5.1 最小原件修订

采样原稿 7e8b94b3 和原合同 1ea7cdc4 保留；r2 只补相邻 rank、早停误差归属与反例。检查 parent encoder v4 时，正文第2节写“rank严格增加”，尽管随后 E2 的域写 I_(t+1)，自然语言仍允许未说明的跳级。因此另给独立 v4→v5 精确补丁，使相邻层条件与 E4／E16 一致。原 v4 有理例本来按单位 rank 前进，原源／实际不变、不重跑。

反例 T=2：rank0 identity 直接到 terminal rank2；L0=1、d0=0；rank1 另一节点为 constant0，L1=d1=0；terminal error=1。若仍套相邻式，Delta0=0，而真实root差1。补 identity rank1 后，该层最大 L 至少1，不能保留旧零常数。

Identity padding 只用于证明：不增加 observation、physical time、paid Emit、driver flow、resource cost 或 policy freedom。展开若在不同深度复制同一原状态，必须保持原受限 policy class 的跨副本一致性。重新计算层目录、值盒和全部 L／d maxima，不把假设偷偷继承给新图。

### 5.2 可保留一般 DAG 的 nodewise 推论

本 prototype **没有实现**下一推论；它仍对跳级明确拒绝。有限 DAG 若保留一般边，可改用 nodewise 误差而不假定相邻层。对每个非终端节点 v，令 C(v) 为所有声明动作的全部结构 continuation 子节点并集；空集的 max 取0。已具备父定理的全盒 d_v、比较性、L_v>=0、共同可行菜单及合法 lift／pasting。定义

Delta_v=e_v（终端），
Delta_v=d_v+L_v max_(w in C(v))Delta_w（非终端）。

对任意固定 lifted policy，沿 DAG 逆拓扑顺序，加减真实 operator 对模型 continuation 的值；第一差<=L_v max_child Delta，第二差<=d_v。终端由 e_v，故逐节点得误差界。再在共同完整菜单取 max，得到相对该菜单的 optimum 界及2Delta regret，单向 coverage 限定仍不变。

同理设置
E*_v=rho_v+d_v+L_v max_child E*_w，
Esigma_v=rho_v+alpha_v+d_v+L_v max_child Esigma_w，
终端为真实／模型 terminal error 加 critic terminal residual。直接 selected residual 可替代 rho+alpha，不重复。相同三角不等式给 critic、policy 和 gain 下界。所有 maxima 包含结构上可能但经验频率为零的 child。

该推论不使用旧层级 product 公式 S14/S26；需在实际 DAG 上重新算 nodewise 上界。上面的 skip 反例直接得到 Delta_root=1。它也不把一个受全局非矩形约束的策略集自动变成 pasting-closed；原条件资本／policy 一致性前件仍须独立成立。

## 6. 单次 Root 调用与 HIA 边界

Root 完整核 kernel、fixed entry、FIXED_INPUTS 三件的 bytes/SHA 后，唯一调用形式是：

const admit = Function(kernelSource + "\nreturn finiteSamplingAdmissionV1;")();
const fixed = Function(caseSource + "\nreturn runFiniteSamplingAdmissionFixedV1;")();
const result = fixed(admit, fixedInputsRaw);

此处是使用说明，作者未执行。记录完整 result、源／输入身份、case顺序、实际 counter 和任何错误；不重跑旧 fixed 102、旧采样解析例或任何模型。没有 H request 或新 Owner。无硬 wall-time 声称。

HIA 后继应翻译 canonical integer／rational 运算和有限表门，单独绑定实际输入 ABI、checked 中间值和源／结果 parity。当前 JS 使用 bounded BigInt；并没有证明当前 HIA 后端已支持这套宽度、gcd、JSON 或全算子。不能把 source-only prototype 宣称为已生成 object／ELF、已执行 HIA，或条件 sampler 的正确实现。

