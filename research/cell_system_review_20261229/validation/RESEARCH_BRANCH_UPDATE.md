# 固定研究分支补审：GROW 的真实改变、时间外推与 SCI-03

日期：2026-12-29。唯一研究源码快照：`f564ad396e3142fa306b6a40305c6c24b33f539d`。下文研究文件均位于该提交的 `research/seven_cell_robust_credit/`，通过 `git show` 读取，没有 checkout、运行研究脚本、测试或模型。本次唯一新增文件是本报告；不修改主报告，也不审计较新 main 的 HX／theta memory 工作。

## 1. 核心修正

**REG125 的外层继承／重置等价，不能外推成整个研究分支都没有改变学习程序或决策。** GROW 的开发记录中，E、H 确实从空程序选择了 `[[0,2,1,0]]`，改变下一段的分组与残差拟合；直接继承 B 的路线也逐段增加指令。E 与 H 在这份开发记录中彼此相同，不等于它们始终保持空程序。[S3][S4][S5]

**这项机制证据仍未关闭 SCI-03。** 开发阶段使用已经揭示的 Fremont 数据，信号筛选用到完整开发答案；改变后的两个选择器没有超过固定中位数增强基线，而且后期反转。后续预先冻结的跨站／跨时间主试验中，H 五个块都保持空程序，四次后继检验的程序变化与动作差均为零；连续改进和强基线联合要求均失败。[S3][S7][S8][S9]

因此应同时保留两个事实：受限程序空间中已有真正的学习规则变化；独立后继任务上的改进器净收益与跨代复现仍未证明。不能用前者宣称 RSI，也不能用后者抹去前者。

## 2. README 与 GROW 链：哪些更晚，哪些是开发数据

固定快照 README 最上方更新为“12 月 28 日 14:12 UTC”，讨论 REG125、REG128／129 等更晚条目。GROW 位于其“新站点的分期验收”章节，README 已明确写出 H 四次保持 A16、收益不能归给更新器。README 还要求较早小节按当时所知理解。因此 `GROW_TEMPORAL.md` 不是该固定分支最后的总体结论。[S1]

下表按文稿间明确的输入／后续依赖排列，不将文件名字母顺序当作时间顺序：

| 文件／阶段 | 数据与选择范围 | 已完成结论及限制 |
|---|---|---|
| `GROW.md` | 已揭示的 Fremont 2013–2024，四个三年段 | 从均方误差提案改为实际读取损失提案；早期两种选择器仍保持，直接采用第一项有所减损但仍劣于保持。[S2] |
| `GROW_TEMPORAL.md` | 同一开发站；46 个信号乘 10 个权重的开发诊断 | 扩展为中位数创新量与新叶语义，E、H 实际改变拟合程序；信号选择用过完整开发答案，未作多重比较校正。[S3] |
| `GROW_PLAN.md` | 为新站年 C 登记五个两年块及一个附表 | 每块先锁定程序／B 拟合，再取得 C；C 结算只决定下一块程序。主要继承检验是后四块，不是把本块候选的回看分数当未来收益。[S7] |
| `GROW_RESULTS.md` | 预定 50 个站年，46 个可评；四个缺项仍留在原分母 | 固定 A16 对 X 通过一项主表检验；H 没有引入新的学习程序，未通过连续改进及全部基线联合要求。[S8][S9] |
| `GROW_RESERVE.md` | 对上述已揭示资料放宽站间预算约束后的再次筛选 | 45 个开发配置中 33 个达到开发数值门槛。JSON 明确 `development_only=true`；不是新站成功率，也不能改写上一轮失败。文稿将另一城市检验另列为 METRO 后续，本次不延伸审计该链。[S16][S17] |

`GROW_CLOCK.md` 是并列的旧主干停止决策复核，引用固定的 `0767cb0774c4ef2829f6b432d2f503ae95d9851e`，不是 GROW 继承的下一批 heldout 结果。本次仅辨别其范围，不延伸到其中的旧主干分析或较新 main 工作。[S18]

