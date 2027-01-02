# 旧 Copy15→Copy5 证据与可复用的五到一增量

## 结论与范围

旧实现已经把完整十五计划中的 learned 五条、absent 五条同时严格支配到同前缀 copy 五条；它不要求 video loss≤1/32。因此本轮神经 image→copy 不应作为新的支配发现。当前应复用旧四 process、原目录、原价格及 native interval 管线，仅新增 copy 五个前缀之间的有条件归约。新五 process 草稿和 Decimal 九根报价不能替代已有真实区间资格。

本记录只读固定提交 3513db35a4f91abf17fc1883e82f6083d9768e73 的八个相关源文件；没有导入、catalog 执行、模型、native、逆根或 owner 操作。已完成实际运行总账、轨迹与新旧目录差分由根代理和仓库审计代理另行核对，不在这里重跑。

## 1. 旧证明已经完成的内容

旧 fixed_problem 严格要求原 nominal PaidQuery、FULL_LIMITS、post-admit operations=3、maximum operations=32、future targets 未暴露。六个 PROFILE binary64 words 精确绑定，作为实数为其有理值，且
\[
\delta=1,\quad \rho>\lambda\ge0,\quad \beta M\le1,\quad
R\le(\rho-\lambda)M,\qquad M=4 .
\]
概念系数 \(a=1+\operatorname{exactF64}(\rho)\)，不能换成字面量 F64(1.02)。原 native profile/interval 的正确性仍依赖其已绑定源码、二进制与原资格；本次没有重跑它。

设
\[
d=(1+\rho+\lambda)^{-1},\quad
K=(1+\rho-\lambda)^{-1},\quad S=10^{10}.
\]
旧 build_cover 重建完整十五计划、实际 storage/owner scope、配对 terminal ticks 与八槽 fee。已有严格根差下界：
\[
\gamma_{\rm learned}=(3924640d+1583680d^2)/S>0,
\]
\[
\gamma_{\rm absent}
=d^8(1/2+100000/S)-K^2\,131360/S>0.
\]
learned−copy 的八槽 fee 差为
[3924640,1583680,0,0,0,0,0,0]，终值逐 atom 不降低。
absent−copy 的终值逐 atom 精确加 1/2，fee 差为
[0,-131360,0,0,0,0,0,100000]。第二式已保留 slot 1 copy 增费与末槽省费的实际时间位置。

旧五条就是 copy+video 前缀0..4，并非五种新神经生成器。law 是同 capture 配对均匀经验支持：image 为冻结 image point，video 四个 loss 保留配对；随机性在最后 generation stage 才揭示。选定后无中途外部观测或 generated-prefix 后验更新。

copy_graph 支持1..5计划，每计划八个 action backup：前七个 singleton continuation，最后为终值 law。旧 pruned_graph 当前硬核五计划，并在第四 BIND 绑定完整 cover、storage scope/proof、catalog、source。一次 native 返回五个真实 interval；select_values 按最大下界选择，完整目录 regret 含单向终值量化修正1/S且必须≤1e−8。被删计划没有伪造 interval。

原 setup 只扣在共同外层 H 的参数前，full_setup_ndu_value=None；proof/validation host work 明确没有由原 tariff 定价，不是零成本。

## 2. 最小五到一数学合同

保留旧完整十五到五证明及其全部真实 scope/source/law 条件，再要求：

- 五个 copy plans 确为旧 cover 的完整保留集，copy_video4 可行。
- 每一个合法配对 video atom 满足 \(0\le e_{ij}\le1/32\)，不能只验均值。
- 所有实际八槽 fee 及逐槽 hybrid fee 在原不变域内；核 \(0<K\le1\)。
- 以下四个 margin 全部严格为正；否则统一保留原 copy 五条，不选择一个未经完整证明的子集。

对 \(k=0,1,2,3\)，
\[
\delta_k=31(4-k)/256,\qquad Y_{C_4}-Y_{C_k}\ge\delta_k.
\]
\(S\delta_k\) 为整数，故原向下取整不损这一下界。由旧实际计划定义
\[
b_{k,t}=\max\{fee_t(C_4)-fee_t(C_k),0\}/S.
\]
可机核、保留时间位置的充分界为
\[
m_k=\delta_k d^8-\sum_{t=0}^{7}K^{t+1}b_{k,t}>0. \tag{1}
\]
先把两路径的 fee 都设成 C4 的实际 fee。逐 atom 终值支配、Phi 单调与平移等变、H逆导数下界d，给根差至少 \(\delta_kd^8\)。再逐槽把另一条路径的 fee 改回 Ck；不利额外扣费最多经前面t+1个逆节点放大 \(K^{t+1}\)。hybrid fee 在原两份合法 fee 之间，故原不变域仍适用。两次比较得到(1)，不要求中间差值一直为正。

