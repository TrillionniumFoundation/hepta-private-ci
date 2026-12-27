# 固定加性 Q24 actor 的 HIA 原生实现与准入合同

## 1. 这份候选的边界

本包提供实际 Core v9 程序、原直接后端发射接口、独立原生子进程及原 Reader 对照接口。当前只是源候选：没有调用 HIA verifier、emitter、linker、目标 ELF、模型、拟合、teacher、flow 或 encoder。Core 的结构检查只检查所生成 JSON 的名字、边、类型标签和大小；不替代原 verifier。

对象是已经通过原 8 HEAD / 240 行读出的**加性 actor**，不是此前带 K256 交叉项 J 的算子，也不是 F32→Q24 原语。没有在这里再拟合、量化或导出权重。新的机器码必须从本 Core 经真实 HIA producer 生成，不能用 Python、Rust 或 C 计算产物代替。

Root 报告的原 actor 真实验收为：240/240、公共缩放 2^-12、最小 Q24 margin 4093、0 clip。原 capture 为 9f4a41275fab7d02623a9f528f8c259b4f941171，4,136,837 B / SHA256 1bfd0b1c178e35e4c26930a1a8960558f0e2f70d7bacac2b420a6e3793db5a14。本 agent 已完整读取 Root 从该实际提取的最小十件胶囊 8aaa2cf430b0aea53ab1997dc8fb2a5abc8d77f9，1,589,955 B / SHA256 75e34b8814acd7705ea9143e1ca48b531bb4eefa90ca412917dbb3b3e4cad1b3，逐件 whole pin 全同。它包含原 CRITIC_Q24、8 HEAD 与 PUBLIC_240；不等于重新读取或验收整个大 capture，也不等于新 HIA 执行。新 Core/object/ELF/native actual 仍全部为空。

旧 K256 的 181 项 SMT 通过只属于旧固定 subject。新 actor 包含两函数、循环、内部调用、三个借用缓冲区，不能继承该证明，也不能把既有 Safe Core 的几个版本拼成一个从未准入的 profile。第一阶段的准入目标是“真实 HIA 发射 + 固定原 Reader 有限差分”；完整后端 refinement 单独保留为未完成项。

## 2. 已读来源与真正可用的接口

Hepta 父版本固定为 e8e4620c38ddad64a57a8fc54aed027fb85b82b7。原三 producer 文件、后续 24 Python + 4 ABI JSON 以及五件真实传递依赖/pyproject 均已全文取回并核 Git ID、字节与 SHA256。结合已接受旧源码包，SOURCE_CLOSURE.json 列出 77 Python + 4 ABI JSON + 原 pyproject，共 82 文件 1,006,916 B，保持原 _implementation_hash 的全部 36 个 Python 名称。包不导入旧 Safe Core 八模块，也不借其旧证明。实际被选中的 native owner 资源仍须按真实环境另行准入，不能从已取源码推断 owner 未启用。

原 Core v9 支持固定宽度整数、little-endian word load/store、CFG 循环和内部调用。直接 x86-64 producer 支持同一 v1–v9 opcode 集。其原限制仍为 Core 8 MiB / 262144 nodes、机器正文 16 MiB、产物 64 MiB、单函数 frame 64 KiB；本包不提高任何上限。

外部接口使用现成 profile：
`hepta.hia.program.direct-linux-x86_64-borrowed-bytes.v1`。

实际 API 路径：
1. 原 `verify_program(core_raw)`。
2. 原 `emit_program_machine(program, target=..., machine_plan=None, foreign_buffer_exports=((ENTRY,25632),))`。
3. 原 `compile_program_machine(image, program=program, kind="shared", ..., parent_death_guard=True, timeout_seconds=remaining)`。
4. 原 `inspect_owned_shared_elf` 检查最终 ELF。
5. 经固定独立子进程加载该 ELF，并真实调用其唯一导出。

第 3 步内部会再调用一次原 emitter，逐字比较 image；因此完整发射链包含两次真实发射，而不是把后一次当成免费检查。producer 内部也重新验证 Core。接口只登记外层 API 次数，不伪造未观测的内部函数调用总数。

本包不调用省略 timeout/parent-death 参数的 convenience build API。外部工具只链接已由 HIA 生成的 object；没有 C/Rust/LLVM codegen 替代路线。linker 的实际路径、完整文件身份、版本、命令与 stdout/stderr 由原 producer 和外层保留。

