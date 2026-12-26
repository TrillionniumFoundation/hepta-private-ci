# CLI6 v6 缓存关闭失败与固定 2,278 名只读 inventory

## 1. 当前交付

这是新只读诊断源，不覆盖 worker_inputs.py，不运行 CLI6，不修改原缓存门。
程序 cache_inventory.py 仅用 Python 3.14 标准库，对固定原件和已列文件做读取、SHA256 与 metadata 观察，最后向 stdout 输出一份 JSON。
本次没有执行候选；H_REQUEST.json 仅供 Root 审阅后单次派发。不存在已通过的 inventory 结果，也没有修复授权。

现有 Git 工程中的源和审计产物继续存为该仓不可变 blob；不另复制到 Library。

## 2. 已核事实与证据边界

原 CLI6 v6 作业 1a2b00cf71e-d253-2b20f，request digest 80a00bd50fd8a10949b7e834e45b3a090e033bbbde227ceff37ddebc88fb1e58，exit 1，完整双 EOF 237/0。
RESULT 原 49,350 B，SHA256 817aa1b86c3fa98d51b856ad7c5f806bc934b89af9f52f102061987bd9035fa8；本审已一次 read-only native 全文取得并不可变保全为 30ac7be50975fbc6a943d962668f4c18d4638931。
Root 后续完整失败发表：9b5004288985f81155f23b6a9c472babdf3a42fc，research/ndu_completion_20261219/native35_qualification_20261222/cli6_successor_v6/actual_v6/。
first_error 是 single_new_cache_file，commands 为空，Owner/Cargo/tests 均 0。第一个缓存快照 incomplete，仅保存三个条目共 266,708 B：
- git/db/crossterm-ce0318b92aca4e8d/HEAD
- git/db/crossterm-ce0318b92aca4e8d/config
- git/db/crossterm-ce0318b92aca4e8d/objects/pack/pack-ca81f07bb3ca7102b9a5342efe62e575bafcd55e.idx

第二个缓存快照因 new_cache_first_pass_complete 再拒绝，仍完整保留该 cleanup error。
失败源的 nlink 门位于逐文件完整读取与 files 追加之前。因此失败 RESULT 没有保存未准入 .pack 当时的 lstat stamp，不能从现在的 file_info 反填。

Root 当前另外观测同根 crossterm .pack 为 30,241,817 B、SHA256 e99fa02d528f1a44d1e371af92cd63c149ead8952a7146ab6bd539c6e8cf2dab、inode 57965134、nlink 14。
Root 保有的旧 unit29/CLI5 同一内容为 inode 58636582、nlink 2。这里只引用 Root 的分别定时观察；没有据此断言外部修改者、修改机制或准确发生时刻。

## 3. 原门的准确语义

固定 worker_inputs.py blob f1860766015f753fe5e80290c4bce1a5c77ebdc4，74,347 B / f09b86c5bb9860e64a0da44023495d819b3b772957c2d1dedaefd8d5e9e62b61。
其 cache_snapshot 从原第 308 行开始：2268 原名字逐项按原 pin 检查；仅当该名字为十个 primary 之一且 nlink == 2 时，再检查它的精确 alias 同 stamp、同原字节；其余情形要求 nlink == 1。
因而 primary 目前为 nlink 1 的情况可以满足这条原门，但并不证明其指定 alias 仍与它构成完整二链接对。新 inventory 分别报告原门谓词和十对完整性，不偷偷改变这一区别。
file_identity_for_pair 从第 340 行调用原 read_file(single=False)；不是一般硬链接放行。
byte_inputs.py blob 389ef67adcc409a9b530bbafbed9be0b80ee73a5 的 stamp 第 34 行顺序为 dev, ino, mode, uid, gid, nlink, size, mtime_ns, ctime_ns。
原 safe_relative 第 158 行拒绝 .git 组件。因此原 2268 清单不包含那十个 checkout .git alias；新源码仅为固定十 alias 开 .git 路径例外。

## 4. 固定来源与完整工作量

原 manifest 不另造：H 内完整读取 V16 RESULT 4,740,814 B / e8c7ec7dd7b4eaa25925ef20bb49185c666533bb4c809aaf38f6641b0bd24348，核其两次 new_cache_checks 均 complete、2268 / 343,508,292 B 且逐 pin 相等，取最后一份 files。
该完整 V16 原件本轮由 Root 提供精确 pin 和原 consumer 证明；作者没有冒称本轮重新全文读取这 4.7 MB native 原件。实际 inventory 才会逐字准入它。
固定 CACHE_LINK_PAIRS.json 6,302 B / d0286372e5ae848d68ae12ee8c8604b171b2f6beeea8fd0aff70ec6294f8af1a 提供 10 个额外 alias，共 77,310,790 B。
二者合计 2,278 个不同名字、420,819,082 B；五份固定输入合计 4,880,348 B，首末各读一次。
正常返回字节 430,579,778；2,288 个 EOF 哨兵请求再计入后为 430,582,066，小于 536,870,912，余 106,288,846 B。
每次实际 pread 均先预约请求字节和调用；短读重入也重新付费，不以最终 payload 大小代替实际请求。
原完整路径深度尚未被作者重新列举，源码在读完固定 manifest 后逐项算正常 open/read 投影并对全帽检查，不能用猜测的总调用数替代。

