# 固定 affine 发布复制窗口：完整源码限定独审

## 结论与实际读取范围

本轮在完整读取范围内未发现确定的源码、数学或接线阻断。此结论是静态审阅；本审未执行候选、import、AST、Hepta parser、SMT、Native、H、模型、编译器或 Git。16 个案例、12 个查询、27 件成功输出仍是固定执行合同，不记作实际通过。

候选根：/home/qian-qi/.cache/ndu-affine-publish-copy-checker-source-282018167c22-v1。
SOURCE_MANIFEST.json：3515 B，SHA256 9b73dd21147d58b482758814bff24d1a3268318696b16d3b2866b3b23bad273a。
SOURCE_FREEZE.json：2321 B，SHA256 800c14748fe014ad32ed0673ce3cead002c76597b2f90647fd2cdae077c2f3d5。

全文首末读取 20 件候选文件 99,381 B、13 件外部文本 207,886 B、完整 35,798 B image；共 34 个唯一文件、343,065 B 唯一原字节。首末完整内容、size、SHA、version 均相同，不声称跨文件原子快照。逐件身份与机械核验见 READ_IDENTITIES.json。

外部文本包括七件继承叶子/IO 源、三个固定 Core/reference 源、实际 affine.hepta、原 run_call_capsules.py、真实 RUNTIME_SELECTION。本次重点审阅这些依赖被消费的 binder、IO、QueryFiles/solver identity；没有重新运行旧叶子或调用器资格。

本轮未重新全文读取六个实际输入中的其余四个历史 JSON、全部 1,080 件编译器闭包或 Z3 二进制。已审候选如何固定并首末读取这些来源，不能把代码核查扩大为这些外部原件本轮均已验证。任何未来缺件、身份变动或准入拒绝须保留为失败。

## 1. 真实 image、Core 与指令

实际 image 长 35,798 B，SHA256 01f1c51157ff814e95eca3cc13c80cd35fe8a9fdba7bb1e162924cb36b701742。独立逐字比较候选 40 行 literal，连续覆盖 [7959,8160) 的 201 B；窗口 SHA256 d1c0a5f9fe4092859f6ad0ec9fbed9b6b59ea49be2e8b9cd25e322d5b8e244b0。UD2 四行全部保留。

实际 affine.hepta 长 29,964 B，SHA256 cf68384259202610de61344d2d19ac146fa882b2c2e84b45f4cf2be132319a7f。纯文本核得 f0 定义次序 v0 至 v173，共 174 个；image[78:89]=554889e54881ec300d0000，对应固定 3376 B 帧。此为文本/字节核验，不是执行 assembler/parser。

| 对应项 | 已核实际槽位 |
| --- | --- |
| v148 destination | 指针 -2400，长度 -2392 |
| v149 work | 指针 -2416，长度 -2408 |
| 借用 work | 长度 -2424，指针 v150/-2432 |
| destination offset | v151/-2448 = 0 |
| source offset | v152/-2464 = 32 |
| length | v153/-2480 = 256 |

bPublish 前六个 Core 操作是 borrow.read、三个常量、buf.copy_range、loan.end。后续工作区 offset 24 完成标记、f3 调用和 ret 256 不在本窗口；之前的累加循环及到达 PC 7959 也不由本片证明。

逐字节核了 signed displacement、CMP RCX,RAX、无符号 JBE 的 CF/ZF、受比较保护的 SUB、TEST、JE、两次 ADD、CLD、REP MOVSB。8157 起为 FC F3 A4；没有 67 地址宽度前缀。

原 reference 的目标可写、源可读、不同 underlying owner 与边界要求保留。不同语言对象不能单凭文件 SHA 推出物理区间不重叠；真实映射/权限/私有帧分离/完整缓冲非别名仍是明确 caller/loader 前提。

## 2. 前缀状态、flags 和五次私有写

run_prefix 保留四个 UD2 分支、空复制分支、正常复制分支。每次分支复制寄存器、flags、私有 stack 字典；不可变符号值不导致后续更新污染既有行。完整固定路径工作应为六个终态、40 step、12 帧读、五帧写。

