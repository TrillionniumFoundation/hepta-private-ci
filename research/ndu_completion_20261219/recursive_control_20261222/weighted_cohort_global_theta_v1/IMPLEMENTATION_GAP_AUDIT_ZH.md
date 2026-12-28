# random-Done V2 → continuous pullback：源级接合审计与最小下一增量

状态：source-only。没有修改75b、492e、当前52/38/47或ordinary refs；没有H/编译/参考/模型入口。
本稿与 WEIGHTED_COHORT_GLOBAL_THETA_ZH.md 配套。所有源码事实限 SOURCE_INPUTS.json 的逐字冻结版本；不把后续可能出现的新main当作已读。

## 1. 结论及准确基线

可先实现“固定unit-weight、固定公共分组/程序的cohort连续坐标pullback”。不能直接把V2 progress转换为原GraphProgress；不能据这一步宣称共同θ模型训练已接通。

| 输入 | 精确来源 | 本轮用途 |
|---|---|---|
| random-Done V2 | blob75b530a8b420984c642fe59d1308f83e58520e36；462290B；SHA256 c5af30c524985c86a949eaba6d2f203641f7536ea4fefd7db2e2702d2dc1e9df | 同源age/Done/terminal私有primal及费用位置 |
| continuous graph pullback | blob492e1c29068e214c251939afa4f0b7a6d05ea1d5；617683B；SHA256 3e7600cfdbafb1e56379e0c47ab0f63a90d71d32fc18f02dc0bd390b2faa4240 | 私有episode、连续Q32 cotangent、同account及严格策略语义 |

两父包在所读版本均标source-only。本轮阅读不增加其normal-test资格；75b的27、492e的7 authored tests均未由我执行。

## 2. 已存在的真实接缝

### 2.1 V2是保全了算序的cohort primal

cohort_valuation_solve_v2.rs只有三个阶段：terminals → done_values → waiting_values。

- terminal调用原 riccati_terminal_assessment_v1；gross与累计C在这里唯一相减，private outcome只作原source join。
- Done按原partition的完整public key成员求和，再调用 transport_counted_sums_v2 执行各自post段。
- waiting按reverse age遍历，先组合Still/Done的count×continuation，再作当前恰一tick运输；分支cost/clock各自保留，不伪造共同fee。
- numerical返回先存arithmetic/net，再checkpoint，最后complete；失败前缀与真实已发生工作保留。

CohortValuationProgressV2保存program/assessment原序、row→program索引、terminal rows、Done rows、age rows以及原mean/Q48 exp/值区间。
CohortValuationReceiptV2没有公共构造器，且明确synthetic=true、DENY_ALL。
EpisodeCohortV2持有同一个私有EpisodeCounter和state.valuation；operation在进入meter前设in_flight，正常Err拒绝account，unwind保留poison。

因此下一credit入口可以就地读取原primal，而不重新运行terminal、exp40、flow或模型。

### 2.2 492e是另一种私有primal的反向遍历

EpisodeRiccatiGraphV1::continuous_value_pullback只读取自身completed progress及原counter，不能用外部公开报表启动。
它核原graph digest、严格selected row、continuations与原atom count/source身份，再累加所有incoming λ。
概率cotangent按原count/total保留，没有把largest-remainder ProbabilityQ32当精确law，也没有提供该law对模型参数的Jacobian。
它的strict gap是固定有限图/菜单的坐标局部结论，不证明任意共享actor可逐节点pasting。

V2只执行已冻结post program，本小增量没有优化器：不需要额外“选赢家”，更不能让hidden row选择不同program。
若未来把V2做成menus，则须另接同一公共key的菜单、严格winner、共享θ可实现性及模型状态版本。

### 2.3 纯数值helper当前尚不能从cohort直接调用

492e把 riccati_credit_bounds.rs 放在 graph episode的credit子模块内，函数为pub(super)，Interval/Error也别名到graph-credit类型。
它提供 derivatives(mean,Elo,Ehi)、signed outward product/add、非负cotangent乘精确count/total。
不存在一个已经可调用的cohort公共API。不能靠伪造GraphProgress或放开counter/private receipt来“复用”。

最小可审修改有两种明确实现形态，最终选定一种再冻结：

1. 将纯interval结构/算术机械抽成crate-private common module，graph和cohort各自映射错误；原算式、域门和幅度门不变。
2. 在原credit/episode内部增加窄纯函数wrapper，暴露的只是已验证数值输入和无authority的区间返回；cohort保持自己的私有primal接受器。

