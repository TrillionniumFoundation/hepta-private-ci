# 调用组合片 B：条件、局部引理和真实叶子证据

## 1. 真实来源与条件

在片 A 停写后，Root 收齐原 R2 H 1a2a8db058d-d253-1e1e9 的18个有限case、15个查询与完整33文件。本片只读并核原三metadata和全部30 query/result，共128365 B，没有重跑一个叶子查询。
LOCAL_PROOF SHA933f4597ce2af737bc1cb1cdd1369f94a2871cdac3846126302f61e8dc945670；RESULT SHA46e5907c9ef9235b38bef6935df47082200f20e6a934072d1fdd450b70958597；MF SHA07bbe2497eb2e74f847dd5232ed88b29496f9f2d5957383ec5dc159b03976f5a。
verify_leaf_evidence 核33精确集合、每件大小/SHA、15条独立result与原report等值、原source/1080compiler/6输入首末、三range和stack、同solver，并调用原 check_local_receipt。它不从单个 passed 推断全部条件，不查询 H、重解 SMT 或赋予采用权限。
原 R2 模型有固定解码 text、不允许数据修改text的前提，但其运行report未单列这一点。新 report 与 receipt 明列 IMMUTABLE text 和全部可写栈/结果 DISJOINT；这是额外调用方/loader假设，真实file SHA不证明真实映射权限。

## 2. 词法索引与参数副本引理

完整原 Core 验证先发生。固定 names 源按每函数首遇到的值名称顺序编号；load/store_var 用 −32−16×index。caller frame取 (名称数+1)×16+576。三个固定src call与实际MOV序列逐条比较；这只证明窗口内 marshalling，没有证明到达该window时全体 live SSA 已保存。
每个 MOV读写8B，目标arg_i=B−F+16i。validate_layout逐区间拒绝所有源槽、目标槽、参数表和结果表相交，连参数高8B padding也与live值分开；因此按序复制不会破坏任何尚未读取的源字。实际argc≤3，参数复制总共24B以内。

## 3. CALL、frame与摘要引理

B≥8192、B≤2^64−33、B mod16=0，F取3376/2064/2272。CALL前SP=B−F，E8严格为已绑定地址；机器step将SP减8，并把 C+CALL_PC+5 的小端8B写入该槽。源图以该精确return continuation作为私有ABI附加效果，实际bytes解码确为5B。
callee entrySP=B−F−8满足8 mod16。其私有栈可写区为[B−F−4104,B−F−8)，原返回槽保护。参数起于B−F，结果位于B−F+512，二者与private栈/return槽不相交；完整父/子span加saved-frame两word≤8192。新地址约束显式排除该span与整35798B text重叠。
摘要消费原三叶在独立字/内存模型中的证明范围；source函数的返回值及abort仍表示为同一任意函数。因为调用组合命题对任何满足该接口的函数成立，它无需重新执行叶子算术。R2的Python x86/Core模型、Z3 soundness和硬件语义仍是前提。
摘要会毁掉全部caller-saved regs/flags；callee-saved保留，返回SP恢复。两条实际tail MOV只依赖恢复的RBP，因此不依赖RAX/RDI/RSI幸存。保存的返回word需等于真实continuation；新query不是仅比较“返回了某word”。

## 4. abort与可观察字节引理

任意q处的初始byte为M0[q]。每次store8通过8个地址等式更新q投影；因为q是任意64bit符号，此等式若在所有模型成立便覆盖所有字节，无需抽样地址。
callee-private区允许任意字节；q落该区时两关系都选同一任意private-byte变量，其值不受限制。区外仅允许实际参数低word、CALL返回槽、正常返回的结果word和新SSA低word改变。高padding、其他SSA、saved-RBP/父return以及外部字节保持M0。
abort摘要不写结果、不返回、不执行tail目标写；其前缀仍包含参数复制与压栈，不能说整个内存全未变。正常/abort两端都保留这一事实。模型构造tail表达式，但写入用not-abort条件，报告区分symbolic processed与路径执行前缀。

## 5. 有限窗口与未闭合项

每window线性7/9/11条，无内部jump/loop；唯一E8进入受摘要覆盖的叶子。若摘要终止并返回/abort，window最多11条caller指令后终止；这不证明f0/f7/f10循环、调用可达性或全程序终止。
每window依原5名字新建5个查询：1 SAT非空前提，4 UNSAT对应访问界、stack/continuation、return-or-abort覆盖、完整关系。它们是本片新运行计划，不借用原15条旧结果作新caller结果。
条件化report始终 whole_affine_lowering_refinement=false、hardware refinement=false、production/adoption=false。另留4个错误模型反例：错第一个参数、错result槽、abort仍写、return word被翻1位，要求各自新SAT。它们验证抽象接线检查器能找到反例，不执行修改后的Native。
原 public lowering_refinement 的flat-image入口与完整source/compiler refinement均未修改。旧 full affine 28例、原leaf15义务、未来call19查询是三种范围，不能合并声称全域机器proved。
