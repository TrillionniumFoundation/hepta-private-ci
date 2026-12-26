# RB21 v2：完整写入与有界阶段持久化

## 修订对象与首失败

v1源码固定提交 ed4f87089380586f37479aa8883461f1060bc26b，资格逻辑作业
1a2b12740e0-d253-2d36d。root已报告完整只读核验86个原归档成员。
原child在60秒等待后被杀，exit−9，outer exit1，原117434B ZIP SHA
f8f6eb06f45749c765527f7d2e3acea318ef738b86155723e126f81df8aeb202 永久保留为失败。

已保存P01–P10及R01–R08的18个pass，不等于21组整体通过。最后完整参考行是
G_IMAGE_A:reference:242；无G01/G02/G03或FD终结论，无science PROCESS/RESULT。
作者没有重新打开该ZIP或重新运行任何已付数值，本修订中的来源记录明确注明root读回。

v1每个primitive事件都fsync，参考表和数学调用密集产生小同步操作。
本次不声称已测得哪个环节占用多少时间；新记录器加入独立wall/CPU计时，
以便实际下一次完整资格中观察。不得把过去无计时的瓶颈推断写成测量值。

## 完整性不变，durability语义明确改变

每个原request/return/error/CHECK事件仍用原plain/encode逐字格式构造，并立即完整
write_all。没有抽样、删记录、重新计算、摘要替代原值、压缩或延后原始写入。
短写继续循环；零/无效进度抛错；实际已写尾和逻辑生成量分账。

原primitive事件不再各自fsync，返回只表示“完整written”。以下明确边界做journal
fsync和完整待确认段逐字readback：

1. Suite.call的请求已单独保全后、进入函数前。
2. Suite.call完整返回或异常已单独保全后、后续判断前。
3. 每个CHECK_BEFORE_ASSERT的完整details写完后、assert前。
4. close finalization。

独立full-SSE/edit/math调用在此是原样保留的primitive；完整参考表的科学检查
作为阶段边界，不再每行fsync。其若在表内失败，已写prefix仍保存，但最后没有ACK
的尾不被称为已独立durable。源码不会因为某个old pass而跳过新资格计划中的调用。

每个boundary从上一verified offset开始读取全部新字节，非抽样；累计SHA必须等于
所有实际写入字节。先成功fsync/readback，再创建独立durability/NNNN_ACK.json，
该ACK也完整write/fsync/readback，计入原16MiB。ACK只声明其记录的前缀。
结束时另对整个journal流式SHA/长度完整读回；即使final boundary或ACK失败也尝试这一步，
但先前失败不会因后来读回成功而消失。所有close错误留在PROCESS/FAILURE并要求非零终态。

“complete_events”表示完整write，journal_fsynced、readback_verified和ACK数量分别报告。
只有完整实际child exit0、RESULT/PROCESS成功、无finalization errors及外层完整归档
均成立，才允许完整资格PASS。

## 预算、数学及成本

21项（18原评分/拒绝+3Gaussian）、12个中心差分、全部mu/sigma/h、容差、2926个named
math返回、独立完整SSE及对齐数量、执行次序、candidate scorer和CDF reference均不变。
只新增以下非科学工作：

- Store encoding/write/fsync/readback/hash计时，分别记录monotonic_ns和process_time_ns；
  失败尝试也计入。readback计时含其比较/读数据hash。
- SSE循环每1024样本协作检查，数值entry/return、text entry、math entry/return及
  已持久化调用/检查边界的协作检查。原整数加乘及F64数学表达式顺序不变。
- 完整段readback、ACK文件与最终全journal验证。

timing仅覆盖Store，不包含最终控制JSON及outer源码快照/manifest/archive；
另记录Store总wall/CPU。它不是全部CPU指令分解，也不是未计部分免费。write区段包含write_all内的计数、pending-buffer及hash回调，不冒充纯系统调用延迟。

50秒cooperative、CPU40/45、AS256MiB、FSIZE32MiB、Popen等待60秒、
h外层90秒/CPU100/512MiB/nice15、16MiB原件、2MiB单记录、
128KiB控制预留及32MiB归档事后门全部保持。
阻塞os.write/fsync/read本身不能被cooperative Python探针抢占，实际外层等待仍是最后上限。
本修订不保证固定时间/容量足够；若失败，仍保留第一失败，不加时、不减矩阵。

## 新独立纯I/O资格

单独role io，固定6项，不调用21数值矩阵：

IO01 分段write_all得到完整10字节，账户2/1/7；
IO02 三字节后返回零进度，OSError且仅三字节prefix；
IO03 三字节后抛异常，原异常和同prefix；
IO04 两真实journal事件在primitive阶段无fsync，边界后完整原字相等及ACK，最终全读回；
IO05 真实ACK首次写至多三字节后注入异常，不增加ACK成功数，保留短文件，
后续close可做新边界但原错误不被删除；
IO06 在自己fixture的journal覆盖一个字节，边界和最终整journal验证均拒绝，
保存原字及故意损坏原件，不把后者当生产数据。

fake writer请求/进度/异常和真实Store返回在各断言前完整保存。
三个fake writer共7次确定调用；真实ACK故障有2次注入writer调用。
所有fixture Store与外层记录器共享同一16MiB字节账本，不能各获新配额。
write_all仅新增可选writer注入参数，生产默认仍调用原os.write。
cases/异常完全由明确fixture固定，不改变科学返回和误差门。

io使用相同实际50/60/90s及其它资源上限；源码只导入记录器，拒绝scorer/Gaussian等模块已导入。
root须先核此角色实际exit0、完整档和六项原值，才另授权qualify。
监督器没有从io自动启动qualify的路径。

## 执行边界

完整v2目前尚未执行。下一次资格必须由root全文审阅、实际Git冻结后明确授权。
qualify是新版本完整21矩阵，不冒充v1断点恢复，v1已付成本不退款；
io是新增的独立故障门，不当作原21或Gaussian数值已通过。
原v1所有源码/结果不覆盖。不新引入NumPy，不新模型/RNG/硬codec/训练，
不运行完整PCM大表。当前允许的工作只有源写入、AST/compile和SHA/差异/封装。
