# 固定 gate law 15 项 v2：源码、资源与执行合同

状态：SOURCE_ONLY_UNRUN。原14项完整包9f08d63d15a75da0902a3b444fd0bf6cd0138058保留，标记SUPERSEDED_UNRUN，从未执行；本v2只尾追加G9，不改变原14项任何输入或期待。原 gate_vertex_law.py 128 行及 allocation_control.py 233 行逐字保留。本包不运行 Torch、模型、风险平方根、H逆、参数搜索、采样、provider；不重播 allocation20、geometry13 或其他已有实际菜单。Root全文审阅冻结源码后，才可单次启动本包owner。

## 1. 固定目标与接口

只验声明精确有理的五维gate盒，坐标顺序(w,a0,b0,a1,b1)。同一state、allocation x、target binding下，原模块返回：
raw q_g=sum(lambda_v q_v)，Z_g=sum(lambda_v Z_v)，
p_g=sum(lambda_v Z_v/Z_g * p_v)。
原MASKS顺序为00,10,01,11。预算1丢弃11后归一，零质量合法事件仍保留。此模块没有计算F或H，也不声明Torch sigmoid/softmax/log门等价。

所有八个target binding标识与当前完整continuation/setup语义保持；它们是输入身份字段，不是外部strict band或实际参数的证明。本固定菜单不提供任何NDU值、H带、机器合法见证或实际模型数据。

调用方fresh journal在每项开始前创建，原模块全部base/角点/内层journal和结果保留。强制STOP只报告不得continue，不能当作已计算STOP价值。

## 2. 原14项逐字保留及尾追加G9

| ID | 目的 | 角点 | 内层started/completed |
|---|---|---:|---:|
| G0_FULL5_BUDGET2 | 五维全盒、非对称内部gate、原四事件 | 32 | 33/33 |
| G1_CONDITIONAL_REWEIGHT | 预算1两角点，lambda=(1/2,1/2)变alpha=(4/7,3/7) | 2 | 3/3 |
| G2_FULL5_BUDGET1 | 同G0参数、完整32角点预算条件law | 32 | 33/33 |
| G3_ALL_AXES_DEGENERATE | 五轴全退化、唯一角点 | 1 | 2/2 |
| G4_PARTIAL_DEGENERACY | 两image rate轴退化，其余三轴保留 | 8 | 9/9 |
| G5_CLOSED_ZERO_BOUNDARY | x=0、gate全下端，零lambda角点仍保留 | 32 | 33/33 |
| G6_CLOSED_ONE_BOUNDARY | x=1、gate全上端，原序零概率仍保留 | 32 | 33/33 |
| G7_FORCED_BUDGET_STOP | (1,1,0,1)合法预算终态 | 0 | 1/1 |
| G8_FORCED_TICKS_STOP | (0,0,2,0)合法时钟终态 | 0 | 1/1 |
| N0_BOX_ARITY | 非五维盒 | 0 | 0/0 |
| N1_REVERSED_BOX | 下端大于上端 | 0 | 0/0 |
| N2_NON_FRACTION_ENDPOINT | int 0不得自动转Fraction | 0 | 0/0 |
| N3_GATE_OUTSIDE_BOX | gate坐标越界 | 0 | 0/0 |
| N4_ORIGINAL_STATE_CONSERVATION | 原i+s+budget=2守卫拒绝，保留内层失败前缀 | 0 | 1/0 |
| G9_FIXED_WEIGHT_FULL_RATES | w=1/2、四rate轴全非退化，16角点/10类/4不动点 | 16 | 17/17 |

总量15次outer调用、10正常返回(8分解+2STOP)、5精确拒绝；166次inner started、165次completed。各拒绝的预期class/message在规格原文中；拒绝错误不能记成功。

G0独立手算期待A=7/12、B=16/45、C=7/45、x=2/5，
raw=(443/750,49/250,22/125,14/375)。
G2的Z=361/375，p=(443/722,147/722,66/361)。
G1的raw=(5/8,1/8,1/8,1/8)，p=(5/7,1/7,1/7)；错误地用未重加权lambda混合条件law会得(2/3,1/6,1/6)，必须明确不同。
G3 raw=(9,3,3,1)/16，G4 raw=(39,13,9,3)/64。

## 3. 独立参考

gate_vertex_reference.py不import任何候选。它直接累加两latent的完整Bernoulli乘积，而不使用A/B/C展开式或候选raw概率；用x=0,1/2,1三个独立直接乘积值重新插值得到二次系数。角点由固定0..31整数位枚举并过滤退化轴，不调用候选vertices。每个返回law都与独立完整事件数组、合法index、normalizer、条件p和插值系数逐项核对。

正常分解共163个law(8base+155角点)，每law有4次参考直接产品计算，共652次。这是本包预定纯有理参考工作，不能冒称风险/模型调用或实际任务。谓词检查数由未来实际执行累计，不预填PASS数。

资格器分别计outer started/returned/实际捕获拒绝、inner started/completed、参考工作。每项失败保留该项完整原journal；超时/容量/身份失败整批不通过。各项立即输出JSONL，不等最后一份巨型报告才保存前缀。

## 4. 隔离的符号16类helper

gate_symmetry.py为独立新增文件，不修改原128行。它只接受w区间端点和为1、两个latent的image区间相同、speech区间相同。按位串
(b0,b1,b2,b3,b4)->(1-b0,b3,b4,b1,b2)
交换；w轴退化时保留bit0。返回每个原ID、partner、代表ID和全部orbit成员。无概率/风险/H值计算，不依据近似数值相等或区间重叠分组。

