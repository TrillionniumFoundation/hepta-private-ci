# Linux shared-anonymous 映射：a719 证据与窄修订

## 已保存事实

原 provider a719f37d-769b-4797-add2-7696e307ca72 科学 exit 1，控制 H exit 0；正常 release 已由 root 的 H 1a2a55655d4-d253-16bf4 实际完成。旧运行绝不改为通过。

独立解包共 321 件、25,847,174 B；第一字节比较器因 summary.archive 多出合法字段而 exit 1，原件保留。修正后的 saved-only 验证 H 1a2a5578d2f-d253-16c23 exit 0，双流完整、两层 manifest 和所有字节相同。

原平台记录 Linux-6.6.159+-x86_64-with-glibc2.39；“+”所含 provider 补丁未识别，下面不是运行内核的逐字认证。

完整 maps 348,025 B / aadc21bb43afb17c4bccbb964a8de13f3c8f6b9bde72dc5e073854600790abbc，有 2,315 行。只读字段投影 H 1a2a55b211b-d253-16c84 exit 0。

全部 5 条 deleted 都是精确 /dev/zero (deleted)，各 2 MiB、rw-s、offset 0、dev 00:01；inode 分别 9、6、7、10、8。没有其它 deleted 名称。旧原件没有 map_files 或 smaps，故实际创建者、backing 的进一步交叉观察仍缺失。

首错在 imports 的 modules 全循环完成后、maps 第 16 行；尚未通过 imports_closure，更未进入 ABI/meta/checkpoint/READY。实际 111 个官方分发、6,311 个已观察文件、15,510 个潜在代码文件、199 HTTP 次、2,757,541,691 B wire；3 次 RapidFuzz native 检查已经发生。weight_files_written=0；请求/骨干实际计数仍 null。worker 158.192366017 s；含归档外层 181.806459758 s，不能相加作另一个墙钟。

## 官方源码链

固定 Linux stable v6.6.159 对应 commit cecd39af8a1ab81373fd9fa765b2f7ab73becaad；七完整来源回包另存 LINUX_SOURCE_FETCHES.private.json，公开稿只需身份与链接。

- [mm/mmap.c](https://github.com/gregkh/linux/blob/cecd39af8a1ab81373fd9fa765b2f7ab73becaad/mm/mmap.c)：没有用户文件且 VM_SHARED 的普通映射进入 shmem_zero_setup；这包括 MAP_SHARED|MAP_ANONYMOUS。
- [drivers/char/mem.c](https://github.com/gregkh/linux/blob/cecd39af8a1ab81373fd9fa765b2f7ab73becaad/drivers/char/mem.c)：共享 /dev/zero 也使用该路径；因此不能仅靠最后名称判断用户调用的是哪一入口。
- [mm/shmem.c](https://github.com/gregkh/linux/blob/cecd39af8a1ab81373fd9fa765b2f7ab73becaad/mm/shmem.c)：在 kernel internal shm_mnt 创建普通型 pseudo inode，nlink 清零，名称为 dev/zero。它不是当前文件系统中 /dev/zero 字符设备的 inode。
- [fs/file_table.c](https://github.com/gregkh/linux/blob/cecd39af8a1ab81373fd9fa765b2f7ab73becaad/fs/file_table.c) 和 [fs/d_path.c](https://github.com/gregkh/linux/blob/cecd39af8a1ab81373fd9fa765b2f7ab73becaad/fs/d_path.c)：pseudo dentry 的 simple_dname 会打印路径加 deleted。普通 d_path 的 deleted 显示还具有歧义，所以后缀本身不能证明原文件被删除，更不能证明它是 native code。
- [fs/proc/task_mmu.c](https://github.com/gregkh/linux/blob/cecd39af8a1ab81373fd9fa765b2f7ab73becaad/fs/proc/task_mmu.c)：maps 的 dev/inode 来自 vm_file 的 superblock/inode；权限字符的 x 来自 VM_EXEC、s 来自 VM_MAYSHARE。这是采样时刻字段。
- [fs/proc/base.c](https://github.com/gregkh/linux/blob/cecd39af8a1ab81373fd9fa765b2f7ab73becaad/fs/proc/base.c)：map_files 用确切 start/end 找 VMA 并返回其 vm_file 路径；readlink 与 follow-link 是不同入口。follow 的 get_link 有 capability 检查，不能拿 lstat 的链接 inode 冒充 backing inode，也不能要求提权。

[Linux 官方 proc 文档](https://docs.kernel.org/filesystems/proc.html) 另明确 maps/smaps 并发修改的限制。候选只核所用各范围前后字段一致，不声明整个进程原子快照。它也不证明这些数据将来永远不能 mprotect 为可执行。

## 候选规则的必要证据

在同一 worker、同一观测阶段，通过固定源创建一页 4 KiB、fd=-1、MAP_SHARED|MAP_ANONYMOUS、PROT_READ|PROT_WRITE 的短寿命参照。用仅指向自有 buffer 的 ctypes 地址找到精确 VMA，并记录该参照的 kernel backing dev/inode 与 map_files readlink。

新候选必须同时满足：精确 pseudo 名；rw-s；offset=0；页对齐、正长度且单段≤16 MiB；非零 inode；major=0；backing dev 等于当前自有参照、inode 与活参照不同；对应范围两次 map_files readlink 均精确相同；中间重新读到的 start/end/dev/inode/offset/permissions/path 全相同。一次≤64段、总虚拟 extent≤64 MiB；这是新增保守拒绝边界，不是 RSS 数值。

没有把 00:01、6–10、2 MiB、T4、Torch 或 CUDA 作为准入白名单。参照提供“同一 internal shmem backing”的同进程证据；基础信任仍是现有 provider Linux 内核/同进程观察代码，既不证明任意恶意内核，也不替代普通包源码/RECORD/ABI门。

任何 EPERM/EACCES/ENOENT、范围变化、名称相同但 backing 不同、可执行/私有/只读/非零 offset、超限或日志失败都拒绝。没有 fallback、重试、follow/open map_files、设备读取、内容哈希、chmod 或 capability 变动。

只有数据映射进入新分类；其它 deleted 文件继续走原 no_deleted_loaded_native_file。模块文件、普通 native 文件、四个 NVIDIA device 规则、官方分发/源码/URL/SHA/RECORD、安装/总 wire/请求/阶段/时间/权重门全部保留。

## 尚未发生

当前只有源码、静态检查和旧保存字节分析；新 28-case 资格未运行、没有新模型或云任务。实际 provider 的五段新分类仍待未来同进程采证；旧 a719 无法据推论补证。下一步先在独立本地资格核固定逻辑与两小 mmap，再由 root 冻结完整生产版本。
