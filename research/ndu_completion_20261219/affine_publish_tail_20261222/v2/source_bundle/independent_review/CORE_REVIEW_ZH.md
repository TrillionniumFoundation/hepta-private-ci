# HIA publish-tail R2 投影核心独立静审

## 结论与范围

限定本次已读取的核心、父源及直接查询写入器，未发现确定的数学或接线阻断。
这份结论是源码审阅；没有运行候选 Python、import、AST、Z3 parser、simplify、Solver.check、Native、模型或 H。
没有修改候选、宿主文件、Git tree/commit/ref；交付仅为不可变 Git blobs。

入口索引为 CORE_INDEX blob 89ee58cb759cbd469a7a23875f94b0955fd7241c，
3278 B，SHA256 50a16828aab0eda203cd4915a62c238bd5bf1c2f6c4702a59b29e805130429fd。
共 22 件、182226 B 全文首末读取相同，逐件 SHA256 与索引/父清单相接。
完整身份及机械检查在 READ_IDENTITIES.json；本报告行号对应其中固定原文。
R2 最终 SOURCE_FREEZE、完整物化表、请求及未来实际结果不在这次首批审阅内；CORE_INDEX 仍明确 dispatch_ready=false。

## 1. 原状态空间与 28 条 H 保持

hia_affine_publish_tail_model.py 15–30、61–101、212–215 保留原任意 byte Array M、
自由 u64 observer a、frame/work/output/result/code 变量以及原完整外部字节比较。
_assumptions、callee_assumptions、load8、store8、byte_mismatch 五段与 v1 逐字相同。
H 仍为 13 条基本条件、10 条两两区间分离、5 条完整 Read8 初值，共 28 条。
没有把 observer 限到某两个写地址、某有限样本或测试值，也没有把 M 固定成零内存。

五个初值正是 F−2416→P、F−2408→L、F−8→R、F→saved_rbp、F+8→return_pc。
projection 79–84 重新构造原 little-endian Read8，逐一 .eq 对照 model.h 的最后五条。
model 中新增的 read_word/write_word 仍调用原 load8/store8；仅在之后登记原表达式五元组。
fault、normal、寄存器、调用参数和外部副作用没有改成手填 expected 值。

## 2. 17 个 guard 是目标的一部分

projection 85–93 产生 15 个完整 frame 字在 S=[F−7480,F+16) 内的条件；
140–144 再加两条外部 8 字节写的非回绕且与 S 分离条件。
153 行的目标是 ¬G 或外部投影差异，而不是在 H 中追加 G。
goals 52 行仍给每项返回 list(model.h)；没有 h.append、移除原 H 或替换自由 observer。

保留的 query_once（blob 9662dac4e873a1726de69a24f23f20b7e556e163）先构造
assertions=[*assumptions,goal]，再检查 solver.assertions() 逐项 .eq 相同。
新 receipt 101–121 要求每次 29 条断言、原查询字节 SHA、完整独立 result 与逐字段结果相接。
因此 17 个 guard 未被偷加成求解前提；guard 失败本身是待排除的反例。

guard 也可由原 H 手证：F 的非回绕边界容纳全部固定 offset；
P+24 的完整字属于至少 288 B 的 work；R 的完整字本来与 S 分离。
实现仍要求本次查询处理这些条件，而没有拿此手证替代本次目标。

## 3. Store8/Read8 约简的归纳依据

令 P_i 为 M 上按原顺序只保留前 i 个事件中外部写的 Array。
在 H∧G 下，对完整 25 事件同时保持：
(A) 每个已定义 frame 槽的表值等于当前原 Array 上该完整 Read8；
(B) 对任意 a∉S，当前原 Array 的 Select 等于 P_i 的 Select。

初始 (A) 来自五条原 H，(B) 为 M=M；没有定义值的槽不能读取。
15 个 offset 均不同且为 8 的倍数；结合非回绕、完整字在 S 内，槽两两不交。
读事件要求 after.eq(before)、value.eq(原完整 Read8)、地址落到已定义槽。
因此只登记由 (A) 已得出的字值等式，后继 substitute 使用这些等式是条件语义保持的。

写事件逐项检查 after.eq(原完整 Write8)，8 个 Store/Extract 都重新构造。
frame 写只覆盖本槽，保持其他槽及 S 外字节；外部写与整个 S 分离，保持全部槽。
外部事件必须按顺序且逐值恰为 P+24←1、R←256；在两边追加同一 Write8 保持 (B)。
before 必须 .eq 上一 current，末尾 current 必须 .eq 原 row.memory；未知地址或额外事件拒绝。
最终 P_i 正是原 spec，且 (B) 对整个自由外部地址域成立，并非只检查两处输出。

