# Interval policy consumer：限定独立源码审阅

## 结论与范围

完整读回 core_v1 六件及八个明确依赖，共 14 件 / 111714 B；首末全文、SHA、版本均相同。未发现本次范围内确定的数学或源码阻断。三新 Python、22 个手算用例及旧 exact_budget / exporter 接线已审；没有 import、AST、执行 fixture、LP、模型、AD、exp/log、H 或 Git。此结论不是新资格实际通过，也不认证外部 decoder、叶 moment verifier、观测公开性或完整策略 producer。

新 LP 与原 exact_budget.py 以字符串差分精确重构相等：只变首行说明、input_bits 128→4096 和 fraction_bits 4096→16384。原 exact_budget.py、exact_solver_tuple 及其128位 / interval拒绝规则均未改。新模块执行和失败证据仍须另行冻结薄入口并由 Root 实际运行。

## 数学证明核对

令 F_U={x≥0,1·x=1,C_U·x≤B}，F_C 为真实成本可行集，F_L 用成本下端。逐列 C_L≤C≤C_U 给 F_U⊆F_C⊆F_L。若 x_U 是上端问题最优解，L 是下端问题最优值，则 L≤M*≤M·x_U≤U；候选真实 moment 下界是 M_L·x_U，它通常严格大于 L，源码保存两者而没有混用。一般成本区间的候选实际成本包围为 [C_L·x_U,C_U·x_U]；真实导出接口的成本本来精确，因此两端相同。

min C_L>B 才认证所有包围实现不可行。仅上端问题不可行并不能说明真实不可行，源码返回 unresolved。两问题可行时所有列下矩严格正、列数有限，L>0，故 CE*−CE(x_U)=log(M(x_U)/M*)/η≤log(U/L)/η≤(U/L−1)/η。代码精确有理计算最后一个界，未计算 log，未把矩误差直接当 CE 误差。其成立条件是固定正η、同一完整策略库、同一物理分布及合法的选择前根抽签；没有任意共享参数实现或无限策略覆盖结论。

单物理预算与单纯形只有可行单列和跨预算的两列顶点。相等成本/预算边界由单列覆盖；当预算等于最低成本时，有限列的对偶包络仍在某个有限交点或 λ=0 取得。核枚举 λ≥0 的所有不同成本直线交点与零，独立 verify 逐列检查同一物理成本的弱对偶、原始可行性、互补和相等最优值。非最优、不完整或位帽失败不会变成 infeasible。

## 源与数值接线

solve_requests 不接受预构造 column：重新校验原 policy/law bytes 与 SHA，执行未改 exporter v3，再要求 contract_revision=3、complete、deny_all 及外部语义认证仍 false。比较完整 scope、context_catalog_sha、joint_law_source_sha 和 path_budget_mac；共同 law 字节也包含冻结的 action/observation catalog。不同模型、目标、任务、η、上下文、律或路径预算不能混合。

消费者读取 unrounded_root_bounds；这是原160位叶区间依物理 context×joint-count 的精确折叠，不是 root_moment 展示投影。保存 admitted_columns 及原叶 evidence，未取中点、没有 float 转换。旧 interval（即便零宽）仍不能进 exact128。原正质量分支全支持、跨枝同可见历史一致、注册 action_index 身份、完整轨迹/decoder形状、路径物理 MAC 与模型单位分列，继续由原 exporter 执行；本消费者不把这些形状校验升级为真实来源认证。

read_pair 要规范非负十进制、约分一致、分母正且≤4096位；长度1234兼容该位帽。η 直接从有限正 binary64 word 精确分解，最大有限数与最小 subnormal 均在4096输入范围内；不经过浮点值。若派生分母超16384，仍真实失败，不承诺所有4096位输入必可求完。

