# 固定七例终端 NDU：SOURCE_ONLY 有限检查合同

## 1. 状态、目标与来源

本包只准备首次运行。没有导入或调用候选、没有模型/训练/优化器重放、没有 H/CI/native 派发。已有独立同行对候选/参考/harness/owner及准备脚本前版的 AST-only 记录；本包不以该局部记录代替最终六源完整 AST。PREPARE_SOURCE_ONLY.py 的唯一用途是完整逐文件字节核验、六份 Python 的 AST 解析、当前解释器 whole pin 与新物理冻结。准备成功不等于七例运行通过。

目标明确是 global_terminal_precommitment：
J(P)=mu-beta*delta*(sqrt(1+variance/delta)-1)。
它不是当前主干逐槽递归 H36 目标，不代表真实 encoder/law/费用已获准入。
固定 rho=(eta,lambda) 的 G 与 J 的 gap、外网格界来自已审全文理论。普通 Bellman 限完整声明的、按观察历史拼接闭合且逐路径可行的纯历史策略类。共享参数 NN 仅可能被放松，期望预算不能偷换成这棵普通树。

候选原件 finite_terminal_control.py 保持 V3：
Git e794f2888901e088dd6d03d7b705d2129dd5a4b9，
17505 B，SHA256 9e7061985d7877b0fcbe4c476b379992276378b1a6d0162bbe4581a14f9eb044。
原 V1/V2 与此前独审留在 83d0beb5715d625455e981097979f99ec03f42c0；理论 V1/V2/diff 完整包为 485bf8226910a9249c2ea50a37e30f2a169c66ce。
本包不得被用来覆盖这些历史或重复旧实验。

## 2. 唯一固定菜单

所有分数均从 FIXED_INPUTS.json 的既约十进制整数对读取；没有 float。
原节点按完整历史展开，每非根只有一个父边。全局树有 7 节点、5 终端、6 边；A 的 S 也拆成两个相同 payoff 的不同历史终端，保持共同三叶样本语义。根 Observe 以一半进入 A，一半进入 B=0；A 的 S 给 -1/-1，R 给 -2/0，条件概率 2/5、3/5。全局潜在三叶概率 1/5、3/10、1/2。

| ID | 支持与参数 | 网格 | 固定结果要求 |
| --- | --- | --- | --- |
| G_COARSE | beta=1/2, delta=4, [-2,0], Rlambda=9/8 | 17 x 3 = 51 | R；maxG=-377/680；mesh=1/512 |
| G_REFINED | 同一全局树/目标 | 33 x 5 = 165 | R；mesh=1/2048；maxG 不小于 coarse，不要求严格增加 |
| A_CONDITIONAL | A 条件两策略，beta/delta/box 同上 | 17 x 3 = 51 | S；maxG=-1；mesh=1/512 |
| RANDOM_FEE | S净值-1；R净值0/-2各半 | 17 x 3 = 51 | S；maxG=-1；mesh=1/512 |
| BETA_ZERO | 同一全局树，beta=0 | 2 x 2 = 4 | R；maxG=-2/5；mesh=0 |
| EXPECTED_BUDGET | 原全局树，仅 policy_scope=expected_budget | 不进入网格 | 精确 ValueError: ordinary Bellman requires all pathwise history policies |
| LATE_GRID_BITS | 单终端0，beta=1/2,delta=1,box[0,0] | 1 x 129 计划 | 先完整1点，第二点 add 返回267位 Fraction 后精确 fraction bit cap 拒绝 |

晚拒绝定义 n=2^126-1，lambda_upper=(n+1)/n，lambda_intervals=128，a=128n。
第二点 lambda=(a+1)/a，失败操作为 lambda+1/lambda。完整 raw returned_value 必须等于 (a+1)/a+a/(a+1)，两 operands、当前 Fraction、267 最大位数及第一个 G=0 完整点均保留。它没有被替换成额外新用例。

严格计数：7 次 solve 进入，5 返回，2 精确拒绝；成功网格322点，晚拒绝再完整1点，故323完成/324进入。早拒绝没有 grid_points/root_calls。case 输入和 caller journal 在调用之前挂报告；返回后先挂 result，后做断言。

## 3. 独立方法及平方根计数

