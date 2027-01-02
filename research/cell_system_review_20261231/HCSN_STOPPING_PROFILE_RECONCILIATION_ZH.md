# HCSN 任意先验停止场：固定接口、加载成本与统一入口核对

## 范围与结论

本次只读核对固定提交 `18c4d411533fcf830e0476c0336cd1433847732a`。没有执行候选模块、导入科学模块、重新求解、生成新 seed、运行资格或修改冻结源码。对原已发布结果的计数是读取原记录，不冒充本次独立重算。Stage11 R0 保持冻结。

当前树中有三种应分开登记的研究合同：

1. `binary_stopping_field_20261231` 的 64 位任意先验构造器和重新求解加载器。
2. `arbitrary_prior_stopping_20261231` 的 32 位、31 内点、已存 Bellman 行验证加载器。
3. `finite_utility_stopping_20261231` 的有限终端效用扩展；它从第 2 种源码派生，但没有对第 1 或第 2 种候选模块的运行时导入依赖，也不继承它们的执行结果。

这不是三个可互换 loader，也不是三份可相加的通用能力收益。当前统一入口的“不增加第二套活跃 compiler”描述的是本审计会话将独立 v1/v2/v3 参考归档的历史选择，不能覆盖之后主干另增的 32 位实现，更不能用来断言当前树只存在一个可调用研究构造器。[S1][S2][S3][S4][S5]

## 1. 原接口和载荷合同

| 维度 | 64 位 binary 任意先验 | 新 32 位 arbitrary-prior | finite-utility |
| --- | --- | --- | --- |
| 入口 | `ArbitraryPriorStoppingField` / `LoadedArbitraryPriorHead` | `Task`、`Profile`、`compile_head` / `LoadedHead` | 自己的 `Task`、`Profile`、`compile_head` / `LoadedHead` |
| schema | `hepta.hcsn.arbitrary-prior-stopping-head.v1` | `hepta.arbitrary-prior-stopping.v1` | `hepta.finite-utility-stopping.v1` |
| 任务 | 二隐状态、固定 IID 对称观测、任意初始先验、正观测成本，正确终止效用 1、错误 0 | 同一数学任务类别 | 二隐状态和同类固定观测；1–16 个终端动作，每动作有两个精确效用，允许负值及不对称效用；另有一个继续动作 |
| 任务数值输入 | 精确 `int` 或 `Fraction`，拒绝 bool/float；约分分子和分母上限 64 位 | 精确类型 `Fraction`；约分分子和分母上限 32 位 | 精确 `Fraction`、不可变效用 tuple；每个输入 32 位 |
| 有理数 wire | JSON 整数对 `[n,d]`，必须已约分 | ASCII 字符串 `"n/d"`，必须为规范形式 | 自己 schema 内的同类 ASCII 比数字符串 |
| 最大载荷 / JSON 深度 | 4 MiB / 32 | 1 MiB / 32 | 1 MiB / 32 |
| JSON 限制 | UTF-8 规范 JSON，拒重复键、float、非有限数；整数词法长度上限 4096 | ASCII 规范 JSON，拒重复键、float、非有限数；JSON 整数词法上限 10 位，分数字符串另有长度及位数检查 | 独立冻结副本的同类 parser；不是调用旧 arbitrary-prior parser |
| 构造资源合同 | 最多 64 内点；绝对轨道索引上限 256；发现步数 512；策略评估 65；约分算术 8192 位；算术 API 操作预算 200000 | 最多 31 内点；网格步数 512；策略评估 64；约分算术 8192 位；没有另设相同的全局操作计数上限或 `max_abs_index` 字段 | 最多 31 内点及同类 512 / 64 / 8192 profile；还限制终端动作数 |
| 已存内容 | 原任务、limits、轨道、Q、V、期望未来步数、成功概率、构造计数、动作与边 | 原任务和 profile、源和 runtime 身份、轨道、Q/V、动作与边 | 原任务和 profile、独立源/runtime 身份、继续包络、Q/V、动作与边 |
| terminal children | `None` | `[-1,-1]` | `[-1,-1]` |
| observe 参数 | 字符串 `"negative"` / `"positive"` | 精确 int `-1` / `1` | 精确 int `-1` / `1` |
| 调用状态 | 裸整数 row，`forward` 返回原载荷 identity；没有本类自带的 State 保存/恢复合同 | 自己的 `State(head_sha256,task_id,runtime_id,row)`，genesis/save/restore | 自己的 State 类型和身份；不能拿另一模块的 State 互用 |

