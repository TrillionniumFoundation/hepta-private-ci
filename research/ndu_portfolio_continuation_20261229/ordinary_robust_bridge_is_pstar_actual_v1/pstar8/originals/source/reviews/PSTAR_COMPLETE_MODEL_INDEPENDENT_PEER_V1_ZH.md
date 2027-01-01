# 完整 P* 同点重估：独立源码与接口审阅 V1

审阅者：restart_ledger；被审新增生产与普通测试作者：general_ndu_solver。
结论：PASS_SOURCE_WITH_EXECUTION_SCOPE；本次未发现必须修改项。
此接受绑定下述94件不可变源码，不是8组测试已通过或自然模型已执行。
本次0 AST、import、BUILD、候选、参考、求根、模型、测试、provider及Git ref写入。

## 1. 对象和审阅范围

完整包 ecbd5b3151a34c374cdd38ce893bcb6fad8e880b：
859269B，SHA256 7516a874cd3955a305007e634ef2350dcd4d6ccbff2f757e1f91a7d7c48f27c2。
map 0e63517d350241d49906ac37e7bed612968a91f7：
53603B，SHA256 e128411025f0acc071c53e1ed547223628bb3eb6ffee838395c3a32657c4f574。
freeze 267ce93df8a96bca5358a85868efc90ff26b988a；
runtime generation bb1f5c62da85bd0731124aaf20474dfd2ddf28e9749f7530319d7c3d5c546b27。

全文独审新增4生产312行、tests185行、METHOD80行、PLAN60行：
contract e569054d6f15bcc65ebd25720847e4c5511c04a0；
model ae0e96d51d4fcc2150ffde487ddfc9711b9d6dd2；
evaluation 2c3eb926b61eb953ba079c7a56364bd58bca5ed7；
init e509cba7254b3e55d97097af02947d11d3fc8b06；
tests 054d6bc3e4549fea6a70f5b7caca2c3844307aba；
METHOD d695a956534ffeb929407566d72656b9b859ac6e；
PLAN 36ce7f239837b000515fab49e21175dda8e4b9a9。
并全文读取直接复用的Trace、Work、Gap contract/kernel/work/bridge、
TV104完整行转换/准入/求值、rectangular lower/extrema、叶及原DAG准入/backup/arithmetic、
P256 interval/elementary、ROOT完整选行内部误差推论。
原TV104接口部分由本审阅者先前编写，本次只核其被调用关系与精确身份，不将其重标为独立作者审查。

## 2. 完整模型与同一点

本次入口内实际调用原baseline，未接受caller供应的Bound或行替换Boolean。
assemble索引的行集合必须与原全部TVChance节点精确一致，拒绝重复/缺行。
每条prepared law必须是原名义类型，source是原law对象，原P256结果绑定该prepared对象。
scope/counts/N/A/B/C与原行全部不变；child_ids保持原ordered children；
完整分子与保存的scaled_numerators相等。原未约分半径的整行重标度由既有extrema桥保留。

非TV节点直接保留原对象；dataclasses.replace仅替换nodes。
同一binding/weights/eta/fees对象及相同gamma/paid_mask在第二次原完整求值前再核。
新完整消费者重新执行全图准入、每条TV行enclose，全部完成后才调用原叶与backup。
旧32位Chance准入、TV104全行归一/TV成员关系、完整零概率轴和fee门均未放宽。
scope的model_id是已声明模型家族；两个具体完整概率模型仍由完整Problem与Evaluation.source区别。
对象身份和字符串并不认证数据、真实物理模型或可预测性。

## 3. 值、梯度与两个最小值

P*所有行在当前点选择后冻结；第二次evaluation重新计算全部叶、节点和同一点有号梯度。
没有将旧P0的梯度配给新P*的值，也没有对离散选行步骤求导。
第二个Gap仅用新完整evaluation的根上端点和对应paid坐标梯度；L、scope、epsilon、
payoff_range与paid weights复用同一次baseline的原GapInput。

points[0]/points[1]分别保留完整Evaluation、Gap与局部工作记录。
inner_selected_index最小化各自U_i−L；gap_selected_index最小化各自min(0,U_i+S_i)−L；
并列选原模型。value_upper与gap_upper始终来自后一个索引。
两个索引可以不同；调用方须按gap_selected_index取完整支持平面，不能混合两个模型。
原Gap拒绝U_i<L，不用截断成0掩盖不一致。

数学有效性条件是：固定图、报告/叶、paid face、费用和与w无关的矩形行集合。
对每个完整可行P_i，凹性给R(v)≤J_i(v)≤J_i(w)+g_i(w)·(v−w)；
原有号区间支持函数向外包围g_i的全部顶点方向，故两有效全域上界取最小仍有效。
跨行耦合目标、改变策略/报告/encoder后的目标不能自动沿用此界。

## 4. 内部误差与非等深图

