# 八槽版本迹完整220+6候选：独立静态审阅 V1

结论：GO_STATIC_WITH_LIMITS。已完整读取新7个Python文件、ABI/合同/协议/来源、执行计划、B3派生差分及旧B3 child。没有发现须先修改的确定性源码阻断。本结论只到候选静态层；render、实际B3构建、实际object栈/调用路径检查、运行环境与外层启动器、应用资格仍须各自原件及root GO，不能跳阶段。

候选根 /home/qian-qi/hepta-cell-fcf2-version-trace-q24-20261223-v1/candidate-v1/。
SOURCE_MANIFEST_V1.json：5069 B / f0b9e2f6803e8173b0fe06746ba975b8f8f455e128473f6c8932a673bf20bb03。
实际读取17源逐项bytes/SHA全等于manifest。原wire/emitter/two generators/two oracles六源与先前完整审过的draft-a逐文本相等；未重新运行它们。完整身份见REVIEW_INPUTS_V1.json。

## 1. 固定名册和真实前驱

逐项读取PROTOCOL的220项，并核cases.py、qualify.py的固定结构。8版各birth+fresh read+16 advance+end read，共152；另8算术状态read、4长输出、56Core拒绝，共220。164成功、56拒绝；拒绝literal分布INVALID43、SHORT1、FULL1、TRANSITION9、COUNTER2。ID唯一、类别/次序一致。六项host拒绝单列，均不进入f0。此为静态名册盘点，不是运行分母。

history从实际GENESIS起，每次state仅来自checked的实际native输出，经decode取576B状态；不把整帧当输入，不用oracle生成下一状态。snapshot保留实际返回字节，负例取固定snapshot。retained checker另核原input/output的152项前驱链。八个人工E端点不称可达；四个长输出read使用实际v8_16，read不增tick，因此128tick/136revision仍可读。

## 2. 错误oracle和正常拒绝零写

Core负例修改后重新bind_frame，实际进入Native；短/长输入删/加完整word，仍可宿主重绑定。literal码先与独立integer.evaluate核相等，再派发f0；oracle分歧停止在调用前，不算native覆盖。v8_1 target9到FULL，v8_16 revision136到COUNTER优先门，v1_birth同tick到TRANSITION，v1_16 advance到COUNTER。i64_min在范围门拒绝。六项host仅调用verify_binding/reject_overlap，并核native.attempted不增。

Native保留完整三缓冲before/after。正常拒绝要求input/workspace/output全部不变；成功仅允许832B前缀变化，16B首尾guard和长输出全部尾巴比较。u32状态与完整整数帧oracle一致，Fraction另核算术。旧六源静审确认依赖输入的可失败算术在首store前；固定合法偏移/wrapcast/store不构成额外拒绝路径。

两oracle共享wire，不是两个独立完整ABI validator。只有真实152链使用ContinuousHistory核2/Q和5/(2Q)；人工端点不取得该历史声明。check_retained只核原件一致性，不重算数值、不能新增科学通过次数。

## 3. 原件、失败和实际计数

每次派发前保存输入、guarded before、INTENT并fsync文件。返回后保存after、RETURN，再作guard/identity/oracle检查与CHECK。若真实调用完成但保存途中失败，仍可能只有INTENT；外层给[0,1]而不填0或重发。进程内native.returned与磁盘可核RETURN分别记录，失败不能机械填成功计划220。

外层create-only，每次最多一个资格子过程；subprocess.run超时会终止/等待该直接子过程。资格子过程没有另开模型/子工作；未来cloud/h整体终态仍需保留，不仅看stdout。源和库前后检查，signal/kill导致无RESULT时保留partial原件。文件fsync和process-failure证据不等于目录树掉电原子快照，合同也不提供此保证。

检查器核全部220目录、call_index/时序、frame/state绑定、三缓冲及真实history前驱；要求164/56/152和6host。它不替代原数值oracle，也不证明任何恶意外部修改不可能。16MiB/4096文件envelope由原件检查器实际验收，超限只能失败保留，不能删除以过门。

## 4. B3 transport：继承限额只保留或降低

已完整读旧6791B hia_selfhost_child.py（1d298396e97b6d362bcd51121eff1d2f411305133fadb1c974477b2dd9052c29）、新8675B b3_transport.py及5943B差分。旧文件原样；新文件是任务自有版本。

新入口拒绝Python优化，仅接受钉住的flat映像、1MiB输出/工作区、零工作区初值；禁止trap观察、自定义output初值及其他format。因此旧文件保留的shared/trap分支不可从该profile进入。映像679927B与完整SHA固定，源≤1MiB；导入编译器authoring模块即拒绝。

每项hard=min(继承hard,声明ceiling)，soft=min(继承soft,新hard)，无限按无上界处理；CORE降为0。CPU10s、AS256MiB、STACK8MiB、FSIZE1MiB、NOFILE32均不会提高原soft/hard。FSIZE任一有限界<1MiB，在读image/entry前失败。实际前后rlimit被记录；本源修订不是修改runtime服务profile。真实cloud的继承限额仍需当次观察，不能用计划4MiB代替事实。

B3 entry使用ctypes.c_uint64，application使用c_uint32，二者正确分开。build检查完整u64范围/high32=0、abi_status=0、low32一致且0<size≤1MiB、完整1MiB output hash、image/source hash、input unchanged及forbidden imports为空，不只截low32。marker在调用前fsync；无合法RETURN给[0,1]，合法返回计[1,1]，compiler与application分账。

## 5. 阶段及终态边界

render只生成一次并用固定parser验ABI，compiler/application调用均0。build只能接同source的实际render receipt和三份渲染原件；编译器原254文件映射前后守卫，新源码前后守卫，linker实际SHA前后守卫。分别保留version/compile/link命令、stdout/stderr、退出和timeout；不自动重试。当前审阅没有读取或重新验证实际254个compiler文件，后续原guard负责本次执行前后核对。

应用资格child自己的START至RESULT后采样须<120秒；外层还要求从launch至已终止直接child的实测wall<120秒、exit0、无timeout、inner RESULT/GATE PASS。不得只凭内层RESULT PASS，特别不能忽略最终fsync/进程退出超时。外层source admission/后置核验及最终EXECUTION_RESULT留存另有wall记录；代码没有把这些全部称为同一个120秒child区间。

最终cloud/h启动器、实际payload大小、Python/ld身份、继承rlimit、服务600秒合同尚未冻结或读到，必须单独审并取得root GO。实际ET_REL结构报告并不等于机器frame/最大栈证明；计划中的post-build object/call-path门须绑定本次object/library并经root读回，run_qualification参数本身没有自动执行这个人工门。该要求不由本静态GO豁免。

## 6. 结论与执行数

未请求改变固定名册或数值源；可进入root另行授权的render阶段，不能直接据本报告开始build或220调用。原始连续参考条件、每槽误差、整数±1/±2固定点、8槽拒绝而不截断均保持。即使有限资格随后通过，也不证明真实任务梯度、学习效用、owner持久权限、动态采用/路由、一般RSI或默认HIA服务上线。

本审阅：candidate imports=0，render=0，compiler f0=0，application f0=0，numeric qualification=0，Reader/model/data/Cargo/Git ref mutation=0。仅静态文本阅读、JSON名册计数、字节身份比较与本报告写入。
