# 原 TT2304 CI：完整 ZIP 与失败记录

本目录保留原 CI run `50206482207`、artifact `17193138561` 的完整 ZIP。
ZIP 为 1,356,515 字节，SHA256：

`8ac00fda7447de5b8149a8159321aebadce6da87b04713506028b72262677448`

Git blob 为 `5421bbc8509c9743a6dc0de4c12472294407d805`。
从同一不可变版本读取的 21 段都逐项检查 offset、长度、版本与 chunk SHA256，
拼合后重新计算全 SHA256；上传 Git 得到的对象 ID 与原下载器值也完全一致。

## 原始成员与身份闭合

原下载作业 `1a287714dfb-774e-4388` 权威 exit 0、未超时。
其 H argv 内实际执行的源字节与 download_source.py 完全相等。
该源逐项读取 167 个 ZIP 成员，检查路径、长度和 CRC，并生成每件 SHA256/Git ID；
解压总量为 5,355,681 字节。此恢复没有重新执行下载器或数值作业。

完整 ZIP 包含全部 167 件；archive_inventory.json 保存其逐件身份。
另将六件关键原文件按 CI 内的原路径展开，供直接阅读：
外层和内层 manifest、format receipt、runner receipt、空 child.stderr 与完整请求前缀。
原外层 166 项、内层 105 项全部与 ZIP inventory 的相应路径/身份一致。
所有原始 H 文本逐字保留在 raw_h；二进制段中的大数与版本字段没有经解析后重写。

## 原 CI 的实际结论

原 CI 没有通过 TT2304 完成门。runner receipt 的 passed=false，
唯一子进程 exit_code=-24、complete=false，phase.timeout=false，
进程组已清理。原 CPU 限额仍为 20/21 秒，AS 为 256 MiB，
单核 affinity=[0]、nice=15；观察到子进程及后代 CPU
20.121489999999998 秒，总 CPU 20.243962999999997 秒。
原 late_failure 明确记录 CPU/发布后检查失败。

actual_request_results.jsonl 的原文件为 649,104 字节，
包含 2,069 个互异 state/role 记录。逐行读取确认这些已完成记录的 native_word、
vm_word 与 expected word 相等；原文件以换行完整结束。
它是原 2,304 请求计划的一段已完成前缀。输出 verification.json 没有生成，
不能以这段前缀或完整 ZIP 的恢复成功代替原门槛通过。

格式门原 passed=true，34 个源绑定 before/after 相等。
原 outer all_gates_passed=false 和 downloaded_zip_independently_verified=false
保留原样；后一个字段写于 CI 内部，不能被此次事后下载核对反向篡改。
此次全 ZIP 核对结果单列在本目录 VERIFICATION.json。
prepared 新源的 CI 属于另一 run，应按它自己的原终态和完整结果单独评定。
