# HIA balanced128 与已计算 h=8 保护界：只读接线路径审阅

## 1. 结论与证据范围

**现有条件界已经有正面结果，但本次发现的已安装 HIA 接口还没有硬件 FP32 点积语义。** 主线程报告一次 depth8 实际得到 192/192 保护充分门通过、共同最大容许路径深度 48；原 h=128 的 0/192 与所有 native=false 保持不变。该原件为 tree `b595a01b4762fadc57daea2edf318bda311b50a9`、blob `edcd1d85eb67f2e79e180d7bed01a7d0035c4ded`、88,734 B、SHA256 `91f1a5b30909a0f9c898aae5beb38473b9573d20c35eb66bfe4648095c0911f4`。这里仅沿用主线程交付，不重新读取科学整数或重复该计算；“48”不证明任何既有内核的实际深度。

我对主线程已取得的 manifest 使用一次有界 hia_read，没有重复 describe。随后沿 manifest 给出的引用读取资料，总共 12 次只读 hia_read：9 份完整既有 artifact，以及 tool_catalog 的前两页。完整 artifact 均以 UTF-8 原字节重新核 SHA256；language_registry 按原 cursor 拼接两页后核完整 SHA。tool_catalog 只取得前 131,072 B，不声称全文覆盖或重新计算其整件 SHA。

完整获取并重点审阅了 Core 类型/全部 54 个 opcode、选中 x86-64 后端、lowering/target、borrowed-buffer 生命周期、当前独立 native profile 和验证边界。没有获取新的源码树或把整个 Hepta/Runtime 代码库称为已审。没有 Core authoring/import/verification/compile/emit/evaluate/adopt、没有模型、数组、F32 decode、求解或新点积；也没有修改冻结科学源码或分支。

## 2. 当前接口确实有和确实没有的能力

依据随包原文 source/ 与 READ_IDENTITIES_V1.json：

| 层 | 已读取证据 | 本次可得结论 |
| --- | --- | --- |
| 现存 service manifest | e9525cc9…；catalog e2f7a237… | 当前所选服务和安装身份明确，discovery 不授予执行权 |
| primitive v9 opcode catalog | registry 91801442… 的 versions.instruction_catalog | 标量为整数/bool/unit；54 个 opcode 无 f32/f64、float add/mul/FMA |
| direct x86-64 backend | 18cdaa12… | ABI 为整数/布尔，或显式 borrowed bytes 加一个 u32 结果；允许的 imports 也不含外部浮点数学调用 |
| target/lowering | 1b899b87… / 863aec21… | baseline-x86-64、固定 stack/scratch/source-order；没有 FP rounding、MXCSR、FTZ、DAZ 或 FMA 契约 |
| borrowed-byte workload v2 | guide 19da24a8… | 可固定输入字节、观察返回值与全部缓冲区字节；每次重复恢复原输入 |
| 独立 native refinement | selected scalar-call profile a5e07e3b…；machine guide a3907ed1… | 当前范围为有界 unsigned scalar；不覆盖一般 borrowed-buffer/loop 整点积，更不覆盖硬件浮点 |
| Core admission / encoding | Core guide、manifest | 类型/资源准入和产物重导出检查可复用；不等于数值语义或整个编译器正确性 |

尤其不能把 int.cast 当浮点 bitcast：其目录规则是整数类型之间的 cast。把 F32 原始位模式装在 u32 中合法，但该 u32 本身没有自动获得 IEEE 754 乘加语义。

通用 registry 的 scalar-calls 历史 discovery 区段仍标 available_via_hia_verify=false；**本次具体 service manifest 和完整选中 a5e07… profile 明确列出独立 scalar-call 服务选择**。两者范围/发布层不同，报告不把旧通用 discovery 字段当当前服务的否定结论，也不将具体 unsigned 服务扩张成浮点支持。已读取 catalog 前缀中的 hia_verify 请求仍要求显式 validation_profile 身份和 subject；本次没有尝试调用它。

因此，本阶段的明确 blocker 是“可验证的 FP32 乘法、加法及其实际 lowering/环境语义尚未接入”，不是 h=8 数学界缺一个更宽松的门槛。保护阈值仍为原 1/5000。

## 3. 最小的现有语言路线：u32 位级软件 RNE

这是一个**可由当前整数/字节接口表达、尚未实现或执行**的后续候选。它闭合的是确定 FP32 位语义的原生整数执行，不是硬件 FP32 吞吐量或 Torch GEMM 加速。

