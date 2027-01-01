# Native88 V3 的实际失败边界与已完成修复

本次记录来自公开研究提交 aa398ba2f6a794cb7239413c3fb07411c6666700 的 Actions run 53126076568，job 164511899166。结果为 B 阶段失败，scientific_completed=false，模型加载、模型 forward、安装均为 0。原始服务器时间保留在 job log；本文没有把它换算为已经连续研究 20 小时的证据。

## 已观察到的实际推进

A 完成全部 52 个固定对象下载，返回 335,617,260 字节；52 次正文 GET、53 次 HTTP open、1 次允许的重定向。B 对全部 52 个对象重新读取并核对完整哈希，三个 GPT-NeoX 类源码身份匹配。52 个供应对象仍只在临时 runner，完整正文没有随科学制品再次留存；来源 URL、长度与完整哈希已记录。

B 从锁定的 packaging 25.0 wheel 中加载依赖解析器。该 wheel 为 66,469 字节，SHA-256 29572ef2b1f17581046b3a2227d5c611fb25ec70ca1ba8554b24b0e69331a484。13 个实际加载模块均绑定此 wheel 的 zipimport 来源。12 项固定正负控制全部通过；没有执行环境 marker 过滤，没有移除重复依赖。`large_file_content_executed=true` 明确表示执行了该解析器源码；没有执行 Torch、Transformers 或模型。

annotated-types 原始 wheel 的依赖为 `typing-extensions>=4.0.0; python_version < '3.9'`，锁元数据使用双引号。原始与锁声明经解析后相等，此项已实际通过。这确认 V2 在这一位置的比较问题已经修复。

接着 22 个 wheel 的完整元数据检查通过，第 23 个为 pydantic-core 2.41.5，退出码为 WHEEL_TAGS。该 wheel 的完整 SHA 已匹配，依赖声明也相等。旧检查在标签相等之后才记录 Tag 与 WHEEL 原始身份，因此本次失败记录没有实际标签文本；不能据此宣称已经观察到压缩标签或 manylinux 别名的具体差异。下一步使用单个固定 wheel 的只读元数据诊断，保留完整 wheel 与原始 WHEEL/METADATA 后再确定修正。

## 成本、原始记录与复核

两阶段均取得原始进程终态，所属进程树为空，terminal_unknown=false。A 的 wait4 CPU 为 0.969412 秒，峰值 RSS 31,772 KiB，含清理墙时 4.638700485 秒。B 的 wait4 CPU 为 0.622827 秒，峰值 RSS 31,544 KiB，墙时 0.658127348 秒。子进程 CPU 合计 1.592239 秒。owner 最终回执写出前的自身 CPU 为 0.093102 秒，墙时 5.305681497 秒，峰值 RSS 21,128 KiB。owner 墙时包含子阶段，不与子墙时相加。setup、上传及完整工作流 CPU/RSS 未知。

24 个冻结源码文件执行前后身份完全相等。两个原始 ZIP 的全部成员已读取并检查 CRC；主制品 6 个成员共 114,633 字节，全部与 DELIVERY_SEAL 的长度及 SHA 相符；两份 RUN_RECEIPT 字节相等。主 ZIP 为 115,365 字节、SHA-256 e6eb0f4561d0aa3bc053e1316c5b86ecb21c67bf655cf102a41bfe91bc16b905；交付 ZIP 为 16,497 字节、SHA-256 27e4a10b3b71bb93c99b063de3431b8913debeec2a03965792549592f3f8d862。Root 对保存记录完成 17 项一致性检查，未重跑解析器或科学实验。

原 V1、V2、V3 失败记录分别保留。本次没有修改旧 admission，没有重试任何旧 UNKNOWN，也没有把环境检查进展算作 88 次模型 forward 或新的权重编辑成功。
