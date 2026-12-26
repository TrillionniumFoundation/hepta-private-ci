# all177：未分组、e6 优先的两父价值包络扫描

状态：SOURCE_ONLY。新科学请求尚未发出；本准备没有求任何 Γ、运行 Actor、重新做父价值 DP 或选新权重。当前合同独立于 fixed278 可达性结果、iid17 未知请求及其他原生资格，根仍固定为原177世界各自的0号状态。

## 1. 固定输入和目标

输入是已曝光的177世界、76984状态：old33有33世界/13452状态，另16已曝光世界有7140状态，扩展128世界有56392状态。固定原世界顺序、每世界状态顺序、六动作 mask 和原两条 independent/learned law；不读Fresh6。每世界仅读原世界压缩JSON、R3/e6两份动作字节与四份完整精确VALUES，共1239件4400322B。

R3基线明确取已经完成的原三臂同平台执行中 reference_r3 的 ACTIONS/VALUES，不取更早的历史NPZ或VALUES槽。e6固定为完整checkpoint SHA e6e85fcf88331ac130ac08ca2cd0afcf1482d8526abd6542664ee71360de7de4；R3固定为90bfccc4a25c7facf56fa960f6cd613ee994602a7ed7cc97b3e9ec8ea80b1aff。此任务不读模型作数值运算，身份通过原producer及完整原件SHA锁定。两law是逐世界既有的共同评价law，不称为新候选自身部署law。

旧parent、entry、RESULT、E6 intent/protocol及所有原输入闭合到已完成的字节审计。旧R3 parent没有entry_result字段，真实绑定来自retained_outputs中唯一relative_path=ENTRY_RESULT.json，不能臆造字段。708份value JSON已做一次纯schema检查：case_id/arm/law/root/values_exact以及原向量长度全部一致，字符串未转Fraction。该准备检查不是数值扫描，也不替代本请求的逐原字读取。

令父策略π0=R3、π1=e6。每law固定完整保存值V0、V1；Δ=V1−V0，d+=max(Δ,0)，d−=min(Δ,0)。本次目标是构造一个抽象动作表，使W=max(V0,V1)满足W≤TπW。这个充分条件比仅保R3 floor更强，扫描不声称枚举全部价值可行策略。

## 2. 唯一算法及证明分支

固定world、state、law顺序。每状态只考虑两个父实际动作，e6优先，不按结果选根、换law或变更目标。

1. 两动作相同：依赖已绑定原精确Bellman producer和共同支付/law，有Δ=PΔ。凸函数max(x,0)给Γ0=P d+−d+≥0，而Γ0−Γ1=PΔ−Δ=0，因此两law均可直接保留。若共同动作终止，还核保存Δ在两law确为0。此分支不重新取边或算Bellman残差。
2. 动作不同：先逐law检查e6。Δ≥0时Γ1=d−−P1d−≥0自动成立；Δ<0时才精确计算Γ1。
3. e6两law均通过则保留；R3两条Γ标成未请求。否则逐law检查R3：Δ≤0自动成立；Δ>0才算Γ0=P0d+−d+。
4. R3通过则恢复R3；两父都未通过，记录受限充分集合冲突并写255哨兵，继续其余状态。255不是合法动作、第三动作或可部署策略。

每个状态保留四条记录[证明分支,通过与否,精确Γ]。proof分支的Γ为null；因e6已通过而未请求的R3记录为[NOT_REQUESTED,null,null]；只有实际算出的Γ写约分后有符号十六进制分子/正分母。不能把null写成0，也不输出未测Γ的虚假符号。结果与先算四个Γ再按同优先规则选择的结果相同；没有生成完整允许动作集。

该充分条件由W的单调有限DAG回代推出Vπ≥W，前提是完整计划无冲突、原共同law/支付和同一状态轴保持。原终止动作是0/4/5，零墓地不形成自环。原全部状态tick在0..6、每继续边tick严格加1，满足有限无环条件。这里不重新执行这个新策略的DP，不报告它的实际根值、收益幅度或完整NDU。

## 3. 精确概率语义和有限工作量

只在数值Γ分支读取对应父动作的原选定行。继续动作1/2/3使用edges[state][action−1]；终止动作的P为空。每个原概率按原frozen_value_core：JSON解析到F64、有限性检查、整数精确转换检查、Fraction(float_word)，然后对该行精确求和并除以正总质量。不能直接把原JSON十进制拼写当有理数。包括零概率边的每个原项目都参与已声明计数。原费用和奖励在Γ恒等式中消去，保留其完整原字与producer验证来源，但本请求不重新转它们为Fraction。

上限与成功必需计数如下：

| 工作 | 本次固定范围或上限 |
|---|---:|
| 原世界JSON解码 | 177 |
| 原保存VALUES JSON解码 | 708 |
| 保存价值字符串→Fraction | 307936 |
| Δ精确减法和符号分类 | 各153968 |
| 完整mask/两父动作/状态行检查 | 76984 |
| 四Γ判定记录 | 307936 |
| 真正新增数值Γ | 至多1772 |
| 选定原边项目/概率word解析 | 至多113408 |
| Actor、父/新策略DP、HIA、优化、训练、参数候选 | 全部0 |

