# 精确联合律 HIA 最小四核：独立源码同行审阅

## 结论和本次边界

**结论：`ADMIT_CONDITIONAL_SOURCE_ONLY_MINIMUM_FOUR_KERNELS`。** 在本报告实际阅读的冻结源码及所声明的普通 x86-64 标量路线内，未发现要求修改四核、37 个固定 fixture 或最小正式请求构造器的确定数学/ABI 阻断。四核的整数语义可逐式证明；其静态类型、操作集合、参数数目和块数满足所读 Safe Core 的必要条件。这不代替实际 Core admission、指定 ELF 的独立 refinement、完整 workload 原件、adoption 或 retained 调用。

本报告没有执行作者生成器、四核、VM、compiler、solver、原 sampler/checker、保存消费者或 HIA 工具，没有 H、云、原生 dispatch 或 Git ref 写入。所有作者的实际槽位保持原字；本报告也没有读取、批准根端随后可能产生的新 actual。302 项初次元数据关系仅涉及字节、清单、CRC、AST、字面量与请求形状，不能称为 302 项候选功能测试。最终补充元数据数见 `STATIC_METADATA_REVIEW.json`。

**完整 retained 组合仍需一个真正的执行外层。** 这已由原包明确列为未完成，而不是被四核资格自动覆盖。特别是 `Kernels.classify` 返回的 `calls` 是调用数整数，`verify_cdf` 所收同名字段则是完整调用记录列表，二者之间尚无已实现的整包转换、归属及来源消费者。不能把 `classify` 的返回 dict 直接交给 `verify_cdf`，也不能只改一个字段名就宣称全部 77 次调用已准入。

## 1. 固定来源与精确读集

审阅源根为 `runtime_hia/exact_joint_law_hia_v1/source_package`，外包为同级 `exact_joint_law_hia_v1_delivery`。完整绝对定位、每件长度和 SHA-256 在 `READSET.json`；读到的原字在 `readset/`。

| 身份 | 字节 | SHA-256 |
|---|---:|---|
| 原 source manifest | 16,558 | `5ba56035ce91d71b7afc32e327e77dea1e6db73108cd6c520dad3594a2df00de` |
| 原 source ZIP | 611,131 | `3a03c17369d92c558847c30082bb603eb634190bf027a94d4410de5a05c67d13` |
| 原 HANDOFF | 1,726 | `96f16f5cf186bb7de84471e441faf2b7e2cb159fa54c9ae68f1ba182cacaa96f` |
| 原 active source view | 89,488 | `5aa8d1eed4cf1a7980a9ec9e644179465af7db3ede1cf7b6eb394ae56c87c1c5` |

独立核对了全部 91 payload 的实际字节、完整源命名空间，以及 ZIP 的全部 92 个成员、逐成员原字和 CRC。这个全量字节核对不扩大为对所有可选核和全部上游实现的语义审阅。

语义全文读集为：最小四份 Core 与四份 workload；六份自有 Python（authoring、request、ABI、composition、saved consumer、包说明）；四篇正文及预算/阶段/目标/费用/模板；两个原参考的完整 law 模块。作者 `AUTHOR_CORE.py` 的函数体和显式 fixture 只作阅读，未调用。可选六核在作者源码、组合源码和证明中被读取，但本结论不签它们的正式资格或证明容量。

官方保存源码的限定阅读如下，完整文件仍随读集保存：

| 文件 | 语义阅读部分 |
|---|---|
| `hia_safe_core.py` | 40–134 的 profile、操作、容量、claims/assumptions；174–238 的单函数 profile 门 |
| `hia_opcodes.py` | 150–262 的 opcode 规则与精确 scalar 类型；另读 27–147 的资源观察定义，不据此扩大结论 |
| `hia_program_native.py` | 335–445 的整数、位、unsigned compare、bool、cast、select 原生 lowering |
| `hia_program_runtime.py` | 213–350 的对应 VM 语义，最小核只用其纯标量部分 |
| `hia_agent_service.py` | profile 341–460、当前选择/拒绝门、1351–1385 context/预算、1517–1615 context、2790–2929 独立 native 证据、3072–3256 完整 evaluate、3485–3593 公共 lease ABI |
| `hia_agent_runner.py` | 340–452 的完整 reference/native case 循环与返回词类型 |
| 官方 tool catalog | 最小七种操作的输入字段/schema 与 context 预算；未把其余工具都算作语义审阅 |

