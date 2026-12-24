# 已闭合三接受端点：薄参考松弛与实际鲁棒缺口

## 1. 此次读取范围

本报告在Root确认保存诊断H0后，只新读三个已接受DIAGNOSTIC，分别7103/k2、8207/k2、9301/k3。每件三段同version全文读取，合计518342B；file_info的完整SHA与Root提供身份相同。精确原字段投影见EVIDENCE_SELECTED.json，完整路径/SHA见SOURCE_BINDINGS。
本agent没有重跑原模型、AD、LP、exp/log、NPZ/gzip、ROW流或保存值算法，也没有重做Root的6225次有理比较。下列精确比较引用Root已完成的交叉乘积核验，符号推导独立给出。
三个原均值五门均接受；固定epsilon另判root严格正、quality非减，但pixel和MAC均失败。7个cheap拒绝的CE仍None；14个首过后未运行槽仍not_run，不能补成失败。后二数量沿Root完整原SEARCH/父子join，本报告没有新增消费这些行。

| seed/k | robust root零log下界（约） | pixel support（约） | MAC support（约） | pixel／MAC最大输入索引 |
|---|---:|---:|---:|---|
| 7103/2 | 1.521324484e-9 | +1.835465434e-8 | +1.322421283e-8 | 153／111 |
| 8207/2 | 1.215138826e-9 | +1.571452800e-8 | +1.418091547e-7 | 153／73 |
| 9301/3 | 7.907850463e-10 | +5.005409981e-9 | +2.471895259e-8 | 153／472 |

表中近似展示由Root原报告提供，不替代保存hex分数或区间。quality通过不表示每输入quality不降，均值原门也不表示Pareto改善。这里的失败就是原有限污染集合里的hard失败，未改阈值或epsilon。

## 2. 平均非负逐输入界如何控制此污染集合

saved_error_mac.paired对输入x定义非负b_x=(9600/Q)sum_i w_{xi}，并包含同端点normalized概率和q+计数差的paired残差e_x。w_{xi}来自非负、完整q+上游counts，故b_x>=0且|e_x|<=b_x。
saved_error_rows.Fold.add逐行累加这个paired_quantization_absolute_bound，finish以512相除。因此DIAGNOSTIC.mean_MAC.absolute_bound准确等于bar b，不是“平均残差绝对值”、不是最大逐输入界。[S8,S11]
对W_epsilon且epsilon=1/512，有
\[
\sup_{w\in W_\epsilon}|w\cdot e|
\le\sup_w w\cdot b
=(511/512)\bar b+(1/512)\max_x b_x
\le(1023/512)\bar b<2\bar b, \tag{A1}
\]
最后严格不等式要求bar b>0；bar b=0时所有b_x=e_x=0，界等于0。证明max b<=sum b=512 bar b，不把bar b本身误当pointwise界。
这同样给两个support值的差：令S_C=max_w w·Delta MAC_actual，S_N=max_w w·Delta MAC_normalized，则|S_C-S_N|<=(1023/512)bar b。
Root已对三个精确保存S_C与bar b核得
\[
512\,S_C>(1023)\bar b. \tag{A2}
\]
若写成原分子分母S_C=n_s/d_s、bar b=n_b/d_b，则核验式是512 n_s d_b>1023 n_b d_s；正分母和值均来自EVIDENCE_SELECTED。这里没有重算算法或rounding。
因此三者均有S_N>=S_C-(1023/512)bar b>0。**即使去掉这部分paired整数分配残差，normalized返回概率下的同权重robust MAC仍失败。**
该结论不包含机器normalized值到锚定reference的差，也不拆分AD系数误差、真实连续曲率和机器forward误差。不能据A1把每个输入误差都说成约1e-17。

## 3. 真实失败已经强制出现有限步参考余项

三个保存actual-word的最大hard上界均严格负（Root展示约-6.45e-15/-2.99e-15/-3.13e-15）。它们不是严格等于零；不能把本次情况写成zero-slack已经识别。
令U_H为该候选全部hard点积上界的最大值。实际失败metric在最大顶点j有Delta h_j=S_h>0，而原行H_j·s<=U_H<0；故
\[
E_{h,j}:=\Delta h_j-H_j\cdot s\ge S_h-U_H>S_h>0. \tag{A3}
\]
不需要完整g就能得到这个有限点下界。它没有把H_j变成机器梯度，也没有识别E的各分量。
MAC去量化后的对应残差还满足E_{N,j}>=S_C-(1023/512)bar b-U_H>0，可取实际S_C的最大顶点；不要求normalized最大点与它相同。
pixel的actor2／pit分流按原共同叶语义精确抵消，所以这次pixel缺口必须保留图像／评分变化及reference桥。不能只改“多走I→IT”来解释或修复它。
保存最后log余项仅约7.49e-18/4.56e-18/1.80e-18，且数学上非负；它不是pixel/MAC的误差项，也不能用其小量证明moment、image或actor的全段曲率小。
word.g_dot_rounding_error未提供完整g时仍为None及原raw_g_not_in_consumed_profile状态；不能由p与两个端点反演它。已在实际s核了参考行，所以不能再把本次实际hard失败仅归咎名义u没有RN。

## 4. 下一步修正的可执行边界

原checker用接近primary的2^-20混合，是为了核原线性符号，不曾为有限机器余项预留经过证明的额度。这正是当前薄松弛与实际缺口能够并存的原因；不是此前reference资格造假，也不是实际robust通过。
优先复用已保存且独立合格的interior与primary，不加新的AD、LP或参数块。两条后继路线必须分开：
1. 有全段余项／舍入依据时，按THEORY与RESIDUAL_INTERFACE构造2049条带额度条件，用grid_repair选择uniform参考目标最优的原线段网格点，再走原F64八槽／实际五门及独立robust诊断。这是条件保证路线；未知额度不得从A3反向当上界。
2. 若界仍缺失，可预声明一次纯interior（alpha=0）作为训练域诊断proposal：复用同96字/原r与八步，原word全行重核，原first-feasible五门和robust保存分类不变。它可能提供更厚参考松弛，仍不保证实际hard可行或root更优；不能根据USPS调alpha，更不能将它称作原uniform目标最优。
第二条只是一次有界可证伪候选，不能用它替代第一条所需的证明，也不能据一次成功推导全段bound。若未来要按实际robust继续寻找，而非原均值五门首过就停，必须显式冻结新选择协议，不追认本轮。
A3是新额度的必要诊断信息；它至少否定“几乎零额度已足够”，却没有给其他alpha／k上的充分额度。下一次设计应保留这个限制，继续以实际完整512顶点检验，而不是调epsilon、只约束旧两个最大输入或反复缩步期待自动成功。