## 3. 开发阶段：实际选中了什么

### 3.1 选中指令与后续执行路径

`grow_temporal_develop.json` 的 E、H 两个完整 series 相同，记录如下。选择发生在本块结算后，所选程序传给下一块：[S4]

| 开发块 | 带入程序 | 结算后所选编号 | 结算后程序 |
|---|---|---:|---|
| 2013–2015 | `[]` | 0 | `[]` |
| 2016–2018 | `[]` | 1 | `[[0,2,1,0]]` |
| 2019–2021 | `[[0,2,1,0]]` | 0 | `[[0,2,1,0]]` |
| 2022–2024 | `[[0,2,1,0]]` | 5 | `[[0,2,1,0],[1,1,1,0]]` |

第一条指令按通勤小时条件切分：普通时段使用残差 32，通勤时段保持原分数。它改变按哪一组积累 B 的统计及如何在 C 评分。末期新增的第二条指令没有再下一期结果，不能计作一次已验证的未来改进。[S2][S3]

这不只是文稿叙述。`grow_temporal_develop.py::run()` 用所选 `variants[chosen].program` 更新下一块输入；`block()` 对每年 B 重新拟合，并为每个候选计算实际 C 读取集合及其摘要。E、H 各年记录了六种不同候选动作集合。`grow_temporal.py` 定义 `VERSION="median-28-residual-v1"` 和六种叶语义，`predict()` 按所选 route／mode 对每项执行两次 HIA `correct`，之后按修正分数分配当日读取额度。[S5][S6]

继承的是分组和拟合规则，不是上一年的计数或拟合权重。候选生成器、解释器、评分目标和采用权限仍是固定程序。这里证明的是受限语言中的规则生长及执行差异，尚不是生成器本身不断增强。

### 3.2 相同开发分母上的结果

以下全部属于同一 Fremont 2013–2024 开发流程，每条路线均为 8280 次模拟读取；不能并入新站主试验：[S3][S4]

| 路线 | 命中 | 损失 | 读取 |
|---|---:|---:|---:|
| 固定 A16 | 24992 | 562073 | 8280 |
| 固定 M/8 | 25006 | 559195 | 8280 |
| 固定 M/4 | 24998 | 560310 | 8280 |
| GEPA / E | 24992 | 561941 | 8280 |
| 双指标 / H | 24992 | 561941 | 8280 |
| 直接继承 B 第一项 | 24960 | 566139 | 8280 |

E、H 相对 A16 合计少损失 132，但相对固定 M/8 多损失 2746、少命中 14。首次改变后，2019–2021 相对 A16 多命中 8、少损失 210；2022–2024 反转为少命中 8、多损失 78。首条实际采用的指令本身没有使用中位数创新量，不能把所有差异都归因于该信号。[S3]

运行时创新量只使用过去 28 个日历日中同类日、同小时的缓存，这是代码中的因果读集限制；但开发者已用完整开发 B、C 答案选择信号。**输入计算不读未来，不等于研究方法选择仍然 heldout。** 这些时间段的开发回放可以说明机制变化，不能充当独立泛化成功。

## 4. 后续预冻结试验：H 仍保持，但不代表全部路线保持

### 4.1 协议与实际边界

`GROW_PLAN.md` 规定每站年仅从自身 B 拟合；B 内前六成日期拟合、后四成枚举提案。进入一个新块时的程序才计入本期主成绩；本块 C 的第一年供 GEPA 搜索、第二年供验证，选择只传给下一块。H 只考虑同一 GEPA 调用轨迹中被接受且验证的候选，并增加两年严格减损、命中不退和覆盖要求。[S7][S12]

源码体现了这条边界：

