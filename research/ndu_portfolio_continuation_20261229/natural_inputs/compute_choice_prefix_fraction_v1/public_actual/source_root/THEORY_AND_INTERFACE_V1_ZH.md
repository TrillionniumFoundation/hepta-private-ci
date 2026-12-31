# Copy 计划的计算选择组件 V1：逐路径界、真实付费观察与适用范围

状态 SOURCE_ONLY。没有导入候选、计算候选结果、读取当前媒体/未来、运行 Torch/native/根、训练或 Git。旧十五计划、四个实际负结果、Storage V1/V2 及其资格一字不改。

## 1. 两个经济动作与现有事务的区别

本组件明确两个预声明动作：fixed_direct_copy4 直接采用合法 copy_video4；prefix_bounds_then_one_native 读取已付费训练库、做精确逐路径判界，只有不能唯一选定时继续一次 native。后者成功结束有 analytic_direct 与 one_native 两种结果。模式必须在真实成员身份中绑定，不能在已准入后改成另一个免费动作。

当前最小组件复用 Storage V2 的四成员第一规划 pending：setup 一票已经提交，controller+decision 两票真实 pending，used_operations=3。因此其两种动作都支付 1,000,000 固定决策费+300,000 owner fee；继续求解再支付实际 W。判界、验证、bank读取、hash和持久化属于这项固定费声明的 host 工作，实际耗时另记；固定价格不是零 CPU，也不是所有工作单位等于 native W。

这不是原三成员 direct 路线。原路线 setup=1,100,000，末槽少一次 decision stop。不得把本组件 no-native 分支重标签为旧 direct，亦不得借共同1300000费用把旧路线从全控制比较中删掉。ROOT 已要求下一独立版本在真正三成员 setup pending 内做付费选择；本次只封存可共享的不等式核心及四成员桥接组件，不为它增加完整模型实验。

## 2. 固定数学对象

原八个 generation 槽和一个 setup 外逆不变。固定 binary64 profile=(1,.02,.005,.1,4,1/32)，S=10^10。精确转成 Fraction 后检查 beta*M≤1、rho>lambda≥0、R≤(rho−lambda)M。令
h(u)=(1+rho)u+lambda logcosh(u)，g=h^{-1}，
d=1/(1+rho+lambda)，C=1/(1+rho−lambda)。
在全实数 g 严格增加且 d≤g'≤C；在合法盒 [-M,0]，终端风险映射
Phi(Y)=E[Y]−beta(sqrt(1+Var(Y))−1)
逐坐标单调，偏导和为1。这里不把根唯一性当作风险单调性证明。

对同一 paired support 的两个 copy 前缀 k<l，令真实向下量化终端差为
D_omega=(floor(SY_l(omega))−floor(SY_k(omega)))/S，
delta_L=min D，delta_U=max D。
因每项loss∈[0,1]，0≤delta_L≤delta_U。沿两个终端向量之间的盒内线段积分 Phi 的非负偏导，得到
delta_L≤Phi(Y_l)-Phi(Y_k)≤delta_U。
这避免把可能跨出负盒的独立常数平移当成合法中间随机向量。

设八个实际 CU 费用差 a_i=r_i(l)−r_i(k)，a_i^+=max(a_i,0)，a_i^-=max(-a_i,0)。终端替换后逐槽替换费用，所有中间费仍在[0,R]，闭盒保持。于是
L=d^8 delta_L+sum d^(i+1)a_i^-−sum C^(i+1)a_i^+，
U=C^8 delta_U+sum C^(i+1)a_i^-−sum d^(i+1)a_i^+，
且 L≤V_l−V_k≤U。
interval_proof.py 只实现这两个精确有理式，不调用 sqrt、log、逆或事后数值根。调用方必须另证同原子coupling、合法盒和真实费用差；此函数不是执行授权。

只有 L>0 才删 k，只有 U<0 才删 l。端点等于0保留 tie，不改变原有 first-lower tie 语义。严格边组成有限无环支配关系；代码显式拒绝环并为每个被删计划保存通向保留者的路径。再结合已审 learned/absent→同k copy 的严格支配，全十五最大生成值等于保留copy集合最大值。所有替换须由同一个真实 storage/预算范围证明可行。

## 3. 为什么不能预先宣布五变一

若四个新增帧的loss全为1，各前缀终端完全相同而新增费用为正，copy_video0最优。若loss全为0，每次新增前缀终端增加1/8；d^8>3/4且最大相邻费用增量14,467,520/S<3/32，故copy_video4严格更优。二者均处于原固定偏好/合法范围。

