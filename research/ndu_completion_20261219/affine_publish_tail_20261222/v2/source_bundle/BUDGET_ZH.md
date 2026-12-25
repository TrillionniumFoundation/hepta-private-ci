# Publish-tail projection v2：固定费用与失败合同

## 原执行范围
新根为 /home/qian-qi/.cache/ndu-affine-publish-tail-checker-source-282018167c22-v1/revision_02；旧 v1 和旧 H1/UNKNOWN 全部保留。
复用同 d3 编译器、35798 B 实际 image、原六输入及 Z3 4.15.4，不编译、不运行 Native/神经模型，不重放任何旧 buffer 查询。
当前入口加载 9 件 Python（7 checker + cases + entry），另有原 IO/旧 checker 11 件；完整首末 pin 门保留。
新 runtime freeze 最多 32 件、各不超过 65536 B，freeze 不超过 32768 B。
历史 v1 文档仅作不可变审计来源；新入口只读取当前 SOURCE_FREEZE 列明的完整业务闭包。

## 原计算与新增归约
原四个模型仍为 96 instruction steps、4 summary applications、57 word loads、50 word stores，即 456/400 byte terms。
正常 25 memory events，四个模型共 100 个；仅记录原 Array/地址/值引用，不改原计算语义。
新增正常投影严格登记 25 events、13 loads、12 stores（10 private、2 external）。
规范化成功恰 54 calls/54 returns，硬帽 64；每次先登记并 checkpoint，再调用既存 Z3 substitute/simplify，返回后单独计数。
重新构造 256 byte terms、2 observer Selects、17 spatial guards。字显示单项最多 256 B、总共最多 8192 B。
这些是明确注册工作，不声称覆盖 Z3 内部 primitive 总数或已测 CPU。
每条查询仍 28 原假设加 1 个目标；17 guards 放在目标的否定分支，额外假设为零。
只替换第五完整外部 byte 目标，另外八目标和三个 raw-Array mutant 保持；没有附加 SMT/parser/check 调用。
原 query_once 仍逐项核 solver.assertions，保存实际脚本/结果；原未归约第五目标 direct result 保持 null。

## 时间、查询与输出
仍为固定 13 cases、9 Solver.check，预期 4 SAT/5 UNSAT；其余 4 cases 无 solver 调用。
原单 query 20000 ms、完整 proof 60000 ms、外层 160 s、H 180 s、512 MiB、CPU 100 全不变。
归约计时进入同 proof deadline；不保证归约或其余目标在帽内完成。
原查询单文件 1 MiB、QueryFiles 18 MiB/40 文件，正常 18 个 query/result 文件。
proof/RESULT/OUTPUT_MANIFEST 各 2 MiB，正常共 21 文件；final 32 MiB/64 文件门不变。
投影证书保存在原 proof 中，不增加输出文件或上限。

## 读取和来源
旧 f3 R4 每遍完整 39 文件/619419 返回字节，首末两遍 78 次；含 EOF sentinel 预留共 1238916 B。
原 1080 compiler 文件两遍、六实际输入两遍、source/selection 及新脚本结果 custody/final inventory 原流程保留。
原 IO 累计 read_reserved 仍 268435456 B。原静态正常预留上界 241198515 B（v1 STATIC_SOURCE_CHECKS），
本版完整 runtime payload 总量不超过旧 128802 B 加 65536 B，文件数不增；保守再加两遍 65536 B 和两个 sentinel，
得 241329589 B，仍低于原 IO 帽。freeze 使用原 32768 B 单项预留，不另扩大。
独立 source_identity 每遍 5 MiB、existing 不超过 128 件和 extension 17 件；solver 每遍 binding 4 MiB/library 128 MiB。
这两遍独立 identity 读与外层实测 IO 分开，identity_read_actual_bytes_measured 仍为 false。
从原 555764757 B 组合预留上界同样保守加 131074 B，得 555895831 B，小于原 603979776 B 总声明。
Python 导入/操作系统内存读及 Z3 内部操作不伪装成显式文件账。本轮不再次读取旧 tail 失败输出；其 pins 只作历史谱系。

## 失败和结论
任何结构链差异、未知地址、guard 反例、UNKNOWN、超时、来源变化、模板负例意外接受或末端失败均保留真实首错和 partial 费用。
投影失败的 events/counts/rewrite_returns 留在 proof，不记 complete；未开始的案例保持 not_run。
保留原 create-only 输出、close/fsync、首错与 cleanup 分离、stdout 后 checkpoint；不得拿保存 passed 字段代替实际 H0/双 EOF。
来源只读审计尚无实际 v2 Solver/H。后续只有原 13 项和所有首末证据完整闭合才是有限条件证明。
整体 f0/affine、loader/caller 到达性、实际硬件 ISA、atomic publication、production adoption 仍未证明。
