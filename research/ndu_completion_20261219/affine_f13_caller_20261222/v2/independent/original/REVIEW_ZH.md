# f13 完整调用片 A/B/C：独立源码审阅

## 结论：有一个确定接线阻断

固定候选根为 `/home/qian-qi/.cache/ndu-affine-f13-caller-checker-source-282018167c22-v1`。本轮完整读取 A/B/C 的 13 件 payload 和 3 件清单，共 16 件 76,448 B，并首末全文核同。没有 import、AST、decoder、SMT、Native、模型、H 或 Git 执行，也没有读取控制侧件载荷。

**F1：新四参数窗口必被旧 decoder 的原界拒绝。** hia_affine_f13_binding.py 导入并调用原 hia_affine_call_binding.decode_call_window。新固定窗口 [29202,29291) 为 89 B，四对 load/store 加五条收尾指令共 13 条；本轮完整读到原 decoder 入口限制 len(raw)<=75，循环限制指令数<=11。因此即使新 validate_layout4 成功，正常 bind_f13 仍会在旧 byte cap 首先拒绝。

原 call binding 精确身份为 9,003 B / `395ea513fde1c36384eccf2c67b74f1c104695f1b24b9e57df6f09e1249a18dd`。这不是推测实际 SMT 性能，而是固定常量与实际函数门的直接矛盾，已立即报告 Root 与作者。旧 profile 和源码应保持；新 f13 修订需要独立固定 89 B/13 条对应检查，或对既有完整 f13 decoder 的结果严格截取窗口，保留连续边界、全部 Instruction、唯一 E8 和绝对/相对 PC 对应。作者已确认，修订尚未由本报告读取。

## 1. 四参数与固定源码范围

候选绑定同一原 image 的 f13 [26802,29314)，2512 B / `e1a5cf8672fdf7a9c141a2c2aa4cd38389c34aaac7979a2d584e8d40f6c74710`，原 Core 七块、52 操作、82 个 first-encounter 名称和 1904 B frame。四参数 v61/v91/v85/v94、RBP 偏移 -784/-1264/-1168/-1312、结果 -1328、四槽 scratch -1904 和结果 scratch -1392 均严格固定并互不重叠。

新 validate_layout4 没有改旧 arity<=3 的布局门；但仅另设布局门尚不足以解决 F1 的 decoder 界。其余源码/完整 image、callee f12 的范围和 SHA、固定编译器生成源仍由原绑定链验证。

## 2. IMUL 语义

完整 decoder 新增的两操作数 IMUL 只准入 REX.W 寄存器形式，并要求四处实际位置 1832/1857/1882/1907 均为 RAX,RCX。机器模型先从旧寄存器读取并符号扩展到 128 位，再取低 64 位；CF 比较全积与低积符号扩展，ZF 每次为新的任意布尔。目的/源别名不会因先写寄存器而改变原乘数。

符号与无符号解释相差 2^64 的整数倍，故低积等于 Core u64 int.mul.wrap。模型允许的后续条件只使用 CF/ZF，未错误赋确定 ZF；四处静态位置与按路径实际解释次数分别登记，未把模型计数称为 Native 或神经 MAC。

## 3. 调用、返回与嵌套 frame

Core 和机器共享按四个实际 u64 参数索引的纯 A12/V12，但两边分别取得参数；机器从真实 scratch 读取，不预设它与 SSA 实参相等。E8 真实写精确 continuation，正常分支写 8 B 结果并核返回字；abort 在正常结果写入前保存外部 memory，不进入 caller continuation。六个保留寄存器按明确 callee 合同保持，其他 volatile 和 CF/ZF 任意。

设初始 RSP=S：父普通 frame 在 S-1912，E8 返回字为 [S-1920,S-1912)，callee 的 8192 B private 区间为 [S-10112,S-1920)。12288 B 的组合分离前提包含这个实际范围；父每次普通访问仍用旧 4096 B/current-RSP 门。全部 ordinary RSP/RBP 写点只能为入口 1/4，LEAVE 必须立即 RET，故摘要后不会重新打开或读取 child-private 区域。

child-private 被投影掉，语义允许任意改变；不是宣称原私有字节保持。外部 argument/result 与完整组合栈分离、完整代码 immutable 且与可写区域分离，仍是显式 loader/caller 前提，文件 SHA 不能证明实际硬件映射。

## 4. 条件证明与保留证据

五项查询依次是地址假设非空 SAT，以及内存、ABI、完整终态覆盖、返回/abort/外部字节差异 UNSAT。共用 60000 ms 截止，单查询 1 MiB；源与 solver 首末身份、完整 query/result 分别保存。unknown、时间、额度或异常只能 incomplete；序列前缀不冒称完整五义务。

C 批要求实际 f12 的三份元数据 bytes/SHA，并核其 20 个清单成员加清单自身，完整 21 件；五个主查询和四个负对照的 query/result 都必须闭合。消费者核 f12 的八源身份、同 image/Core、14 案例/9 查询、原 source/compiler/input/callee 首末，以及原 f10/f11 的传递前提。没有在本层重放旧 callee，也不宣称再次逐件独立读取旧 56 件 callee 原件。

本轮只审这些消费者源码，没有读取或核定 Root 尚待绑定的实际 f12 三份元数据或全部 21 原件。最终入口、fixed request、实际 f12 H/发布身份和本片有限资格仍须另审；A/B/C 自身没有实际执行就绪资格。

## 5. 范围与下一修订

在已读 IMUL、summary/frame、proof/receipt 消费者中未发现第二项确定阻断；这不是整个 caller 或生产执行已通过。必须先修 F1，再对具体修订字节及最终入口做审阅。原 public lowering_refinement、whole affine、hardware ISA、production_adopted 和 serialized receipt execution authority 均保持 false。

| 清单 | 字节 | SHA256 |
|---|---:|---|
| BATCH_A_MANIFEST.json | 892 | 833553c6ad442c3aed2f94867f6d76fcbea8ac69955eaad43842ce734f3b1919 |
| BATCH_B_MANIFEST.json | 749 | 51ea3a8c204dd12658df5480dbc358c16c0305a95e2295c277d4173d6db565fa |
| BATCH_C_MANIFEST.json | 921 | 709866911a00b783cd638c775e78250555437c636e0beb09e1a5e9a91dacf0b6 |

完整首末身份和原 decoder 读取身份见 READ_IDENTITIES.json。本报告只保存独立结论，不改变候选或旧 proof/source。
