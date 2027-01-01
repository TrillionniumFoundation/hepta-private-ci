# M9 多模态固定20案资格协议 V1

状态：SOURCE_ONLY。此包提供完整一次性入口及独立参考；尚无 import、fixture构造、候选、参考、AST或实际运行。
父核心29件为 15343c280781bf08739592d83b3dd8b77dabaa5f；ROOT独审 e8603ce7c89e62c7a2a6d019b35c5528b8ddd630。
本资格作者不是父核心的独立审查人；新资格仍待ROOT独立审阅和Runtime具体RUN。

## 1. 固定对象与任务范围

父核心所有29件放在 parent_source/，逐字保留，包含9活动Python及其原方法、fixture、历史、四控制元数据。
资格中的 fixtures.py 是父 qualification_design/multimodal_fixtures_v2.py 的逐字副本；不重新选择输入。
合法任务是已声明的有限paired情景、完整model-bundle预测表、外部冻结非负η、总η<=1、共同w与每个实际调用集合的完整fee表。
η不被优化；未观察模态不补造预测；不同模态的边缘分布不替代冻结joint law。
profile仍为Delta=1、M=9、rho/lambda/beta的原IEEE754字作为精确常数；预测floor=1/4096。
本包没有自然数据、模型调用、训练、量化器或旧M4候选；真实校准误差与host/online planning费用保持null，执行权限DENY_ALL。
这里的合成paid fee是目标的一部分；资格CPU成本是另一项，不填成零或混入模型fee。

## 2. 唯一入口和阶段

未来由Runtime调用：
python -B RUN_QUALIFICATION.py --bundle ABSOLUTE_BUNDLE --output NEW_OUTPUT_DIRECTORY
输出必须位于bundle之外且尚不存在；输入闭包由SOURCE_FREEZE_V1.json逐件核验。
最低Python3.11，普通Linux signal/resource/affinity接口；具体Python二进制、版本和平台由未来RUN固定。
源码准备不运行该命令；本包不是provider wrapper，不分配资源或启动子进程。

入口先创建持久Clock，设置1个CPU affinity、AS<=512MiB、FSIZE<=4MiB；读取来源与资源原件。
不得已有alarm，不得预加载候选或P256模块。source身份核完后才导入候选及固定fixture。
fixture factory恰一次。先执行全部20原public调用，17 evaluate_at、3 optimize。
每例先INPUT和ENTERED，后RETURNED与CHECK；保留原typed对象、浮点字的原位模式、返回、异常type/message/traceback、附加partial/work和库计数前后。
非法输入由q_capture名义字段捕获，不先调用假设输入合法的Problem.record。
全部20完成后，84原件组成CANDIDATE_SEAL：80逐例文件、FIXTURES、IMPORTS_CANDIDATE、SOURCE_BEFORE、RESOURCE_BEFORE。
此时reference_imported=false；之后才导入q_reference、独立Decimal模块和关系检查器。
候选阶段任一非预期失败即停止；不跳过、不重试、不为补覆盖改输入。

独立参考恰11个保存点，5次内部implicit backup。每次参考也先ENTERED，再保存RETURNED与CHECK。
参考只读封存输入/返回；不调用候选Arithmetic、log、inverse或optimize。
最后一个解析/跨案例关系检查器只读已保存点与参考，额外root=0、候选=0；其工作单列。
再次核全部candidate seal，确认参考前后候选库计数完全不变。
SOURCE_AFTER、IMPORTS_FINAL、RESOURCE_AFTER和ECHILD检查仍需通过；结果passed仅为退出前状态。
最终接受必须包含入口exit0、外层完整原件/容量/身份检查，不能只看QUALIFICATION.json。

## 3. 固定案例与判定