所读官方 Hepta commit 为 `632c7a928a762b2de842fed56f4d658ad07ff675`，Runtime 来源为 `28bcc3cf2a51cd0614c21a414a2e81b784299f82`。当前 peer 没有重新联网取源码。原包完整递归树的 6,102 个 blob 只是来源索引，不是本次全文审过 6,102 个文件。

## 2. 四核的独立证明与成立条件

### 2.1 `grid56_decode`

源 `cores/grid56_decode.json` 为 2,669 字节，SHA `807a7561fbb0cb531a89d7716ae337bb419f186cee87234f8118c34fe20c2a20`；25 ops、一个 u64 参数、一个 u64 返回。

令输入为精确 unsigned 原词 \(r\)。正 binary64 在这一区间的位序与数值序一致，因此

\[
\mathtt{0x3fb0000000000000}\le r\le\mathtt{0x3fee000000000000}
\]

恰为 \(p\in[1/16,15/16]\)。指数域 \(e\in\{1019,1020,1021,1022\}\)，有效数整数 \(s=2^{52}+(r\mathbin{\&}(2^{52}-1))\)，所以

\[
p=s2^{e-1075},\qquad p2^{56}=s2^{e-1019}.
\]

三个连续 select 按最高满足的 `3fc/3fd/3fe` raw 阈值，依次覆盖倍率为 2、4、8；其余为 1。不是三个倍率求和。源中的常量名 `quarter/half/one_exponent` 不参与解释，实际常量字节和比较序列才是语义。合法结果范围为 \([2^{52},15\cdot2^{52}]\subset[0,2^{56})\)，wrap multiply 在合法域无溢出。域外所有中间运算仍总定义，最终 select 返回 0，且与合法域不重叠。

这是对 IEEE binary64 **表示**的精确整数解码，不是浮点运算，也没有新增浮点 opcode。旧参考对域外输入抛错，本核返回 sentinel 0；二者只在合法域逐值相同，调用端必须拒绝 sentinel 后才能进入概率律。现有 `saved_consumer.law_weights` 确有 `all(m>0)` 门；未来 native outer 也必须保持同样的合法域门，不能把 0 当有效概率。

### 2.2 `mask_top`

源 731 字节，SHA `929a56cb9f6f2dbd614830e99e724af3b88e894a8510207b93ebb1385e2a8921`；4 ops，u64 与精确 bool 参数。

225 位时掩码为 \(2^{33}-1\)，作用于四字 little-endian 串的最高字；340 位时为 \(2^{20}-1\)，作用于六字串的最高字。其余字保持原样，故恰等于对整个整数取模 \(2^{225}\) 或 \(2^{340}\)。本核自身只实现最高字掩码，整串字序和低字未变由 composition/consumer 负责。

条件分布结论要求给定包括当前概率词/law 在内的可见历史后，原四/六字**联合均匀**。掩码分别有 \(2^{31}\)、\(2^{44}\) 个等大小原像，因而才推出精确均匀目标整数。边际均匀、固定 seed 名称或 fixture 通过都不够。本包没有 RNG；不可把这条条件证明写成熵源已资格。

### 2.3 `compare128_fold`

源 1,248 字节，SHA `280b2b1b6ad7b5278de9d6c27018ab27f0873922865d25c3c088e2a2da9adb8c`；8 ops，四 u64 加一个 bool。

设 \(A=a_0+2^{64}a_1\)、\(B=b_0+2^{64}b_1\)，输入 bool \(l\) 已正确描述更低位部分的严格比较。源码输出

\[
(a_1<b_1)\lor[(a_1=b_1)\land((a_0<b_0)\lor((a_0=b_0)\land l))]
\]

