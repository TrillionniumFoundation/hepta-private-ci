# 固定完整 P0 的有号 bounded-score DAG 求值器 V1

状态：SOURCE_ONLY；作者未导入、构造 fixture、运行测试、求值候选、求根、调用模型或 provider。仅文本编辑与字节身份核验。原 M9、P256、Arithmetic、Work、JointLogLeaf API 均未改。新入口 joint_bounded_dag_v1.evaluate 不接受旧 JointLogLeaf，也不把原非负梯度盒改成有号盒。

## 1. 实际接口与输入范围

evaluate(problem, expected_scope=..., work=..., progress=...) 返回 Evaluation。调用者保有同一个 Work 和全新的 Progress；本包不创建预算或时钟。依赖 Work 的 take/check/atomic/snapshot 接口及原语义，正常调用使用已钉定的 inherited_work.Work。duck typing 不是实现身份认证；运行时仍须由完整来源绑定保证依赖未变、单线程、计数器不重置。

Problem 固定完整 P0：nodes 是拓扑排序的完整有限 DAG，根为末项；ScoreLeaf.source 必须是原 leaf.Input 名义类型；Chance 存完整 child/probability 轴。K≤4、模态≤4、每模态标签≤256、每模态全图最多4个 context；1≤N≤257、总边 E≤512、每行1..256个不同旧索引。允许共享子节点和不等深叶；所有节点须从根结构可达，零质量边照样计入可达性、求值和存储。

每条 Chance 概率是非负规范 Fraction，分子和分母各≤32bit，整行精确和为1。费用同样32bit且在[0,1/32]；每叶费用必须为0。没有截断、归一化或忽略零概率分支。原概率/费用准入没有被全局放宽；未来 TV104 接入需要另一个实际连接，不在本包中。

Scope 固定 version/score_version、task/law/objective/fee/point/report_version/epoch、model/modality/label 轴以及 AMBIENT_BUNDLE_WEIGHTS 坐标。expected_scope 本身先完整验证，再与声明逐字段比较。两者都是调用方声明，不证明真实物理来源或统计覆盖。

所有叶共用准确相等的 weights/gamma/eta/paid_mask，且全部公共 Scope 字段一致。对于同一(modality,context)，完整预测表必须逐项相同；scenario_id 全图唯一。每叶 observations 是同一配对情景的完整 tuple；本包不把不同来源的边缘标签拼为已知联合标签。

叶保留原128bit Fraction和共同分母≤128bit门、gamma+sum eta≤1、完整非负归一概率、闭 simplex 权重。paid_mask 非空；未付费模型权重必须0，已付费模型允许权重0。费用为该固定实际调用集合的外部完整常数，不随权重消失而免费；真实性和支付时点仍是调用方的物理合同。

## 2. 三阶段与失败保留

A：完整全图、两个 Scope、各叶完整输入、每条 law/fee、同 context 报告一致性、可达性准入；然后将已准入的单项 law/fee 转为 P256。重用原 leaf._Run 的已钉定准入辅助函数，但不调用其 score evaluator；这些 admission-only Progress 与实际叶调用 Progress 分开保存。它们不是额外叶公共求值。

B：每个 ScoreLeaf 恰调用原 leaf.evaluate 一次，使用同一个 caller Work 和新 leaf.Progress；全部叶完成后才开始任何 NDU inverse。原叶调用确实返回即记录 leaf_calls，再进行闭域交集；交集失败也保留该已返回叶。

C：按拓扑顺序各 Chance 恰做一次 backup。子值和父值都交[-9,0]；空交直接失败。有号梯度交[-1,1]；不把负分量裁成0。零质量叶已经实际求出，不以期望权重0跳过。

Progress 保留原 Problem/expected_scope/Work 引用、phase/location、准入 Progress、实际每叶 Progress/Result、所有已完成节点、当前节点完整 coefficients/部分 gradient、最后原语参数与结果、最近 atomic 的原参数及计算完成值、原 primary 对象和 traceback。Trace 在后置时钟之前保存已算出的原语结果；atomic 包装在继承 Work 自己的后置观察/检查之前保存返回值。