共同要求是不得暴露mutable progress、source准入或可重置counter。这里不提交其中任何未审的Rust修改。

## 3. 建议的第一代码增量

### 3.1 拥有者、输入及输出

建议方法名是设计占位而非已编译API：

`EpisodeCohortV2::continuous_coordinate_pullback(&mut self, output: &mut CohortContinuousCreditProgressV1)`

只接受此episode内部已完整成功的valuation，拒绝外部报表/clone后的detached receipt。输出私有字段、non-Clone、只能fresh默认构造；started/completed/first_error分明。

输出绑定至少包括source digest、assessment binding、frozen policy、units/profile、原primal完成摘要；不要只依一个“complete=true”布尔。
数据行包含原row/evidence/program/age定位、原输入区间与局部A/B、传播前后λ、terminal gross/net/cost坐标、初始C和各公共Done fee的聚合cotangent、age/post logE坐标。
全部坐标标成“smooth Riccati extension / fixed unit mass / fixed public partition”，authority仍DENY_ALL；不返回模型梯度、可采纳策略或新自然资格。

### 3.2 确定遍历与保留次序

1. 同一operation进入，先原counter检查/收费；确认source、partitions和valuation receipt完整，所有count/成员关系、public key、terminal/post/wait arithmetic原件相接。
2. 在分配前核现有reference cap并预费。用原age（保存为reverse order）建立bounded索引；不扫描模型或重新拟合。
3. λ_age0=1，从age0向后；每个waiting row用其原mean/Q48 exp得到A/B。当前logE贡献λB；每条原edge传播λA×count/mass。
4. Still贡献只能进入原age+1。Done贡献只能进入原program；如允许公共DAG复用，累加所有incoming，不覆盖。
5. 各Done row用自己的post原mean/exp再计算A/B；对其每条原terminal传播λ_done A/count。绑定同source membership，禁止按“相同gross”合并。
6. gross系数=terminal系数，累计cost系数取负。初始C0聚合全部行；c_b聚合同一个公共Done组。它们只是同terminal-net表达式的共享坐标，不在root再扣一次费用。
7. 每次可能失败的数值调用前存attempt输入并预费，返回后立即存完整区间/来源，再checkpoint；只有全部完成才写credit receipt。
8. 任意正常Err、account拒绝或catch后的unwind都保持原valuation与credit前缀、吸收首错，禁止重启或以部分输出当完整梯度。

不新增external callback即可完成这条坐标路径。若未来需要模型VJP callback，须另有panic前保留frame和same-counter前后checkpoint；不能在本小增量中暗加。

### 3.3 资源和数值门的实际边界

设N为原行数，G为Done public programs，K为非空ages，A为age edges总数。
第一遍反向只需K+G次局部derivatives、A次edge传播、N次terminal分配和有限聚合。用原membership遍历，避免每个program再扫全N。
这里没有新exp/flow/teacher调用；原forward消耗仍然保留，不被“复用收据”冲销。

每个分配、复制、数值row和最终receipt必须沿同一个 &mut dyn WorkMeter 预收费。
费率/最坏工作公式需在真实下一源码freeze中写明并与已有episode余额相接；本稿不虚构200m一定够用。
N≤16384、G≤1024、retained references≤262144等原帽均不提高；新增retention亦计入，不用另一个counter绕过。
Q32 cotangent原幅度门 |raw|≤2^48保持；sum/product/比例缩放均向外，越界拒绝而非saturate。

## 4. 从坐标pullback到真正weighted law仍缺什么

现75b的sample_count来自原unit行；492e的精确概率也是count/total。旧joint_world_model.rs只按(state_id,action_id)存离散计数原子，source注释明确没有duration/reset字段；不存在对θ的概率score接口。
因此不得把“输出了dJ/dp”解释为已经能更新这个离散fit器，更不能把largest-remainder概率或source/evidence哈希当可微参数。

建议第二个独立profile才引入weighted cohort：