projection 51–65 使用 substitute 加纯 simplify，没有调用 solver/tactic 证明条件。
相同 AST 的不同 expected 值会拒绝；规范化地址还要经 .eq 核对固定目录。
结构一致性仅绑定原表达式；上述 Read-over-Write 归纳才是替换的语义依据。
Z3 的这些固定位向量/Array 操作与源码实现仍属于明确可信边界，不是硬件 ISA 定理。

## 4. 这是带条件的充分归约

在结构门成功且 H∧G 下，原外部差异 D_old 与投影差异 D_projected 等价。
因而 H∧D_old 蕴含 H∧(¬G∨D_projected)：
G 为假时右式直接成立；G 为真时使用上述归纳。
所以新目标 UNSAT 足以推出原完整外部字节目标 UNSAT。
没有声称两个无前提公式无条件等价或逐字相同。

新 proof 116 行将 original_external_byte_formula_direct_solver_result 保持 None；
第五查询的 formula_reduction 明确原公式未直接提交。
receipt 50–72、110–114 同时核这些字段，不能把新查询结果冒作旧公式直接求解结果。

## 5. callee、其余八项及反例未删

goals 18–52 保留同一正常模型及 offset_8、completion_0、return_255 三个 mutant。
三个 mutant 仍调用原完整 Array 的 byte_mismatch，并保留 normal 与全部 fault 条件；
没有套用正常路径的投影证书、缩小其自由域或预填 SAT。

正常 f3 摘要的组合依然有独立义务：
序号 2 证明同次调用的原 20 条 callee 条件与八个合法 byte index；
序号 3 证明五个后续读取与 callee-private [F−7480,F−3376) 分离。
原参数/访问目标、返回槽/ABI 目标也保持，不能由本次私有栈归纳代替。
无 callee 私有写回读是模型投影到真实 callee 定理的必要组合条件。

全部九项仍在本次同一循环逐项实际求解，计划 4 SAT / 5 UNSAT；
原 v1 前四项的历史结果没有进入新 assumptions，也没有替代任何本轮查询。
资格仍为原 13 项：九查询、一项保存结果消费、三项固定模板拒绝。
未把同 image 局部尾段扩大为完整 f0、全 affine、caller 到达性、loader 权限、
硬件 ISA、原子发布或生产采用；这些标志仍全部 false。

## 6. 工作与失败记录

正常投影：25 事件 = 13 读 + 12 写；12 写中 10 private、2 external。
54 次规范化 = 15 槽地址 + 2 外部地址 + 25 事件地址 + 12 写值。
256 个结构 byte 项 = 5×8 初始 + 13×8 读 + 12×8 写 + 2×8 外部投影。
另有 2 个 observer Select、17 个 guard；显示累计 ≤8192 B、单项 ≤256 B。
这些是注册操作数，不是 Z3 内部 primitive 数、实际耗时或峰值内存的证明。

原模型四 run 共 96 步、4 summary、57/50 word load/store、456/400 byte load/store；
被动日志四 run 共 100 事件。新 receipt 精确核上述原计数与投影计数。
tick 在操作或检查前登记，规范化返回另外计数；异常留下 partial certificate 与 first_error。
所有新工作沿原 checkpoint；原每查询 20 s、证明 60 s、源内 160 s、H 180 s 不扩额。
query_once 仍保存实际 solver assertions 对应的脚本后才 check；UNKNOWN/超时仍导致失败。
本次静审不预言新公式能否在原时间和 1 MiB 门内完成。

## 7. 来源、差分和审阅边界

五个旧文件的 patch 已以纯 JS 字面方式正反精确重构：
model 7 hunks +28/−10；goals 2 hunks +2/−1；proof 4 hunks +12/−2；
receipt 3 hunks +29/−1；runner 1 hunk +2/−1。
合计 17 hunks、+73/−15；projection 是独立新增 164 行源。
runner 只增加模块载入顺序；原有限 IO、失败传播和收尾不是本修订重写的实现。

已读保留证据消费者：其要求原 39 件/619419 B、18 query-result 对、
完整同 Core/image/f3/solver 来源及本次前后两遍一致。
本轮没有重新读取全部 39 实际原件或实际 image；不把已读消费者等同实际消费已成功。
v1 的 UNKNOWN 与未运行范围由父稿/Root 已保存原件陈述，本审阅没有另行复跑或改分类。

最终 freeze/map/request 尚未纳入此次首批范围。
结论限已列 22 件源码与推导：未发现确定阻断；最终装配和新实际九查询仍待 Root 独立核收。