最终 Evaluation 先设 provisional，再通过与同一 Work 相连的末 checkpoint，才将 returned=True。最后一次检查失败仍重抛原异常，保留 provisional，不能当成功返回。没有恢复执行、自动重试、文件输出、cleanup 或结果序列化；这些由后续明确调用方承担。

保留范围是各完整节点/叶、当前节点及最后原语，不是无限保留每条低层运算历史。继承库的观测计数只能报告库实际公开的计数器；某原子函数中途失败但尚未更新的内部工作不能据此填0。

## 3. 原 M9 参数、闭盒和有号梯度

固定 Delta=1，rho=5764607523034235/2^58，lambda=5764607523034235/2^60，beta=3602879701896397/2^55，M=9。这是原保存的 binary64 字所代表的精确有理参数，不是十进制 .02/.005/.1 的再解释。rho=4lambda，rho>lambda≥0，beta M<1，C=(1+rho-lambda)^(-1)<1。

设 v_i∈[-9,0]，mu=sum p_i v_i，V=sum p_i v_i²-mu²。Phi=mu-beta(sqrt(1+V)-1)，h(u)=(1+rho)u+lambda logcosh u。固定 p 下
dPhi/dv_i=p_i[1-beta(v_i-mu)/sqrt(1+V)] = r_i。
r_i≥0 且 sum r_i=1，所以 Phi 在共同盒上逐坐标单调、常数保持，Phi∈[-9,0]；其凹性来自负的增广欧氏范数。h'>=1+rho-lambda>0，h''≥0，故逆函数单调且凹。

每个费用 c≤1/32 < 9(rho-lambda)，所以 Phi-c∈[-9-1/32,0]，位于 h([-9,0]) 内。这里 h(-9)≤-9-9(rho-lambda)，有严格裕量；原 inverse 仍对整个实际目标区间验证合法域，未用这个纸面条件跳过其门。

原 bounded leaf 是同一点 w 上的凹二次式 a·w-w^T G w/2-t/2，t=gamma+sum eta≤1，G 为非负系数 PSD Gram 和。其值在[-1,0]、每个完整 ambient 梯度分量在[-1,1]。固定 law、固定费用和同一叶系数使完整 DAG 递推仍是固定 face 上的凹可微函数；叶多项式及全局单调 h 的隐式逆提供边界处共同 ambient 扩展。

节点梯度为
g_parent = (sum_i r_i g_i)/h'(u)。
这是概率加权子梯度除以正数，故逐分量绝对值≤C max_i |g_i|≤1。节点重用沿同一 w 递推，不能把不同策略/不同权重的值与梯度拼接。对于不等深 DAG 使用实际节点递推；没有以最大深度替代所有路径的统一衰减声明。

## 4. 有限区间递推及输出含义

所有概率和费用先经原 P256 rational 得到包含准确 Fraction 的向外区间。每节点分别在全部 child.lo 与 child.hi 上计算 Phi 包围；由共同闭盒单调性，二者给出真实 Phi 的上下界。两端使用同一准确 p 的包含区间；没有把舍入端点重新归一为另一条 law。

_moments 对 mean/second 作向外算术，再把 mean 交真实子值的 hull，把 variance 交[0,81/4]。均值 hull、Popoviciu 方差界均对原精确非负归一 p 成立。不存在方差点估计或把小负浮点方差默默视作0的步骤。

目标区间减完整 fee 后调用原 elementary.inverse，保留 ROOT_BITS=160、MAX_ROOT_STEPS=128、原收敛拒绝和完整目标域门。原 tanh/slope 包围同一个已求得的 u；每个 r_i/h'(u) 的系数向外计算，factor只交已证[0,2]。系数与有号 child gradient 相乘，不沿用旧的非负 GRADIENT_BOX。

因此输出 value/gradient 同时包围该保存输入所定义的一个完整固定 P0、同一点 w 的数学值及 ambient 梯度。P256 向外区间宽度已经反映本次计算舍入；没有承诺固定总宽度或任何 wall-clock 成功率。若任一步域门、算术或期限拒绝，则只有 Progress 中的部分结果，没有成功 Evaluation。

