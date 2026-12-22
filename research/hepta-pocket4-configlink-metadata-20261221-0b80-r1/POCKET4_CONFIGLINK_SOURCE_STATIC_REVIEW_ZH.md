# Configlink 源静审

审阅范围：`probe_link.DRAFT.py`（13,036 字节，SHA256 `1d47d6c422c2f9d09d5cd51aa479763a00ee39b8f75d8386ef5aa7ac242e3e30`）、`PROTOCOL_SOURCE_REVIEW.json`、`SOURCE_REVIEW_ZH.md`、`ABI_SOURCE_BINDING.json`。仅阅读源码和冻结 JSON；未导入探针、未调用 ctypes/syscall、未访问 Pocket4 或目标路径、未运行夹具。

在当前冻结范围与明确披露下，未发现执行前阻断。

1. syscall 267 的固定 Linux x86-64/LP64 契约与显式 `long,int,char*,void*,size_t -> long` 参数一致。本调用没有浮点 varargs，FD 正值和固定 4097 长度在声明类型中可表示；空路径与 O_PATH 持有的 symlink FD 对应原允许语义。代码确实使用 `libc.syscall`，没有 libc.readlinkat 或 `/proc/self/fd` fallback。Linux v6.18 源表只作为稳定 ABI 来源，不假称现场 kernel 版本。
2. 八个既定路径由固定 seed SHA 约束；逐组件 `O_PATH|O_DIRECTORY|O_NOFOLLOW` 拒绝中间符号链接，最后组件也 O_PATH/NOFOLLOW。`readlinkat` 不解析或打开目标。末端 FD 在 try/finally 中关闭；目录链逐次关闭且 finally 关闭最后目录。异步进程终止仍依赖 OS 回收，不应由此扩张为任意故障下的独立通用 FD 安全证明。
3. 每条 symlink 只有一次 4097 字节请求。stat size≤4096、returned length<4097 与请求总量≤32776 三道边界都存在；返回满 buffer 会被拒绝。before/after fstat 绑定同一 descriptor 的 device/inode/mode/nlink/size/uid/gid/mtime/ctime；atime 明确不参与。因此只证明观察的 FD 身份在这些字段上稳定，不是目录项当前指向或整份服务配置的原子快照。
4. 未知目标正文不会经错误消息、traceback 或原路径字段导出。非 fragment 只保存长度/hash/格式分类；fragment 只在 ASCII、词法规范化、三个精确目录前缀和 `.service` basename 门后输出词法路径，且不 realpath。实际目标不存在或存在不由这条投影证明。
5. 实际 `-c` 源字节重新 hash/长度绑定，协议仍 DRAFT 时主动拒绝。2 CPU 秒、128 MiB AS、1 affinity、4 秒 alarm、64 KiB 写前 stdout 帽与最后 TERMINAL flush 后再验收都在源中；H 6 秒/cgroup 只声明请求值且 `cgroup_actual_verified=false`，没有偷换成已观察硬隔离。

输入 seed、源码、ABI binding 的身份字段与数据域相互对应。冻结执行后仍需原 H durable exit0、完整 stdout 及 terminal 门；任何中途失败只保留原记录，不从同 FD 元数据推导正文读取或进一步自动追踪目标的权限。
