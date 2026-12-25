# 发布尾段 v2：第五目标通过，第六目标仍 UNKNOWN

固定源码终点 2b6c5e0857e98118d7ed5a4d9392a3110fb1cea6。实际 H 1a2acdbe5c5-d253-25dea 返回1，完整、持久、终态确认，stdout285 B、stderr0 B、双EOF。整轮未通过；T01–T05实际通过，T06未完成，余7项未运行。

实际六次SMT查询为1 SAT、4 UNSAT、1 UNKNOWN。第五完整外部字节投影的归约查询20580 B，在0.936712353秒返回UNSAT；第六返回槽与函数收尾查询54744 B，在20.026153763秒返回UNKNOWN(timeout)。原单查询20秒、proof60秒、H180秒、512MiB上限保持。四个原模型共96步、57 word loads、50 stores；新投影完整核25 events、54次规范化、17个目标内空间guards，未将guards加为假设。

来源、1080编译器文件、六输入和inherited首末相等。因第六目标中止，inner retained_evidence_after仍为null，不能用outer完整身份代替该未完成步骤。旧v1第五目标UNKNOWN及其原件保持不变。

Root全文读取15个原件共234722 B，逐件核SHA与清单；完整STORE ZIP为237436 B，SHA256 8b629e5275206bea9c8eadc042637258362300f99d8d0155285fbeb7a53da14d。归档保持全部六个原SMT脚本及结果、proof、RESULT与清单。这里只报告固定模型和原callee前提下的局部进展；整体f0/affine、hardware ISA、调用可达性、原子发布和production仍未由此闭合。
