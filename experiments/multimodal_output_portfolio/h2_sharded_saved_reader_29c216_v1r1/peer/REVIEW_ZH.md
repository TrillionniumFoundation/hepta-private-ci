# H2 sharded reader V1R1：独立限定源码同行审阅

## 结论与绑定

**ADMIT_LIMITED_SOURCE_DELTA：在本报告实际全文阅读的修订范围内，未发现确定的新执行阻断；可以由根按原资源门办理一次新版本源资格及 saved-data PLAN。** 这不是已经成功执行 R1、已经验证全部 H2 图或已经证明 300 秒足够的结论。作者源保持原字。

审阅绑定 `ndu_h2_sharded_saved_reader_v1r1/SOURCE_MANIFEST.json`：12,168 B，SHA `833bed02e1341559eb01212dff579dc26f002c0c471fa947ca1f747046581d57`。本机独立核对 75 个 payload、76 个完整 ZIP 成员及 packet base64 原字；46 个旧成员逐字继承、15 个旧成员变更、14 个新成员。432 项身份、集合、AST 和原失败字段检查通过；24 件 Python 只做 AST/compile，没有导入它们或执行其中函数。细项见 STATIC_CHECKS、AST_CHECKS、INHERITANCE_CHECKS。

原 H2 数学成功、旧 1,800 秒 reader/outer 失败和旧 sharded PLAN 失败三种状态均保留。它们不是同一层门。原科学数据、INDEX、分片上限、graph 全量验证及最终 causal join 没有因本次源审变成已通过。

## 实际阅读边界

全文阅读九件当前源：h2_saved_inventory、h2_saved_plan、h2_saved_io、h2_saved_runner、h2_saved_completion、h2_saved_contract、h2_saved_admission、root_plan 和 prepare_install。全文阅读 FAILURE_AND_REPAIR、PROTOCOL、RESOURCE_AND_INHERITANCE、ROOT_USAGE、HANDOFF，以及旧 PLAN 的 ERROR、PROCESS、RESULT、receipt 四原件。

另逐项核全部新旧文件身份，并用 AST 验证 groups、graph_cost、contract 的全部旧资源/数据常量及 paths/path_key/expected_counts 未变。新 PROFILE/NEW_ROOT 与 inventory 策略是显式版本变化。46 件继承文件的逐字身份不等于本轮重新全文审其全部数学；inert graph/native saved parser/科学全局关系继续引用原 V1 已封审阅。本轮没有重新读取远端 195,073 个 evidence 文件。

R1_SOURCE_DIFF.patch 核完整文件身份，但工具的单次大输出曾截断；本报告不把该截断输出称为全文 patch 阅读。相应活跃修订已通过上述完整当前源和独立旧新身份/AST 对照审阅。一次探索用 metadata 小脚本把 manifest 的 dict 当作 list 切片，返回 KeyError 后停止；随后正确按 dict 核对，全检查执行成功。该错误不是候选/reader 执行，也未改任何输入。

## 旧失败的确切解释

旧 PLAN 原件记录 work_expired=true、wall 338.3202474389691 秒、user/system CPU 4.3995/2.169916 秒、RSS 347,836 KiB。receipt 明确 INPUT_FILES.jsonl 与 JOURNAL.jsonl 都为 0 B。ERROR 的第一段位于 snapshot_tree 的首个 checkpoint；处理该异常时，make_plan 的 finally 又调用 inventory.close，经 flush 调用了已经永久关闭的 work，形成第二段异常。

旧代码在 loop body 前完整求值 sorted(root.rglob('*'))；前面还有完整 47,363 个 graph header 读取。原记录没有独立阶段时间。因此可以确认 eager 遍历检查点缺口和 primary 异常被 close 的 work 回调遮蔽，不能确认哪个阶段消耗了多少 wall，更不能把零行 inventory 的周期 fsync 当作本次实测原因。当前共享主机 iowait/load 样本也不是旧超时的因果证明。

## 遍历、顺序和完整集合

新 walker 对每一目录用 no-follow fd 打开，逐项 checkpoint、一次 no-follow DirEntry.stat，然后按类型拒绝 symlink、special file 和非单链接普通文件。目录 fd 列举前后五元身份一致；子目录进入时与原枚举字一致，且已见物理目录 inode 集合防止重复目录别名。目录数、深度、file count、byte sum 均有失败门，触门不会静默略过子树。