ROOT推论eea441a86f03e2f5c1233da395645000f6849a62的同一行备份满足
C=(1+rho−lambda)^−1<1的sup-norm Lipschitz界，且在0≤beta M≤1下逐孩子单调。
令叶δ为原叶区间宽，内部δ为该次lower保存inverse区间宽；
D_leaf=δ_leaf，D_v=δ_v+C max_child D_child，则0≤J*_v−L_v≤D_v。
完整P*可行给L_root≤R_root≤J*_root，从而
0≤U*−L_root≤D_root+width(I*)。这里所有P256端点须除S=2^256。

新lower_enclosures实际保存与lower_nodes逐项相等的lo及同一原件hi；
叶值在[-1,0]，原[-9,0]交盒不改变这些叶端点。
本版不执行D递推，也不把固定P256称为任意精度完成保证。
共享节点按同一拓扑值复用，零质量孩子不删除，非等深路径不补虚构步长。
即使P*对下端点精确最坏，也未证明其返回U*总是小于旧U0；源码保留两者。

## 5. 有限位宽与共享工作

原输入位宽与P256/Gap所有门保持。新Fraction比较前检查两个操作数均≤2048位，
交叉积≤4096位。以D=S·den(epsilon)·prod den(w_i)作共同分母，
K≤4、epsilon≤512位、各w≤128位给保守D≤1281位；
规范Gap坐标分子≤1285位，足以落在新比较门内。没有静默舍入。

所有旧核与本层使用同一个原Work实例和绝对deadline，不new/reset外层Work，
也不清零P256全局计数器。第二个GapWork在外层128单位预留之后才创建，
期限为原deadline与构造时刻+5秒的较小者；每个局部checkpoint仍检查外层Work。

手工逐调用相加：assemble收费4N+41R+8E_TV+9；
除baseline与额外完整P0 evaluator外，本层成功路径新增
579+12N+43R+8E_TV+16k，其中包含新Gap128与配对账256。
它被4096+64N+32E控制；总计划上界156118384大于原100000000硬帽。
因此大合法图可能在原预算门中止，文稿已明确没有全域完成承诺。
reservation不是CPU/物理费用；库观察值、attempt、return和外层完成计数不能互换。

## 6. 错误与局部成功的原件

Trace.step在post-check之前存last_value；Trace.atomic回调成功即存result/completed，
之后原Work才执行库观察和末期限检查。
baseline、新完整model、各替换行、重估Progress/Evaluation均先进入本层Progress。
新GapWork及其provisional、trace、primary/secondary由原对象保留。

局部Gap final hook失败：provisional可能存在，public_returns仍0。
局部Gap返回而外层atomic末检查失败：gap_result、public_returns=1、
last_atomic.completed=True仍在，gap_outer_completed和组合returned不伪造成功。
最终组合Result先写p.provisional，再经最后Trace.check，之后才设returned。
新层捕获并原样抛出首个BaseException，保存同一异常对象和traceback；未引入清理替换首错。
原Work.secondary只保存其既有类型摘要，局部Gap.secondary仍是原对象；本版没有扩大其承诺。
全新Progress门失败在进入该Progress之前拒绝，不能据此承诺保存未获准的caller容器。

## 7. 普通测试静态审阅

8方法包含3正常路线、5固定失败点；没有另写runner、oracle或候选求根。
默认行把坏叶概率1/2改到3/4，完整分子为(2,6)/8。
两个RHS分离≥63/256，h'≤33/32，根分离≥21/88；
指向第二模型的支持方向使两完整Gap的全域value_upper均封顶0。
故内部误差选P*而总Gap稳定选P0的断言有解析区分，不靠试跑挑选。

共享节点/非等深/原零质量轴案例保存所有行；固定行案例R=0仍完整重估并核稳定并列。
失败案分别覆盖新P0预留前、第一新叶后、新Gap final hook、局部返回后的外层检查、
组合provisional后的末检查。它们是可信Work子类的声明故障注入，不是实测系统故障。
源码分支账独立核得：8入口attempt，预期3return；完整P0 15/14；
leaf29、backup/inverse25、phi41、moments57、TV extrema8、行转换23；
Gap14attempt/13return，52×14=728局部完成操作，1484checkpoint attempts/1483completed。
以上仅是预定路径计数；若运行未达到断言或算法未返回，必须原样报告失败。
本审阅没有执行这些测试，也没有测量其耗时或保证原普通监督时限内通过。

## 8. 完整身份与范围结论

独立重算94件UTF8字节/SHA256/行数；94 map、92 freeze、37 runtime manifest均匹配。
37 runtime条目按声明compact JSON重算generation命中。
94件对应93个不同Git blob均直接读回且与包中全文相同。
原75件由其完整父包逐项比较text/bytes/SHA/Git均不变。
4个add-only patch共9个hunk均重建新增原文；原45包中的16路径澄清亦逐字/身份对上，
没有追改旧75历史origin。详细metadata另附。

接受仅是新增完整模型接线及有限普通测试的源码层结论。
global_policy_gap、coupled_target_gap、cross_paid_set_gap、calibration_coverage、
physical_cost、representation_error保持None，execution_permission保持DENY_ALL。
真正条件律覆盖、自然paired producer、外层权重优化、真实费用和执行许可仍未由本包闭合。
