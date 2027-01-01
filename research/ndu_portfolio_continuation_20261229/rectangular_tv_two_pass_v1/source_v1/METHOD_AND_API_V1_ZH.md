# 同点矩形 TV 两遍求值：实现、接口与计量 V1

状态：SOURCE_ONLY；新 namespace rectangular_tv_two_pass_v1。没有 AST、导入、fixture、候选、参考、测试、模型、provider 或 Git ref 执行。
原42／75／94包及旧双平面结果完整保留；本包不改其任何字节，也不提供新的运行器或运输。
单端逆证明 b51456078f331751818ba8a317cba1aee011e107 已获 ROOT 独审33bfdf10e58344c1ddfb13f1053fdc036305f9db。本实现仍须独立源码审阅和随后普通测试，原证明不是本程序实际通过记录。

## 1. 一个新的单模型合同

唯一入口 evaluate(problem, *, expected_scope, epsilon, work, progress) 使用原 TV104 Problem／Scope、原 caller-owned Work 和本包全新 Progress。
目标仍为同一固定有限图／完整策略、同点w、固定报告与费用、固定paid face、与w无关的逐节点TV集合乘积上的 R(w)=inf_P J_P(w)。
输出一个完整可行P*的 value／signed gradient／Gap，及同次 lower。没有计算名义P0内部值，没有两平面选择索引，two_model_minimum_gap=None。
旧94可能从名义P0得到更优的支持平面；新目标不承诺复现或不劣于那个min Gap。历史记录不接入本入口，也不被删除、覆盖或无绑定复用。
全动态policy gap、跨paid set、耦合不确定集、自然校准、物理成本和表示误差保持None。标签不是实际producer或共同统计事件的认证。

## 2. 真实阶段与调用接点

preparation.admit_all直接调用原完整图/叶输入准入；prepare_rows保留全部原名义TV law的enclose及固定概率/费用转换。
两者全部完成后，evaluate_leaves才逐个调用原 bounded-score leaf.evaluate。每叶在本次入口中只调用一次，实际Progress与原返回均保存。
lower.prepare_schema保留全部TV／固定行集合及完整有序子轴。evaluate_lower用原TV24选行／精确缩放／原TV104 enclose；共享节点、零质量边和非等深路径不删除。
lower.inverse_envelope只负责新的单端逆包络；原完整非叶backup及其200000逆预留完全不改。
model.freeze_model将每个TV节点的prepared_law一次性组成完整新Problem。仅nodes被replace；scope／weights／gamma／eta／paid mask／fees保持原对象或原值。
每行同时绑定原law、prepared law、expected scope、原P256 row result、TV24原结果、全部分子与原children。完整目录相等后才能进入下一阶段。
evaluate_model复用原backup，按拓扑重算P*所有非叶的value与gradient。此前p.nodes只有原叶结果；没有旧P0的内部梯度可以被拼进来。
CompleteModelValue是本包的新类型，明确使用同次共享叶；没有伪造原fixed-P0 public evaluate已经被调用的Evaluation。
最后从这一完整模型取U0与有号gradient，将同次lower L接入原GapWork／compute_gap。结果同时保存完整模型、uncertainty、face与Gap.source。

## 3. 同点、paid face与Gap

原完整准入保留所有模型坐标，未付费坐标只能权重0。face是显式paid_mask对应坐标，包括已经付费但权重为0的坐标。
epsilon必须是原512位规范非负Fraction，且epsilon≤1/k、每个付费权重≥epsilon。正epsilon不容许paid零权重；不通过暗删坐标来接纳。
新TV模型标签保持原可打印ASCII差异门；原Gap还验证完整CallerScope。所有较宽原scope及完整模型数值另外保存在Result中，不能仅凭同一个字符串标签识别两条不同概率律。
P256端点除S转Fraction，原M=9、signed gradient[-1,1]、Gap512位输入/8192位中间门不变。每次Gap先由外层预留128，再用原GapWork取min(外层绝对deadline,本地开始+5秒)。
本层不接受外部Bound、叶缓存、prepared行或梯度；只消费本次完整原输入和本次真实调用返回。