文件和目录名称在同一列表统一排序，再按顺序输出文件或递归目录。对于两个不同叶路径，首个不同路径分量决定 PosixPath 字典序；新 DFS 在这一分量作同一选择，所以输出文件序与旧 sorted(PosixPath) 去掉目录后的序一致。这里没有 dirs-first 或人为追加斜杠改变顺序。

snapshot 仍建立完整 expected evidence 集合，逐件 name/stat/pin 入 inventory；每个 side 文件完整 SHA；CAS、entry、comparison 的文件数和存储字节仍核原 INDEX。final join 先逐 inventory 原行核 stat，再用同 walker 核完整现存集合。当前源没有把旧图、pool、alias、原数组字、comparison、native wire 或原返回投影换成不完整摘要。

这套门针对根保管且无并发写入的原件。沿绝对路径重新打开子目录/文件不是恶意可变文件系统上的原子快照；代码和文档正确保留了这个条件。本报告不扩成对任意路径替换攻击者的保证。

## 库存封口、primary 与绝对 deadline

inventory 的持有权移动到 runner。make_plan 正常路径在 work 内完整 close 后才写 PLAN；异常路径不再从其 finally 调用 work。runner 先保存 primary ERROR，再把 inventory.checkpoint 改为 budget.close；关闭错误只进 preservation_errors。没有把完整 prefix 的 fsync 误称完整 snapshot；INVENTORY_STATUS 的 complete_tree 依赖实际 complete_plan 返回。

Journal 的 closed_pin 只在一次完整 flush/fsync、目录同步、全 SHA/EOF 和 written/durable count 相等后赋值。失败的首次 close 没有可复用成功 pin。随后 stage archive 仍逐文件全读并核全成员 SHA/CRC/EOF。4096 行/1 MiB 只是 inventory 的固定缓冲政策，普通 journal 仍128行/1MiB；单行不提供独立 durable ACK。

工作 deadline 使用 ReaderDeadlineExceeded(RuntimeError)，不再属于 OSError，避免目录库的普通 OSError 路径把该信号异常吞掉。工作到期先进入并武装固定关闭区间，再抛错。begin_close 不重复授予60秒；close_end 受 entry+work+close 上界限制。关闭到期直接 os._exit(124)，不沿 ZipFile/文件隐式 finally 继续重型 I/O；正常末尾保留 timer，经 guard、flush 后直接 _exit。

若到期前无法完成 receipt/ZIP，实际失败或缺件必须保留，不能用本报告填补。source/install 的独立60秒硬门也仍是实际门，未宣称在当前负载下必能完成。

## 资源和继承

plan/CAS/comparison：work300+close60，CPU240/270，AS2GiB，normal420。graph/join：work600+close60，CPU540/570，AS2GiB，normal720。source、INDEX、file、blob、raw/tree、graph、shard、日志、输出和小 ZIP 的原上限逐 AST 相同。最小 permitted CPU 的 affinity 选择未换成另一个调度策略；新增保存初始 allowed CPU 集合。

仅库存阈值由128行变4096行，字节门仍1MiB/总64MiB。对最多240,000行，阈值和末尾同步的安全上界为 floor(F/4096)+floor(B/2^20)+1≤123，初始化另计；旧相同上界为1940。这个源码上界不是旧实际 fsync 次数，也不是耗时改善的实测值。

新 walker 减少了旧 snapshot 对每个普通文件的三项显式路径 metadata 查询，但目录 fd 身份检查、所有原 entry header 完整读取、SHA、全图恢复、最终集合和归档检查继续执行。INDEX/expected maps/scheduling lists 仍占内存。目录项和深度给逻辑上界；不能据此保证2GiB RSS或共享 I/O 下的300秒成功。

新增至多14个 phase event 均计入原输出额度并同步，失败 PROCESS 保留原进度。它能改善下一次失败的可定位性，不能追溯补造旧阶段用时。

## 根的可执行范围

按新 MF、新 owned root 和新 key 进行源安装及一次 PLAN；只有实际 PLAN、完整 inventory、小归档、normal 两流与全部 source/INDEX 末检通过后，才能生成并执行固定 shards。最终仍需要每片实际完整证据和唯一 global join。不得复用旧空库存、自动延时、自动缩片或把旧 failed normal 改为成功。

本报告只准入所审源码差量，没有执行 planner、worker、join、walker、fixture、模型、target、native、DP、梯度或 FD；H/Git 调用为0。
