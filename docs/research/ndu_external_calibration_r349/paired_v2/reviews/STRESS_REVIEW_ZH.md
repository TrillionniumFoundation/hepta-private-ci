# R349 local/paired 后继：第二轮反例压力审阅

对象：93eca6b6ed32d1d11beaf95f2bc926274e745601，230770 B / SHA256 677c3af643ed95917e0a04e414d2c47d84e62f5c0b6a876deb5edf968e40933a。全文审读三模块与正文，未修改原包，未导入候选、执行数值再分析、样本、求根、模型、H或测试。反例均为纸面推导，不是新计算菜单。

结论：在原固定R349对象及E0前件内，六个指定数学接缝未见确定反例或符号错误，暂不需要数值源码继任。必须保持：E0含原均值与原二阶矩；同动作含完整核/费用/clock；事后新推论不变成历史预声明；程序complete不是条件界通过。

## 1. 有符号inverse-H界

代码：paired_bounds.inverse_slope；propagate分别传入weighted和extreme区间。

两真实RHS差为r、对应值在[-1,0]。平均值定理给值差r/a，a∈[d,D]，d=7/4、D=2。因此r≥0时r/D≤r/a≤r/d；r≤0时r/d≤r/a≤r/D。两个分段包围函数连续递增，故区间端点可直接代入。代码是lo/(D if lo≥0 else d)、hi/(d if hi≥0 else D)，跨零和零端点均成立。

反例压力：抽象线性H(v)=Dv、负RHS差−r的真实差为−r/D。若上界也除d<D，所得−r/d更负，排除真实值；正差的下界若除d同样失效。此为L3斜率门的反例，不是重算R349。

D=2利用v≤0。若扩到正值，原H′=2+(1/4)tanh(v)>2，正差下界可能过大。当前真实Qg和Vπ均由原不变盒及已保存backup保证；再与[-1,0]相交。平均值论证用真实两端，不要求人工外区间端点都可实现。

## 2. risk权重总和与有符号乘法

代码：paired_bounds.propagate中的small/large、lows/highs、weighted、extreme和meet。

固定同一p及向量连线Y_t，s_t=sqrt(1+Var(Y_t)/h)，
DF(Y_t)[D]=Σp_j b_j(t)D_j，
b_j=1−β(Y_t,j−E Y_t)/s_t。
中心化严格给Σp_jb_j=1。完整支持范围长≤R时b_j∈[1−βR,1+βR]。

ell≥0用small·ell，ell<0用large·ell作下界；u≥0用large·u，u<0用small·u作上界，正是非负b区间乘法的四种符号。βR=1的small=0仍合法，源码不除small。

代码没有宣称b_j独立可达。逐项外包围丢掉归一化耦合只扩大集合；extreme再独立使用Σpb=1取得[min ell,max u]，最后相交。两者都有包含证明，不要求各端点能同时实现。

压力例：全部D_j=c时，F(Y+c)−F(Y)=c。独立b区间可能宽，但代码extreme风险差为[c,c]，恢复恒等式；H逆仍非平移线性，最终NDU差未被设成c。

若p也改变，即使Yc=Yb仍可产生非零风险差。只传播D=0将错误。当前propagate只比较同一动作下两continuation；different-action由完整immediate gap及各自动作传播另处理。

## 3. R覆盖整条连线和所有支持点

代码：correction将每child的真实值区间与冻结g合并；同动作分支合并两策略的child值区间；propagate取全部上端最大值减全部下端最小值。

因此所有t∈[0,1]的Y_t都被覆盖。R不是max|D_j|、单个child宽度或sample min/max。

反例：p=(1/2,1/2)、Y=(-1,0)，只提高较坏结果ε。ε→0时该分量风险权重偏离1的量是β/(2sqrt(1+1/(4h)))>0。若以差向量宽度ε冒充Y支持范围，会用1+βε低估真实边际上界。代码的完整并集范围约为1，不犯此错。

R可依赖E0上得到的有效子值区间：这是共同事件上的路径式几何事实，没有对数据依赖R重新使用固定函数浓度定理。

## 4. 同动作取消及不同下层策略

代码：analyze的ac==ab分支，仅state不在ROOTS或STOP才追加[0,0]；root同动作传播differences[child]。

同一terminal action在同一state产生同一完整外部分数、费用/clock/profile，故值相同；STOP同理。root仅即时动作差消去。

反例：root动作确定到child，candidate在child取0、baseline取−1，root差H逆(F(0)−c)−H逆(F(−1)−c)>0，不是0。代码传播子差，没有归零。

成本反例：continuation相同，但同名动作费用分别c+e与c、e>0，candidate值严格低；按名字取消会误报0。本包固定一个state/action唯一law/cost/profile。saved_inputs核完整归档/source身份、state/action及原deterministic_stage_cost与LAW cost；不支持跨任务同名取消。

different-action分支按共同anchor计算Qg间隙，再用pboxes[(state,ac)]、pboxes[(state,ab)]各传播自己的child误差，没有共享未成立的p。baseline仍为train固定action，未重新选STOP。