每个新 Work 的50000检查结果帽与20秒 deadline不变；每个 exporter 自身250000 Fraction/4096位另列。原 Work.seal 在检查前递增 fraction_returns，因此若派生结果被拒，该原计数字段包括被检查后拒绝项，不能描述成已返回给调用方的成功数。新接口没有宣称这两种计数等于全部Python指令。read_pair/η的输入构造、fixture手算与整数比较没有并入该 LP 计数，应由薄入口明确保留其范围。

按源码最大8列手核，一个 solve 的保守检查结果数≤917（2常数、最多28×11顶点、28×3交点、29×18对偶、至多1条ray）；一次 verify≤65；solve_bounds 两侧合计加三个最多17项和及4个损失操作≤2019。该界只涵盖新 LP Work 调用，不含 exporter/输入构造。22例只有9次成功 solve_bounds（18 solve+18 verify），另旧核1 solve+1 verify；其余指定拒绝不应冒充零费用。

## 22 个固定 oracle 的独立手算

|序号|案例|手算预期|
|---|---|---|
|1|上矩预算混合|上端选(1/2,1/2)，候选矩[3/2,5/2]、成本2；L=1、U=5/2；η=1损失界3/2|
|2|点区间回到旧核|A=(3,1)、B=(1,3)、B预算2；权重各半，矩/成本2，gap0|
|3|160位一位差|同成本1；B矩1+2^-160小于A的1+2·2^-160，全部选B，不能舍入抹去|
|4|下成本已不可行|唯一成本下端2>预算1，两侧不可行并给正ray|
|5|只有上成本不可行|成本[1,3]、预算2；真实可行性未决，候选/CE界None|
|6|成本不确定|上端仍各半，候选成本[1,2]、L=1/U=5/2|
|7|零成本/零预算|唯一列可行、权重1、成本[0,0]|
|8|η位解码|4014000000000000→5；0000000000000001→2^-1074|
|9|完整160位导出|物理叶质量3/8、1/8、1/2，路径MAC7、9、6，均值27/4；矩[(G−1)/G,(G+1)/G]，G=2^160；旧adapter仍指定拒绝|
|10|完整点值导出|矩1、成本27/4≤7，CE界0|
|11|空类|finite interval class|
|12|反向矩|ordered coefficient bounds|
|13|零下矩|nonnegative coefficient|
|14|反向成本|ordered coefficient bounds|
|15|浮点矩|exact Fraction required|
|16|4097位输入|interval input bit cap；不是派生16384位测试|
|17|预算前导零|canonical integer text|
|18|无穷η|positive finite eta|
|19|原policy多一空格|source_sha_mismatch，在解释改变后字节前失败|
|20|预制column|frozen request tuple|
|21|不同model epoch|两份各自合法导出后 incomparable policy columns|
|22|重复policy|两份导出后 bounded unique policy ID|

本次源码有10返回/12指定拒绝，未运行。case9的原叶顺序为l/u/b，与完整DFS输出一致。case21更新独立信息catalog后每份自身合法，失败定位到跨列比较。case22的重复拒绝发生在两次完整export后，不能记作未导出。固定run内新LP Work实际将创建19个（9成功、10拒绝路径）；旧LP另1个；export调用8次，其中7次返回完整列、改字节那次在Work创建前拒绝。上述是源码路径计数，待实际记录验证。

## 薄入口必须保留的边界

现 fixture.run 的 work_reports 只附成功返回的 LP Work，未保存中途中断/预期拒绝的全部实例；它自身也没有全局IO/终态责任。这是当前声明 execution_ready=false 的核心范围，不把它当完整执行器。后继会用既有有界read/put、原首错、before/after pins与新增只观测progress/Work登记，保留全部已创建工作实例及未运行案例；不改原22oracle或数学核。

全局timeout不能被预期ValueError/ColumnError吞掉。固定η subnormal、4097输入等例只覆盖已列边界，不声称新16384派生帽或全部极端输入已资格。原40例H0只覆盖不变 exporter，不能代替本次22例。上层真实抽签执行、额外开销、真实完整多策略证据及任意新epoch仍未闭合；输出 authority=deny_all。
