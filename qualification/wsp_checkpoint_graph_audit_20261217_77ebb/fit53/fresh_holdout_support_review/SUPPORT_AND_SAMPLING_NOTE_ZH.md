# 新独立留出实验：费用支持界与抽样协议独立审阅

## 结论与范围

在下列固定源码和数值前提下，完整 world 的任一合法固定策略在 `fixed_value_core` 中得到的精确 Fraction 根效用，具有以下先验支持：

| 域 | 实数语义最大费用 C | 精确 DAG 根效用范围 | 候选减父模型差值支持半径 R |
|---|---:|---|---|
| IID | 21/40 | [−1−21/40−2^−48, 1] | 101/40+2^−48 |
| OOD | 21/20 | [−1−21/20−2^−48, 1] | 61/20+2^−48 |

差值满足 −R ≤ D ≤ R，因而差值的区间宽度是 **2R**。这里的 2^−48 来自明确的舍入误差证明；没有用旧样本或新样本的观测极值来估计支持界。

独立 checker 实际通过 8 份输入源码的 SHA256/Git blob 身份校验、全部有理数包络检查，以及 81 条纯符号小字母表 proposal tape 的穷举校验。没有读取科学样本、生成任务 world、抽取随机熵、执行 Actor 或测量模型质量。这个审阅不是已经冻结的新实验，也没有准入任何 checkpoint。

## 1. 源码因果链

源码身份全部写入 `VERIFICATION.json`。原始任务与费用声明来自：

