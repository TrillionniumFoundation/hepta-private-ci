# Unit9 基本块内 CSE 增量：独立静态审阅

## 1. 判定与证据阶段

**这份候选的基本块内复用在固定 Core 的语义层面成立；未发现新增的控制流、SSA、类型、内存效果或算术溢出接线错误。当前状态仍是 prepared，不能登记为新原生资格通过或性能改善。**

固定审阅提交为 `b188da78200efecb4a4c2cd8b67f44b1ed94e0e1`，parent 为 `d2490d447da482564f5e52b85dbfd90ddc290820`，提交 tree 为 `878ba6c155f1f84c5e67c582637136cae8e62186`。本次取得其44个新增路径、34份不同blob、1,134,789 B不同UTF-8原件。9份blob与此前已审的 `561dfbfc9bc2c836a40b9af27a0e15c4fcf90ec7` 完全相同；本次按原身份承接旧审阅，并重点复读消费、计时与生命周期接口，未重跑旧程序。[提交](https://github.com/TrillionniumFoundation/hepta-private-ci/commit/b188da78200efecb4a4c2cd8b67f44b1ed94e0e1)

原生准备目录的公开清单明确写 `FROZEN_NOT_EXECUTED`，冻结时 build、official verifier、native、Gram 都为0。其76次native、44次bigint Gram和1次build是未来计划量。此前 source-only 目录已保存变换结果、逐节点映射、结构检查和四项拒绝记录；这表示完成了源码生成及检查，不表示执行过新Core。

另在本轮已观测研究分支 head `e4129033b01e9249df467e7f6ddc2ca054dd6d78` 固定读取同一父目录。CSE native/source 子树仍分别为 `53a6fcd49620f5f2f78d0ac712b81b23e10a3f49`、`4ff1a68d307be988ad9c3c8df16ff451b441cdc4`；native子树只有原22份公开文件，没有新build/result/实际成本。对这两个路径的已读提交历史只有b188。这个结论仅覆盖已读Git证据，不推断其他未公开任务是否启动。

本peer没有执行作者变换器、checker、preview、官方verifier、compiler、native、benchmark、模型或任何H任务；没有读私有B、allocation或原wait4回执。所做程序化工作仅是读取固定文本、保留大整数词法值的JSON解析、源码逐节点关系与已存记录的静态比对。没有新增测试suite、候选或分支变更。

## 2. 源码关系核对

关键身份如下；完整44路径及读取范围另见身份表。

| 对象 | 字节 | SHA256 |
|---|---:|---|
| 原 Core | 165750 | 293523c2ad22ae8a197968c20dad76cc1d8829ad5cb52137ad6fa375f66a711f |
| 新 Core | 408018 | 2e8d026d9c01e6b6f9a2328ff1d5bd4a1960623b4fbc5498bab310cc4b4ef089 |
| transform_local_cse.py | 4308 | c347fa6fb780bf63a9ac4961381f11da990065d7e341ff89991a524ae501bccd |
| check_cse_candidate.py | 8026 | 23f7453e7ef147f995fee941f204a21874a87537ff75aa071671c5803762b78d |
| NODE_MAP.json | 323672 | 8bdca1d338cca719b40817227e175e821f0613db3745be8e7478dd10ea2c1832 |
| STRUCTURAL_CHECK.json | 10582 | 120a7b3c3ab8704f4469c4f15cf5faac2899f6f76d9c6aeb949872c958a68af2 |

变换器只接受固定原Core SHA；因此它是这一份程序的专用变换，不是通用优化器。逐块创建新的别名/已见表达式表，不跨块复用、不做交换律排序、不移动任何首次求值；实际删除范围只有const与int.mul.checked。预览器还允许检查add，但实际没有删除add，候选变换器根本不开放这条规则。

本peer按原/新JSON和映射核对了全部1227个原节点、985个保留节点、242个复用节点，覆盖83块和117条控制流边。每个KEEP节点只改变已经证明相等的参数名；每个REUSE都指向同块更早且确实保留的节点；全部branch/jump/return引用同步改写。模块、函数签名、effects、块头、块顺序、控制流目标与返回类型相同。原与新唯一超53位整数词法值均为 `1152921504606846976`，比较时保留十进制原值，没有经binary64近似。

| 函数 | 块 | 原节点 | 新节点 | 复用const | 复用checked mul |
|---|---:|---:|---:|---:|---:|
| unit53_shift_term | 28 | 257 | 221 | 32 | 4 |
| unit9_accumulate | 21 | 726 | 547 | 161 | 18 |
| pft_unit_f64_gram9 | 34 | 244 | 217 | 27 | 0 |
| 合计 | 83 | 1227 | 985 | 220 | 22 |

复用结果类型总计usize156、u6442、i6444；22个乘法全部为usize。资源或调用节点没有被复用：88个buffer.load.u64.le、64个buffer.store.u64.le、3个buffer.len和2个call均按原顺序保留。其余比较、转换、显式guard和算术节点也逐项保留。这里的数量是静态源码节点，不是运行时访问次数。

作者checker没有调用变换器生成“期望答案”，而是从原节点和已经建立的替换关系检查每个保留/删除节点，再检查新的局部定义、边参数和返回类型。原文件SHA、固定原Core的已审语言语义仍是边界；它不替代完整官方语言验证或后端精化。[变换器](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/b188da78200efecb4a4c2cd8b67f44b1ed94e0e1/research/pft_inverse_boundary_20261231_debb7f791085/real_checkpoint_edit_v2/decentral_bridge/hia_unit9_cse_native_v1/candidate/transform_local_cse.py)；[独立结构checker](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/b188da78200efecb4a4c2cd8b67f44b1ed94e0e1/research/pft_inverse_boundary_20261231_debb7f791085/real_checkpoint_edit_v2/decentral_bridge/hia_unit9_cse_native_v1/candidate/check_cse_candidate.py)

## 3. 语义、支配、内存及拒绝行为

### 同块首次求值给出的支配

在一个基本块的顺序执行中，保留节点早于被替代节点；正常执行到后者必然已经执行前者。即使块位于循环内，每次重新进入仍在本次进入中执行较早节点。没有把某次循环的值提升到另一迭代，也没有依赖跨块支配猜测。

const保留精确整数值、输出类型和完整attrs，且仅处理绝对值不大于2^53−1的Python int。checked mul要求相同有序参数、参数/结果类型与完整attrs。较早乘法若溢出，两个程序都在那个保留的逻辑节点失败；若成功，到后一个相同乘法时输入仍为同一SSA值，结果必然相同且不会首次溢出。删除的是重复求值，不是第一次范围检查。

这个结论指语言层的算术trap与可观察内存效果；并不声称编译后机器地址、执行时序、栈资源耗尽或外部强杀的行为相同。新二进制仍须走自己的准入和有限原生核验。

### load/store与alias边界

变换没有缓存load、删store、交换两个效果节点或把mutable buffer当作常量。中间store可以改变内存，但不能改变已经取得的SSA标量。后一个load仍会在原位置读取当时的内存；复用的是数值相同的地址算式，不是它所指向的内容。输入/输出buffer的ABI范围及别名门、每次word访问的边界检查和内部call顺序不变。

不存在把资源token、buffer或指针寿命当成普通常量复用的实际节点。变换器的固定输入与本次完整映射核对支持这个范围；不能据此批准一般的load-CSE、跨块CSE或任意alias分析。

### 实际22个乘法及范围

product的4个复用分别在low_0至low_3，是读/改/写同一目标word时重复的usize乘8。where先经where<8检查，所以(5779+where)·8≤46288，8字节访问终点≤46296<46656。

accumulator的18个复用分别是add块9个、subtract块9个。主入口上三角枚举k≤33给t≤560，第q个limb满足q≤8，故(561+9t+q)·8≤44872，访问终点≤44880≤46656。固定x86_64后端usize是64位；合法主入口不会触发这些地址乘法的算术溢出。因此有限native案例不能被写成“已经触发并实测了这22处overflow”。任意相同参数下的首trap等价是源码证明；内部helper仍不对外export。[失败语义及域](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/b188da78200efecb4a4c2cd8b67f44b1ed94e0e1/research/pft_inverse_boundary_20261231_debb7f791085/real_checkpoint_edit_v2/decentral_bridge/hia_unit9_cse_native_v1/candidate/CHECKED_MUL_FAILURE_SEMANTICS_ZH.md)

公开的四项源码拒绝记录分别是改大整数literal、删store、改跳转目标、将见证改为当前节点。生成脚本在拒绝前更新候选字节声明，因此这些记录对应结构门，不仅是SHA失配。它们覆盖四个有区分性的风险，但不是任意变换错误穷尽；本peer没有重放四项。

## 4. 静态工作量修正成立，不能换算为速度

R1把4个条件low块乘法混入product必经块。原Core和逐节点映射支持R2修正：

- make_product保留路径中复用12个const；
- clear_term复用16个const；
- 合计28个必经const、0个必经mul；
- 4个product mul分别在条件执行的low_0至low_3。

固定默认emitter下，const为一次immediate写寄存器及一次store，usize checked mul为两次load、mul、溢出test、条件跳转、store，共6条。由此静态删除序列为220·2+22·6=572。已读官方固定源码的usize64、normalize、stack-slot分配、word访问和render路径支持这份计数；没有调用编译器，也没有重做反汇编。[固定emitter](https://github.com/TrillionniumFoundation/Hepta/blob/4fd4ea8cb57663b5e5b43c10bc6ed4767c3fcb05/hepta/hia_program_native.py)

按全部非零的32×32输入，32·(32·33/2)=16896个行项，每项调用两个helper。于是product必经部分为28·16896=473088次少求值的SSA节点，或在固定emitter假设下56·16896=946176条指令序列。旧1216512来自错误的(24·2+4·6)乘同一行项数，已由WORKLOAD_CORRECTION保留并更正。两父输入非零性质在这里沿用既有公开来源观察，未重新读私有B；对于含零输入，不能直接搬用该动态路径乘数。

独立按原/新定义数和固定分配公式算出的帧如下，均与公开预览一致：

| 函数 | 原默认帧 B | 新默认帧条件预测 B |
|---|---:|---:|
| unit53_shift_term | 3392 | 3104 |
| unit9_accumulate | 6320 | 4880 |
| pft_unit_f64_gram9 | 3600 | 3376 |

这些仍是固定无machine-plan生成规则下的预测，不是新SO实测；三个调用帧不能相加当峰值栈。删除19.72%源码节点，也不等于减少19.72%完整路径时间。

新Core的UTF-8文件反而从165750 B变为408018 B，主要涉及pretty JSON表现形式；不能将“节点更少”写成输入文件更小。固定hia_program.py的文本门为8MiB，因此408018 B本身不是已发现的源字节准入阻断；官方结构/类型/资源检查及新build仍未发生。[修正原件](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/b188da78200efecb4a4c2cd8b67f44b1ed94e0e1/research/pft_inverse_boundary_20261231_debb7f791085/real_checkpoint_edit_v2/decentral_bridge/hia_unit_f64_gram9_v1/hotspot_static_v1/WORKLOAD_CORRECTION.json)

## 5. 正常ROG计划的消费与费用边界

run_unit9.py的48858 B原driver、4507 B observer、原bridge、两条Python bigint基线及fixtures与旧Unit9完全同字节。新freeze明确固定新root/候选ID/Core及源bookend；build直接读取candidate/unit_f64_gram9.core.json交build_core，不运行原生成器覆盖CSE。

固定工具链仍为Hepta `4fd4ea8cb57663b5e5b43c10bc6ed4767c3fcb05`。公开清单只给实际私有protocol的20999 B/SHA `f425b38b459057967c81337d736ef130feb99d63fb46fb23c86da0c68f67883f` 及freeze的4870 B/SHA `9488ed9b38a5d0a4366b99f305f6e63597173a7be12fc297e2d8d597761d21f3`。本peer读了生成源码和公开协议，没有冒称读过这两份私有原JSON、55份完整编译器闭包或真实ROG准入回执。

未来四阶段为prepare、build、qualify、actual，各一次，计划分别为0/0/66/10次native，24/0/0/20次bigint Gram。原完成结果/SO只作来源身份，不能继承旧66通过标签。下一阶段依赖前阶段status、协议SHA、result身份、明确exit0、无timeout/cleanup/supervisor错误。prepare的磁盘可用量只是瞬时空间门，不是quota或跨任务空间预留。[正常协议](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/b188da78200efecb4a4c2cd8b67f44b1ed94e0e1/research/pft_inverse_boundary_20261231_debb7f791085/real_checkpoint_edit_v2/decentral_bridge/hia_unit9_cse_native_v1/candidate/PROTOCOL_ZH.md)

计时合同保留了native每次输入验证/odd53打包、新guarded allocation、FFI、全allocation核查、canonical解码及共同JSON序列化。强Python直接处理同源整数rows，不被额外施加native专有打包负担。没有把packed cache或allocation复用移到计时外。每父仍只有1次warmup加4次measured，同轮对比两条原Python算法；不具备统计显著或一般加速结论。

完整in-process窗口不包含源I/O/SHA、ELF载入、journal/原始allocation写入及编译。外层阶段成本、observer自身和后续归档必须分别保留；新编译成本没有自动摊销。内部按进程rlimit控制CPU，linker继承并不构成整个进程树65/69秒CPU配额。ROG正常H合同也不等于Colab/Kaggle已准入。

复用的observer只在wait成功后记录supervisor完整成本；其getrusage是已reap后代的观察。如果phase子进程或清理身份未取得，不能因supervisor本身已退出就把该值提升为完整工作负载费用。原driver的Popen前/handle取得失败及文件写失败必须由外层原回执如实保留；当前源码复用不构成这类失败已经新测过或全费用一定可得。未来最终actual也必须直接检查terminal中的timeout/cleanup字段，不能只看外层exit0。

## 6. 现有负性能没有被改写

旧完成版本在两父上的完整native/Python最佳基线中位数比仍为3.0708288881和3.1238138636，数值大于1表示native较慢。这是已审旧Core及旧SO的真实记录，不是当前CSE的结果。

本次8条counterfactual样本已逐项对照原RESULTS与NATIVE_WINDOW_COSTS：total、serialization及对应FFI值吻合，逐样本host=total−FFI和所有均值吻合。

| 父本 | native完整均值 ms | FFI均值 ms | 其余host均值 ms | rowwise均值 ms | 保持其余项不变时FFI预算 ms |
|---|---:|---:|---:|---:|---:|
| configured | 4.26989375 | 3.04118000 | 1.22871375 | 1.38898125 | 0.16026750 |
| latest | 4.28249725 | 3.03543675 | 1.24706050 | 1.38126750 | 0.13420700 |

因而仅在“其余host和Python均值不变”的反事实假设下，FFI需约18.98倍或22.62倍加速才追平。该计算不是时延预测；CSE会改变局部代码，而FFI合并窗口含ctypes、wrapper和Core，无法由现有记录进一步分摊。旧四样本及其均值不能提供置信区间，也不能把静态572序列换算为毫秒。[已存配对算术](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/b188da78200efecb4a4c2cd8b67f44b1ed94e0e1/research/pft_inverse_boundary_20261231_debb7f791085/real_checkpoint_edit_v2/decentral_bridge/hia_unit_f64_gram9_v1/hotspot_static_v1/PAIRED_COST_COUNTERFACTUAL.json)

公开静态热点记录报告self CPU0.01241971 s、tools children CPU0.007192 s、wall0.027038647 s；预览扫描报告CPU0.006138531 s、wall0.007962250 s。本peer只读这些公开投影，没有读原私有OS回执，也没有取得source-generation、协议冻结、归档及传输的完整总费用；这些缺失成本不能写0。新CSE的build、资格及benchmark实际费用目前没有已读结果。

STATIC_HOTSPOT_REVIEW中“尚未生成候选Core”描述的是较早热点子阶段；同一提交后续source目录已经有新Core，native目录有准备协议。报告应按这三个阶段解释，不把较早文字当本提交最终状态，也不把最后prepared当executed。

## 7. 对PFT/KL/仿射编辑的实际意义和剩余阻断

这次增量完成的是一个有限精确Gram内核的源码优化候选。它保留unit weights、m≤32、k≤33、odd≤2^53−1、shift0..123、bitlen(odd)+shift≤124、固定E=124和分母2^248等原域，不支持任意有理数、任意124位整数或任意F64值。

如果未来用于真实128×44特征Gram，仍需实际来源/数值域准入、物理行分片、列块结果的精确拼接、重用对角的确定规则、端到端费用以及后续仿射求解和F32存储残差接线。当前b188没有实现这些新接线。另行得到的AB/AC/BC并集、4个行块、12次调用数学方案不能倒填成这一版本已运行或已加速。

目前应保留的未闭合项是：

1. 新Core官方验证、固定编译器构建及新二进制身份；
2. 新66项native资格与原始buffer/拒绝/终态记录；
3. 两父同轮强Python完整路径新测量，以及失败和部署/编译费用；
4. 真实特征域、完整Gram拼接与仿射编辑流水线接入；
5. 更广保持集合与统计泛化；这不是语言性能能够提供的结论。

本次没有发现必须先修改的CSE源语义错误；也没有把未运行项自动闭合。已有并发作者拥有该候选，peer不另起执行、不修改其冻结文件。HIA作为可核算原生基础设施有明确局部用途；它不会消除端点反推的不可识别性、欠定自由度或保持/目标冲突，也不能用语言速度替代这些问题的证明。