Γ上限只针对未分组规则：每个有负Δ且动作不同的状态至多两Γ。历史保存两law负状态数446/440仅提供2×(446+440)=1772这个条件上限，绝不称1772为实测。实际分支、并集、改动、冲突和各law计数全部由本次完整扫描报告。发生计数/时间/内存上限失败即保留前缀，不扩大预算、替换状态或再跑。分组可能要求在组内全正Δ成员上追加R3 Γ，故本合同没有分组，不能把1772用于分组扩展。

全部76984状态、四份完整值和law身份仍读取核验；惰性仅省略不需要的边算术。每项Fraction add/sub/mul/div、概率转换、规范化行、最大选定出度、完整文件字节读取、JSON解压字节数均单独记账。named操作数不是机器指令数；构造、读取、验证、保全和失败的时间均进入实际进程账。

约分后的Fraction分子/分母最大bit_length在已有运算路径中观察，分stage记录，单项上限32768bit；这不覆盖Fraction内部未约分中间整数，也不构成全域整数容量证明。原输入分子/分母十进制拼写各最多4096字符，完整字符串最多8194；超过即输入/资源失败，不截断。每个gzip解压最多16MiB，不预解码求界。

## 4. 输出、失败和执行边界

逐状态行立即写入create-only JSONL，按原序、每页至多256行或512KiB，每完整状态记录至多65536B。每世界另存完整抽象动作字节、完整小结与root原值/Δ/判定。根只是原root0的报告项，不另选更好根。全局摘要只放有界计数和每world原件pin，大整数细节留在分世界原件。

writer检查实际os.write返回长度，短写累计实际前缀；写或fsync失败置poison。常规输出最多62MiB，额外2MiB只保留最终index/result/entry，单文件1MiB、最多2048对象。失败仍保留已写页、partial状态和原异常；不能把科学未完成的前缀解释为完整计划。所有file close、terminal event和结尾原输入字节读回均参与完成判定。

worker自身ENTRY不是独立watchdog。父进程以真实wait4退出码、超时/UNKNOWN、完整INDEX/RESULT/ENTRY原字、全部页SHA、零错误/零denial、原输入未改和完整归档共同确定最终成功。完整扫描有受限冲突仍可科学完成，但all_worlds_have_complete_two_parent_sufficient_plan必须为false；不得把负科学结果抹成运行失败，也不得将运行失败当不可行证明。

## 5. 运行时与唯一新请求

冻结当前CPython3.12.16、小端x86_64、原Python/关键stdlib及C扩展/libm完整文件。此任务只需要stdlib，不装包，不复用已失败云任务，也不宣称是旧Colab映像。critical runtime pins不是完整操作系统闭包。fenv前后各一次fegetround和fegetenv，仅检查RNE、FTZ/DAZ关闭、SSE异常masked及控制位不变；完整MXCSR写入记录，允许状态sticky位因JSON的F64解释而变化，不移植HIA的全字fenv资格。无fenv setter。

父/子预算独立：子CPU30/31秒、wall45秒、AS512MiB、FSIZE1MiB、NOFILE64；worker主动预算CPU28秒/wall40秒，留结束记录空间。父soft8秒、hard35秒只用于允许新子继承31秒上限，在Popen返回/失败后收紧8/10秒；父wall90秒、AS512MiB。单核0、nice15。最多一次Popen，父wait4统计完整rusage；逐进程限制不冒称硬总CPU池。未知只读原identity对账，不自动重投。

父在任何Popen之前用O_EXCL建立并fsync唯一claim，任何路径均不删除它；新目录同样exclusive。最多68MiB work前缀、完整raw+source归档输入88MiB、ZIP96MiB，执行前同卷可用空间至少192MiB。科学输出固定workspace新目录，当前空间不足不会被改称数值失败。源准备期间workspace写满造成的0B metadata-builder残件及source-prefix Library保全单独留存；该builder没有执行，最终控制文件改在自有/tmp冻结。这不增加科学次数。

## 6. 结论范围

本输出是未分组、有限state/action集合中的充分动作计划。完整且无冲突时，e6优先在非负可分离行为修改代价下最优；这个最优不涉及权重、容量、参数范数、时延或NDU。相同神经输入跨状态/世界的共享权重约束仍未检查。两父受限冲突也不排除第三合法动作、其他价值下界或更广策略可行性。

旧原177的任何退化与旧46686验收记录永久保留。即便本抽象表满足共同law的逐状态floor，也不据此报告实际shared-network性能、改变law后的值、净NDU或部署成功。新策略DP、可达性/占用、共同输入分组及参数实现若需要，必须各自冻结新的范围与费用；当前请求无这些调用。

数学来源：root TWO_LAW_LAZY_EDGE_PLANNER_ZH.md修订版6385B/SHA079cb418c586a30dfde8466c00a1e9377bf8a89c381d547148f1fbc6244f426f；N独审3604B/SHA01978bf387394e8cf005075113271b32485e6ca72fd84ec9f6ffb2156e77d4a8；原frozen_value_core.py4912B/SHAb98f3c44bbb181f348d9e25e593ad2d160afbfb6a9ccd1af3d6e3c328e4e1314。来源与原字报告已在private研究分支cc7dfd839d4b5b740631c9077435b77d4c56bd18保全。
