# 新历史观测通道：单 law 容量先行的最小信息合同

状态：仅设计与只读来源绑定，0 新 world / 0 新 LP / 0 PMF / 0 模型调用。没有采集任何 broker 或真实市场数据，也没有启动观察服务、续期凭据、修改 checkpoint 或交易 guard。

## 1. 先固定原问题参照

本设计延续原 J=mean−CVaR_0.95(loss)/4−inclusive_calls/100，以及每个 law 自己的 E6 三预算。共同严格增益的参照是该 law 自己的 root SUBMIT_0（action4）。

“比 E6 好”与“比 root SUBMIT_0 好”是不同命题。对明确绑定的旧 NDU RESULT 与共同 Q1，已保存字段显示：

| 既有工件 | secondary 相对 own root | 原三预算 | 此处作用 |
|---|---|---|---|
| 原 primary-LP 选中策略 / 已验证 K32 coin | 负，约 −0.001709568 | 对 E6 三预算通过 | 不能作为 secondary 正容量见证 |
| 原共同 Q1 proposal 与 final | 精确0 | 通过 | 已知可行 baseline |
| 旧 global_eta 策略 | J=.1148702743 高于 root 的 .0260678232 | CVaR=1.17，超过原1.05 cap | 不是合格见证 |
| 原 E6 | root 之下 | 基准预算 | 不能混作 gain 参照 |

这只是对已指名且 pin 固定的工件进行只读检查，不是全仓库穷尽证明。没有已核的 secondary 单 law 正见证，不等于它不存在。原 primary-LP 对 E6 的 secondary 改善约+.1207904是真实旧结果，但不关闭本表的 own-root 门。

下一项已单独冻结 secondary_capacity_eta1_v1：只有 secondary 原 law，1个固定 η=1 LP、精确候选 PMF/三预算门及 dual。若找到严格正实际 J，关闭“至少存在一个合格单 law 策略”门；若未找到或 η1 最优为0，全 η 容量仍 open。删除 primary 预算后，不能继承旧 primary 276-η 筛选。

只有未来完整证实某 law 全 η 容量为0，才能断言“仅识别 law 且条件独立于本 episode 的信号”不足以产生原严格共同正增益。当前尚无该全 η 零容量结论。

## 2. 真正可见的既有事件

使用同一个固定公开 task 的早期 probe：

READ(action2) → WAIT(action1) → STOP(action0)。

前两步到 tick2，第三步只完成此前的校准 episode。选择事件 E：

- 已完成观测的 source_tick=0、observation_tick=2；
- history 中 observation=1，reliability 为原 F64 0.65；
- last_symbol=+1、pending=null、broken=false；
- budget=2、tick=2、elapsed=原 F64 .5；
- exact cumulative fee 为 2386907802506363/18014398509481984。

它对应原 source node3，但运行时不能直接接受 caller 提供的 nodeID。须由真实 Owner 可见字段按冻结 canonicalizer 确定事件。原 graph 的另外两个合法 WAIT 结果也已原样绑定：node4 是 observation=0 / last_symbol=−1；node5 是 broken=true、history=[]。这三种结果费用完全相同。合法 negative/failure 结果映射 E=0；未知/OOD/缺失/不完整记录不能默认为0。

源码来源是 SUPPORT_INPUT.private.zip 内原 world.json.gz 的 states 和 public，以及 CLOSURE_LAYOUT.private.json 的 state/fee 映射。OBSERVABLE_EVENT_SOURCE.private.json 只复制这些原字段，不是运行时日志，不证明任何实际 episode 已发生。

此 predicate 不读取 raw_laws、posterior、最终标签、teacher/Q、被评估 law 名称或未成熟结果。原 task 的 public future drives 已对两 law 同样公开，不构成新的秘密信息。policy-facing history 中的二值 observation 与 last_symbol 的 −1/+1 编码按原字段区分，不能混写。

## 3. 跨 episode 假设是新增合同

令 L∈{0,1} 表示当前 source law。需要新增且明确的假设：

1. 同一预声明校准组内，校准 episodes 与后续目标 episode 共享同一个 L。
2. 给定 L 和固定 public source profile，各 episode 是独立重置；采样噪声、内部随机种子与目标 episode 的环境独立。
3. probe 的动作序列与停止规则固定，不按观测结果、目标标签或真实 L 选择。
4. 目标 episode 的 T_L 和 K_L 在给定完整 canonical history 后仍是原受控转移核与终端核；额外 S 给定 L 后不再泄漏本 episode 的未来噪声。
5. 实际 controller 只收到下述 bit，不收到 law selector、law-specific 路径、随机种子、评估器 posterior 或校准 outcome-dependent 文件名。

