# mixed96 原保存标量的固定 ε 鲁棒诊断（仅源码）

本方案只针对 mixed96 已选择的 7103/k4、8207/k5、9301/k4，各使用原 512 个训练上下文及其原顺序。原五门、24 槽首过规则和全部历史结果不改。它不读取旧 64 维的鲁棒结果，不重新选择模型，也不建立新 holdout。

## 1. 现成字段与最小充分原件

原 frozen_v1/source/staged_root.py 的 _ce_row 已保存两角色的 root_mixture_row_moment、qplus_CE、reward/numerator payload 身份及逐行条件 CE 差；每次 32 行一卷。48 份 CE_TRACE 共 631,360 B。原 staged_metrics.py/endpoint_pass.py 把五个精确期望值和逐对 expected_deltas 写进 TRACE，全部 48 份共 222,044,942 B。父 PARENT_ARRAY_CHECKS 只给 MAC 差和 payload，缺 quality/pixel，不能拿其替代完整向量。

这条路线直接消费原精确标量。48 个 NPZ 共 100,754,235 B，压缩字节较小，但需要再次计算 cheap 期望及 q+ 绑定；本方案没有使用这条新计算路线。完整 TRACE 不能截成只读均值。输入共 106 个原件、224,249,776 B，包括原 MANIFEST、outer RESULT、INPUT_ORDER、SEARCH_RESULT、三 SUMMARY、三 DECISION 与 96 gzip。首读全 SHA 后才解码，结束再全读所有原件。旧原件只读。

此次源审已完整读取写入器与保存 SUMMARY/DECISION/SEARCH/outer RESULT，gzip 仅查看了四个原卷的尾部 ISIZE 元数据；没有解压逐行原件，也没有进行鲁棒数值求解。实际每行类型、EOF、CRC、字段和相等门将在唯一新请求中核验；不能把源码审查写成这 1536 行已经核验。

## 2. 对齐与原标量复核

逐卷严格 32 行、每种子严格 512 行，seed/input_index/identifier 与 INPUT_ORDER 一致。完整 TRACE 两端必须已完成且 baseline 恢复；CE_TRACE 必须 complete 且 evaluated。CE 中 reward/numerator pins 与同一 TRACE 的 staged_CE_payload 逐字相等，两角色都核，不拿平均值推断配对。

每行读取五个原精确期望值，核 candidate−baseline 与原 paired.expected_deltas 一致，再用原 Fold 重折叠全部 cheap 均值、所有负行、逐行和总体 MAC 差，与原 SUMMARY 对照。这里核的是已保存标量的一致性；原 parent 的完整 NPZ/count-word 证明以固定原 RESULT 为来源，没有在本轮重算。

逐行 moment 相加，再按原 160-bit 格外向除以 512，必须等于原 root_moment。条件 CE 差用原两端区间相减并重折叠，与原 mean_conditional_net_CE_gain 和全部 CE 负行对照。没有调用原 interval_score、actual_moment、ce、exp 或 log；不会将这种保存区间重折叠声称为重新证明 exp/log 数值实现。

## 3. 固定鲁棒集合与判据

固定 gamma=5，epsilon=1/512，集合严格为 (511/512) uniform_512 + (1/512) simplex_512；不是 TV 球。两端使用同一个污染分布，且三个种子分别核。

沿用 new_ce_v1 的 npz_ce_robust.py 原字节。对所有 512 个顶点，根比值上界为
r_j = (511 Σ_i U_candidate_i + 512 U_candidate_j) / (511 Σ_i L_baseline_i + 512 L_baseline_j)。
每个 baseline moment 下端严格正。若 max r_j < 1，则 (1−max r_j)/5 给无需新 log 的严格正根改善下界；否则只记 not_certified_by_this_envelope，不把未认证等同于真实根下降。

三项 signed cheap 向量为 −Δquality、+Δpixel、+ΔMAC。精确最坏支持值是
(511 Σ_i d_i + 512 max_i d_i) / 262144。
每项支持值 ≤0 才认证非增。完整 512 向量、所有最大点、全部根比值、正负行都保存。原五门通过不能替代这四个新鲁棒条件；鲁棒未过也是完整有效诊断，程序不因此失败。缺件、超限或相等门失败才是 incomplete。

## 4. 有界执行与成本

固定 /usr/bin/python3.14，-I -S -B，新 cache，复用原 158 个 stdlib/runtime 文件的首末完整身份和 maps EOF 检查。直接同一 Python 请求运行，没有新子进程 owner、模型框架或 provider。Root 独占实际派发和 Git。

H 600s / 512MiB / CPU100；研究检查 540s，收尾 590s，stdout flush 后再检查。普通文件读取总上限 1GiB、768 次，startup 64MiB；读回输出也计入。gzip 每 TRACE 卷返回上限 128MiB、每 CE 卷 1MiB，96 次各预留一个 EOF/溢出 sentinel。累计返回上限 6,492,782,688 B。TRACE 行最多 16MiB、CE 行 64KiB；完整 32 行后必须读到 EOF，gzip 校验异常保留为失败。计数明确是返回应用的字节，不冒充解压器内部所有工作。

所有新 Fraction 构造/算术结果受 100,000 次、16,384 位门约束。完整路径按源码为 37×1536 +33+96+12,345 =69,306 次；新 moment 整数输入≤4096 位，鲁棒比值整型≤4115 位。一个复用 exact_cost 的固定 import 常量 Fraction 另列。所有模型/AD/LP/exp/log 和 NPZ 解码均为零；CPU、wall、gzip、JSON、SHA、读写和新有理计算照实登记。

完整输出预计 17 个文件：3 条逐行抽取、3 SUMMARY、3 MOMENTS、3 ROBUST、PROGRESS、两 runtime、RESULT、MANIFEST。输出总≤32MiB，单件≤16MiB，JSONL 行≤64KiB。启动空闲≥256MiB，运行保留≥128MiB。成功须完整首末输入/source/runtime 校验、全部输出读回及实际 H0；RESULT 写成后若最后预算门失败，不得单取 RESULT 宣称通过。

## 5. 结果解释

本轮仅增加 mixed96 的保存证据鲁棒诊断。原模型训练域接受身份、上游 9216 reverse API 的历史成本和原执行 H 保留；本轮 new reverse=0 不消除上游成本。当前没有任何新鲁棒数值结果。旧 64 维鲁棒失败既不转移到本轮，也不因本轮通过而撤销。
