# 同一联合来源到有限 survival-cohort 图：参考合同与证明

## 1. 状态与范围

本件是 source-only 的纯数学参考候选。原统一 38 件 Rust、owner、预算、费用、权限、native ABI 均不改。唯一入口尚未运行，任何实际数值结果只能由 Root 接纳本冻结源后单次产生。

本参考采用原 Riccati 算子
F_E(y)=4Ey/[4+(1−E)y]，E≥1，y∈[-4,0]。
固定案例每 tick E=2；这是声明的数学 semigroup profile，不是 canonical P=(0,0) 的一 tick 参数，不是原 u8 clock/硬件 latency 的实测。

最小新构造只解决：同一完整联合来源 → 一致的 at-risk cohort → Done/StillPending 公共事件递推。它不重称一般 BSDE、DPP 或 Jensen 为新发现。现有三稿覆盖和真实缺口保留在 GAP_REVIEW_ZH.md 原字中。

## 2. 输入与不可变来源

每个输入是一份已冻结、规范 JSON 字符串。绑定原 UTF-8 bytes/SHA256 后才解析，解析后所有模型数组、数值和动作对象保存在闭包内；外部只能取得冻结 summary 和调用 solve(history)。

一个 atom 保存：
source_id、全源唯一 evidence_id、初始 history_id、completion status、duration_tick、public_mark、cost、next_state、terminal_value。

source_id 必须等于文件内同一来源 ID。evidence_id 在整份来源内只出现一次，即使 history 不同也不允许重复。多个 age 的 cohort 只是这些原 atom 的引用，不能重命名为新样本。所有输入都是预声明数学世界，不是新增物理观测或拟合数据。

本接口不替代原 JointWorldModel 的全局 evidence 准入，不修改它的限制；哈希只标识原字节，不证明自然 law、数据授权或 iid 条件。

## 3. 原费用口径与公开信息

initial_cost 是本声明历史已有的累计费用；atom.cost 是完成时公开的新增费用。终端净值仅计算一次：
Y_(i,a)=multiplier_a*terminal_value_i+offset_a−initial_cost−cost_i。

所有预声明可行动作和 atom 的净值必须在 [-4,0]。没有在 flow 外再次减费用，也没有把任意 running cost 转移到末端；输入本来就声明采用 terminal-cost profile。

等待服务中，动作已经提交。除 tick 末 Done(public key) 或 StillPending 外没有新信息和可选动作。持有的系数固定。reference 的 clock 是该离散数学事件索引，不能据此给生产 ledger 的 pending 状态新增 setter 权限。

Done 的完整公共 key 包含初始公共 history、完成 tick、public mark、累计已付费用、next state、固定 law ID 和系数 profile。terminal_value、evidence_id 不进入控制 key。若有其他影响条件 law/合法性的公开历史，实际应用必须继续纳入，不能凭 age 单独合并。

terminal_value 在所声明的最终评价时揭示；它可在 Done 时仍隐藏。next state 指定 0–2 个固定 post ticks 及最多3个抽象动作。这个上限仅是小参考的工作帽，不替换生产 MP1 的完整五动作菜单。

## 4. 正确条件化递推

给定初始公共 history h，从同一来源取 Ω_h。所有原 atom 在本参考中等质量。

令
N_k=|{i∈Ω_h:D_i>k}|，
n_(k,b)=|{i∈Ω_h:D_i=k+1且公共完成key=b}|。

每层必须满足
N_k=N_(k+1)+Σ_b n_(k,b)。

若 N_k=0，记录不可达 suffix，conditional_value=null，仅质量贡献 u=0；不做条件除法，不构造可执行动作。若 N_k>0，
V_k=F_E((N_(k+1)V_(k+1)+Σ_b n_(k,b)W_b)/N_k)。

每个完成组 b 内必须共享一个动作。固定 post 长度 l_b、动作 a 时，
W_(b,a)=F_(E^l_b)(mean_[i∈b] Y_(i,a))；
W_b=max_a W_(b,a)，并以声明动作顺序处理精确平局。

同 mark 但已公开费用或后继状态不同，不是同一完整公共 key。反过来，同一完整 key 下不能逐隐藏 atom 选择动作。

## 5. 证明与独立历史构造

递推由反向归纳成立。tick 开始时实际信息恰为初始 history 和已发生的 survival；该 cohort 的条件分布仍由同一原 law 条件化。区间内无新信息，末端 Done/StillPending 完整分割 cohort，故原 mean-before-flow 对其条件 child 值适用。完成组内先计算在当前公共信息下允许的共同动作，再应用固定 post 段。

CORE 按 age 从后向前建立 N/done/survival。独立 FULL_HISTORY_ORACLE 不使用这些数组：它逐个原 atom 枚举完整可见序列，插入 StillPending 和 Done 公共 key 的前缀树，再按树子节点质量反向求值。

CORE 对 post 段直接使用 E^l；oracle 连续使用 l 次原 tick flow。oracle 的数值表达式采用正幅值形式 −4Ex/[4+(E−1)x]；CORE 使用原有符号形式。两个算法共享有界有理算术原语，不将这声称为独立算术实现。

比较包括每个可达 pending 历史的原 evidence、条件 mass/value、每个 Done 公共组及共同动作。除此之外还与事先手算的固定分数对照，避免两个同样错误的递推仅互相通过。

## 6. 固定输入与验收范围