表中的计数是各字段的最大允许值，不表示每个任务实际用满。相同“512”也不能直接当作同一种工作计数。64 位公共 wire helper 允许约分输出到 12288 位，而任意先验构造的算术预算仍是 8192 位；不能把 wire 位宽当作 solver 预算。[S1][S2][S3][S4]

两种任意先验构造都从全 stop 策略出发，只在严格优势时加入 continue，保留原停止优先的平局规则。64 位求解器还显式检查评估次数不超过内点数加一。32 位源码记录单调策略序列，使用自己的 policy-evaluation profile。共同的数学问题及单调性质并不能消除 wire、预算、source/runtime 身份与执行成本的差异。[S2][S3]

## 2. 三种 loader 实际做什么

### 64 位：重新构造、重新求解，再逐字节核对

`LoadedArbitraryPriorHead.__post_init__` 先用原 `strict_json` 解析载荷，恢复声明的任务和 `ConstructionLimits`，再构造一个新的 `ArbitraryPriorStoppingField`。其 `__post_init__` 调用 `compile_arbitrary_prior`，实际执行轨道发现、策略求解及相关精确计算。最后要求 `model.dumps() == original_payload`，才提取原载荷的 Q 权重和边。

因此它验证的是当前构造实现是否能完整重现该载荷，包括构造元数据。不能把“加载后 forward 只读权重”写成“加载也不求解”，也不能只计显式 field construction 而遗漏 loader 内部重新构造。整个 schema 虽不在入口用一个单独 if 检查，仍被最终完整规范载荷比对覆盖。[S1][S2]

### 32 位：重建轨道，验证已存值和 Bellman 等式

`LoadedHead.__init__` 先要求 schema、source SHA 和 runtime ID 精确匹配，恢复原 Task/Profile，重建原轨道。它读取已存 V，检查值域及强制停止边界，再调用 `document(grid,profile,values)` 重算每行三个 Q、动作、children，并逐行要求 `max(Q) == expected V`，最后完整规范字节比对。

这个路径没有调用 `solve` 或 `evaluate_policy`，但仍有 JSON/身份验证、轨道构造、精确分数运算、Bellman 核验与数据提取成本。它是“加载不重新策略求解”，不是“加载零计算”或“只核一个摘要”。之后 `forward` 读取不可变权重，`observe` 走已经验证的边。[S3]

### finite-utility：自己的已存 Bellman 验证

该 loader 重建自己带效用的 Task 和继续包络；已存 V 必须处于立即停止价值与完美信息上界之间，外部强制停止行必须等于停止价值。它以自己的 `document` 核完整 Q/V、动作和边，再进行完整载荷比对，不调用其求解器。终端动作数量决定 Q 行宽和最后一项 continue 的编号。[S4]

`transform_objective` 也不能作为廉价加载的证明：它对 parent 和 child 各进行一次完整 admission，在给定正比例与状态条件偏移下直接重写 Q，明确记录两次 admission、零 policy evaluation、新 task/head 身份和 `same_objective_improvement_claim=False`。它改变目标，不证明原目标下的能力提升。[S4]

### 身份合同也不同

64 位载荷有完整任务 identity 和整个 artifact identity，但自身不包含新 32 位方案的 `source_sha256` / `runtime_id`。其发布资格另有源清单绑定。32 位及 finite-utility 的 runtime ID 则由自身 source SHA、完整 `sys.version` 字符串、`sys.implementation.name` 和算术说明形成。它们不是同一个 runtime，纯格式化源文件也会改变 source/runtime 身份；跨 Python 构建的可加载性不能从 64 位或归档参考的结果继承。[S1][S3][S4][S8]

两种带 State 的模块只验证结构身份、row 范围及合法转移。公开 State 或摘要没有证明该 row 是原 owner 当前状态，也没有认证实际观察历史、排除回滚或赋予外部动作权限。64 位的裸 row 更需要上层单独保存原 artifact/owner 关联。这些都不能被统一入口替代。[S1][S3][S4]

## 3. finite-utility 的 15 个头是否依赖新 32 位实现

答案应分成三层：

