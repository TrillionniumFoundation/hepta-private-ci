# 8 个 ordinary tests 的固定源码计划 V1
状态：仅源码；没有执行 fixture、evaluate、原 Gap、inverse、测试或参考。测试是本增量的普通 unittest 入口，不是新资格框架。
## 1. 入口与根
文件 tests/test_refinement.py，类 RefinementTests，8 个 test 方法。原 42/75/Gap 旧测试不会由该入口调用。
必须按原文件部署下列四个 import roots，且不得把 basis 文档目录当额外可执行入口：
1. science_repo
2. basis/rectangular_tv_gap_source_v1/science_repo
3. basis/rectangular_tv_gap_source_v1/basis/rectangular_tv_joint_bounded_source_v1/science_repo
4. basis/rectangular_tv_gap_source_v1/basis/approximate_inner_gap_source_v1/science_repo
可由 Runtime 的既有 ordinary unittest launcher 单次运行本文件；本作者未运行，也未新建 launcher/运输。
setUpClass 固定一个不超过300秒的共同绝对期限；每个案例拥有新的原 Work，reservation limit仍100000000。每次原 Gap 另受原5秒局部帽，未放宽。
## 2. 三个固定模型形状
所有成功/失败输入都源于同一显式小族：K=2、一个模态、标签(x,y)、冻结两个报告(1,0)和(0,1)、w=(1,0)、gamma=0、eta=(1)、paid_mask=3。
paid 模型b虽然当前权重为0，仍保留，既未免费删掉，也未改变 paid face。完整两个叶观察分别为x和y，归一化 Brier 值精确为0与−1，梯度分别(0,0)与(−1,1)。
默认图是两个叶加一个 TVChance：counts=(1,1),N=2,A=1,B=4,C=8，初始 numerators=(4,4)，每个非叶固定费1/64。
共享/非等深图加一个根，其 children=(2,0)、counts=(2,0)、numerators=(8,0)，同N/A/B/C。原零概率第二项完整保存；孩子0也是此前内部节点的孩子。
固定行变体保持三个节点，把唯一 TVChance 改为原 Chance((0,1),(1/2,1/2))，rows绑定为空；仍实际整图重估，不能因没有 TV 行跳过。
## 3. 固定八个方法与真正触发位置
| 方法 | 预期主路径与判别性 |
|---|---|
| test_real_reestimation_keeps_different_selections_separate | 默认图返回；完整 P* 分子应为(2,6)，内部误差选新模型，封顶后的总 Gap 并列选原模型；新梯度必须来自新整图 |
| test_all_rows_shared_node_zero_axis_and_unequal_depth | 两个完整 TV 行都替换，节点2/3源关系和原叶对象保留；非等深共享节点与零初始概率轴不删除 |
| test_fixed_only_graph_is_wholly_reestimated_and_ties_keep_original | R=0仍重估所有叶/backup；两完整值与梯度区间相同，两个选择均稳定返回0 |
| test_budget_before_new_P0_keeps_complete_baseline_and_model | Work.take在refine_complete_P0预留前缩到当前units；BudgetStop；baseline和完整model已留，新P0公共attempt仍0 |
| test_budget_during_new_P0_keeps_leaf_prefix | 额外P0第一次leaf完成后、其下一次原区间intersect预留处BudgetStop；保留第一叶、完整baseline和同一primary |
| test_new_Gap_final_hook_retains_new_complete_model | 新Gap所有52个逻辑操作完成后，在final hook抛固定RuntimeError；P*已完整求值，Gap provisional在，public_returns=0 |
| test_outer_after_new_Gap_retains_returned_pair | 新Gap已返回并记录，原外层atomic末check抛固定RuntimeError；local public_returns=1且last_atomic.completed=True，组合没有成功返回 |
| test_composite_final_retains_both_pairs | 新组合Result写入provisional后的最后Trace.check抛固定RuntimeError；两完整模型对保留，p.returned仍false |
这些是可信测试 Work 子类的预声明故障注入；不是声称实际发生了CPU超时、系统清理错误、provider失败或自然数据失败。
## 4. 解析锚与足够大的区分量
默认图将较差叶的概率从 p=1/2 移到 p*=3/4。完整TV半径为1/4，故(2,6)/8是按值排序后的精确最坏完整行；此结论不调用候选CDF作为独立证明。
对应 RHS 为 −p−beta(sqrt(1+p(1−p))−1)−1/64。原rho<1/32、beta<1/8，且h'在[1+rho−lambda,1+rho]内。
两个RHS相差至少63/256，因此真实根分离至少(63/256)/(33/32)=21/88；新P*根严格小于旧P0根。测试要求返回区间足够分辨该有界解析分离。
在这些dyadic输入上叶与概率的P256区间为点；均值/二阶矩精确，sqrt端点宽至多1个P256单位，RHS宽至多2单位。若原inverse返回，其每端点inverse宽最多2^-160，因此根区间宽不超过2*2^-160+2*2^-256，远小于21/88。
风险对较差叶的tilt质量 r_bad>=p；h'<=33/32。因此沿 paid simplex 指向第二模型的真方向导数至少64p/33。
又有根 u>=−p−1/32，所以 u+该方向导数>31p/33−1/32>0。向外 value/gradient 支持界保持正，原 Gap 对两个模型的 value_upper 都封顶为0。
两者用同一 L，故总 gap完全并列并稳定选原模型；新 U 更小所以内部误差选新模型，明确得到(inner_selected_index,gap_selected_index)=(1,0)。
梯度分离也有粗解析界：旧较差叶梯度系数<=17/32，新系数>=8/11；有限区间检查必须能分辨，不能把新值配旧梯度。
测试不保证原inverse对任意合法形状完成，也不通过新求根/浮点试算挑选锚。若本次有限算法未能返回，或区间不能证明上述分离，ordinary执行须如实失败并保留状态。
## 5. 纸面调用账
下表只表示源码若按预声明路径走到相应触发点的计数，不是实际测量。每方法一次新evaluate，总计8；无hidden setup求值。
| 方法序号 | baseline returns | extra P0 attempt/return | 原leaf returns总数 | inverse/backup总数 | TV row enclose总数 | TV extrema | Gap attempt/return |
|---|---:|---:|---:|---:|---:|---:|---:|
| 1 | 1 | 1/1 | 4 | 3 | 3 | 1 | 2/2 |
| 2 | 1 | 1/1 | 4 | 6 | 6 | 2 | 2/2 |
| 3 | 1 | 1/1 | 4 | 3 | 0 | 0 | 2/2 |
| 4 | 1 | 0/0 | 2 | 2 | 2 | 1 | 1/1 |
| 5 | 1 | 1/0 | 3 | 2 | 3 | 1 | 1/1 |
| 6 | 1 | 1/1 | 4 | 3 | 3 | 1 | 2/1 |
| 7 | 1 | 1/1 | 4 | 3 | 3 | 1 | 2/2 |
| 8 | 1 | 1/1 | 4 | 3 | 3 | 1 | 2/2 |
新evaluate：8 attempt、3 return、5预期失败；baseline75：8/8；原完整P0总数：15 attempt、14 return，其中额外7/6；leaf29 return。
原backup/inverse共25，分为初始完整P0的9、lower的9和重估P*的7；phi共41、moments共57；TV extrema8，TV104行转换23。
Gap共14 attempt、13 return，全部K=2。每次原核52 completed operations，合728；每次106 checkpoint attempts，合1484，只有预声明final hook一次未完成，故checkpoint completed1483。
第二个Gap外层atomic返回4次：三个正常组合和最后组合check失败案例；外层atomic末失败案例仍保留local成功，但不计atomic return。
以上计数均保留原库库级计数的独立语义，h_evaluations/cosh/log/isqrt的实际值须由原Work观察，未预填或伪装成精确CPU成本。
## 6. 普通断言与可观测失败
正常断言检查完整source/fees/weights对象绑定、全部row集合、两成对记录、两个独立最小值、128+128两次Gap预留、实际reserved不超本次planned。
保留 lower 原端点并检查其lo恰为原lower_nodes；不在测试内重算D递推，不调用新独立oracle，也不把额外数学证明当实际结果。
新测试不读取媒体、不调用模型或native、不复跑旧ordinary，不变更任何科学参数与固定资源帽。启动、外层监督、完整原件收取由Runtime的既有框架另行绑定。
