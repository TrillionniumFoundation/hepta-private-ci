# HIA indexed fixed12 gate：13 例正常有限资格协议 V1

## 0. 状态和冻结对象

本包为 SOURCE_ONLY，等待 Root 审阅后的独立一次准入。编写本包没有调用 HIA、Core verifier、VM、native、模型、旧资格或当前新 context，也没有修改任何 ref。原 boolean inline2 的成功原件独立保存在 tree de5fb1de22b6495377fcb33f17a814d71f6163cc；140 个真实 hidden 的 capture 根仍未取得。本组13例不是其替代执行。

唯一程序是已经发布的新 indexed Core 原字节：commit 2c858f67f7f8ea679dc4109dd1bf5703fe684919，blob495c92af20601c5ebf97877857eeb9e5b05f09c6，22550B / SHA2569632aed0aac9572b6a2452d37d53c2815a2a3641b81268e542459b546da5fc60。入口 q16_cell_index12x128，4函数/21块/137注册op，schema program.v9。canonical 只去最终LF：22549B /3170e8338c56f6109a71cc144d5e4f4a0d6944e1c2316b88f67cf0525e560eb6。本包不再次派生或改写 Core。

新ABI返回0（合法未命中）、1..12（首个命中中心索引+1）、13（query非法）、14（body非法）、15（分配失败）。13例只预先覆盖0、1、12、13、14，不声称已测试15或所有中间索引。R=0是本Core的合法输入；当前原factor codec要求R>0，两者不混称兼容。

## 1. 现有正常输入合同

使用已发行默认 compiler/target/backend/lowering/validation/artifact profiles。安装、native-selection和每个profile原SHA均在请求中固定，来自单独 inline2 的成功观察，不宣称本次作了fresh discovery。新context/typed proof/build实际返回不匹配即停，不替换profile或放宽claims。

workload.v2允许的readbuf描述符恰为：
- bytes_hex：规范小写偶数hex；
- byte_length、fill_byte：准确整数，length可为0，fill为0..255。

这两个描述符都表示完整不可变值，不是私有路径、地址或未声明alias。固定来源Hepta commit2c9b23acfc4d25293797acc22221b1cf0e3e443c的hia_agent_buffers.py全文，和已发行workload schema，均明确支持空长度和填充。固定hia_native_byte_abi.py的参考wrapper对空长度直接通过range门；新实际仍必须核当前安装身份，不能把参考owner源码当当前全部selected-owner机器证明。

foreign_buffer_exports只加入 q16_cell_index12x128，extent12384。两个readbuf展开为4个SysV字，结果由正常ABI封装为u32及独立ABI状态；本组均要求外层status=returned，不把13/14误当machine trap。两个scalar helper正常导出保持，workload从不直接调用它们。

## 2. 固定13例与独立预言

body前1536个u64是12×128偏置中心，后12个u64是半径平方。偏置0对应实际中心−256，偏置2^24对应实际中心0。query每词是原始F32 LE，不以Q16反造F32。除列明的非零词外，query使用+0。所有半径均0，唯第13例首半径为2^55+1。

| # | query | body | 预期 |
|---|---|---|---:|
| 1 | 全+0 | 前11中心偏置0，最后中心全偏置2^24，R全0 | 12 |
| 2 | 全−256/raw C3800000 | 全部字节0 | 1 |
| 3 | 全+0 | 全部字节0 | 0 |
| 4 | 全−0/raw80000000 | 全部字节0 | 0 |
| 5 | 全+256/raw43800000 | 全部字节0 | 0 |
| 6 | 第0词C3800001，其余+0 | 全部字节0 | 13 |
| 7 | 第0词+Inf/7F800000，其余+0 | 全部字节0 | 13 |
| 8 | 第0词qNaN/7FC00000，其余+0 | 全部字节0 | 13 |
| 9 | 前127词−256，末词qNaN | 全部字节0 | 13 |
| 10 | 长度0 | 长度0 | 13 |
| 11 | 全+0，长度512 | 长度0 | 14 |
| 12 | 全+0 | 长12384，fill_byte=255 | 14 |
| 13 | 全+0 | 中心偏置全0，首R=2^55+1，其余R0 | 14 |

预言只由源语义和整数手算给出，未调用生产函数生成expected。第1例前11球各在首坐标拒绝，最后球128项全0；第2例12球都可能命中但固定顺序返回1。第2例的重合零半径球不满足实际参数场的互不相交见证，本资格只测试Core允许的输入域和首命中规则，不用于新字段发布。

第3/4例Q16都为0，偏置2^24，与各中心偏置0不同；第5例偏置2^25也不同。每球首项已大于R0。第6词的绝对值超过256；第7/8是非有限。第9例强调先检查并量化全部query，不能在先前127个词相等时提前命中。

源先查query长度，再查body长度，再验证整个body，之后才分配和逐词量化。故第10例的query错误优先返回13；第11长度拒绝；第12首u64为2^64−1超过center cap；第13在全部1536中心检查通过后，首R超过2^55。第13半径直接使用LE字节0100000000008000，绝不先用不安全JS Number构造2^55+1。

## 3. 编码与字节预算

WORKLOAD_INDEXED13_V1.json为**62331 UTF-8 bytes/ASCII characters**，SHA7c239f22142c0ba9587ca21d40e29fc381cd14b27a6173c4018e12a564a399fa，小于65536，余3205字符。只有两个非均匀大body用bytes_hex，其余body用fill_byte；这是已存在的描述符，不是压缩任意原文件或新增载入通道。七份非零query用固定hex；其余+0/空query用fill。

