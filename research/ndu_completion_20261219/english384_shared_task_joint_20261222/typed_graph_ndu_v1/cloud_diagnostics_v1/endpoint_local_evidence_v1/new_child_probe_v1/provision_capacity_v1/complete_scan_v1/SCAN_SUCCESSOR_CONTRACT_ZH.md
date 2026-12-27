# 原 provisioning 容量阻断的最小完整扫描后继（待审、未执行）

## 固定来源与当前事实

父文件为 Root 已核安装版 manage_colab.py：blob d5d4ada5dbc0dce0091cdeeeb1889f1769a2004d，68749 B，SHA256 fc8976def311ee9a5cbee4b8ba6522ccd3d8a4715fdb40e8c5dcf372ba341053。本候选全文和两处替换均由此原字派生，原 Journal.records()（包括 1024 条硬门）逐字不变。

Root 提供的 census 是独立 metadata-only 观察：源 blob 4961b5c1320fd5684a3f6e6d3865bca880a4b73e，H rog/1a2b973c393-49c7-1588；两次非递归 scandir 在原 bootstrap.lock 的 SH+NB 下给相同 metadata SHA1257a9272347c79d71d01ab9cac5c3381915de51ed4cdf2721033525d5e88c63。实际 1033 个 JSON、0 其他项、2188433 B、最大 85664 B。此处仅引用 Root 消息，不声称本 agent 读取了原 H；census 没有验证任何正文。

原被阻断任务已由 Root 经官方 close-unstarted 成功释放，kernel attempts=0。新扫描不复活该任务，不重投 execute，不清除或移动历史。原 Router reconciliation 表达保持原样。

## 两处管理器改动

1. 增加纯标准库模块 provision_history_scan 的一个函数导入。
2. 在 bind 原有 exclusive Journal.locked() 内、kernel_submit_attempts==0 分支，用 scan_kernel_unknown_locked 的完整扫描结论替代 records() 循环。冲突时仍抛原 UNRESOLVED_KERNEL_BLOCKS_NEW_REQUEST。

其余 1255 行中的父逻辑原字保留；记录所有权、任务标识、原 live kernels/sessions 检查、attempts 先持久化再 POST、profile、ledger、release 全不改。没有新增 provider 路由。新 API 是明确版本化的完整历史扫描，不声称现行 1024 门已经允许它。

## 固定资源合同

| 项 | 固定界 |
|---|---:|
| 目录总项数（含非 JSON） | 2048 |
| JSON 总记录数 | 2048 |
| 页大小 | 256 |
| 每记录正文 | 1048576 B（原上限） |
| 单次合计正文读取 | 4194304 B |
| os.read 调用数 | 4096 |
| 共享扫描工作时间 | 15,000,000,000 ns |
| 完整 namespace 枚举 | 首末各一次 |
| provider RPC / 文件写入 | 0 / 0 |

首次枚举最多观察第 2049 项即拒；不会先无界 list 后计数。读前从 pinned metadata 合计正文大小，超 4 MiB 直接失败。每次 read 至多 65536 B，实际读取计数和总字节都计账；短读不隐含无限重试。所有页共享同一 deadline，不重新计时。每文件打开一次，完整读到冻结 size，然后比较 fd 与 named metadata；不在 byte cap 外额外探读一个字节。此做法依赖同锁内文件保持不变，并且首末检查捕获普通身份变化。

成功路径的文件 metadata 调用上界为 5N+4（首末目录枚举各 N、每记录打开后/读后 fstat 两次、读后 named stat 一次、目录首末 fd/named 共四次），N<=2048。源验证的 open/read 及运行时导入不冒充这些正文预算，实际外层要另列。scandir 内核内部的读取不能从这些用户态函数计数推断为零。

普通 1033 条现有 metadata 只说明上述候选帽有余量；不能预测正文有效、当前历史未变化或扫描必在 15s 内完成。

## 完整性与原谓词

每个 *.json 都经过原条件：regular file、同 euid、nlink=1、无 group/other 位、<=1 MiB、完整 json.loads、dict、schema==1、原 Journal.path(record.key)==实际路径。父原错误 STATE_FILE_NOT_PRIVATE / STATE_TOO_LARGE 保留；新增容量/身份/时限错误独立命名。不会因为 record 为 released 而跳过正文；不会只查当前任务、最近页或某个 endpoint 的已知文件。

唯一 blocker 谓词仍是：
- record.key != current_key；
- record.endpoint == 当前真实 endpoint；
- record.phase == kernel_unknown。

