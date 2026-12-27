# 原 native 双侧加性 critic 的四点不可实现性

日期：2026-12-22（America/New_York）。结论来自原已接受 FIT64/Rπ88 的真实输入和原算序，没有新增 fit、model、flow、rollout 或 H。

## 1. 确切结论

风险 oracle 返回的特定正收益策略表不能由当前“两侧独立 head→相加→公共 clip”的 native critic 精确实现。增加训练步数、降低连续 loss、放宽原参数域 C 都不能消除下面的矛盾。

这只排除该表在原固定表征和读出接口下的精确实现。它不排除原类中另一个正 NDU 策略或同值最优表，也不排除有跨侧交互的表示。原 oracle 的正收益与有限表最优值包围仍然成立。

原计划“200-step 拟合此表再核88 keys”因此在派发前停止。已写源码保留供可实现替代表复用，不能计作已运行实验。

## 2. 四个实际公开输入

从 Root 已验收的 REACHABLE_POLICY_INPUTS 取：

| Public key | 左侧384 words | 右侧384 words | Controls32 words | 目标slot |
|---|---|---|---|---:|
| 223 | L0 | R0 | C0 | 1 |
| 222 | L0 | R1 | C0 | 2 |
| 233 | L1 | R0 | C0 | 2 |
| 232 | L1 | R1 | C0 | 1 |

四行 legal 均为 [true,true,true,true]，阶段 x[781]=0；L0≠L1、R0≠R1。逐块相等和完整800维矩形加和均逐word核实。key编号仅用于离线定位，不进入head。

仅有全向量平行四边形不足以排除任意带RNE的native映射。本证明依赖独立左右packet的真正笛卡尔矩形；随附witness保存四条完整公开输入。

## 3. 原算序保持左右加性

english_pair_fit.critic_projections 对每个动作、每一侧分别调用原head。侧内虽有RNE、clip和attention，输出只依赖该侧packet，故可写成整数 \(H_{a,L}(L)\)、\(H_{a,R}(R)\)。

critic_scores 计算
\[
 C_a(c)=\operatorname{RNE}\!\left(b_aQ+\sum_{j=1}^{32}w_{aj}c_j,Q\right),
 \quad m_a=H_{a,L}(L)+H_{a,R}(R)+C_a(c),\quad Q=2^{24},
\]
随后
\[
 s_a=\operatorname{clip}(m_a,-Q/16,Q/16)\,2^8u,\qquad u=64>0.
\]
最终没有跨侧交互项，所有动作采用相同单调clip和正比例。

令 \(D(L,R)=m_1-m_2=A(L)+B(R)+K\)。因四条controls相同，K是同一整数。因此无论参数和侧内RNE怎样，
\[
 D(L_0,R_0)+D(L_1,R_1)=D(L_0,R_1)+D(L_1,R_0). \tag{1}
\]

## 4. 真实selector给出矛盾

原selected_action只在legal唯一最高时返回该动作；任意legal top tie返回slot3。因此目标1必须有 \(s_1>s_2\)，目标2必须有 \(s_2>s_1\)。其他动作不能补救1/2的唯一性。

公共单调clip下，\(s_1>s_2\) 蕴含 \(m_1>m_2\)。mixed为整数，四个目标遂要求
\[
 D_{00}\ge1,\quad D_{01}\le-1,\quad
 D_{10}\le-1,\quad D_{11}\ge1.
\]
式(1)左侧至少2、右侧至多−2，矛盾。任何通过原数值guard的native参数都不能同时实现四个目标，更不可能实现全部88个可达目标。

slot3能由平局实现不影响本证明，因为四个目标都是1/2。通用三点RNE一tick反例也不冲突：它没有这里的左右独立笛卡尔结构。

## 5. 后续研究与派发变更

先在原风险预算、服务钟、费用和可见信息下找可实现替代表。当前采用四个“禁止原目标”分支，各保留其他所有原合法动作，包括slot0/3。四点矛盾使分支并集覆盖原native类；各分支有效upper的最大值因而是原native最优值的upper。完整证明和实际初始可达性见 FOUR_BRANCH_NATIVE_COVER_ZH.md。

仅强制1↔2反转的四分支不具备该覆盖性质，已不作为当前计划。新分支保留slot0，seed仍需按原核完整验证并计费，不能把charged LR误称免费cheap。分支table lower也不能未经权重实化就充当native lower；work_limit和未知upper完整保留。

另一路线是增加真实跨侧交互的表示或neuron circuit。新增投影、乘积、attention或调用须计入参数、算术、时间和费用，再算共同起点的NDU；不能免费添加交互特征并保留旧收益数字。

## 6. 证据身份

- 四行输入：blob e3af5c08ec464664e8086b77fdf0f73ed6b16991，1495465 bytes，SHA256 8006bfe4272a9a7bceb31f000bb586a6318e54849be466d0c762939748f8a9e1。
- 原源码bundle：blob 434146d277f608f560193d239c66c2b6f1ca2114，1270175 bytes，SHA256 2b17fb092dc1b486e9a2a00ef568b2d5a17e01b634d37a8056b1b890450f9976。
- english_pair_fit.py：10797 bytes，SHA256 6daad6bb2cff740ec70d4383c770e07ec0cc4a2e24c282e6c7bc4f39549a25b4。
- english_pair_math.py：7124 bytes，SHA256 487f9f55e20cfb862b43979eed0df9f044b7ace49026e71005a34adda735f90c。
- common_clock_reference.py：18142 bytes，SHA256 7d846af8c44807b65ebc9185abc0c7034b2476107347d1daf61f13d9ceafeeed。

Root与runtime_hia分别完整核查四行的左右块、controls、mask和目标；ep11_peer独立核查算序与整数矛盾。该结论不需要新增数值优化实验。
