# Margin 实际结果：四主件独立数据复核与结论边界

## 结论

已完整读取四份实际主原件，以及冻结 model/worker/tree/codec 原字；1,598 项纯 JSON/身份/有理数一致性核全部通过。该核查没有执行候选或重算科学模型、区间算法、反事实媒体评分，也尚未接收全部 490 文件。

这次 margin 修正确实改变了真实接受结果：三个 gated 臂均在第一轮接受，后续各三轮 HOLD。它修复了前次 A+B 全部 gated HOLD 的首轮文字质量障碍，但没有解决后续严格逐模态改进的停滞。有限 heldout CE 中 ungated 高于 factorized，factorized 高于 joint/static；不能据此称 gate 胜出，也不能把 ungated 的高 CE 解释为满足了它绕过的约束。

## 原件与完整阅读范围

| 角色 | 完整 Git blob | 字节 |
|---|---|---:|
| parent_receipt | 39c99fe7a3e001407ab9388717aea15242bff2f6 | 10,479 |
| child_phase | c67328b21e57e634024177b996b6c06242eea58a | 1,247 |
| ARTIFACT_MANIFEST | b57848e82d427da5f642134bfef605a5375c57fe | 73,189 |
| verification | 4f4b994e092cda150e04506b45777e75d07d5be9 | 139,501 |

这些原字的 SHA/Git 与 ROOT 固定版本读取的身份一致；parent→verification、manifest→三个主文件、phase→stdout/stderr、verification→483 prefix tuple 全部逐项相等。四主件来自 ROOT 的正常 H 接收，本核查没有另行调用 H，不能独立认证 H 管理器本身。

冻结 source：model d04a0e3519fa555361b0de2bdd6708120834cbaa（411 行）；worker f68d986eab4690f0190275914694321b2f8c6361（510 行）；tree a7a224d1490d709f61f760cd1213bbcb05403793（359 行）；codec 1e6ede5207f0a41ab642e5d551460e025e1b5f97（292 行）。此前已全文审阅；本次再次将其完整原字 SHA 与 actual verification.source_sha256 对齐。新 source_manifest SHA 为 554167243d59ba1f72f0a765027c78863e44c328734e0509e5b4c2ff7bd57765。

外部参数来源仍是已经验收的固定 16 packet bank；本次没有新的 encoder forward、没有训练 foundation encoder、没有替换解码器。原始 A+B verification a4bd652b738bf9d422a9ab3c5211ad55246b3dc2 原字保留。

## 四臂实际选择

mu 是同一 8 train context ×73 canonical path 的均匀分布，分母 584，不由 policy 计数、STOP 选择或 eval target 改变。所有 16 candidate 的 incomplete_path_count=0。三个 gated 臂的 commit 条件仍为严格 CE 门与四个实际质量严格正增量的交集；ungated 无条件 commit，诊断布尔仍完整输出。

| 臂 | 第一轮 | 后三轮 | 后三轮文字 mu 增量 | CE 与内容的关系 |
|---|---|---|---|---|
| joint_gated | ACCEPT | HOLD/HOLD/HOLD | −1/6132 | CE 门和内容门均未通过 |
| static_gated | ACCEPT | HOLD/HOLD/HOLD | −1/6132 | CE 门和内容门均未通过 |
| factorized_gated | ACCEPT | HOLD/HOLD/HOLD | 0 | CE 门通过，严格文字增量门未通过 |
| joint_ungated | COMMIT | COMMIT/COMMIT/COMMIT | −1/6132、0、0 | 仍提交不满足交集的候选 |

第一轮四臂的文字 mu 增量均为 4356731/6263400≈0.6955856244；其它三模态也均为严格正的有理数。joint/static 第一轮的 corrected CE 下界约 0.4460287787，factorized 约 0.4460288033。这里引用的是已保存严格输出，不是本核查重新计算原子 law。

joint/static 后三轮的文字增量恰 −1/6132≈−0.000163079；各轮 corrected CE 下界约 −9.204×10^-5，故正接受门不通过。负下界本身不被扩大解释为独立证明真实 CE 必然下降。factorized 后三轮 corrected CE 下界约 3.59345×10^-8，但文字增量恰零，仍必须 HOLD。

ungated 第三轮 audio mu 增量为 −43193/5016368710800000；第四轮 video mu 增量为 −23269/466631884800。这些具体违反项保留，不能用最终 CE 抹去。三个 gated 最终 retained checkpoint 都是首轮；所有被拒候选 checkpoint 仍按原调度保存，没有删除不利提案。

## Heldout：准确改善与污染范围

四臂初始 heldout text mu=0，最终均为 54839038931/226584758400≈0.2420243944。以下增量全部来自同一固定 heldout mu 的实际原报告，顺序为 text/image/audio/video。

| 臂 | text 增量 | image 增量约值 | audio 增量约值 | video 增量约值 | 初始→最终 CE 门 |
|---|---:|---:|---:|---:|---|
| joint_gated | 0.2420243944 | 1.36802e−7 | 5.30328e−11 | 4.71249e−8 | 通过 |
| static_gated | 0.2420243944 | 1.36802e−7 | 5.26165e−11 | 4.71249e−8 | 通过 |
| factorized_gated | 0.2420243944 | 2.18768e−7 | −1.79411e−11 | 3.80321e−8 | 通过 |
| joint_ungated | 0.2420243944 | 5.31468e−7 | 1.55920e−9 | 3.98884e−7 | 通过 |

factorized 的 audio 增量精确为 −143999/8026189937280000。因此不能声称每个 gated 臂在评估集四模态上都改善。接受条件只约束训练分布；evaluation_content_used_for_selection=false，训练门不提供总体或 heldout 的逐模态保证。

