# 两遍入口 ordinary9 固定源码计划 V1

状态：SOURCE_ONLY。没有实例化fixture、导入候选、调用根／参考／模型／测试。这里固定的是源码测试计划，不是执行结果或新的资格runner。

## 1. 精确入口与依赖根

入口 tests/test_two_pass.py；类 TwoPassTests；9个test方法，仅该文件的unittest入口。
四个import roots相对本包根如下：
1. science_repo
2. basis/rectangular_tv_p0_refinement_source_v1/basis/rectangular_tv_gap_source_v1/science_repo
3. basis/rectangular_tv_p0_refinement_source_v1/basis/rectangular_tv_gap_source_v1/basis/rectangular_tv_joint_bounded_source_v1/science_repo
4. basis/rectangular_tv_p0_refinement_source_v1/basis/rectangular_tv_gap_source_v1/basis/approximate_inner_gap_source_v1/science_repo

完整94只作为精确依赖／历史，不加入其自身science_repo或tests到测试发现路径。不得通过unfiltered discovery重跑原42/75/94普通方法。
setUpClass预先固定一个至多300秒的共同绝对deadline；每个方法用新的原Work，limit100000000；原Gap内部仍为5秒和128操作。运输外层资源由Runtime现有ordinary框架另行绑定，不以这个源码期限保证墙钟返回。

## 2. 固定输入与解析锚

默认族逐字沿94的小模型：K=2，单模态、标签(x,y)、两个完整报告(1,0)/(0,1)，w=(1,0)，gamma=0，eta=(1)，paid_mask=3。
两个叶观察x/y，故归一Brier值恰为0/−1，gradient为(0,0)/(−1,1)。第二模型虽当前权重0，已经付费，必须保留。
默认图2叶+1 TVChance：counts=(1,1)、N=2、A=1、B=4、C=8，原分子(4,4)，fee=1/64；精确最坏行为(2,6)/8。
共享变体增加root(children=(2,0),counts=(2,0),原分子=(8,0))；共2个TV行、非等深、共享孩子和原零质量边。
固定变体只把唯一TV行替为Chance((0,1),(1/2,1/2))；完整输入其它项保持，R=0仍有完整非叶计算。
沿94已冻结解析界，默认P*的较差叶tilt质量≥3/4、h'≤33/32，第二gradient真坐标≥8/11；ordinary用宽裕的2/3门。原有界向外数值若无法证明，须如实失败，不靠先跑选锚。
又有u≥−p−1/32及simplex方向≥64p/33，因此u+方向>0，原Gap的value_upper封顶为0。没有声称新Gap优于旧两模型最小Gap。
新的私有helper案例仅送rhs[-1,+1]个P256整数单位、C=1；完整rhs上端非法，必须在任何point inverse进入前拒绝。它不构成一次原根求值。

## 3. 固定九个方法

| 序号 | 精确方法名 | 预声明结果 |
|---|---|---|
| 1 | test_single_complete_model_retains_paid_zero_and_shared_leaves | 正常；两叶各一次，选中(2,6)/8，单P*值/梯度/Gap成对 |
| 2 | test_shared_node_zero_axis_and_unequal_depth_keep_all_rows | 正常；全部两行冻结、共享/零轴/非等深均保留 |
| 3 | test_fixed_only_graph_still_evaluates_one_complete_model | 正常；R=0不虚构TV调用，仍算一次完整模型 |
| 4 | test_illegal_nominal_row_is_rejected_before_any_leaf | 仅原分子改(8,0)；OUTSIDE_DECLARED_TV_BALL，转换和leaf均未开始 |
| 5 | test_budget_before_complete_pass_keeps_all_selected_rows | 在two_pass_complete_model_begin预留前耗尽；model和lower在，完整模型attempt=0 |
| 6 | test_late_point_cancel_keeps_the_returned_point_and_library_work | 原点逆已返回，外层atomic末check抛固定RuntimeError；point原件和库观察在 |
| 7 | test_outer_gap_cancel_keeps_a_complete_returned_gap | Gap局部已返回，外层atomic末check失败；public_returns=1、组合未返回 |
| 8 | test_composite_final_cancel_keeps_the_complete_provisional_result | 本包provisional已完成后末check失败；完整pair与thin实际账仍在 |
| 9 | test_invalid_full_rhs_upper_precedes_every_point_inverse_call | 私有helper仅域门调用一次；FULL_RHS_DOMAIN，point reservation=0 |

故障均为可信普通测试Work子类的预声明注入，不冒称真实CPU超时、provider失效或已观测系统错误。
没有额外前置candidate调用或旧94比较求值器；9方法中的公共evaluate只有8次，私有helper拒绝1次。

## 4. 纸面调用账与成功预算

| 序号 | leaf returns | nominal row attempts/returns | selected row returns | TV extrema | point raw returns | full backups | Gap local returns |
|---|---:|---:|---:|---:|---:|---:|---:|
| 1 | 2 | 1/1 | 1 | 1 | 1 | 1 | 1 |
| 2 | 2 | 2/2 | 2 | 2 | 2 | 2 | 1 |
| 3 | 2 | 0/0 | 0 | 0 | 1 | 1 | 1 |
| 4 | 0 | 1/0 | 0 | 0 | 0 | 0 | 0 |
| 5 | 2 | 1/1 | 1 | 1 | 1 | 0 | 0 |
| 6 | 2 | 1/1 | 1 | 1 | 1 | 0 | 0 |
| 7 | 2 | 1/1 | 1 | 1 | 1 | 1 | 1 |
| 8 | 2 | 1/1 | 1 | 1 | 1 | 1 | 1 |
| 9 | 0 | 0/0 | 0 | 0 | 0 | 0 | 0 |

公共evaluate：8 attempts、3返回、5预期拒绝／中止；私有完整rhs门：1次拒绝、0 inverse。
原leaf14 returns；名义行8 attempts/7 returns，所选行7/7；TV24 extrema7/7。两类成功行合14行、28个原P256概率转换。
原e.inverse共14次进入：8点逆与6完整逆；point raw均已返回，但序号6外层取消，所以lower wrapper完成7次、全局inverse_calls完成13次。
完整backup6，lower_phi8；全局phi20、moments26。h/cosh/log/isqrt实际计数由Work记录，未预填。
原Gap5 attempts/5局部returns；其K均为2，52操作/106checkpoint，合260操作/530checkpoint按计划均完成。外层Gap atomic返回4次，序号7保留局部成功但外层未返回。
默认成功源计划上界467348，shared上界774392，fixed上界462392。正常薄层恰数分别890、969、830；final失败案例的provisional也留下890。所有数字是手工源码路径推导，不是测量。
语义上所有计划都保留closed-box、相同完整模型、同一点／费用／paid face和明确绑定的本次调用顺序；没有推断真实自然校准或物理收费。

## 5. 原件和执行范围

成功断言同时核源对象、完整P*、原名义行、每个paid坐标、有号gradient与GapInput、薄层恰数、原全预算上界及未知字段。
失败断言核真实首拒码或预声明注入异常、已完成prefix、local-vs-outer返回状态。无需额外参考、有限差分、模型数据或训练。
共同deadline与原Work可能在计划外真实到期；那时ordinary应如实失败，由Runtime保存原异常和外层原件，不重跑补通过。
本包只提供普通源码入口；实际环境、单次运行、stdout/stderr和源身份保全由Runtime既有框架安排，作者科学调用仍0。
