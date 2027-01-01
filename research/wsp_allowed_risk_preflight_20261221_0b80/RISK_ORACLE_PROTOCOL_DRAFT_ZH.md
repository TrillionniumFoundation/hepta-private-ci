# Allowed-law exact CVaR risk planner：冻结草案

日期：2026-12-21。尚未运行新风险 oracle / Actor / value DP。先拟有界支持图 preflight，实际结构规模确认后，再封存正式求解预算。该研究与根线程的 4×49 同源 teacher 压缩分开，不复做旧三个 continuation 头的 ridge。

## 1. 数据、目标和信息域

共 305 个已经曝光的世界：原固定 241（177 开发 + 旧 64）和刚完成确认、现在已曝光的新 64。三组分别报告；无新熵、新世界、Actor 或 BP，不称为新候选的独立确认。

只复用两个六臂事件中的 ALLOWED_WORLD、已由允许输入自建并核身份的 C_RAW_OWN_GRAPH、E6/R3 动作。构造进程不打开 independent/truth 图或旧评价结果。为实现实际读取隔离，基线 canonical PMF 从 own 图及固定动作重算并计成本；评价阶段再对照既有保存值。不给候选看测试标签。

支付是实际兑现：STOP=-f，提交为 +1-f 或 -1-f，概率为保存 posterior 的 exact binary64 Fraction。每边费用使用 raw edge 存储字的 Fraction 并累加；不能用 state.charges 替代。原 fee 是浮点 after.charges-before.charges，后者未必与 exact 累加逐字等价。

固定研究目标：alpha=0.95，b=min(CVaR95(E6), CVaR95(R3))，在 learned canonical 图上最大化根 E[R]，满足 CVaR95(-R)≤b。b 由允许图下两基线完整 PMF 定义。若已证最优 mean 仍小于两基线 mean 的最大值，报告该有限图中两项底线不可兼得的证明，不标为求解器故障。

本目标不是用户生产 NDU 的完整定义。输出 mean/tail/calls/fee/capacity 的 Pareto 证据，不给未知外部价格填零。HIA 性能目标与 typed NDU 的不同 caller 链见 NDU_OBJECTIVE_SOURCE_AUDIT_ZH.md。算法的 lambda 是 exact 对偶斜率，不是人为指定的 NDU 风险偏好。

## 2. 增广图与完整支持

z=(s,f)，s 为冻结公开任务状态，f 为从本次根开始的 exact 累积费用。保留全部合法动作及 failure/0/1 分支，包括概率零边。原 law_graph 已保存这些分支，并断言 tick 每次 +1、fee≥0；最多 H=6 个 continuation。

每条 F64 转移先转 Fraction，再除以该 outgoing row 的 exact 行和，与六臂的规范一致。费用和 terminal posterior 的存储字不另近似。所有合法路径的终点损失支持 S 包含 STOP 的 f，以及提交两分支 f−1、f+1；即使 nominal 概率零也保留。无蒙特卡洛、近似合并、尾部裁剪。

## 3. 固定 eta 的线性问题

记 tau=1−alpha=1/20。CVaR=min_eta[eta+E[(L−eta)+]/tau]。有限完整支持下，任意策略至少有一个最优 eta 属于 S，因此枚举 S 覆盖全部风险可行集。

固定 eta，定义 r=E[R]、h=E[(-R−eta)+]、B=tau(b−eta)。求 max r subject to h≤B。B<0 因 h≥0 直接不可行。hinge 必须逐个真实二元兑现分支计算，不能拿 u(E[R]) 代替 E[u(R)]。

有限增广 MDP 的占用量投影到 (h,r) 是确定性增广策略点的凸包；单项 hinge 约束的最优解可由至多两个确定性策略在根部混合实现。新增两个策略表、累计费用状态与一次根 Bernoulli 选择，都要报告容量/成本。它不是参数插值，也不自动给出各内部状态的时间一致 CVaR 最优性。

## 4. Exact 支撑 oracle 与最优性证据

对 lambda≥0，用 Fraction Bellman DP 最大化 r−lambda*h，返回 M(lambda)、完整动作/值见证及该策略的 exact (r,h)。保存全部 legal Q 与 first-legal tie；不只存最后 argmax。

1. 最大均值端点 U：先最大 r，并列最小 h，再 first-legal。hU≤B 时立即最优，lambda=0 给上界。
2. 最小 hinge 端点 L：先最小 h，并列最大 r，再 first-legal。hL>B 则不可行；hL=B 时可行集只能处于最小 h face，词典序最大 r 已最优，保存两级 Bellman 见证。
3. 内点有 hL<B<hU。令 lambda=(rU−rL)/(hU−hL)≥0，k=rL−lambda*hL=rU−lambda*hU。
4. 若 oracle M=k，则 t=(B−hL)/(hU−hL)。根混合 (1−t)L+tU 的 h=B、r=k+lambda*B；任意可行策略 r≤M+lambda*B。只有原始可行值等于 exact dual 上界才称最优。
5. 若 M>k，支持点 P 的 h=B 时直接达到该上界；h<B 替换 L，否则替换 U。保持每个实际策略与原始 (r,h) 身份。
6. M<k、负 lambda、严格夹点的零宽、严格新截距却返回重复点都报实现错误；不用容差掩盖。端点等号按前述分支处理。

有限策略空间保证每轮严格新点最终结束，但最坏复杂度可能很大。超预算只给可行下界、已见 dual 上界与 gap；未解 eta 的上界可用无约束最大均值。所有 eta 都有完整最优/不可行证明，或剩余上界不超过当前最优下界，才称整体最优。