第一步只需要两个新纯整数 helper：输入两个 u32 的 F32 位模式，分别返回 RNE32 乘法/加法的 u32 位模式。必须明确正常/次正规、ties-to-even、抵消、正负零、下溢和非有限/溢出拒绝；24 位有效数相乘可用 u64，但对阶、sticky、符号与最后舍入仍须独立完整证明。原已审整数比较器和 Python 69 行 rational→F32 取整器不是这两个 HIA helper 的现成正确性证明。

第二步才是一个固定有界入口，例如：

    dot128_bits(weights: readbuf, hidden: readbuf, nodes: mutbuf) -> u32

建议合同为 weights 恰 512 B、hidden 恰 512 B、nodes 恰 1020 B，全部明确 little-endian F32 位表示。nodes 顺序保存 128 个乘积、64+32+16+8+4+2+1 个求和节点；返回最后一个 32 位模式。使用明确四字节组装，不能对最后四字节擅用越界八字节 load。

每个产品只计算一次，相邻配对逐层相加，图固定为 128 mul + 127 add，每条产品到根最多 8 次浮点舍入。整数 helper 内的位操作不增加“浮点舍入深度”，前提是它确实精确实现一个指定的 RNE32 原语；这些操作仍全部计入真实成本。返回位与最后四字节必须一致，全部输出容量和输入未修改均要观察。

该 3-buffer 入口落在已发现的 workload.v2 接口形状内：1–8 个借用 buffer、每个至多 1 MiB、工作负载总快照至多 32 MiB、一个 u32 返回。它不代表源文件/VM ticks/动态操作预算已经准入；源码完成后仍需静态计数并独立冻结。参考 VM 的 10,000,000 ticks、16 MiB local heap、256 call frames 是上限，不能把耗尽算成功。

可复用的正常链路是：固定 Core 和 byte workload → 现有 Core/resource admission → 原 emit/object/final-ELF 身份和 encoding 检查 → 当前 borrowed-byte reference/native 有限比较。应比较所有 255 个节点及返回位，不只比较最终近似小数。软件 RNE 若严格使用整数则其数值语义不依赖硬件 MXCSR；本路线可选择 gradual underflow、无 DAZ/FTZ、无 FMA，从而是既有保守 eta 合同的子情形。

**整图的独立 universal native refinement 仍是缺口。** 当前 Agent borrowed-buffer 路径明确不受现有 Safe Core 独立全输入机器 profile 覆盖。其 unsigned helper profile 另有 64 source operations、256 expanded operations、4 functions 等门；在新源码实际满足之前不能承诺准入，更不能把 helper 的单独结论自动组合成任意 loop/buffer 程序的机器证明。有限 reference/native 一致可形成真实有限实例证据，不能替代此剩余义务。

HIA 的 baseline/candidate 是“程序版本”轴；本任务 parent/candidate 是“权重数据”轴。必须把两种权重作为同一已绑定程序的不同固定输入，不能把 hia_evaluate 的程序等价记录直接当作权重保护结论。

## 4. 若要求硬件 FP32，最小缺失内容

真正使用硬件 FP32 mul/add 需要另外明确增加语言/后端与验证合同；本次没有实施，也不建议通过未声明外部代码绕开当前 opcode 门。

1. 定义标量/向量 FP32 数据和精确舍入原语，或定义同等严格的 raw-bit 输入输出内在操作；解释有限/异常值、signed zero 和 overflow。
2. 固定 128 个原始乘积和七层加法的实际 DAG，保留源节点到最终机器指令的关系。禁止把“编译器可能生成树”当作 h=8 证据。
3. 固定 round-to-nearest-ties-to-even、精度和实际运行环境。选用无 FMA 的固定树最容易审核；若收缩为 FMA，必须证明每项只出现一次、无复用 fanout，且实际每项舍入路径仍不超过 8。128 步顺序 FMA 累加不因有 FMA 就变成 h=8。
4. 若允许 FTZ，既有 eta=2^-126 是保守加性项；若允许 DAZ，原始非零 subnormal 必须不存在，内部 DAZ 只能在既有“唯一 consumer 的树”论证条件下归入前一节点。未绑定实际 flags/图时，不能宣称满足该条件。最小实现也可明确锁定 FTZ=DAZ=0。
5. 原生对象/最终 ELF、实际加载身份、thread FP 环境及异常终态要绑定；现有整数机器 checker 不含浮点状态模型，所以需新增相应精化或明确限定有限资格范围。TF32、BF16、中间额外量化、额外 bias/缩放/累加都不在当前 h8 图内。

这些条件不要求把门改小；它们是在确认已经通过的条件界何时适用于真实执行。

## 5. parent、candidate、outside 与旧 margin 的连接

