# Gaussian R2 原始 ZIP 完整恢复补充审阅

## 结论

原先缺失的完整原包现已只读恢复，并保存 Library v0。2027-01-01 12:28:26 UTC，本地拼接并从磁盘读回的 ZIP 为 **29,269,170 字节**，SHA256 为 **b3390f57c3a75e2c1377e45704b62b9476ae5dc332bbf5c4830ac58fd2979fc2**，与固定 b522 的 RAW_CUSTODY_R2 记录及恢复前后远端 file_info 完全一致。

逐一流式读完 **2,395 个唯一成员**，CRC 和长度均通过，全部成员 SHA256 已记录；总解压逻辑字节为 **37,313,629**。没有把成员解包到磁盘，没有导入或执行归档中的程序。

- 本地完整原包：`/tmp/Hepta_Gaussian_R2_Native_VM_Original.zip`。
- Library：`libfile_fde3_f-8c46e0ed28408191920dfbbbbcd80c50_8da960a3c0b48191a74898256d846263`，version 0。
- Library 上传返回成功，file_size_bytes=29,269,170；返回的 version xattr 及 Library ID xattr 均已设置并回读，原文件字节和 SHA256 再核不变。

本补充关闭原件保管缺口。旧报告、旧 RAW_CUSTODY_R2 中当时“未恢复完整本地包”的状态与原部分归档均保留，不追溯改写。

## 固定来源与恢复过程

远端仅使用已配置 rog 主机，读取：

`/home/qian-qi/hepta-gaussian-783604-r2/native_gate1/output/NATIVE_VM_R2_RAW.zip`

全部 447 个分块绑定版本：

`66306:45824210:29269170:1798799246903085773:1798799246903085773`

每块核对 offset、next_offset、长度、eof、完整文件大小、路径、版本和 chunk SHA256。整包 SHA256 另由本地 hashlib 对落盘文件重读核实。

此前保存 145 块；两次 SSH session 并发拒绝和六次 UNAVAILABLE 通道错误均保留。一次正式 h_host_health 返回 healthy、authenticated=true、reachable=true，SSH 往返 21.180666 ms。恢复后最多两路并发，302 次读取全部成功，无新增错误。累计 binary_read 455 次：447 次成功块读取、8 次历史错误。相同 offset 的幂等重取仅恢复原文件，没有重派科学任务。

原部分归档仍保留独立身份：

- 9,522,659 字节；SHA256 `3aa737163eba49aafc89de840d98468c15beeefabc7f81ae33f36b8063b06251`。
- Library：`libfile_fde3_f-fbce9c67caec8191a379ab751ab60b6f_8da960a3c0b48191a74898256d846263`。
- 原部分保管回执 Git blob：`fb3c6d9936d55d77ea867ea83ea3d9228da9ecf6`。

另从这份已经冻结的部分 ZIP 内读取全部 145 个 .bin 成员，与完整 ZIP 相应 offset 逐字节比较，**145/145、9,502,720 字节全部相同**。最终组合交付可用完整原包替代重复的部分字节包；原错误、部分回执及旧 Library 版本仍须保留。

## 清单闭合与成员身份

除逐成员 CRC/长度/SHA256，本次还读取包内两份原始清单，与已验证的成员索引逐项对照：

- NATIVE_MANIFEST.json 中 23 份冻结输入，全部大小和 SHA256 相符。
- output/ARCHIVE_MANIFEST.json 中 2,370 份原始输出，全部大小和 SHA256 相符。
- 加上两份清单本身，恰为 2,395 个成员；无缺失、额外成员或重复路径。

FULL_MEMBER_INDEX.jsonl 为 499,758 字节，SHA256 `9a10efe042e4acedc6a3e489fd9cc36c7bf6ae15a748eb8f6d6b97a9afdf0cdf`。对应 gzip 为 123,956 字节，SHA256 `5ae04b1c1b57976d6cdf60620e3d80bc086eb72869aaaec0e54d2bd26f62cf73`。

FULL_CHUNK_INDEX.json.gz 为 20,785 字节，SHA256 `412759b789aa5986441fb0a4225931d82ec53ee311357328ad91644b25c3dfe1`。

## 原始实际结果的边界

本次仅解析保存的 JSON，没有重算数值比较、运行 VM/native 或调用参考器。NUMERICAL_RESULT.json 仍记录：

- native 调用 793：780 个正例、11 个 Core 拒绝、2 个 ABI 拒绝。
- VM 调用 23：12 个正例、11 个拒绝；并非全部 768 步都运行 VM。
- 保存的 NATIVE_CALLS.json 数组为 791 条，另两项属于 ABI 控制；VM_CALLS.json 为 23 条，REFUSALS.json 为 13 条。
- 756 个精确标量比较、780 个 host 状态比较、12 个派生 next 比较。
- owner、adopt、training 均为 0；service_or_daemon_qualified=false；universal_refinement_proved=false。
- wall_through_checks_seconds=54.30901396799891 是作者原执行记录，不是本次恢复耗时。

恢复验证进程 exit0 仅证明原包及清单核验通过，不能替代原科学 gate 的外部 durable terminal。原科学实际资格继续绑定已保存的小回执、原始运行身份及此前独立审阅。本次没有解除旧 UNKNOWN cloud 请求，没有产生新的模型或 HIA 科学成绩，也不把不同 R19 源的 820 / 56,989 检查转移到该 Gaussian 包。

## 本次工作量与保存范围

完整拼接、磁盘重读和全成员流式校验自身 wall 为 0.810357397 秒，process CPU 为 0.807971628 秒，Linux max RSS 19,012 KiB。该项仅覆盖本地验证程序，不包含远端传输、后续清单/部分包链接检查或作者原科学运行。

本次科学运行、模型运行、native 运行和归档程序导入均为 **0**。全成员字节完整性验证不等于对全部 2,395 个成员逐行语义审查。固定 b522 的 44 件语义审阅及其范围保持原样。

补充小包保存恢复元数据、原错误、健康检查、最终远端身份、Library 回执/xattrs、只读验证源码及真实 terminal、完整成员和分块索引。29 MB 原 ZIP 已独立保存 Library，不重复嵌入 Git 文本小包。原部分 ZIP 的完整字节仍在旧 Library 版本，补充小包仅保存其元数据和与完整包的逐段比较回执。