## 3. 单行 ABI 与布局

唯一外部 Core 函数：
`ndu_actor_q24_row_v1(row:readbuf, coeff:readbuf, outbuf:mutbuf) -> u32`。

目标为 Linux x86-64 LP64、little-endian、SysV AMD64。三个 loan 按原 byte ABI 展开为六个机器参数：

| 缓冲区 | 外部参数 | 精确字节 | 布局 |
|---|---|---:|---|
| row | pointer, u64 length | 6432 | 800 个 signed i64 Q24，后接 4 个 u64 legal |
| coeff | pointer, u64 length | 25632 | action-major 4×[left384, right384, control32, bias1] signed i64 |
| outbuf | pointer, u64 length | 40 | 4 个 signed i64 Q32 scores，后接 selected u64 |

legal 的每个字严格为 0 或 1，且 legal[3]=1。每个动作始终计算并保存完整分数，非法动作也不省略其数值。在线输入不含 row ID、gid、目标动作、训练表索引或隐含标签。

外部返回 u64 的高 32 位是原 ABI status，低 32 位是 Core u32 status。ABI 错误不会进入 Core，低 32 位为 0。Core status：0 成功；1 长度；2 legal；3 数值域；4 mixed 范围。

原 ABI 做 extent、非空指针、地址末端不回绕及可写区间不重叠检查。它允许两个只读区间重叠，支持不对齐 word 访问；本包不虚构“三个区间全部互斥”或 8-byte alignment 的新要求。实际 owned child 仍会为 row、参数和输出各自持有真实分配，输出独占，调用期间输入不被其他线程修改。

这些数字检查不能从任意地址证明 OS 分配来源或可访问性。实际 caller memory 的存活及权限是外层前件，有限 canary 检查也不是普遍内存安全证明。

## 4. 八个 HEAD 到每侧一次 RNE 的严格化简

这一步不是“q=k=0 所以近似均值”。注册器要求逐个原 HEAD whole bytes/SHA 与 manifest 相同，并核原 schema、六个 identity、cell_id、text/causal 单行合同，以及：

- 384 维 query=key=0；
- value=local=同一原 Q24 权重；
- side bias=0；
- 每个输入 word 和 side weight 的绝对值≤Q，side 权重 L1≤3Q；
- 原 control 与 bias 从同一实际 CRITIC_Q24 读取。

令 Q=2^24，D=Σw_i x_i，v=RNE(D/Q)。原单行 head 中 query/key 投影严格为 0，注意力 weight=Q>0；value/local 都等于 v。故 relation=RNE(Qv/Q)=v，是整除，不含近似。relation+local=2v 是偶整数，即使为负，原 `//2` 仍精确还原 v。side bias 为 0。

又有 |D|≤QΣ|w_i|≤3Q²，因 3Q 是整数，|RNE(D/Q)|≤3Q<8Q。因此原两处 side clip 均不改变值，中间 Qv 也不溢出有符号 64 位。本核每侧一次 RNE 与原完整单行 head 逐字相同。

这个化简依赖完整单行布局及上述注册门，不能推广到多行 attention、不同 mask、非零 q/k、value/local 不等或非零 side bias。最终有限对照仍真实调用原 critic_projections/critic_scores，不用这段化简实现替代参考。

## 5. 有符号算序、舍入和有限域

Core 以 u64 保存二补码 word，先比较 word≥2^63 得符号，再以 0-word 的 wrap 差取得负数 magnitude。INT64_MIN 会得到 magnitude=2^63，随后在乘法前被 |word|≤Q 域门拒绝。

每个 dot 维护非负的 positive 与 negative 两个 unsigned accumulator。每次先验证输入、权重和新增 L1，再形成 magnitude product 并加入对应 accumulator。有效参数下：
- side 每个 accumulator≤3Q²；
- control 连同 bias×Q，每个 accumulator≤(1/2+1/8)Q²=5Q²/8。

二者分别都小于 2^63，更不接近 2^64。不是只证明最终相消结果小而忽略中间正、负和。计算 next_L1 位于权重域门前也安全：上一 L1≤3Q，而任何 signed word 的 magnitude≤2^63，故该次加法仍不溢出 u64；超域随后拒绝，未到乘法。

