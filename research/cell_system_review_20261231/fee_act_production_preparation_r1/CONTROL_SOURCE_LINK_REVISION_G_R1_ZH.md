# ACT preparation R1：唯一原源链接的保管修订 G

本文件记录新 preparation-only R1，原 R0 run 53298011884 的失败不改写。原 R0 在完整源 inventory 前置检查拒绝合法 Git mode 120000；实际 B3、Rust、测试、ACT 和 forecast 应用调用均为 0。其完整私密原件已独立保管，公开投影见 reference/PREPARATION_R0_REJECTION_*。原 R0 未取得该链接的 checkout inode/lstat/readlink；此次 Git 原件读回及机械 fixture 不冒充那个缺失的现场观察。

## 唯一允许的源对象

固定生产 revision 为 f9357e12607725ac29e957b7dc683a20b9009025。原 ls-tree 包含 58,207 条：58,102 个 100644、104 个 100755、一个 120000；160000 为 0。唯一链接为 codex-rs/vendor/bubblewrap/LICENSE，其本体严格为 7 字节 ASCII COPYING，无换行；Git blob d24842f3cdcf2e447f9a7a26fa387ad63f5c4b91，SHA256 400d38e5cfee181230373a8b02d38f50271a5bf62c62410382efddb8e8b19e22。它不是文件目标的内容摘要。dc7 编译器完整源仍要求没有链接。

Linux O_PATH、O_NOFOLLOW 和逐级持有的普通目录 fd 绑定原链接本体；空路径 readlink 从 held fd 读取文字。九项链接身份为 dev/ino/mode/nlink/uid/gid/size/mtime_ns/ctime_ns。前后命名对象、held 对象与祖先连接均须一致。链接对象不在 mutable 集；即使更换的新 inode 仍写 COPYING，也拒绝。完整源扫描、原 inventory、三个中间 snapshot、最终 inventory 和两个保存件读者都验证同一个完整链接行。未知链接、链接目录、gitlink、FIFO、错误文字、绝对/上溯文字均拒绝；不解析或读取链接目标。

本轮只修改 qualification_common、preparation_common、read_preparation、verify_download 四份生产控制。新增五个源专用函数、修改六个原 guard；qualification_common 的 preparation-only work_prefix 另作一个 R0→R1 操作身份文字变化。所有 ordinary artifact/product guard 保持拒绝 symlink，原 held/pidfd/cgroup/失败清理、封包、资源门与阶段命令逐字不变。REUSED_CONTROL_FRAGMENTS_R2.json 给出每个控制文件与函数的独立静态对照。原 A–F 控制和预算仍适用。

## 机械证据分层

首次机械 R1 原 exit1：仅前 7 项完成，随后抽出的中间 guard fixture 缺少 rows 局部变量而 NameError。保留这个实际脚本失败。新的机械 R2 只补 env['rows']=env['revision']['files']，并独立更名输出；四份生产修订源、40 用例和限制不变。R2 原唯一执行 exit0，40/40，116,891 条显式断言，脚本墙钟 0.5731902569968952 秒，stderr 空。两轮不合并成一次结果。

这些断言包含原完整 ls-tree 盘点、原始链接文字、真实普通文件系统 O_PATH/no-follow、显式注入竞态、三份中间快照标签和两个读者所增 AST guard。它们没有运行 Git 子进程、完整 CI 读者、formatter、B3、Rust、模型、native、真实 service 或 cgroup。五个原完整正式控制算法不借此获得新执行资格。checks/G_* 是保存原机械源码和结果，不是此 workflow 的额外执行阶段。

## 新运行及接受条件

新 R1 独立 work/artifact/marker/workflow 身份，仅允许主审以完整 manifest 与准确 trigger parent 做一次 main push / attempt1；禁止重试旧 run。源仍是原 23 unique f935 overlay，79,438 B Core、所有数学/typed/forecast fixture、194 模块及 1 MiB 正式 ABI extent 不变。本准备运行的应用调用为 0；后继 8,633 raw + 40 ACT + 3 forecast、注册/Rust 测试仍需另一份依据真实末态源码的资格封套。

两次 B3 的 raw+manifest 上限 512 MiB，ZIP 单独 256 MiB，全 evidence 512 MiB，工作 native 树 4 GiB；不以压缩率代替原始容量门。原异常清理 E 和末尾原件保管 C 不放宽成功资格。新运行必须具备原 service/pidfd/held-cgroup 成功终态、全部阶段、保存件读者、Actions 权威与完整 artifact 才能接受 preparation；单有文件或 marker 不足。
