# I/S 离线质量接线：接口、容量与有限验证 V1

## A. 实际接口与原数据

本包没有runner、oracle、训练入口或默认dispatch。
capture_historical_quality(owner,source_run,(image_slot,speech_slot),registry,native,work=,trace=)；
read_evidence(raw,work=,trace=)仅核声明记录和算术；
OfflineContentController.create/restore(owner,new_run,registry,native,quality,purpose=PURPOSE,work=,trace=)；
实际路线为原setup(runner,directory)、step()、cleanup()、close()；
complete_plan_record(trace=)始终用控制器原shared Work。
不造替身owner/registry/native，不改原private assets。
Runtime须从既有收据绑定source_run、两slot、私有路径、原模型源和ELF；
本包不猜host/path/ID，也不假定历史未ack。原件不在则真实capture仍不可运行。
历史NORMAL_RESULT：7ca1e3d831ac591484ab963acafffa8af211f726；
历史RUN_RECEIPT：97d4e57c732b6453f43fa3902cc4a810592bc3dc。
新run/owner与具体实际一次由Runtime另行绑定；这里不是实际准入。

## B. 完整名义依赖

basis/science_repo的38原件逐字物化到隔离science_repo；新8文件只新增同级package。
普通测试：tests/test_quality_contract.py，模块test_quality_contract，
类QualityCodecTests，12方法，无__main__自动运行。
普通import roots：新science_repo/research/ndu_portfolio_continuation_20261229/natural_inputs，
原basis/science_repo中相同natural_inputs，以及tests。
真实集成另外沿原入口加入forward_process_interface_v1、video_forward_owner_v1的原import roots。
这些必须来自保全原frozen_repo，不能用同名stub。
Torch、NumPy、config/checkpoint、native ELF和环境仍由原Runtime收据绑定。
scalar tests闭包仅stdlib+新__init__/quality_contract+原four_modal_joint_v1两件；
真实capture/controller依赖原Torch栈。普通通过不能称真实capture已通过。
原freeze：4b53c8df89700e1de617cd8546bc07e1916813b5；
原dependency pins：881a1714ecbfd56c3a11f3cca4b4bed12b072639。
运行额外核26直接原模块，包括原package init及functional_joint。
模型内部/第三方库仍依原store和环境合同；hash不充当来源或统计认证。

## C. 实际容量门

quality为canonical ASCII bytes，0<len≤131072，scope≤16384。
I/S各存target/output F32 hex：12544+65536=78080B；
其余闭集字段、有限字符串、两票据与≤313bit loss。超限拒绝，不截断。
原encoded source emission各≤4MiB，只有2个；trace保留成功前缀与原异常。
decode/tensor原4MiB门不改；实际元素784/4096，不读取新media。
新源各≤65536B、8件总≤1MiB；原每个basis module也先核≤65536B。
源读前后核stat标识/size/time；不是恶意并发下的原子执行快照。

全图header≤1024B、每node的NODE+TAIL/TERMINAL≤64B、
每service ACTION≤40B，故输入≤1024+2478·64+7844·40=473376B<512KiB。
依据id≤2477、layer≤36、index≤3、fee≤2·10^8ticks、|terminal|≤18005000000。
原plan cap2MiB、setup JSON32768、slot JSON16384×36、cleanup16384保留；
新增quality≤128KiB、objective_json≤65536。
完整导出原bytes主体<512KiB+2MiB+128KiB+32KiB+64KiB；无无限表或registry扫描。
控制器payload仍受原4MiB encode/decode与owner64MiB总存储门，失败不自动减原件。
不靠字段字数宣称任意Torch序列化开销已证明；实际仍由原门检查。
I/S wrapper trace最多8条、每控制器observe最多256条，由caller持有。
原owner.inspect返回该run全账；无限外部management/restart历史不是本包的有限承诺。
有限验证只用一条原完整路线、至多一次原portfolio restore，并保留所有管理记录。
不新建artifact归档规则；Runtime正式绑定须把新增quality/trace纳入原有限收取容量。

## D. Shared Work 与费用

不创建Work、不重置clock/deadline/全局余额。
每入口须fresh trace，保存同一work对象；completed_work_units只表示该trace完成的take，
不能把local计数当多个独立预算，也不能仅靠同变量名宣称跨实验已累计。
entry/final check同对象；原异常/traceback、已完成部分和provisional保留。
partial不算返回；末次checkpoint失败时returned=False。
owner/raw读取计数在真实调用紧前增加，前置失败不算已调用。

每成功score：image785，speech4097；read_evidence4885 take。
capture4966：source两遍16、basis两遍52、原objective1、parameters前后2、
两模态各6阶段共12、两score4882、返回1。
source owner实际8读（4batch+4output），原target2读，新neural/native均0。
build7400：readback4885+source8+basis26+原全图1+parameters1+node2478+return1。
原全图构造是一组有界旧方法调用；take不是CPU指令、物理费用或耗时上界。
一次observe为slot+6：verify、parameters、saved-plan、原owner、return各1，
audit有slot次与final1；NEW同为6。
create/restore在build+observe外各2；完整导出在两次observe外2。
wrapper target每次1；每原admitted action2，I/S readout另1。
原setup/model/serialization/DB仍由原代码实际计量；不得退款或吸收为新增计数。
若多次create/restore/capture/observe，caller按实际次数累计同一外部工作账。
原NativeRunner自身45s/cleanup5s不改；shared Work可在前后观察取消，
不声称能在旧subprocess.communicate内抢占caller deadline，须保留原外层监督。

## E. 待执行的有限原数据路线

不是实际授权，不追加第二套synthetic science；Root源审后由Runtime绑定一次原路线。
1. 普通12方法：F32极值/313bit、次正规、mask/padding、非法类型范围、shared累计、
   原异常/末次取消、canonical record、用途/绑定/loss拒绝、单次舍入与未完成不领奖。当前实际0。
2. 原capture：先确认I/S outbox未ack可读，绑定真实slot，核两票据/输出/输入/参数；
   留完整private quality JSON、原encoded bytes、双读原件与实际计数，新forward/native均0。
3. 独立新run build全图：核2478/7844/2415、旧fee/edge逐字、原预算、全5新binding，
   新objective/source/quality context与旧目标不同，历史run不迁移。
4. 原合格ELF一次setup，完整留stdin/stdout/stderr/receipt；
   不截尾、不改原精度阈值、不失败后新key重试；setup fee按实际work保留。
5. 原36步+cleanup+close；I/S readout在commit前比原字；
   所有完成/未完成/wait/报价/pending/outbox/ack沿原合同，
   分别报告质量和原费用，保留无收益或较差结果。
6. 如选择一次恢复点，退出旧对象后原全portfolio fencing；
   核完整plan/source/quality、5个epoch/revision和预算；
   恢复raw/forward/native须0，metadata和标量评分工作仍保留。
7. 前置拒绝限已有接口：online用途、已ack、slot/绑定/目标变化、末次取消；
   正常路线不得暗中篡改权重后重跑负例。
   真输出不符的收费失败路径留待单独ordinary集成源码审查，本包不增隐性模型调用。

原件是否还在、新表精度、实际I/S逐字一致、运行容量仍待实测。
P256固定-family producer、训练更新、共同语义、未来条件律覆盖及在线收益均未闭合。