- `grow_stage.py::incoming()` 校验上一 release 与上一 stage 的摘要关联，再取得下一块程序；`build()` 记录源码、程序、路由和 B 拟合身份。[S10]
- `grow_apply.py::execute()` 重建并逐字节核对已锁定 stage；入口只接受时间与缓存组成的两字段请求，输出读取位置及摘要。[S11]
- `grow_release.py::split()` 将可见请求与答案分文件；`grade()` 在动作文件已存在后绑定 stage、请求和答案，核对每日额度，再计分及选择下一块程序。[S13]

这是保存文件中的事先冻结与分进程评价协议。原文明确各进程仍共用操作者与文件系统，没有第三方保密隔离。本次未重新下载官方逐行数据、核查远端提交时间或独立执行这些进程；因此不将存储摘要的一致性夸大为独立盲测证明。

### 4.2 直接读取 stage、release、review 的结果

本次读取固定提交中的 `grow_stage0..5.json`、`grow_release0..5.json`、`grow_review0..5.json`。六组的 release 均绑定对应 stage 的实际字节 SHA-256；后续 stage 的 `previous` 均对应上一 release 的实际摘要；保存 review 的 result／actions 与对应 release 一致。下表来自这些原记录，不是重新运行试验：[S19]

| 块 | 可评站年 | 可评分小时 | H 带入程序 | H 同轨迹 GEPA 选择 / H 选择 | 记录中的 H 对 A16 动作差 |
|---|---:|---:|---|---|---:|
| 2016–2017 | 10 | 27600 | `[]` | 3 / 0 | 0 |
| 2018–2019 | 10 | 27468 | `[]` | 0 / 0 | 0 |
| 2020–2021 | 9 | 21874 | `[]` | 1 / 0 | 0 |
| 2022–2023 | 7 | 19270 | `[]` | 4 / 0 | 0 |
| 2024–2025 | 10 | 26435 | `[]` | 0 / 0 | 0 |
| 单列 2025 附表 | 3 | 8252 | `[]` | 无新选择 | 0 |

E、B 没有全程保持。例如 `grow_stage1.json` 的 E 为 `[[0,2,5,3]]`，B 为 `[[0,1,2,5]]`，而 H 与 parent 为 `[]`。各主块 B 带入的指令数依次为 0、1、2、3、4，附表为 5。不能将 H 的保持扩张为这项试验所有路线或整个分支的行为不变。

`grow_report.json.steps` 的四条后继记录均为 `program_changed=false`、`action_xor=0`、`saved=0`、`hit=0`、`passed=false`；`passes.chain`、`passes.comparisons` 和 `passes.combined` 均为 false。[S9]

### 4.3 主表、继承主检验与附表必须分开

主表是五块合计：预定 50 个站年，46 个可评，122647 个小时，30653 次读取。H 与固定 A16 的保存成绩完全相同：[S8][S9]

| 主表路线 | 命中 | 损失 | 读取 |
|---|---:|---:|---:|
| X：只按缓存大小排序 | 93983 | 3636893 | 30653 |
| A16 = H | 95321 | 3440916 | 30653 |
| 固定 M8 | 95335 | 3438214 | 30653 |

A16 对 X 在原 50 项分母中严格赢 45 项，少损失 195977、多命中 1338。这是固定历史信息评分的收益，不是新改进器产生的收益。固定 M8 又比 A16 少损失 2702、多命中 14。站点共用日期、天气等因素，不能把全部小时当作相互独立样本推断总体显著性。

SCI-03 更直接相关的是后四块 2018–2025：36 个可评站年、95047 小时、23753 次读取。H 的损失为 2889319、命中 73910。与独立 E、同父代同轨迹 GEPA、直接继承 B 相比，H 分别少损失 9881、6486、21193，并增加命中；但它与 A16 完全相同，无法满足相对 A16 的严格增益。相对 M8，H 虽少损失 384，却少命中 8，仍不满足共同要求。[S8][S9]

附表 2025 为另外 3 个站年、8252 小时、2062 次读取，含开发站的新年份且与最后主块日历重叠。它没有新一轮外层选择，不能补成第六个未来两年块或加入主表分母。[S7][S8]

## 5. 费用计数只在原作用域内成立

