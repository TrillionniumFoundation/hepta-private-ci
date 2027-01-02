# TV104 → signed bounded DAG：版本化固定律入口 V1

状态：SOURCE_ONLY_REVIEW_REQUIRED。新增4生产文件272行、独立普通tests234行，共506行；分组为contract/admission 173行、evaluation/init 99行、tests234行，均独立小于500。原15个运行依赖逐字保留。0 AST/import/test/leaf/NDU/TV-production/model/provider执行，0 Git ref写入；没有新runner、优化器或稳健求解器。

## 1. 补上的接口

旧TV104公开enclose已能验证完整共同分母行并返回真正P256 Interval；旧signed DAG的Chance仍严格接收32位Fraction。本增量增加tv104_joint_bounded_dag_v1.evaluate(problem, *, expected_scope, work, progress)，复用这两个原件和原backup。
旧joint_bounded_dag_v1公开入口、Chance、_fraction32以及所有原源码字节不变。新Problem有自己的严格名义类型，旧入口仍以PROBLEM_TYPE拒绝它；没有构造假32位律、换入另一条点概率或绕过旧admit。
预测、weights、gamma、eta沿原leaf的128位输入与128位共同分母门；fee和旧Chance条件律沿原32位门。没有把这些不同门统称为32位，也没有放宽其中任何一项。

## 2. 完整scope与行映射

新Scope=(version, dag_scope, joint_model_id, joint_axis_id, rows)。version必须为TV104_JOINT_BOUNDED_DAG_V1；dag_scope必须是原完整Scope，其旧版本与所有字段由原_scope检查。
rows是至多256个严格RowBinding(node_index,row_id)的tuple；index严格递增且在0..256，row_id为互异的1..64 ASCII标签。两个joint标签同样受界；不是身份认证。
先完整检查expected与declared两套Scope，再比较整个对象。因此原task/law/objective/fee/point/report/epoch、模型/模态/标签轴、score_version和coordinates都在比较内，没有用一个短model_id替代原完整scope。
Problem.binding保存该新Scope；只读scope属性原样返回binding.dag_scope，供原_scope/_settings/_leaf读取。实际weights/gamma/eta/paid_mask和每个原leaf.Input继续逐项相等检查。
原leaf的objective_id本来就至多64字符，所以TV LawScope的64字符门没有额外缩小这个字段；不做标签截断、hash别名或猜测映射。

TVChance=(children, law)，其中law必须在原enclose内通过CommonDenominatorLaw严格名义检查。每个TVChance必须恰对应一项RowBinding；多余、缺失、重复及乱序绑定均拒绝。
在通过结构准入后，以expected Scope构造每行的expected LawScope：
(row_id, joint_model_id, dag_scope.objective_id, joint_axis_id, dag_scope.epoch, node.children)。
这里children是实际DAG有序孩子tuple，不从law.scope照抄。原enclose比较全部行scope，故同元素换序也拒绝。joint_model_id和joint_axis_id是显式绑定到完整外层scope的声明标签，不解析或推定真实模型与联合数据。
每个Chance仍有完整、非空且互异的严格更早孩子；零质量边保留。每个节点只存一条固定条件行，整个输入明确一个完整P0；共享节点只保一份行和一份值。

## 3. 准入、准备、原求值顺序

ADMISSION先检查全图scope、设置、全部原leaf报告/同context一致性、所有fee、节点/孩子/边界、旧32位行、完整TV绑定目录及结构可达性。复用冻结的原私有助手，没有调用原leaf数值求值。
PREPARATION逐节点准备原fee；旧Chance调用原有向有理转换。TVChance分配fresh原RowProgress，在调用前放入外层Progress.admissions，再调用原enclose，work参数就是同一个调用方对象。
每行原enclose完整执行count总和、C=N*B、质量前缀/末和、TV L1及P256转换。所有行准备成功后，才进入LEAVES，随后进入BACKUPS。
这允许前行完成P256转换后，后行因scope、count、归一或期限失败；不声称“全部行原始准入结束以后才开始首次P256转换”。失败前已发生的工作、原件和区间全部保留。
LEAVES直接调用原leaf.evaluate，每叶一次；BACKUPS直接调用原backup，对旧Chance和TVChance采用同一函数。没有新根、风险公式、梯度公式或私有浮点替代。
最终Evaluation含原新Problem、每个TV行的P256Law、原leaf结果、节点值/梯度、规划/完成计量和同一Work前后快照；最后同一Work检查通过以后才returned=True。

## 4. 数学与整数界

原TV整行合同保留：1≤N≤2^40、1≤B≤2^64−1、0≤A≤B、C=NB<2^104；完整非负numerators末和C，完整counts末和N。
L1=Σ|n_i−count_i*B|≤2NA；因两条行先归一，L1及其前缀小于2^105。N=0继续拒绝，未知历史不生成后验。
P256的每项包围为floor(n_i*S/C)、ceil(n_i*S/C)，S=2^256；乘网格分子小于2^360、端点至多257位、宽度至多1。所有转换直接使用原Interval/rational，同一解释器必须使用同一规范模块实例。
原精确行不变；上下概率端点不单独归一，也不作为新概率律。backup继续用同一个精确P0的数值包围完成均值、方差和上下孩子值传播。
非负归一行保证原NDU链式系数非负；原M9盒、beta*M界及固定fee条件保持，所以signed child gradient的四角乘法和[-1,1]交域证明不变。较宽原概率的360位转换小于原算术4096位门，不要求修改原backup。
没有将任意不同分母的104位Fraction塞进旧_sum32；共同分母行直接准备为Interval tuple，避免丢掉整行证明和TV来源。

