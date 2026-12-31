# LayerNorm 参数适配器新增资格：独立静态审阅 V1

最终freeze为e4a4fa49b08613b7b5074c09410f858cdcd241579c6c5d78d6710c450ddbd552，1859 B。八份源/协议共80091 B已完整静态读并核身份；逐文件完整SHA与行数见FINAL_SOURCE_READBACK_V1.json。初读未冻结fixture/test与最终字节相同，operator相对已审R1 c72e363d…的diff独立重建后逐字一致。

64入口的计数、预期拒绝位置、F16/ZIP oracle和指定FD注入未见必败接口。但V1继承的operator在Popen已尝试而未返回handle的异常分支，仍可能把局部reaped usage标为完整child费用。根线程已接受此R1缺口并另版修复；原V1保留、未执行，不记为资格通过。

本轮0受审源码import、0资格或旧suite、0模型、0真实参数/旧NPZ读取、0HIA、0Git写入。仅静态读源、文件身份核验和文档生成。一次源读取在CreateProcess阶段因exec-server offline被拒绝；恢复后完成的是相同冻结源的只读核对。

## 精确计划计数

|组|instrumented入口|返回|预期拒绝|
|---|---:|---:|---:|
|F16手算模式|1|1|0|
|F32逐位保留|1|1|0|
|nonfinite与extent|10|0|10|
|header布局|16|2|14|
|ZIP/NPY布局|16|2|14|
|manifest与pin前门|8|0|8|
|small-file与I/O故障|7|1|6|
|完整路径负例|3|0|3|
|非空trace入口|2|0|2|
|合计|64|7|57|

这是invoke()包裹的64次入口，不是全部内部函数调用或Python操作数。7个返回分别是1个F16、1个F32、2个header、2个ZIP helper、1个小文件读取。没有完整extract/acquire成功路径。完整extract有2个直接负入口（短文件与非空trace）；完整acquire有3个直接负入口（缺pin、错误合成parent、非空trace）。acquire内再调用read_new_kl_patch/read_small不重复算到64中。

任何组中发生意外异常会标failed并结束该组，后续组仍执行；实际观测数和(9,64,7,57)不符会拒绝passed。计划数不是预先补写出来的实际数。

## 独立oracle和拒绝路径

F16预期值来自16对显式手算位模式，重复8次凑128元素；不调用生产promote_target来生成expected，也不使用浮点转换。覆盖±0、最小/最大次正规、最小正常、±1、2、1/2、最大有限及一个非二次幂正常值。比如0x3555=(1365/4096)精确对应F32 0x3eaaa000；max-half 65504对应0x477fe000。应称16种模式覆盖，不是128种独立值或全部F16枚举。

F32返回原始raw bytes进行逐位比较，包含signed-zero和正负最小/最大边界。8个nonfinite注入均在第64个scalar触发，期望attempted64/returned63；wrong dtype/extent在任何scalar登记前拒绝。

header的14个负例按实际源码门顺序可到达指定错误：count、顶层/嵌套重复key、字段/dtype/rank、bool/float维度、重叠、偏移洞、末尾余量、extent、同体积错误LN shape、metadata非字符串。洞控制同时扩payload避免先被end≤payload挡住；[64,2]保留体积，确实测试目标shape门。

ZIP由stdlib zipfile独立写出三个ZIP_STORED成员；生产parser是手写struct读取。NPY fixture用固定字面header和独立padding循环，不调用生产canonical_npy_header。negative mutations保持其他前置约束，在关键深层例中修复CRC和对应payload SHA：
- 改row ID后先修CRC/SHA，再到EXACT_ROW_IDS；
- 注入head infinity后先修CRC/SHA，再到NONFINITE_HEAD_PARAMETER，attempted1/returned0；
- 改NPY endian后修CRC，让CANONICAL_NPY_HEADER_OR_EXTENT成为目标拒绝；
- central前插一字节并修EOCD位置，使最后连贯布局门拒绝。
这些不都是靠外层SHA提前失败。重复文件名因第二central的filename-length/roster不符在ZIP_CENTRAL_FIELDS拒绝；它不证明一般ZIP攻击格式的完备覆盖。

## I/O注入与真实读取边界