## 5. 两个旧critic矩事件推回p

代码：Saved.restore/batch及affine_probability/probability_box。

固定支持顺序(child0,child1)，有μ=g1+p(g0−g1)，m2=g1²+p(g0²−g1²)。代码用原mean±mean_error和exact_sum_squares/n±min(1,radius)，与完整支持范围相交后反演；非零系数除法两端min/max排序，零系数不除。

纸面边界：

- g0=-1,g1=0时μ=-p，[-3/4,-1/4]对应p∈[1/4,3/4]；负斜率必须反向，源码排序正确。
- g0=g1=c时两个矩均无概率信息。包含c则返回[0,1]，否则拒绝；没有生成虚假p点值。
- 仅有Var(g)=p(1−p)不能区分p与1−p。不得从方差标签倒推原二阶矩界，也不得把经验均值平方替代真实均值平方。代码用原E0二阶矩半径，未作这种替换。

原K=144已联合覆盖两seed、两n、六state、三action、两critic。共享raw不要求critic统计量独立；需要的是同时有效。若原只是两套未联合预算的1−δ事件，交集不能继续声称1−δ；当前父合同已经联合。

critic训练前冻结关系由batch核train frame原字相等，restore核binary64 words和exact dyadic，row/raw逐项核pin。P未加入真律counts或新拟合critic。原LAW仅供完整支持/费用，counts显式丢弃。完整文件传输覆盖真值字节，不等于方法历史盲测。

## 6. 旧C9和局部区间为什么可相交

代码：analyze的radii、各anchor global_c9、values及meet。

任意保存策略π，包括校准后合法选择，E0上原全动作区间都覆盖其Qg。令rπ,g为代码重构的全状态所选动作residual。共同不变盒上Tπ为q=4/7收缩，因此
||g−Vπ||≤rπ,g+q||g−Vπ||，得到C9。
这一论证不要求π独立于校准数据，因为E0已经同时包围全部原合法动作。

另一个anchor g′也包围同一Vπ，所以两个C9、有限层局部界及已知不变盒均可相交。源码以实际π索引每个anchor的动作，没有把anchor原本的策略偷换成当前策略；own-anchor C9再与旧保存值做exact join。

反例范围：两个区间若对应不同任务、费用或controller版本，不可因数值相近而求交。当前critic不同只改变证明锚点，不改变同一π下真实任务。又若仅假定单侧Qπg−Qactorg≤e，r_actor≤rπ+e不成立；原勘误反例已保留。本代码没有actor替换路径。

只要E0和确定前件成立，真实值是每个交集共同元素，空交集不可能。源码meet空时抛BoundInconsistency，不填零、不选最好区间、不用原真值修补。main保留该batch错误且不发布该batch新root下界，仍收其余独立batch。

这里的“拒绝”是拒绝该batch的条件数值界。complete仅表示程序流程收口，可能仍为true；bound_rows_complete=false和root数量不足明确保留。调用者不能仅凭complete或exit0宣布新界通过。也不能由空交集单独断言统计事件一定失败：输入/实现错误同样可能造成空集，必须原样保留。

## 7. 看过结果后选择方法的量词

固定训练历史H，原critic函数g_j(H)在校准前固定。令D为全部校准数据，p为同一任务的真实受控核。E0(D,p)定义全部旧均值/二阶矩约束同时成立。把程序的形状、完整支持、费用、clock、不变盒等确定前件合记A。

本方法需要并已逐式给出的命题是：

对每一份满足A的可能数据D、每个满足A的真实p，
E0(D,p)蕴含p∈P(D)，并且对每个合法保存策略π(D)，有限层归纳所得区间包含Vπ；对每对策略，旧、local、paired三个下界都不大于同一真值差。

其中π的选择、R(D)和区间交集可依赖D。因为归纳是“事件发生后的确定性全动作推论”，不需把π再次当独立于校准集的固定对象，也不需为全有限策略枚举新增并集预算。

因此E0包含“全部三个下界都有效”的事件。研究者看到结果后选择其中一个或取max，不能让失败发生在E0内部，故不新增失败概率。这不是各固定方法分别有1−δ保证后直接择优的论证。

三个必要限制：

1. 同一真目标、同一law/cost/clock及合法策略域不能改变。
2. 新方法的每个关键前件须从同一E0或确定来源推出；只对眼前结果看起来合理的R、p或斜率不能补上全称证明。
3. 新critic、新centered-Hoeffding事件、未证明的层间独立性或不同δ均不受该结论保护。

反例边界：若先看到样本D，再定义g_D在已观察状态为0、未观察状态为−1，可令经验均值恒为0而真均值接近−1。把它冒充一个原冻结函数再用单函数Hoeffding不合法。代码没有这条路径，restore/batch拒绝与train frame不同的critic；P(D)也只来自原两函数。

uniform extension的单侧actor错误已修正；本脚本直接读π、对全动作区间重算rπ,g，不引用旧错误推论。未来换一个近似actor时必须重新检验其真正residual或使用已修正的max(rπ+e,epsilon)条件。

