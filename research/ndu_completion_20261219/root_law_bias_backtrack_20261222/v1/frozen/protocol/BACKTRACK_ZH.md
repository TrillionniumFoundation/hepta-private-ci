# 有限回溯候选协议：SOURCE ONLY，训练域限定，候选冻结版

## 冻结范围

只消费已保存的三 seed 梯度、half_reference_guard 精确 LP 证书和原 STEP600 模型／512 个训练输入。本阶段没有重求梯度、重解 LP、运行模型或读取新 USPS 结果。root 审阅、发布身份核验后才允许唯一科学 dispatch。原55件源码、原科学结果和 Native V3 均只读。
原梯度来自4608次 reverse API；新评价不重复这些导数不意味着方法不使用 BP。上游、新评价与字节准备费用分开报告。

## 唯一方向与实际字值

只用 half_reference_guard；不试选 weak、其他 beta 或步格。seed 固定7103、8207、9301；beta=2^-20，t_k=2^-k，k=0..7。
d_LP 是原精确 half_reference_guard 方向。d_ref 严格取原 LP RESULT.seeds[].diagnostics.reference.direction：它本身已经是 r*h/||h||inf；不换成裸h或原旧候选F64偏移，也不再归一化。新方向 d_beta=(1-beta)d_LP+beta*d_ref。m_i=(g_i·d_ref)/2，i=1,2，使用原精确 margin，不加容差或降低门槛。
每个候选从同一 original_bias_hex 出发，以精确 Fraction(b)+t_k*d_beta 一次舍入到 binary64；不能先把方向转float再乘加。若实际偏移越过 t_k/16，该坐标最多一次 nextafter 朝原b内向修正；仍越界即资格失败。不累计编辑、不增加格点、不改beta、不搜索邻近字值。
记录全部字值、实际 s_k=b_new-b、e_k=s_k-t_k*d_beta、nextafter次数、三项有理方向积、实际margin及相对LP预测损失。实际核验 ||s_k||inf<=t_k/16、g1·s_k>=t_k*m1、g2·s_k>=t_k*m2、g0·s_k>0。失败槽位 qualification_rejected，不执行端点。
原9301未混合t=1 stored_declared_margin_feasible=false及约8.47686e-24亏欠原样保留。混合是新方法；新F64方向不声称LP精确最优。24点字值证书已完整读取并绑定原件：三 seed 均8点，实际guard、正根方向积与半径全通过；原9301失败原样保留。证书发布 f4b5c2e5de83f23187669dd801e367bc67ea59e5；完整 interior RESULT SHA256 de5661c3022446d35a8bf503a167c884cf426fe1db49849f6da058e241332c47。这里只是字值资格，全部端点仍未评价。证书缺失／身份不符禁止科学启动。

## 必要数学边界

两个精确方向满足半径且 g_i·d_ref=2m_i、m_i>0 时，混合满足半径，理想guard余量为
t_k*((1-beta)*(g_i·d_LP-m_i)+beta*m_i)>0。
实际字值仍逐项精确核验，不能用理想式代替。对 V_LP=g0·d_LP，实际相对LP预测损失恰为
t_k*beta*(V_LP-g0·d_ref)-g0·e_k。
完整记录其有理数值与符号。sum_j|g_ij*e_kj|<=t_k*beta*m_i仅为保守充分检查；判定使用真实半空间余量。
g0是已保存连续参考程序的导数，不是整数q+梯度。离散编译、F64舍入和区间判断不能从光滑线搜索定理获得八步必成功保证。

## 实际接受与有限状态

