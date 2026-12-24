# f13 完整函数实际条件证明

固定 f13 [26802,29314) 的 17 项资格全部通过，实际 10 次 Solver.check 返回 6 SAT / 4 UNSAT / 0 unknown。
H `1a2a93c4fd9-d253-1efe2` 为真实 exit 0，complete/durable/terminal_confirmed 和双 EOF（285/0 B）齐备。
Root 完整读取全部 23 份原件 270,082 B，并逐件核清单、SHA256、十对查询与独立结果及八个新核心源身份。
F13_ACTUAL_ORIGINALS.zip 以 STORE 保存原件原字节；ARCHIVE_INDEX.json 给出成员偏移、长度、CRC 与 SHA。每个成员已与完整原件比较，未声称额外独立 ZIP 库验收。
主模型实际解释 13 个 Core block /147 个 operation、910 个机器步、34 个状态、8 个终态、16 次 IMUL，Core/机器各有4次摘要应用；单条具体路径最多一处调用。
这是固定 Python Core/机器模型下的完整 f13 条件组合：同 image 的 f12 及其下层纯函数、终止和 frame 合同、12288 B 组合栈与不可变代码分离仍是前提。公共 lowering、整个 affine、硬件 ISA 和生产采用没有提升。
错误实参、返回字、abort 外部写、RBX、IMUL→ADD 五种显式变更模型均找到实际 SAT 反例；原 image 和生产模块没有修改。
完整源码与固定请求见上级目录；原 source-only v1 decoder 上限阻断未实际派发，r2 精确修订保留于上级。
