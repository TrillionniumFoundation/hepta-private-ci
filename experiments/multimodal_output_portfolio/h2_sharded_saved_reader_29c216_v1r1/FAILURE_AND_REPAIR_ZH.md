# V1 PLAN 首次失败与 R1 的有限修复

## 结论

本次确定修复的是未受逐项检查点保护的整树 eager 枚举，以及失败 inventory 用 work 回调关闭而遮蔽 primary error。新实现降低可从源码计数的 metadata 查询与库存同步次数；不声称已找到 wall 的唯一来源，不预报 R1 正常作业成功。

旧 V1 原件不改。新 R1 源、namespace、key 与授权均独立。旧 H2 数学结果、全部旧 file/SHA/alias 和分片定义保持；本次作者没有执行任何 reader 或模型。

## 一、真实失败边界

原 ERROR 的第一段 traceback 位于 `snapshot_tree` 的第一个 `checkpoint()`，第二段位于 `finally: inventory.close()` → `Journal.flush()` → 同一个已经永久关闭的 work 回调。PROCESS 的 work_expired 为 true，preservation_errors 为空；receipt passed 为 false。原小归档完整保存了这次失败，不把原 H2 数学改成失败。

receipt 列出的 `INPUT_FILES.jsonl` 与 `JOURNAL.jsonl` 均为 0 B。因此本次没有形成库存行，也没有库存行的周期 fsync。源中的 `sorted(root.rglob('*'))` 在 loop body 及第一个 checkpoint 之前全部求值，前面还有 47,363 个完整 graph header 读取；原过程没有独立子阶段时间。

原 wall 338.3202474389691 秒、CPU 4.3995+2.169916 秒，仅证明 wall 与 CPU 不同。调度竞争、冷 I/O、遍历/查询、前置 header 读取均可能贡献差值。原 configure 绑定允许集合最小 CPU；R1 保持该策略，并记录完整允许集合，不能把资源竞争偷换为已测磁盘成本。

## 二、遍历完整性与顺序证明

每个目录的全部条目均通过 `os.scandir(fd)` 枚举，逐项执行 checkpoint、no-follow stat 和类型/单链接门。目录 fd 前后身份相同、子目录进入身份相同；未知类型、符号链接、重复目录 inode、资源门触发均是失败，不是被略过的条目。

同一目录内对所有名称统一排序，随后按序处理文件或递归该目录。对任意两个不同文件，删去公共祖先后，首个不同路径分量的字典序决定全路径的 PosixPath 排序；本次 DFS 也在该分量处作同一选择。因此文件输出顺序与旧 `sorted(PosixPath)` 去掉目录后的顺序相同。不能改成“所有目录先于所有文件”，也不能用 `name + '/'` 作为目录专属比较规则。

每个原文件仍输出完整 name、原五元 stat 与完整 pin。expected evidence 集合完全相同，原 INDEX count/byte sum 全部核验，side 文件仍全 SHA。最终 join 仍对完整库存逐件 stat，再做完整现存文件集合对照；原 inode/alias 和全内容分片证明没有被 compact summary 取代。

这是一份 root-owned、无并发写入原件的准入，不是恶意可变文件系统上的原子快照。目录数 240,000、深度 128 是显式资源拒绝门，不意味着只读取头几个目录。

## 三、关闭与原错误的支配关系

runner 在调用 make_plan 前持有 inventory。正常路径在工作期完成全树检查和 inventory.close 后才形成 PLAN。异常路径从 make_plan 直接向外传播，不在内部 finally 再使用 work。runner 记录该 primary traceback，再用同一 Budget.close 回调封存已经打开的 inventory；任何关闭错误只作为 secondary 保存。

Budget 的绝对截止公式、CPU/AS、normal 上限均未增加。独立 `ReaderDeadlineExceeded(RuntimeError)` 不属于 OSError，不能被通用目录 OSError catch 误当成普通扫描异常。到 closing 截止仍直接 `_exit(124)`，所以没有关闭后重新进入昂贵归档或补给另一个 60 秒的路径。

缓存 `closed_pin` 只是在同一个不可变新输出文件已完成 fsync、目录同步、完整 SHA/EOF 后复用该次真实返回；后续 archive 仍全量重新核每个文件。它不是 pending group ACK。若首次关闭没有完成完整 pin，不能复用一个虚构成功。

## 四、复杂度改进的准确范围

原 snapshot 对普通文件有 is_symlink/is_dir/lstat 三项显式 metadata 查询；新 walker 的一个 no-follow stat 同时提供三个判断。扫描目录与内容读取的系统行为仍依赖真实 host。新目录排序的比较总量为 `sum n_d log n_d`，不超过全树 `E log E` 上界；不会先把整树 Path 清单排完才第一次检查期限。

仅 inventory 块从 128 行增至 4,096 行，字节阈值仍为 1 MiB，64 MiB 总门不变。给定至多 240,000 行，阈值触发及末尾同步至多 123 次，创建同步另计；原相同静态上界是 1,940 次。普通返回日志仍按 128 行/1 MiB。完整写入次数、每行字节、末尾 full SHA/EOF 和 archive 全成员核对没有减少。

新 source 记录最多 14 个阶段 begin/end，分别同步进普通 JOURNAL。当前 phase、已完成 header 数、已列/已写库存数也进入失败 PROCESS。下一次实际若仍耗尽预算，可以据这些原件定位更窄的阶段；不能为了提前宣称可运行而延长时间、删掉 header 或把完整目录假装成已通过。

## 五、下一步准入

新包只做源码、身份、AST 和完整源 ZIP 的本地静态封口。根与独立同行审核后，由根唯一安装并执行新的 PLAN。没有把 195,073 个原件再次扫描作为作者“测试”，没有复制或重算旧科学结果。旧 failed PLAN 的 key、四原件和小失败档身份都独立保留。