参考模块不导入候选。每成功例首先从预声明两个整策略原子 law 独立算总质量、均值、原始二阶矩和中心方差；二者相等才继续。每个网格用整策略的聚合二阶矩直接求 G，独立于候选逐终端 Bellman 递推。S 在 reference 中先列，只有严格大于才换 R，因此平局与原 action 顺序一致。

每点保留原 eta/lambda、两个完整 aggregate 计算和选中策略，再断言与候选 node_values/choices/constant/root_G 一致。参考只有 322 个成功网格点；候选晚拒绝原前缀单独核，不再调用求解器。

候选每成功例调用一次 isqrt：共5次，其 radicands 为 29/25、29/25、1、1、29/25。
独立参考仅调用两次 isqrt，输入31/25与17/16，均为64 fractional bits。合计7次实际返回标记、4个不同输入。inspect_root 只验证已保存 k 的整数平方不等式和端点，不调用 isqrt。输入/返回分别先留存，不能把 unique 输入数写成实际调用数。

期望检查记录由固定源码静态相加为1781条；运行仍原样返回所有实际 checks，并要求全部 passed。这个静态预期不代替真实返回，也不新增任何候选调用。

## 4. 精确关联检查

独立 roots 与已核候选 root 共同包围：
- 条件 R 比 S 的差上界严格小于 -1/50；
- 根 R 比 S 的差下界严格大于 1/250；
- 固定 eta=-2/5、lambda=27/25，A 的 R-S 为13/540，根为13/1080；
- 期望预算例 (cost,Y)=(0,-1),(1,0)，预算1/2，唯一可行 pure 是前者，半半随机混合用原 root-S law 并严格改善；这说明普通逐路径树门不能覆盖 expected budget；
- 随机费用0/1各半、gross0的真实净值 J 包围与 root-S 相同；把随机费用换成平均费用得到 -1/2，会丢失风险项；
- refined 二阶网格误差恰是 coarse 的四分之一；允许选中 G 与 coarse 相同。

支持框与 lambda 域必须是候选实际 admit 已验证的域：[1,64] 且 Rlambda^2 >= 1+D^2/(4delta)。有限网格 upper 仅用于完整声明树，不是任意真实系统的全局保证。

## 5. 生命周期与接受

一次物理标识 ndu-terminal-precommitment7-282018-r399-v1；
实际目录 /home/agent/ndu-terminal-precommitment7-282018-r399-v1 必须不存在，owner 自己 create-only 创建，不能覆写/重试。
三份模块依次从刚核过的 bytes compile/exec：finite_terminal_control、finite_terminal_reference、qualify_terminal_control。运行来源四件还包括 RUN_OWNER.py。没有从工作目录隐式导入替代源码。

输入/冻结/解释器：完整 before；每个实际 runtime 与输入另核 use；独立 finally 全量 after。源码加输入+freeze+解释器共7个 before/after角色，use为3模块+输入共4个角色。物理解释器由准备脚本实读 whole pin，未写假设当前机器仍是旧 pin。没有把 AST 当数学运行。

有限接受必须同时满足：3模块进入/返回；1 task进入/返回；上述全部计数与 checks；无首错/次错/信号；完整 before/use/after相同；RESULT和FINISH durable；真实进程 exit0；外层 exec 完整 stdout/stderr及终态。RESULT 写着 PASS 不能单独接受：后续 FINISH/stdout/信号错误仍要真实非零退出。
stdout写错另尝试 create-only EXIT_FAILURE.json 保完整原异常；该保存若也失败，stderr仅发带完整长度/SHA与完整性声明的有界预览。不会把预览宣称完整异常文档。

case校验异常在刷新计数前锁存；refresh 失败只能作为次错，不能取代原异常。原始 source-only checkpoint 和两处同行修订 diff 均保留。

## 6. 执行边界

当前交付没有真实七例 RESULT。Root 必须先运行精确 PREPARE_REQUEST.json，读取其 PREPARE_RESULT/RUN_FREEZE/EXECUTION_REQUEST，再唯一执行冻结请求。本包没有自动派发循环，不启动 H、模型、native 或其它工具。源准备拒绝要保留，不用另一个 key 掩盖；实际失败也不改断言自动重跑。