**2384640 是 `grow_temporal_develop.json` 的 `native[1].correct`，不是所有原生调用的总数。** 同一记录另有 `native[0].cache_risk=399996`、`native[1].matches=208896`。这些计数属于一个 Fremont 开发数据集上 E、H、B 全流程及固定对照／反事实；不能乘以后续站点数当作该试验实测成本，也不是本次补审的新执行。[S4][S5]

| 计数 | 精确作用域 | 不能替代什么 |
|---|---|---|
| 开发 `correct=2384640` | 上述开发全流程；包括固定方案和反事实 | 全部 native API 调用数、每个 heldout 站点成本或一次部署调用数 |
| 主表 `native_correct_per_line=1471764` | 每台机、每条继承路线、五个主块；六个程序的 C 位置评价各两次 `correct`，即 `122647 × 6 × 2` | 三条路线合计、全部原生调用、端到端总成本 |
| 主表 `rank_per_line=735882`、`reads_per_line=183918` | 每路线六个程序的候选评价位置与模拟读取 | 最终选中政策的 30653 次读取 |
| 主表 `fit_per_line=276`、`fit_rows_per_line=724896` | 每路线的六个程序完整 B 拟合计数；各候选重复使用 B 位置 | 去重训练样本数；冻结和执行前重建会实际拟合两遍，另有 B 内部搜索 |

主表保存的枚举编辑数为 H 1800、E 4140、B 4392，GEPA 查表站年次为 300、306、309。路线结构变化带来不同搜索成本；原方案没有强制匹配运行时间。固定方法也不需要同样的六程序搜索。[S7][S8][S9]

记录中的路线计时包含构建、C 位置生成及所列选择阶段，但排除公用输入准备、其他固定模型、导入、传输、答案结算和复核。数据／行动额度一致及一个同父代同调用轨迹对照，不等于所有系统严格全成本等预算。不能据此关闭普通任务尾延迟、真实工具效果、冷恢复或全成本竞争要求。

## 6. GROW_RESERVE 是后续开发，不是新 heldout 成功

`grow_reserve.json` 明确给出 `development_only=true`，grid 有 45 个配置，passing 有 33 项；严格胜最多为 `r3_90_4`，达标者中总损失最低为 `r0_90_1`。这些是在已经揭示的资料上，对保留部分站内额度、当日共享和有限优先机会的筛选。[S16][S17]

此轮保持 9658 次总读取，却放宽了原站年／站日额度分配约束。它回答覆盖与总损失的取舍，不是旧约束下重做出一次成功；33/45 也不是外部成功率。原 H 继承失败仍保留。另一城市的后续检验在原文另有入口，本次不以未审计链条追加成功或失败结论。

## 7. 对 SCI-03 的精确更新

当前根报告的 SCI-03 要求：改进器改变决策面，并在同父代、同数据、同预算下，于独立未来 episode 改善后代净效用，且能跨代复现。GROW 补审改变的是已有证据描述，不降低该闭合条件。

| SCI-03 所需事实 | 本次补充证据 | 是否足够闭合 |
|---|---|---|
| 生成的学习规则确实能改变拟合和动作 | 开发 E、H 选择非空程序；源码把它传入下一块；E、B 在预冻结试验也携带非空程序 | 机制层有真实证据，不能再概括为全分支无变化 |
| 同父代、同数据的归因对照 | `parent`、`local_E` 和严格同轨迹选择记录已经存在 | 部分成立；不能把独立 E 与 H 的不同搜索树当成严格等预算 |
| 独立后继任务上的改进器净收益 | 开发筛选不是独立验证；后四块 H 均未改变程序，固定 A16 已重现其全部成绩 | 未证明 |
| 跨代稳定增强并超过强固定对照 | 开发效果反转，末期程序未再测；后继连续改进和基线联合门均失败 | 未证明 |
| 内生改进器继续产生更强改进器 | 受限指令表可以生长，但解释器、提案机制、目标和权限仍固定 | 不足以证明一般性递归自我改进 |

