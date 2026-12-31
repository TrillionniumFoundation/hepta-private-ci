# R7 全时间积分：单次执行包装

科学源固定eec4948988c72c1082fa271c636d99f59db68a72。本包装仅准备，未计划或执行科学；科学源和包装分别经root审阅放行后才可提交唯一请求。

## 身份与一次入口

拟用request为hcsn-ctmc-uniform-r7-20261231-v1。builder核对9个固定科学目录文件及child/controller两组件SHA256，只做AST并生成≤256KiB明文载荷，无科学模块导入/区间求值/参考查询。

child直接运行固定qualify.py --output，科学仅依赖标准库，不要求或导入NumPy。所有参数/门/预算均绑定原源，不由wrapper改写。controller将科学manifest内相对路径接到固定仓库前缀，核对所有源；科学结束后再次核对arithmetic.py、model.py、qualify.py和SOURCE_MANIFEST.json的实际SHA。前后任何不符拒绝。

固定输出目录、ZIP或收据已存在即拒绝重跑。一次Popen、一次管道许可；无备用child。unknown_popen_return且没有child对象时必须child_termination_confirmed=false，只有从未进入创建尝试才可确认无启动。

## 实际资源及父亡

保留已审R5资源/生命周期逻辑。child独立session，验证父PID/start_ticks，安装/读回PR_SET_PDEATHSIG(SIGKILL)并处理设置竞态。在科学导入之前，child设置并读回AS=1GiB、CPU185/190秒、单文件64MiB、全部线程同一CPU；wrapper额外保留glibc FE_TONEAREST/binary64环境检查，科学值仍只使用Decimal。

父预算B=max(256MiB,ceil(VmSize/64MiB)*64MiB+64MiB)，B≤4GiB，实际设置并读回；CPU为已用时间上取整后+60/+65秒，文件限额64MiB，父子同CPU。总地址合同是B+1GiB，provider/cgroup实际限制另记，不称总1GiB。

父暂留继承硬上限仅为child设置资源；child ready阻塞时父收紧自身硬限制并写RESOURCE_HANDSHAKE，然后只发一次许可字节。child重查活父/PDEATHSIG/握手才进入科学。父死亡终止child，不保证未落盘RAM可恢复。

## 整体截止与回收

240秒含解码/物化、科学、结果读取、校验、压缩及hash；科学本体180秒。child软截止min(child开始+225秒,整体−15秒)。父TERM/XCPU/XFSZ/ALRM走owned kill/reap finally，仅处理身份匹配的自身child group。

UNKNOWN只恢复原request，不重派。整体截止后只许有界强制回收/最小失败记录，不继续科学或压缩后宣称成功。外部监督器清理额外成本另报；child回收不等于provider资源释放，仍需正式inspect/collect。

## 三层验收及完整失败

本轮没有R5内层ZIP。controller核对科学RESULTS、其EXECUTION_RECEIPT与自身最终收据：源码manifest身份、UUID、RESULTS长度/SHA、6配置/12项qualified、实际原门上界、6项sanity、预算started=completed且failed=0、science_seconds≤180、0新增金融/Gaussian参考/路径/网格链。科学字段是acceptance；不能将wrapper的accepted字段与之混淆。

所有实际输出直接归档CTMC_UNIFORM_RESULTS.zip，并写CTMC_UNIFORM_RECEIPT.json。32MiB归档门及240秒包装门均须通过。false/unknown仍保存现有原件、资源、stdout/stderr、初始状态、PROGRESS与失败。PROGRESS仅摘要；OS强杀时未落盘节点/事件明确未知。

准备、派发、科学、保存、压缩、恢复分别记账。当前只有AST和载荷构建；没有provider plan/execute。任何科学源或包装修订需新身份和静审，不贴用旧结果。

## 导入状态的记录修订

准备v1在科学执行前保存的scientific_module_imported=False未在最终收据中区分时间。v2明确为scientific_module_imported_before_gate，并在gate前实查arithmetic/model均未加载；入口尝试另记entry_attempted；finally实查两模块在sys.modules中的存在状态。成功收据要求前者false、入口已尝试、两模块最后均存在。不改科学源、参数、门或资源。v1仅AST准备，未plan/execute，其记录保留于PREPARATION_HISTORY.json。