首个 offset 0 <= dlen 即使恒真仍保留对应 abort。两次 length-offset 只在先前 offset<=length 成立后使用；完整合法容量是 dlen>=256 且 wlen>=288。TEST 使用固定 count=256，空路径建模但不可达。

正常复制入口 RDI=dst，RSI=work+32，RCX=256，RAX=32，CLD 后 DF=false。未被消费的 flags 与完整硬件 ISA 不在结论内。

归纳中的 M 是五次私有帧写之后、REP 之前的内存。私有帧与数据分离是前提；候选没有把五次帧写隐去而称整个窗口只修改 dst。

## 3. 64 位地址与全 Array 归纳

原 H 保留五项：非空 dst/work 指针非零；dst<=MAX-dlen；work<=MAX-wlen；两完整区间按无符号地址不重叠。它们排除末端恰为 2^64 的回绕情形，没有为正向目标追加前提或删合法输入。

在 H 与容量 V 下，source=work+32，source+[0,256) 与 dst+[0,256) 均包含于完整缓冲，选中字节不回绕、不别名。令 P_k(a)=If(ULT(a-dst,k),M[source+(a-dst)],M[a])，0<=k<=256。

已核 P_0=M；当前 source+k 不在先前目标前缀；Store 到 dst+k 后得到 P_(k+1)。非回绕保证模差 membership 与普通区间 membership 一致，非别名保证源字节未被先前目标写改变。

归纳查询对自由观察地址 a 验证 Store 等式，并使用 a、source+k 两个实际相关点的同一归纳不变量。这是可任取 a 的逐点全 Array 论证，不是抽样两个地址。结合 Array 外延性可得到完整内存等式。

move_byte 从当前源 Array 读，再写目标，按 DF 调指针与 RCX；正向步骤使用前缀已经证明的 DF=false。RCX=256-k 在 k<256 时严格减一且不回绕。P_256 等于独立 reference 的普通区间 If(dst<=a<dst+256,M[source+a-dst],M[a])。

结论依赖正常顺序 MOVSB/REP 的模型、有效访问与无外部干扰。REP 不被视为原子发布；Array 推导不冒充物理硬件 ISA 证明。

## 4. 十二目标与完整 query custody

| index | 固定目标 | 预定结果 / assertions |
| --- | --- | --- |
| 0 | H 与 V 非空 | SAT / 7 |
| 1 | 全前缀容量、abort、寄存器、私有写 | UNSAT / 6 |
| 2 | 选中字节包含、无回绕、非别名 | UNSAT / 7 |
| 3 | k=0 内存基例 | UNSAT / 7 |
| 4 | 当前源字节保持 | UNSAT / 8 |
| 5 | 任意地址 Store 归纳 | UNSAT / 10 |
| 6 | k=256 完整 reference 规范 | UNSAT / 7 |
| 7 | 边界与严格下降 rank | UNSAT / 8 |
| 8 | 无 CLD / DF=true | SAT / 8 |
| 9 | 仅复制 255 B | SAT / 7 |
| 10 | 漏 source offset 32 | SAT / 7 |
| 11 | 负例中移除原 nonalias | SAT / 8 |

八个正向查询加四个负对照；合法域非空计入后为 5 SAT、7 UNSAT。第 11 项弱化只在负例，不传播到正向域。

每个 query 对应一个 Solver、一次 check；原 assertions 顺序和结构 .eq 后保存同一 solver 的完整脚本及一个 check-sat。未见额外 parser/tactic/隐藏 check。UNKNOWN、异常或预期不符停止后续目标并保留部分结果。

receipt 独立读十二份完整 SMT-LIB 与十二份 JSON，核 bytes/SHA、同名同序、started/returned、真实 result、timeout、assert 数，以及 JSON 与 proof 行逐字段相等。24 文件必须全部写完，reserved/returned_write 字节与读回总和相等。

