# NDU-only 共享 W 单步：独立可执行源码审阅

## 1. 结论

**ADMIT_CONDITIONAL_SOURCE_ONLY。** 对 MF 718f80d7be5caf9564dc1ff820f90e7c1f15c74c76d8151c19688e5f92d49081 的四个运行变化模块、完整差分及其不变调用接口，未发现确定执行或数学阻断。该新臂与预登记 49f4099f… 一致：仅 J 选方向，仅原 J 列与实际 F32 位移的精确词点积决定是否生成候选，仅完整新端点 J 严格增加决定接受；四 H 仍完整报告。

本结论是源码准入，所有新候选/端点实际仍 null。必须先实际准入同一个 baseline、两 F、十 R、资源、来源 normal 和完整原档，再由根唯一启动两阶段。没有在本片导入或调用候选、模型、proxy、点积、QP、F32、native、目标、H 或 Git ref。

有一项**非阻断文案澄清 C01**：RESOURCE_BOUNDS_ZH.md 原字继承父 J-priority，仍含五 proxy/Gram/QP 和旧词资格描述。当前可执行矩阵以新 PROTOCOL、FIXED_COUNTS、RESOURCES 和实际源码为准：一 proxy、零 Gram、零 QP、零新词资格。旧资源估计可作为更宽保守上界，不能据旧文 §4 启动重复词资格。原冻结包不改；作者已收到独立附注建议。

## 2. 源身份与实际静态验证

| 项目 | 固定身份 |
|---|---|
| 当前 MF | 147,165 B / 718f80d7be5caf9564dc1ff820f90e7c1f15c74c76d8151c19688e5f92d49081 |
| 当前源码 ZIP | 4,601,449 B / d4ff9b92d0ca62d4ffc0f55c8ea1803090c4e6060e6f8e53278ab6f7183a724a |
| 当前范围 | 661 payload + MF；662 ZIP 成员；296 Python AST |
| 直接父版 | dff3f347be276bca6bb3dd129a7e708d2403bae7c57d631d2bd2521ba3906d66 |
| 预登记 | 49f4099f021096480a2a75b66db37a0a6a5fd93e141a775c203e64de7e904a7f |
| same_point | 58b6b8de988f271dcb033c8bfeff6691a044492d196bde5658170118dcf19353 |
| 实际 provider 源 | 08d556f631d689cfe848875113219d45bd98290c4d4d29dea8ea05c7f3c4607a |
| prepared 环境源 | 026960b99e20e2b119a199a05901fd688774eaf6765454339e42415f5801c145 |

独立元数据程序实际 exit 0，3,965 个身份、结构或字段关系通过。全部当前 source payload、父版实际在场原字、嵌入 before、完整 ZIP namespace/CRC/EOF/SHA、预登记原文和 296 AST 均核验。这个数目不属于科学资格、数学数值试验或性能测量。

父版 639 payload 全部保留：624 件同字，15 件变化，22 件新增。15 个 active Python 中仅 sw_contract、sw_proposal、sw_accept、sw_trial 四件变化；其余 11 active 与所有 dependencies 原字不变。四个 contract 字符串 PROFILE/KEY/PROPOSAL/SEMANTICS 以外，contract AST 全同，所以 STEP、列顺序、same_point/provider、费用相关引用、所有 caps 和 trial_counts 未变。

完整 exact patch 共 783 行，已逐段阅读全文。所有变更前后原字、父 MF、新 MF、固定计数与原件保存于本 peer；没有覆盖作者包或旧臂。

## 3. 完整五列来源与唯一 J 方向

sw_proposal.propose 仍验证共享 W 原字、(768,d) 形状、1≤d≤2048、五列集合和同点 run_identity。原 aggregate_column 被固定调用五次，每次消费相同点的两个真实 R。原返回已含 context posterior，代码没有额外除二。

完整五列都必须存在且来源/有限词合法；缺一个 H 列不能补零。这个要求是完整来源与诊断义务，不是按 H 的质量符号选择方向。只有 original_columns[0] 在明确 R.COLUMNS[0]=='J' 后交给原同字 proxy_column。其他四列不进入方向组合、proxy、Gram、QP 或步长选择。

源码不再导入 bounded_rational.Work 或 quality_routes.j_priority；AST 上只有一个 proxy_column 调用点和一个 exact_actual_slopes 调用点，后者仍核五列。不存在隐藏的 Gram/QP 分支。保留原 word_direction 全模块，不代表执行它的未调用入口。