未知或缺失 endpoint 的记录仍被完整验证；不能偷偷把其语义改成匹配当前 endpoint。若未来采用索引，后续 endpoint 赋值必须由 writer 协议覆盖。此首版不建立权威索引，因此没有 index migration、dirty transaction 或旧 writer 更新索引的额外安全前提。

返回 negative 必须完成所有页与首末 namespace/metadata 接合。成功摘要包含完整 body SHA 与 exact integer metadata 聚合的 members digest、首末 namespace digest、每页 records/bytes/digest、总读字节与 read 次数、conflict_count、elapsed。摘要不输出记录正文、email、sessions 或 credential 内容。发生异常只保留失败，不产生 complete=true 的无冲突结论；外层必须保原 error/H/已完成日志，不填假成功。

在所有 provisioning writer 遵守同一 bootstrap.lock 的前提下，锁内记录集合稳定，逐件验证给出与原完整谓词相同的存在量化。|R|<=1024 时和原 records 循环结论一致。|R|>1024 是显式新版本的能力扩展，必须经正常源发布/部署接受，不能在旧 release 下绕过旧门。

## 锁和 writer 的证据边界

现文件的 create/reconcile/bind/reconcile_unstarted_absent/_release 都在原 exclusive lock 内写 Journal.save。新的 bind 调用仍在这个上下文内。父 save / 原 atomic private_write 没有改动。

main 还会进入 stage_continuation.continue_original_stage、stage_absence_control.retire_original_stage、stage_control.inspect_account_stage。本 agent 尚未核其完整传递 writer 闭包；同目录的其他部署 writer 也不能靠猜测排除。在允许新 bind 的负结论之前，Root 应沿已安装公开源码证明这些路径使用同锁，或给明确的维护隔离边界。仅条数相同、mtime 或两遍内容相同不能代替这个并发前提。

函数返回的是 required_lock_protocol 字段，描述调用前提，不伪装成它独立测量了 fcntl 持锁状态。生产调用点由原 with Journal.locked() 保证；只读验证也必须显式持同一 exclusive lock。原 lock 的阻塞等待不属于 helper 从入函数起的 15s，因此只读验收宜用同 lock 的 EX+NB，忙则失败，不等待其他任务。

## 固定离线源码验收

qualify_history_scan.py 是新私有 synthetic fixtures 的 17-case 入口，不导入 manager/provider/credential 模块。固定集合：

empty；1024 条边界；1033 条全量；冲突位于原第1024项之外；原 key/endpoint/phase 谓词；
schema；key/path；private mode；nlink；symlink；原 1 MiB 上限；4 MiB 总量；2048 entry 上限；
15s deadline；确定性正文变化；确定性 namespace 变化；fd/named directory 错位。

每项失败立即停止后续 case 并写已完成前缀；输出明确 passed/first_error。全部 fixture 是新建合成数据，改变文件的 race case 只验证能捕获该确定变化，不宣称抵御任意绕过 advisory lock 的 writer。17 项不等于原 manager/cloud bind 已执行或被接受。

入口：
python -I -S -B qualify_history_scan.py --helper <frozen_helper.py> --scratch <fresh_scratch> --result <fresh_result.json>

建议独立固定外层 H60s、256MiB、CPU100、nice10；脚本工作40s，单扫描15s，结果<=32768B，fixture 数量<6144、逻辑总量<8MiB、保守物理磁盘64MiB。入口关闭 assertions 的解释器直接拒绝。全 source pin 与 Python 身份仍需由 Root 的正常材料化/请求固定。这里没有真实 request id、H 或测试结果。

## 同账户只读验收及部署次序

离线通过后可冻结一份最小原账户只读请求：按原公开 source identity 装载原 Journal.path 与验证父目录函数；只读打开现有 bootstrap.lock 并 EX+NB，原记录 root 固定为 /home/qian-qi/.local/state/hepta-colab/bootstrap/provisioning；完整调用 scanner 一次；只输出上述摘要。不得构造 Backend，不调用 authorize/create/bind/execute/reconcile/release，不打开 credential store。原输入 records 首末身份和完整扫描摘要应保留为真实结果。

该请求的确切解释器/公开 source 路径/身份、锁 fd 检查和 syscall 输出需由 Root 按已读部署填入；本包不编造这些槽。离线或只读通过都不是未来云 bind 成功，更不能把测试中的假 Journal 当成真实所有权证明。

然后才可经正常 release 构建/审阅部署这一两文件后继。不能边跑原 cloud execute 边替换安装模块，也不能用新版本重投已经 released 的旧任务。本候选没有做任何安装或云 mutation。