共11份输入：8份完整有限 law、3份应拒绝来源。计划11次 compile attempt、8次成功编译、10次条件查询，其中9个正质量根、1个不可达 history。所有数字是冻结计划，不是实际完成数。

| 正质量查询 | 独立手算根值 |
|---|---:|
| duration_correlated/public-A | −488/165 |
| duration_product_counterfactual/public-A | −104/33 |
| cost_joint_a/public-A | −176/57 |
| cost_joint_b/public-A | −16/5 |
| hidden_atoms/public-A | −16/5 |
| zero_hazard/public-A | −128/35 |
| different_histories/public-A | −488/165 |
| different_histories/public-B | −296/93 |
| prefix_cost/public-A | −8/3 |

duration_product_counterfactual 是明确不同的数学 law，用于错误独立化对照；其四个世界不冒充从原两个观测复制出的四条新证据。

negative 来源分别为 right_censored、unknown_completion、duplicate_evidence。前两种返回 unresolved_law，第三种返回 invalid_input；保留验证前缀，不产生部分成功 law，不补零终值。

本次不实现显式 right-censor terminal 结算。任何未完成/未知状态必须拒绝；若后续要接截止吸收值，必须另行声明真实物理未决状态、终端评价和资源结算，不能把价值吸收当 job 已停止或退款。

## 7. 三类错误替代的固定对照

两等质量世界 (D,Y)=(1,−1),(3,−3)：
正确值 −488/165；
平均 duration/mean outcome 给 −16/5；
开始即揭示 D 给 −68/25；
拆开 D/Y 给 −104/33。

它们有独立手算差 196/825、32/165，并能对固定常数 comparator 造成反向选择。这些是信息模型或 law 错误，不是数值舍入。

费用反例显式包含 Done 后一个公开、固定 E=2 的 post 段。gross 边际 {-1,−2}、cost 边际 {0,1} 相同：
joint A 配 (-1,0),(-2,1)；
joint B 配 (-1,1),(-2,0)。
post 值分别 −88/35、−8/3，差16/105；再经过共同等待 tick，根值分别 −176/57、−16/5。错误独立 product 给 −544/173，不能同时识别两种真实 joint law。

若 Done 直接终止、各 D 条件下净均值不变，则只改变 gross/cost 相关性未必影响原递推；本件没有省略这个前提来伪造反例。

hidden_atoms 两个 atom 的完整公共 key 相同。take 和 flip 的条件均值都为 −2，必须共同选一个动作；逐隐藏 atom 选出的 −16/7 是非法信息 oracle，对合法根 −16/5 产生虚高32/35。

## 8. 插件理论接合的限定

e1955c 的固定树 perspective 证明和7d5a0d 的质量稳定性证明已另有完整独审。参考中的统计小核只对固定 passive duration_correlated law 使用两个端点和已知二项概率：
N=1 插件期望 −68/25；
N=2 插件期望 −2342/825；
偏差分别196/825、98/825。

没有 RNG、重抽样或生成新证据。这些是有限重复抽样期望的解析恒等式，不是当前模型学得的增益。隐藏组动作比较没有被偷偷纳入原 passive-tree 统计定理。

构造器的 source_atom_count 不自动成为真实系统已知支持大小 m，也不自行生成置信区间。未见真实支持、iid 识别、非被动策略及连续完成时间均不由这份参考关闭。

## 9. 算术与工作帽

- 每来源至多16 atom、4个等待 tick、4个后继 state、每 state 至多3个抽象动作、post至多2 tick。
- 每输入 JSON≤65536 UTF-8 bytes；固定实际输入共11533 B。历史 trie≤256节点。
- 外部有理系数分子/分母≤32 bits；约分后≤512 bits；有理运算中间整数≤1024 bits。文本还有限位数门，先受限解析再运算。
- 全入口共享：120000次 rational construction、60000次 comparison、500000 GCD步、100000 structure units。
- rational construction 是规范分数构造计数，不冒称每个整数原语。GCD和结构工作单列；所有计数私有，snapshot不可反写。
- 时钟端口必须提供安全整数、单调非降值。共享10000ms cooperative deadline，回退立即失败。循环/位宽/次数帽仍独立成立；没有远端 H 或硬进程 watchdog。
- 至多2048 checks，结果≤2MiB的资格门。若实际超界，保留完整失败对象，不把截断前缀当成功。
- 计划 CORE flow 26次、独立oracle transport 27次；差1来自唯一两个post ticks的独立展开。计划正质量条件除法37次；零 suffix不调用条件除法。

这些帽在任何首次失败后不提高。Root 只执行已接受的唯一固定入口；不得为得到通过而重跑旧入口、改 τ/值域/支持或暗增样本。

## 10. 失败保留与交付

编译来源失败保存验证阶段及已验证 atom 数。cohort 数值失败保存已完成 age/Done group 和当前已返回 action 前缀；oracle 失败保存已建历史/已求值节点。入口保存全部已返回结果、逐项 checks、首错和真实工作快照。

source 构造阶段仅对 JavaScript body 调用 new Function 作语法构造，未调用返回的函数。所有源、固定输入、精确pins、协议和请求先封存；actual字段为空。后续第一实际失败即使来自 checker，也须完整保留，并以显式继任更正。

本件不证明真实服务 law 已识别、时钟/费用已准入、owner 已支持 survival 更新、policy 得到提升或原 HIA/Rust 门通过。当前 native→FIX→FMT→CAPTURE 仍独立优先。
