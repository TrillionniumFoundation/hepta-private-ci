# 本次公开发布的内容与复核入口

实际结论见 POST_RUN_REPORT.zh.md；README.zh.md 是执行前冻结原文，原字保留。PUBLIC_RESULT.json 是已通过 q3 的去路径摘要；PROTOCOL.public.json 是明确标注的派生版本，不能替换原冻结协议身份。实际 q3 协议 SHA256 为 62b104d4426abe3ed2bab9e40b37c5710839d4ad3e06583ce6c473313739b4aa。

本目录公开产品 core、资格 driver、原 HIA/codec 引用、去敏结果、失败历史与独立审计。原 source catalog、完整状态、owned SQLite、缓冲区、各次失败原始日志和冻结历史进入用户私有证据包。公开目录本身不包含全部私有运行输入；复现须先由用户私有包恢复原目录与输入，或者明确建立另一份独立协议。复制的 SQLite 取证副本也不能充当原 physical journal 的恢复身份。

最终 core SHA256 为 b6b92b32447d21434e6ff7b91fa03a947b4c9334ae3a2f5711d585a9c2f4241e；driver 为 dfce3ea13ee3d5ac7022f2fca139720b1ccda43ffaa1f3a20c1792e932db2104。v1/v2 静审文件保留其当时的源身份；之后只修资格 driver 的 workload schema 与源码格式标签，失败未覆盖。正式产品 core 与两份候选参数未因这些准入失败修改。

根级独立审计直接读取保存的两份 SQLite 和实际 artifact 原字，未导入或调用 HIA。它以独立整数公式核对 42 行 affine 的全部 252 个 Q192 分数、合法 argmax 和 tie bitset，核对 84 个缓冲区身份和 10 条 complete root 决策，并将 53 次 dispatch 日志与原 owned intent 匹配。主 9 个 generation 最终恢复完整祖先，0 active lease；独立 UNKNOWN 仍为 8 complete、1 pending、1 root lease。审计未利用外围返回记录为 UNKNOWN 补造 terminal。

审计 JSON 的 main 行中 UNKNOWN_out_of_band_return_not_used_as_terminal=false 表示该行不属于 UNKNOWN fixture；unknown 行的 true 才记录该专门断言。两行计数、实际数据核验和全局 no_reinterpretation_of_UNKNOWN=true 分别保留。

这是两个既有对象、一个固定 source 世界和三条路径的工程资格。它没有连接生产 Runtime provider，没有重新训练、重新规划或证明收益改善，也没有通过两 law 非退化门。K0 为 SUBMIT_0=4；K32 的 secondary 退化继续保留。