等价于 \(A<B\lor(A=B\land l)\)。从最低空前缀 `False` 开始，按低字对向高字对的顺序折叠两/三次，归纳得到完整四/六字严格无符号比较。完全相等且初始 False 返回 False。若反向折叠或把 `lower_lt` 误作更高位比较，该结论不成立；当前 `Kernels.less` 的 `range(0,len,2)` 正确。

所读 native lowering 对 u64 的 lt/le/ge 使用无符号条件码，非 signed 比较；17 位以上的 JSON 精度问题仍须由原字/整数运输避免，不能靠比较核修复被客户端舍入的输入。

### 2.4 `cdf_rank_step`

源 727 字节，SHA `b5f388e7c1df003899dbe4dd1abc3086087a7251b59675d8574fccb2a949a098`；4 ops，u32 rank 与 bool below。

它在完整 ABI 域上返回 \((rank+1_{\neg below})\bmod2^{32}\)。合法 CDF 组合从 0 开始，只过 3 或 15 个严格递增 proper thresholds，故 rank 始终不超过 3/15，没有 wrap。每次 below 为 \(U<C_i\)，于是最终

\[
rank=\#\{i:C_i\le U\}.
\]

因此 \(U=C_i\) 属于下一格，与两个原参考一致。`u32_max,false -> 0` fixture 检查的是总 ABI 的 wrap 语义，不证明 CDF 允许那个初态。

## 3. 静态域、37-case 覆盖与正式请求

| 核 | ops | ABI 参数词 | fixtures | 覆盖重点 |
|---|---:|---:|---:|---|
| grid56_decode | 25 | 1 | 17 | 概率两端、指数跃迁、相邻非法词、±0、Inf、NaN、负词、全 1 |
| mask_top | 4 | 2 | 6 | 两种截断、全 1、最高保留位边界、零 |
| compare128_fold | 8 | 5 | 8 | 完全相等的两种 carry、最高不同字优先、signed 边界、低字差 |
| cdf_rank_step | 4 | 2 | 6 | 不增/加一、3 与 15 端点、完整 u32 wrap |

已将 workload 的全部行顺序、参数和 expected 与 `AUTHOR_CORE.FIXTURES` 的 AST 字面量逐项核同，未运行候选或独立公式。纸面读到的 expected 无确定错误。37 并不是全域穷举，也不是四/六 limb 组合、所有 CDF 阈值或随机性检查。正式 all-input 断言只能来自准确候选和 ELF 的成功独立证明，在其模型假设内解释。

四核均 primitive v7、单函数单块、零 effect、单返回，最大 5 个 ABI 参数，闭合运算只含 const、unsigned compare、bool/bit、wrap add/mul、select。所读普通 Safe Core 接受 v1–v8、最多 64 ops/16 blocks/6 ABI words；其 operations 列表确含本四核全部 opcode。没有移位、除法、buffer 或调用。静态规模合规不保证实际 solver/path/时间容量成功。原 60,000 ms native-refinement 子预算、4,096 machine paths、65,536 总 machine steps 和 1,024 Core paths 仍需真实结果；不能因 context 是两小时就延长这些证明额度。

### 3.1 `MAKE_REQUEST` 的真实作用

`controls/MAKE_REQUEST.py` 12,341 字节、SHA `50e1d1c33ca1c950ebc938acb477082f9d33a699cd7046d91233196e4532a380`，交付根目录副本与它逐字相同。可执行入口应为 frozen `source_package/controls/MAKE_REQUEST.py`，因为它按 `parents[1]` 找 source root；交付目录的同字副本是保存件，不应误当原目录布局下的入口。

它不发工具，只创建新的 request 目录并保留 binding、request、source manifest。只接受 exact 根审布尔、六个固定 profile 引用、catalog、非空启用 role 子集与相应真实 opaque refs。源 artifact 的 SHA 对应冻结文本；重复 JSON key 和非有限 JSON 数字被拒绝。后续每步要求上一步根审事实，native 阶段明确请求 `encoding_check` 和 `lowering_refinement` 两项，evaluate 明确 baseline 与 candidate 为同一个 artifact；adopt 要完整实际 evaluation、显式授权及 decimal-u64 generation/epoch。没有创建假 context、ELF、proof 或 lease。