这些条件不能仅由旧单 episode 图或一批经验聚合概率表推出。现有真实 HeptaTrader 日志也尚未建立这项持久性。若 law 在每个 episode 独立重抽，则历史 probe 与当前 law 独立，两个条件信号分布相同，TV=0；本设计的信息论收益消失。

在同一个 episode 内，把已有 history 重新编码成 bit，不是新的信息通道：原共同 history 策略上界已经容许利用该 history。这里提议的是一个明确的新初始信息合同——先前已结束 episodes 的可见观测。

本设计只针对这个已曝光固定 source。不能把固定 known-world 的重复 episode 当成不同 IID world，也不能把它直接称为市场 regime 或自然语言情境。

## 4. 三个预声明信号

保持运行时接口仅一个二值 S：

- m=0：常量 S=0；
- m=1：S=E_1；
- m=2：S=E_1 OR E_2。

两条记录的 episode ID、public/source profile、结束时间早于目标开始、固定 probe 动作、终态确认必须先绑定。选择记录的规则在读取结果前固定；不得挑选“有+1的最近两条”或不断采到成功才停止。若使用既有授权日志，应先按独立于观测值的元数据规则冻结 ID，再解码 bit。

原 raw state 的 hash 只可作字节身份，不是来源认证。调用者不能通过自行填写 verified=true、law_epoch 或 nodeID 为自己授权。生产记录的 Owner provenance/访问授权和 canonicalizer 资格仍是独立未闭合项。本阶段不 mint/renew/占用任何 broker session。

如记录缺失、过期、重复、跨组或不合规格，返回未提供信号，不继续声称原 m1/m2 的分布。若以后要支持第三种 missing 状态，其概率、收费和控制分支须另行冻结，不能偷偷折叠到 S=0。

## 5. 一次该 probe 的二值信息不足；两次只越过必要信息门

保存事件概率 p0、p1 来自原 potential aggregate edge [2]：root READ→node1 的概率两边均为1，node1 WAIT→node3 的概率 Q64 外包围为：

p0·2^64 ∈ [8363196593743459003,8363196593743459004]；
p1·2^64 ∈ [8355151386269099262,8355151386269099263]。

因此 p0>p1，m1 的 Bernoulli TV δ1=p0−p1 至多

8045207474359742 / 2^64。

此前 dual-sensitivity 资格对于固定目标
t=原 K32 policy 的 primary gain
给出新增条件独立信号的全域必要 TV 下端

8448380740041338 / 2^64。

前者严格小于后者，所以一次此固定 probe 的二值事件不能达到该 t。这里不是“一比特物理带宽在任何设计下都不足”，也不是所有一条历史记录的统计函数都不足；只针对本次已指定 E、条件独立合同及 t。

给定 law，两条 probe bit 独立。若 p0+p1<1，则四种 bit-pair 的概率差中，00 为负，01/10/11 均为正。因此 OR 保留完整二元组的 TV：

δ2=(p0−p1)(2−p0−p1)。

这里增加的是两次过去观测，输出依然只有一个 bit。原 Q64 已严格给出 p0+p1<.91 与 δ1>.000436，故该公式给出 δ2>.00047524，而必要阈值<.000458。这个粗区间推论只证明信息量不再被同一个必要 TV 门排除；并未证明控制可行、三预算可行、positive common gain，或全局最少采样数。

本设计不新执行 Fraction 重计；若未来要出完整精确 δ1/δ2、µ0/µ1 证书，可另冻一个小型纯有理资格。原 terminal 缺陷 D 与这里的信号 TV 完全不同，不能互相代用。

## 6. 采集成本必须进入合同

固定 READ→WAIT→STOP probe 有三个 logical calls，最终确定 reward=−f，其中

f=2386907802506363/18014398509481984（约.1325）。

第三步 STOP 不提供最终正负标签。每个 probe 的成本不因为在目标 episode 之前发生而消失。

若把 m 次确定 probe 费用计入同一个目标账本，合计 reward 减 mf、loss 加 mf、calls 加3m。由于 CVaR 对确定平移精确等变，

J_total = J_target − m(5f/4+3/100)。

风险 cap 也必须使用 total loss 校验；不能只加一个“平均采集成本”而漏掉 tail 风险平移或调用上限。旧 root/coin 的 CVaR 本来≥1，加一个约.1325的 probe 后已超过原1.05 cap；这是对这些已存候选的说明，不是对所有可能新策略的排除。

允许考虑的两种不同研究合同：

- 已有且授权、完整、时间先于目标的日志：当前查询的边际行动成本可能为0，但“存在此日志”和读取授权都尚未证实；历史沉没成本仍披露。
- 主动校准：必须另定义总 episode 或跨 N 个后续 episodes 的账本、law 持续长度和摊销规则。若允许确定摊销，则单目标至少扣 m(5f/4+3/100)/N；要保留目标收益 t，必要条件是 N>m(5f/4+3/100)/t。这个规则是新目标/资源合同，不能冒称原无成本问题成功。