对于非零有限原 F64 列，k=ceil(log2 max|g|)，p=round_even(g·2^(20−k))。整数实现不构造可能上溢/下溢的浮点缩放常数。每个 p 与 g 同号或为零，且最大幅度坐标的缩放幅度在 (2^19,2^20] 内（边界允许恰为 2^19 的宽式），所以至少一个 p 非零，精确词实数 g·(p/2^20)>0。这只证明给定条件列的理想 proxy 方向性质。

原 i32 在本域可精确转 F64，除以 2^20 后方向仍是有限 dyadic。common=max(1,maxabs direction) 应恰为 1；代码在完整 direction 返回保存后显式核 common==1 和 finite，不偷偷进行新的归一或缩步搜索。

## 4. 实际 F32 落点与零进展保留

唯一候选沿原顺序计算 F64(W_before)+STEP·direction，再转换 F32。STEP=1/16 不变。完整 direction、trial64、trial32 原字在后续检查前分别保留；非有限转换会真实拒绝，不用截断或替换词恢复成功。

原 exact_actual_slopes 完全未改：有限 F64 解释为整数×2^-1074，F32 位移为整数×2^-149，五列点积的公共分母为 2^1223。4096 坐标块、全部分子/累计量、4096-bit 拒绝与真实 durable ACK 门保留。没有通过 JavaScript Number 传回这些整数。

新的过滤只读取 word_change 和 exact_original_word_slopes[0]>0。原返回中的 J_strict_H_weak 保留为诊断，没有再用于 candidate 条件。实际 F32 不变、仅零号改变或精确 J 点积不正都不能借理想 proxy 上升绕过实际门。

零 J 分支保留旧 W、原完整列/代理返回，并输出 HOLD_ZERO_CONDITIONAL_J；不声称全局驻点。其他失败分支保留原实际候选词，状态为 NO_WORD_CHANGE 或 HOLD_CONDITIONAL_J_WORD_SLOPE。没有第二步、第二方向、改精度或重新提案。

这些条件伴随把当次硬终端词视为固定。它们不是 changing-generator 硬 argmax/codec 梯度，也不提供统一实数或 IEEE 图导数。即便精确词点积为正，完整新硬 J 仍可能不增加，必须保留实际负结果。

## 5. 已核接线：提案、缓存投影、新图、采用

重读了原 sw_project 完整入口。它只在 proposed.status=='CANDIDATE' 时调用 project_pair，产生八次新的 Linear、八次 pool 和两份新缓存票据。HOLD/no-change 时不执行这些投影。旧 F 的 H/mask 可按固定 tower 来源复用，但旧 F ticket 不能被改称新 W 的票据。

sw_project 只写候选 W 文件、完整提案、实际投影票据和 project RESULT，不调度 trial。trial 必须在另一正常进程、完整 project 来源获根准入后单独发起。其输入检查仍要求 actual project schema/source/run/point、8+8 调用、完整新 W SHA 和两张同一候选 stage 的票据。

完整 sw_trial 已读；除 selected_W 条件外，全部前向、费用、目标和关闭代码与父版原字相同。新 embedding 同时进入 fusion 和 initial-state 两路；fixed_old23/kernel/11 owners、旧观察与费用逐行核同。重新生成两行和所有 child，不复用旧 payoff、live graph 或 native context。

18 bundles/72 payload 先 emit、seal 和完整回读，再读取三份既有曝光导出，做真实四硬评分和原 gc_objective。节点状态变化触发原 ψ 重新计算；固定偏好权重没有被误说成固定每节点 ρ/κ/A 值。J 保持实际 runtime raw-log 递归定义，四 H 保持 normalized gross 定义。

sw_accept.compare 仍要求两端五个完整 finite F64，以 Fraction 精确比较返回词差；新 passed 只为 deltas[0]>0。四个 H 的原词和精确差、四个非降布尔仍完整输出，并明确 quality_floor_enforced_by_this_profile=False。

新 accepted_by_this_profile 与 decision 一致。sw_trial 的 selected_W 只读这个同一布尔，已消除“比较器接受但选择器仍应用旧四 H 门”的接口风险。唯一 trial delta 已独立精确字符串验证，其他行完全相同。