对 n=|positive-negative|：
- q=n>>24，r=n&(Q-1)；
- 当 r>Q/2，或 r=Q/2 且 q 为奇数时，q 加 1；
- 最后还原符号，0 的二补码仍唯一为 0。

这是 signed ties-to-even。符号奇对称，负数 tie 不变成朝零或远离零。除法只针对 Q=2^24，没有数据依赖除零。

control 的 numerator **先**包含 bias_q24×Q，再加 32 个乘积，统一进行第三次 RNE。不能把 bias 从 ties-to-even 中拆出：例如 odd integer translation 在 half tie 处不保证交换。这一点在 Core 和原参考都保持。

每个动作的三项舍入后：
`mixed = left_projection + right_projection + control_projection`，
并保留原 |mixed|≤53Q/8 的门。按已经准入的域，3Q+3Q+5Q/8=53Q/8，门有直接来源。

最终按原规则 clip 到 [-Q/16,Q/16]，再乘 16384 得原 Q32 score。输出范围是 [-2^34,2^34]。本核没有 K256 correction，也没有改变 score 的排序语义为校准 NDU value。

## 6. 原选择器与终止

有符号 score 的 u64 bits xor 2^63 后严格保持有符号全序。有效 score 的变换值至少为 2^63-2^34>0，因此可将非法动作 order 设为 0，而不夺最高值或制造最高 tie。

原规则是：合法动作中最高分唯一时选该槽；只要最高分不唯一，就返回 slot 3。slot 3 不必本身处于最高 tie 中，不能改成“在最高 tie 中取最大编号”。legal3=true 保证回退槽合法。

helper 不对外导出，只由 main 以 384、384、32 的固定次数调用。remaining 从这些常数严格减 1 至 0，未递归；最多 3200 个 dot loop body。数值失败时 helper 返回 3，main 仍可能完成其他受限 helper，再统一返回错误，不能把失败前缀虚报为完成了全量有效计算。

Core 只有 commit block 写 outbuf；长度、legal、12 个 helper status 和 4 个 mixed 门均通过才到该 block。其 5 个存储在有效活内存前件下落在 40-byte 输出中。这个源级“先验证后写”不承诺硬件故障或未知后端错误下的原子提交；目标 abort/segfault 仍按真实子进程失败保留。

## 7. 源级工作计数与物理费用

每个有效行的逻辑 Core 计数：
| 项 | 数量 |
|---|---:|
| side MAC | 3072 |
| control MAC | 128 |
| 所有 dot loop body | 3200 |
| bias×Q | 12，其中 8 个固定零 bias |
| RNE | 12 |
| 最终 clip / scale | 各 4 |
| selector | 1 |
| word loads | 6408 |
| word stores | 5 |

word loads 为每个 MAC 的两次读取 6400，加 4 bias 与 4 legal；它不是机器码实际 load 指令总数，后端还会读写 frame、参数和控制流槽。

240 行共有 768000 MAC、2880 RNE、1537920 逻辑 word loads、1200 word stores。原参考另做 1920 个完整 head、2949120 projection multiplies、30720 control multiplies，随后做 240 次相同的 mask-only unique-max/else-slot3 计算；原 stateful selected_action 调用为 0。不能把原参考的物理工作冒作新 HIA kernel 的工作，反之亦然。

没有性能测量、速度优势或新费用/clock 准入。在有限缓存 law 上复现同分数意味着同 selector；将其接回真实模型、Cell、服务计时或生产策略还需相应实际合同。不得仅凭数值等价就宣布新增机器算术被原名义价格覆盖。

## 8. 已实现的调用层

### actor_emit.py

调用固定 Core 的原 verifier、直接 emitter 和受限 compile API；只链接共享库，不加载或执行 target。保存 canonical Core、原 object、机器正文及完整 build receipt/命令日志，整读最终 ELF。使用同一外层 monotonic 截止时间，compile 接到剩余时间，不重置预算；producer 原 emit/re-emit/identity 门均保留。

before_import_check / after_work_check 是现有受审外层的依赖准入接口，不是删减原 compiler 检查的替身。后置 identity 失败保留，最多尝试一次，不用循环把状态“稳定”成通过。实际 selected native owners、全部 named source resources、linker、加载模块与库仍由完整外层绑定。

### actor_native_child.py