## 4. 单端逆的实现对应

原完整rhs类型与hi≤0先检查；rhs.lo的合法像域仍由原e.inverse(point(lo))检查。非法完整上端不会被clip成合法输入。
原点逆直接在新标签lower_inverse_point_reserved下预留100000；只改新namespace调用位置，原Arithmetic.inverse仍为200000。
保持原80/128项、128步、ROOT_BITS160及全部4096位整数门。84112/167575的逐函数证明和原库计数区别随basis全文保留。
本次C以原P256 div计算；保存其区间以及rhs、point_target、point_inverse、rhs_width、upper_enclosure和最终inverse。
最终inverse=[point.lo,min(0,(point.hi+C*(rhs.hi-rhs.lo)).hi)]，所有乘加向外。其lo与原lower分支同源，因而同输入下lower端点和稳定CDF选行保持。
每非叶在100000之外实际新增8个显式原语/Trace步骤；全图C准备3个原语加4单位域检查，共7。计量仍保守预留16J+32，不扣去原lower的旧intersect余量。
新的直接乘法保守≤517位；全rhs门、C>0且C.hi≤1同时保留。没有放宽旧概率、权重、效用或费用准入。

## 5. 薄层逐调用收费

F为叶数，J为非叶数，N=F+J≤257，E≤512；R≤J为TV节点数，E_TV为这些节点的边数。K≤4是完整模型坐标数，k≤K为paid face坐标数。
以下恰数只针对本次所有阶段成功走到最终返回检查的薄层Work预留；不是CPU指令或物理费用。

| 源位置 | 本次预留 |
|---|---:|
| entry32、epsilon8、clock1、plan64 | 105 |
| paid indices／域／face／标签／CallerScope | 7K+74 |
| 全行catalog／每node／每TV row／完整model binding／开始／point留存 | 17N+42R+8E_TV+64 |
| Gap profile4／L,U转换16／gradient／input8／原Gap128／绑定8／账256／最终留存 | 484+16k+2N+2R |
| 合计 | 727+19N+44R+8E_TV+7K+16k |

这里model目录4R+8，每节点8，每TV行32+8L，完整model绑定16+N+2R，开始8，point留存8N+4R+32；均与源码t.step逐项对应。
最终留存收费64+2N+2R，覆盖完整lower序列／非叶记录／名义行／选中行的有界复制。Gap128虽经atomic而非Trace.step，仍计入同一薄层合计。
K,k≤4、R≤N、E_TV≤E给合计≤819+63N+8E≤4096+64N+32E≤36928。
_finish只检查24个封闭的two_pass Trace kind与一个Gap kind，对Work.before/after作差；成功前必须等于上式exact数且不超薄层上界。
它不遍历调用方任意新kind，不把历史已消耗预算算入本次恰数，也不重置同一Work。最后Trace检查失败时，已得到的恰数和provisional仍留在Progress。

## 6. 全入口上界兑现的范围

原共享组件B=63720F+201128J+144E+80N+24096+94R+24E_TV≤51707224，覆盖一次原准入／名义行准备／每叶一次／最后完整P*非叶backup。
lower沿原分项保留：4096+128N+128E+100064J+94R+24E_TV+ΣT(L)，T(L)=4096+256L+32L bit_length(L−1)，全域≤27065984。
该项仍含原lower非逆本体的全部余量，不因新的实现省掉了个别原语而减少计划值。所选行的额外enclose、完整尺度转换和TV24操作均在内。
再加16J+32≤4128，以及已经按§5源码兑现的薄层36928，得到本入口保守上界78814264。
原100000000硬帽没有改变；若同一Work已用于此前计算或调用方给更小limit，仍可能预算中止。静态预留合帽不保证实际CPU时限、内存、区间收敛或所有可接受输入都返回。
原full inverse200000、库实际h/cosh/log/isqrt计数与新的point100000分别记录，不把reservation当库真实调用数，也不当物理CPU费用。
p.planned在完整图准入后重建为新阶段语义；原组件计划另留p.original_plan。成功的phi为3J、moments为4J，point inverse与full inverse各J，leaf为F，名义与所选行enclose各R。
完整P0 public evaluate实际调用为0；complete_models_attempted/completed指本包的完整所选模型非叶传播，不假造旧public入口调用次数。

