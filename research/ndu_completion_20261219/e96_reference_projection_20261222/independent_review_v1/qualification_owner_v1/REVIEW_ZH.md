# E96 小资格 owner v1 独立静态审阅

## 结论与范围

已完整读取固定 owner 的 15 件 / 252864 B，四个 Python 共 636 行；190225 B 的 RETAINED_RUNTIME_EXTRA 以同一 version 的三块完整读取并核整件 SHA。14 件小文件最终全文回读与初读相同，大清单最终 file_info 的完整 SHA、大小、version 相同。仅静态阅读、接口推导与文本身份比较；没有 import、AST、资格、模型、LP、HIA、Native、进程派发或 Git 操作。

当前 v1 有一项明确的发布回执接口阻断（F1，Root 首先指出，本审阅在源码独立确认）。除 F1 外，以下所列入口、资源、错误处理与保存结果路径未见另一个确定阻断。不得将本报告写成实际 60 例通过；修订后的实际发布投影仍须由 Root 生成并绑定。

固定源：
- SOURCE_MANIFEST.json：1820 B，SHA256 4d797142e3c24d383d261d0e91f3ae7e1d2dc35eacea5df55a0c350928ae2318。
- REQUESTS.json：981 B，SHA256 73318ab073b8df1b343a47672f10f505ba0bd28e173168cbb1b0d3104b89a729。
- 完整绝对路径和逐件身份见同目录 READ_IDENTITIES.json。

## F1：GitHub connector 读回不能满足伪造的 Git CLI 退出条件

e96_qual_owner_gate.py::publication 要求 actual_ref 精确等于 {exit_code:0, observed_commit:commit}，并要求 exit_code 是 Python int。AUTHORIZATION_TEMPLATE 四组投影继承此字段。Root 已明确实际四组来源是 GitHub connector 在正常 branch/ref 上的完整内容与 Git blob 回读，没有对应 Git 子进程及 exit_code。这个真实接口无法在不造值的情况下满足当前门，因而 v1 不应执行。

最小修订应只将该 projection 及对应模板/说明改为实际 connector 语义：明确传输方法、正常 ref 的实际 observed commit、全部固定内容/blob 相等；继续核四组 manifest SHA、原三包已发布 commit、owner 实际新 commit。不要补造 exit_code，不为填字段额外启动网络或 verify 进程，也不要放松完整原件检查。旧 v1 保持封存。此项是源码/输入契约问题，不是一次资格执行失败。

## 已核的具体闭合条件

1. qualification_owner.main 在导入实际资格模块前核固定 owner/helper 字节、AUTH、四个完整源码包和声明运行库；使用 -I -S -B、固定 Python 3.14.4、little-endian、未优化模式。唯一新输出根必须不存在；SOURCE_BUNDLES 闭合 core 11、driver 17、qualification 12，连 owner 15 共 55 个源码文件（均含各自清单）。不改这三包、不自动进入真实 E96 science。

2. execute 前先把 e96_io 的 TOTAL_BYTES、FILE_BYTES、LINE_BYTES、STREAM_RAW_BYTES、ARRAY_BYTES 五值全设为 4 MiB，再构造 Output；原值和实际值均记录。外部 guard/work_guard 只调用 time.monotonic，不操作 FD。I17 替换 os.close 时不会被 owner 回调额外开关 FD；入口 finally 比较并必要时恢复原 os.close，任何未恢复仍锁存失败。

3. IO Book 的显式元数据/保存结果读取有 512 MiB / 4000 次界，每块按剩余限额返回；canonical、O_NOFOLLOW、regular/nlink、大小、SHA 和打开前后 fstat 元组均核。close_once 在关闭尝试前清除所持 fd；读取首错与关闭失败分列，关闭失败不覆盖已有读取首错，wall/CPU 由嵌套 finally 记录。bootstrap 5778 B 单列，Book 不冒充导入、资格内部读写、gzip 或整个 OS 的总 IO。

4. runtime 门前后核 710 个声明身份 / 每遍53551130 B，包括解释器、libpython、四个 NumPy 文件、703 项额外 stdlib/RNG；额外目录清单也核，不能静默忽略新增 .py/.so。固定 NumPy metadata 的 nlink=10 是现有 profile 的实际执行门，审阅没有新探测或声称它在未来执行时已经满足。协议明确不是全部 NumPy / 系统依赖的逐文件来源证明；模块来源另外限于已声明源码、stdlib 和固定 site，Torch/model/reference_graph 禁止导入。不要扩大此运行库绑定范围。

5. 成功条件需要真实 execute 返回、writer 无错误、完整 RESULT/计划保存回读；saved.check 核固定 60 项顺序和结果（15 返回、45 明确拒绝）、注册算术计数及唯一 A16 counter offset，17 个最终 fixture / 18 个事件 / 唯一 I02 变更、6 次合成 NPZ admission。完整 case gzip 逐行与 RESULT 比较，数据上限4 MiB，额外1 B EOF探针独立记账；没有重算资格数学或真实模型。这是保存结果的流 EOF，不能替代 H stdout/stderr EOF。

6. setup 后各失败由 failure() 锁存首错，其余清理错追加；不创建或杀死子进程。入口前后以默认 SIGCHLD + waitid 的 ECHILD 检查无子进程，出现 live / zombie / 其他观测均不能通过。sys.path 原值恢复，fegetround 前后要求 RN-even；没有声称 NumPy 初始化不含内部 RNG。

7. 成功预结果集合恰为5个固定文件+17fixture。OWNER_RESULT、MANIFEST 写入 fsync 并完整回读后，再扫描包含这两件的最终完整集合：24 文件、总量不超过16 MiB、文件不超过64、目录不超过16。没有遗漏元数据后文件数检查。工作150 s / 最终170 s 从 main 计；最终扫描、stdout flush 后再次检查期限，超时返回1。先写入的 passed 阶段快照不能覆盖最终 H 非零。

8. OWNER_RESULT 读写之前的账本与最终两件完整读取的尾部账本分开保存；最终 stdout 包含完整库存和尾账。external_stdout_stderr_EOF_verified 明确 false，最终仍须 Root 读取真实 H exit0、complete/durable/terminal_confirmed 及双 EOF，才能形成实际成功。请求仍为180 s / 512 MiB / CPU100 单 H 进程，审阅未派发。

## 不外推的内容

本报告未执行60例，也未证明真实 E96 旧64字值复现、新32列梯度、实际五个科学门、模型质量、泛化、整数 q+ 可微或全局 NDU 最优。后继 science owner 尚不在这次四模块审阅范围内。有限资格已经单独静审的 oracle/计数仅按其冻结计划消费，本报告不重做或扩张那些计算。