10个正常public返回：P01单模态、P02真实联合内部最优、P03边界最优、P04四模态并列；
P05/P06同边际不同配对law；P07零η仍完整输入；P08四模态×256类floor；
P09三个完整收费支持集合；P10预算预留停止。
点数按名称固定为1,1,1,1,1,1,1,1,3,0，共11。
P02和P09预声明应在原预算内给GAP_REACHED和gap<=2^-40；如果未达到，保留原未闭合输出并让资格失败，不改阈值/输入。
P10必须在准入27单位后拒绝128单位point预留：reserved27、attempted155、metered28、完成点0、L/gap/selected=null、U=0。
P10是预留边界，不是late-deadline、mid-root或cleanup故障覆盖。

10个拒绝R01-R10分别为负η、η总和超1、floatη、缺预测、缺paired轴、缺model bundle、低于floor、行不归一、负条件概率、隐蔽叶fee。
每例首拒类型/原消息在q_contract.ERRORS逐字固定；全部在数值阶段之前，P256计数delta为0。
不把未到达的后续门当覆盖；R04/R05并非“零η且缺失”的额外实验。

解析关系严格保留原计划：P01/P02/P03/P04/P07/P08闭式值和全梯度；
P05/P06完整叶、相同边际、不同风险及非平移梯度；
P09相同输出在不同已调用集合fee下的严格次序；
P10无已证下界或策略的null事实。
34个具体关系检查另计，不增加public调用、参考点或root。
双模型支持在零weight仍收费是源码/数学合同；本固定P09没有额外执行正fee双支持的零weight点，不冒称该数值覆盖。

## 4. 有符号界与参考的作用

每个点逐项核task/law/fee/utility、模型/模态/η轴、全部节点、全部同点梯度、权重和support。
独立重算各顶点方向d的sum max(d*g_lo,d*g_hi)，不把所有符号统一套梯度上端。
逐支持重算max下界/min历史上界，逐全目录重算所有支持最大U与实际所选L，未访问面的0不删除。
不拼接不同点的value与gradient；P09选择稳定first最大下界的实际已完成点。
Decimal110+FloatOperation trap、280步二分只作第二实现诊断；比较容差1e-65不是向外舍入证明。
向外有效性沿父P256/单调/闭盒证明；原ROOT_BITS=160不改。
参考按pairwise方差及其方向导数实现，区别于候选second-minus-mean-square和坐标系数递推。
参考核全部18个节点值、35个节点梯度坐标；不只核根值。
详细推导与固定计数见REFERENCE_METHOD_V1_ZH.md和CALL_AND_CAPACITY_BOUNDS_V1_ZH.md。

## 5. 时限与第一异常

共享science deadline为240秒，cleanup最多30秒且总不超过270秒；外层必须在300秒内监督完整树。
全部候选收到同一绝对deadline，不为每个候选重新发240秒。
原public80,000,000预留不变，P10为128；所有原始库计数不清零。
Clock持久expired标志与monotonic检查并用；最终stdout flush后、disarm后与最后返回前仍比较实际cleanup_deadline。
首次异常对象及其traceback保留；每次写入/观察/cleanup失败作为secondary，不用后错替换首错。
预期拒绝之后的checker/IO异常仍使资格失败；局部failure记录保存到有界state，不能只留下stage名。
参考失败的已完成节点、work/partial也保留；不存在的结果不填零。
若宿主IO或硬帽阻止后续写入，保留此前create-only原件与原primary；不得宣称无法写出的原件已经完整保留。
原件不覆盖。没有新增故障注入或deadline例，覆盖仅上述固定20案。

## 6. 输出与验收

显式白名单127名，正常最多126：80候选、33参考、13正常顶层；FAILURE是第127名。
Store总帽8MiB、文件数192、单JSON2MiB、FSIZE4MiB，容量含manifest自身；192是防护帽，不是正常名数。
固定正常数据的纸面布局小于6MiB；硬帽还须实际观察。失败路径保留可取得的partial并如实失败。
manifest先写后若出现late failure，可能不包含之后的FAILURE；外层须读取完整目录与最终exit，不能把旧manifest passed字段当成功。
本包不收provider私有凭据，不含原媒体或任何模型权重。公开范围仍由Runtime具体原件门决定。
源、fixture和方法只做作者文本/身份检查，无任何资格实际成功声称。
