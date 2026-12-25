# at-control9 限定独审及两边际降维定理

## 结论与审阅状态

本轮未见固定原件正常路径上的确定数学或源码阻断。九个完整控制表确可按两组三点边际缩减，但结论是固定旧费用语义下的终端路径/输出 law 等价，不是根控制表身份的双射，也不是已执行物理过程或一般递归 NDU 等价。

当前九个纯目录相对 mean600 的四硬门仅列4通过，且列4原样不动、无新收益。相对 initial_baseline 的列0–5通过不能升级为相对 mean600 的可行改善。“纯目录只有列4可行”也不能推成“任意混合只有列4可行”；混合后继仍须独立求解和精确验收。

本审未调用 evaluateAtCatalog、verifyAtCatalogByLeafPair、模型、fixture、exp/log、H、宿主或 Git ref。执行过的仅 Git 文本读取、原件 base64 传输解码/SHA、JSON 字段及已保存整数恒等式核对。不是新目录计算或新 LP。

## 1. 精确范围与原件

审阅交付 index b367cc1e0f86a9f503a40962f4969c902efbb0c7，3093 B，SHA256 82c8fc6effbf829eede6941ffb4ff1dd96eaff79710e4c1b2474c991f6de3b8b；MF ca6dd01fc4511e9c3e36a837bc39f17ce00b9873。十 payload 1490865 B，含第一次失败及第二次完整结果，均完整读取并与 MF/index 相接。

另完整阅读三个原 scorer 源：canonical_reward_math.py、canonical_reward_fold.py、canonical_reward_compare.py。连同 index/MF，共15个源码/元数据/结果对象1529088 B首末全文SHA相同。

15份已发表base64分片全部解码并核分片/整件SHA，得到：
- REWARD_RESULT.json，4313955 B，a363004fbe84ad26d1fbc66f29ee4d7626fda76cd562b6c59a8eaecbcc3bdc49；
- LAW_mean600_P0.json，1221057 B，035762e6d6c03b52392d9f96acbf61636e7913bac566241e9b5690b043379e40；
- LAW_mean600_P1.json，1221388 B，dcdd8c0f86038cea532205b93961588110cc09ac82ac4c72a9dbc6042c82dbc8。
总计6756400原始解码字节；原 exp 外包的成立继承 Root 已接受的 canonical reward，不新计算 exp，也不重跑原 pixel scorer。传输读入与字段核验不冒充新的生成执行。

原输入仅两条已观察训练 context：index0/ID1059/label0，index1/ID205/label2。标签只用于 reward，不进入模式选择。完整身份及本审检查见 READ_IDENTITIES.json。

## 2. 完整 terminal law 的两边际定理

令 E/O/I 分别为 Emit、original_at、continue_I。表 (a,b) 在 j<5 用a，在 j>=5 用b。固定context、初始token i、refined token j，原到达 at 前的联合质量为
  B_ij = p0(i) * a0(T|i) * pt(j|i)。
它不依赖所选整表。原具体 at/i/j 有 (nE,0,nI)，nE+nI=Q，Q=2^52。不能把不同 i 的原 at 比例仅按 j 合并。

模式的终止动作概率为：
  E: (1,0)，O: (nE/Q,nI/Q)，I: (0,1)。
这只改该真实 at 的 Emit/I law。T/TI 对的总质量恒为 B_ij；STOP/I/IT 原120叶完全不变。每条完整路径最多访问低桶或高桶之一，访问 at 后直接到 T 或 TI 终叶，不再遇另一桶。

把终端原子包括原完整路线、i/j、token、64字图像和固定 payoff/原线性费用。记这些原子上的测度为 P_x^{ab}，则
  P_x^{ab} = P_x^{OO} + (P_x^{aO}-P_x^{OO}) + (P_x^{Ob}-P_x^{OO})。  (A)
