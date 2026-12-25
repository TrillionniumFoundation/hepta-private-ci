# HIA publish-tail v3：返回分量归约与最终接线独立窄审

## 结论与边界

在本报告列明的源码与元数据范围内，未发现确定的逻辑或接线阻断。十个返回分量由原目标逐项绑定，归约仅使用原 28 条 H 中的五个初始字等式以及完整原字事件链；两个归约目标各自包含 17 个 guard 的失败析取，没有把 guard 偷加为假设。
本轮完成 25 个不同文本对象、185189 B 的完整首末读取与 SHA256 相等核对。范围包括四个新 Python 核及其四个精确父源、未变 model/binding、原 query writer、归约正文、入口的相邻接线和最终清单。
四源差分 11 hunks，新增 55 行、删除 21 行，逐字正反重构均成立。没有运行 Python、AST、parser、SMT、Native、H、模型或 AD；没有写宿主、tree、commit 或 ref。
本报告没有重新收取旧 39 个实际 buffer 证据、1080 个 compiler 文件、实际 image 或本次实际求解输出；实际 H 的审收与本源码结论分开。收到 Root 的实际完成消息不能替代这里未做的原件核收。

## 固定对象

总索引为 b19c5b664931be57862f79cf2dabf58747485e82，10730 B，SHA256 ac60156bca81dfc87e0cb8f66627787a7883acfe351525da0bf26196e0ea7908。
SOURCE_MANIFEST.json 为 ef8582e68e3006641afbe49127b622d3dcef6fe2，4942 B，SHA256 425dbefe0da08680921e9d59a3ddf00b028337ff902f9d49c236be4c63078e63。
索引的实际库存是 25 个非索引文件、163671 B；连同索引为 26 件、174401 B。本文采用文件内实际统计，不沿用消息中不同的字节合计。
固定源码根为 /home/qian-qi/.cache/ndu-affine-publish-tail-checker-source-282018167c22-v1/revision_03。
实际 image 的既有绑定仍是 35798 B / 01f1c51157ff814e95eca3cc13c80cd35fe8a9fdba7bb1e162924cb36b701742，窗口 [8160,8323) 共 163 B / 24 条，CALL 在 8264、续点 8269、callee f3 为 [10329,11252)。这些是被审源码的绑定，非本轮新读实际 image 的声明。

## 一、原假设、事件与观察域

1. projection.py:75–86 要求原 normal 路径与完整 TEMPLATE 逐 PC 相等、H 恰 28 项，并把最后五个 H 与同一 initial Array 的 Read8 等式逐项 AST .eq。不能从任意传入数据造出这些初始值。
2. projection.py:87–97 对原 15 个 8 对齐 frame 地址规范化，保留 15 个完整字范围 guard；事件列表必须恰 25 项。
3. projection.py:99–139 对每个事件核 before == 当前原 Array；load 必须是该 Array 同地址的完整 Read8 且 after 不变；store 必须是完整 Store8 的原 after。最终 current 必须 AST .eq 原 row.memory，故没有只选取方便的子链。
4. private word 彼此的区间不交来自固定的不同 8 对齐偏移与不回绕/inside 条件。每个 external write 另有非回绕和与整个 private stack 分离的 guard。两次 external write 之间即使别名，也保留原顺序，未假定它们互斥。
5. 外部 observer 仍是原 model.address 的自由 u64。projection.py:148–150 仅排除原 complete private stack；不是只比较两个示例地址，也没有把 observer 域缩为结果字。
6. f3 的 private-stack 摘要投影仍依赖原第 3 目标证明 20 个 callee 假设及 normal 域，和第 4 目标证明全部五个 post-call 读与 callee-private 区间分离。goals.py:29–45 保留这两项，不用 v1/v2 已通过记录填入本次结果。

## 二、完整十项返回与逻辑方向

