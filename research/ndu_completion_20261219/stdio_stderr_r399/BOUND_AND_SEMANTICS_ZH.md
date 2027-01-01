# Exec stderr 分段读取：范围与静态不变量

本包为 SOURCE_ONLY。未编译、未执行 Rust 测试、未运行 H 或模型；下述是源码不变量与回归设计，不是实际内存测量或故障复现。

## 原路径与确定缺口

固定研究父提交的 client_transport.rs 491–529 行在真实 connect_stdio_command 中取得 ChildStderr，spawn 后使用 BufReader::new(stderr).lines().next_line()。该连接可以从 connect_for_transport 的 StdioCommand 分支 221–231 行进入，随后仍走公共 JSON-RPC initialize。

Cargo.lock 固定 Tokio 1.53.3。对应上游 Lines 保存 String 与 Vec；read_until_internal 在没有 LF 时反复 extend_from_slice。BufReader 默认 8 KiB 只限制底层工作缓存，未限制 Lines 的整行累计。即使 debug 事件未启用，该读取仍在构造整行。stdout 的协议长度上限、RPC 队列容量和 process output 流的预算不约束这个独立 stderr 诊断路径。这里确认源码可达的无界累计，不声称已观察 OOM。

## 修改及边界

StdioStderrReader 持有固定 [u8; 8194]，由原有 Tokio 默认 8192 字节工作粒度加两字节 CRLF lookahead 得来。8192 是日志片段上限，不是拒绝合法 stderr 的产品 payload cap。长行可以持续排空，不为其全部内容创建 Vec/String，也不转移到无界旁路队列。

每次返回的 String 的 UTF-8 字节长度最多 8192；to_owned 之前已经选定有界切片。固定缓冲、reader 状态和当前片段之外，底层 ChildStderr、Tokio task、tracing subscriber 的内部配置不在本局部界内。此处不是 allocator RSS 的逐字节承诺，也不限制总日志字节、磁盘占用、所有子进程数或后台 logging queue。

len 始终在 0..=8194。读取只使用 buffer[len..]，满缓冲先进入产出分支。带 LF 的完整短行或 EOF 尾部按原方式返回；满缓冲且未结束的长行产出不超过 8192 的前缀。若切点处只有一个未完成的 UTF-8 scalar，则仅保留其最多三字节残部到下一片，避免 replacement 或拆坏标量。有效前缀不为空，因此满缓冲分支有进展。真正非法的 UTF-8 返回 InvalidData 与原固定文本。

两个 lookahead 字节使 8192 字节正文加 CRLF 能在一次完整片段中消耗，不制造额外空行。LF 仅在其紧邻前字节为 CR 时去掉该 CR；EOF 的裸 CR 保留。空行、连续行和多字节内容保留。EOF 作为该 ChildStderr pipe 的终态被锁存；剩余字节全部按片段排完后返回 None，不再读已关闭的 pipe。本内部 reader 不承诺支持“曾返回 EOF 后又产生数据”的可重开流。

特别覆盖长度 8193 的无 LF EOF：它不满 8194 缓冲，又超出单片段 8192；分支显式包含 self.eof，因此先产出 8192，再产出一字节完成片段，而不会重复读取 EOF。该处在未封存草稿的静态审查中发现并修正，见定向 fixture；没有执行失败或历史生产事故声明。

## 正常和异常语义

短的有效行保留原 message 文本前缀及正文；额外结构化字段 line_complete 表示是否见到该逻辑行的 LF 或终态 EOF。长行变为多个 debug 事件，最后一个完成片段为 true。该字段不代表新的外部 RPC 协议。

I/O 错误仍返回原 io::Error，由原 parent warn 后 break；InvalidData 的 kind/message 保留。分段后，已经合法产出的长行前缀可能早于之后的 I/O/UTF-8 错误被记录，不能称旧“等整行后才日志”的原子性完整保留，也不把未来尚未到达的 I/O 错误优先于已检测的非法片段。错误不重派 child 或 native 请求。

next_fragment 仅在底层 read 等待；已累计的 len/buffer 在 reader 对象中，Ready 后更新和产出之间没有 await。Tokio 1.53.3 Read 实现的完整原文附包。取消一个尚未完成的 next_fragment 不丢弃 reader 已保存的前缀，随后可继续读取。真实 Duplex fixture 保留 writer 并用 oneshot 控制 LF；其一次 poll 只证明返回 Pending，不冒称已锁定某个底层 poll_read 指令。

## 生命周期范围

只替换已存在 detached stderr task 内的读取器。stdin/stdout、initialize、command args/env/cwd、process_group(0)、with_child_process、child supervisor 与关闭路径均原字不变。正常 ChildStderr EOF 后该 task 结束。没有添加额外后台 queue 或 task。

不声称取消整个 connect future 会同步 join stderr task，不声称 runtime shutdown 或任意遗留 child/descendant 情形已有新保证。connection.rs 的既有 termination watch、TERM/KILL/wait 属于原所有权；本包不改变它们。真实 stdio fixture 的作用是证明调用入口接入分段读取，不用它替代完整 process-lifecycle 资格。