证明：非T/TI叶两增量都为0；低桶叶不受b影响，故右式退化为P_x^{aO}；高桶对称。各原子穷尽320叶，所以是完整终端测度恒等式，不只是几个期望恰好相等。

对固定根混合 w_ab>=0、sum w=1，且根coin条件独立于该context未来未揭示的环境/内部票，定义
  alpha_a=sum_b w_ab，beta_b=sum_a w_ab。
(A)给
  P_x^w=P_x^{OO}+sum_a alpha_a(P_x^{aO}-P_x^{OO})
                       +sum_b beta_b(P_x^{Ob}-P_x^{OO})。  (B)
因此终端law只依赖两个三点边际。反向，任意alpha,beta属于三点simplex，乘积w_ab=alpha_a beta_b实现这对边际。两个context必须使用同一预定w/边际，不能在评价后按context另选一对参数。

这不是w的唯一恢复：不同相关结构可有相同边际。根所选整表ID本身的联合law、未访问桶的反事实动作、coin信息的揭示结构均未被(B)保留；若一般递归driver消费这些信息，不能由终端law相同推递归utility相同。若一个新流程可能先后访问两桶、reset后再次选择，或前缀受表影响，(A)也不再自动成立。

本审对18份已保存law逐原子核验
  N_ab(k)+N_OO(k)=N_aO(k)+N_Ob(k)
共5760次，全部相等；640个OO叶分子与原mean law同字，2160个非T叶不变，18次质量和均为2^208。没有调用作者的两个候选函数。

## 3. 四变量与同 μ 门

可用 x=(alpha_E,alpha_I,beta_E,beta_I)>=0，
  alpha_O=1-alpha_E-alpha_I>=0，
  beta_O=1-beta_E-beta_I>=0。
原mean即x=0。四方向分别是列1−4、7−4、3−4、5−4；列编号为3*low+high，模式顺序E/O/I。

固定每叶函数f（pixel、negative-quality、rawMAC或exp(-5R)）对(B)取期望，得到
  E_x^w f-E_x^{OO} f = d_x^T x。
这要求同一叶的输出、收益、费用保持固定；不是把每列CE取线性平均。固定terminal entropic M可线性，J=-log(M)/5只由正M作单调变换。

两个context、epsilon=1/512的同μ顶点是
  (513/1024,511/1024)，(511/1024,513/1024)。
每条约束均先算 candidate−mean，再以同一个顶点加权；不能先对两端各取worst再相减。源码 evaluate_at_catalog.js:123–151 明确使用比较对象，130行固定顶点，147行只收moment/negative_quality/pixel/normalized_MAC四项，另列raw门。

后继四变量完整约束数为16：非负4、两桶simplex2、四指标乘两顶点8、独立rawMAC两顶点2。C(16,4)=1820个四行集合只是有限基候选数量；退化、奇异、重复行、完整可行性、目标界和dual均仍需另行核验，本目录未执行这项LP。

每个边际相对O的精确系数若有上下包络，因x>=0，A_upper x<=0为保守可行条件，真实可行必有A_lower x<=0。这里符号方向依赖x非负；不可对带任意符号的变量照搬。原自差严格0可以避免相同列区间宽度伪造违约。

## 4. moment 相关性与区间方向

evaluate_at_catalog.js:118–122在每个context内对同一完整指数参数合并带符号整数质量差。该context的argument_denominator固定，故以numerator作组键合法。正系数乘[L,U]、负系数乘[U,L]，相同参数外包取非空交集；O/O系数严格0，得到精确[0,0]。

后继若跨context共同合组，必须比较完整有理argument或同时包括denominator，不能仅凭两个分子字符串相同。当前实现先逐context得到外包，再由非负同μ权重求和，方向正确。当前输出各列最终160格floor/ceil端点本身不必满足(A)的逐字线性恒等；真正线性的是精确终端测度及未取整期望。后继应从质量差/原argument构造，或保留已证明的系数外包，不能把取整端点当精确目标系数。