- **源码谱系：依赖其方法和实现基础。** finite-utility 文件开头明确说明 derived from arbitrary-prior source；parser 和若干基元来自这条实现路线，终端收益、包络和 Bellman 行扩展则在自己的文件内。
- **运行时模块依赖：没有。** 当前 field.py 只导入 Python 标准库，不导入两种 arbitrary-prior 模块。其冻结资格入口先检查自己的四份源，再导入自己的 field、oracle、rejections。独立 oracle 只使用 Fraction 等标准库，不回调候选求解器。rejections 中还明确用旧 `hepta.arbitrary-prior-stopping.v1` schema 构造拒绝例。
- **结果资格：独立。** 发布的 15 头是 13 次直接构造加 2 次已存权重变换，共 44 行、166 个 Q 标量、60 个新稠密参考系统和 16 次保留策略残差检查；它们不是新 32 位 13 头/448 系统的延伸计数，也不重跑旧系统。原记录给出本 cohort 实际 policy_evaluate 10 次，不能拿静态上界或另一个模块的计数替代。[S4][S9][S10][S11][S12]

它的源码同源性允许解释设计来历，不能声称旧 loader 的测试覆盖自动覆盖新效用、不同 Q 宽度、负效用或目标变换。

## 4. 已发布执行记录：分别保留分母与成本

| 固定记录 | 真实已发布范围 | 本次核对的边界 |
| --- | --- | --- |
| 64 位任意先验首 cohort | 140 saved/reloaded heads；6581/6581 检查；623 次已存头 forward；268 次合成符号转移；398 个枚举策略；显式 field constructions 400 | 读取原 QUALIFICATION 和源 manifest；400 不含所有 loader 内部重编译及其他探针，不当总调用数 |
| 64 位比较 cohort | 57/57 检查；7 个案例；1408 个枚举策略 | 保留原独立比较任务和成本；不与首 cohort 的构造/加载延迟混作单项基准 |
| 新 32 位任意先验 | 13 头、70 行、210 个 Q、448 个新稠密 Fraction 参考系统；128 次保留平移轨道系统复用，0 新 solve；59 个负例；13 对同进程状态保存/恢复 | 原记录 actual cold processes / native / CoreVM / GPU / natural samples 均为 0；发布的独立 record review 也是只读核验，不能等同本次又执行 448 个系统 |
| finite-utility | 15 头 = 13 直接构造 + 2 变换；44 行、166 个 Q、60 个新参考系统、16 次残差检查、41 个负例；15 对同进程状态保存/恢复 | actual cold processes / native / CoreVM / GPU / natural samples 为 0；新效用合同，不是通用模型任务收益 |

以上来自各自原发布记录。对新 32 位和 finite-utility，保存/恢复发生在同进程；不能写成已证明跨冷进程或跨 runtime portability。旧归档 v3 的跨 Python 记录属于那个归档实现。64 位原发布明确 `hia_qualified=false`、`production_adoption=false`、外部成本不完整；这次接口核对不会改变这些状态。[S8][S9][S13][S14]

## 5. 统一入口的最小修订建议

### 5.1 给历史表述加明确范围，不改冻结果

目前 [tools 导航][S5] 的单句容易被读作整个当前仓库只有一个任意先验构造器。[CONSOLIDATION][S6] 第 7 项实际说的是“本轮 v1/v2/v3 独立实现”归档；这一决定可以保留。

建议只在中央导航追加固定版本说明和接口表：

> 本轮独立 v1/v2/v3 参考已归档，规范 64 位 binary solver/loader 保持原实现。之后主干加入了 32 位 stored-Bellman 研究 profile，并有独立 finite-utility 扩展。三者按各自 schema、源码/runtime 身份、预算和 loader admission 语义选择；不自动互换，不继承资格。下表记录对应冻结源与原结果。

同时把“相同 schema 字符串不代表两种 wire 互通”明确指向**64 位规范实现与本轮已归档 v3 参考**。新主干 32 位的 schema 字符串本来就不同，不能把旧比较说成已经对新 32 位做过跨格式实验。[S5][S6][S7]

### 5.2 统一发现和调度合同，不改 frozen loader

可以在原冻结模块之外建立显式登记描述，分别列出：

- 原模块路径、固定 Git blob / source SHA、完整 schema；
- 输入任务类别、数值和状态容量、原 parser 上限；
- admission 模式：重新构造求解，或已存 Bellman 验证；
- head/task/source/runtime 各身份的存在与核验方式；
- observe 符号约定、状态保存合同、真实 owner/currentness 的上层责任；
- 已有执行 cohort 和 native/生产采用状态。

