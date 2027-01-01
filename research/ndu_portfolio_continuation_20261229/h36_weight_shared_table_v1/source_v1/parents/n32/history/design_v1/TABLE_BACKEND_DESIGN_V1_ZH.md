# H36 共享逆函数表后端：实现前接口和完整预算设计 V1

状态：SOURCE_ONLY_DESIGN，尚无新生产实现或实际调用。本设计提交 ROOT 核对后再落实源码。
旧 source129 f81fa6baca4288e7707be115bb09089b935d0cda、ROOT5107a3edd6d776e743e5e2f30e1ed7ee534a040d 及 ordinary8 全部原字不动。
数学依据06c12f470c4c6d57df4b102678c2187435901455；独立peer027f479d277573713b782a4bc1e2356203eaa0d3；ROOT peer 接受bc122b667a8bd816d0954324d90d8b6142cd61b5。

## 1. 最小版本入口

新增独立包 h36_p256_table_graph_v1，公开 evaluate_graph(controller, *, expected_source_generation, work, trace)。
仍要求原真实 OfflineContentController / JointOwner / READY 只读 snapshot，以及原 I/S offline replay profile；不创建 controller、owner、decoder 或新的 run。
source 验证复用原 full_graph.sources.verify，保留原9+family50生产依赖；再验证固定新文件。新 scope 绑定完整129 packet、原执行generation、新generation、参数、完整结点记录和表版本。
全129资料原字继承；runtime验证仍区分原59生产源与完整packet文稿/历史身份，不把文稿pin说成runtime全读。
新 scope 直接嵌入原 scope 原字，并加入方法、table digest、N、query编码；整份≤131072B。不丢原任务/owner/frontier/费用/质量字段。
新 TableGraphEvidence 保留当前完整action bounds、完整lower policy/path、全部原件、同Work快照和表身份。
DENY_ALL、OFFLINE_REPLAY_SUPERVISION_ONLY、actual_owner_policy_feasibility_proved=false、true_policy_regret=None 不变。
旧binary64 plan只作原件，不进入P256数值；旧入口不接新类型，不自动切换dispatch。

## 2. 固定N32；真实原h1一次性构表

公开入口固定N=32、33个不同结点；首版不加自适应层级、失败重试或跨run缓存。低层ordinary可单独核N1，不能标成完整入口。
每结点用原 c.Problem(1,两结点、一action、一概率1分支)，调用原solver.solve；复用原_atomic/_counters/_counter_gate和200064预留。
不用依赖row.slot的_call伪装物理FrozenStep。新薄层显式grid_index/x/terminal/numerical_fee，不造owner动作。
每次另计256记录和64输入构造，保留完整Problem/Solution、累计counter before/after/delta、local_returned/outer_completed、原异常/traceback/secondary。
原_point_risk/sqrt/inverse及向外误差照常；counter不reset。33是严格尝试上限，失败收费并停止本入口。
全部图raw fee/terminal先过旧完整门，才构表；每个数值问题另过原范围，不能靠旧相交掩盖非法原输入。
完整保存单调化、E_N、eta_raw、max_jump、D_N；成功门eta_raw≤2^128且max_jump<D_N。门只核实际返回，不把求根容差当结果。
用于表达g的numerical_fee不是owner已发生费用，不重扣net utility。

## 3. 图遍历复用

复用admission.profile/freeze/gate_ticks/convert、numeric.tables/service/tail、policy.version/current_path和capture/require_current。
新sweep只在service/TAIL备份加入表查询，并与同rhs、同child完整lower policy的仿射区间相交。
TAIL仍从terminal逐真实slot反推WAIT；当前TAIL用真实view.slot。全2478节点/7844服务边、原action序、共享child版本与整条政策均保留。
lower是声明图可行完整policy，上界覆盖声明图最优；真实owner额外约束仍整条另证。
逐边交集和完整DAG归纳使新包围不宽于同输入原仿射遍历，但不保证每实例严格改善或自然收益为正。
所有f.add/sub/div/intersect仍同Meter/Work；新增整数查询在闭集stage保留局部返回及末check失败。
旧library_after不变门改为与33份真实h1 delta逐项相符；原schema/计数单调门保留，不许未声明的sqrt/inverse/solve。

