# 同一实际 image 的完整 f7 条件化模型资格：revision_03
状态：本修订 SOURCE ONLY，未执行parser、资格、求解器、Native、编译器或模型。
V1资格已实际exit1，在第4覆盖义务打印超过1MiB时停止；此前四次check=1SAT3UNSAT，不是完整F7证明。原件不改。
R2实际exit1，Z3 ITE内部声明名if被旧head白名单拒绝；0 parser/0 check。R3按固定安装enum kind输出SMT-LIB ite及原其它head，不变更原断言或帽。
Root 是唯一发布者与实际派发者；任何旧结果与源码都保留原字节。
## 1. 本次范围
只接入原 f7 [13576,16276) 和其一次静态、至多八次实际的 f6调用。
外部为三个u64字参数、一个u64结果；没有浮点指令或buffer ABI扩展。
f7包含两段原循环、全部舍入/打包尾部、每个UD2和RET。
f6旧machine↔Core叶子事实来自原33件实际输出；新的Core→jam公式义务单独执行。
本次不依赖f12/f13新证明，也不将它们的实际成功抄作f7成功。
本revision在新独占目录；原A/B/C/D与V1记录保留。本协议及最终SOURCE_FREEZE绑定新请求。
## 2. 固定来源
SOURCE_BINDINGS逐件列九个未改继承源：原六leaf模块、call binding/evidence、原byte IO入口。
固定d3e2c901编译器目录及其已有1080文件/35976762 B清单，前后逐字节核对。
原六输入合305440 B，含完整29964 B Core源、35798 B image、实际build与数值qualification记录。
这些只是同一image来源，不把原有限数值PASS当本次机器证明。
原33叶子输出合128365 B，包括三metadata及十五对query/result，完整读取并核SHA。
保留原H1a2a8db058d-d253-1e1e9/18cases/3SAT12UNSAT的范围；不重放任何旧查询。
现有Z3 4.15.4 selection与binding/lib原SHA沿用，不下载/安装/更换solver。
Python实际7477160 B/52e0a13e…原件；Python/Z3及原语义模型仍是可信基础。
## 3. 七个主查询
0. 原完整f6 Core 全域u64的coverage、无abort、jam返回和八字节memory写，UNSAT。
1. 私有ABI/地址条件非空，SAT。
2. 完整f7机器memory门，UNSAT。
3. SysV对齐、精确return continuation与callee-saved恢复，UNSAT。
4. 两个完整模型覆盖及所有cutoff不可达，UNSAT。
5. 返回/abort/可观察memory逐字一致，UNSAT。
6. 双方高低循环不变式、无cutoff且无abort，UNSAT。
第0查询必须真实通过才建立f7模型。七项只在完整结果均符合预定时通过。
高≤8、低≤55、高后低0；任何被截断的路径均进入义务，不隐去反例。
指数e保留原u64回绕语义，source级一般字证明不声称任意s/e是合法binary64参数。
## 4. 明确假设与不推广
完整text执行期不可变，与result及整个8192 B组合可写栈分离。
参数/结果/栈有效、初始化、无溢出且按原门分离；无并发改写或异步故障。
f6实际机器遵守所绑定叶子私有frame与纯word合同；其源公式由本次第0义务再核。
child私有字节可任意变化，投影只靠实际固定frame/低于当前SP拒读/返回字重写。
不把源码SHA称为实际loader映射证明，不证明public caller可达性。
whole-affine、hardware ISA、原公共lowering_refinement、production adoption一律false。
## 5. 十六项有限资格
前3项：真实绑定、七查询、保存query/result完整custody。
9个拒绝项：整image改字、回边落指令中部、E8错目标、缺旧成员、改旧query、
缺新query、缺immutable premise、whole-affine伪提升、漏登记新f6 lemma。
4个SAT负对照：
- 高界7，固定输入(0,0,2^64−1)，必须找到第八次不能丢弃的cutoff；
- 低界54，输入(0,56,1)，必须找到第五十五次cutoff；
- 原f6输入(1,1)，把jam错换成纯右移得到不同字；
- f7输入(0,1,2^56)，将E8返回字翻一bit，必须命中ABI差异。
修改仅在临时Python实例或finally恢复的LIMITS字段内，不写原image/模块文件。
四项共用40秒。断言原限制恢复，完整记录已发/已返与首错。
总新Solver.check最多11，成功时5SAT+6UNSAT、0unknown；原查询重放0。
这不是完整binary64案例库、Native运行或神经网络评价。
## 6. 模型工作与费用
计划新f7 Core模型1个、f7机器模型4个、原f6 Core模型2个。
主证明和负sticky各一个f6 Core，均不执行child机器指令。
完整新decoder尝试6次（含2拒绝），旧call-window成功decode3次，各9条。
报告decode字段仅指主机器一次，不能称整个程序只解码一次。
每f7模型Core≤8192块/65536操作、machine≤4096状态/524288步、共享摘要≤64。
旧f6 Core每次仍原1024块/8192操作。全部分别保留实际计数，不填计划数冒充实际。
完整机器额外header观察每次读3现有栈字；计入观察字段，不冒充原指令。
上限是失败停止边界，不能据此保证60秒完成。
## 7. 时间与输入输出
H180秒、512MiB、CPU100；主proof60秒，四负例总40秒，byte IO及stdout后总截止160秒。
复用原byte IO，无新owner、子进程或生命周期操作。
原模型的query上包2MiB仍不改，未改QueryFiles的每文件1MiB更严格；实际门1MiB。
新serializer逐token预留check-sat后核1MiB，拓扑宏展开经完整同context parse逐根AST eq，再核实际solver断言。
DAG_SERIALIZATION_ZH给出参数/命名/拓扑/线性规模/原断言Merkle身份及每查询工作上限；没有重写或隐藏check。
每目录最多40文件/18MiB预留；实际成功14个主query/result及8个负例文件。
三个metadata各≤2MiB；25文件完整成功布局最多28MiB，最终仍核≤32MiB/64文件。
原book读API总限256MiB；另外source_identity≤2×5MiB、solver身份≤3×132MiB、bootstrap19059B。
全部显式API读上包694176371B<663MiB；不把此数冒充kernel实际磁盘读或动态库loader全部IO。
最终freeze的17件payload、九继承件、1080compiler、六输入、33旧证据均首末核同。
请以最终SOURCE_FREEZE实际件数为准；文件增删必须先修订source，不在执行中补入。
## 8. 失败与真实收尾
首错、partial query、成本、尚未运行case保留；finally身份/保存失败作为cleanup，不取代先前根因。
若元数据前deadline失败，尝试原有界失败RESULT后非零，不继续正常库存或宣称通过。
成功必须包含全部25文件，RESULT、OUTPUT_MANIFEST生成后最终库存及stdout后deadline仍检查。
RESULT在最后门之前生成，不能仅凭passed字段替代H exit0、complete/durable/terminal_confirmed和双EOF。
不改key重跑、不自动放宽边界、不修改旧记录；未知保留未知。
## 9. 派发边界
QUALIFICATION_REQUEST使用已保存selection与精确freezeSHA，Root审阅/发布后唯一派发。
本包没有执行H/process/parser/SMT/Native/模型/安装/Git；只有create-only源码写入和全文回读。
新的唯一key以-v3结尾；它是经Root审阅的新表示请求，不重放旧v1。F8 v1/v2都不能只换transport消费本修订。