Evaluation.numerical_enclosure_only=True；representation_error、calibration_coverage、physical_cost、robust_lower_bound 均 None。对“这些准确有理预测/条件行”之外的理想浮点或物理过程，本包没有额外误差界。ROOT 根梯度误差 V2 可在外部确有共同误差假设时传播这些误差，不能把未知项当0或再把已包含的数值舍入重复相加。

Gap22 对接只需要同点 weights、固定 face、root.value.hi/SCALE 作为 U0、各 gradient 坐标端点/SCALE，以及真正的 L。对固定 P0 自身目标，可用 root.value.lo/SCALE；对 robust inf 目标不能如此替代，需要另有有效 L，并证明保存 P0 是共同可行完整律。端点≤260bit，现有 Gap22 512bit门足够，但本包没有调用 Gap22 或实现 robust selector。

## 5. 整行归一累加与整数边界

不能从“每个 Fraction≤32bit”推断其和仍≤32bit。对一行第 j 项以前，设各分母 d_i<2^32；准确部分和的约分分母整除 product d_i，因此分母≤32j bit。因每项≤1，部分和≤j≤256，分子≤32j+8 bit。实现中的 _sum32 在相乘前验证标准交叉和的保守位宽：
max(bits(n_old)+bits(d_new),bits(n_new)+bits(d_old))+1 ≤8201，
bits(d_old)+bits(d_new)≤8192。
这里用 j≤256；即使最后整行和恰为1，中间量仍按上述大界处理，不能提前假定已经归一。

这个8201bit界只用于 Python exact Fraction 的有限 admission 累加；不传给 P256.integer，也不把其4096bit门改成8201。只有各已准入的32bit单项进入 rational；其乘 SCALE 的临时整数≤288bit。即使所有概率为0，仍完整验证后因 LAW_SUM 拒绝，不进入叶求值。

原叶每份输入的 LCM D<2^128、Fraction和/乘未约分临时≤2834bit、输出 P256 转换临时≤1665bit 的证明逐字继承原 METHOD。全图不把不同叶的共同分母相乘：每份 admission-only/实际 leaf.Progress 分别维护原128bit门，全部实际 work 却累计到同一个 Work。

所有新节点持久值端点绝对值≤9*SCALE（260bit），有号梯度端点≤SCALE（257bit）；概率单项端点0..SCALE。mean/second 在交域前也只有有限256项：可用[-10,1]和[-1,82]的保守界；交域后 mean∈[-9,0]、variance∈[0,81/4]。factor交[0,2]，slope下界>1；每个系数绝对值不超过2加定向舍入的一格；不利用概率和优化时，未交域 gradient 累加也可保守界于绝对值513以内。

故这些新固定网格原语的乘法/除法中间整数保守≤544bit，远小于原4096bit门。cosh/log/h/inverse 内部仍是原 M9 界与原代码，未更改项数、根宽或停止规则；tanh使用同一已接受 Arithmetic 的 cosh、平方根和正除法。发生旧核拒绝时原异常原样保留，本包没有兜底浮点或放宽 bit cap。

## 6. 真实图组合约束下的累计工作界

令 L 为 ScoreLeaf 数，J 为 Chance 数，N=L+J≤257，E≤512。child<当前索引且每 Chance 非空，故 L≥1；不能同时取 L=257、J=256 再称为某张合法图。成功调用的计划：
leaf公共求值 L 次；数学 backup J 次；端点 Phi 2J 次；moments 3J 次；inverse J 次；slope 的 cosh 至多2J次。零端点可能省去原 tanh 的 cosh，必须按 observed 记录实际次数。

原单叶 bound 为43714 reservation units、43489 steps；新 admission-only 每叶≤13515 units，连同公共元数据、上下文一致性和末节点处理，使用更宽的 20000L+64E+64N+20000 准入上界。公共 Scope 两次只在常数项计入；同context比较按1+K*labels收费，未把全行比较当免费。

在新 backup 内，3次 moments 的每个子项是5个区间运算和2个 hull-scan units；每个 Phi 还各有 point 转换和6个常数运算。加一次 child-box交集、完整有号梯度组合，逐边≤39 units（K≤4）。每节点 inverse 保留200000预留，两个 cosh各512，加其他常数操作后≤201080 units；采用201128J+64E为宽上界。

