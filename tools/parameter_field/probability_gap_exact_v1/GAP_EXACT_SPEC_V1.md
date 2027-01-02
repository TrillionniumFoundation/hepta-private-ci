# Exact-rational probability gap — research profile v1

状态：冻结前源码与固定测试设计；作者未导入或执行模块、测试及 runner。
根代理负责远端冻结、首次实际执行、保留成功或失败结果。本规格不预报测试通过。
文件：probability_gap_exact.py、test_probability_gap_exact.py、run_gap_exact_checks.py、本规格。
全部仅使用 Python 标准库；不修改已冻结 Gaussian、QR 或概率更新模块。

## 1. 数学目标

固定非负 gates p；每个输入行的 gate 总和严格正，但不要求等于 1。
候选 B 必须精确逐行和为 1、每个元素至少为 delta，且 0 < delta < 1/V。
归一化条件概率为 (p B)_y / sum(p)。
固定 gate 行归一化只给 NLL 添加与 B 无关的常数，不改变梯度或次优性差。

原始权重 w 非负，总和 W；当前候选 responsibilities 为
r_ij = p_ij B_j,y / (p_i B)_y，raw C_jv = sum_i w_i r_ij 1[y_i=v]。
raw gradient g_jv = -C_jv / B_jv。
alpha = 1 - V delta，gap = sum_jv (B_jv-delta)(g_jv-min_w g_jw)。

W>0 时，0 <= raw L(B)-raw L* <= raw gap；
mean gap = raw gap/W。阈值 epsilon 若按 mean nats 定义，raw 门必须比较 raw gap <= W epsilon。
W=0 时 raw 目标及 gap 按空权重约定为 0，mean 未定义并返回 null。
gap 不是实际优化步数、算力消耗、一般化质量或自动 credit。

## 2. API A：重算当前候选统计

recompute_candidate_gap(candidate, gates, labels, raw_weights, delta)

- candidate：M×V。
- gates：N×M。
- labels：长度 N，0 起始类别整数。
- raw_weights：长度 N；不在 worker 本地归一化。
- 输入容器严格为 list/tuple；数值严格为 Python int/Fraction，拒绝 bool、float、字符串及隐式浮点转换。
- 每个 gate 行都必须正和，包括零权重行；这比数学上可事先忽略零权重行的约定更严格。
- 在给定当前候选上重新构造所有正权重样本的 responsibilities、raw counts、gradient、gap。
- 零 gate basis 可用；零权重行不贡献统计。输入 N 必须至少为 1。
- 检查 raw counts 总质量精确等于 W。
- 报告 raw_candidate_counts、raw_gradient、raw_gap、mean_gap，以及预算与输入绑定摘要。
- current_candidate_statistics_recomputed=true 只说明已重算给定有理数输入，不说明原始数据或 gates 来源真实。
- 不执行 exp、encoder、Gaussian 场查询、训练或 native 验证；不宣称匹配理想解析 Gaussian gates 或部署 libm。

输出中的有理数统一编码为精确十进制整数串 "numerator/denominator"。
不要把它先转成 float 再比较阈值。
把外部 binary64 值显式解释成 Fraction，会定义一个具体参考目标；该目标与理想 Gaussian 场的关系须另行证明。
本配置也不承诺接受所有 binary64 数值：其精确分母可能超过输入位数上限。

## 3. API B：给定近似计数的条件上界

conditional_candidate_count_gap(candidate, approximate_counts, raw_total_weight,
                                raw_count_l1_error, delta)

条件前提：approximate_counts 逼近这个当前候选、同一固定目标的 raw responsibilities counts C，
并且 ||approximate_counts - C||_1 <= E，声明的 total_weight 就是该目标的 raw W。
本 API 没有原始 gates、标签与权重，因此不能检查这些前提。

令 ghat=-Ctilde/B，u=1-(V-1)delta，
d_jv=max(B_jv-delta, u-B_jv)，k=max_jv d_jv/B_jv。
返回 conditional_raw_gap_upper = gap(B;ghat) + E*k；
W>0 时再除以 W 给出 conditional_mean_gap_upper。

