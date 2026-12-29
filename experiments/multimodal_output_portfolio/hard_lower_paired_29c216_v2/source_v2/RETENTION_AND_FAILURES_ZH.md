# 完整返回与失败前缀

每个原 Recorder request/return、codec 内层回调、硬 emission、lower 数学 request/return/failure、原 live reverse 回调、native 原命令/返回/stderr/terminal，均接新 `Retention`。使用原 frozen `mm4_typed.Encoder/GraphView` 和原27类/1M节点/512分片/4MiB节点片/16MiB池限制；不创建 pickle，不扩大原图门。

新存储使用内容寻址 zlib3 原字池。每个池和逻辑 entry 都 create-only、flush、fsync、完整回读。完整 entry manifest 必须先 durable，才做 original-word/typed 比较；比较失败仍有原返回和独立失败记录。没有把队列 append 当 durable。

生成 seal 读取全部实际 emission 图，核每个 frame/packet/row/key、四个 payload 原 bytes、长度与 SHA，形成独立 seal 报告。full48/192、Direct32/128；未全通过就不给目标消费 ACK。source中的“保存”不表示先前未曝光目标。

`LiveTape` 中的运行进程、Python 模块、native factor/handle 不序列化或跨臂复用；其实际数学输入、原 native 协议 words、完整 primal/PB 投影、旧 registered tapes、参数和输出都由对应调用返回保存。native context/token 与这一次 fresh 会话绑定，不能据此重建老 primal。

独立进程 `finish_arm.py` 不调用 `admitted_classes`、live restore、Encoder 或科学算子。它完整读取所有 blob、所有逻辑图的每个节点/数组词/类型/别名、全部 payload seals，独立再数 native/Recorder/lower/target-export 的矩阵。只对小原返回做 inert materialize；大端点用 offset-indexed validate，避免复制成第二份大 owner graph。

JSON只是显式 public projection。Graph `parts` 原 tuple 从 JSON list 在唯一 schema 位置恢复；图自身的 tuple/list/class/原F64/Fraction/bytes/array 仍由 typed tags 保存。大整数和非有限失败值不通过宽松JSON丢失原词。

每臂 reader 将全部 math 输出封为 ZIP_STORED，完整成员 EOF/CRC/SHA 读回；不靠假定压缩率满足上限。reader 输出自身的原日志、读回 JSONL、归档全 inventory、状态和完整 source 前后身份。父 outer 再准入实际 reader 返回及完整 archive SHA，才继续下一臂。

父 normal 保存实际 argv/environment约束/进程PID/退出码/两个完整流/失败前缀。保留原 primary error 与 cleanup error 两类。超时、容量、SIGKILL、ENOSPC或日志上限可能造成不完整前缀，此时绝不标完整/通过，既有文件不删除，禁止静默重试。无实际结果时，不预填任何成功receipt。

最后输出有三个逻辑 artifact：Joint完整math ZIP、Direct完整math ZIP、父control ZIP。两个reader目录及其全读回日志原件也保留于实际输出树。control ZIP不重复装入数GiB arm档；receipt给完整两档引用。任何完整归档失败不改写为成功 normal。

## V2 目录与文件 durability

新目录逐级 create-only 后同步子目录及其父目录；blob、entry、comparison、seal、INDEX 与普通控制返回均先 file fsync、父目录 fsync、完整字节回读，才可返回成功。未改的 helper 生成 NPZ/日志经 Writer.adopt_existing 再同步文件和父目录。reader journal 新目录项和最终 ZIP 同步后才授予成功。任何同步失败传播为原失败，不返回 durable ACK。新增同步成本落在原 wall/CPU/磁盘上限内；没有完成保证，也不放宽科学矩阵。