这些 flags 是**根端已经检查原件的前置输入**，不是 MAKE_REQUEST 对实际证明本身的独立验证。未来不得把一个手填 True 当成 proof；服务端保留 context/source/build/receipt 的进一步绑定检查。模板全 false/null，冻结构造器不能凭模板派发成功。

十份静态 artifact 请求逐项绑定 objective、cost、四 Core、四 workload 的完整 UTF-8 文本。u64 常量保留在 JSON **字符串内的原源文本**中，Python 解析也保留任意精度整数；不可通过 JavaScript Number 将 Core/workload 先解析再重写。四核每核七阶段，合计 \(10+4\times7=38\) 个正式操作，顺序为 context→candidate→Core verify→emit→native verify→evaluate→adopt。要求前核完整结束再建立下一 context 是执行编排合同，并非构造器自动调度。

在所读普通成功 evaluate 路径上，同一 native 的 baseline/candidate 仍各跑完整 VM 和 native；warmup 0、repetitions 1 给出 74 VM case observations 和 74 native case observations。这个数没有包含 proof/reconciliation、构建、ABI 探查或将来 retained 调用，不能拿它当整个生命周期 CPU 调用总数。`artifact_bytes` 自比较、`allow_unchanged=true` 只能预期 unchanged，不能声称加速或付费收益。

### 3.2 Profile 和资源

六个固定 id/SHA 与保存的 `INSTALLED_MANIFEST` 一致，catalog 为 `e2f7a2377812edd8fe500e27da70aa702ca5be16fe9510f7feb405b6e5ec84a9`。这是历史保存关系；必须重新核当前 actual describe/backend，尤其普通 direct x86 shared 标量路线。catalog 相同不推出 worker/backend/native-helper 实现相同。buffer、ARM 对象、compile-only Typed、自举窄标量等路线不能靠填同名 profile 混用。

每 context 的 1 candidate、0 model tokens、7,200,000 ms total wall、30,000 ms native、536,870,912 bytes 均在所读 schema/服务门内。total wall 从创建算起，包含客户端等待；memory 门为 native/VM 请求，不是整个 MCP 服务内存承诺。单次未来 invoke 也会使用 context 的 native cap，但不能推导 77 次调用已共享一个外层总时限。请求控制器的有限文件帽、create-only、file fsync、目录及父目录 fsync、回读是元数据耐久措施，不是候选资源或科学正确性的替代。

## 4. Native refinement 与保存检查各自证明什么

普通 native lowering 中 `int.mul.wrap` 保留低位，u64 compare 使用 unsigned 条件码；select 选择已定义的精确 scalar。独立 Safe Core 不要求重用 producer 的降低实现：所读服务从 retained object/final ELF/Core 三方取实字，核完整 artifact binding，再进独立模型。`encoding_check` 的重新发射/字节核对与 `lowering_refinement` 的语义证明是不同结论，两者均不可省。

成功的 all-input refinement 也以明确的 Python Core/x86/ELF、canonical verifier、指定 Z3、SysV、loader/硬件等模型假设为前提。上游原文明确 `machine_checked_isa_refinement_proved=false`、`python_checker_soundness_proved=false`、`whole_language_soundness_proved=false`，也不授予执行权限。本报告保留这些边界，没有把实际 fixture 或纸面整数证明升级为全语言/全部硬件证明。

`saved_consumer.expected_scalar` 独立以整数数学解释四核，不导入候选 Core 或 VM。`verify_cdf` 从相同原概率词重建正权重、全部 thresholds，复核 mask、每对 fold 的入参/前次返回、每次 rank、完整顺序和最终原子。225 校正号为 −,+,+,−；340 的 T/A 系数为 −8、其余为 −1，除数共同 16，原子 T 为高位，均与两份 pinned 原参考一致。此重建是保存数据算术，不意味着权重曾以 native 计算。

它检查精确 bool/unsigned 类型，逐调用 `status=returned`、`termination_confirmed=true` 和单标量返回；官方 runner 对 bool 返回显式转为 Python bool，因此与 ABI 类型门兼容。但是消费者有意不核完整 native authority、slot、generation、请求/ELF/refinement/lease、文件归档等；结果明确 `native_authority_checked_here=false`。只有外层把这些来源全部接上，才能成为一次执行的完整独立准入。

