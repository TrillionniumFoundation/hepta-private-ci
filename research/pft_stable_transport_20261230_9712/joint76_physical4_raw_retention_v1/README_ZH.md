# 四个物理分块：原始 JSON 全量留存的正常 32 MiB 准备包

固定 witness 的228个dual token只有3种分母。以其形式乘积作共同分母可证明每份原reply不超过2,503,109 B，故无需压缩、删字段或变更原科学算法。

完整证明与运行边界见 PROOF_AND_EXECUTION_CONTRACT_V1_ZH.md。raw_replay_once.py准备原prepare 1次、generate 4次、merge 1次；raw_archive.py为已有owning outer提供终态后的一次ZIP_STORED收取接口。四原输入、common、packet、四reply、merged、源、trace与日志都在完整留存范围。archive上界30 MiB，独立outer JSON上界512 KiB，合计小于正常32 MiB。

状态为准备、没有新科学或测试执行。SOURCE_FREEZE_RAW_V1.json绑定六份执行依赖，原core/spec字节不改；固定profile、输入和待实例化的正常请求分别在INPUT_BINDING_V1.json与NORMAL_PLAN_DRAFT_V1.json。最终normal owning entry尚待root接线及全文审阅，不能把本准备包称已派发或已通过replay。

同进程四个物理坐标块不等于四主机。共同context、原76列D合同、完整4/4准入与228等式/能量复核均由原代码保持。已有native88结果不重跑；本replay不执行checkpoint、模型、优化器、RNE、owner CAS或旧UNKNOWN恢复。
