# HIA 8F/8VJP：独立 saved reader V1R3

## 实际依据与唯一修复

原 producer MF `0872fb5efabc116ac1ab346524214eddc59b6a5f5d40ad265698a7623e48ff3a` 已实际返回成功；本包不修改或重跑该 producer。固定原 receipt 为71855字节、SHA256 `397ae97d026af80c2581aba54c8d52a20f8f43ed3d7b7014951a2815d212a9f6`；实际完整 archive 为4564320字节、SHA256 `abe06ca5be87901f00116e2432b57886dbb5d4ab2369e0780d9a46e2c027c20b`。

旧 saved reader 的 job `1a2be75b87f-49c7-cc53` 实际失败于第6719个检查，耗时0.7353157589677721秒。完整旧 request/start/status/logs 和原 RESULT/RECEIPT 读取封套、producer receipt/result、两个 registration EVENT 以及 PUBLIC_LIFECYCLE 原件保存在本包 provenance；原 namespace 不覆盖。

两份 EVENT 原文件分别156281/158847字节；PUBLIC_LIFECYCLE为3175字节。对两个 lease 子树的纯元数据检查表明：PUBLIC 的键序为 artifact/generation/id/slot，typed EVENT 为 id/slot/generation/artifact；实际键集、嵌套 artifact、所有字符串类型与值相同，没有 list/tuple 或数值类型差异。原因是 PUBLIC 原 `wire` 使用 sort_keys JSON，而 typed `token` 保留字典插入顺序。

`source/read_saved.py` 的唯一语义修订是这一个已声明 JSON 边界的两条关系：acquire.return→owned.lease 和 owned.lease→registration.binding.lease 改用继承的 `c3_origin.same()` 完整 canonical JSON 比较。没有删字段、归一化浮点或修改 typed token；其它 typed 数学/来源边及所有实际 buffer 逐字检查不变。`metadata/READER_ONLY.patch` 给精确差分。

## 两个来源身份分开

新 reader 安装到 `/home/qian/HeptaRuntimeTasks/ndu-hia-boundary-saved-reader-29c21622-v1r3/source_package`，结果写同 root 的 `read_saved_once_v1`，新 normal key 为 `ndu-hia-boundary-saved-reader-29c21622-v1r3-first`。

原 producer 保持 `/home/qian/HeptaRuntimeTasks/ndu-hia-boundary-replay-29c21622-v1r2/actual_once_v1`。继承的 replay_contract 全字保留原 profile/root/key/正常请求/installation/state scope；新 reader_contract 只声明新 reader 身份和固定实际输入 pin。新 wrapper 先核自己的完整 source-before/after，再以保全的原0872 manifest核实际 producer 归档的 SOURCE_BEFORE/SOURCE_AFTER。报告分别写 reader 与 producer MF，不把新 reader 冒标为新的 producer。

## 保留的完整检查

一次完整读取原 producer archive，逐成员核安全唯一 namespace、顺序、字节数、SHA/CRC/EOF和全部保存关系；保持原71 callback→8组输入/真实种子来源、135 event/99 client原字与顺序、8F与8VJP的168字段、同一次真实176字节 forward tape→reverse、48实际buffers、20公共操作、2 acquire/2 release、8个独立PUBLIC请求/返回字节join、owner/state before/after和完整历史R3来源检查。数值代码、Core、模型、Rust/HIA服务、目标数据均不重新执行或调用。

原报告仍如实声明 `producer_external_normal_reaudited_here=false`；根的真实 producer normal 审阅责任不改。完整源在安装时 AST/compile-only，本地作者只做源码/身份/保存元数据检查，未运行此 reader。

## 执行顺序与预算

根先执行 delivery 中 `NORMAL_INSTALL_REQUEST.json`：新root create-only，完整源 ZIP SHA/CRC/EOF、全部成员二次读回、AST/compile-only；没有资格或 native 调用。安装器内部120秒硬截止、CPU40/50秒、AS256MiB，外层180秒/512MiB，全部保持既有源安装边界。

安装成功后执行 `NORMAL_READ_SAVED_REQUEST.json`。外层420秒/2GiB/单CPU；内部300秒work＋最多60秒closing、CPU240/270秒、AS1GiB、文件128MiB上限，继承原绝对closing截止与最终 `os._exit`，没有延长预算。新的失败继续完整保存已耐久前缀，不追认旧失败为成功。实际结果、checks、用时与reader receipt由这一新调用产生，包中不预填。

首批结果路径为新root的 `read_saved_once_v1/retained/RESULT.json`、`read_saved_once_v1/RECEIPT.json` 和 `read_saved_once_v1/ORIGINALS.zip`。root 可据真实 terminal/完整两流读取这些原件。原 producer 成功档与旧 failed reader 原件始终保留。