## 5. 同一Work及失败

Progress直接复用原DAG Progress名义类型，且须全部默认字段fresh。source/expected_scope/work在首个数值步骤之前保存；原Trace、TracedArithmetic、私有准入助手均绑定冻结原文。
每个TV行记录位于admissions中的("tv104", node_index, record)：record含expected_scope、原RowProgress及公开返回的P256Law。RowProgress在原enclose入口保存原law，保留scope角色、阶段、count/mass/TV前缀、已完成Interval及provisional。
tv_row_attempts只在真正调用enclose紧前增加；tv_row_returns只在其公开成功返回后增加。原结果、完成次数及laws缓存先保存，再经过外层Trace后置检查。原enclose末检查失败仍可从RowProgress.provisional观察已算结果，但不记成功返回。
DAG层仍保留原输入、所有准入/叶/节点前缀、当前系数/部分梯度、最近原语/atomic结果、原异常对象与traceback。失败不退款、不重算、不重置Work，不自动重试。
一套新Scope不授予执行权。logical reservation不等于宿主CPU、物理费用或NDU费用；原fee tuple不变，新准备工作不被说成零物理成本。

## 6. 新整体逻辑预留界

记L为叶数、J为全部Chance数、N=L+J≤257、E≤512；J_T与E_T为其中TV行数/边数。通过准入时L≥1、J_T≤J≤256、E_T≤E。
原公共leaf、原结构/报告准入、旧Fraction准备、fee准备、原backup与最终检查沿用已审保守界
U_base=63720L+201128J+128E+64N+20000。
该多项式仍覆盖共有部分；跳过TV行的旧Fraction检查不把节省当成免费额度。

每个TV行原enclose恰用30+24*row_length个逻辑预留单位，因此U_TV=30J_T+24E_T。
新增两套外层Scope固定检查、各RowBinding、目录完整性、TV调用包装及旧行新增shape检查，按源码较紧的增量不超过16+12J_T+J；实际采用更宽
U_wrapper=64J_T+16E+16N+4096。
这个余量也覆盖本入口的有界绑定/准备/收尾包装；费用转换、旧Fraction转换和最终return的take已含U_base，原check不收费为reservation。

因此新planned上界为
U=U_base+U_TV+U_wrapper。
使用上述联合图帽，最大化该非负系数界可取L=1,J=J_T=256,E=E_T=512,N=257，得到U≤51,707,224，而不是旧51,654,472。
这是本次新增Work.units的上界；work_before已有支出不清零。预算不足可在任意先行检查失败，不能据上界自动增额。
每个step有前/后check，原Work.take也check；atomic沿原Work finally检查。对未改原Work，最多3U+2次check覆盖本入口两次直接检查和全部有正预留的步骤/atomic；含最终检查。该上界是合作检查调用数，不是CPU时间或硬实时保证。
首轮参数/schema拒绝不一定已有planned字段；输入规模先受界，任何此类拒绝保留真实已发生计量，不制造“已完成计划”。

## 7. 有界状态和普通测试

新增row map、索引与结果至多256项；整个图TV孩子合计≤512。各RowProgress的count/mass/TV/interval向量按其完整孩子数受界，因此不会出现256行各256边却仍声称全图E≤512的容量账。
原DAG/leaf的全部内存与整数界继承。新接口没有文件I/O或序列化容量门；外层ordinary测试载体继续由Runtime绑定，不冒用一个未实现的持久文件额度。
新ordinary tests为10方法、26次固定公共求值调用：新入口23次，原旧入口3次；预期2返回、24拒绝/注入失败。仅两个案例需要新入口的真实leaf/NDU执行，其余在准备之前或期间拒绝；另外一案验证原旧leaf入口。
预定原public leaf调用5次，原backup/inverse各3次、Phi6次、moments9次；原TV enclose11次尝试/3次公开返回，TV rational7次实际尝试/返回（包含中途期限失败的一项）。这是待跑计划，不是本轮测量；原内部cosh/根迭代以未来实际计量为准。
覆盖104位分母和混合旧Chance、有序轴和完整外层10项scope拒绝、遗漏/多余行、N=0、错共同分母、后行失败保留前行零质量、原Work中途与最终检查、已有预算不重置及旧32位入口不变。
中途/最终期限案是明确注入的原异常，用来检查保留和同一Work传递，不称为真实墙钟超时。没有参考oracle、CDF重求、模型、训练或额外provider候选。

## 8. 可接受范围

结果只包围一个声明完整P0上的同点NDU值和signed ambient gradient；保留numerical_enclosure_only、DENY_ALL及representation_error/calibration_coverage/physical_cost/robust_lower_bound=None。
单独的robust lower pass、跨行矩形性、一个共同不确定集合、U0−L的近似内层余量、自然校准/未来覆盖/原件真实性仍需原各自条件。这一固定P0入口不挑TV极端律、不把任意可行P0改名为worst。
真实生成资源动作、MP1、Q32、默认dispatch和端到端训练并未接入。仅冻结源与普通测试，实际集成调用保持0。