每次端点评价复用原512行、baseline/candidate两个完整q+端点、10个路径见证、全部数组／trace和 root mixture 汇总。四个接受门预先冻结：
1. 实际 root net CE 改善区间下界严格>0；
2. 精确 mean quality 差>=0；
3. 精确 mean pixel error 差<=0；
4. 同一实际 root net CE 改善下界>=(g0·s_k)/4。
第四项是以参考方向预测为尺度的实际Armijo筛选，不是q+梯度定理。区间下界与有理数右端用整数交叉乘法比较，不加F64容差。
按k主序、seed次序执行，已接受seed跳过后续步。每seed只选首个完整通过四门且角色复原／证据关闭成功的候选。八槽均资格拒绝或完成实际评价但未通过，才可标all_rejected。
完整保留每次尝试、负行、CE未决行。异常、超时、IO上限、身份不符或复原失败立即停止run，标failed_incomplete，不以“拒绝该步”继续。未完成／未运行槽位保持未决；不能称八步全拒绝。production_adopted=false和real_holdout_qualified=false固定。

## 原算子、角色、预算

保留原 endpoint_row、endpoint_metrics、RootAcceptance、BiasEdit、weight_witness、bridge_io；每个试验保存16组完整ARRAY/TRACE。不删节点、逐路数组、负样本或失败原件以声称完整证据仍成立。
每个候选独立从baseline建立BiasEdit，仅改image_refiner输出bias；其他参数/buffer、输入顺序、teacher、actor及风险参数沿原绑定。原每路径finally复原及最后全模型身份复核不变；证据可靠关闭后才允许下一候选。
科学前持久化有限候选表及最大工作预算。每试验10 witness +1024 endpoint；endpoint Dense=393216、forward MAC=661946368，witness Dense=82、MAC=111872。最多24完整试验，完整最大数见BUDGETS.json。预留与实际forward/MAC/CPU分开，新reverse API=0，上游4608次不隐去。
复用原science限额：child1200s、owner1320s、final1490s、H1500s，CPU200%、内存2GiB、总产物1GiB（sink留8MiB收尾）、单文件128MiB、单行16MiB、单stream原文128MiB、数组载荷64MiB，初始空闲2GiB／保留128MiB。原owner进程组、descendant回收及绝对时钟保留。
24是逻辑上限，不承诺原资源内全部执行完。旧三seed单候选产物371.7MB、science CPU约220.7s，不能据此保证八倍试验装入1GiB／1200s。保留原cap与全证据；资源不足failed_incomplete，不涨cap、不删旧试验、不自动补dispatch。

## 分段交付

A：协议、数学边界、原55件身份／复制证明、最大预算。
B：精确门、候选证书消费、有限状态、原算子调用及复原源码。
C：父collector原件重读/work refold、可变尝试库存、纯离线边界资格及每组<500行diff。
独立目录，不重放H16069，不修改原freeze。

## 实现与离线资格边界

固定方向先通过两个标准库字节消费者独立重构并逐字核对。新边界资格计划44个用例，包含真实保存字值、整数交叉乘法门、第一接受顺序、全部拒绝、未决停止、复原和持久化门；其合成接受值不代表任何实际模型成功。原科学／十例图资格均不重跑。父collector完整逐行证据重折叠尚须唯一真实运行后的原件完成；本次不能提前宣称运行端点、owner或全量新产物闭合。
每个实际试验在任何模型调用前，以原Output.json的flush、fsync、close写RESERVATION.json；gzip控制事件同时记录顺序。预留失败即停止，不能进入物理调用。每个完整试验41件产物，根层8件；父collector依实际完整试验数检查精确库存、全量负行、512行均值、root CE区间、四门、2069次角色拷贝、所有stream关闭和原1GiB总预算。
相对LP损失字段明确区分：LP_prediction_loss=t*V_LP-g0·s；relative_LP_prediction_loss=(t*V_LP-g0·s)/(t*V_LP)。后者分母严格正。理论最优性只由原精确LP证书提供；混合F64候选不宣称最优或必成功。
Search.fail只接受首个非空结构化失败，None不能清除失败门；任何未决错误使全部最终选择保持provisional，不会变成all_rejected。原55件实现按历史文件保留，新 science entry 为backtrack_prototype；旧qualification entry保留作历史兼容，本轮不调用。训练标签/teacher只用于离线评分，无新USPS结果依赖、无生产部署。
