# v6：按固定 archive 清单确定文件数 profile，并补命令收尾门

## 保留的 v5 事实

v5 prepare H1a2a5a6650c-d253-172e0 与 core metadata H1a2a5a8d509-d253-17311 实际成功。state H1a2a5ace8ef-d253-17340 实际 exit 1，Cargo returncode -15，首个原因 FILE_COUNT_LIMIT；外部完整持久确认及双 EOF。原结果不改，0 build、Native、旧 tests。
失败中的 47,163 是最后一个完成的采样，不是越界终态；另一次只读完整观察实际为 58,089 非目录项、11,423 目录、1,784,735,919 apparent B。该观察也不等于完整依赖闭包。

## 实际全 archive 上界与显式余量

唯一 H1a2a5c016a6-d253-1746c 读取原固定 1,305 archives，全部压缩 SHA 相等；没有提取、Cargo 或网络。
压缩实读 266,671,460 B，解压遍历 1,702,922,752 B；75,905 个成员全部 regular，0 链接/特殊条目，隐含目录 13,434，成员逻辑字节 1,640,766,378 B。费用及原件身份见 ARCHIVE_METADATA_RESULT/RECEIPT。
每 crate 另留 .cargo-ok/校验元数据两个文件，registry 为 78,515；加原 cache 2,511、当前五 Git checkout 4,777、原 harness 47、phase/control 1,024、Git 元数据 1,024，共 87,898，限额向上取整为 88,000。
两个 1,024 是公开的有限余量，不是 Cargo 任意输出上界；再多仍会停止。不能保证 metadata 成功，更不能据此保证后续 build。
state 中断 lock 的匹配子集只有 52,133 成员；本候选不把失败 lock 当完整闭包，使用全部 archives。
Git 五个固定 DB 名均有当前 checkout，revision 目录前缀匹配原 Native 锁；HEAD 是符号引用，本次未跟随验证真实 commit 或 tracked 内容。观察得到 4,777 文件仅用于 profile，完整源对象正确性仍由现有后续接口边界保留。
目录仍 50,000、采样 6 GiB / 最终 8 GiB、全部时间/RAM/CPU预算不变。成员字节、固定 cache 与当前 Git 大小说明预定源码占用仍在原字节预算之下；未知展开/编译增长、峰值内存与实际时间不能记为零或宣称必成功。磁盘限制仍是采样/最终门，不是总目录内核 quota。

## 唯一运行文件改动

source/bounded_process.py 将文件数 gate 改为 FILE_COUNT_LIMIT=88000，目录 gate 不改。
另增加 final_command_check：child 已收尾、stdout/stderr fsync/close 且身份读回后，在同一最终单调时点核命令和程序 deadline。必须严格小于两截止点且 guard.check 无异常；最终超时即使 child 返回 0 也不成功。
原 actual returncode、流字节/EOF 与首个 stop_reason 保留；final_postcondition 与 timed_out 单列。正常收尾后 extra check 为父进程少量标量操作，0 新 child、0 新 scan。
elapsed_seconds 截至最终核验；随后结果持久化另计阶段时间。预算未延长，TERM/KILL/排空契约未变。此修复是静态发现的缺口，不宣称旧 v5 已发生未检出的实际超时。
isolate.py、owned_copy.py、supervisor.py 与 v5 原字节相同；/dev/null 对象 WRITE_FILE 例外也原样保留，没有扩大 /dev、其他目录或网络权限。

## 执行状态

当前仅冻结/AST/字节归档；新 root/key 后缀 v6，REQUESTS 仍 authorized=false。根审阅发布并逐阶段给实际 AUTH 后才可运行；失败/UNKNOWN 不重放。
本次未创建 AUTH、未 prepare/metadata/build/Native/旧 tests。builder 后继将消费相同 final_command_check，但需要 v6 三阶段真实成功及单独授权。