这应是显式选择，没有“先试一个、失败就换另一个”的静默 fallback。相同数学任务不能让预算拒绝转成另一 profile 的成功，也不能静默重写已签载荷或把新 head 身份贴到原状态上。当前不需要第三套 compiler。

### 5.3 只在读侧比较语义，保留原 bytes

未来共同比较可按精确 posterior、原 action 标签和有理 Q 值对齐，同时保留每个原载荷、预算和 identity。64 位的字符串观察与 32 位整数观察必须有显式转换合同；不能直接复用裸 row 编号。

现有 `arbitrary_rebase.py` 只调用 64 位 `LoadedArbitraryPriorHead` 和构造器。它验证给定旧 row 到新先验轨道的数学对应，包括 Q/V/T/成功率和边，并明确 `owner_currentness_verified=false`、无迁移/签名/采用授权。它没有提供新 32 位格式的 decoder，更不提供跨格式原 owner 状态迁移。保留它原来的范围，不用“rebase”一词掩盖新增格式或观察历史合同。[S15]

### 5.4 不为减少重复而破坏资格身份

不要把冻结 32 位/finite-utility parser 改为 import 包装、把字符串改成整数对、删 source/runtime 字段或把加载器统一替换成另一路实现。现有资格绑定了原源字节，32 位头又直接绑定本文件 SHA；这样的重构需要新明确版本、自己的源身份与资格，不能沿用旧 head 或旧结果。

旧源码归档和原 result 应继续可读取。统一入口可以归类和定位这些对象，不能把“已去重展示”写成“原源与 wire 已合并”。

## 6. 将来统一消费前必须补的实测

以下是待办，不是本次已执行：

1. **固定共同任务与各自原预算。** 在真正共同可接纳的输入上对齐 posterior/Q/动作/转移，并保留每个拒绝。不仅用 32/64 位和 31/64 内点宣称输入域包含关系：另外还有轨道索引、发现计数、算术计数及存储上限。
2. **分账构造、加载与运行。** 分别测 compile、load、forward、observe 的墙钟/CPU/内存与精确算术调用；64 位加载包含求解，32 位加载包含轨道和 Bellman 重算，计时不能遗漏这些阶段。不得用 forward-only 延迟抵扣真实 admission 成本。
3. **原 wire 的真实拒绝与冷恢复。** 针对错 schema、源/runtime、任务、状态、行/边/Q、非规范 JSON、超预算，按各自合同测成功与拒绝；保存原产物，在真实冷进程上恢复。32 位跨 Python 构建默认 runtime 不相等，不能要求 loader 忽略它而借用旧 portable 资格。
4. **原 owner 消费与物理时钟。** 接入 Cell/HIA 前，明确观察来自哪个原 owner、已发生 observation count/累计成本/绝对 deadline、原 epoch/currentness 与动作回执。结构 State、数学 rebase、Bellman 正确性都不能代替这些事实。
5. **原目标的独立收益资格。** 输入观测法则、效用和成本来自给定模型合同；在未建立真实任务映射、校准与外部成本前，不把保存头数量或有限参考系统通过数写成全局 NDU、通用 Agent 能力或持续 RSI 闭环。

这些测量应使用事先冻结的共同协议，分别记录资源和调用计数；本次只读核对没有派发任务，也没有重复原 cohort。

## 7. 固定源身份

下列五份实际接口源码已从固定 ref 读取，并独立核对读取内容的字节数和 SHA-256；不是只根据报告猜测源版本。

| 仓库路径 | Git blob | bytes | SHA-256 |
| --- | --- | ---: | --- |
| `tools/hcsn/arbitrary_prior_stopping_20261231/field.py` | `f4f1606356a670d2b926d9f1916cb07adafd7441` | 17143 | `12c6341ce4431d8853ec7004c3c1df3444306d694832851eeb93c450357fc4f8` |
| `tools/hcsn/binary_stopping_field_20261231/arbitrary_prior.py` | `b0c5f3af17e05585614f34ca7e8e2e72481f05af` | 6077 | `c52a76b0251e5e1d18cf420551f11c5ccfdcd29a66de18801ad31eff8dfecd2d` |
| `tools/hcsn/binary_stopping_field_20261231/arbitrary_solver.py` | `be298233703f1d2ea7a1b5c08f892328a870d6db` | 11353 | `09a0e2f778a750f8af8421f17fbb0f83b389aba116b67a2360eb2e72791c680e` |
| `tools/hcsn/binary_stopping_field_20261231/field.py` | `9366d8efab08ad8788c279183b7e8b7eb05318d8` | 11427 | `89ebdc5e9af764c730b67ee919a4b272c5d7d1825011a24f984cc3fe6f156ad8` |
| `tools/hcsn/finite_utility_stopping_20261231/field.py` | `d4db5e894663be5151ae8b1c3e6ef187658d2488` | 22509 | `86ae3376a216d4b5a8ed0aa0bc9b20239e0ddf8027c09b9bc70fedfe1e4a6f5f` |

