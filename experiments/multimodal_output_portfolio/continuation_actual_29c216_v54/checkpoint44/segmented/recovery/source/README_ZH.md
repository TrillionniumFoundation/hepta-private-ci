# 432bec 源安装的独立一次恢复载体

本包仅恢复冻结源的安装闭包。原任务 `1a2c671c941-49c7-208f4` 保持 failed / exit 1；其 180 秒工作期限、原 source、原 normal、失败收据及所有历史文件不改。本包未执行任何恢复、H 作业或科学函数，actual 均为 null。根审阅后才可派发新 normal。

## 原件给出的精确边界

完整 stdout 为 89,716 字节，SHA-256 `d33970c4c6a9faba6f41ed93f300e96fa7940e40e6f814c3eb6d2f2f74aeee16`。564 个 `durable_written` 项中的最后一项是 `source_staging_v1/RESULT_install.json`，所以实际记录的是 563 个源成员，而不是 564 个源成员。

下一件恰为 `provenance/parent_home3e/actual_observer_failure/STDERR.original`，原件长度为 0。超时栈落在原 `write` 的 `fchmod/fsync` 行。当前该文件是否存在、权限是否已为 0444 尚未观察。本恢复器只允许它不存在，或作为完整、单链接、同 owner 的 0444 空文件存在；若它只有 0600 权限或任何内容/类型不符，直接失败，不 chmod 或覆盖已有对象。

原失败收据落盘时尚未把自己的路径追加进共享列表；随后 stdout 才包含该追加。因此可按已冻结原 writer 精确推得磁盘收据 89,018 字节 / `bc1b72cee8682fa4f3c430b77d2ac4ce7cef94732779f422b70738c91920e800`。这只是源码与保存 stdout 的确定关系，**不是新增远端 file_info**；运行时必须读取磁盘原件并全字核同。

## 唯一执行入口

`source/RECOVER_SOURCE.py` 是一个标准库单入口，由正式 normal 以 `/usr/bin/python3 -I -B -u -c <完整原字>` 调用。`delivery/RECOVERY.stdin.json` 内含全部 14 份完整失败来源原件的 base64，542,267 字节，无省略。新 key 为 `ndu-four-modal-segmented-install-recovery-29c21622-v1-first`，独立输出根为 `/home/qian-qi/HeptaRuntimeTasks/ndu-four-modal-segmented-install-recovery-29c21622-v1`。

程序先逐字核原 request/start/六页 stdout-stderr/status/root observation，保留整数精度；再核四片原 gzip、原 contract、两个 placement link 和原 source ZIP。所有 657 成员均核 SHA、CRC、EOF、相对路径与完整 manifest；211 个 Python 仅 AST 解析。

对已存在 source 树进行完整有限遍历，必须恰为固定 563 项及上述唯一可选空文件。每个源文件核 owner、单链接、正规类型、0444、完整长度/SHA、读前读后 token。目录必须为同 owner 的 0700 无符号链接目录，前缀外文件和空目录均拒绝。已有 durable 成员缺失也拒绝，不把丢失的旧文件算作普通缺件。

完整预核通过后，最多用 O_EXCL 创建 94 个缺失文件，共 810,327 字节及 9 个目录。仅新建对象可设置权限；已有文件不覆盖、不改权限、不删除。新目录只在创建时同步，随后整个 119 目录集合再做一次关闭同步。两遍完整 657 文件读回必须一致；原已有文件 token 不变，已有目录的身份/权限/owner 不变，只有确实加入新项的目录允许其目录元数据改变。

原安装尚未发布 `ROOT/SOURCE_ORIGINALS.zip`。恢复器要求它初始不存在，最终以 O_EXCL 发布原 6,738,657 字节 ZIP（SHA `efc27fd1dac6a84ec9235316392ea01db8baaf8f728cdaabae2b802ef59b1908`），同步后整档读回。原 staging 的全部十件和两个 link 仍逐字、逐 token 不变。此 ZIP 是后续现有 `MAKE_METADATA.py` 要读取的原源包；不改该控制器。

## 新期限与资源

新工作期 300 秒，一次不可延长的 close 最多 60 秒，总绝对上限 360 秒；normal 为 420 秒。SIGALRM/SIGXCPU 在工作期进入失败保全，在关闭期改为 `os._exit(124)`。CPU soft/hard 为 120/150 秒、单 CPU，AS 512 MiB、normal 内存 768 MiB、单文件 32 MiB。它是一次独立有限恢复，不声称延续旧 180 秒时钟，也不改变任何科学资源门。

固定剩余工作是至多 94 个源文件写入、9 个新源目录、119 个目录最终同步、全部 657 源文件双读和原 ZIP 发布；不是重装全部 657 文件。源目标最多新增 7,548,984 字节。证据非退款写入帽 16 MiB / 40 文件，证据 ZIP 帽 32 MiB，外部收据帽 1 MiB。home 新增容量门为 128 MiB / 256 inode；data 仅只读核验，不新写数据。本合同不提供 fsync 速度或文件系统元数据容量的无条件保证；触帽/到期即失败并保留已产生前缀。

## 结果和失败保全

新目录保存原输入与全部原件、source/staging before/after、进程记录及 RESULT 或 FAILED_PREFIX，再保存完整 ORIGINALS.zip 和外部 RECEIPT。只有完整关闭、归档 CRC/SHA/EOF 和 receipt 全部成功才退出 0。异常、硬截止或保存错误不变成成功，不自动换 key 重试；已创建的目标源前缀保留。

成功结果仍明确 `original_install_passed=false`、`independent_recovery=true`、`new_scientific_calls=0`、`science_ready_assertion=null`。它仅允许根建立新的安装准入记录，不能替代 byte interop、当前资源观察、metadata、producer 或任何 reader 的实际结果。

## 静态审阅范围

源外完整 normal、14 原件、原 installer、657 成员及其 manifest 已作本地元数据对照。当前验证只涉及原字、ZIP、AST 和固定计数；没有调用本包函数，也没有导入任何项目模块。`ROOT_REVIEW.template.json` 的五个审阅 flags 均保持 false，由根完成审阅后另行记录，不在本包代填批准。
