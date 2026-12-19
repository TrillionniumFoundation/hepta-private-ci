# HIA grid64 greedy：实际合同与未执行候选

## 状态与来源

按实际 hia_describe / hia_read 原文编写227行primitive v8 assembly，仅两个i64输入、一个i64返回；无数组/buffer/owner/文件/网络/随机/浮点。
源码只Git create_blob并原字回读，没有调用assembly parser、candidate、verify、VM、native、emit、adopt或进程工具。当前ready=false，不是HIA验收结果。
catalog固定61325aadc2fa6740c84037227c9410f5e299267d908cfbbd0be6b05eedfbfbf8，请求backend hia-backend-v1；实际profile为hepta.hia.program.direct-linux-x86_64.v1，SysV AMD64 LP64 scalar entries，Linux x86_64。
已完整读grammar166行、Core831行、opcode catalog、backend profile、target、lowering、examples。其完整原字/SHA/Git列PLAN；没有假定别的host具有native资格。
grammar/Core第一次只读为unknown，沿同一原请求正常观察后取得完整正文；只将完整结果作来源。validation/workload另两次只读尚未返回正文，未记为读完或据此准备可派发工作负载。

## 接口与算法

h_encoded低48bit为4个12bit h_i+1024，d_encoded低44bit为4个11bit d_i。两输入非负、未用高bit零、h字段≤2048、d字段≤1024；否则在求解前返回-1。负输入先整体拒绝，后续有符号右移只作用于非负值。
合法输出四个7bit counts占低28bit，加gap_int<<28；count各≤64、和64，gap≤2^20，结果非负且<2^49。gap=2^20合法，不能误标48bit。
目标固定F(q)=Σ(h_i q_i+d_i√q_i)，q_i=k_i/64；m4、N64、p24、h∈[-1024,1024]、d∈[0,1024]。这不接动态预算、encoder或一般NDU参数来源，不赋owner/producer权限。
记B=2^24、S=2^30、l_k=floor√(k·2^48)，u_k=l_k+1_{l_k²<k·2^48}。
前沿L_i=h_i B+8d_i(l_{k_i+1}−u_{k_i})，U_i=h_i B+8d_i(u_{k_i+1}−l_{k_i})；k=0时根0/1精确，L=U=(h+8d)B。
每轮按index0,1,2,3用严格大于比较L，得最大L/并列最小index。δ=max(0,max_{j≠winner}(U_j−L_winner))，显式把winner项排除，64轮累加。
每通道状态保h,d,k、sqrt(k+1)上下端点、前沿L/U。获分后旧缓存正好是新k的根，仅该通道需要下一个根；其他通道状态原样传递。
前63轮各调用一次root_floor28，最后一轮直接打包，不计算未使用前沿。因此本结构63次开方、1764个二分迭代；这不是实测CPU/VMticks。
独立参考worker8e77dc638c587c9398879c599ec8af1e4d21a80b及peer af5e1932eca934333c082d134a369a6b8faf57a3已完整静审；实际结果仍空。之后须逐16原数组核全部counts、gap、packed值，并另核packed非法输入；粗值区间或gap上界不能替代逐项同一性。

## 整数范围与二分

root_floor28初始low=0/high=2^28，保持low²≤n<high²。n≤64·2^48=2^54，初始严格包含根；mid=floor((low+high)/2)，按mid²≤n更新一端。
初宽2^28，恰28次折半后宽1，返回floor根。mid<2^28、mid²<2^56、low+high<2^29；除数恒2，没有零除或i64最小值/−1。
返回根≤2^27；仅非平方加1，perfect square不扩错端点。两root区间各宽≤1，U−L≤16d≤2^14。
保守根差绝对值≤2^27，8d≤8192，加|h|B≤2^34，故前沿绝对值<2^41；前沿相减绝对值<2^42，checked中间值均在i64。
max-L保证每轮δ≤最大前沿宽≤2^14，64轮gap≤2^20。各count及循环计数有界，输出gaplane≤2^48、countslane<2^28。
实际int.shl.checked只检查shift位数，左移会截掉溢出高位；这里另证radicand≤2^54、count/gap lanes均安全、shift在[0,63]，不能靠checked名称冒称数值溢出检查。

## 源码映射与真实语言接口

| 源块 | 实际作用 | 状态/条件 |
|---|---|---|
| root_entry/root_loop/root_body/root_done | 私有floor根二分 | 4显式参数，28轮；只返回low |
| start/unpack | 两packed输入的外层/逐字段拒绝 | 高bit、符号、lane范围，invalid返回-1 |
| initialize | 解码h−1024、初始四条精确前沿 | root0/1固定，无开方调用 |
| round | 全4前沿max-L、排除winner的δ、计数加一 | 30状态参数，最后轮直接finish |
| refresh | 仅选赢家h/d/k/旧next-root，求新next-root并更新L/U | 31参数，唯一内部call |
| finish/invalid | 打包返回/拒绝返回 | 单i64结果 |

schema明确hepta.hia.program.v8，exports仅allocate_grid64，root_floor28内部。effects(trap)覆盖checked算术及callee；入口block参数逐字重复signature，其他SSA名字在函数内独立。
实际grammar无注释、表达式求值、自动rename/隐式cast；候选只使用已读backend列表存在的const、checked整数算术/移位、bit/bool/compare/select/call与branch/jump/ret。
作者文本统计2函数、11blocks、197operations、11terminators；列表最多31项、最长行316B、源码12067B，均在已读前端静态大小上限内。这不是parser/VM已认可。
实际backend max_stack_frame_bytes65536尚未形成此候选frame报告；没有动态buffer不代表加载器/解释器零内存。
target允许64MiB至4GiB只是profile范围，不是本次申请/分配或可自行提高的预算。后续host/内存/CPU/wall/VM步数约束均须ROOT另绑定。
signed循环v8源码不自动继承旧acyclic unsigned native-refinement或静态tick证明。源码手证终止不等于整个工具/OS的资源证明，backend原文universal_backend_refinement_proved=false保留。

## ROOT 决定的后续次序

1. 独立全文静审候选及冻结参考；任何修订保原件与精确delta，不将作者手证当HIA实际receipt。
2. ROOT按实际工具inputSchema绑定artifact/validation/workload/cost/profile和明确有限资源；未齐时ready=false。
3. 正常Core admission与encoding check分别取真实原件；本包不调用它们，也不准备绕过contract的主机脚本。
4. 对冻结参考的真实输入/结果逐项比VM输出，再独立比native结果、错误与成本；缺native执行不能写native通过。
5. 仅此固定d≥0有限网格的优化/误差资格，不推出一般g、STOP/horizon、神经全局最优、自然收益或全模态生产闭环。

所有文件仅Git原字保全；尚无HIA artifact/candidate、canonical Core、workload执行、native映射或host资格。未修改catalog/profile/原算法/旧结果/branch/ref。
