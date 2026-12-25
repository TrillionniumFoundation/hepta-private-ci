# E96 60例独立资格入口（SOURCE ONLY）

## 唯一任务与实际入口

本包只接已发表的60个合成例，不改四核、driver v2或资格例。实际命令调用 qualification_owner.py；它在一个新H进程内调用 qualify_e96.execute，不创建子进程，不导入Torch，不读33个真实科学数据文件。H的180s/512MiB/CPU100是真正外层预算；没有本包自动串联E96科学或LP的路径。

固定新输出根为 /home/qian-qi/.cache/ndu-e96-qualification-result-282018167c22-v1。必须不存在；已有路径、失败或UNKNOWN均保留，不能换key重放。唯一key是 ndu-e96-finite-qualification-282018167c22-v1。运行前Root须发表本包并提供真实GitHub connector投影：observed_commit、normal_ref_full_content_and_blob_equal、verified_ref_update_succeeded以及source manifest SHA。这里没有git子进程，不要求或伪造exit_code。固定core dcdbfe2、driver c2aef8c、资格 a1f87e3 的完整身份已写入校验器。

## 资格调用和时间门

入口拒绝优化模式，要求 -I -S -B、little-endian、固定Python3.14.4及NumPy2.3.5。先用固定字节/SHA载入owner IO helper；其余本包helper从已核对字节编译。完整源码目录与三原包首末全量SHA一致。原60例及INPUT_PLAN只读；source-only冻结不是资格通过。

在实例化Output和调用execute前，e96_io的TOTAL_BYTES、FILE_BYTES、LINE_BYTES、STREAM_RAW_BYTES、ARRAY_BYTES统一设为4MiB；原值与实际值均保存。这里只缩小本次进程的资格写入profile，不改任何源文件或科学profile。

传给资格的外部checkpoint只读取单调时间：工作绝对150s，最终化绝对170s，从owner main开始计。没有FD打开/关闭或目录遍历，因此I17替换os.close期间不会误伤owner的额外文件。I17结束后强制核os.close原绑定；异常泄漏时先恢复原绑定、记录失败，不能通过。

入口前后要求SIGCHLD默认和waitid返回ECHILD；不把未知PID当自有对象处理。此处不启动子进程，也不声称单进程检查代替H的内核资源监督。真实H退出码、完整/持久/确认旗标、stdout/stderr双EOF仍由Root读取。

## 源码、运行库与费用范围

SOURCE_BUNDLES固定core11、driver17、qualification12个原文件，含各manifest。owner自身也按本包manifest完整核读，拒绝额外成员或符号链接。绑定原RETAINED_RUNTIME/EXTRA字节，首末核解释器、libpython、四个NumPy文件、全部已声明stdlib .py/.so与11个RNG文件；共710个文件身份/遍。固定目录清单再比较，不把新增文件忽略。

这些被核运行库文件声明字节和为每遍53,551,130 B，两遍107,102,260 B。这是源码预期的完成量，实际Book记录每次读取返回字节、失败、关闭和wall/CPU。没有声称所有NumPy或系统依赖都已逐文件固定；模块路径另要求属于三源包、owner、stdlib或固定site。Torch/model/reference_graph一旦被导入即拒绝。

Book只计显式owner元数据和保存结果读取，cap512MiB、4000次；每次按剩余额度分块，不把失败返回隐去。bootstrap的实际5778 B另列。Python导入、资格内部IO/算术、gzip内部工作分别保留其作用域，不借Book总数冒充整个进程的全部OS读量。全部工作仍计入H和owner wall/CPU。

## 保存结果与最终目录

资格返回后保存RESULT，回读其完整字节；保存的计划必须与原固定计划语义一致。独立checker比较60项的顺序、预定返回/拒绝、完整状态、每实例计数与A16合成offset，核17个fixture的最后实际SHA和唯一I02变更，再读取gzip的全部60行并逐行比较RESULT。此处不重新执行任何资格数学、模型或LP。

保存case gzip解压数据cap4MiB，额外1B EOF探针分列；每行返回量和探针尝试/返回即刻记录，异常时partial观察保留。它验证的是保存的资格流EOF，不是H日志EOF。

成功时严格文件集合由5个固定数据文件及17个fixture组成；写入OWNER_RESULT和MANIFEST后共24个文件。最终inventory重新包含这两个文件，强制总量≤16MiB、文件≤64、目录≤16。manifest列所有成员但不自列自身；最终完整集合等于manifest成员加MANIFEST。没有沿用旧S3的固定额外文件数假设。

OWNER_RESULT保存其形成之前的完整读取账本；随后OWNER_RESULT/MANIFEST全文读取的实际尾部账本在H stdout终态JSON中。所有最终写入fsync、完整库存检查及stdout flush之后再次检查170s，超时实际返回1。已写的阶段passed不能覆盖后置失败；只有Root读到实际H0与双EOF才能准入。失败期间不能完成的末端检查明确未完成。

## 尚未授权

REQUESTS仅是冻结请求，AUTHORIZATION_TEMPLATE仅说明Root应填的实际发布事实；都不是已派发回执。本包作者只做AST/字节归档和回读。资格通过也不能证明真实旧64字值可重现、新32列已计算、实际五门改善、泛化或全局NDU改善；科学owner和科学授权仍独立。
