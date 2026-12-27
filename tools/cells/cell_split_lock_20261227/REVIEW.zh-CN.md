# Cell Split ledger 的 Linux OFD 互斥修复

状态：原实现5项负控真实失败；修改后296项 library 测试真实通过。`just fix` 与 `just fmt` 已真实返回0；最终补丁只含4个 CellSplit 文件。

## 范围

固定基线 `2d35216390028404551d187fd53b89ab310ff681`，原 owner Git blob `60e66fe5b1ecbbd8e2b63f137fa645f56c17771f`。修复对象为 `cell_split_owner::LockedFile` 对 `File::try_clone()` 共享 Linux open-file-description 的锁归属处理。原有独立 reopen 测试不能覆盖这一条件。

Linux flock 属于 open-file-description，复制出的 FD 可共享锁；旧实现的第二次 `try_lock()` 可成功，且其 `LockedFile::drop()` 可解开另一个活跃 owner 的锁。本片通过独立打开 `/proc/self/fd/<fd>` 获得独立 description，再锁定；原 FD 直到身份检查完毕才释放。检查原 FD 具有读写模式；重新打开前后核验 regular、dev/ino、当前 UID、无 group/other 权限及单 hard link。

日志仍使用现有 bootstrap 空文件要求、恢复 header/独立 observer anchor、256 KiB 容量、完整帧/尾部修复与 live-ledger 校验。本修复不复制 native fence 的 105 B 限额，不赋予任何 CellSplit 外部执行权或独立选择权。

## 平台边界

新 descriptor isolation 与新测试仅在 Linux 启用。其他平台保持现有 `File` 锁路径及“host 必须提供独立打开句柄”的调用前提；本片不宣称 macOS/Windows 的 try_clone/OFD 问题已解决或经过运行验证。Linux 仍要求受信 host/私有 ledger 文件，不抵御有权直接修改文件或重新配置权限的同 UID 恶意进程。`/proc` 不可用时返回错误，不能退回共享锁。

## 新负控

五项真实入口负控：第二次 bootstrap 必须 Busy；公共 authenticated observer recovery 必须 Busy；失败 bootstrap 的析构不能释放活跃锁；失败 recovery 的析构不能释放活跃锁；删除 recovery 返回值不能释放活跃锁，而删除真正 owner 后，即使 caller 的原 alias 仍存活也能恢复。另三项边界测试拒绝 group-readable、hard link 多名及只读原 FD，且失败前不写 header。

## 记录要求

保存 red/green 的实际源码、命令、完整日志、JUnit、退出码和工具链；只有实际收集后填写结论。先 `just test`，随后 `just fix -p codex-hepta-agentd`、`just fmt`，依 AGENTS 不在 fix/fmt 后重跑测试。记录最终格式化源码与已测试源码的字节关系，不把修复器后的文件自动称为已测试字节。

## 外部语义依据

- Rust 标准库 `File` 文档明确写出：原 handle 或其 clone 已持锁时，再次加锁的行为取决于平台；关闭重复/继承的所有 handle 或显式 unlock 才释放锁。https://doc.rust-lang.org/std/fs/struct.File.html#method.try_lock
- Linux man-pages `flock(2)` 明确区分 dup/fork 共享同一 open-file-description，与重新 open 得到独立锁归属。https://man7.org/linux/man-pages/man2/flock.2.html
- 上述文档支持修复动机；实际基线 Rust 1.96.0/当前 Linux 的行为由本片真实负控检验，不把在线最新版文档当作旧工具链测试回执。

## Linux 互斥依据及实测负控

每次成功 acquire 都拥有新 open-file-description；同 inode 的另一个新 description 被内核排它 flock 拒绝。`LockedFile` 只有成功持锁后才构造，失败路径不对另一个 owner 的 description 执行 unlock。成功 owner 的私有 descriptor 不对调用者公开，因此调用者保留的原 try_clone 不延长该私有锁的生命周期。这个解释以本地 Linux 的合作式 flock 和受信进程边界为前提，不是跨所有文件系统或任意 fork/unsafe 旁路的形式证明。