这是准备给独立 owned process 的唯一目标执行入口。读取全 pin 的 ACTOR_INPUT_ROWS.bin（240×6432 B）、ACTOR_PARAMETERS.bin（25632 B）及 HIA 原 ELF。原共享 ELF 检查通过后，保持已全读验证的文件 descriptor，以 /proc/self/fd 绑定实际 dlopen；绝不加载 Python 或 Rust 计算替代品。

它持有带前后 guard bytes 的真实 row/parameter/output allocations，调用原 SysV 六参数入口。每次调用前输出 attempt，返回后立即输出全 40-byte output、status、输入/参数不变及输出 guard 状态，均 flush。只有全 240 次返回、所有 status 为 0、整个输入/ELF 原字及 metadata 复核同，才输出 complete summary。

正常原 stdout 恰为 483 行：start、loaded、240×(attempt+return)、summary。stderr、H 退出、durable 和双 EOF 仍由外层验收。未知 native 退出不能靠缺少 Python exception 当成成功。失败完整原 stdout/stderr 与终态保留，未返回的内部计算不臆造返回值。

子进程源固定 work 50s、stdout 1MiB、单行 16KiB。H 外层拟为 60s / 512MiB / CPU100，仅是待实际环境与完整请求冻结后审阅的候选上限；当前没有发出任何请求。native call 内部没有 Python clock callback，H/Owner 外层负责硬终止，超时保留失败，不自动重试。

### actor_numeric_interface.py

先对原 HEAD/model whole pins 和注册条件逐项检查，生成原参数二进制，不改变系数。register_public240 只接已全文核回的 PUBLIC_240：原 x_q24、legal、target、expected_scores_q32、expected_projection_q24 与逐行公钥 SHA。公钥由不变的 english_pair_math.canonical([x_q24,legal]) 计算。解析完整原 native stdout 后，真实调用原 critic_projections 与 critic_scores，再用第 6 节同一 mask-only 规则求槽，核 retained 原读出及新 target 的全部四分数、selected、两处只读内存和输出 guard。

该公开胶囊不含 owner history、state 或 p_table；不能为调用旧 stateful selector 而补造这些对象。Root 已逐行核 target 同时等于原 policy selected_slot 和原 READOUT 的 actual selected，且期望四分数/八投影均为原实际返回。故本轮直接用原实际 legal4 和同一选择公式，保存 stateful selector calls=0、owner states created=0、pure mask selector evaluations=240。它不生成 flow、transition、P 更新或 rollout。这个函数只消费已验收的真实 child 记录，本身不执行 target；native_records_validated 不冒称物理调用次数。

新增 actor_fixed_inputs.py 将十个原件的准确名字、顺序、whole pins 和六个 HEAD identity 固定在源里。admit_actual_inputs 仅读这十件并调用参数/公开输入注册器；save_native_inputs 仅将所得两个二进制写入新文件并要求完整读回 pin。目标动作、公钥、原分数/投影不进入这两个 native buffer；本轮没有执行这些入口或预填二进制 SHA。

source parser 不能认证一个过程。外层必须先验收真实 H 身份、唯一请求、源/运行时、artifact、whole stdout/stderr 与最终 H0/full/durable/双 EOF，再调用完整比较。失败原件的收集独立于成功解析，不能因 parser 拒绝而遗失原前缀。

## 9. 源闭包与尚未观测的运行环境

已取得的是固定源码与固定数据闭包，不是宿主部署通过：

1. 全部 36 个 _implementation_hash 明文 Python 文件、4 个 ABI JSON、原 pyproject 及默认直接调用链的已知 imports 均在包中。82 文件的逐字身份和来源见 SOURCE_CLOSURE.json。普通 HIA 函数、选择器、source-resource 路由及命名身份列表一字不改。
2. 私有项目必须使用真正的 pyproject.toml 和 docs/ 路径。原 source_resource_path 按实际 pyproject 是否存在选择 checkout 根或 installed hepta/_data；不能放空哨兵、伪造 __file__ 或改该判据。
3. selected native owner 尚未在目标进程中观测。部分显式选中分支还会读取各自的 .hepta 源、manifest、ELF 与条件模块。SOURCE_CLOSURE.json 列出这些静态条件边界；并不声称已具备所有可能选择的资源。实际若选中未准入 owner，必须在 producer 前保留明确失败/缺件，不清环境、切换 owner 或 fallback。
4. 不应为“查闭包”而批量 import 全部源码：有些原模块本来只在特定 owner 分支加载。保留原调用路径，依真实选择绑定完整需要的依赖。当前无 Python import/compile、无模块或 DSO 观测。
5. Root 提取的实际十件已完整收取，但参数二进制、输入二进制、新 Core admission、object/ELF 与运行结果仍须由将来的固定实际阶段生成，当前保持 null。
6. 私有新根、create-only 材料化、实际解释器/库/linker、source/runtime whole before/after、完整 H 请求和输出路径仍需 Root 接合。当前是可调用的源与精确输入接口，不冒称 dispatchable。

