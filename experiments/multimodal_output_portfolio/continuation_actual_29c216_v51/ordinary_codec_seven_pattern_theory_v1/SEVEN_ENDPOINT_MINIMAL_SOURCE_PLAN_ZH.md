# 后继七模式普通 B：最小源码增量与确切调用计划

本文件是独立新profile的源码计划，不是已实现/已安装/已执行的科学入口。冻结 e032 保持不变，先由root完成其原零头与A候选实际验收。七模式数学依据及原词余量见同包 THEOREM_AND_SOURCE_REVIEW_ZH.md；本轮新增模型、codec、target、native、N2、J值调用均为0。

## 1. 七端点的顺序与意义

采用一次真实原N2生成，两行共18个节点，保留同一base/owner/W/critic/kernel、F输入、原target与fee。固定执行顺序建议为：

1. `pattern6_zero`：真正原全零owner，保留原72payload与五J/H词的逐字baseline门。
2. `pattern0_A`：原A真实候选完整owner，即105为−1/16、97为+1/16，其余0。它仍独立保留原A proposal门和原B两端点比较。
3. `pattern1`…`pattern5`：同包七见证表中的中间五个dyadic代表；仅构造新共享输出head，不更新原模型或重生成base。

两极用原零头和原A候选取代同模式的辅助dyadic见证，不增加第8个端点。原A gate只属于其实际候选，不能用它替五个新代表宣布A改善。新profile另报告七个普通paid J词及全盒最佳模式；原A→B双门、baseline、H、Stop和外部adoption仍分栏。平局可固定选最早端点；对零头严格改善才可给普通J improvement=true，外部采纳仍false。

## 2. 必须修改的最小源面

| 新profile模块 | 具体变更 | 必须保留 |
|---|---|---|
| 新contract | 独立KEY/ROOT/source，固定7个endpoint、完整计数和有限资源 | 旧e032常量/normal不改 |
| 新plan/owner表 | 固定6组原词、余量、7模式和7 owner；每个owner都由原词/精确dyadic可核 | 固定CONTROL/原A候选pin，禁止运行时搜索target选代表 |
| hq_live后继 | 一次generate_row两行；循环7头，收齐7原paidJ/H返回与全局有限比较 | 原head、ordinary codec、gc_objective、fees数学原字 |
| hq_live_codec后继 | endpoint allowlist改新固定7；可继续逐字原head/score/provider算法 | 每端点18 bundles/72payload，原typed/alias与费用门 |
| hq_live_targets后继 | `len(attempts)>=2`、顺序expected、最终returns=2均显式改7 | 旧3export仅首release完整读一次；每次新generation seal先行；target digest不变 |
| loader/runner | 三处client终态18commands/16contexts改58/56；新schema/root/key | 原来源/环境/二F/W/checkpoint、source before/after和失败保全 |
| saved reader | 7端点逐头原词加法/舍入、完整72payload/硬值/native/CE/排序，核七模式覆盖与真正baseline | 不只消费报告best字段；不重跑codec/native/oracle |
| metadata/install | 独立manifest、7 owner表、source/normal、全资源字段和新idempotency键 | create-only、旧失败不重分类、全部actual null直到root执行 |

不能只改ENDPOINTS常量：Targets两次门、run/load/runner三处client终态、reader、资源与结果schema均有原两端点假设。原五个目标/η/ψ/事件law/费用位置不改变。Stop随每个新头重算。

## 3. 独立按原调用链核出的计数

以下为成功正常路径的结构计数，非时间保证。`DERIVE_PLANNED_COUNTS.py` 仅AST读取旧COUNTS并作整数代数，没有import执行原模块。

| 项目 | 固定部分 | 每端点 | 七端点合计 |
|---|---:|---:|---:|
| 原N2生成 | 1 | 0 | 1 |
| 原两row/root/initial | 2 | 0 | 2 |
| 原common actuator | 8 | 0 | 8 |
| active child/candidate | 16 | 0 | 16 |
| 物理ticks | 256 | 0 | 256 |
| 原head readout pairs | 18 | 0 | 18 |
| hard bundle / hard reward / 新head返回 | 0 | 各18 | 各126 |
| serialize/payload | 0 | 72 | 504 |
| decode（含公共observed准入） | 8 | 144 | 1016 |
| visible check | 0 | 144 | 1008 |
| compose | 0 | 18 | 126 |
| terminal provider | 0 | 18 | 126 |
| CE | 0 | 47 | 329 |
| raw与zero返回 | 0 | 94 | 658 |
| event log rows | 0 | 8 | 56 |
| LINEARIZE / context | 0 | 8 | 56 |
| HELLO/QUIT | 各1 | 0 | 合计2 |
| native commands | 2 | 8 | 58 |
| native callbacks | 7 | 32 | 231 |
| VJP和各pullback | 0 | 0 | 0 |
| endpoint target release | 0 | 1 | 7 |
| 旧export body reads | 3 | 0 | 3 |