- 一份完整joint source，一行一个正有理质量w_i，精确绑定原sample/evidence；所有age/Done质量由这一表导出，不接受独立age权重。
- 冻结normalizer定义（raw w时M0=Σw_i也随θ求导）与public partition规则，显式处理归一化导数；对任意方向核Σdp=0和每个age守恒。raw w与normalized p二选一，不重复normalizer项。
- 实际θ-law版本、参数点/方向/shape、联合概率或score来源、terminal与clock Jacobian均绑定同一个参数版本。元数据只能保存声明关系，不能把调用方自填digest当真实模型导数的证明。
- 数值实现需受限rational分子/分母位数、乘加溢出和正分母门；weight不转u32 count，零质量不填均匀概率。
- 后验更新对联合核分子和实际公共观测分母一并微分；跨source时先pool到同一公共history，再flow。hidden label不进入actor/menu/key。
- 扩支持、动态改变D/cost公开分区、clock越deadline或菜单变化都返回明确不同profile/边界状态，不把它们当固定树平滑调用。
- likelihood score和重参数化按实际kernel分工，禁止同一law贡献既在dp又在完整dq/score中重复求导。

未来weighted primal必须先独立正常门，之后才能有自己的adjoint资格。不能仅给旧unit primal附一个law-gradient数组就声称实现了目标J(w)。

## 5. 公共keys、共享θ与连续坐标的实际限制

CohortPublicDoneKeyV2含真实已公开的完成clock、累计cost、mark和public next-state。连续地改变其中数值可能改变分组或观察空间。
第一增量只声明固定partition的坐标延拓；它不承诺每个独立坐标方向都是可实现模型方向。
若同一个现有public cell内两行的cost变化不同，下一θ可能已经能公开区分它们；须重新冻结事件law/政策，而非继续使用旧key的梯度当完整导数。

跨source quotient还须同时保持完整公共信息、未来joint law与terminal assessment、预算/held preference/clock/reset/模型版本。
一时刻scalar value相同不够；邻域内的条件函数/Jacobian才允许共用反向节点。完整公共树展开是保守起点。
固定同θ策略的可评估性，不推出一个共享参数类能实现逐节点Bellman拼接；source-index和private outcome都不能成为额外actor输入。

严格winner只解决已声明有限图内的局部离散分支。连续分布下逐样本a.s. strict仍可能有移动selection边界；证明正文给出导数1而naive pathwise为0的公开阈值例。
scope字段必须写固定公共策略/结构，不得写“所有θ”或“全局最优梯度”。

## 6. 模型/encoder梯度尚未提供

本次读取的shared_encoder.rs只定义SharedEncoderDriver::encode和Q24输入/输出/feature身份。
没有训练tape、参数shape、浮点前量化坐标、JVP/VJP或回传梯度累计API。
同一实际θ怎样改变联合event law、terminal assessment与clock，需要模型侧真实接口；不能给这个encode trait加一个恒等或伪Jacobian冒充实现。

目前可输出的完整数学链是：
原公共primal → 连续坐标cotangent → 经准入的law/terminal/clock参数Jacobian → 同θ梯度。
第一箭头可据本稿做小增量；后两箭头依旧未实现。BSDE Z与driver covariance也不提供这些缺失Jacobian。

最终训练/采用还要单独处理模型版本、量化finite update、独立风险、公共信息不泄漏与原owner接纳。没有哪一条可由当前source-only数学推导自动批准。

## 7. 下一次实现的文件和门槛建议

建议把“数学规范”和“代码继任”分开，避免改尚未资格的父源码：

| 拟文件/改动 | 最小职责 | 不得引入 |
|---|---|---|
| cohort_coordinate_credit_v1.rs | private progress/error/无authority返回及owning episode方法 | detached report造权威、参数更新 |
| cohort_coordinate_credit_walk_v1.rs | 原age→Done→terminal反向与same-counter收费 | 重新fit/flow、hidden节点 |
| cohort_coordinate_credit_tests_v1.rs | 下份回归设计中的固定unit/资源/失败prefix案例 | 声称模型梯度或自然数据 |
| 纯bounds窄wrapper或机械共用模块 | 原Q32/Q48导数包围和精确count比例 | 改原Riccati公式/clip/门 |
| cohort_episode_v2 / error / lib薄注册 | 在同private state与operation中接方法 | 第二counter、V1 fee放松 |

真正编写时必须绑定当时已接受父源的准确pins，分别保留75b与492e lineage并核重叠文件差分；本稿不是当前52的可直接overlay包。
正常Rust gate前先核私有可见性、错误映射/Copy语义及借用布局；不能仅凭本数学审阅宣布编译通过。
先前27与7 authored tests应保留并真实运行于明确后继；本轮没有给其新结果。

本文提出的唯一新增执行边界仍是下一版普通Rust source/gate；没有新H/native/solver/encoder/teacher或独立数值参考请求。
