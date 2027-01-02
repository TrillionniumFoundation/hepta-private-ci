# 同一信息集有限策略集的直接全局 NDU 包络

状态：SOURCE_ONLY；未导入、AST或执行本后继。原完全观测核、信息集准入与原七项资格不变。
本方法不复制目标函数或根算法，只调用已冻结 finite_terminal_control.objective_band。

## 1. 问题与策略范围

固定原 Problem、转移概率、终端收益、beta>=0、delta>0、共同支持和同一已接纳信息分区。
每一信息类内动作label集相同，同一类选择相同label；原准入已检查不重复访问和声明的perfect recall。
设类集合为I，合法纯策略集Pi=product_{i in I} A_i，P=|Pi|<=256。
全局是这个已声明的完整有限Pi，不是仅沿某次实际轨迹遇到的动作，也不是不同信息权限的所有节点独立选择。

原列举按类首次出现顺序、各类排序label遍历；每个笛卡尔元素恰对应一个纯计划。
节点动作数组可排列不同，映射按label，因此不会把同一整数下标误作同一动作。
未到达的类仍属于完整计划；不同计划可能诱导同一law，不影响覆盖或下述max。
无分支的树时空笛卡尔积恰有一个计划，同一论证成立。

声明信息分区不验证真实传感器可见性、物理动作完备性、费用结算或输入law的来源。
原payoff_scope=declared_net_terminal是输入语义要求，不能据字符串声称实际支付费用已进入数据。

## 2. 逐策略接入原核

对pi∈Pi，原induced_law在同一树与同一Arithmetic上给出完整原子、mu_pi、second_pi、v_pi。
随后调用原objective_band(mu_pi,v_pi,tree,Arithmetic)；不调用旧solve、Bellman或contact。
令J_pi=mu_pi-beta*delta*(sqrt(1+v_pi/delta)-1)。

原64位根封闭给l_pi<=J_pi<=u_pi。beta>=0、delta>0保证由根上端构造J下端、根下端构造J上端方向正确。
每个interval、root band与原整数平方见证均保留；checked分数256位、根整数384位以及250000次受检算术门完全沿用原核。
如果任一计算触发拒绝，则没有本轮完整结果，不把已经枚举的前缀上界说成Pi上界。

## 3. 完整包络与返回策略

只有P个策略都完成后，取
L=max_pi l_pi，U=max_pi u_pi，
pi_hat为最早取得最大l_pi的完整计划。
于是
L <= J(pi_hat) <= max_{pi∈Pi}J(pi) <= U，
0 <= max J-J(pi_hat) <= U-L。
返回global_lower=L、global_upper=U、selected_global_gap_upper=U-L，并返回每个策略的J/root区间。
value_kind明确为selected_J_lower；value不是未经舍入误差界的“精确J”。
有多个下界同值时首项选择只是确定性的tie规则，不宣称唯一真最优。

每个根区间宽至多2^-64，所以u_pi-l_pi<=beta*delta*2^-64。
若k取得最大u_k，则U<=l_k+beta*delta*2^-64<=L+beta*delta*2^-64。
因此正常完整返回还满足U-L<=beta*delta*2^-64；不需要额外网格、连续光滑性或beta*D<=1。
beta=0或精确根可使个别区间退化；实现仍按同一原核计根，不隐藏调用。
此误差是有限声明问题的数值包络，不是统计误差、总体泛化误差或模型误差。

## 4. 与原moment/center的关系

moment和center仍在同一Pi上用原实现计算同样的精确目标。
global_ndu通过新显式入口加入，不把moment("global_ndu")当作有效旧目标。
构造器只新增显式max_root_calls，默认0；旧moment/center调用不需要根预算。
journal schema升级为v2并新增计数，但原算法、输入树和已完成旧实际均不改写。

所有入口使用同一个Arithmetic对象，切换journal scope只换留存位置，不重置operations或maximum_bits。
同一对象的calls_started、policy_evaluations_started也跨入口累积。
新方法直接求Pi的全局NDU，无须先接旧contact consumer，更没有生成伪造的node_values。

## 5. 根预算与失败的含义

每次global_ndu在计算任一新law前，同时要求
已开始策略数+P<=max_policy_evaluations，
已开始root slot数+P<=max_root_calls，
并满足原call cap。
root slot在调用objective_band前消耗；若尚未进入原根便失败，该slot也不退回。
原objective_band固定最多一次square_root_band，因此
实际原根进入数 <= root_slots_started <= max_root_calls。
original_root_calls_entered按原root记录数计，original_isqrt_returns按确有returned_isqrt字段计；
objective_band_returns单独计整个目标封闭的正常返回，不混成一个成功计数。

max_root_calls只适用于这个oracle受控入口；绕开接口自行调用公开Arithmetic/原核不属于本合同。
serial/non-reentrant约束继续；调用者不得在运行中修改journal、计划或计数。
没有新增锁、外部回调或并发安全宣称。

预算不足时先保ATTEMPTED请求及所需总数，再FAILED并抛原InformationWorkLimit；
不进入新策略、不消耗新root、不清空旧完整结果。
算术/位宽中途失败时保原law/当前policy/目标/根见证前缀；
整个oracle进入FAILED，不得重置同一对象后续跑或把partial prefix提升为全局结论。

## 6. 新增四项有限回归的辨别力

只测试新入口及共享预算，未调用原七项qualify：
1. HIDDEN_COMPLETE_GLOBAL_NDU：两个隐状态共享动作label，P=2；
   两个law都是Bernoulli(1/2)，真J=3/4-sqrt(5)/8，首策略区间全局gap=2^-66。
2. VISIBLE_COMPLETE_GLOBAL_NDU：同一7节点树，两个状态可分别选择，P=4；
   选择state0:a、state1:b得到确定收益1，J区间=[1,1]，全局gap=0。
3. SHARED_PREFIX_ROOT_BUDGET_REFUSAL：先mean_max，再global_ndu；同一Arithmetic与Pi。
   第三次global_ndu的策略工作量仍足够，但root quota不足，必须在枚举前拒绝并保持前两返回。
4. SHARED_PREFIX_POLICY_WORK_REFUSAL：先global_ndu，再mean_max；
   根预算仍有余量，但共享策略工作量不足，必须保留新NDU返回后拒绝旧moment入口。

两个预算例不是重复诊断同一门：一个区分新增根门，一个证明旧策略工作门跨新旧入口继续累计。
预定4构造、7请求、5返回、2拒绝、12个策略law、10原目标/根返回；
独立reference为12次直接矩与10次根/目标。它们目前全是预定计数，不是运行成绩。

## 7. 接回随机策略与实际生产的边界

如既有纯化命题的独立策略随机种子、每个条件纯计划可行、有限history/perfect-recall语义都成立，
随机历史策略的最优值可用相同纯计划最大值控制；本后继不把该既有命题重复算新贡献。
期望预算耦合、非独立外生噪声、隐藏信息权限不符或随机计划不可条件化为合法纯计划时，不能套用。
同输出空间的数值融合动作必须先真实出现在动作/终端law中，不可把随机路由概率解释成融合权重。
任何生产启用仍需真实owner/currentness、完整terminal/paid-cost与统计来源；本次全部保持未认证。