两个close注入都先调用保存的真实os.close，再抛EIO；结束后逐一fstat确认EBADF，因此测试自身不会为模拟close错误而故意遗留这两个FD。mock.patch.object上下文恢复os.read/os.close，没有更改生产expected SHA、大小、布局或Tensor常量；前后deepcopy常量清单额外核对。该结论限这些指定FD和冻结控制流，不是对所有OS故障的普遍泄漏证明。

PREMATURE_EOF注入直接返回空bytes，保留read attempted/returned和0 byte/hash；错误SHA与close错误共现时主ParameterError保留，cleanup_close_errno另记EIO。类型/size失败和最后路径symlink也分清open尝试、实际返回与close。

完整extract只打开本轮短synthetic文件，size门在首次read/fullhash之前拒绝；完整acquire缺pin时不打开文件，错误parent例只读本轮合成manifest，未打开patch或checkpoint。真实28MB全流hash、两区间capture及完整acquire成功仍未被本资格覆盖。生产固定full-file/parent pins没有被替换来制造“合成actual成功”。

在所有计划路径按预期完成时，io_leaves静态汇总为9个leaf、9次open尝试/8次open返回、11次read尝试/11次返回、8次close尝试/6次返回；两次close返回缺失正是已真实关闭后注入EIO。file_bytes_returned和bytes_hashed均为4倍SMALL_SYNTHETIC_BYTES长度加1份合成manifest长度。此处只是静态推导，不填作实际资源记录。

## Operator与费用审阅

V1 operator 12105 B / 21d3dfada5ec0d2db7542ca21e52b8dce1ec8e88fcd20673485862dac8732139，协议6900 B / fc6f1cc13b253255600104bc08f7eb2b47d291dbc145c1acbb9d51d5a5fda8bd。全部执行源先核freeze，再逐bytes/SHA，cleanup另hard-pin。最终控制须9组通过、64/7/57、常量不变、source后读一致、exit0、无预算耗尽和无累积错误。-I -B及显式环境不继承PYTHONOPTIMIZE，命令未指定-O；本次assert控制保持启用。

正常owned监视在wait4 poll前后都判30秒截止，所以较晚观察到exit0仍拒绝。1600次poll上限及最多5秒cleanup没有无限等待。单affinity、AS256MiB、CPU10/12秒、NOFILE32、CORE0；FSIZE512KiB是单文件OS上限，日志各64KiB只是监视/验收门。controls256KiB、receipt128KiB。正常前后源160182 B加freeze1859 B及最大controls/两日志，共555257 B，小于Reader 1MiB累计门。

Reader已保留先在with内登记返回字节、close和上限门之后才计reads_completed的修正。其字节数不是全部物理I/O或stat系统调用。test-body成本在imports和fixture目录创建之后开始、结果序列化前结束；完整child成本需要wait4，不以body小计替代。

### R1：启动已尝试但未返回handle

child_start_attempted=1在Popen前设置；Popen抛BaseException未返回对象时process仍为None、child_started=0。原68fb cleanup/finalize_cost把None归为没有child，使complete_child_cost_available=true，并填RUSAGE_CHILDREN差和累计RSS。包装器未单独证明这个分支必为零执行或完整回收，不能只凭None作完整成本主张。

根线程已接受：独立修订应在此分支强制terminal_unknown=true、complete_child_cost_available=false、完整CPU/RSS=null，已观察reaped统计保留；未尝试spawn则0CPU/nullRSS。正常已取得handle的wait4路径正确。此项仅静态指出，未注入、未执行，也不表示任何实际运行曾走到该分支。

### C1：parent与cleanup成本

parent CPU/wall在最终JSON序列化前取数，不包含该序列化、receipt写入/关闭、stdout和父进程退出尾部。cleanup墙钟包含在child wall；父进程发信号、轮询、读取和cleanup循环的CPU属于parent，不能全部归入wait4 child CPU。V1协议相关句子需要这一限定；根线程另版补正文稿，不改V1历史。

## 范围判定

接受64入口合成设计、深层拒绝门、有限手算oracle、指定FD清理与常量不变检查。完整extract/acquire真实成功仍未覆盖，不能把7个helper返回当成实际来源取得。未来仍须绑定新KL参数pin、可访问原checkpoint和外部invariance证据。

V1保持原冻结与未执行历史；R1/C1按上述记录。新修订的独立diff结论另存R1_STATIC_ADDENDUM_V1_ZH.md，不把准备或静态接受当资格通过。

