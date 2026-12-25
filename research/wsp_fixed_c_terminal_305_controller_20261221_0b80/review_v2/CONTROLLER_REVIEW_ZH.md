# 固定 C 路径的解析终点风险控制：实际 305 例控制器审阅稿 v2

状态：源码冻结待主审。此包没有执行实际图、Actor、LP、DP、云 plan 或 execute。此前的 40 项合成资格已经独立完成；本稿不把合成结果当作真实任务改善。

## 科学问题与固定规则

保留已保存 joint-C 的信息收集动作、停止时刻、提交方向与全部形式零概率分支。只在 C 原提交终点决定“原方向提交”或 STOP，原 STOP 永远不变。每个终点控制单元是 (state_index, canonical cumulative fee)；即使同 state 由不同费用路径抵达，也不能合并费用。原 C 的 own 到达质量为零的终点一律 STOP，随后 independent law 正质量也不能重新开放该单元。

构造仅用固定 own 图、原 C 动作、E6/R3 own 完整支付分布。风险预算是 E6/R3 own CVaR95 的较小值；不因不可行修改预算。α=19/20，额外控制价格设为 0，仅报告含任务路径费用的毛任务支付。实际控制成本、随机抽签成本与生产 NDU 的价格/风险系数没有注册，不能写成生产 NDU 通过。

每个 η 属于全部形式终点损失的固定并集。给定 own 质量 μ、累计费用 f、原方向正确概率 q，保留提交概率 x：

- STOP 支付 −f；原提交的二元兑现支付为 1−f 和 −1−f。
- R0=−Σμf，a=μ(2q−1)；只启用 own 正质量且可提交的单元，并检查 q≥1/2。
- H0=Σμ(f−η)+。
- d=μ[q(f−1−η)+ +(1−q)(f+1−η)+ −(f−η)+]。
- B=(1−α)(cap−η)−H0；解 max R0+a·x，d·x≤B，0≤x≤1。
- 负 d 先取 1，零 d 且正 a 取 1，正 d 按 a/d 排序；固定单元顺序处理比例平局。至多一个分数坐标。
- 保存每个 η 的原始/对偶等值、互补约束、最小资源下界。完整 η 集全部不可行才报告 INFEASIBLE；资源耗尽只保留已核可行下界和原 C 毛收益上界。
- 精确家族最小 CVaR 是 minη η+[H0+Σmin(0,d)]/(1−α)，仅完整枚举时成立。

复用已通过独立穷举/根部混合对照的三个数学核，原字保持：terminal_box 47cce470…；fixed_path 525f6916…；path_reference 0f353f4e…。

## 输入、顺序与评价

固定 305 例是 177+64+64，全部已经曝光。本轮没有新世界、新随机种子或新 Actor。元数据原字 SHA 为 5a776c0c1b7f0d168ac1d18f8bc87c324ba07eab2c2cabfca25f8d9be139550c。

prepare_batches 只读取归档容器和元数据，将原 gzip/参数字节按 pin 复制，绝不解开内部科学 JSON。构造 20 批，每批按原轴最多 16 例，最后一批 1 例。候选阶段严格 8 类输入；审计阶段严格 9 类原输入。角色清单在 controller_common 与 stage_science 中逐项固定。

每个构造 child 输出全批闭合结果轴，包括不可行、资源未完成和明确失败。全部 20 个正式 child 必须由原官方回执证明 succeeded、exit 0、process group stopped、全部输入前后不变，才能封存 GLOBAL_SEAL。UNKNOWN、缺失回执、provider failed/timed_out/cancelled 或缺失工件均阻断释放；不手写终态，也不以新请求补跑原科学阶段。

数学 INFEASIBLE/INCOMPLETE 或逐例明确失败可以被保存进完整轴，但绝不被当作模型资格通过。全部 305 候选字节与控制概率先封存，才允许打包/打开 independent 评价数据。审计 child 在打开 PAYLOAD 前核对本批所有候选压缩及展开字节身份，只保存压缩字节，随后逐例解析，避免同时驻留 16 份大 JSON。

评价用独立显式历史枚举，与主端堆合并 forward 交叉核验。两 law 必须拥有相同的 C 选中边 child/fee 原字结构和全部终点单元。own-zero 默认规则不由 independent 质量重定义。真实收费使用各路径 canonical Fraction 累计；同时保留 Owner charges 与存储 edge fee 差的残差。调用次数是期望决策次数，不是实际秒数。

原 C_GRAPH_IDENTITY 的实际 producer 为 ROG /tmp/wsp0b80-six-arm-rog-v1/evaluate.py，SHA 07ac1c04718b0c4fca7eda23dd7c4d34891b1b163103a6ebb0d36787e2ff7d97。字段 equal、candidate_raw、evaluation_raw、scope 逐项绑定。旧 C_FULL_BELLMAN_WITNESS 只证明 legacy terminal-word 图的已保存最大值；本轮不新增 maxDP，不声称 canonical binary-payoff 语义也已重求最优。

主门固定为全部 305 构造 OPTIMAL、全部审计完成、逐根双 law 相对 E6/R3 均值不降且 CVaR95 不恶化，另 IID/OOD 的均值改善均严格为正。每根和分组同时报告相对 C 的代价、变更命中质量、终点控制调用、分数控制抽签次数及 break-even。缺失/失败病例保留总分母，条件均值明确标注仅可行候选分母。这个逐根研究门不等于用户全部 NDU 定义，也不代替全状态约束。