固定 hidden 原始 F32 字节是第一项必要输入。还必须固定父/新权重的身份、行顺序、dtype、bias 与图，确保两边均具有已声明的舍入深度。当前 depth8 公式对 parent 和 candidate 都使用 h=8；仅 candidate 改为 balanced tree、parent 仍取未证明深度的旧 Torch 结果，不能使用这一对称公式。若要混用不同深度必须另立非对称界，不能悄悄修改已冻结检查器。

旧 teacher 迁移还需要同一个 parent-native 分数锚。旧 q 是 oldKL-native 减 oldParent-native；若新 kernel 的 parent 结果变为 balanced-parent，通常不能仅凭同权重/同 hidden 推出其位值与 oldParent-native 相同。迁移时必须证明相同锚，或另计两个 parent 算法的差；本次没有计算或接入后者。因此“h8 保护充分门通过”和“旧全词表 margin/EOS 已迁移到新 kernel”是两项不同结论。

只算编辑的三行可以检验相应 192 项保护界和 36 项 teacher 增量界，但不能声称生成了 50,304 个 native logits。outside 的严格不变需要：

- 未编辑行的权重/bias 原字节相同；
- 相同 hidden、同次序/精度/flags、相同确定逐行图；
- 无依赖其他行数值的融合、量化或算法选择；
- 真正的输出头连接仍对应这些 rows，且后续 argmax/停止/processor 合同不变。

当这些条件逐一成立，逐行函数性足以证明相同 outside 输入产生相同位结果；不能只从“没有编辑 outside 参数”推出实际矩阵内核输出不变。三行补丁与全矩阵 GEMM 使用不同规约/调度时尤其要另审。

单份完整 50,304×128 F32 head 是 25,755,648 B，超过当前单个 borrowed buffer 的 1 MiB。可以设计逐行/分块的只读接口，但要另行冻结分块、原件覆盖、完整输出和成本；本报告不把未实现的分块视为已准入。父/新两份全 head 的直接快照合计还超过 workload 总 32 MiB 门。当前最小 dot 入口的 2,044 B 全缓冲区观察不解决这项全 head 交付问题，也不证明 body hidden 相同。

## 6. 可直接交给下一次实现的有限验收清单

下一份最小新源码应只包括 RNE32 mul/add 的整数合同与实现、固定 dot128 DAG/字节入口、准确静态容量，以及针对这些新操作的有限独立对照设计。暂不要求全模型、全词表或性能胜利。

| 需要闭合的对象 | 可检验的具体内容 | 本次状态 |
| --- | --- | --- |
| 两个数值原语 | 原始 u32 → 确切 RNE32 bits；normal/subnormal/tie/cancel/signed zero/overflow | 尚无 HIA 实现与新资格 |
| 固定树 | 128 product + 127 add、最长 8、无 fanout/额外算术、255 节点可观察 | 设计可表达，未 author/compile |
| HIA 类型/资源/ABI | 三个显式长度 buffer、输入只读、完整输出 bytes | 现有正常工具可复用 |
| 实际 native 图 | exact Core/object/ELF/loading 及 reference/native 对照 | 尚未执行；已有整数 profile 不自动覆盖 |
| 两种权重接线 | 同 hidden、同图、父/候选身份与行序 | 科学原件已存在，当前没有重新读取或计算 |
| 保护门 | 原阈值 1/5000，已算 h8 与实际图绑定 | 条件计算已成功；图绑定未闭合 |
| teacher/EOS | parent 分数锚、outside、完整词表 margin 与实际 prefix 规则 | 仍需显式条件，不由三行 dot 自动推出 |
| 性能 | 整次读取/转换/执行/输出及 child 成本 | 无新测量，不宣称加速 |

软件整数 RNE 路径可以利用 HIA 的类型、资源、字节身份和正常执行链；当前硬件 FP32 乘加缺口必须准确保留。两条路线均不改变已冻结 h8 源、旧 h128 结果或原保护/teacher 接受门。

## 7. 本次保存与成本口径

随包保留 9 份完整既有 HIA artifact 原文、catalog 的前两页原文、12 次只读请求/响应元数据，以及每件 SHA256/bytes/阅读范围。资料获取和 JSON/哈希检查是真实元数据工作；未测 CPU/RSS 为 null，不称为零成本。没有新科学图、求解、浮点点积、F32 解码、编译、HIA 验证或执行。

本报告属于既有 Git 研究工程的源码/合同资料，依 Library 的 externally-synced project 例外保存在未引用 Git tree；没有重复 Library 副本、commit 或 ref。所有原科学文件保持不变。