合并两阶段、每叶末交域、法律单项转换和最终 snapshot/return，代码给：
U = 63720L + 201128J + 128E + 64N + 20000。
利用 L≥1、N≤257、E≤512 及201128>63720，U≤51,654,472<100,000,000。此为源码定义的保守 reservation 上界，不是实际CPU指令数、墙钟费或所有大输入能在300秒完成的保证。预算不足可合法提前失败，不要求调用方预留最大U。

planned 保存上述数学调用计划与上界。completed 的 leaf_attempts/leaf_calls、backups_started/backups、phi_started/phi_calls、moments_started/moments、inverse_attempts/inverse_calls 分开；backups 表示完整数值已形成，末 checkpoint 仍可能使公共函数失败。Evaluation.work_before 与 work_snapshot 保存同一 caller Work 的进入/最终读数，二者之差才是本次增量；原先支出仍在总数。Work.snapshot 同时给 reserved_units、attempted_units、metered_entries、by_kind 及原 fixed/elementary 真实公开计数增量。不能把两种计数相等当成功条件，也不把单库 observed 计数称为全部工作。

整个调用沿用 caller 的 limit、started_ns、deadline_ns、persistent expired；旧支出不会重置。atomic 的200000/512是原固定预留，sqrt reservation1也不等于库实际两次 integer-isqrt；继承 Work 的 library_observed 分别记录这些计数。每个调用点前后都有原检查；单个 Python/GCD/原 inverse 调用内部不被抢占，故这是合作期限，不是硬实时上界。

## 7. 普通测试和交付范围

新 tests/test_bounded_dag.py 有8个普通 unittest 方法、10次预声明公共 evaluate 调用，计划4成功+6拒绝/注入失败；目前均未运行。没有第二资格 runner、参考求根器、数据采集或模型输入。叶真值手算锚是两 one-hot 报告、w=(1/4,3/4)、结果0，得到 value=-9/16、ambient gradient=(3/4,-3/4)。

其它成功情形覆盖共享子节点、零质量完整分支、不等深路径、gamma=eta=0、已付费零权重以及真实声明费用使常数叶根值为负。拒绝覆盖整行不归一、同 context 不同报告、费用超门、bool child、已有共享预算已用尽、最终 checkpoint 注入异常仍保 provisional 和原 primary/traceback。

零效用测试含两个有区别的已固定调用（费用0和1/64），不是依据结果补测。测试的最终异常是预声明合成 checkpoint 异常，不能写成观测到真实墙钟超时。测试不调用方向矩、TV104适配器、MP1转换或 robust 优化器。

本包只新增新 namespace；原 leaf、P256、elementary、Work 和 Arithmetic 副本逐字保留来源。旧 consumer_contract/consumer_evaluation 仅供来源比对，不作为新叶的名义准入。source 不调用 provider/native、没有网络和文件写入。实际 identity/ordinary tests/资源接线由 ROOT 独审后 Runtime 单独执行；本次没有科学结果。

## 8. 已知开放接口

本对象只是保存的有限完整 fixed-P0 DAG 求值器。物理 controlled-HCSN 状态充分性、latent到可见输出的 conditional law、自然数据校准、同一场景的真实配对、模型执行成本、更新后的 producer 表示误差均未由它建立。

稳健 P0 选择、TV104 大共同分母、MP1/Q32、全face搜索、Gap22和外层训练均未接入。接入它们需保留整个共同图、同点 weights、同一 objective/fee epoch 与准确 scope，不能仅把一个梯度数组或一个版本字符串视为证明。未知保持 None；实际 fee 从调用方声明进入数学目标，不因此被验证为物理完整收费。

依据：原 joint bounded score 数学/叶源包、原 M9 consumer Arithmetic/contract/evaluation，以及 ROOT root-gradient-error V2 和独立 delta review。SOURCE_FREEZE_V1/BASIS_IDENTITIES_V1 给出本包全部实际引用原字节，不用未读完整仓库或未知执行来填补覆盖。
