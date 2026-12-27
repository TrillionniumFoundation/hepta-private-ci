# 本审过早日志提示的更正

对 new7 G 的工具输出显示，审阅者曾把显示转义误读为解包后的 `stdout.text` 仍含转义，并向根发出“可能不满足冻结 pp_io.normal”的提示。该提示没有执行候选，也没有改写normal或源。

随后对已经保留的真实文件直接执行标准JSON解包和hex字节比较：stdout为319字节，text的UTF-8也为319字节，逐字相等；stderr均为0字节。`NORMAL_REVIEW.json` 在此前实际核验时就已正确记录 `literal UTF-8`。因此该提示已立即向根撤回，不能作为实际ABI blocker，不能据此生成新normal派生件、放宽consumer或修改冻结源。

实际 `n7_bootstrap.paths` 导入 `dependencies/window/source/pp_io.py`。它与window_recovery中的同名文件逐字相同：9,803 B / `8da189537338b092cca8f66ada16c3fc031df740e0ef4b0c1f4cae239511a638`。其严格 `text.encode('utf8') == bytes.fromhex(bytes_hex)` 谓词被上述原文件满足。

本文件只保留本审消息纠正，不影响 G 成功状态或仍需独立 R/T/S 的其余结论。