原全模态审计（DELIVERY 39aef8416f0d6528948942d1b40850599ac1d29b）已逐 16 packet/64 forward 核出一组跨 split 完全相同文本：eval P07_18 与 train P14_03，caption “pick up plate”，损坏输入文本和 unit embedding 也相同。这里不把它当独立泛化样本。参与者不同、文件来源不同不消除这种文本重合，也不能排除近重复或预训练污染。

即使将这个 context 的全部最终文字质量都归因于重合，它在 8-context 均值中至多贡献 1/8。因每条质量在 [0,1]，其余七个 context 的均值有严格下界：

\[
\bar q_{\mathrm{other7}}\ge\frac{8q-1}{7}
=\frac{26515944131}{198261663600}\approx0.1337421650>0.
\]

这只证明剩余七个的平均值不能全由那一个 exact duplicate 解释；不证明每一个都改善、自然语义充分或新总体效果。具体 7+1 分层值须读各 eval_final/tree_00..07 的原字。已多次用于研发诊断的这八个 eval context 不能重新称为从未使用的测试集。

## 最终臂间 CE：方向与不能推出的结论

冻结 worker 的 ordered[a][b] 是 improvement(final_eval[b], final_eval[a])，因此为 a−b，不是相反方向。12 对 gate 的精确有理减法、2^-32 修正与布尔全部核同；repo 互补 peer 8999b7a7f7ccd4db45023f6b3e4ed89e349ebd8f 独立确认该方向。

| finite eval 比较 | corrected CE 正下界约值 |
|---|---:|
| ungated − factorized | 9.05680e−8 |
| factorized − joint | 9.84860e−9 |
| factorized − static | 9.84860e−9 |
| ungated − joint/static | 1.00649e−7 |

joint/static 两个方向均未严格通过。其 checkpoint 和 audio mu 并不完全相同，因此不能从两个 false 得出模型相同或精确 CE 相等。最终 pairwise 只比较 CE，没有附带四内容增量的交集；上述有限差异没有置信推断、自然总体优势或部署接受含义。

四个 fixed-generator oracle 的文件名/身份在已保存清单内，但其正文不在这四主件内。故此报告不填本轮 oracle regret 数值，也不把有限 oracle 放松界解释为 shared neural model/decoder 的全局最优性。后续原字接收可补数据解释，不需要重跑科学。

## 成本与实际边界

报告计数保持 4 臂×4 轮、224 实际树、28 严格 batch、4 oracle。原树 17,024 次实际 head/byte decode 加 repair 256 次，共 17,280；16 repair 全部 applied，400 次 lstsq、256 root initial/head/decode 已单列。原 17 checkpoint 合 56,244,364 B，827,123 个训练参数；不是新的 foundation encoder 训练。

| 层次 | 实际 wall 秒 | 实际 CPU 秒 | RSS |
|---|---:|---:|---:|
| 当前 worker | 472.791543 | 242.243631 | 528,105,472 B |
| 当前 child phase | 474.729926 | 见 child/parent 资源原件 | 不另相加 |
| 当前 parent | 477.344611 | aggregate 245.471517 | 各 PID 分开 |
| 原 A+B worker | 253.567831 | 239.725532 | 521,347,072 B |

400 次 lstsq 没有独立完整计时，不能把约 219 秒 worker wall 差全部归因于它。CPU 只增加约 2.52 秒也不证明环境等待的具体来源。嵌套 wall、同 PID 的多份 CPU/RSS 记录不重复求和。phase 留存 stderr 440 B 的身份；本报告未读取其正文，不猜警告内容。

本次实际完成在已批准上限内，不证明后继更多 anchor 必然适配同一预算。R=8、gamma=1/256 是这次显式新算法参数；applied 证明源码规定的有限检查走过，不是 margin 不等式 QP 的全局最小解或任意扩展的可行性证明。soft checkpoint、完整 anchor h/logit 原字未保存，外部不能只凭 hash 重新计算全部修正半径和竞争者。

## 接下来应做的受限数据工作

1. 先保全全部 490 已保存原件：manifest 共 76,191,937 B；265 unique/40,422,706 B；9 unique checkpoint，初始 raw＋8 XOR；268 ZIP members。独立包 DELIVERY ddaf4015cc9825280ccbae0bae4c756537bac609 已送 control peer，沿 180/170 s、1 GiB、CPU100；无网络/gh/upload/子进程、无科学重跑。
2. 收齐后逐 original proposal 读取 rank、奇异值、实际范数/失败分支与 repair CPU，逐 final tree 给 7+1 文字分层、合法路径/内容分布和 oracle 原数值。仅解析已保存字节，不补造未保存反事实 payload。
3. 目前只能确知固定根修正不能保证全部反馈路径质量严格增加。哪条实际路径导致 −1/6132、哪些 root±1 或末 text 路径有冲突，须由 tree 原字定位，不能从汇总编造。
4. ROOT/control 的 root-neighborhood/反馈锚推导应作为独立后继；24 或更多锚不能机械沿旧 full-row-rank EQ 门，不可把该门拒绝称一般 margin 不等式不可行。即使把文字 mu 提到 1，现有严格内容门下一轮也会因文字饱和拒绝。该数学边界须保留，不能悄悄降低接受条件。

本报告不修改冻结模型、tree、四臂、四轮、eval 或资源。真实执行、正常 H 原件接收由 ROOT 完成；作者只做 Git/原字/JSON/有理数据核，0 候选/AST/模型/H/ref。