可供根报告采用的限定表述：

> REG125 的外层继承／重置等价仅限该试验。固定研究分支的 GROW_TEMPORAL 已在开发资料上选择改变分组和拟合的程序，但未超过固定中位数增强基线，并在后期反转。后续预冻结 GROW 跨站试验中，H 的四次后继检验均保持 A16，连续改进及强基线联合门失败。同父代与同轨迹对照存在，严格全成本等预算和独立未来的改进器增益仍待证明，SCI-03 不因此关闭。

## 8. 可复核身份与本次检查边界

关键文件按固定提交读取，实际字节 SHA-256 如下：

| 文件 | SHA-256 |
|---|---|
| `README.md` | `7a9a84e380c617900ad27cfb7eeb3977fab61cb290f79a23e0cb66ed7670ee09` |
| `GROW_TEMPORAL.md` | `ba71b0cf2fcf2932c1289c19876f88be371a363f6adaddfbce895e96f0f2f160` |
| `grow_temporal_develop.json` | `367b000046f4abd1931be91a8fb459b62c84d1bf1c9855f852d6d0ddab5bc418` |
| `GROW_RESULTS.md` | `3d8337fd1a5928be3a8c9d9abc071de72f5225cb9c4e26cc5b621b4a085d73f4` |
| `grow_report.json` | `ccdebcd7c1c8539a2da3bf206f7e1e16692345eee51f3cb36068f2e391812329` |
| `grow_reserve.json` | `b0e0009024814ef23ac19f592b166e9ad937e76b449b7d4098a9256f4ad032c8` |

首组证据关联可直接复核：`grow_stage0.json` 的摘要为 `da886812af11735b29fa89a232d03b076e38e756cfd54d3bb7b65b65768afba0`，由 `grow_release0.json.stage` 引用。该 release 的摘要为 `5ae6714d0dedad60cd9daa36893b9bf1de5e63c8ed22ea0e7f8b1f42ed29e037`，由 `grow_stage1.json.previous` 和 `grow_review0.json.result` 引用。保存动作摘要 `63c19e6a9a1f39afd0cae0eb7475738c752be326dd8a1826a980ea28c4864f3e` 在首组 release 与 review 中相同。[S19]

本次进行了文件读取、JSON 字段提取、摘要及关联一致性检查；没有执行原研究的任何测试、collector、HIA 或模型。逐行官方原始数据和全部实际动作文件未在本次重新取得；报告中的性能、费用、动作差及历史核验结果均为固定提交保存记录，不冒充本次独立重跑。未把其他研究阶段的计数相加，也未把本报告作为当前生产资格。

## 固定来源

以下链接均固定到 `f564ad396e3142fa306b6a40305c6c24b33f539d`，不会随分支名漂移。源码函数及 JSON 字段在正文中给出。

- [S1：README，最新摘要、GROW 分期验收与 RSI 归因标准][S1]
- [S2：GROW，早期开发、指令语义及保持对照][S2]
- [S3：GROW_TEMPORAL，开发信号、真实采用及反转][S3]
- [S4：grow_temporal_develop.json，选中程序、成绩与 native 计数][S4]
- [S5：grow_temporal_develop.py，block / run][S5]
- [S6：grow_temporal.py，METHODS / innovation / predict][S6]
- [S7：GROW_PLAN，冻结、转移、判定与预算边界][S7]
- [S8：GROW_RESULTS，主表、后四块与附表][S8]
- [S9：grow_report.json，steps / passes / totals / following][S9]
- [S10：grow_stage.py，incoming / build][S10]
- [S11：grow_apply.py，execute / main][S11]
- [S12：grow_search.py，select / recover / decide][S12]
- [S13：grow_release.py，split / grade][S13]
- [S14：grow_report.py，后继判定和三个分母的分离][S14]
- [S16：GROW_RESERVE，揭示后预算规则开发][S16]
- [S17：grow_reserve.json，development_only / grid / passing][S17]
- [S18：GROW_CLOCK，并列旧主干审计的范围][S18]
- [S19：首个 grow_release0.json；对应 stage / review 文件在同一固定目录，正文给出精确名称与摘要][S19]