这里的混合需要较低 hinge/风险策略提供余量，不是直接混合 E6 与已经 CVaR 退化的 C。最终完整 PMF 必须重新核 CVaR，而不只信一个 surrogate 约束。

## 5. 评价与旧门的边界

同一候选对 learned/independent 两律完整传播 (s,f) 占用和二元兑现 PMF。两个确定性分量分别计算，再按同一 exact 根权重合成；不看真实 law 重规划。报告根 mean、CVaR95、调用、continuation、费用、表容量、构造/见证 CPU、混合比例、所有可行 incumbent 与 E6/R3/C 的 Pareto 关系。

独立评价必须先核 public/state/mask、全部 formal edge 的 target 及 F64 fee 字节相同，才能复用 nominal 的增广 fee 映射；概率与 terminal posterior 可不同。费用或拓扑不同时明确拒绝这一映射，不能偷用 nominal 累计费用后仍声称真实 law 评价。

候选接口携带 fee 与根混合选择。未编译 (s,f) 的合法调用明确进入 E6 后缀模式，不能隐藏调用 oracle。根最优不能推出旧“所有内部状态价值非退化”；该旧全状态门在 augmented API 未完整重验前保持未资格，不改写成通过。本轮成功也不等于同容量权重级改进。

## 6. 转移误差：条件界，不编造置信度

假定公共费用与合法状态不变，每步真实 continuation kernel 与 nominal 的 TV≤epsilon（至多 H=6 步），terminal Bernoulli 的 TV≤epsilonT。使用同一根混合变量耦合，整条路径 TV 至多 d=1−(1−epsilon)^H(1−epsilonT)。

若完整合法路径费用上界 Fmax，则 R∈[-1−Fmax,1]，宽度 D=2+Fmax。任一固定策略有 |mean_true−mean_nom|≤D*d，|CVaR_true−CVaR_nom|≤D*d/(1−alpha)。后一式由共同损失包络中的 hinge 范围≤D，再对 inf_eta 取统一误差界得到。

对候选与同一真实 law 中的基线，保守比较界为 2D*d 和 2D*d/(1−alpha)。若候选新增非负点态成本 C≤Cmax，风险上界再加 Cmax、均值下界减 E[C]。每次调用价格 c、最多7次调用、一次性摊销c0时 Cmax≤7c+c0；未注册价格不填数值。

该结论是条件模型扰动界，没有覆盖真值的统计证据。只倒推 nominal mean/risk 余量允许的扰动半径；不把已曝光最大误差当泛化界。风险恰饱和时半径可能为0，需保留。不能把 nominal 风险解成功升级为真实动力学问题已闭合。

## 7. 第1阶段：只展开支持的有界 preflight

冻结顺序为原241 manifest顺序，再新64顺序。每项只读 ALLOWED_WORLD、C_RAW_OWN_GRAPH、E6_ACTIONS、R3_ACTIONS，绑定完整原包SHA。候选预处理不读取 evaluation 目录。原图来源是已封存的允许输入构造事件，不从真实图选边。

只构造合法 (state,fee) 支持、loss atom 集合、边映射，保存供后续复用；不计算 baseline mean、CVaR、b、oracle 或策略。formal zero边保留。此阶段的结构规模只用于最终资源预算，不更改alpha、b规则或候选family。

| 项目 | 固定上限 |
|---|---:|
| worlds | 305 |
| 单世界augmented nodes | 50,000 |
| 单世界loss atoms | 10,000 |
| 总augmented nodes | 5,000,000 |
| exact fee分子/分母位数 | 各4,096 |
| CPU soft/hard / wall | 45s / 46s / 60s |
| 内存 | 1GiB |
| 科学输出总量 / 单文件 | 3.5MiB / 4MiB |
| 输出清单与错误记录保留量 | 1.25MiB |
| Actor / oracle / policy value DP | 0 / 0 / 0 |

超界保留全部已完成数据、当前失败和未开始世界，不丢弃、不换序、不重抽、不自动重试。完整来源/源码/输入manifest先固定，再由root审核后执行；无须重复询问用户已经授权的研究。

## 8. 第2阶段：拟定预算，尚未启动

第1阶段完成后，冻结完整求解源码、确定性的eta排序、输入及资源预算。优先通过正式 HeptaCompute 新建并明确绑定的 Colab CPU 任务；不接管 其他账户 现存 runtime，不在账号间改配置。指定新任务账户 正式 plan 不派发，实际执行在完整源码与 manifest 审核之后。单个私有 CPU child 必须满足 CPU45/46s、wall60s、AS1GiB、单文件4MiB、nofile64、nice15、单核 affinity；输入至多16文件、各4MiB、合计8MiB、owner0600。后续以预先固定世界或 eta 子问题分片，每片独立遵守相同上限；不能把旧1800/2100s草案当成云许可，不能通过子进程绕过父任务限制。每eta拟最多256次支撑oracle，全研究累计最多100,000,000 oracle-state visits；总预算和分片方法仍须在得到结构规模后、任何风险结果之前冻结。确实无法启用云资源时另记理由与主机身份，而非冒称云执行。

保存所有下界/上界/gap、未开始世界、失败/超时；incumbent不冒称最优。第1阶段的实际规模用于确定可负担的正式预算，任何优化结果出来前再次封存。没有新随机世界；若未来恢复独立确认，统一在最新4368历史之后串行注册。