## 来源

[S1]: https://github.com/TrillionniumFoundation/hepta-private-ci/blob/18c4d411533fcf830e0476c0336cd1433847732a/tools/hcsn/binary_stopping_field_20261231/arbitrary_prior.py
[S2]: https://github.com/TrillionniumFoundation/hepta-private-ci/blob/18c4d411533fcf830e0476c0336cd1433847732a/tools/hcsn/binary_stopping_field_20261231/arbitrary_solver.py
[S3]: https://github.com/TrillionniumFoundation/hepta-private-ci/blob/18c4d411533fcf830e0476c0336cd1433847732a/tools/hcsn/arbitrary_prior_stopping_20261231/field.py
[S4]: https://github.com/TrillionniumFoundation/hepta-private-ci/blob/18c4d411533fcf830e0476c0336cd1433847732a/tools/hcsn/finite_utility_stopping_20261231/field.py
[S5]: https://github.com/TrillionniumFoundation/hepta-private-ci/blob/18c4d411533fcf830e0476c0336cd1433847732a/tools/hcsn/README.md
[S6]: https://github.com/TrillionniumFoundation/hepta-private-ci/blob/18c4d411533fcf830e0476c0336cd1433847732a/research/hcsn/CONSOLIDATION_ZH.md
[S7]: https://github.com/TrillionniumFoundation/hepta-private-ci/blob/18c4d411533fcf830e0476c0336cd1433847732a/research/hcsn_arbitrary_prior_20261231/IMPLEMENTATION_AND_RESULTS_ZH.md
[S8]: https://github.com/TrillionniumFoundation/hepta-private-ci/blob/18c4d411533fcf830e0476c0336cd1433847732a/research/hcsn_binary_stopping_field_20261231/arbitrary_prior_qualification/QUALIFICATION.json
[S9]: https://github.com/TrillionniumFoundation/hepta-private-ci/blob/18c4d411533fcf830e0476c0336cd1433847732a/research/hcsn_finite_utility_stopping_20261231/QUALIFICATION.json
[S10]: https://github.com/TrillionniumFoundation/hepta-private-ci/blob/18c4d411533fcf830e0476c0336cd1433847732a/research/hcsn_finite_utility_stopping_20261231/SOURCE_MANIFEST.json
[S11]: https://api.github.com/repos/TrillionniumFoundation/hepta-private-ci/git/blobs/984b2d0903ce1440664eb6de202bac8761b37626
[S12]: https://api.github.com/repos/TrillionniumFoundation/hepta-private-ci/git/blobs/5a0b5fe5c9af171872a46acdfcd4076714571f52
[S13]: https://github.com/TrillionniumFoundation/hepta-private-ci/blob/18c4d411533fcf830e0476c0336cd1433847732a/research/hcsn_arbitrary_prior_stopping_20261231/qualification01/RESULT.json
[S14]: https://github.com/TrillionniumFoundation/hepta-private-ci/blob/18c4d411533fcf830e0476c0336cd1433847732a/research/hcsn_arbitrary_prior_stopping_20261231/qualification01/INDEPENDENT_RECORD_REVIEW.json
[S15]: https://github.com/TrillionniumFoundation/hepta-private-ci/blob/18c4d411533fcf830e0476c0336cd1433847732a/tools/hcsn/binary_stopping_field_20261231/arbitrary_rebase.py

S11/S12 为原 finite-utility 资格 manifest 中的冻结源 Git blob；当前工具目录仅保留运行模块，源归档/manifest 保留原资格依赖。统一入口为 [research/hcsn/README_ZH.md](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/18c4d411533fcf830e0476c0336cd1433847732a/research/hcsn/README_ZH.md)，公共整数对 parser 为 [binary field.py](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/18c4d411533fcf830e0476c0336cd1433847732a/tools/hcsn/binary_stopping_field_20261231/field.py)。这些链接都使用固定 ref 或内容身份。
