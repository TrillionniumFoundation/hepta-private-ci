# 原 CI 证据的后续持久保存

本文件记录冻结交付清单形成后的保管动作。原 `README_ZH.md` 和 `ARTIFACT_RECEIPT_R1.json` 中“尚未收到 library_file_id”的表述是它们形成时的状态；原字节、原清单和执行结果均保留。

完整原始 ZIP 现已保存为 `local_attempt_47c0e41b_run_53252209988_attempt_1.zip`，3,174,940 字节，SHA256 `3fb5b02ae8557a3bf3c25927ad9354b4191bc09886b0844872468bdf49fc13cc`。持久保存回执见独立的 `LIBRARY_CUSTODY_R1.json`，其中记录真实 Library ID、backing file ID、版本 0 及本地身份元数据读回。该动作只保存原 ZIP，没有重新触发 CI，没有执行归档内程序，也没有修改运行 53252209988 / attempt 1 的身份。

本目录包含冻结清单中的 23 份文件、该清单本身，以及此后增加的保管回执和本说明。新增两份文件不冒充原交付清单的成员。完整 ZIP 保持独立归档，Git 中保留原始文本与查验脚本；两份 ELF 及全部空输出、重复输入原字节仍在 ZIP 内。GitHub artifact 的七天到期不会被当成这次额外保存的替代。