native回调不是猜测比例：NativeClient启动request/returned共2，HELLO wire request/returned共2；每个C0由adapter scalar request、LINEARIZE wire request/returned、scalar returned共4；56个为224；QUIT2、worker terminal1，合计231。额外stderr/failure callback不能在成功计数中静默删去；原fixed count与失败保全保持。

每端点47CE为：两行各1个J action；四H每行4event+1action，共40；最后5个context，共47。每个CE原源码保留raw与zero两次调用，即94返回。所有七端点都是原paid J，不能用A law的299记录替代。

codec每端点完整ledger为396行：18compose+18reward+72serialize+144decode+144visible。每行完整request/return两个ACK，七端点为2772行、5544个primitive ACK；初始公共输入8decode另记，不乘7。

## 4. 完整retention的确切可数部分与剩余限额

按现有成功路径逐C.keep/C.call计数，每增加一个端点增加1224个语义snapshot/ACK：

| 保存类别 | 每端点 |
|---|---:|
| head+emit：18head、234primitive×2、18bundle、3seal/ledger/readback摘要 | 507 |
| target request/return，首个export loader另列一次固定成本 | 2 |
| reward：162primitive×2、18bound reward、1完整ledger | 343 |
| 18terminal的request/provider join/return | 54 |
| 8native的gc request/return加4callback | 48 |
| 8 event-log request/return | 16 |
| 47CE的raw/zero request/return+cell摘要 | 235 |
| 两行五列局部摘要 | 10 |
| context-log request/return | 2 |
| 五完整列摘要 | 5 |
| 完整graph index | 1 |
| 完整endpoint摘要 | 1 |
| 合计 | 1224 |

七端点循环相对原两端点增加6120个语义ACK；初始source/checkpoint/F/N2与首次target loader固定部分不乘7。若新plan另留K个固定审计snapshot，则完整关系为 `E7=E2+6120+K`。K必须由最终新源码固定，不能用未执行的估算填actual。完整CAS去重/graph parts/ZIP成员和字节依赖实际返回，当前仍null；逻辑ACK不等于归档member数。

目标释放前共有7次完整前缀typed readback；最后Store.close再完整读一次，共8次。原readback_all读取累积全部entries，不是7次互不重叠的端点读取。每条entry仍有保存前比较及独立ACK，不能因最终全读回删去任何前置门。

原MAX_ENTRIES=16384。沿原Store方案前，须以原B真实INDEX或完整静态上界核 `E2+6120+K≤16384`；不能只因native数小就称归档/时间安全。原单graph shape/part/dense/stencil、单文件、总raw/evidence/archive/free-space等门全部保留；若不能容纳，须另版显式设计完整分页/独立namespace并复审，不能截断或自动扩大。

原native单命令5秒、累计IO60秒、CPU20/25和AS128MiB也不能从“58命令”自动推导通过。原host3600work/900close/4500total/4800normal、3GiB AS、64GiB free-space只是现有有限合同；新profile最终资源须单独审阅，本文不称其足够、不延长、更不启动。

## 5. 独立消费者应给出的结论

来源完整且七端点均正常完成时，消费者核原base rows、18×94原词、七owner、七72payload、原target release、56context关闭、329CE及最终7×5词。比较七个J词用精确二进制Fraction，不设容差；保留各H与每个Stop重算值。任何端点失败保留全部前缀，不能把剩余成功模式称为全盒最大。

消费者另外核六组原词/排除/分离余量与七模式全覆盖；既不只信“global=true”报告，也不以数学预测替代真正输出。结论仅限本次固定机器目标/开发输入/94偏置盒。当前整个后继仍为source plan，normal、installer、actual、最优模式、paid J与adoption均未补填。
