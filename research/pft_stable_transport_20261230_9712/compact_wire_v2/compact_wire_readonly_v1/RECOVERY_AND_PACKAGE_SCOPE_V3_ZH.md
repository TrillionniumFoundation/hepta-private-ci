# 重置后的恢复与最终包范围

本次执行环境静默重置发生在 V2 的六项 cleanup 资格已明确 exit 0、
完整结果已保存之后。最终 ZIP 打包尚未开始；没有未知终态的本分支实验。

29 份新增 source/qualification/freeze/report 文本从已持久化的完整原文字节恢复，
没有重新执行测试。V1 actual freeze 的全部字段由 V2 与 cleanup freeze 中的
冗余原元数据恢复，重组后的 15799 B 与已公布的原 SHA
c1c34511640e1e14b24201ec0f62033394f4ae8a9100314dfba545353c753ce9 完全相同。
V2 freeze 原 178d12270a2ad48537a6e101bb77572e69a454eb212db70825bee7ff49d9ffec
也完全相同。恢复不是新资格或新实际运行。

原 compact codec 的 43-member Library ZIP 经官方 helper 恢复并核原包
77781 B / e2d73023514a48e9106a52dba3fe77a0b35a054321739ff8f771b3610b64cc83，
已有 4 个共享 ledger 源只核对相同字节；其余 39 项恢复原字节。
原 ledger/core/readonly metadata 与实际封存输入由根代理恢复。
最终 source ZIP 收齐 V2 freeze 的全部 63 source/proof 文件及必要公共 metadata。

两轮新资格的完整 RESULTS/CONTROLS、operator receipt 与 stdout/stderr
均已恢复原 SHA。其临时合成 fixture 目录没有完整逐文件持久化，
因此没有重建，也不称最终 ZIP 保留了这些临时目录的全部字节。
原 frozen source 与完整资格结果没有缺失；可执行资格定义也完整保留。
本次不为了补临时 fixture 而重跑旧 16、补项 6、codec 14 或 ledger 10。

SOURCE_INPUT_BINDINGS_V2.json 是运行所需完整 75 keys / 71 paths 的索引。
NEW_FILES_IDENTITIES_V2.json 单列该 wire 分支新增文件的 bytes/完整 SHA，
不把目录路径数与 key 数混淆。final delivery manifest 再覆盖以上索引及报告。

本公开 source/proof 包刻意不包含原四个 sealed actual 私有 JSON 内容，
也没有 NPZ。它们的完整路径、长度和 SHA 位于 WIRE_INPUT_BINDINGS_V1.json
及完整索引中，由根代理既有私有 Library 包提供。源码依赖则全部随包提供。