## 4. 查询及小于0.001的条件模型gap

先核原Interval、非bool整数、4096位先验及rhs∈[-129S/32,0]，再做算术。表入口一次验证，两端分别插值，ceil同时保留低k位和除129余数。
N32时k=246；仍用全N≤64已证<2^517查询乘积和<2^1024/<2^774预处理门，不扩大4096位原门。
每区间查询预留128逻辑单位，rhs f.sub另6；这些不是CPU指令计数或时间。
原tick到P256的terminal/fee各宽≤1/S。eta_raw≤2^128且d<1时，36槽gap≤[1+36(eta_raw+E_N+3)]/S。
E_N/S<16641/(1048576·32^2)+1/S，因此上界<36·16641/1073741824+36/2^128+145/2^256<1/1000。
这是所有门通过后的声明图界，保留原返回误差和P256外扩；不是仅曲率项。最终也对实际raw gap核此有限上界。
仿射交集只收窄。真实owner可行性、自然校准、在线策略regret及性能均不由此推出。

## 5. 完整原件和有界长度

成功固定56件；硬门56件/32MiB；单件硬帽之和23331328B。逐项件数和Work在同包设计账。
保留原source before/after并增加新source两件；全部原输入、owner、scope、完整policy/path、所有node行及原P/S表均保留。
新增33个h1完整原字、完整inverse表、全部query输出及其索引。h1每记录≤6144B，拼成≤262144B原件，不仅保存摘要。
保留≤45848个区间返回：两端点各有号大端33字节，66B/对，最大3025968B；3MiB单件门。
索引明确逆序node、原service序、从slot35反推的TAIL槽及当前TAIL；输入由完整graph/fee/child值、索引和表原字确定，全部中途WAIT输出保留。
失败trace保留已返query前缀、正在调用的rhs/局部值和原异常；末check成功才returned，无自动重试。
node记录沿原node_bytes字段和canonical编码：每action≤743B、五action列表≤3721B；全值≤4320B、固定key/标点156B，总≤4476B。
因此新node硬门4608B有结构证明；不默删字段，旧129的6144门不改。
31块各≤80行，先求已存row bytes的精确长度再在拼接前收费；各块393216B硬门，全块实际长度上界11436974B。
整条policy同样先按已有raw求有界长度，在序列化/hash前按实际长度预留；512B policy row和完整child来源保留。
已retain全部原件后先受界遍历≤56件求len总和，再在hash前take该字节数；仍逐字节收费，不固定消耗32MiB。
entry Work snapshot仍原65536门；after随整体结果门和原有限映射约束，不能声称after也有独立65536门。
32MiB只指返回原字，不是heap、归档、旧owner存储或任意异常字符串容量；持久化/环境收据仍归Runtime监督。

## 6. 同Work总上界和源码落实门

33结点、45812完整图请求及当前TAIL最多36，共45848；新增Work保守上界93711630。
包括旧source/owner/graph/raw/费用门、原仿射遍历、33×200064及记录、全部新查询双端、policy/node/二进制原件、hash和最终检查。
原limit100M；fresh100M时纸面余量6288370。已有units不清零、绝对deadline不改，不保证host在300s内完成。
新生产最多12件、各≤65536B；两遍source按上限先预留，再核固定generation。最终源码超过该数必须重推。
新Meter step硬帽暂定260000，最终须逐实际源码重推。原trace5200、数值前缀16及Work映射门保留。
每逻辑组<500行，拟contract/meter/h1_nodes/grid/query/numeric/policy_records/records/sources/producer/__init__，不造runner或求解器。
ordinary覆盖真实h1薄层、小表端点/两余数、负值/TAIL真实slot、共享DAG/完整policy、类型/域/宽度拒绝、已花Work与晚检查。
低层ordinary不创建controller、不调用Torch/decoder、不称真实2478输入运行；公开入口仍需真实I/S对象和严格原依赖。
以上数额是待源码兑现的设计上界。封源时逐行对照重算预算及容量，再交独审；不能以设计代替源码或实际证据。
