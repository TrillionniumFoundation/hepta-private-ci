# f8 最终入口与十八项资格：限定增量静审

## 结论

已全文读取最终入口 run_f8.py、qualification_cases.py 及新增协议、绑定、计划、freeze、请求模板等十件和最终 SOURCE_MANIFEST，并复核原 byte IO helper 与三件既存 leaf metadata。十五路径 116451 字节初末全文、大小、SHA 相同；未发现本增量范围的确定阻断。

A–C 的十四件与最终 manifest 对应 pin 全同，八核心结论沿用 batches_abc 的独审，不把这次增量当旧核心重新执行。没有执行 import/AST/binding/decoder/SMT/HIA/Native/H/Git，没有读取活动科学输出，也没有读取未来 transport_v1/F7_ACTUAL_BINDING.json 或 f7 实际输出。

最终 SOURCE_MANIFEST.json：3608 B / 2b452f8da9be356ded044ff6aae0efe95cb08db308768cf4be66e8de23c0fd7f。
run_f8.py：17878 B / 3cd97663fe4ab681c5e55544ed71b6ac795ef17928a9bfcd1795078c49993c8e。
qualification_cases.py：8699 B / 416f8533d80115fdf826957f59af37bb6aa3027c6c58a0cb3f6e78162867102e。
SOURCE_FREEZE.json：3096 B / 4fc65bef81a3a83ee1c38f5e4387c4bec1b7ec4f28a0b6d54ae32c7ceeec667a。

## 1. 入口、固定依赖与未来真实输入

入口保留 /usr/bin/python3.14 -I -S -B；新 RUN 为 create-only。原 qualify_affine_leaves.py 的 19058 字节、单硬链接、完整 SHA 和首末 fstat 门后，执行已读 raw 的 compile 结果，不再装载第二份未核 helper 字节。helper 的 RUN/STARTED 只在该私有模块实例中指向新资格目录，没有改旧文件。

freeze 列 21 个固定 payload；六 leaf 核心＋原 IO、两 call 核心、七 f7 核心共 16 件继承字节固定。六个实际 build 输入及 1080 文件的真实 compiler dependency union 复用旧门。extension 也从已核 raw 执行；最终源、继承件、compiler、input、selection 再读相等。

唯一待 Root 填入的是独立 create-only transport_v1/F7_ACTUAL_BINDING.json 的实际字节及请求中的精确 SHA。模板仍为 null，不可准入；既不写回 source freeze，也不默认 success。要求同 f7 source freeze、typed exit0、三终态及两 EOF；这些是 Root 已核事实的固定投影，入口不查询 H，不能替代 Root 核本次新 H。

retained 读取限定原 leaf 固定根 33 件和原 f7 固定根 25 件；逐路径、大小、SHA 与总集合相等。随后已审 evidence 核实际 f7 三 metadata/清单、七主查询与四反例、所有旧 f6 前件。实际绑定及全部 retained 字节最终再次相等。此审只比较了现成 leaf manifest 中 32 行加自身与新绑定 33 行完全相同，没有重读旧三十个 query/result 或任何未来 f7 文件。

## 2. 资格计划与指定拒绝

A01–A03 是完整 binding、五义务和完整保存 query/result。A04–A13 分别针对固定 image、E8 目标、缺/改 f7 成员、少新 query、去掉 text 前提、whole 越级、空 actual pins、缺直接 f6 成员及错误 f7 子栈范围。

每个指定拒绝均限定异常类及消息片段，错误类型或其他拒绝不会静默当 PASS。固定路径和缺件变体只在内存复制对象中构造，不改任何原 source/image/retained 文件。

A14 第一实参读取位于局部 PC2612，原 RBP−1248 改为 RBP−1264；与固定窗口相符。A15 改压入的返回字，实际初始 SP 相对偏移 −2080；A17 在结果 scratch 偏移 −1560 翻 RBX，分别由同次 ABI/保留寄存器义务捕获。A16 只改变 abort outcome 的外部 byte0，不能将其混入 normal scratch 写入。

A18 只在复制的 Core b3/v23 将 bool.and 改为 bit.or，保留原机器代码，固定两个 3ff0000000000000 输入词。它检查两解释模型可分离，UF 提供的返回值仍是条件模型；不能把这个 SAT 反例说成实际 IEEE/Native 已执行。

五个 mutant 共用二十秒 deadline，保留 query/result、实际模型计数和 fixture_changes>0 门；不重试 unknown 或超时。原 image、production modules 和各 callee solver 查询均未改、未重放。

## 3. 全部次数与保存集合

固定十八个 case，主五 query 为 1 SAT/4 UNSAT，五个 mutant 各 SAT，共计划十次 Solver.check、6 SAT/4 UNSAT。入口从真正 started/returned query 行汇总计数，保留 attempted_not_passed 和 not_run_cases，未把计划数填为实际。

成功集合为 F8_PROOF、RESULT、OUTPUT_MANIFEST，加主五与反例五的各 query/result，共精确 23 文件；末次 inventory 要求完整集合相等。初末身份和 proof 保存错误另列 cleanup，主错误不被替换；任何 cleanup 错误撤销 passed。

主 proof 的 source/solver 首末比较、三个 solver identity 读取范围及新查询与原 retained 检查分层计费。已有 A–C 文档中的 summary 范围现已在最终 PROTOCOL 正确说明为同一 reference+machine 共用累计 1024，而非各 1024。

## 4. 资源与完成边界

请求为 H180s/512MiB/CPU100，主 proof 60s、五个 mutant 合计20s、原 byte IO 及 stdout 后统一160s截止。bootstrap 最多19059字节请求并查 EOF/身份；原 reader 按 size+1 先预约、分块读、累计真实返回，close 追加说明而不替换主错。

原 Book 256MiB读帽保持，原 final32MiB/64文件保持；两 query目录各40文件/18MiB，单 query/result最多1MiB，三 metadata各2MiB。计划完整输出结构上界26MiB。预算表的230246798 B是 Book保守声明，额外 source/solver API 读取另列；这些均不是实际已发生计量。

RESULT 和 OUTPUT_MANIFEST 写入后再次扫描实际全部输出，再查截止；stdout flush后还查截止。因此磁盘上 passed=true 不能单独代替新 H0/全流与末门。若尾部失败，原 RESULT 留存而实际非零，Root仍须记录；不能倒写前门通过为完整执行成功。

新 source 不具有执行/采用授权；依赖真实 f7 文件的调用合同和 Root实际H绑定尚须由正常后继输入满足。本审阅没有把空模板、现有 f7 源码或本报告当成这些运行证据。

## 5. 交付范围

本增量报告与 A–C 报告合用，可覆盖新入口及其有限计划的静态审查；未覆盖新的实际资格、真实 f7 原件读取、解释器现场变化或公共 affine lowering。硬件 ISA、三个 buffer 的公共 caller、f0循环和 production 均保持未证。

逐件读取身份见 READ_IDENTITIES.json。审阅文件为独立新建，不改任何被审源码、原 metadata 或请求模板。