SAT model printer 最多 16,384 字符，只作诊断并明示不能保证完整 valuation。receipt 不从打印文本取得执行权限。canonical Core 身份来自固定 binder/producer 链，receipt 不另起 parser/proof search。

P13 核完整保存对；P14-P16 分别改复制 bytes 为 200 B、变固定分支字节、把 FC 改 FD，并要求指定 SafeCoreRejected 标记。实际 image 不写、无新增 solver。全部 16 预定案例与 12 预定查询相接。

## 5. 薄入口、首错与末端成功门

ENTRY_DIFF.patch 以完整固定 run_call_capsules.py 为父；八个 hunk，+30/-49，独立正反向逐字重建相等。新 run_publish_copy.py 完整 SHA 为 1a84a45e2ce1b299211fa4ee734ae2699de5a3240a156d72c50d22bf80688c75。

复用原 19,058 B qualify_affine_leaves.py IO：bootstrap 普通单链接、O_NOFOLLOW、完整 EOF、fstat 首末与 SHA 固定，执行已读核 raw bytes。只设置新 module 对象的 RUN/STARTED，不改旧源或运行旧 main。

正常执行需首末全读新 freeze 的 16 payload、七继承源、六实际输入、固定 build 所列 1,080 件 compiler 源和 solver selection/identity。旧六叶子模块只加载被复用接口，不调用旧 validate。

first_error、query started/returned、incomplete 与 not_run 分列。proof_save、末次身份或 cleanup 失败不会改成成功；清理异常另外保存，首错不被覆盖。

写 RESULT/OUTPUT_MANIFEST 后再次完整库存，成功必须是三顶层原件加 24 query/result，共精确 27 件；stdout flush 后再过截止。若末端写盘/库存/截止失败，实际 H 必须非零，早先 RESULT.passed 不能代替 H0、双 EOF 和完整终态。bootstrap 紧急 RESULT 不声称完整库存。

## 6. 预算与实际计量范围

| 层级 | 固定界限 |
| --- | --- |
| H | 180 s、512 MiB、CPU 100 |
| 正常外层 | 160 s checkpoint，含 stdout 后 |
| proof / query | 共 60 s；单次至多 20,000 ms 且受剩余时间约束 |
| query / result | 每份至多 1 MiB |
| 原 QueryFiles | 40 件、18 MiB；本次成功 24 件 |
| 顶层 / 最终 | 每份 metadata 2 MiB；64 件、32 MiB；成功恰 27 件 |
| 外层 IO | 显式累计读 256 MiB；compiler 每遍 80 MiB |
| 独立 identity | 每遍 source 5 MiB、binding 4 MiB、library 128 MiB；两遍最多 274 MiB |

独立 identity 读取明确不计入 outer 256 MiB；正常 Python/Z3 imports 与 OS 内存访问不冒充由显式 IO 计数覆盖。声明上限和实际工作分开，本审没有填未来消耗或节省。

前缀上限 16 state、256 step、4096 私有帧字节；正常结构工作 6/40/12/5 另列。256 次复制是归纳结论，copy_native_iterations_executed 保持 0，不冒充实际 Native 循环。

## 7. 最终处置和未覆盖范围

所有 20 件 candidate 与 13 件外部文本及完整 image 首末相等；MF 的 19 payload、freeze 的 16 payload 都与完整读取的 bytes/SHA 相等。入口八 hunk 的正反重建、40 条字节连续性和真实完整 image SHA 均已独立核对。

可供 Root 按原固定请求做一次实际资格；这里不预填任何 parser、query、H 或 qualification 成功。只有实际 12 查询、16 案例、27 文件与 H0 终态才能完成本阶段运行验收。

caller reachability、whole f0/affine lowering refinement、物理 ISA refinement、原子发布和 production adoption 继续未证。固定借用/地址/帧/无 fault/无干扰条件仍须由后继 caller/loader 接合。

审阅者：/root/repository_audit_v3。独立 create-only 三件报告，不修改作者源；精确全文读身份、实际 byte 比较和入口差分记录见 READ_IDENTITIES.json。
