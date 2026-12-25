# Publish-tail v1 限定独立审阅及实际失败补记

## 结论

原8个Python和同callee证据接线在本次静态范围内未发现确定语义反例；原包不具备实际通过结论。
其后真实H在第5目标返回UNKNOWN/timeout。完整尾段证明仍未闭合；后继投影归约是另一个未运行候选。

完整首末读取43件264864字节：原28件交付、10件必要父/历史来源、5件v1实际索引/元数据。
逐件全文、SHA和Git对象身份相同，完整清单见本包READ_IDENTITIES.json。
本次没有Python/import/AST/SMT/Native/H/模型执行；只有Git文本获取、SHA及字节/差分核对。
本报告是对v1的独立审阅；本文作者另写的v2投影源码不借此取得独立通过。

## 1. 同一image和完整调用点

binder固定完整原source/Core/image，再核[8160,8323)全部163字节、24指令。
原f0 bPublish后四个Core操作和ret均逐项检查；CALL8264的有符号相对位移2060给10329，真实续点是C+8269。
原f3完整范围[10329,11252)和SHA相接，不把tail的一份字符串标签当callee绑定。
正常域是原到达条件，未证明从loader或f0入口必然到达此点；不扩大到全f0/affine/hardware/atomic。

## 2. 原28项推出原20项的边界

F为16字节对齐，F≥7480实际迫使F≥7488；callee SP=F−3384≥4104且模16为8。
原frame S=[F−7480,F+16)覆盖callee private [SP−4096,SP+8)=[F−7480,F−3376)。
48字节参数表从F−3376开始，结果8字位于F−2864；两者非零、非回绕、互不交，且均在S内而在callee private外。
workspace/output/outer result/code/S完整范围的10对分离及非回绕门保持。
因此callee参数、结果、private、code的6对分离和buffer对这4区间的分离均有来源。
L≥288使offset24的八byte index全部合法；这仍由第3个实际目标核，而非在接口中直接填normal=true。
已完整读实际R4 memory；其20 assumptions与原V1后缀逐字相同，新增byte_bounds登记不改变这些前提。
原R4 reference/proof/machine的条件范围与正常返回槽、返回地址、callee-saved一致。

## 3. 五次后读与完整字节/ABI

CALL前压入真实C+8269。callee caller-saved用独立自由字havoc；callee-saved只按原已证条件ABI保持。
五个后读的完整8字节地址为F−2864、F−2544、F−8、F、F+8，全部位于callee-private高端F−3376以上。
故省略的callee-private具体写入不会被后续load/leave/ret重新观察，不能误写成callee私有字节保持不变。
正常规范为Write8(Write8(M,P+24,1),R,256)。原自由观察地址a覆盖全部S外字节，未缩成输出位置枚举。
ABI另核RAX=256、RDX=R、RSP=F+16、原RBP/返回PC与RBX/R12–R15。
尾段不依赖算术FLAGS，未提出不必要的FLAGS等式；有信号、并发或硬件原子性不在合同内。

## 4. 原f3证据不是只看passed标志

consumer按固定11675字节计划对39个旧原件逐文件整读/hash；完整MF恰38成员。
它核原10案例、14主查询+4负例、18对实际SMT及独立result、37 source首末、solver首末和完整模型三个分支。
新subject必须与旧完整source/Core/image、f3 range/text SHA相同；旧whole-affine/hardware/production字段保持false。
原H报告来源固定已发表ROOT_ACTUAL_REVIEW，不伪称本次重新观测H。
每遍39读/619419返回字节；失败内部未返回字节明确unknown，不补成0。
本审没有重新获取或求解全部旧39原件；完整新consumer源码和其固定pin计划已读。

## 5. 查询、反例、费用和收尾

九目标各只加原28H，不继承前项求解输出作隐含新假设。
offset8/value0/return255三mutant保持原域及访问合法，仅改变明确语义；SAT不称实际image运行。
三byte负例是162字节短窗口、CALL位移一byte改动、completion immediate改0；仅binder拒绝，无新solver调用。
已完整读取并核原copy query_once：逐断言结构核对，保存完整sexpr和单独result，20秒单次及总deadline仍在。
四模型应为96steps/4summary/57 word loads/50 word stores，即456/400 byte；计数含5初始word读和2规范word写。
入口与原copy父源9hunks、+37/−21逐字正反重构；旧IO/bootstrap/close/fsync/首错cleanup和stdout后门保持。
source/solver独立读取不混入外层实测IO；identity_read_actual_bytes_measured=false不冒计量。
成功计划13例/9queries/21文件是条件计划；任何UNKNOWN、迟到、来源变化或末端失败必须非零。
执行前静审不能预测某个SMT目标能否在原帽内完成。

## 6. 已闭合v1实际失败

实际ref：7b7c05f142eedc61efe81500495995598ecfee1e；
目录research/ndu_completion_20261219/affine_publish_tail_20261222/v1/actual_v1。
Root报告H1a2acb72115-d253-259e6 exit1、完整终态及双EOF285/0；本次直接复核了保存JSON，未重取H。
RESULT2270B/e9c35ac2f83b054ae84b219b9ea0f3b7303e5c2a9e50be902382399c8b38839c；
proof20848B/4ee614938057baeecaeb58758b1920e07e31a141c20df901f0ae8e4f12308af8。
5查询started/returned，1SAT/3UNSAT/1UNKNOWN，8案例not_run，cleanup为空。
第5查询52830B/f9fdc4cde7a2780147626b51e3bdf3a7486f3608c1adad74d2cc0f3c49f96bd9，
独立result529B/e706a9335d89f830f8c4c5525b1e8b8ec3f10134496863a4ad5872b8c463c57d确认timeout20.02519436692819秒。
外层source/input/compiler/inherited四个首末相等均true；proof内部末次旧证据和source/solver阶段尚未达到，不抹去null。
其余9个query/script原件本轮未复制，完整13件库存由Root已发表索引约束；不冒称本审全部13实际原件语义复核。
旧失败已保留。后继仅允许有证明的公式归约，不能抬时限、减字节域、削弱28H或重标此H。
