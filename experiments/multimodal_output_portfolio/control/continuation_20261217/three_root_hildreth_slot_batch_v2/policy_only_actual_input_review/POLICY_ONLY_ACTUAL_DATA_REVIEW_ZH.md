# V2 实际保存树与 policy-only 输入独立数据审阅

## 结论

四臂的 train_initial→round_01/actual、eval_initial→eval_final 共 8 组，每组 8×9=72 个 canonical node 位置，保存 integer_counts 全部从 [4,3,3,3,3] 改为 [3,3,3,3,4]。每组改变 72、未改 0、legal menu 改变 0；全部菜单均含五个动作。因而“V2 学了内容但未跨整数策略边界”不符合这些原件。各端点在已观察节点上仍各自只有一种 count 模式；h 与未量化概率也都改变，不据此推独立 policy 因果、全状态常数策略或共享 NN 最优。

## 固定输入与实际范围

- 实际归档 ZIP：10,033,069 B，SHA256 3f854292dcb6c2b314d4da32880cf185ba6e96169fe51ab7caa76cf0c9b10e55，计算 Git d4dda38f5108e1a4364184801c5e54114458c7ff。
- 父 manifest：27b09acbe7b081dee23363a7f89d95c3af121646，73,208 B，SHA256 fb029e9b003a660138bc741ebeeb595e55731753a7d7f1b988356f664af5f213。
- actual verification：fb518f4d2fcc2502bbc59d9ec3f544f4f7c54b1b，140,709 B。
- ROOT 本地 reception 原字：42b9d3a61de391a98cf502781fee932ab4d2a3c1，103,776 B，SHA256 ee7a79ba11b12abed11017ee51b7e26131c8eb5d301df17e67e4aec67dfee9c6。
- 本次实际独立读取 135 个完整文件、12,664,527 B，其中 128 棵树；每件在读取前后核本地 regular/nlink=1/七字段 stat，并对完整 bytes/SHA 核 manifest 与 ROOT 逐文件 reception。
- 本次 29,364 项 pure-data 谓词通过。这是原字、JSON、整数/Fraction、保存 F32 词的一致性核验；未运行模型、候选、原科学模块、AST、编译器或测试，没有 exp/log/tanh/softmax 新计算，也未重新评分媒体。
- ROOT 的全部 490 原件 CRC/XOR 恢复验收未在此重复；本地 restored stat 不冒充原远端 stat。原 unknown archive launch 的历史状态不被后继成功改写。

## policy-only 冻结输入

首轮 joint proposal_01 与实际最终 joint checkpoint 均为 dfa478a6641996d7025a09b2ca87d97b695b013670e8e43ecbc9d66a1d6d604e。完整 3,308,492 B checkpoint 与 16 段连续 layout 已实读；所有 827,123 个原 F32 参数均有限且在 [-4,4] 内。policy_w 的 110 词与 policy_b 的 5 词全为非零，五行 W 原字不同；仅允许编辑字节区间 [57088,57548)。前后未编辑字节的独立 SHA 已入完整 JSON。

8 个训练上下文顺序为 P06_02、P09_01、P14_03、P08_25、P15_11、P16_02、P12_05、P22_105。实际 72 节点含 40 个不同完整 NN 输入键（h16 原词、remaining、mask）；相同输入的原概率词/counts/menu 一致。64 个不同已报告 history digest 不能代替缺失的完整 history bytes。

原 a7a224d1490d709f61f760cd1213bbcb05403793 的合法菜单、精确归一和 largest-remainder 规则已按保存的概率 F32 原词独立重建；并非重新运行 policy。全部 584 叶的 canonical path、payload 索引、chance 二分对应、STOP/完成/失败状态和计数已逐项核对：
- 根 STOP 为 64*k[4]；
- 第一层 STOP 为 2*k[a]*ell[4]；
- 两次 refine 叶为 k[a]*ell[b]。
每树总计 1024，八树总计 8192。本次冻结训练树的 584 叶均为正 count。保存的 quality/fee/reward 有理数和 Q32 舍入只核内部算术一致性，不声称重新验证原输出语义或实际运行费用。

完整 strict interval_input 原字由这 584 叶重新拼接，SHA256 精确为 78ff51fe09f825b23c73c07dac0cba785b89eff3e695819cc4048bc38389172f，与原 decision 和 interval 绑定相同；interval 的数学计算未重跑。固定均匀 8×73 路径的质量均值也与原 content gate 保存值一致。

## 五动作 class cap 的精确边界

1152 个实际 five-legal node 的保存概率原词转为精确有理数后，均满足 max(p)/min(p)<47/2；本次最大比值为 15624869/12870534，观察到的最大整数 count 为 4。

条件性 count≤10 的推导如下。令 q_i=11*p_i/Σp，Σq=11，最终 count_i=1+floor(q_i)+余数奖励。比值界给所有 j≠i：q_j>2*q_i/47，故 q_i<47/5。若 floor(q_i)≤8，count_i≤10。余下仅 floor(q_i)=9，设 r=q_i−9<2/5。此时任何其它 q_j≥1 都会使其余四项之和大于 1+3*18/47>2，与 Σ其他q=11−q_i≤2 冲突；所以其它 q_j 均小于 1，且 q_j>2*q_i/47>r。两个剩余份额必给其它动作，count_i=10。严格比值门避免边界并列歧义。

这核实的是已保存 F32 概率及原量化规则的条件性上界，不表示尚未运行的 920 个候选已检查，更不表示该受限策略类达到全树最优。原浮点 softmax 的未来输出若引用此结论，仍须核其实际表示值满足比值前提。

## 后续候选审阅边界

40 个 bias-only 候选保留实际非零 W，不能称无反馈或常数策略；旧 static_gated 又改变生成器反馈，不能偷作本轮同生成器对照。best-all 与 bias 子集的比较只在真实冻结的严格区间选择规则和候选域内解释；区间重叠不证明次序。

纯 policy 编辑保持生成器和保存叶值，所以固定均匀 μ 的 content_summary 不会变化；它不能通过原“各模态均严格提高”的 strict-B 门。policy 加权的质量和费用可因 counts 改变，需另实测区分。原树记录明确 payloads_fully_saved=false，本审阅不补造公共 history 或反事实输出 bytes。

新 policy-only 实现、原 F32 policy forward 回放、≤920 候选、选后评估次数与预算尚待完整源码/协议独审。本报告不作该实现 PASS，不触发科学执行。
