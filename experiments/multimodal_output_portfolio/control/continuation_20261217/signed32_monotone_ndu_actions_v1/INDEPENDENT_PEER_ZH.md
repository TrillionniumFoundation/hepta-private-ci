# Signed32 whole-NDU 工程门独立静态审阅
结论：在本报告明确范围内未发现静态阻断；可供 ROOT 按原正常流程发布工程事件。没有执行新门，也没有为 c55ae 源预填编译、测试、fix 或 fmt 成功。
## 固定对象与责任
产品提交 c55ae4afb97681fba69ea9114c91cb8082e2d5ed，tree f5fa1649c8139aa319f406461c0ec22b493445f1；唯一直接父、FORMAT_BASE、HISTORY_BASE 均为 6c7b8adfd8470c8162ac7da665708b3c2ba331b0。
全文读取 helper bc5d17e2ebcb88e848cf00b71a74950000559f5f（437 行）、workflow 31272207ba6728f61bdb7b8f71c34e56fc8f1b67（202 行）、RUN bab350152c67b1eb40098070fd5b939b91410e2a（994 行）和完整差分/目录观察 97a637f672165b0f54cc0afa646bf3cdcad9cb07。
本次独审对象是 ROOT 派生的工程门。本人是 signed32 产品模块的作者；本报告不冒充该产品实现的第二份独立数学或 Rust 源码审阅。ROOT 对该产品的既有独审另保留。
## 精确增量与真实源
20 组 helper 替换与 9 组 workflow 替换均按真实出现次数顺序正向重建、逆序恢复完整基线；两方向全字相同。基线是 fee4634f5d353dbcc39705b66c9c895b77d3f47f、4076ed58ac694e370b3ab33c1e9fb87b1bd631a7、75359c0cc7953faa733a9dd5c6b91c061a45d0f9。
16 个非 main 辅助函数的定义正文全部原字不变，包括 protected_lines、snapshot、子进程清理、命令截止及完整 JUnit 保留。main 的操作差异已被上述完整文字差分穷尽；没有新执行框架或门槛放松。
独立 normal compare 为 ahead 1 / behind 0 / 12 路径；仅 lib 和两个 signed32 新文件是 Rust，另 9 项为状态/审阅文档。不存在 archived .rs，三个实际 live Rust 路径恰与写许可、FORMAT_RUST_PINS 和 history_changed_rust 相同。
经正常 Git commit/tree 读取，独立重算 11 棵树全部 Git 身份；460 项目录观察逐项相同，78 个源针均映射到该提交下的 regular 100644 blob，bytes 与 Git 针相同。没有使用作者目录表代替独立目录读取。
相对旧 76 针，73 个完整 tuple 原字继承、3 个更新（lib 与两份已经应用的 monotone fmt 后像）、2 个新增 signed32 源。五份变化/新增文件又按固定 c55ae 正常 fetch 全字重算 bytes/SHA256/Git，全部吻合；没有宣称本轮重新下载其余 73 份全文。
78 源合计 1,149,620 B；初始原件与五份完整未变快照的名义总和 6,897,720 B 与 RUN 一致。此为该固定源的数据量，不是未来磁盘预留保证。
## 测试、格式与身份接线
旧 47 个 required 顺序与名字完整保留，新增 8 个恰为 signed32 实际测试定义，合 55 个唯一 required；每项绑定正确源针。新 8 个 fn 在实际后像各出现一次，没有把 required 数量当 whole-crate 总测试数。
仍为单个 codex-hepta-ndu 的 whole-crate just test --locked -p，随后 scoped just fix，再 just fmt --base 6c7b8ad；没有测试过滤。实际 formatter 仍为原正常脚本 4daa7e471c5ccb8b80ec8c7ebc47ddd187e1afbb，格式基线恰直接父；仅这三个产品 Rust 路径可在后处理改变。
workflow 的 engineering checkout 绑定实际 github.sha，产品 checkout 固定 c55ae；helper 额外要求两个 SHA 不同、单次正常 push / run_attempt 1、完整 engineering 和 source tree 针相等。两个 engineering_sources 的 bytes/SHA256/Git 与实际新 helper/WF 相等。
新路径、schema、并发组、artifact 标签、source/tree/base 及 78/55/12 阈值均已接到新身份；旧 f7d7/fe669 源身份不残留于 operative helper/WF。RUN 对旧 186 通过的引用仅是明确历史字段。
## 原资源与原件保全
LIMITS 原字不变：command 2040 s、test 1200 s、fix 600 s、fmt 120 s、短命令 30 s、清理 2 s、最后捕获 90 s。workflow 45 分钟外壳、36 分钟 gate、5 分钟 toolchain 与 1 分钟日志步不变。
原 160 路径 / 单件 8 MiB / 单快照 64 MiB、短 private TMP、同源工具版本及保护行比较均不变；全过程原件和每阶段源快照的逻辑原字继承。
5 件关键原件 logger 沿旧逻辑，仅改新身份：raw 合计最多 6 MiB、8192 B 分块最多 768、编码总 12 MiB、index 256 KiB，AS 128 MiB / CPU 20–25 s / alarm 45 s 不变。NOFOLLOW/stat7/逐块 hash/完整 manifest 对照及 create-only index 仍在；正常 artifact 同时保留。
日志 complete 表示字节列表读完，transport_verified 与 gate_passed 是分别核查的字段；不能把 footer 的 all_complete 单独当门通过。错误保留、transport false 导致该日志步非零的行为原字未改。
## 结论边界
RUN 的 actual_execution/current_source_test_result/current_source_case_count 均为 null，postprocessed_content_tested=false。旧 186 pass 不覆盖新 signed32 代码，未来 fix/fmt 的后像若改变仍必须按原规则单独审阅；本报告未伪造实际结果。
附随 803 条独立纯数据/文本检查全部通过，其中包含完整目录项逐项核，不是 803 个测试或独立科学实验。未发现未闭合 reader 负记录；候选源未改。
本轮 0 AST、0 Rust/Python 候选执行、0 编译/测试/CI、0 H、0 ref 写入。最终实际事件及其结果由 ROOT 独占操作和接收。