终点 J 相等或下降都 HOLD；只有比较通过保存选择身份。任何比较结果均不写入 installed model、不覆盖 checkpoint、不自动部署、不进入下一次更新。下一次训练若改变 W，必须重新取得新同点来源，不能复用本次旧 cotangent 充当新梯度。

## 6. 保存、资源与关闭

proposal 的真实局部新增 capture 上界是 B+9，B=ceil(N/4096)≤384，故最多393；五次 aggregate 自身和来源/环境/cached projection 记录在原完整链中另计，不能从总调用账本删除。零 J 分支只需较少记录，不增加探索矩阵。

一列 proxy 两遍扫描最多 2N=3,145,728 个词；五列实际位移点积最多 5N=7,864,320 个整数乘积；0 Gram、0 QP。单 proxy raw 最多 6,291,456 B。source 固定 counts 与这一路径一致，未调用这些函数来得到数值。

原更宽方向记录硬门896、单标量记录1MiB、exact metadata32MiB和整图16384 capture 门未改。没有因本次少算 Gram 就放宽保全。所有实际耗时/峰值须由未来 normal、PROCESS 和完整返回报告，不从旧算法的预算推断成功。

原不可延长关闭机制由 run_once 保留并重读：work 到期先设置 expired、武装 min(entry+absolute,close_time+closing_wall) 的不可捕获硬截止，再抛异常；重复 close 不延长。来源后验、客户端关闭、Store/readback、归档、receipt 和 stdout 均受同一截止，最终 os._exit。硬截止/CPU/OOM/存储异常只保证此前 durable prefix，不承诺补出完整成功 ZIP。

原 project 16GiB AS、2400+600/3000 秒；trial 3GiB、3600+900/4500 秒，normal分别3300/4800，CPU2700/3000与4200/4500，raw/evidence/archive/free-disk=23/24/25/64GiB。新模板保持所有数值和解释器；只改新 namespace/profile，实际输入与 source/root-review 空位仍须根填写。

## 7. C01 文案限定和三臂比较

RESOURCE_BOUNDS_ZH.md 是父版逐字历史文件，内含五 proxy/15N Gram/16-face QP，以及“新增词资格/改key”的旧描述。保守工作量/内存上界仍可覆盖较小当前方向，但它不是当前要执行的矩阵。新 PROTOCOL、metadata/FIXED_COUNTS、metadata/RESOURCES 和源码均明确不重跑旧词资格。应以独立 corrigendum 标注，不能改原718f80源或用旧文字新增一次资格。

第三臂与 equal-five/J-priority 的规范约束不同；通过它只表示 J-only 目标在本次已实现返回词上提高。若交付规范要求四质量地板，仍需原 floor 臂或新的明确约束方案。此臂本身允许 H 下降，必须如实报告，不以 J 改善替代逐模态合格。

三臂应从相同 baseline W/同点出发；已发生成本的两 F/十 R 分开披露，不计为免费也不冒称每臂重新执行。各臂实际 projection、新图、保存和审核成本各自报告。旧两臂候选源码、门和历史结果不改。

只有两条已曝光开发输入，不是 untouched cohort 或自然四模态泛化。一次 proposal 的接受不证明全局最优、迭代收敛、完整 encoder/foundation 训练或统一硬质量梯度。

## 8. 复核范围与执行交接

完整语义读：新 THEORY/PROTOCOL/INTERFACE/ROOT_USAGE/V5_ADAPTATION、全部783行差分、四个变化 Py、sw_project/run_once、原词核与刚完成的父 V5 接线审阅。其余继承代码以完整原字关系承接原 peer；不把662 ZIP成员身份核验称为本次每行数学重审。

可执行入口仍是 source/run_once.py --stage project|trial --root --source-sha --binding --binding-sha --output。新 key 为 ndu-shared-projection-ndu-only-29c21622-v1，两个 stage 后缀 project/trial。根需要已完成的 same_point58b6、十个真实 R、实际资源和 exact same-key 对账；模板中的 null/false 不是批准。源码通过不会自动把 point/R 或任一新端点状态写为实际成功。

METADATA_RESULT、ARCHIVE_INVENTORY、INPUT_IDENTITIES、唯一元数据程序及其原 outcome 均在本 peer。原科学源码/旧臂/中央 ledger 未改；本片科学运行、H、ref 写入均为零。