这里不追加全盘扫描，也不修改共享 HIA 安装。只有真实选择需要且本包没有的依赖才应再次定向读取。

## 10. 有限执行合同和失败界限

待闭包与实际输入绑定后，按固定顺序：
1. 新私有 source/run namespace，仅写本实验的新文件；原模型、8 HEAD、输入、旧 proof 和旧 actual 不改。
2. whole pin / source/runtime 准入；注册模型与单行 HEAD；仅打包原 240 行。
3. 真 HIA Core admission → emission → 原 link/publication。若任何门失败，保留 prefix，不进入 target 执行。
4. 固定一个 owned child，加载该实际 ELF 一次，依原顺序执行 240 次；原请求/key 不循环重投，未知状态先核原身份。
5. child H0/full/durable/双 EOF，483 原行及完整输入后验均闭合后，做一次原 Reader / control / mask-selector 对照。
6. 成功只在全部四分数和 selected 逐行精确一致、原参考工作量完整且所有身份闭合后成立。

比较保存 actual complete 与各技术、数值门，不预置成功。不会用某些合法分数接近、仅 selected 相同或部分行通过替代全部四分数一致；也不会将原模型的 240 行成功当成新 HIA 结果。

如果 loader/target 崩溃，已有 attempt/return stdout 仍是实际失败前缀；最后未返回调用不能填 0。H 超时、输出截断、stdin/对象 pin 不符、source changed、post-read 失败均不能标作有限资格通过。格式化、打包或归档也不得重跑目标来补数据。

拟议工作帽的用途是让 Root 冻结一个明确有限请求，不证明硬件一定足够。发射 API 接现有共享截止时间（最多 150s 的源级参数域，外层候选 H180s），目标 child 自身 50s 与外层候选 60s；内存候选 512MiB。最终 H/request 仍须在完整 runtime/caps/source/root pins 下固定，当前 template 的 dispatchable=false，不存在授权完毕的实际请求。

## 11. 后端强证明仍需的独立工作

若后续要把有限差分升级为新 kernel 的 refinement，至少须：
- 对原 byte ABI 做 caller-memory、extent、alias 和 returned status 的完整绑定；
- 对 dot loop 用 i=n0-remaining、rp=rp0+8i、wp=wp0+8i 及两个 unsigned accumulator 的归纳不变量证明全迭代；
- 保持原 trapping/错误语义、checked multiplication、shift 和所有内存读写的对应；
- 证明两函数 calling convention、所有机器路径、最终 image 和 caller bytes；
- 将新 subject/source/ELF/依赖完整绑定，而不是引用旧 K256 subject 的检查数量。

这些是未来证明范围，不在本轮增加任何 SMT 调用或修改旧 181 义务。当前 source 级数值等价论证与未来后端机器码等价是两个不同前件。

## 12. 本轮源级核查状态

已完成：真实原 Core/producer/byte-ABI 接口的逐源定位；固定 Core JSON 的无损整数序列化；全 16 block / 446 op 的局部 SSA、边参数和出口结构检查；原 head、control、selector 算序接合；现四个 Python adapter/child/固定输入文件静态通读；全部定向 GET 与十个实际数据文件 whole-pin 接合；原 producer 限额和条件 owner 缺件表记录。

尚未完成：原 HIA verify / emit / link、Python import/compile、native target 执行、新 240 行差分结果、目标运行时/实际选中 owner 的完整身份、任何新 source/Core/ELF 的普遍 refinement。实际数据读取已经完成；各源接口 ready 仍不等于 execution ready。

源码均不足 500 行，Core 原文需原样保存，不得经 JavaScript Number 解析后重写其中 2^63 常量。AUTHOR_CORE.js 使用 BigInt 并自行无损序列化；把该 JSON 交原 Python verifier 时，原整数仍精确。