123–151行的moment ratio分母严格正；在每个同μ上包围M_new/M_ref，再取两个顶点上的最大值。固定正分母的线性分式在这条μ线段的极值由端点覆盖。零新log的gain界
  (1-r_upper)/5 <= inf_mu DeltaCE <= (1-r_lower)/(5 r_lower)
方向成立。它仍不是独立两个最坏CE之差。

## 5. 相对 mean 与相对 baseline 不能混用

RESULT.json已保存：
- 相对initial_baseline，纯列0–5四门及raw门通过，6–8被MAC拒绝。
- 相对mean600，九个纯列只有列4通过全部四门及raw门；其所有增量精确0，strict_same_mu_NDU_gain=false。
- 列0 Emit/Emit相对mean的moment支持上端约-0.0000343737446191458333；
  但negative-quality支持严格正，约1.0121132605736406e-13；
  pixel支持严格正，约1.7408921617322193e-6。
这些正号来自保存精确分子，不根据展示小数/容差判定。源码、文档和结果没有将初始baseline通过冒称相对mean可行。

本审只核保存目录，未据纯顶点结果求解任意混合、未预言混合收益、未改变fixed modes/context。mean-feasible=[4]只描述九个纯目录，不能当成整个凸包的不可改进证书。

## 6. 费用与实际实现边界

原路径线性MAC分别6080/9568/14496/11296/14496；at forward已算、已收费。所有T/TI变化仅在已计算at后；expected rawMAC差为4928*DeltaPr(TI)，与原pair核一致。旧图像及scorer字值仍是已保存mean叶的原值。

(B)保留的是这一明确counterfactual_fixed_linear_MAC profile。selector、coin、装载/驻留、decoder、非线性算子定价和total physical均未闭合。原max14496只证明已计线性算子部分，不是完整物理预算。

具体边界反例：若新增整表费用c_ab=1{a=b}，w_EE=w_II=1/2与w_EI=w_IE=1/2有相同两边际，但新增费用期望分别1与0。因此不能把未知整表选择/驻留费塞入(B)还宣称完整费用等价。若费用进入R，相应exp payoff也改变，旧moment列不能原样使用。

同样，连续/有理边际在数学上可由root整表抽签实现，不等于已实现uint32/Q52 ticket分布。确定性E/I override允许另一分支零质量，是新显式控制law，并非原reserve-one函数对原softmax的原样输出。物理接线必须保持已付at forward、合法票/零质量行为、原字级输出和完整费用；当前new_selected_path_executed=false保持准确。

## 7. 失败及工作账

第一次尝试first_error=work_cap:gcd_steps，达到300000，只有17个完整comparison入结果，但第18次比较已开始预约。原失败结果703400 B完整保留。第二次仅将cap改为400000，一处字符串/一行patch可精确重构，其他源码字节不变。

本审核两个结果的全部9列、18law、17比较前缀完全一致；11个work字段的两次合计与WORK_AND_LIMITS一致。成功记录为309084 gcd步骤、221472 integer_checks、2710有理规范化；不抹掉第一次失败成本。

这些是命名工作记录，不是机器指令、完整CPU时间或峰值内存证明。verify_leaf_pair.js只对已绑定固定原件作有限检查，没有与主核相同的公开任意输入gcd/位宽准入合同，不能扩为通用外部API的预算资格。本次未执行它；本审独立字段恒等式记录另列，不与作者工作向量混账。

## 8. 接续条件

可继续编写四变量保存数据LP并独立核原mean相关系数、全部16行/dual/误差外包。实际控制则另需同一mean真实前缀中的override接点、完整票语义、选中输出和新增费用证据。当前结论限定两已见训练context及固定叶payoff，不推P1078/C512、外域、encoder充分性、动态反复重选或一般递归NDU最优。

独审未要求修改冻结目录；剩余实施前提不能以未知=0补齐。