## 新控制容量与旧 UNKNOWN 的隔离

新策略是终点单元保留概率表，至多一个 own 分数控制；它不是原 4×49=196 个权重的等价重参数化，也不保持原输出头的 STOP 支持限制。它保留 C 的新增规划容量，仅检验固定 C 信息路径上的风险控制子问题。

旧请求 wsp0b80-risk-support-preflight-305-tomas-v1，job 952a45d1-418c-466a-a8ae-fbf79072039e，仍 UNKNOWN。本稿不执行它、不更改账户/registry/ledger/安装源、不释放其资源，也不把它保留的容量列入本轮预算。新入口明确拒绝该 task/job ID。新资源身份必须由主审批准的正式 provider 流程确定，不能借用未知 runtime。

旧事件拟枚举完整 DAG 的 all-action 费用状态与 η 支撑；本事件只走已保存 C 的一条决策规则形式支撑，≤121 前缀、≤27 终点历史、≤81 η，不扩展未选动作。即使本事件完成，也不会把旧全 DAG preflight 标为闭合。

## 资源和失败口径

40 个 Colab child 只是提议上限：20 构造+20 审计，必须按正式接口顺序计划/派发。源码没有 provider execute 调用；任何 UNKNOWN 立即停止后续派发。主审前仍是 0 个实际任务。

正式 unchanged private CPU profile 为 45/46 CPU 秒、60 wall 秒、1 GiB AS、单 affinity、nice≥15、nofile64、单文件4 MiB。每批私有输入≤16文件、各≤4 MiB、总≤8 MiB，owner private。源码和资源回执绑定同一个 child PID 与 code SHA，不修改宿主 kernel 限额。

child 在 CPU 40 秒/内层 wall 50 秒停工作，留结果写出余量。结果 ZIP≤3.5 MiB；其中1.25 MiB预留给总报告及管理失败记录，管理失败池256 KiB，科学案例池2.25 MiB；每例展开 JSON≤8 MiB。输出超帽保存 FAILED_OUTPUT_CAP；若正式进程无法完成，阻断全局 seal。不能假称复杂 Fraction 结果在所有资源上必可写出。

40 个 child 的申报软 CPU 上限1800秒、硬上限1840秒、child wall 上限合计2400秒；不把它们叫实际耗时，不包括路由、上传、下载、控制器。保存 child 写出后的 stdout CPU/wall、全正式状态开始/结束时间及所有原始记录；它们仍不是最终进程 CPU 的精确计费凭证，且没有外部货币价格。

四个元数据控制器调用（prepare construct、seal、prepare audit、aggregate）各由独立 wrapper 限制60/61 CPU、90外部wall、1GiB AS、nice15/单核、128MiB文件帽。wrapper 从不运行 provider plan/execute；打包阶段自己的累计输出≤128MiB，所有私有单文件仍须官方4MiB。完整准备失败保留，不重写已冻结批次。

### 静态峰值修正

此前资源说明的“5000 个 Fraction / 6B+8 中间位数”只是草算；逐行入口分析后，本稿明确改用更保守估计：

- B=16384 位是每个被接受的 Fraction 分子/分母帽。一个缓存 occupancy 解析临时可含最多5461项，故不能继续用5000作全入口统一估计。
- 缓存解析阶段最多5461个occupancy，加≤972个六份PMF键/值及已恢复终点结构；完整η核验阶段≤81×36个witness Fraction，加缓存和路径结构。9000个同时驻留 bounded Fraction 是保守工程估计，裸位载荷约36.9MB，仍不是 Python RSS 上界。
- 独立 verify_eta 的展开 hinge 表达式可能在检查间发生多次乘加，使用12B+64的保守中间位数估计；不会沿用6B+8为已证机器内存界。
- 原始 JSON 容器、字符串、索引和 Python 对象开销另计。实际1GiB AS才是硬保护，超过即保留失败，不降低精度、不裁剪分数。
- LP核受81×27的一约束排序/核验和121前缀支撑限制；另有最多6份n≤5461的缓存occupancy解析。各类请求/完成计数分开记录，没有全 DAG 动作优化循环。

## 本地离线后的源码身份

workspace 的未冻结 v1 控制器稿没有被冒称为恢复到相同原字。三个已发表数学核由 Git f280da73… 的精确内容恢复；正式 private helper c0b0e80… 原样只读复制。新控制器实现位于独立 v2 目录；早期 mutable v2 的替换前字节保留在 draft_history。

首次 ROG /tmp 源码复制明确在 mkdir 前 ENOSPC（free inode=0）退出，job 1a29af3ee12-d253-684f，无算法导入和实际图读取。后续只读 statvfs 后转到独立 home 目录，没有删除别人的文件。大于64KiB的一次源码传输被 H schema 拒绝，发生在 dispatch 前，随后仅将源码拆分传送；没有重跑科学事件。

SOURCE_MANIFEST_FROZEN、CODE.zip、固定 entry 和本协议共同交主审。新科学派发须在主审明确批准、正式账户/runtime 身份与输入包全部核对之后进行。