支持包含全0与全1两种paired原子时，各增量的最小值为0而最大值为正，保守区间一般不能删除任何一项。减少 native 分组或减少候选数量本身不证明实际 W、host耗时或全 setup 效用改善。本版本未读取真实 bank 求出幸存者，也没有给现四请求预告五变一。

## 4. 不偷换信息或数值证据

原 EmpiricalCellEstimator 只用固定train bank并排除当前capture，image是cell均值点预测，copy使用已知过去目标。video四维保持同capture联合支持，不把跨capture边际方差说成真实X条件风险。真实条件误差、独立统计置信、失败continuation价值仍为null。

prefix_bounds.py 只从这个原名义 CellLaw 的完整paired向量和原 catalog 导出量化tick及界；记录law generation、bank、capture集合、terminal ticks摘要、每项费用差与全部支配边。不能用当前future、输出评分或旧postseal Decimal根替代这些在线已有量。

唯一幸存者可直接选定，但没有求出的绝对生成区间、完整setup值均为null；量化模型的选择regret为0，未量化模型加一侧1/S。多个幸存者只调用原真实runner一次，完整保存实际输入/输出/validation后复用原parse_group/select_values。未求解项只用解析覆盖，绝不伪造GroupValue或把另一请求receipt当新调用。

## 5. 真实scope与失败

pending_context.py 调 Storage V2.prove_for_joint；读取实际四成员完整Binding、epoch/revision、snapshot/outbox、真实pending整批与180个prefix retained表。重新生成的表与proof必须逐字一致，不接受caller预测bytes。query里的owner anchor采用实际pending后的controller/decision frontier，另外两成员仍是已提交frontier。past回调发生在这一步之后，原SHA和features均核对。

OneShotChoicePlanner 必须是未来新付费成员实际持有的同一对象，planner_identity一致。source/objective/policy再检查，单次attempt在任何bank/native工作前锁定；原始失败poison，不退款、不创建fallback、不重新调用runner。native runner调用、实际Popen attempt/started/completed、真实W分别记录，W未取得时null。finally取证失败不得覆盖原异常。

组件本身不完成、不退回任何owner票据。外层真正 JointForward.execute 必须完成成功commit或fail_batch。返回物永远DENY_ALL；没有新paid成员/dispatch/schema接线，旧CopySession会在planner归属门前被拒绝，不能把本组件当已部署控制器。

## 6. 停止定理的完整条件律范围

compute-choice V2定理需要当前信息可测 L_b、U_c 和费用下界，覆盖计算动作整个允许终态条件律，包括成功、失败及允许的后续计算，且U_c-f_min≤L_b。一次成功区间、只在当前未来样本上的事件、或统计样本被筛选后事件都不能取代该覆盖。

本组件只证明固定经验模型上成功计划的生成支配。目前没有冻结失败终态utility或其全条件律，故明确 optimal_stopping_claim=False。它选择不做native时，不将该算法决定写成完整随机计算控制最优停止定理。未来如要该结论，必须为失败、继续/重启以及信息更新另给覆盖，不得把未知失败值置0。

## 7. 存储与计算边界

新value_json≤65536、完整storage_proof_json≤16384，分别持久，authority与完整任务来源保留。Storage V2的结构界已经容纳这两个独立字符串；不能额外把它们放到未计量的controller字段中。

固定binary64下d和C的分母均小于2^61。所有比较分母可共同界为 S*D_d^8*D_C^8<2^1010；终端/费范围给分子同阶且小于2^1024，故1024-bit Fraction输出门有数学依据。F64 losses及最多21个样本均值有明确1075/1080-bit输入界。保存大小实际仍须检查，超限失败保留；本组件未做新value整体字段长度majorant，也没有完成未来三成员controller的retained证明。不得仅凭writer cap声称后者可行。

所有hash、metadata、owner反复读回、CodeType来源门、Fraction循环和序列化都纳入host墙钟。native W只计原native工作。当前未运行资格、未观察任何新的W/bytes/耗时或收益。

## 8. 已完成和下一实际接线

已写：精确差值核心、全十五支配覆盖、新任务/价格对象、真实四成员pending查询、单次planner、显式未知值和一次native流程、20项纯有理资格源。未写：新的付费成员/执行admission/三成员scope/完整恢复与模型资格。

三成员版本应复用 interval_proof.py 数学函数，另编三个真实成员的setup前驱和实际pending检查；controller承载计划与证明，决策在setup已准入但未commit时完成。新费用从1100000+W起步，generation不含不存在的decision stop。必须新Query/新catalog映射，不能塞进旧PaidQuery的used=3，也不能把Storage V2四成员通过称为三成员通过。