## 7. 有限整数及数值范围

所有输入、逐行Fraction归一和乘积Gram的原位宽门原样继承；没有把单项32位误当整行累加32位。
原固定Chance归一仍用8192/8201位交叉边界；TV104共同分母、105位TV检查及P256256位小数转换沿原消费者；叶128位准入／4096位中间门均不扩大。
原M=9、Delta=1、rho=5764607523034235/2^58、lambda=5764607523034235/2^60、beta=3602879701896397/2^55；真实费用每非叶∈[0,1/32]，叶费0。
所有中间value闭盒和signed gradient[-1,1]由原backup保持。全行输入未知、fee=None或非法概率不能按0补齐。
C包络的宽度可能比旧双端inverse更宽，但lo相同。D递推可用保存的新完整宽度；本版不新增D数值计算，也不声称已识别任何自然模型误差。
Full P*非叶propagation的value/gradient使用同一原图、同费用、同叶与完整行；不能把仅按lower重选行的梯度误当R的精确梯度。Gap用的是一个可行完整P*支持平面和独立有效L。

## 8. 首错、部分完成与晚取消

Progress在第一项Work观察前绑定原输入和原Work。所有阶段共享绝对deadline，不构造新的外层Work；原Gap局部Work只是原严格类型所需的受控子账。
原叶返回即保存，clip或随后的检查失败仍留下原leaf.Progress；原TV行结果与所选row_progress均逐条保留。
点逆回调返回时保存point_inverse与原库完成计数，随后Work.atomic末检查失败仍可见该点结果；不会补造扩展区间或lower完成。
所有prepared行组成p.model之后才开始完整非叶pass。该开始位置预算拒绝会保留model／rows／leaf／lower，但complete_models_attempted仍0。
原Gap已局部返回而外层atomic检查失败时，GapWork.public_returns=1、gap_result和last_atomic.completed保留，gap_outer_completed仍false；本公共入口没有返回成功。
最终Result先写p.provisional，再通过Trace最终检查，之后才置p.returned。该次晚取消保留完整provisional与thin实际账。
本层只捕获并保存原异常对象与其traceback，随后裸raise；原Work/GapWork的secondary继续保留。没有新I/O cleanup可覆盖primary。
调用方必须保存Progress及Work，才能取得全部成功/失败的原始中间量；返回对象不是自带磁盘持久化、认证或全局防回滚承诺。

## 9. 普通测试与逻辑分组

tests/test_two_pass.py有9个普通方法：8次新公共evaluate（3正常、5预声明失败）和1次仅检查完整rhs非法上端的私有helper调用。没有旧94重跑、数值oracle、有限差分或新增大资格框架。
失败方法分别核非法名义行在leaf前拒绝、完整P*开始前预算中止、点逆局部返回后的外层取消、Gap局部返回后的外层取消、最终provisional之后取消。
解析锚沿已冻结94的小图：两个叶0/−1，counts=(1,1)，TV半径1/4，最坏分子(2,6)/8；paid零保留。现有界给新P*第二gradient坐标>2/3，总Gap的全域上界封顶为0。
普通方法和所有预定计数详见ORDINARY_TEST_PLAN_V1_ZH.md；这些均是源码计划而非实际测量。
7个生产模块共533行，分为合同／准备／调度／导出279行，与lower／model／Gap254行；普通测试208行。各人工逻辑组均<500行，没有压缩成密集语句掩盖规模。
完整94作为精确history/basis保留。新实际import roots不加入94自身production根，不会隐式运行其旧ordinary8。
本包不更新任何Git ref；新的源码/测试需ROOT独审，所有真实执行与完整原件收取仍由Runtime唯一安排。
