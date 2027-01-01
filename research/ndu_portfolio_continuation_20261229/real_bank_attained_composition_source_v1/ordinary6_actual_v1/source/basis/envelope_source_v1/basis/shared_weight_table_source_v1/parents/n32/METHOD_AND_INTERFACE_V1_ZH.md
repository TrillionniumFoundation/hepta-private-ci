# H36 N32 共享逆函数表：源码接口与有效界 V1

状态：SOURCE_ONLY_PENDING_INDEPENDENT_REVIEW_AND_EXECUTION。新11生产935行、独立ordinary8测试254行；作者未AST/import/实例化fixture/求值/测试/模型/provider/Git ref。
旧source129完整继承，11新生产与production preview7ce623d9f9ae19824f65c893f84074e9c35a40df逐字相同。后续源码接受和实际执行须分别记账。

## 1. 具体接点

公开 h36_p256_table_graph_v1.evaluate_graph(controller, *, expected_source_generation, work, trace) 返回新 TableGraphEvidence。
controller 必须通过旧capture的真实OfflineContentController/JointOwner/READY、原I/S质量profile、owner原件和来源门；入口不创建owner、不forward、不调用decoder或新dispatch。
原59生产源由原full_graph.sources.verify→family.source_basis完整验证；新11源单独逐字身份。两遍相同generation检查保留。
新scope嵌入完整原scope对象，绑定原source129、原9源generation、新11源generation、原始h1记录digest、完整表和N32。
此处原scope由原canonical原字解码再嵌套，原scope digest与原字也留在trace；不以短模型名替代owner/frontier/输入/费用/质量绑定。
所有真实owner前后观察、旧source前后复核、原graph/plan/quality/objective/setup/history原字继续存在。plan只供原身份/历史检查，其binary64值不进入本求值。
输出仍OFFLINE_REPLAY_SUPERVISION_ONLY和DENY_ALL；actual_owner_policy_feasibility_proved=false，true_policy_regret=None。
完整当前路径用原FrozenPolicy/FrozenStep验证实际slot、吸收WAIT、每槽旧fee tick和四轴quote，但这不证明owner所有额外资源/存储约束均可执行。

## 2. 同一个非线性逆算子

S=2^256，原精确参数rho=4lambda、1/256<lambda<1/128，h(u)=(1+rho)u+lambda log cosh u，g=h^{-1}。
在[-4,0]，a=1+3lambda>1，0<g'≤1/a，-lambda/a^3≤g''≤0；D=[-129/32,0]位于h的完整定义域。
正文06c12f470c4c6d57df4b102678c2187435901455、独立peer027f479d277573713b782a4bc1e2356203eaa0d3、ROOT bc122b667a8bd816d0954324d90d8b6142cd61b5提供完整证明。
公开固定N32，D_N=129·2^246，33个x_i=-129/32+i·129/1024。底层仅为ordinary保留N1..N32的有限dyadic门；公开不接受caller表。
每结点的原h1 Problem有2个Node、1个Action、1条概率1/1 branch。x≥-4时terminal=x、fee=0；否则terminal=-4、fee=-4-x。
这些fee只用于表达同一个g的数值问题，不是owner已执行动作。它们独立通过原P256terminal/fee域，绝不使用FrozenStep冒名。
原solver.solve、_point_risk、sqrt和inverse全部照常；原单分支方差的数值计算不被删去。每次保留完整Problem/Solution和真实累计counter before/after/delta。
原_atomic的200064逻辑预留、256记录预留、所有前后检查和原primary/secondary对象保留；另为输入和完整编码计费。33是本入口尝试硬帽，没有失败重试。
全图原raw fee/terminal门在第一次h1调用前完成；失败表不交付完整图，也不重建Work或deadline。

## 3. 从完整原返回到表

l_i=max_(k≤i)l_k^0，u_i=min_(k≥i)u_k^0。g单调保证l_i≤g(x_i)≤u_i；l/u都非降。
源码保留全部原返回，且检查每点-4S≤l_i≤u_i≤0，eta_raw=max(u_i-l_i)≤2^128，max_jump=max(l_(i+1)-l_i)<D_N。
这些是实际返回门，不以名义求根容差代替结果。失败时保留calls、原返回、派生值或正在计算的对象。
P=S lambda、A=S+3P，曲率外扩E=ceil(P·D_N²·S/(8A³))。输入位宽先核；其分子<2^1024、分母<2^774，没有扩大原4096位门。
表原字含全部x、原始/单调端点、E/eta/max_jump/step、精确profile、来源和h1原件digest。
33点完整结束后才能生成Grid；最后检查前的Grid只在grid_build.provisional，不标returned。

## 4. 有向查询与完整图

