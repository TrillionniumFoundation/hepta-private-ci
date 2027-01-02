# 最新 HCSN / ClockOrgan / NDU 接口增量：独立源码审阅 V2

审阅者：restart_ledger；正文作者：ROOT。审阅者没有编写本次被审接口正文。
结论：V2 3fb7cb02d6ff4db11046f34dffaff7007d6f062f 在下列源码接口范围内可接受，
未发现尚未闭合的必须修改项。V1两个精确性问题与ClockOrgan范围提醒均保留，不覆盖历史。
本审阅没有执行model、候选、参考、普通测试、AST、import、native、provider或Git ref写入。

## 1. 精确对象和独立读取范围

V1 e9929a3523d8c2b6d315c6bbc195be964e2e4001：9634B/87L，
SHA256 9da2f4fc56988aa16bad6e11a8499245cdfa74a0bf4c8c611b7f4c6f4bec0cb1。
V2 3fb7cb02d6ff4db11046f34dffaff7007d6f062f：10048B/89L，
SHA256 ba65cf544c1ce845ae909f0312fe65874da55028832839c35816705a993ff9f5。
独立完整读取11个固定source对象：两README、新旧model.py、真实import路径的config.py、
theta memory.py、program.py、hia_kernel.py、affine_step.hepta及ClockOwner owner.py/codec.py。
路径、commit、字节和SHA见SOURCE_IDENTITIES.json。
未读取NPZ/SQLite/全部53个运行原件，未重新审整份Library Stem Audit v3；
116次运行在本审阅中是已发布README所载历史结果，不重标为本审阅的实际资格。
两个初始相邻config.py/memory.py检索未取得文件，已按完整model.py中的真实路径纠正；
该检索失误没有触发候选或任何科学执行。

## 2. V1 finding 与 V2 闭合

R1：V1无条件说readout替换改变model身份，不适用于no-op。
固定同一runtime下m.replace_readout(m.readout)送入构造器的config/core/谱/encoder/backend/
exact_receipt/contract/实存readout全部相同；parent不在identity输入中，因此两个身份均相同。
F64编辑候选量化后落回原F32字也不自动产生新model身份。
V2明确“在同一runtime内按实际F32重算；相同字节可同ID”，闭合。
它没有声称源码runtime变化时仍可复用旧状态。

R2：V1的theta公式直接写完整b，没有说明投影/广播，维度不完整。
代码使用np.asarray(boundary)[-1,:4,None]并广播到memory.shape。
当前基座boundary为2×64，而memory为4×15；V2用Π并逐项给出此定义，闭合。
一般构造器的mode数是len(rates)，本稿15明确属于所引用的当前基座。

范围提醒：ClockOrgan历史116次来自两个各520 F32的cell；
它不证明37380 F32基座跑过同一116次路线。V2新增区分，闭合。
四个精确文本替换可完整从V1重建V2，其他字节未变；见MANUSCRIPT_DELTA.json。

## 3. 状态、布局和双时钟手审

model.py的32维输入在转换后核shape、有限性、[-1,1]；复数先拒绝。
exact_receipt=True时x0只接受−1/0/1。它是显式数值入口，不是自然模态encoder。
State的8字段全部在正文列出：core_id、cursor、physical_time、boundary、ready、
memory、receipt、receipt_cursor；仅保boundary或输出不能重放完整状态。

当前width64/layers2的参数形状：
input=64·32+64=2112；两层4投影各64·64+64，共33280；
readout=28·(64+7)=1988；F32合计37380。
15 rates与15 weights是30个F64参数；4×15 memory是60个动态状态值，不是再加60个参数。
两组2×64 renewal与60个memory共316个连续状态；metadata/receipt另存。

features长度71，依次为hidden[0:64]、4个2(memory@weights−.5)、
receipt、exact模式缺失标志、常数1。七族各4个读出，共28。
receipt非零输入记录旧cursor，返回cursor+1，故receipt_cursor落在已发生事件范围。
族名PERC/MEM/PRED/CTRL/VERIFY/ACT/LEARN不提供语义、概率或校准保证。