## 8. 真实p、counts、真值文件的角色

代码：Saved.__init__提取LAW的outcomes/cost/terminal并丢弃counts；probability_box只接旧moments；reanalyze.main在四BOUND和ALL_NEW_BOUNDS_FROZEN保存后才调用audit_saved_truth。

counts已经存在于旧归档，作者也看过历史结果；因此这不是盲测。将真值文件读取延后，只证明新入口的界计算没有从真值比较结果反向修改参数，不改变研发时序。

数学上完整支持必须真含全部可能后继。若一个极少出现的坏后继从未抽到，仍不能删它。源码从原固定LAW支持读两root子节点与8个terminal joint outcome，不以histogram非零项筛选；histogram只重构旧样本矩。

不同action的P独立按其原moment rows形成，不能将质量动作的p搬给便宜动作。举例，同一个向量(0,−1)在动作a下必达首项、动作b下必达末项，真实Qa>Qb；若共用一个p会错误地消掉该即时差。代码对不同动作的immediate项保留各原Qg区间，修正也各用自己的P。

## 9. 与旧C10的单侧关系

代码：analyze对own-anchor重建旧C9 exact equality；root处重建原C10 equality，然后combined=max(old,local,paired)。

新candidate值区间包含真Vc且不宽于旧candidate C9区间；baseline亦同。于是local下界已不低于原C10；代码再显式max保证输出关系。paired与独立值差区间相交也不会丢真实差，若前件成立。

没有借用真值符号挑选root、seed或n：固定四菜单和两root全部输出，原seed39002/n64/root.0的负真差保留；adopt始终false。最大下界更紧也不等于实际净采用收益，因为原实际采样/计算/采用成本尚未效用标定。

如果任何新界来自额外事件E1而非E0，max需要E0∩E1的预算，不能沿用这里的论证。正文把中心化和层间独立协议明确留作未来，当前三模块不计算新的置信半径或逆函数。

## 10. 源码与数值范围审阅的限制

本审阅支持纸面包含关系与对应代码分支，没有执行该再分析，也没有验证将输出正下界。当前源码的meter计量是logical checkpoints/raw-index数量及所保留有理数位数，不是所有Python指令或GCD临时整数；报告未升级其范围。

标准库Fraction运算精确，输入float仅用于原binary64 word与dyadic接合。没有新exp/log/sqrt、original Calibrator、simulator、reference或模型import。source.before/after及所有文件pin的后续实际接合由Root运行时另验。

main若发现条件区间不一致，会保留该batch错误并继续独立batch；其内部已算但未返回的局部字典没有单独逐state持久化承诺。先前已完成batch文件保持create-only。IO/进程截断也不保证完整最终RESULT，这些都不应被数学报告扩大成保留保证。

原理论概率解释仍条件于各组合内IID等假设。两固定PRNG seed和本次实际E0检查通过，不等于对自然任务的覆盖率实验；新方法也不改变这条历史范围。

## 11. 确定结论与需要调用者保留的门

本次没有发现必须修改paired数学源码的确定缺陷，原93eca6b6保持不动。以下是读取未来实际结果时应分别报告的门，不是现在已通过：

- 输入/source/hash和原critic/矩/策略接合；
- complete（流程），bound_rows_complete及new_root_comparisons=8（全菜单界存在）；
- 四原simultaneous事件实际标志；
- 各保存真值对新区间/下界的proved/refuted/unresolved；
- 原负数、新负数、条件不一致和后续IO错误；
- adoption仍false。

Root与独立peer的完整源审和实际一次再分析另有范围。本报告只增加纸面反例压力，不增加菜单、δ或执行。

## 12. 同行发现的 IO 缺口与独立最小继任

上述“未见数学缺陷”不等于原源码没有失败保留问题。initial_actual_peer 全文审阅发现两项具体缺口：原 Saved.__init__ 的 with tarfile.open 可使 archive.close 的后续异常覆盖读取或 pin 检查首因，extractfile 返回流也未显式关闭；其次，构造未返回时 main 的 saved 仍是 None，archive-after 因而跳过已经成功完成的归档读取。

Root 明确原 93eca 尚未派发、导入或执行，授权仅修这些 IO 路径。独立 V2 保存成员/归档原 primary，分别关闭成员流、归档及 BytesIO；成功 read_regular 后立即向外层 result 发布 archive_before，最终回核不再依赖 Saved 构造返回。paired_bounds.py 原字、所有数值路径及 E0/δ 不变。六个旧变更件与完整差分保留；V2 仍未执行故障测试或再分析。

另两处文案改为实际全 108 raw 直方图口径；原计数已经覆盖全部 158976 indices，因此只是描述修正。train 直方图没有进入拟合。本审阅不承诺 IO/内存耗尽或强制截断后一定完整落盘，也不把静态清理路径核验冒充实际故障测试。

发送给 Root 的 L1–L11 自足正文是为主审重新组织的引理顺序；冻结 THEORY_ZH.md 的原公式编号未因消息重排而改变。数学源与固定公式的最终权威定位以下附 ledger 和原 93eca 成员 pins 为准。
