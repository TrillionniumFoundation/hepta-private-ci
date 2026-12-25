# 真实 Rust 构建的两个文件身份失败

## 已闭合历史

v2 字节物化 H 1a2aad27db9-d253-2204f 实际为 0；固定 parent 3681dd297fe6b30b1bd27ca13b20e4d78c5ab655，
补丁后完整源树为 10,453 件、110,221,293 B。原 Cargo.toml、Cargo.lock、BUILD 与两个新 Rust 模块保持。
原八例来源仍是 observed-path candidate_v1。此修订不物化第二份 source tree。

v2 构建 H 1a2aada80ac-d253-220fe 实际为 1。原 RESULT 3,577,517 B，
SHA256 043cc7172b9f38efe7d955dd9250d0857cebeb27e42c25d19b5e588fb69eb6ec，
由 Root 全文读取并在 cd4111dafbd31f3ec7fde0258a99dd05faab0cdf 保留。
本作者独立读了完整 compile receipt，并以 native whole-file SHA 核 RESULT 身份；没有把这说成独立全文审阅全部大 RESULT。

compile receipt 925 B、SHA256 6b33eeebea69a6c9a80ef24eb0c78cc415da5c2bff301fca9fad005af1f206d7，
first_error 是 owned_file_symlink，owner 清理后 child returncode=-9，双 EOF、wait、ECHILD、group_absent 均完成，
cleanup_error 为 null。外层首错为 owned_command_failed:compile_real_crate。
rustc/cargo version 已完成；compile incomplete；tests not_run。没有 Rust 语法错误或 OOM 的证据。

## F1：唯一已观察的内部许可证链接

Root 的一次元数据探针 H 1a2aaec3a80-d253-22292 实际为 0，完整 stdout 3,376 B，
SHA256 3e10e82d52da899b2b64ca05580e0d10d457c9f80b3ed91ae243264db86a1942；
原件正常发表在 332f41ea73424699acd770016dffa245bb0ab905。
它遍历 11,407 entries、2,501 directories、8,906 regular paths；按路径 regular sizes 合计 322,671,040 B。
没有 payload/target open；没有其他符号链接或特殊类型。

唯一相对路径为 cargo_home/git/checkouts/nucleo-425d994cd74b3654/4253de9/matcher/LICENSE。
原 raw readlink 是 ../LICENSE，10 B、hex 2e2e2f4c4943454e5345。
链接 dev=66306、ino=35652504、mode=41471、nlink=1；
mtime_ns/ctime_ns 均为 1798162782922047530。运行时从 Root 提供的完整原 stdout 字符串用 Python 读取整数。
不把原件转成 JS Number 再序列化。每次新 meter 只 lstat/readlink，不跟随该链接。

目标 checkout/LICENSE 已全文读取：16,725 B，
SHA256 1f256ecad192880510e84ad60474eab7589218784b9a50bc7ceee34c2b91f1d5，普通 owned 文件、nlink=1。
Git blob 为 a612ad9813b006ce81d1ee438dd784da99a54007；链接内容 blob 为 ea5b60640b01f74e295037aa8a6b7d4ea278a739。
HEAD 和 refs/heads/master 原文绑定 4253de9faabb4e5c6d81d946a5e35a90f87347ee；
物化时保存的 1,208 B commit 原文重新计算对象身份等于该 rev。
完整目标、HEAD/ref 和原 commit receipt/stdout 再读后字节与版本相同。

尚未实际执行 commit tree 二路径检查。新入口会在编译前用原 supervisor 运行一次本地 ls-tree，
要求完整输出恰为 LICENSE 的 100644/上述 target blob 与 matcher/LICENSE 的 120000/上述 link blob。
GIT_NO_LAZY_FETCH=1，原空 global config 和关闭 hook/gc/maintenance 保留；该命令不联网。
不相等即拒绝，不据当前文件名猜来源，也不放行其他链接。

## F2：收尾 check_original_copies 的独立失败

原 RESULT 的 final_error 是 ordinary_file_link_contract，不能由 F1 修复自动推定闭合。
原 finalization 顺序是 source_after、whole source tree、compiler profile、prepare_cache.check_original_copies。
该函数依原 CACHE_MANIFEST 的 copied 表逐项调用默认 single=True 的 file_identity。
首项 crossterm HEAD 仍为 nlink=1；第二项 crossterm pack-ca81f07bb3ca7102b9a5342efe62e575bafcd55e.idx
现为 nlink=2，所以在原普通文件链接门处拒绝。它不是 proc-macro2 语法或 build-script 行为判断。

固定五个原 Git 源各有 .idx/.pack 一对：crossterm、nucleo、rules_rust、tokio-tungstenite、tungstenite-rs。
每个原 owned git/db 文件有且只有一个 owned checkout/.git/objects/pack 同名路径。
CACHE_LINK_PAIRS.json 完整列出十组、二十名称、固定 commit 和原 source/pin。
十组 unique payload 合计 77,310,790 B；两名称按路径计为 154,621,580 B。
二十个路径均独立 native full SHA/stat 首末相同，每组 dev/ino/version 相同且 nlink=2，
两名称都是 canonical owned regular 文件，uid/gid=1000、mode=0600。
因此每组已列出的两个不同名称耗尽该 inode 的两个链接，不能同时另有个人缓存或外部名称。
十组 inode 互不相同。完整记录在 READ_IDENTITIES.json，不用目录计数替代这个证明。

后继仅对这十个 copied 表角色允许 single=False，且必须先后核完整双路径、原 SHA、自然 metadata 和 nlink=2。
两次完整 cache check 的十组 metadata 必须相同。
原 personal source 的字节与原 source_metadata 仍逐项严格核；默认 read_file(single=True) 不改。
原未列入十组的 copied 文件仍要求 nlink=1；不允许任意新增 owned hardlink 获得源码门例外。
Cargo 新产物的按路径磁盘计量与这些输入身份例外分别记录。

## 本修订的范围

新 target_v3 与原 target 同处 v2/execution_assets_v1；旧 target、旧失败和个人缓存不删除、不重建、不改写。
唯一已有 supervisor 仅增加显式 disk_measure 回调；原 default owned_bytes、子进程组、流、清理和 wait 代码保持。
新采样器拒绝目录链接、未知文件链接和特殊类型；唯一许可证按原 probe metadata、raw target、普通目标 metadata 准入。
符号链接的 st_size=10 计入总量，普通硬链接每个路径均收费。采样不是原子快照或网络字节证明。
0 新 H、Git/Cargo/测试、候选 import/AST；实际 tree gate、构建和八例均尚未执行。