若选用已审统一 \(L=33/32\) 形式，另核 \(d\ge1/L,\ K\le1\)，则
\[
\widetilde m_k=\delta_k/L^8-\sum_t b_{k,t}>0
\]
也是充分门。两种门应预先选定，不能看结果再换；不把旧报告 margin 数值当 oracle，应从真实 fees/profile 重算。当前原 profile 同时满足这两个导数门。

设m4=0：每条copy k<4到C4的下界为mk；learned k为γlearned+mk；absent k为γabsent+mk。完整十四条 discarded→winner 关系必须逐键覆盖。该结论仅针对固定经验 law、指定物理目录与价格；不证明未知真实分布、神经质量或动态反馈增益。

## 3. 最小字段、回退与恢复

新增独立 prefix-cover schema，引用旧完整 cover digest、旧五个 copy key/plan digest、profile words、law generation、每 atom 支持条件、实际八槽 fee、四个精确 margin、source generation 与 scope。旧冻结 cover/结果原件保持不变。

- 通过时 evaluated keys 为 copy_video4；失败时为原 copy 五个 key，原顺序不变。
- 新版本按被认证的一个或五个真实计划编码，第四 BIND 同时绑定旧 cover 与 prefix cover，不能只给一个“通过”布尔量。
- 值对象分别保存完整15、基础保留5、实际评估1或5。保留真实 native interval/work、根选择和 regret 门；被删计划只给解析 gap。
- restore 从原子提交的原字节 witness/cover/scope 重建同一 key 集与 graph input，不重读新 bank 改历史 law。digest 本身不等于 owner 认证或持续 freshness。
- 完整 executable source 身份必须覆盖新增 gate、adapter、validator；不能复用旧 generation 充当新代码身份。
- prefix 失败统一退回已有五；旧完整 cover 失败则没有本版本的剪枝授权。

任意预算不是旧 Copy5 的已闭合能力。旧 fixed_problem 明确要求完整容量。预算不足时不能把本稿的局部 fallback 描述为已实现的任意预算全局求解；必须保留失败，或进入另一个已经认证的完整可行目录求解路径。扩预算时还需验证每个被删候选的可行替代、四轴/owner operations、storage 与 source/epoch 绑定。

正常退出再 restore 也不自动覆盖“owner 已 commit、local frontier 尚未更新”。后者的原子状态、receipt 重演及计费去重需要独立资格，不能由本门代替。

## 4. 费用、九根和数值资格边界

旧 setup 报价是
\[
c_{\rm setup}=1300000+\operatorname{native\_completed\_work}.
\]
一次 native invocation 不是一个 scalar inverse，也不等于283次 residual。旧八槽五计划图含40个 action backup，但其实际 work 遵循旧 interval/graph 的计费定义。

保留一条 copy 后，可以让原合格 native interval 后端处理一个真实图，按实际回执收费；不得预先标为“9根×283”。新 Decimal 提案的8个generation inverse+1个outer inverse、每根283 residual、base覆盖proof，属于另一份显式报价/数值合同，不能混入旧实际账或替代原interval资格。

同一个实际费用定义、同一generation value、同一outer H与合法域下，若已经证明净setup费用下降 \(\Delta c\ge0\)，理想净值才满足
\[
d\,\Delta c/S\le\Delta J\le K\,\Delta c/S.
\]
若将未定价host proof纳入总效用，必须先声明其价格并从节省中扣除。本式不声称硬件提速，也不把普通Decimal点值升级为严格区间。

## 5. 只读源身份

仓库 TrillionniumFoundation/hepta-private-ci，固定提交3513db35a4f91abf17fc1883e82f6083d9768e73。共同前缀为：

research/ndu_portfolio_continuation_20261229/shared_capture_copy5_completed_actual_v1/actual_originals/science_repo/research/ndu_portfolio_continuation_20261229/natural_inputs/

| 相对文件 | 已读 Git blob |
|---|---|
| shared_capture_copy_pruned_v1/pruned_contract.py | 243f571bdbb15525e2c33e2d9b2e9373b4b50083 |
| shared_capture_copy_pruned_v1/pruned_cover.py | 1c0afcb83352438ce9b1da4bdfc267cee3ed7804 |
| shared_capture_copy_pruned_v1/pruned_selector.py | bba64c944c6cbebd3206c9e480ece1d8a9242231 |
| shared_capture_copy_pruned_v1/pruned_decision.py | 92055b957ee60c2446ed1799af9ed62a7a548e24 |
| shared_capture_copy_pruned_v1/pruned_graph.py | 21fd97a19b417761a8cfeb5435271c920f402551 |
| shared_capture_copy_pruned_v1/pruned_native.py | 5e4f1de4b659e0b22175cd004abed7bd001fab93 |
| shared_capture_copy_catalog_v1/copy_graph.py | 245a837cffd2cbb8864e5a5954f35a106d4a0a9b |
| shared_capture_conditional_selector_v1/conditional_values.py | b199ace453858efecdb64ab76ae157c22372913d |

该数学增量尚无新执行。新五process目录与79f128门保留为未执行草稿，不用于冒充原四process的资格。