[S1]: https://github.com/TrillionniumFoundation/hepta-private-ci/blob/f564ad396e3142fa306b6a40305c6c24b33f539d/research/seven_cell_robust_credit/README.md
[S2]: https://github.com/TrillionniumFoundation/hepta-private-ci/blob/f564ad396e3142fa306b6a40305c6c24b33f539d/research/seven_cell_robust_credit/GROW.md
[S3]: https://github.com/TrillionniumFoundation/hepta-private-ci/blob/f564ad396e3142fa306b6a40305c6c24b33f539d/research/seven_cell_robust_credit/GROW_TEMPORAL.md
[S4]: https://github.com/TrillionniumFoundation/hepta-private-ci/blob/f564ad396e3142fa306b6a40305c6c24b33f539d/research/seven_cell_robust_credit/grow_temporal_develop.json
[S5]: https://github.com/TrillionniumFoundation/hepta-private-ci/blob/f564ad396e3142fa306b6a40305c6c24b33f539d/research/seven_cell_robust_credit/grow_temporal_develop.py
[S6]: https://github.com/TrillionniumFoundation/hepta-private-ci/blob/f564ad396e3142fa306b6a40305c6c24b33f539d/research/seven_cell_robust_credit/grow_temporal.py
[S7]: https://github.com/TrillionniumFoundation/hepta-private-ci/blob/f564ad396e3142fa306b6a40305c6c24b33f539d/research/seven_cell_robust_credit/GROW_PLAN.md
[S8]: https://github.com/TrillionniumFoundation/hepta-private-ci/blob/f564ad396e3142fa306b6a40305c6c24b33f539d/research/seven_cell_robust_credit/GROW_RESULTS.md
[S9]: https://github.com/TrillionniumFoundation/hepta-private-ci/blob/f564ad396e3142fa306b6a40305c6c24b33f539d/research/seven_cell_robust_credit/grow_report.json
[S10]: https://github.com/TrillionniumFoundation/hepta-private-ci/blob/f564ad396e3142fa306b6a40305c6c24b33f539d/research/seven_cell_robust_credit/grow_stage.py
[S11]: https://github.com/TrillionniumFoundation/hepta-private-ci/blob/f564ad396e3142fa306b6a40305c6c24b33f539d/research/seven_cell_robust_credit/grow_apply.py
[S12]: https://github.com/TrillionniumFoundation/hepta-private-ci/blob/f564ad396e3142fa306b6a40305c6c24b33f539d/research/seven_cell_robust_credit/grow_search.py
[S13]: https://github.com/TrillionniumFoundation/hepta-private-ci/blob/f564ad396e3142fa306b6a40305c6c24b33f539d/research/seven_cell_robust_credit/grow_release.py
[S14]: https://github.com/TrillionniumFoundation/hepta-private-ci/blob/f564ad396e3142fa306b6a40305c6c24b33f539d/research/seven_cell_robust_credit/grow_report.py
[S16]: https://github.com/TrillionniumFoundation/hepta-private-ci/blob/f564ad396e3142fa306b6a40305c6c24b33f539d/research/seven_cell_robust_credit/GROW_RESERVE.md
[S17]: https://github.com/TrillionniumFoundation/hepta-private-ci/blob/f564ad396e3142fa306b6a40305c6c24b33f539d/research/seven_cell_robust_credit/grow_reserve.json
[S18]: https://github.com/TrillionniumFoundation/hepta-private-ci/blob/f564ad396e3142fa306b6a40305c6c24b33f539d/research/seven_cell_robust_credit/GROW_CLOCK.md
[S19]: https://github.com/TrillionniumFoundation/hepta-private-ci/blob/f564ad396e3142fa306b6a40305c6c24b33f539d/research/seven_cell_robust_credit/grow_release0.json