## 5. 真正的下一实现缺口：小而完整的 retained outer

完成最小四核真实资格后，下一项无需先实现全多项式 native，可以先做一个有界 outer，严格完成以下接线：

1. **实际来源及归属。** 绑定本轮四个 adopted slot、精确 Core/native/build/proof/evaluation/adoption 原件与当前服务 module/profile。调用公共 acquire 后，先登记真实返回 lease，再做后验保存检查；不得只复用历史 opaque id。无源包内新的私有 DB 或配置绕行。
2. **输入和数据流。** 两个 pinned law reference 的原概率词、全部 exact thresholds、外部固定四/六词输入、modal 原子序、合法 raw 域在执行前封存。六次真实 `grid56_decode` 的入参和返回必须逐原词关联，拒绝 sentinel。阈值仍为外部已准入 exact-law 源的计算结果，不能称为本次 native 生成。
3. **准确计数。** 225 分类 1+3(2+1)=10 次；340 为 1+15(3+1)=61 次；加六个 decoder 调用为 77 invoke。四 acquire 加四 release 后为 85 个公共操作。这些只是后继固定计划，不是本 peer 的实际数。
4. **完整 trace ABI。** `classify` 返回的是摘要，缺少消费者要求的 `probability_words`、`threshold_words` 和完整 `calls` 数组。outer 应把原摘要独立保存，将 counts 与 traces 分字段保留。当前消费者要求每条分类 trace 的 sequence 从 0 连续起；若外层同时保留全 77 条全局序号，必须保存明确的 global→local 来源映射及原记录，不能丢掉或改写原 sequence 来通过。六次 decoder 需另以 `verify_scalar_record` 对原调用检查，并加入整体次数/唯一消费核。
5. **有限工作和关闭。** 固定实际 normal、总调用帽、绝对工作/关闭期限、one-owner 生命周期、所有错误/日志/耐久前缀。所有真正返回的 lease 均须按正式规则尝试释放；不能让前一项保存失败跳过实际 release，未知效果只能对账，不能盲重放。四次独立核已存在并不证明这个外层会终止或释放。
6. **完整保存消费者。** 先核原 request/source/native/lease/archive，再消费全部 77 数学记录，核同一 generation/ELF、全部参数和返回、EOF、无遗漏/额外调用、最终 own result。当前 `verify_cdf` 只是一块关系核，不是这个完整消费者。

因此这里没有要求为了可选 full-native 权重构造而阻断四核正式资格；但在以上接线关闭前，也不能把最小核的真实成功宣布为整条 native sampler 或模型生成已经闭合。

## 6. 更后面的边界

完整 native 225/340 权重多项式尚未实现。可选 ADC/SBB/u32 乘积和 70-call u64 乘法的纸面构造不能替代多字符号校正、schoolbook 累加、界、CDF prefix 与全部实际调用的证明。`octet64` 接近静态 ops 帽，其证明路径/时间仍需资格；失败时不能换未审 buffer 路线、扩大原 whitelist 或删掉负例。

一条精确分类链也不会自动提供条件均匀随机源、四模态实际物理联合转移、NDU 优化或训练梯度。原概率 law 的数学正确性、native arithmetic、函数资格、retained 权限、熵源、模型语义与质量目标是独立接口；本次结论只推进最小四核的可审 source 与明确的后继连接，不覆盖这些未完成断言。

## 7. 必改项与最终建议

**最小四核正式源码：未发现必须修正的问题。** 保持原包不变，由根按实际 fresh profile/source 审阅及既定 38-operation 链取得真实结果；不以本报告填任何 actual。

**retained composition：需要另行实现第 5 节的外层与完整 reader，尤其 summary/trace ABI、六个 grid 返回的来源关联、77-call 全局唯一消费及公共 lease 关闭。** 这是原包已声明的真实下一缺口。小核证明、有限 fixture 和一个数学关系消费者都不能替代它。

本报告的 source-only 条件准入不批准任何科学运行或 adoption；实际派发、效果核查及 Git 发布仍由根端按已有授权完成。