8个正常分解各附一次helper：G0/G2/G5/G6各32→16，G3为1→1，G4为8→4；G1 rate盒不对称，必须精确拒绝 identical latent rate intervals。G9新增16→10：4不动点及6个二元轨道同时存在。合计8次符号映射、7返回+1预期限制拒绝，不改变原14项；只有新G9增加17次原gate law调用。参考用精确gate tuple的
S(w,a0,b0,a1,b1)=(1-w,a1,b1,a0,b0)
查partner，不使用候选位串规则。

这只验证符号映射；费用/reward不得区分latent标签仍为外部数学前件。没有验证机器逐位对称或减少真实forward次数。helper可单独取用，其源码与验收字段和原gate严格分开。

## 5. 冻结与运行顺序

运行目录只含RUN_FREEZE所列10件：五依赖(两原源、symmetry、reference、spec)、资格入口、合同、SOURCE_FREEZE、owner、RUN_FREEZE。父geometry13 owner仅在交付包历史字段保留，不放进运行目录。

SOURCE_FREEZE列前七件；RUN_FREEZE列前八件并另外固定owner/interpreter。RUN_FREEZE自身SHA256由命令行外部给定，避免自指。owner先逐字读/核单链普通文件、元数据，再创建输出；不以现场版本字符串更新预期。

解释器沿用已正常使用的固定身份：
/opt/codex/runtimes/codex-primary-runtime/dependencies/python/bin/python3.12
13363368B / ffa91f4fb142089dcfe1b2b874ce8641ef1a6f55c2505b8a81ca687ed7b8e796，预期版本3.12.16。
本轮实际前后仍重新完整核同；源码交付不把旧身份冒成新实时测量。

Root审后一次命令为上述解释器 -I -S -B LOCAL_OWNER.py <RUN_FREEZE_SHA256>。
owner只Popen一次子进程；子入口仍-I -S -B，收到自身pin。依赖以已核bytes装入固定module namespace，原依赖名字与import接合；不删除/替换已有module，不改变隔离flag。compile/exec只发生于Root接受后的资格运行，当前源码装配未做。

## 6. 资源与原件保留

owner supervision45秒，留5秒回收窗口；child CPU soft25/hard30秒、AS256MiB、FSIZE每流2MiB、NOFILE64、CORE0、单个允许CPU、soft wall35秒。stdout17条JSONL(start+15case+summary)，每项完整write/flush/fsync，末尾预留64KiB摘要。stderr保留原字节。写出故障仅给有界原失败/新增写出错误/实际计数，不谎称未写出的当前journal已保存。

较geometry13每流1MiB，这里明确增加到2MiB，用于32角点的完整嵌套原journal，不裁角点或失败证据。两流最坏4MiB，START/EXECUTION各262144B，预留512KiB；实际初始全部source小于512KiB，因此总6MiB留存上限足够，开始前检查。精确source合计记录在RUN_FREEZE。单流超过限额必须失败，不截断后PASS。

owner保留START.json、STDOUT.original.jsonl、STDERR.original.txt、EXECUTION.json。文件/目录fsync和close失败保留；异常尝试终止/回收该唯一child。未观察终态不读仍增长的流当最终hash。不声称整个进程树quiescence或硬杀/宿主故障时保证所有字节落盘。

最后逐字核全部10source及解释器，核stdout17条身份/顺序/计数/完整终态。child exit0只是必要条件；源变化、终态未知、写出失败、流/冻结关系不符、预算超过或拒绝错误都不能PASS。不自动重启、不重放旧key。

## 7. 当前状态与独审

当前只有SOURCE_ONLY源码、固定有理输入、文本身份与纸面审阅。0 AST/import/候选/helper/reference/科学执行；0provider与普通ref修改。未来实际须单独保留运行序号、前后pins、所有原流、失败前缀及owner终态。

G9预声明：A=1/2、B=13/30、C=19/120、x=2/5，
raw=(289,81,111,19)/500，Z=481/500，条件p=(289,81,111)/481。
4固定点ID为G00000,G00101,G01010,G01111。
6双轨道为(G00001,G00100)、(G00010,G01000)、(G00011,G01100)、
(G00110,G01001)、(G00111,G01101)、(G01011,G01110)。
原14项JSON主体39886B/SHA256 bb1dc710a87c769fe2dad39ddb311914042593f29e69f829e3d7a6112e538e9f在新spec中逐字保留，只在其后追加新对象。参考原243行保持完整前缀，仅在符号结果检查末追加4项固定点/轨道关系。
owner同时按仓库AGENTS约束移除无用的future annotations导入；没有更换解释器/预算或其他科学行为。

同行helper独审及G9纸面接合原件包34dbbae1077782ef9881e61ca2f1a2e1ff2847c6（93990B/d2deaa5c7d6c699877b5140d7cbf9d595d3745a94f652b042c88f6beb6f9689d）由conditional_owner_r376提供；helper2355B原字不变。它没有执行任何候选或参考。

原128行及归一化/顶点/对称理论的完整独审已封ad102da5058de92bb912557c764bf3e96828e0a5。本次新增参考用另一条直接产品/三点插值路径。同行仅纸面复核G0/Gpartial固定期待；新增symmetry helper单独送独立源码审，不将作者检查冒充实际资格。
