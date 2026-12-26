# Joint trajectory：独立数学与接口审阅

## 结论

原始包 b7ae774c5959d57d3f0c71e403688e795716f17f 的数学主体，在其明确列出的有限历史、共同条件核、共同不变盒、精确保护状态和可执行目录前提下，未发现新的确定反例。四个有限反例的概率表、条件选择和数值均复算一致。

发现一项确定接口差异F1：理论把终端次序写成“两次原Emit完成后再做新head”，真实冻结native却按side依次Emit→该side新head→观察。这个差异影响失败law、paid_mask和费用，不能据成功输出相同将二者视为一个递归核。另有一项消费记号歧义F2：J20的negative(g)必须是min(g,0)，否则常见的非负negative-part解释会使下界符号错误。

Root明确授权本独立审阅者直接提供这两项最小文档/接口修订，避免占用原作者的运行材料化主线。本交付包含修订后完整正文/合同、精确patch及正反复核，不修改任何冻结Rust、Python科学核、模型、训练配置、标签角色、阈值或四反例。原包原字节保留。修订仍须Root最终审阅，不能记为新增实际资格。

## 审阅对象与证据范围

全文读取并复核原五payload共67,524字节、其MF及7,981字节INDEX。正文3b4f656cf1e77756c0e83e67b0c29cd5ff4a600b为25,007字节；合同e76bc6725fea1af6f123202413a23dee270557d6为17,921字节。另绑定12个原来源和两个冻结native来源，21个唯一输入共280,962字节首末全文相等。READS.json逐件列完整blob/bytes/SHA及实际语义审阅范围，不把“全文取回”混写成“所有祖先代码本轮全文重新审计”。

原正文、合同、四反例、来源和scope均完整语义审阅。S1动态训练核心本轮全文核；S2/S6a的fresh teacher/同源索引/切片及S3接口直接核读；原Portfolio/point结合已完成的独审和本轮对应段落核真实生命周期、费用和顺序。父encoder理论仅复核当前用到的有限算子、误差、支持/状态前提，不重新声称全论文或全连续理论审查。

独立BigInt有理复算完成68项等式/不等式检查，另核对COUNTEREXAMPLES的15个结果字段。它没有执行候选代码或fixture，没有exp/log/model调用。辅助函数第一次因Array.map传入index作分母而零分母停止，修正显式一参callback后通过；这个审阅辅助错误及修法保留于记录，未发生科学重试。

## F1：实际逐side终端顺序与原理论不同

### 精确来源

原正文第24、288行及合同frozen_graph.terminal_program要求Emit0、Emit1，然后新head。

冻结native dynamic_pair.rs：
- blob506f85469dd160bd9886aa96598d0aaf8106aec3；
- 20,359字节，SHA256 021b87829de6a5a17f7cec1e85c78de2942b4ffaa130408a7f330362178ca96f；
- 346–350行逐side调用step(Emit(side))、paid(side)、observe(Paid(side))；
- paid的260–282行先核该side的已支付原头，再在stop4/6立即调用head_from_blocks；stop8直接用原paid F32结果。
- 原LIVE_CONTRACT.json c78334431e128a64222ae9df06ad0cc926f15421的heads.when也写明“only after that side's successful original paid Emit”。

所以真实成功顺序是Emit0→若需head0→Emit1→若需head1，各步与观察的失败都会停止后续模型工作。不是修改原生产行为的建议。

### 可证实的差别

在48或66路线，left新head0已开始而失败时，原side0 Emit已完整支付，但Emit1尚未运行。原paid_mask=1、原readout_fma=480、feature_divisions=24。若改成两次原Emit后才head0，则同一head0失败前可能已paid_mask=3、原费用960/48，且两个原输出均已产生。

原额外head有自己的spent/reserved前缀；它不能与原15维账户抵消或退款。这个差异不只是文本顺序：对一般递归B，它改变可见paid/output、故障分支、持续时间及费用的联合核。即使两程序所有成功输出逐word相同，也不能推出失败law相同。

### 最小修复

只改正文/合同为上述逐side次序，明确head0失败不能补Emit1；附原native完整pin并明确durable delivery另有门。没有变更或重编Rust，没有调整qualification期望。

## F2：J20负部分的消费歧义

原J20写m_i(g_i)_+ + M_i(g_i)_-，JSON写positive(g)/negative(g)，但没有定义negative是否有符号。正文证明“正差用m、负差用M”的意图正确。标准记号中negative-part也经常定义为非负max(−g,0)，按那一读法原加号不能成立。

最小反例：B(y)=y、m=M=1、ell=0、子差g=−1。正确下界为−1，错误的+M max(−g,0)会给+1。修订直接写：
m_i max(g_i,0)+M_i min(g_i,0)。
这是限定意图的记号/接口修复，不将原作者的证明意图说成新的数学错误。

## 四个反例的独立复算

| 例 | 核对结果 | 确切反驳范围 |
|---|---|---|
| J1 | MC=5/8，MA=1/2，差1/8（a=1/2） | 单输出边际不能确定联合终端moment |
| J2 | 同一反馈在P中M=1/4、Q中M=1，固定动作终端表仍相同 | 固定动作的终端joint表与观察边际不能确定条件Q |
| J3 | Eφ(X)=1/2，φ(EX)=3/8，差1/8 | endpoint/duration/总费用不决定非线性filtered段算子 |
| J4 | 原513/1024，pasted515/1026，差511/525312 | 原根共同μ族不闭于独立条件worst-law拼接 |