对真实rhs [b_-,b_+]⊂D，分别定位两端单元。lower用l_i+floor(rΔl/D_N)；upper用u_i+ceil(rΔu/D_N)+E。
divide129先右移k，再除129；ceil同时检查移去低位和除129余数。x=0取最后单元r=D_N。
r<8S、端点差≤4S，使两个乘积严格<2^517。源码先核原Interval/int/位宽/完整域，才做这些乘法。
最后与[-4S,0]相交依据已证明不变域；不能用相交接受原本非法rhs。
原affine.tables/service/tail保持同参数和同child。新service使用同child.value和同fee，表/仿射相交后仍由同完整child政策取得lower。
TAIL从terminal逐真实slot35、34…回推；当前已进TAIL时使用真实view.slot。原TAIL没有被一个额外风险步或一次全时段查询取代。
所有2478结点、7844服务边和2415TAIL入口保留。一次图遍历有37968个WAIT递推、总45812区间请求；当前TAIL另≤36，硬帽45848。
每节点按原action序取第一最大lower，保留child.policy_version与完整policy原字；DAG共享child只计算一次。
原仿射区间随child上下界单调，TAIL交集针对同完整WAIT政策，故新完整包围不宽于同输入原仿射结果；并不保证每个输入严格改善。

## 5. 可交付结果的条件gap

d=max_jump/D_N<1。下弦在D上Lipschitz≤d；同点上下弦差≤eta_raw/S，两端取整额外<2/S。
因此query输出宽≤d·rhs宽+(eta_raw+E+2)/S。原tick的terminal与fee转换宽各≤1/S。
逐槽归纳以及max_a U_a-max_a L_a≤max_a(U_a-L_a)，给n≤36时raw宽≤1+36(eta_raw+E+3)。
源码_current对真实当前返回同时检查此界及1000·gap<S。曲率给36·E/S<36·16641/1073741824+36/S，再加eta与所有外扩后严格<1/1000。
该结论包含原h1实际宽度与全部定点误差；E单项不能替代最终gap。它只针对固定声明成功图及其完整可行policy。
未来replan规则、自然条件律覆盖、四独立请求的共同语义、真实owner额外约束、encoder/decoder训练和在线净收益均未由此证明。

## 6. 完整原件和失败前缀

56件成功原件包含source三组before/after、snapshot、owner before/after、六种原输入、scope、完整policy/当前path、31个node块、原P/S表、33个完整h1、inverse表、query二进制与索引、result。
query_bounds.bin每对端点用有号大端33B+33B，分母2^256；query_index.json的列为kind,node,slot,first,services,waits。
kind0为逆序完整图节点，kind1仅为当前TAIL。每行先原序service，再从slot35向该真实slot回推WAIT；最后结果在完整node/child/fee原字中可定位。
所有≤45848真实query返回都保留，最多3025968B。索引连续覆盖、返回次数和最后outer_completed均在成功编码前核对。
late query的rhs、两个插值的单元/乘积/余数、局部结果及已返prefix在trace中先保存，再做最后deadline检查；不会把局部returned当最终交付。
h1失败保留原异常及secondary；numeric末失败保留numeric_provisional和完整policy原字；整体末失败保留provisional Evidence但returned仍false。
原字硬门是56件/32MiB，单件帽和23331328B；这不是heap或外部归档保证。实际持久化/ZIP/Library仍由Runtime已有监督承担。
原件manifest先对已经retain的有限bytes求精确长度并付费，再hash；policy/chunk同样在主体拼接前按已存raw长度收费。没有免费hash或隐含退款。

## 7. 同Work与已知边界

最终逐源码总新增Work上界93353062；fresh100M时纸面余量6646938，已有units不清零，绝对deadline不重置。
Meter.step上界206271、硬门260000。原h1的直接Work.take和旧继承trace不冒充Meter.step，但已在总Work中单列。
library_after必须精确等于library_before加33份完整h1 delta；原counter schema及单调门仍保留，未声明的sqrt/inverse/solve会拒绝。
Work是既有逻辑预留；CPU/墙钟、真实费用tick、owner物理预算各维度不互相替代。没有宣称300s或某host内必完成。
after Work snapshot没有独立65536门，随result整体262144门；入口65536门及原有限映射限制继续执行。
新生产分3审阅组：数值薄层含__init__408L；图/原件298L；source/入口229L加测试254L为483L。每组<500L，旧程序均未改。

## 8. ordinary与真实入口的区分

test_table_graph.SharedTableTests有8个固定方法，沿原MODULE_UNITTEST，不另造runner。
setUpClass只构造一次N1低层fixture，计划2次真实h1并输出完整原Problem/Solution/counters/table；各低层测试明确复用这个已付构造历史。
预定3次小DAG sweep（2返回、1末deadline拒绝）、33次query尝试（29局部返回、28外部返回）、3次非法grid入口拒绝、4次非法rhs拒绝、1次零预算、1次bool TAIL拒绝。
这些是源级预定数；实际若不同必须如实失败，不改门。两个late拒绝均检查原exception对象、局部/完整prefix与returned标志。
fixture和6次观察只通过原stdout留存，小图完整query字节可从原件重读；没有新oracle或数值参考算法。
普通测试不调用公开evaluate_graph、真实capture/source verification/Torch/decoder，也不运行N32/33结点完整图。
真实公开入口仍需同一已存在I/S offline READY对象、原完整owner/outbox/quality输入及全部严格依赖。低层ordinary通过不能升级为真实owner/2478图或自然模型通过。