## 5. 读取顺序与结果解释

五输入首遍全 pin 通过后才打开缓存根。所有目录组件用 O_DIRECTORY|O_NOFOLLOW；文件使用 O_RDONLY|O_NOFOLLOW|O_NONBLOCK，避免换成 FIFO 后阻塞。
每文件先保存 lstat，核普通文件与原 size；再保存 fstat，完整 SHA 和 EOF，随后 fd/name 两次 stamp；最后全 2,278 名各做一遍独立路径 metadata sweep。
跨运行的旧 stamp 只报告 equal/drift，不要求 inode 历史永不变化。当前每个完整读期间和末次观察的 stamp 必须一致。
坏 nlink 不终止扫描；全部当前元数据、inode 分组、known names 与候选修复名字会留在报告中。内容不符、读失败、预算或时限错误保留 first_error 和部分观察，继续其余固定名字的尝试，但不能得 inventory_complete。
四个原 config/credentials 名字只 stat 检查 absence，不读取其内容。不目录遍历，不寻找或打开未知 hardlink 名字。
inventory_complete 与 exit 0 仅表示这份固定清单诊断完整；即使 cache_original_gate_passes_now == false 也允许完整诊断 exit 0。它不是 CLI 资格通过。
fixed_pair_integrity_now 单独要求十对各自相同九字段 stamp 且 nlink 恰 2；reported unobserved_name_count_if_same_snapshot 只是同一 inode 的 nlink 减已知名字个数，不是已经找到的外部路径。
全局 namespace 并非原子快照，metadata 观察不能证明没有外部 writer；不提供此保证。

## 6. 有界输出与失败

H 120 秒，内部工作 deadline 100 秒，256 MiB，CPU100；正常和失败实际调用都使用 opens/closes 65536、stats 65536、read_calls 16384、requested 512 MiB 的前置门。
完整 JSON stdout 帽 8 MiB / 2048 次 write；不创建任何结果文件，H 的原 stdout/stderr 由 Root 保存。
每个实际观察在比较前入记录；全五原输入末读与所有 FD close 即使 handled failure 也尝试，first_error 不被晚错覆盖。
若完整报告超 stdout 帽，明确 exit 1 并输出 compact partial，不能据此修复或宣告完整 inventory。H 强杀、管道失败或不可恢复内存错误也不承诺完整尾部；应保留原 terminal/已有 stdout，不自动重跑。
计数快照明确在 stdout 发射之前；stdout 另有独立上限。普通文件 O_RDONLY 不宣称 OS atime 不变；atime 不属于原九字段 stamp。
未导入候选 Python/模型，未执行 Cargo/Owner/test；解释器路径/版本/隔离参数固定，但本小诊断不声称新建完整 stdlib/runtime 数字 epoch。

## 7. 后续修复的必要输入

本包不预选仅 crossterm pack，也不直接执行 repair。先取得完整 2278 名报告与 first/last 输入身份；若内容或 metadata 不稳定，先保留失败，不能据不完整 snapshot 发写请求。
对确需隔离的普通名字，以当前固定 full SHA/size/mode/uid/gid 建新的精确计划；对每个 fixed pair，copy 一份新 inode，再建立该对唯一 alias，期望组内 nlink 2、组间 inode 不同。
单个 rename 可以原子发布一个目录项；两个名字没有 POSIX 原子二项替换事务，更没有 lstat+rename 的原子 CAS。未来方案必须记录顺序持久化、每步 compare 和 partial，不能把“atomic pair publish”写成已有原语。
只替换计划中的已知名字；不打开未知其它 hardlink。解除这些名字会合法改变旧 inode nlink/ctime，须按完成的 rename 数记录，不能称旧 inode 所有 metadata 保持不变。
临时副本、完整写入/读回、file/dir fsync、失败残留和新磁盘占用均另立明确预算；不复用旧 repair 的通过状态，不扩门到 nlink 14。
没有回滚或自动重放，保留旧失败和原 payload pin。Root 仍唯一宿主操作和 H 派发者。

## 8. 后续 CLI 命名与历史

CLI6 v6 已创建 /home/qian-qi/.cache/n35c6-282018167c22-v1，原两次 empty 观察留在 RESULT。它不是 absent，不能删除后伪装重跑。
未来 CLI7 要使用新 source/output 和新 42 B 短根（建议 /home/qian-qi/.cache/n35c7-282018167c22-v1），并将旧短根作为 retained empty root 计入磁盘合同。
这些只是后继约束，未生成/批准/启动 CLI7；原 6 测试、Owner、产物、共享时限和原 cache guard 均不改。
