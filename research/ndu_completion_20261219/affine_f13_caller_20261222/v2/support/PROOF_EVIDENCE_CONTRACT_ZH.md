# f13 完整调用组合：证明与证据接口
## 固定对象与返回范围
本片消费原 actual flat image 的 f13 [26802,29314)，不重编、不替换 image。完整 7-block Core 与完整机器 DAG 各自建模；唯一 E8 到同 image f12，四处 IMUL 使用固定 d3 的有符号 128-bit 乘积取低 64 位、signed CF、任意新 ZF 语义。该模型覆盖全部 u64 入参，不把有限 binary64 输入域偷换成证明前提。
## 五项新义务
入口地址/分离假设先求 SAT；内存越界、ABI 破坏、Core 或机器覆盖缺口、返回/abort/可观察字节差异四项分别求 UNSAT。每项独立保存完整 SMT2 与结果 JSON，5 个实际 Solver.check 共享 60000 ms 截止；查询每件最多 1 MiB。任何异常、unknown、额度或时间失败保留原始前缀与首错，不得生成 complete=true。
## 实际 f12 证据前置
verify_f12 要求 Root 后续绑定的 F12_PROOF、RESULT、OUTPUT_MANIFEST 三件完整 bytes/SHA，并读取 manifest 的全部 21 原件，含 5 个主查询及 4 个反例各自原始 query/result。源码中没有将尚未完成的 f12 填作已通过。实际元数据参数未绑定时本片不可实际准入。
f12 的 8 个核源码 SHA 与原 SOURCE_FREEZE 固定；f12 完整结果须保留 14 案例、9 次检查、源/编译器/输入/旧 callee 首末同一及无 Native/模型调用。新入口不重放 f12，也不重放其 f10/f11 的 25 个旧 Solver.check。f10/f11 前提经固定实际 f12 报告保留；本片直接读 21 个 f12 原件，不宣称再次独立遍读旧 56 原件。
## 栈、代码与调用摘要
f13 自身旧 memory() 的 4096-byte parent gate 不变。唯一 f12 子调用使用其既定 8192-byte combined frame；两者完整地址前提显式扩大为 12288-byte combined separation。该数值是新证明模型范围，不是原 H 内存额度修改。代码全段 immutable 且与可写 result/combined stack 分离是调用者/加载器前提，文件 SHA 不能证明实际映射。
Core 与机器共享按 f12 四个 u64 参数索引的纯函数 abort/value，但各自独立取得参数。机器执行真实参数表、E8 返回字与返回槽步骤。callee 的私有字节允许任意变化，其投影依赖 fixed frame/DAG 和低于当前 RSP 禁读门；不是声称 child stack 不变。
## 完成与仍未完成
complete 仅指固定 Python Core/x86 模型中 f13 在明确 callee/loader 前提下的完整函数组合。回执另外核全部实际查询身份、四处 IMUL 模型事件、正常/abort 外部字节与全部计数。原 public lowering_refinement、whole affine、硬件 ISA、生产 adopt 和 receipt 执行授权始终 false。f0 的循环/最终拷贝/三个外部 buffer 以及 f1/f3/f7/f8 不由此完成。
当前保存行为只创建/回读源码；没有导入候选、执行 AST/SMT/Native/编译或模型。最终资格请求另行固定实际 f12 三件 pins 和失败反例预算，Root 唯一派发。