projection.py:151–163 从原 row registers/return_pc 取 RAX、RDX、RSP、RBP、return-PC、RBX、R12、R13、R14、R15。
对应预期为 256、原 result 指针、frame+16、原 saved RBP、原 return-PC 和五个原 callee-saved 值。
输入 original_wrong_return 必须是长度 10 的 list，且由这些实际/预期重建的 Or 与原目标 Or 做 AST .eq；固定顺序也受该门约束。完整 result-memory 字仍独立属于外部字节目标，没有被十个寄存器分量替代。
每个 actual 分量只调用一次原 normal；expected 保持原表达式。该规范化所用替换均来自已逐事件证明的字等式。等式同余因此在同一 H 与 guard 成立时保持每个不等式的真假。
两个归约目标的形式都是“任一 guard 失败，或归约后 mismatch”。所以新目标 UNSAT 是原 mismatch 不可达的充分证明；本报告不将其称为无条件 AST 同一或任意 guard 下的等价。
尤其不能删除 guard 失败析取后声称原结论；原代码 projection.py:174–181 明确保留它。goals.py:53 为九项全部复制同一 list(model.h)，没有追加 guard 假设。
原全外部 Array/返回字反例三项仍用 model.run 的三个 raw mutant 和 model.byte_mismatch，未借用投影目标规避负对照。

## 三、有限工作与实际 query 接线

原 54 次规范化分解为 15 frame 地址、2 external 地址、25 事件地址、12 store 值；新加 10 个返回分量，成功总量恰 64，未提高旧硬帽 64。
256 个 byte term 的分解为 5×8 初始 Read8、13×8 事件 Read8、12×8 原 Store8、2×8 投影 Store8。observer Select 恰 2；guard 恰 17。
tick 在工作前登记并 checkpoint，实际返回再增加 rewrite_returns；失败保持 partial、当前 phase 与首错。成功门同时核全部事件/读写/返回分量计数，不能用只登记未返回凑足。
goals 仍 9 个实际查询、4 SAT / 5 UNSAT；四个非 solver 案例组成总 13 项。三个 raw mutant 的目标保持原字节。
保留的 query writer hia_affine_publish_proof.py:query_once 将 H 与目标同置于实际 Solver，并核 assertions AST，同一份 sexpr 保存后才 check；仍 1 MiB/query、单次最多 20 s、总 proof 60 s。
proof 为第 5、第 6 项分别记录 external_byte / return_slot_and_epilogue 归约身份，两项 original direct result 保持 null。
receipt.py:105–139 必须消费同次全部 9 个独立 script/result，核顺序、29 assertions、真实结果、单个 check-sat、全文 SHA 与保存行相同。不能以旧 UNKNOWN 或早期部分通过代替。
SAT model printer 的手动长度截断标志仍不保证完整 valuation；源码保留该限定。

## 四、最终 freeze/map/request

SOURCE_FREEZE 的 16 个业务成员共 130016 B；完整物化加清单为 17 件、132435 B。
MATERIALIZATION_MAP 的每个 relative/target/blob/bytes/SHA 与总索引和 freeze 逐项一致，target 全为新 revision_03 下的同名路径；未把旧目录改写成新身份。
九个 Python pin 与 SOURCE_BINDINGS 一一对应。原 entry 的 14288 B / 09b973e8… 与父源相同，源码根仍由 __file__ 求得。
entry 保留 11 个固定继承源、原六输入、d3 全 source map、固定 Z3 selection 和旧 f3 的 39 件证据首末读取。这里核了清单/消费者接线，不冒称本轮重读这些全部原件。
请求的脚本/cwd 指向新根；freeze SHA 为 1b480a859eee602d5cefad87c83273966d0f318a4d426e93910ac0c24877e8e8；selection 仍 4c62041db0331dc95e9f100be8aaf7327b5ef8159ca6aa9fb3ca7886dc1c7c63。
原 H180 s、512 MiB、CPU100，outer160 s、proof60 s、query20 s、21 正常输出、64 文件/32 MiB 总输出上限均未放宽。
CASE_PLAN、BUDGET、SOURCE_BINDINGS 与实现的 64 rewrite/10 return/17 guard/9 query 相接。metadata 中 actual_new 为空是冻结时的状态，不是对后来的真实运行作否定或预填。

## 保留未证项

本结论限同 image、同 source、同假设与已审有限 ISA 模型中的 tail 组合。
caller 到达该窗口、入口三缓冲区/映射事实、不可变且分离的代码区、真实硬件 ISA 精化、完整 f0/affine lowering、原子发布和生产准入均未因此闭合。
任何 UNKNOWN、身份变化、close/库存错误都须由原入口作为失败保存；本报告不授权执行或替换已有证明门。