- Ctilde 必须非负，W、E 必须非负。
- 核验必要条件 |sum Ctilde-W| <= E；通过该检查不证明真实统计误差界。
- W=0 的本版规范只接受全零 Ctilde 且 E=0，返回 raw 上界 0、mean null。
- counts_source_verified、counts_candidate_freshness_verified、count_l1_error_bound_verified、
  declared_raw_weight_total_verified 始终为 false。
- current_candidate_statistics_recomputed=false，conditional_on_unverified_count_error=true。
- 不返回无条件 accepted/credit 标志；调用方不得只看上界数值而忽略条件来源。
- 训练更新所用的旧 parent counts 通常不能作为当前候选 gradient counts。

candidate_sha256 只标识有序候选矩阵，delta 在报告中独立列出。
input_binding_sha256 绑定该次传入的全部数值及 delta；这些摘要不是数据真实性、统计新鲜性或误差来源证明。
本模块不研究摘要或密码学的安全性，也不把它当作来源核验。

## 4. 有界算术与失败策略

固定预算：

| 项目 | 上限 |
|---|---:|
| 单个维度 | 64 |
| 全部输入标量，含标签、delta 和统计参数 | 8192 |
| 输入约分后 numerator/denominator 位数 | 128 |
| 中间结果与保守整数乘积位数 | 2048 |
| 有理运算与比较调用 | 250000 |

所有目标数值运算经过预算对象。
加减法在执行前上包交叉乘积、相加及分母乘积所需位数；
乘除法、比较、取负亦先检查相应整数边界，再核对结果。
这些是保守预算：可能拒绝约分后本来较小的合法数学输入，拒绝不意味着数学问题不成立。
Fraction 内部约分只会减小上述乘积界；不采用先形成无界大整数再检查最终结果的策略。
有理操作计数是本模块的预算调用计数，不冒称 CPU 指令数或硬件证明。
容器与标签操作使用有界维度；序列化只处理已受限的整数。
超预算、类型/形状错误、不可行候选或无效概率域一律 ValueError，没有浮点回退。
允许误差界 E 为零不代表本模块验证了“误差确实为零”。

## 5. 冻结测试覆盖

7 个 unittest 方法全部使用有限手写有理数，没有模型数据或训练标签集：

1. 旧 parent 真计数错误给零 gap；当前候选重算得到 3/25。
2. 非单位 gate 行和及不均匀 raw weights，raw gap=8/5、mean gap=2/5。
3. W=0 的 raw 0/mean null；未使用 basis 的计数及梯度为零。
4. 三类别地板最优点 gradient 非零但 gap=0。
5. L1 误差收费、质量必要条件与条件来源 false 标志。
6. bool/float、无效域、不可行 simplex、标签/形状的拒绝。
7. 输入位数、总元素、轴长、算术前中间位数及操作次数预算拒绝。

关键冻结 fixture：
p1=(3/4,1/4), y1=0；p2=(1/4,3/4), y2=1；weights=(1/2,1/2)。
旧 parent 两行均为 (1/2,1/2)，旧 counts=((3/8,1/8),(1/8,3/8))。
当前 candidate=((3/4,1/4),(1/4,3/4))，delta=1/10。
重算 counts=((9/20,1/20),(1/20,9/20))，真 gap=3/25。
把旧 counts 作为 conditional API 的输入并声称 E=0，会得到数值 0，但所有来源/新鲜性/误差验证标志仍为 false。
这是条件接口不可自行验证其统计前提的刻意测试，不是无条件接受旧计数。
实际 L1 距离为 3/10，输入该界后条件上界为 39/50，覆盖 3/25。

## 6. 首次执行与收据

先由根代理冻结四个文件到固定 commit，再调用：
python run_gap_exact_checks.py --frozen-commit <40-hex-commit> --output <new-receipt-path>

runner 检查指定输出尚不存在，记录执行前后四文件 SHA256，
运行这些固定 unittest，保留成功/失败、测试日志、实际 wall/CPU、预算报告与拒绝记录。
失败不会自动调整测试或参数。提交标识由调用方声明；runner 不联网验证远端 commit。
收据只报告合成算术功能检查，不含新模型质量、真实数据实验、生产 PoN 验收或自动发布。