J4另核拼接坐标(515,511,515,511)/2052，小坐标低于原族下界511/2048。J1核边际相等、一般p11重构；J2核四个固定动作完整联合表及两个观察上的反馈选择；J3核端点、导数区间和盒不变性。完整推导在INDEPENDENT_FORMULAS.md，原子和分数在RATIONAL_AUDIT.json。没有将有理a=1/2冒充实际η=5指数。

## 数学与接口逐项判断

### 共同μ、风险与过滤

J8–J10固定参考ρ和同一条件环境机制，以μν/ρ加权同一策略的终端风险差。条件capital按可见child分配并受同一个pρ约束，tower归纳成立。根C0可依公开输入，要求根期望非正；正文没有误改成每输入都非正。risk对固定根权重线性，因此其凸族顶点论证成立。一般recursive value未获这种顶点简化。

TV资本界的span系数无额外2；独立有理紧例也相符。结构可能但模型q=0的分支仍保留资源/资本，不以小概率删去。

完整K必须保留同atom的输出、观察、失败、时长及费用；不可按边际乘积补造。隐藏标签不同但观察相同的atoms共享continuation与capital，这一约束在正文103行及机器合同record_schema.information明确。随机策略若存在，也须使用同一合法条件行动核及其可见/私有随机化状态，不从不同μ得到不同策略。

### 66 LR/RL与初始已知输入

原完整历史、时钟、paid/output、资源和私有数值状态不能只凭point数相同合并。正文对66_LR/RL明确保留；current raw32加state192是策略输入，不是已证充分统计量。确定性完整输入已知时，计算Hk不增加σ-field中的标签信息，但会改变可用的已付费程序状态和成本。这一区分正确，亦没有授权在线标签或row-ID查表。

对teacher的offline projection，原point Emit确不推进神经point，却改变mode、paid和费用；不能从post-Emit view恢复Ready。B局部0到global512/513的索引在真实源切片中成立。

### 有限菜单、Bellman与非矩形稳健值

J11的最优性需要有限可执行action/资本目录、共同盒、B比较性，以及按实际可观察历史拼接后的合法性。正文写明这些条件，并明确ridge类不自动pasting闭，也不声称三次ridge全局最优。空菜单不可行，不填0成功值。

J12只有在同一组合对全部μ使用同一动作与同一可见child策略时才是正确的可达值函数递推；正文180行和record信息门给出了这一条件。这里不能按隐藏atom或μ分别选不同child策略。无限μ域的inf仍需全域计算或包络。未发现正文偷换成逐节点worst μ。

### 误差与改善

J7的保序CFL、LJ(1+τmaxLf)以及单独盒不变条件正确。J16与已修父E11一致，保留inline failure/deadline εterm；若外置为terminal child则不双计。任意内部信息/时长/权限变化没有被这个简式自动覆盖。

J17直接policy residual三角分解成立，可能分支的误差不可略去。J18要求incumbent tail在新child资本下仍可执行，误差定义必须覆盖这些实际比较状态；正文238行已写，报告再次限定。J19的逐坐标min证明在共同盒内成立。J20作上述符号消歧后成立。J21独立评价两policy不依赖局部strict传播；一般根非线性评价不能平均conditional CE。J22在R∈[0,1]、η=5、正moments及完整同μ ΔM上界前提下成立；不新增exp/log，也不扩展到一般递归算子。

### 费用、时间与失败

原15维上界逐项等于2BEGIN+12POINT+2EMIT：
(24,2,288,576,576,288,288,288,288,960,48,288,288,12,1152)。
conditional hit三槽是上界，不是所有输入相同的精确费用。224特征转换和两次6×224顺序F64预测、新head/加载/控制/IO另计，原paid Emit仍完整存在。ModeB的绝对预算不等同ModeA完整成本支配。

原Portfolio在delta验证前出错保留held；完整验证后settle，再发现mode/output问题时保留已结算used/remaining前缀，不能统一退款。数学success/failure/deadline须互斥完备；当前资格“未完成即不接受”不自动给未来随机失败的utility。根的时间/时延保证、完整物理价格与全域误差仍未知。

## 修订和静态验证

两完整目标共8hunks、+26/−13，正向从原字节得到修订，反向回到原字节。JSON仅改变theorem三pin字段、terminal_program、两项顺序来源/失败说明及optional_derivative_lower。四反例、原训练family和原Rust完全未改。

修订正文25,796字节，SHA256 0a23c615e1327fe820454141d197d279d021ed28da4176e1e4ff0bafc2169dfc；修订合同19,181字节，SHA256 fd5ea048fc3db37741e1bd7089e3f18106c17e76163e46e5922f5945941f6758。CORRECTION.patch为8,055字节，SHA256 31c04256997c83f7e8eaa0d39a4dd552a47e68b0874f6303c9c881f7754913a0。最终blob与清单由本审阅INDEX列出。

## 实际范围

本审阅没有新候选运行、宿主/H、编译、训练、模型/forward、HIA、exp/log、UJI数据/标签读取或normal ref写入。独立有理恒等式只验证数学例子与账向量，不能替代原科学资格。

修订后的有限定理可作为有条件数学接口；它不建立实际训练critic的uniform误差/风险置信界，不识别未观测的随机故障或时延，不证完整连续NDU、神经参数全局最优、总体泛化、多模态或物理成本优势。现有实际记录的成功/失败状态均保留原来源，未从source-only空槽覆盖。
