# original379 源生成 R2：同字节、流式身份核对与阶段观测

## 范围与旧失败

本修订只准备源生成。原数学 author、原九个整数 helper 的来源、2432-bit 算术、379 行定义、21 个未来病例及全部 SDK/VM/native 资格协议保持原字。新源根为 /home/qian-qi/HeptaRuntimeTasks/wsp-original379-u2432-bd719729-v2；新生成身份为 wsp-bd719729-original379-u2432-generate-v2。Root 独占实际派发；模板 generation=false、science=false。本包制作没有调用 Node、author、参考、SDK、HIA VM、native 或模型。

v1 的权威外部结果为 job1a2d5a1f23b-2493-d93、timed_out/exit124，两流均为空，未产生 GENERATION_RESULT。其 guard379.core.json 已完整取回：449248 B，SHA256 671d8b2aa779b0eb3e794e567949a519250e72071a8b6568374c57a5f9bae4c8。该文件存在不把旧任务升级为成功，也不定位最后停在哪个同步系统调用。旧失败树 b2e22c733e7d518b4ed1a14bc2918e991b131241 与旧源树 e6725d427d435f5ee91964e8372a912ed9015052 原样保留。没有重放旧 key、没有旧输出续跑。

旧 Node 进程用 readFileSync 整体读取约125 MB 的可执行文件。R2 删除这两处大 Buffer 读取，改为65536字节缓冲流式全文件哈希。这是明确的内存使用修订；现有证据不能证明大 Buffer 是 v1 超时原因，不能声称修订已经提速。

## 固定来源与生成不变性

数学 author 保持23453 B / 74068740177f8d3b0b6e0c491441cc0118316ca3a9d1f007bea21ee3a4537c75。原 helper Core 保持292299 B / bf363eb7326bf4539264d692232a25ea76f539b378c01e14a0cf4adbf0850b49。

仍恰好一次 script.runInContext，函数调用名和输入 Core 字符串不变。仍检查20函数、无 exports；前三个原字对象下标0/3/4不变，另外六个 helper 仅原既定8→38、16→76及函数/调用名替换。该校验整段相对v1逐字不变。R2 在任何 Core 文件写出前额外要求完整序列化的字节数和SHA等于已保存v1 Core。相等是来源一致性条件，不是编译、借用ABI、算术或原生资格。

## Node 身份与资源

固定 Node 为 /usr/bin/node、124827920 B、SHA256 fde6a4bf8d0562f7751d1a2d6cb9b417c4cfe107bbcb0aa3e9a24e125e348f48、版本v22.23.3。Python执行器保持既有3.12.3复制件及其8020928 B / e50d468e8b0adfb05733f5b87b3cff34829c4a8c1aea50c865aa8bdfe4bb150f。

Python launcher 在exec前使用64 KiB块完整验证Node一次；它不创建子进程，exec后保持同一PID和CPU限额。Node随后只打开一个O_RDONLY|O_NOFOLLOW FD，持有到完整源后验之后。其前、后各一次全文件哈希都从显式偏移0读取到恰好124827920字节，再验证EOF。每次读取前后都核fstat与lstat的dev/ino/size/mtime/ctime相同、regular、canonical命名路径不变；第二次还必须等于第一次记录的同一FD/名称身份。总共三次完整Node字节哈希，成功时共374483760字节，不隐藏在元数据零成本中。其余源文件保持完整前后SHA，并补命名路径与FD身份一致。

限制不增加：Node工作检查点10秒、author vm timeout最多8秒；外部完整进程20秒、CPU soft/hard15/16秒、cgroup≤1CPU/256MiB、nice≥15、Node old heap128MiB。Python和Node同一CPU总账。工作检查点不能异步中断同步read/fsync；只有Root绑定的外部20秒终止覆盖所有阻塞与退出。未采用60秒替代，不存在自动延时、重试或备用身份。

## 阶段观测与成本口径

Python最多24行/8192字节，Node最多128行/65536字节；每行JSON，固定phase/event、相对单调纳秒及相同原点的用户/系统CPU微秒。各程序stderr上限2048字节，错误类型/消息截断。两个程序时钟原点不同，不能直接将其累计时间相加；Root完整provider时间单列。

Node记录admission、Node前哈希、cgroup、review/freeze、整源前验、output创建、intent写/fsync、author读取与唯一调用、结构/helper校验、Core序列化、Core写/文件fsync/目录fsync、Core回读、整源后验、Node后哈希和result写/fsync。begin在操作前写入stdout，returned只在该操作返回后写入。因此超时可以保留最后进入阶段，不能凭未出现returned推断内核操作从未产生部分效果。stdout使用同步有界写且不做额外fsync；Root必须收全两流与外部日志持久状态。观测本身也有真实成本。

result内elapsed/CPU/counters明确为result写入之前的前缀；末条stdout包含result完成后的计数，仍必须与外部exit0/full/durable/terminalconfirmed共同成立。写/哈希attempt与returned分列，失败不补计成功；partial IO与未返回fsync不伪装无写入。

## 原件保存与后续门

generated_once必须原先不存在。输出仍O_EXCL|O_NOFOLLOW、0600；成功文件完整write循环、文件fsync、目录fsync、Core原字回读。普通异常仅在仍有工作余量时尽力写失败文件；超时可能无FAILURE。无论是否有结果文件，保留整个新源根、生成目录、admission、launch intent、两流和权威终态。不可凭JSON成功代替外部成功。

后续编译/VM/native/私有输入代数依旧全部false，需要Root另行冻结实际Core与原21病例/完整oracle/资源。本次生成不能赋予接受权，也不改变原owner/CAS/AlwaysRestore。