- [joint_task.py，CI 固定提交 5669aa3](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/5669aa349fde9eb0b6692dbfaa55a1b9897f6e69/tools/hcsn/wsp_native_value_20261105/value_edit/vendor/frozen_joint/joint_task.py)：初始 budget=3、tick=0、charges=0；只有 READ 减 budget。只有 READ 的失败完成会置 broken，REPAIR 必须在 broken 状态执行并清除它。非终结动作每次 tick 加 1，deadline=6。successor 先加可能的 READ/REPAIR 费用，再加 latency_price*duration。
- [joint_protocol.json，同一固定提交](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/5669aa349fde9eb0b6692dbfaa55a1b9897f6e69/tools/hcsn/wsp_native_value_20261105/value_edit/vendor/frozen_joint/joint_protocol.json)：IID 的最大 READ 价 0.12、REPAIR 价 0.03、最大 duration 0.5、latency 价 0.025；OOD 分别为 0.18、0.05、1.5、0.04。所有 duration 为可精确表示的二进制有理数。
- [planning.py，同一固定提交](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/5669aa349fde9eb0b6692dbfaa55a1b9897f6e69/tools/hcsn/wsp_native_value_20261105/value_edit/vendor/planning.py)：完整状态枚举从 initial 出发，逐合法 successor 扩展；full_state=True 使用整个状态的 canonical JSON，包括 charges。超出状态上限直接失败，没有部分 world 替代。
- [run_audit.py，Runtime 固定提交 0bfce6f](https://github.com/TrillionniumFoundation/hepta-runtime/blob/0bfce6fa40371d28adb6ab98288328a9e6ce95ff/examples/wsp19_checkpoint_research/neuron/fresh_law_audit/run_audit.py)：law_graph 令 fee=after.charges−state.charges，child 是 canonical(after) 对应的完整状态；terminal reward 为 0 或 ±(2p−1)。
- [fixed_value_core.py，CI 固定提交 5dc1b977](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/5dc1b97706c6148b63aa8c8cb050c57159eaaa18/qualification/wsp_checkpoint_graph_audit_20261217_77ebb/fit53/methods/vendor/fixed_value_core.py)：检查 finite word、posterior∈[0,1]、非负概率及 fee、严格 tick+1 DAG、合法动作，并把每行概率转换成 Fraction 后除以精确的行和。递推全部使用 Fraction。
- 同一固定提交的 `methods/run_experiment.py` 明确以 full_state=True 调用枚举器，再生成 law_graph 和 prepare_law；`methods/vendor/common.py` 使用禁止 NaN 的标准 JSON 序列化，保存的有限 binary64 words 经过标准往返解析。

本证明针对上述 full-state DAG 的值。若未来实现改用忽略 charges 的合并键、改变边费用、改变期限/预算/域，必须重新证明；不能只沿用数值 R。

## 2. 次数与实数费用上界

每条完整轨迹 READ ≤3。每次 REPAIR 都需要一次此前尚未修复的 READ 失败，所以 REPAIR ≤3；初态没有 broken。所有非终结动作合计 ≤6。无论终结动作提前发生与否，路径上的非负语义费用不超过

C = 3 max(read_price) + 3 repair_price + 6 max(duration) latency_price。

代入固定域得到 IID 的 C=21/40，以及 OOD 的 C=21/20。这个计数界不要求最坏 READ、REPAIR 和 duration 组合一定同时可达；它是整个允许域的保守上界。

每个非终结步骤最多做一次 READ/REPAIR charge 加法和一次 latency charge 加法，所以最多 12 次 charge 加法。每个 latency 项还做一次乘法。

## 3. binary64 费用如何进入精确 DAG

假设该数值 profile 的基本加、减、乘按 IEEE binary64 最近偶数舍入，单位舍入误差 u=2^−53；不把编译器、异常 rounding mode 或不相同的数值运行环境默认为已经核验。

协议中的十进制费用参数转成 binary64 后，相对误差至多 u；checker 对实际全部有限参数逐项精确核对。duration 是精确的二进制有理数。一个 latency 项因此最多带两层 (1+u) 因子：参数转换与乘法。再保守计入路径上全部 12 次加法，有

C_final ≤ C(1+u)^14 < 2。

这同时覆盖中间 charge；所有 charge 加法非负，最近舍入对可表示旧 charge 不会产生下降。最小语义 latency 项为 1/160，转换与乘法后的下界为 (1/160)(1−u)^2；checker 精确验证

min(duration)*latency_price*(1−u)^2 − 2u > 1/256。

因此每条边的真实 charge 差严格为正、远离 subnormal。所有中间值小于 2，没有溢出。对于保存到 raw graph 的 fee=fl(C_next−C_previous)，

fee ≤ (1+u)(C_next−C_previous)。

由于完整状态图中的下一节点 charge 正是本边 after.charge，沿一条轨迹按精确实数求和时，括号内差分望远镜相消。故

Σ stored_fee ≤ (1+u) C_final ≤ C(1+u)^15。

无需把每个边费用独立加一个无来源的容差。并且对于本次 u，

(1+u)^15 ≤ 1/(1−15u) ≤ 1+16u，

其中第二个不等式由 u≤1/240 得到，checker 以 Fraction 精确验证。因为 C≤21/20<2，

C((1+u)^15−1) < 32u = 2^−48。

所以保存的各条边费用之和严格小于 C+2^−48。

posterior 的允许域是 [0,1]；2p 的二进制乘 2 精确，随后 ±(2p−1) 最近舍入仍落在端点可精确表示的 [−1,1]。STOP reward=0。原始浮点概率可有行和误差，但 prepare_law 把非负有限 words 重新用 Fraction 精确归一化，因此后续每个分支是合法的精确概率分布。任意合法动作向量的有限 DAG 递推，是路径终值减累计边费用的精确期望，故得到首页支持界；这里没有更多递推舍入误差。

若 posterior、概率、fee、DAG 或允许动作验证失败，未来实验必须整次标为 incomplete/invalid，不能删掉该 world 后重抽。界是对固定生成域内所有成功通过语义验证的完整数值图的结论，不能给出验证失败 world 的任意替代值，也不能对基于数值失败而筛选后的分布作未经声明的推断。

## 4. 新熵、固定黑名单与有限 proposal cap

研究者当前拟定但尚待源码冻结的抽样方案为：一次保存 8192×16 字节 entropy tape，每域 4096 个 proposal slot，每个 slot 的独立 128bit seed 只产生一个原生成器的单 world proposal。每域依次取前 64 个不在固定 3440 历史签名黑名单中的 proposal；新样本之间的重复必须保留。固定 cap 用尽则 incomplete，不增加 slot、不补熵。

数学目标分布是“独立均匀 128bit seed 经固定单 proposal 程序的 pushforward，条件于签名不在固定黑名单”。它不是未经条件化的原域，更不是现实市场分布。旧 run_kaggle_holdout.generate_schedules 含 peer seen 去重并遇重复报错，不能原样把该 batch 逻辑宣称为此新采样器；新实现须明确提取固定单 proposal 逻辑，保持原 rng.choice 顺序，并去除对本批 peer 的去重。

证明：对每个 proposal X_i，令 A_i 表示是否通过固定黑名单。给定任意 A_i 的接受/拒绝模式，各被接受 X_i 的条件分布仍是相互独立的 P(.|A)。取得前 64 个接受值和“4096 个 slot 内至少有 64 个接受”只依赖这个模式。因此即便条件于有限 cap 成功，前 64 个接受样本仍 iid P(.|A)。两个域使用不重叠且独立的 seed 段；它们可以有不同的条件分布。

checker 另穷举 3^4=81 条纯符号 tape，拒绝概率 1/2，两个接受符号概率 1/3、1/6，固定 cap=4、目标=2；成功概率精确为 11/16，成功条件下两次接受值的联合分布精确为 (4/9,2/9,2/9,1/9)，与独立条件抽样一致。这只是对有限例子的独立代数检查，一般性依据是上一段的条件分布证明。

独立均匀 entropy 是随机源与运行过程的可信前提。SHA、fsync 和来源记录只能固定获得的字节及顺序，不能从一个 digest 证明字节独立。所有候选、臂、blacklist、proposal 程序、n、运行上限、统计规则和数值 profile 应先冻结，再获取该 tape；协议与所有 entropy bytes 都应保全。恢复同一运行应继续同一 tape/索引，不能因结果不佳另开种子。

## 5. 四个主要端点与低样本量解释

计划为 IID 64 个 world、OOD 64 个 world；每个 world 在两个固定 law 下求父模型和预选主候选的根效用差。每个 domain×law 端点的 n 是 **64**，不是 128、256，也不是图内 state 数量。两个 law 在同一个 world 上相关不妨碍对四项作 union bound。

对每一端点的 iid D∈[−R,R]，Hoeffding 单侧下界为

LCB = mean(D) − R sqrt(2 log(1/α)/n)。

拟定 α_each=1/128，四项总错误概率上界为 1/32。候选的联合正收益声明应预先约定四项全部 LCB>0；不能结果出来后只报告有利的域或 law。其他模块臂和旧 exact/gradient 臂仅作预声明描述性参考，不能混入未分配 α 的正式优胜结论。

为避免 float log/sqrt 的临界误判，可以预先固定正项级数

log 2 = 2 Σ_{j≥0} [1/((2j+1) 3^(2j+1))]。

截断 N 项后的尾项小于等于 9/[4(2N+1)3^(2N+1)]。checker 固定 N=64，得到严格有理上界 log2_upper，并以如下充分条件作保守“LCB>0”判定：

mean>0 且 n*mean^2 > 2*R^2*7*log2_upper。

这不改变误差分配。需要完整精确 Fraction mean 与原支持界；仅显示用的小数或四舍五入均值不能用作判定输入。

n=64/端点时，忽略仅 2^−48 的可忽略显示差别，IID Hoeffding 惩罚约 0.9832，OOD 约 1.1876。它们远大于本研究常见的小均值改善。因此这是一项可产生真实独立比较的固定样本实验，不能预先许诺能获得正式正均值准入。均值为正而下界未过，只能报告独立样本观察到正均值、统计规则未通过；不能改用状态级 iid 计算、增加样本或换检验来“补过”。

域内“任一 law、任一 state 出现退步”可以预声明为一个 world-level failure 指示。其二项 Clopper–Pearson 上界回答的是该事件概率；它不是 NDU 均值改善证据。若零失败，n=64 下单独 95% 上界约 4.573%。四个 primary 已用完总 α=1/32；另报 secondary CP 区间应明确其独立名义置信度，不能声称连同 primary 具有同一个 31/32 联合覆盖，除非冻结前另行分配预算。

## 6. 消融与结论边界

“W1zero+新 B”和“W1zero+新 Q”都是以 W1zero 为共同背景的消融，不是对原父模型的纯 B-only 或纯 Q-only。B×Q 描述性交互是

full − (W1zero+B) − (W1zero+Q) + W1zero。

保留原父模型与 W1zero 单独臂，才能看到去掉 charge 列本身的贡献。旧 exact 与 gradient 候选的可修改参数、范数和优化目标不同；它们可作为固定历史参考，但不能据此声称本次设计在所有相同训练预算条件下优于梯度法。

本审阅没有运行新科学实验；没有用已曝光旧 64 world 或旧 3440 签名作新留出证据。即使未来四项统计通过，也只覆盖预声明生成分布、候选、两个 law 和数值协议；不自动给出真实 Pocket4 生产模型、PRICE Brier native objective、金融收益、一般 NDU 或生产部署的准入。