真实 CPU、时间、电力或付费 API 成本目前未知，不能由原逻辑 calls 的1/100替代。此阶段不启动主动采集。

### 6.1 固定 m2 主动 probe 在同一原 calls 账本下被排除

这条结论只针对上述两个完整 READ→WAIT→STOP probes，不声称所有信息采集方案都需要同样成本。

两次校准恰有6调用。若仍要求合计期望 calls≤7，则目标 episode 的期望调用≤1。目标至少有一次合法动作，而且任何 continuation 都会增加至少一次调用，故只能在 root 以0/4/5终止，continuation 的概率必须为0。

给定 law，S 独立于当前终端 label，因此它只能给这三种 root 动作提供随机混合。CVaR(F)=min_eta H_eta(F) 是关于分布 F 的凹函数（每个 H_eta 对 F 仿射），所以 J(F) 关于分布混合是凸函数；任何这样的 root-action 混合，其 J 不超过三种确定动作 J 的最大值。

源两 law 的 root SUBMIT_0 都有保存的正 J；root STOP 的 J=−1/100；SUBMIT_1 交换胜负概率，因源 root 选择0的均值为正、两个失败概率都大于.05，它的CVaR同为1且J更小。因此最大确定 root 动作就是原 SUBMIT_0。

最后确定校准成本再减2(5f/4+3/100)>0，所以合计 gain 严格小于0。这条主动 m2 路径即使信息TV足够，也无法在原合计 calls 账本下达到严格共同正增益。无需 LP 或新样本即可排除。

这不排除“有已授权旧日志且本次只读复用”的边际合同，也不排除明确改变预算/摊销规则的新问题。前者目前没有日志证据，后者不能算原问题成功。

## 7. 信息合同与控制可实现性分开

即使 m2 的 δ 越过必要下界，仍有四项独立门：

1. Secondary 相对 own root 的原三预算正容量，当前仅已冻结一个 η1 资格；
2. 校准 law 持续性、条件独立 reset 与合法记录 provenance；
3. 在不暴露 law 的条件下，用同一个 S/history 策略同时满足两 law 原预算和增益；
4. 该策略的参数、u32 概率、native episode gate 和原子联合发布实现。

一个假设 law 已知的离线 capacity oracle 不等于 controller 被允许读取 law。每个 law 分别有正策略，也不等于带噪声 S 能安全路由。

## 8. 如果前述门通过，下一步的有界矩阵设计

这里只给结构，不求解。对 binary S 的两个值，设 µ0(s)>0，κ_s=µ1(s)/µ0(s)。以 primary 联合 signal 占用 x_s 和原五坏入边的 terminal-action z_s 为变量。每个 s 的 primary root 供给为 µ0(s)，保留原流与15个 defect-action结构：

y_s = κ_s (rho·x_s − g·z_s)。

两组共有2936个非负变量（2×1453+2×15）与一个free tau；802条等式（2×(396+5)）；原结构每组30条不等式，再加六预算、两gain、一质量行，共69条（尚未加新 tail cuts）。

因为 sum_s µ0(s)=1，跨两组 sum(x,z)≤7+1=8，不能重复写成16。零概率 signal 值必须先删去或另作零供给证明，不能除以0。

每个 law 的 CVaR 是混合所有 S 后的完整 loss PMF 的 CVaR，使用一个共享 η；不能平均两个 conditional CVaR。Mean、calls 和终端质量同样按各自 law 的联合 signal 质量计算。该矩阵对共同 history 控制仅是原 source 合同下的外放松，非159 actor。

对 law0，条件独立 S 仅提供独立随机化，且原逻辑成本/预算不变时，旧 single-law primary 上界可按其完整假设讨论继承；若主动校准费用进入账本，就必须重新处理支持和筛选。不能沿用旧 eta 数字而省略这项合同变更。

下一步至多若干固定 LP 的具体分支、sources、资源和 exact dual 修复须另行冻结。当前不构造新 matrix、不做 eta 扫描、不运行世界或策略。

## 9. 当前可交付与未闭合项

已完成：原可见事件三分支、原 public 和 fee 的逐字来源摘录；已存在策略的 own-root 资格检查；新增 channel 的必要假设、成本、m1排除与m2必要信息门推导；secondary η1 容量源码/协议。

未完成：secondary 全 η 容量；实际校准日志/授权/持久性证据；新 context 控制器；其原预算共同正增益；参数/native实现和新世界泛化。不得把本设计当作这些事项的实验成功回执。