原实现已真实运行：nextest 5 tests / 5 failures / 0 errors，退出码100，含编译总耗时408.328202081秒。原 owner 未改，Git blob仍为 `60e66fe5b1ecbbd8e2b63f137fa645f56c17771f`。红测 JUnit SHA256 `3089ef3a8283ab4e5ea88318b43946198976ee506f600c02378ba9169c1c633a`。这些失败复现的是实际 Rust API 与 Linux 文件锁行为；observer 仍是资格测试 fixture，不是独立生产授权证据。

## 绿测实际结果

命令 `just test -p codex-hepta-agentd --lib --test-threads 2 --retries 0` 已真实返回0。JUnit记录296项实际执行、0 failures、0 errors；其中8项来自新锁测试模块。nextest实际摘要另有1项skipped（未启用ignored测试）。含编译总耗时424.231255401秒，JUnit test-run时间52.080秒。JUnit SHA256 `0e1a74ef202a927f7353145f7d6a62f9474d8a6ad29d383fb3749e6d6288d0bc`。未指定 `--ignored`，不能把此范围扩张成全部外部服务资格或整个workspace测试。

一次后处理启动身份 `1a2b7715c25-d253-3d8b6` 进入 launch_unknown。运行时专用 retirement 以原request digest `2e3c75513ed593fdf0d380abb9e5591db3619c8d08ea4d71b41fba5bc137943d` 成功封禁该原始身份未来执行；fence SHA256 `866dfddd25d4e72e3b9d5a791a9a7c2b5cd328dd39c889f24cb84822fdb93dbf`。历史执行及当前进程静止性仍未被证明，不能写成“从未执行”。新维护操作先要求green实际成功、全部已测源码仍匹配哈希、维护目录不存在，再以原子目录创建保留阶段记录；它不重新运行任何测试。

## 维护、范围门和最终源码

`just fix -p codex-hepta-agentd` 实际退出0、169.8534622秒，4个目标源码的哈希均未改变。`just fmt` 实际退出0、0.16261352秒，仅对新 lock/test 文件改变换行布局及一个函数调用的可选尾逗号；owner 与原 tests 文件哈希不变。依 AGENTS，此后没有再运行 Rust 测试。最终源码不是原绿测字节逐字相同，已保留两版源码和实际差异，并作只读审阅。

维护尝试的收尾范围检查真实退出1，因为包级 `just fix` 顺带把既有 `compaction_checkpoint_host.rs` 中两处 `unwrap_or_else` 冗余闭包改成了方法引用。该副作用的 before/after 字节、diff、哈希以及收尾失败回执均保留；只在本任务独占 checkout 将这一文件恢复为精确基线字节，没有纳入 CellSplit 补丁。未修改 native gate 或其他代理的 Q24 工作文件。最终 `git status` 严格只剩2个修改文件及2个新增文件；授权对象库仍无refs。

完整原始证据归档：135,356 B，SHA256 `bc9b05ee9693e91d76f03004d5fc73069d4cc6e1e0b35797d05ff41c81d3797e`，Git blob `5c943a04616427a662f740be9b1af8513dcc3046`。归档含 red/green 的实际源码、完整日志/JUnit、阶段输入/退出、格式化源码、范围检查失败与恢复、unknown retirement 记录。它没有归档完整 Rust test ELF，也不宣称保留了该二进制的逐字审计能力。

离线核验命令为 `python3 verify_package.py --inputs .`，只复核归档哈希、Git blob、阶段源码绑定与已记录的JUnit统计，不重新运行 Rust 或把历史记录当作一次新的实验。实际重跑应在固定基线的隔离checkout解出相应red或green源码，再执行各 invocation 记录的 `just test` 参数。

最终交付时还发现原归档内辅助拼接diff的新文件路径前缀少了一个斜线。原归档未改写；顶层 `CELL_SPLIT_PATCH.diff` 仅修正该前缀，并在仅含精确基线文件的隔离目录实际通过 `git apply --check` 与 apply，四个结果文件逐字匹配最终源码。此为补丁交付核验，不是额外Rust测试。
