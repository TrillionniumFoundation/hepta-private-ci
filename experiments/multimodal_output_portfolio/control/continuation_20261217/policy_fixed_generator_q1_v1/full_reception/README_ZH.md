# Q1 全部原件收取与独立验证

120 份原件共 38,832,479 字节已经完整收回。独立 saved-data reader 正常退出，105,781 项检查通过；32 个 bundle 含 2,432 个 payload，原始 payload 合计 29,090,486 字节。它核对原字、命名空间、CRC/SHA、清单、完整 checkpoint、固定 policy 字、整数化分支计数和保存质量/奖励字段的有理数一致性；没有重新执行模型、actor、codec 评分或 interval 核。

原 ZIP 为 22,907,415 字节，SHA256 `d6dc671ca67b6043283f03094c516bbfcbba010c9933e5856b242b2f25b95c87`。其 XZ 为 17,715,628 字节，SHA256 `062af8a139ab7f8f0bb66e90a876c7a5a68bf95cb2d60b2fb1acd590948faf8b`。整 XZ 的一次正常 Git 上传被单请求 16 MiB 上限拒绝；本目录以三个连续二进制分卷保存同一原字，未重新压缩。每卷正常 create_blob 返回了与本地独算相同的 Git 身份。完整远端二进制回读将在挂树后另行记录，当前清单明确标为 pending。

按 archive/PARTS_MANIFEST.json 的 index 0、1、2 顺序拼接三个**解码后的二进制**文件，先验证每卷字节数和 SHA，再验证完整 XZ。各 base64 编码有独立 padding，不能直接拼接编码文本。用不超过 64 MiB 的 LZMA 解码内存恢复原 ZIP，核完整 SHA、EOF 和无额外流，再按 ZIP 内原清单验收。原件的 385 次成功分块、16 个正常读取错误及本地准备历史均保留在 transport，不把不确定读取计成成功。

Q1 科学结论仍是 HOLD，保留 accepted `ef11b38c9b2db74c51930b042ece9f682d333faf52c8dfce958d58ab7334fee2`。本次完整收件不等于生成器接受。保存训练经验分布的 CE 增益完整上下界已在前一研究提交证明为负；文本 fixed-mu 质量也下降。reader 使用本地 CPython 3.12.16，只执行保存数据验证，不能冒充科学作业的 CPython 3.12.3 重演。它不证明未来目录无额外文件、不重新散列未在归档中的 target 原文件，也不授予生产使用结论。