全部13例外部字节总量142368B，最大一例12896B；2个distinct external roots始终单列，空长度也保留根身份，不计作Core堆。原合计32MiB workload buffer限额不变。每次成功分配只请求1024B，heap内资源和外部快照分别核验。

字面编写只做字符串拼接、逐buffer SHA、JSON序列化和源元数据计数。所有值、长度、SHA、资源预言及原始pattern在LITERAL_ORACLE_INDEXED13_V1.json；原workload不在context内重新生成。

## 4. 固定源级资源预言

以下按每次对应Core调用；未包含外部ABI包装、解释器启动、原件收取或原生malloc计时：

| # | allocation/owner创建及释放 | store loans | distance loans | loans合计 |
|---|---:|---:|---:|---:|
| 1 | 1 | 128 | 139 | 267 |
| 2 | 1 | 128 | 128 | 256 |
| 3/4/5（每例） | 1 | 128 | 12 | 140 |
| 6/7/8（每例） | 1 | 0 | 0 | 0 |
| 9 | 1 | 127 | 0 | 127 |
| 10/11/12/13（每例） | 0 | 0 | 0 | 0 |

有allocation时peak=1024，否则0。每条正常return均要求所有live owners/bytes/local loans/chains/chain nodes为0，loans_started=loans_ended。第6–9例必须经过owned错误出口释放；第10–13例不应分配。13例每个workload合计9次allocation、771次内部量化调用、303次距离坐标、1070对loan。这些是源路径预言；native仅有结果/输入快照和有界子进程观察，不把VM资源账本改称native逐次分配观测。

原reference上限每调用10,000,000步、16MiB heap、256 call depth保持。Core本身137个source op不等于实际机器指令或wall；不通过静态计数宣称速度。

## 5. 正常唯一链和停止语义

新namespace pft971240-q16-indexed13-v1，实际state key q16_indexed13_v1_actual_state。入口runQ16Indexed13V1定义本身无工具调用；只有Root正式授权后可调用一次，进入前state必须不存在。不能重用或清空旧state。

原8个mutation按顺序：新Core artifact、新workload artifact、context、candidate import、core_admission verify、direct emit/shared、encoding_check verify、evaluate。前两项在context时钟之前。objective和cost-policy原ref/原文保持。context内只读3个必要JSON：manifest、diagnostics、build。每步成功检查后才替换下一步issuedref，所有实际参数、attempted/returned、原typed响应、operation/job/digest先保存。

预算仍300000ms总context、10000ms native、268435456B；max_candidates1/model_tokens0，warmup0/repetition1。两VM角色各13次、两native角色各13次，合计26VM+26native。一个emit加encoding重构共有两份build，必须完整计费保全，不以同ELF误称只构建一次。两个角色使用同一ELF，outcome必须unchanged；没有优化净收益claim。

协调器复用原已成功inline2的生命周期。accepted/unknown只沿原key/完全相同参数观察：initial、same-key reconciliation、原job wait≤30s、final reconciliation，每operation至多4 RPC。不得换key或新context救失败。8mutation加最多12critical页，总工具cap80；3JSON×最多4页，每页65536B，critical合计≤786432B。

client300s窗口只阻止之后的新operation，不声称可中断正在pending的RPC；同身份terminal观察不构成重启。任何拒绝、预算、普通异常、partial、unknown如实保留，退出不自动再次调用driver。原profile/claims/样本/预算/源在本轮不变。

## 6. retained验收与完整费用

八阶段全部通过后，driver只写CHAIN_COMPLETED_PENDING_RETAINED_RESULTS_AUDIT，不提前声明资格通过。保全后唯一调用checkQ16Indexed13Retained，输入完整原UTF-8 artifact，禁止用摘要替代。其成功路径计划194个检查，包含所有26VM/26native结果、13份输入/快照/VM资源预言、精确source/workload/context/profile/installation、两个build、所有terminal、同角色对应行。

全部proof/assumptions/evidence、context/diagnostics/build、evaluation/measurements、object/ELF原字节和私有完整ledger须收齐并逐SHA。post-retention预算仍16MiB、512页、64artifacts；超出时保存剩余ref/cursor，报告不完整，不重跑science。二进制只做字节/原SHA验收，不宣称独立machine refinement。

原全局ledger可能含无关历史：完整原件和含其正文的工具回执仅私有Library/store保全。公开只允许本context或本轮原request_id精确集合选择的行，以及原全局digest/私有保全身份。不把全ledger或其分页响应上传PUBLIC Git。所有public前必须复核内容范围。

两build、VM/native批、FFI、服务handler、客户端RPC、后收取和checker成本分别记录；嵌套范围不重复相加。未观测完整CPU/RSS仍null，full_search_cost_complete和external_costs_complete按原回执，不预设true。版本/时钟字段为原观察，不据当前日期改写。

## 7. 结论上限

即使13例通过，也只证明这一固定Core在这些固定字节输入上，经当前正常正式准入及readbuf机器执行，返回和资源观察符合预言。它不证明全部F32/所有body/alloc失败/alias/null/trap的原生语义，不是独立lowering theorem，不运行140真实hidden，不恢复完整模型，不更新活动generation，不推断多机或LLM效果。

本组不读取真实新64数组、不改半径、不改中心顺序、不安装模型或调整权限。源与原件经未引用Git tree交Root；Root独占commit/ref及后续唯一执行准入。
