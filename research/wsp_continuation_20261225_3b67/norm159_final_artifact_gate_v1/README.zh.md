# norm159 最终目录产物门

这是原 norm159 v1 之外的 controller 元数据门；原 44 成员 source bundle、编译/数值源码和预算保持不变。

原驱动的 pre-result 32 MiB 检查与单文件 8 MiB 检查继续适用。只有在原 job 的可信终态完成、原 RESULT 通过且本补充门确认**包括最终 RESULT 的完整关闭目录总量≤32 MiB**后，controller 才能接受该阶段成功。本门失败保留原产物与失败收据；不删除、不截断，不把请求大小当磁盘 quota，不增大计算预算，也不授权新的 norm 重试。

`FINAL_ARTIFACT_GATE.py` 只读原始文件。它要求 controller 先固定原 H request、可信 terminal 原字及 job/launch nonce、source bundle manifest、最终协议和 RESULT 的 SHA/长度。程序核 producer 原 key/argv/approval，再核原 source manifest 的 43 个载荷、原协议中的新源与所有输入 after pin。terminal 的真实性来自 root 已验证并绑定的 connector 回执；本程序不把任意本地 JSON 变成可信终态。

目录扫描通过 no-follow 文件描述符拒绝 symlink、special file、hardlink；每个文件/目录读前后都比对 inode、mode、uid/gid、nlink、size、mtime、ctime。全目录完整扫描两次，文件集、大小、身份和全文件 SHA 必须完全相同。RESULT 必须就是请求中绑定的原字。受控 producer 已完成和原 service cleanup 是关闭的证据；扫描本身不是对任意第三方未来写入的锁或永恒不变保证。

收据必须在 `compile_q1` / `run_q1` 之外 create-only 写入，避免自引用。建议放同级 controller 证据目录，不能放入测量目录。生产总量常量是 32 MiB，没有请求可覆盖的 limit；仅 tiny fixture 对 helper 使用 7/6 字节阈值来覆盖边界。

独立执行模板：

```text
python3 -I -S -B FINAL_ARTIFACT_GATE.py --request /absolute/REVIEWED_REQUEST.json --request-sha256 <exact-sha256>
```

gate 自身限 CPU15/20、AS128MiB、单文件8MiB、alarm30；如用 H，外层建议45秒、1CPU、MemoryMax128MiB、nice19，使用另一个明确的 metadata-only key。它只接受已完成的原 norm job，不启动/重放该 job。

`test_final_artifact_gate.py` 的十一项本地 stdlib 检查只生成极小普通目录和明确标为 fixture 的 producer 记录，覆盖总量含 RESULT、精确边界、内容/大小/文件集变化、符号链接/硬链接/FIFO、可信终态字段、失败 RESULT、qualification after 门、来源 pin、原 key 与外置收据。它不导入 norm/Hepta，不调用 oracle、Core/native 或模型。

当前没有真实 norm compile/run 目录可验。本件的夹具通过不能写成 norm 数值通过；未来实际门的请求必须由 root 绑定真实 stage 后再执行。