affine_coefficients由本次time通道决定内部dt，合法config要求dt_min>0；
elapsed不进入这组系数。elapsed=0仍计算投影、renewal、读出并推进cursor。
theta的decay/gain才用elapsed，并以本次新末层boundary为目标；
不是先沿旧boundary等待再执行事件。两种离散顺序不能混用。
elapsed由caller声明；这里未把physical_time字段自动等同于实测墙钟秒数。
独立WAIT/惰性累计须另给语义和费用，正文没有声称该接口已经实现。

## 4. 编辑和身份边界

新旧model.py共257个前缀行和文件末尾27行（含原终止换行）逐字相同；唯一差异处于edit。
新增F32实存candidate有限性、actual−old范数有限/预算门和stored_update_norm；
F32转换增加errstate，metrics明确materialized F32。完整step函数逐字相同。
这是源码差异检查，不是新版本数值或加载实测。

edit仅替换所选4行；其他24行从旧readout复制。原保护求解器在固定features上工作，
F32之后再核目标/保护残差和范数；不能推出未来任意输入/任务保持。
输出由实存F32 readout升为F64后乘features，只有有限性门，没有probability simplex门。

core_id覆盖config、runtime、encoder、backend、exact_receipt、完整core、rates及memory_weights；
model identity再覆盖core_id、contract、实存readout。parent不是功能身份的一部分。
runtime_id明确读model.py、theta memory.py、upstream config.py、hia_kernel.py、affine_step.hepta，
以及NumPy版本、machine、byteorder；它不绑定所有BLAS/libm/CPU二进制。
Stem.loads存在schema/runtime和重建identity/core_id门，validate_state核core_id。
所以V2的版本隔离建议有源码依据；本审阅没有运行当前main加载旧NPZ，也没有宣称结果。

## 5. 事务与HIA边界

ClockOwner源码在BEGIN IMMEDIATE后重新load完整state/事件账。
新forecast/observe/terminal的receipt、事件和state CAS同事务写入，COMMIT后才对外返回。
同seq、同kind、同规范input取原已存receipt，不再次进入organ的核心推进分支；
codec.restore仍做状态/读出/影子prediction验证，不能将零Stem.step写成零工作。
pending恢复消费保存值而非影子预测替代值；版本和全状态绑定与正文一致。
该局部SQLite事务并不证明跨owner或外部设备原子成功，正文保留了必要区分。
提交前丢弃计算属于历史外部账；本审阅未复跑或重新计量它。

HIA仅导出renewal_boundary64和renewal_ready64，执行binary64乘/加与有限性门。
hia_kernel主机侧迭代数组/传bit；model.py仍在NumPy计算exp/expm1、矩阵投影、
gate、readout和事实更新；事务仍在SQLite。
HIA仿射状态算术与P256 NDU整数区间不是同一数值/失败/费用合同。
本审阅不独立证明编译器refinement或全部binary64算术实现，亦不新建原生化声明。

## 6. 有范围的接受与后续义务

V2准确保留新基座规模与既有工程进度，同时不将四个独立请求称共同语义。
原I/S冻结包仍使用旧JointForward/JointOwner，本审阅没有修改其58件原文。
自然encoder投影/回执布局、完整可观察控制状态、条件联合律校准、真实quality/cost、
输出生成后继、共同budget/pending和明确物理生成元仍需独立接线。
37380参数声明、ClockOrgan机械恢复、P256有限数值包络各自成立的范围不得相互替代。

审阅状态：PASS_SOURCE_INTERFACE_WITH_EXPLICIT_SCOPE。
接受对象只绑定上述V2 exact正文；R1/R2在V1保持finding，不追认V1原表述。
执行计数全0；无新的自然任务结果、训练更新、在线净收益或部署结论。
