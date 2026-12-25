# Cargo 内部链接：一次只读元数据定位

## 固定范围与当前事实

唯一被枚举根是 `/home/qian-qi/.cache/ndu-generation-owner-rust-build-282018167c22-v2/execution_assets_v1`。原 build H `1a2aada80ac-d253-220fe` 的编译 receipt 为 925 B、SHA256 `6b33eeebea69a6c9a80ef24eb0c78cc415da5c2bff301fca9fad005af1f206d7`；首错是 `owned_file_symlink`，随后 owner 清理得到 -9。它不能作为 Rust 语法错误或 OOM 的证据。

已用普通文件元数据核到的 proc-macro2 两个 build-script 名称是同 inode 35658000、nlink 2 的普通文件；二者 609240 B、SHA256 `570553eb3d5c349b93c9dbaafb89b6e50235217d3ec01868ff50309a244b45a5`。尚未确认实际 symlink 路径或目标；本源不填猜测结果。

## 入口与只读边界

Root 唯一派发 `REQUEST.json`。固定解释器是 `/usr/bin/python3.14`，原已核 7477160 B、SHA256 `52e0a13e60a981d8c4b6478be2ba5176f69da07948a056bf49cf6f077e30cb41`；参数 `-I -S -B`。入口 10535 B，SHA256 `31635ab5a1235dbf6392dadca0937db192057010346b29c624fa80ceda906187`。本次准备只保存源码，没有运行解释器、AST、Cargo、Git、模型或 H。

从 `/` 逐层以目录 fd 和 `O_DIRECTORY|O_NOFOLLOW|O_CLOEXEC` 打开固定路径；每层先无跟随 stat、再 fstat、再同父 fd 无跟随 stat，完整元数据须相等。父目录及时关闭。最后重新沿同一固定路径打开，祖先 dev/inode/mode/uid/gid 身份和根完整元数据必须同一；不把其他任务可能改变的祖先目录 mtime 当成本目录写入。

枚举只用 `scandir(fd)`、`stat(...,follow_symlinks=False)`、`fstat` 和 `readlink(...,dir_fd=fd)`。普通文件只读元数据；不打开或哈希任何普通文件正文。symlink 只读取链接字符串，不 resolve、不跟随、不打开目标，包括外部目标和目录链接。原 target、cache、源码与控制侧件全部不写不删，不读取控制载荷。目录读取可能影响操作系统访问时间，不能宣称零文件系统元数据作用。

每个 symlink 保存完整 relative、type、raw readlink 文本、原始字节 hex/长度、首末 lstat。文本用文件系统 surrogateescape 可逆转换，hex 为精确字节证据。普通文件按路径累计 st_size，硬链可重复计量；本探针不判定后继 Cargo 链接是否合法，也不替代原 2 GiB 构建门。

## 固定上限与失败

程序工作 20 s、stdout flush 后最终 25 s、外 H 30 s、256 MiB、CPU100。最多 100000 个目录条目、30000 个枚举目录、30016 次目录 open 尝试、深度 64；每个名称 255 B、relative 4096 B、readlink 返回 4096 B；最多 256 条链接。达到 entry 帽后不再调用 next，可能保守拒绝恰好达到帽的目录，不假称完整 EOF。

成功链接记录编码总量至多 512 KiB；若最后一个记录导致超帽，先完整保留该记录并登记实际字节，再失败，最多另留 64 KiB。所有 stdout 总量受 1 MiB 最终门限制。未知类型、过长名称、变化的元数据、目录迭代/open/readlink/close 错误或时间耗尽全部非零。保留失败前已完成的所有链接、真实计数和当前 relative/stage，不把未访问后缀记为空。

每个遍历目录首末完整元数据相同；每个普通文件两次无跟随 stat 同一；每个链接两次 lstat 同一。目录 fd、迭代器 close 逐次登记。主错误与清理错误分别保存，清理错误不覆盖先前错误。标准库与解释器自身正常装载不计入“普通 payload 打开 0”声明。

最终唯一 JSON 的 `scan_verified_before_stdout` 只表示输出前定位门。成功还必须是实际 H 整数 exit 0、完整持久确认、stdout/stderr 双 EOF；stdout flush 后仍核 25 s。晚期超时或 stdout 错误以非零和独立简短 stderr 记录，不凭输出前布尔值放行。

## 后继边界

此探针只定位实际链接，不恢复、不重新编译、不重做 materialization。取得实际记录后另冻结 build-only 修订，保留旧失败 target，复用已成功 10453 件源码；链接计量只准许明确受控的 owned 内部关系，不改变源文件准入、真实 crate/lock/8 测试和原 2 GiB、600/540/580 s、4 GiB、CPU200 合同。
