# Hepta NDU 联合输出控制：V8 研究进展与可执行方法

**本页记录 V7 之后已实际完成的工作和仍在执行的工作。** 原全仓结构、历史训练、已有外部验证和原始负结果见 [全仓审计](OUTPUT_PORTFOLIO_AUDIT_ZH.md)。本次重新读取的 main 仍为 `8ff72549f6972c29fa4466e1b77be918ad353b83`；各旧全树计数保持其原快照范围。代码与证据持续提交到研究分支，PR #8660 保持 open、未合并。

## 1. 对原始研究问题的判断

encoder 给出联合生成过程的初始信息，NDU 评价整条生成与完成轨迹，动态控制分配后续计算、精修和停止：这条路线在思想与数学定义上成立。它同时包含生成模型训练和推理时的决策，不只是一层输出排序。

可迁移的 Merton 结构是状态、动态资源约束、控制、终端边界和动态规划。文字、声音、图片、视频之间的互补与冲突应进入联合转移核和共同终端评价；它们没有天然可加的金融份额。模态计算时间与随机风险暴露也需要各自的动力学。固定 HeptaNeuron 解析算子或局部 HIA 操作通过，不能单独证明完整生成系统全局最优。

训练与推理分别写成
\[
H_0^\theta=E_\theta(x;M_{in},M_{req},q,B_0),\qquad
Y_t=G(H_T)+\int_t^T g(H_s,Y_s,Z_s,a_s)ds-\int_t^T Z_s\,dW_s,
\]
\[
\max_{\theta,\phi}\mathbb E_{x\sim\mathcal D}
[Y_0^{\theta,\pi_\phi}(H_0^\theta(x))].
\]
初态还须保留公开历史、完成义务、剩余资源、偏好及模型版本。推理固定参数后求合法反馈控制；训练改变 encoder、生成转移与控制网络。一般递归 NDU、原仿射 NDU 和固定风险参数的 entropic 子族分别管理。[连续条件模型与独立审阅](continuous_output_portfolio_20261222/v1/)

有限联合核、充分状态、可拼接政策和完整菜单下，可以讨论 Bellman 全局最优。共享参数网络的可实现性、连续模型适定性、真实后端误差和训练的非凸性仍有各自的条件，不能由一次有限控制验证一并消去。

## 2. 严格成本约束已经找到真实可行参数更新

后继严格方向实验保持三个 seed、每个八个步长槽、k-major 次序、第一次五门同时通过就停止。实际运行 16 次，13 次仅 pixel 门失败，接受 7103/k4、8207/k5、9301/k4；另八槽按原规则没有运行。

| seed | 根净 CE 增量，展示近似 | 平均物理路径 MAC 增量，展示近似 | 条件 CE 确定下降的输入 |
|---|---:|---:|---:|
| 7103 | +2.165325728e-10 | −4.497204868e-7 | 396/512 |
| 8207 | +8.892026108e-11 | −1.820369769e-7 | 440/512 |
| 9301 | +1.891377112e-10 | −3.919600395e-7 | 402/512 |

五门为根净 CE 严格增加、平均 quality 非减、平均 pixel error 非增、四分之一参考 Armijo、精确期望路径 MAC 非增。全部判定沿用精确有理数与向外区间。三者平均 correctness 略降；原门没有 correctness 条件，也没有逐输入质量保证。上述结果是固定 512 条训练输入上的总体改善。[完整保存结果核验与三个原 SUMMARY](strict_endpoint_retained_closure_20261222/revision_02/retained_results_v2/)

原科学 child 退出 0，但外层 H `1a2a69c1e46-d253-18aff` 因收尾文件计数错误实际退出 1：显式 expected set 和实际库存均为 678，旧硬编码计数却仍为 676。原后续 size/deadline 门没有执行。此失败及 1,919,665,000 B 原树保留。

独立只读核验 `1a2a6c99788-d253-190fa` 已退出 0、终态与双 EOF 完整，读取 4,929,597,937 B、完成 3317 次完整文件读取，核 678 原文件两遍及所有来源身份。它闭合保存结果的独立核验，没有把原 H1 改写成 H0，也未重跑原科学实验。

原 16 次试验实际新增调用 16,544 次、Dense 6,292,768 次、forward MAC 10,592,931,840；本段新增 reverse 为 0，上游 4,608 次 reverse API 保持计费。求解与验证消耗的计算，和策略分布下的一条推理路径的期望 MAC 是两项不同的量。

## 3. 小收益已有可核的分解

### 3.1 原 64 维参考空间的约束压缩

精确对偶分解已实际执行并发表，H `1a2a6e11108-d253-19447` 退出 0、双 EOF 完整。20,787 个受检 Fraction 结果、最大 7,124 位，六个原输入首末一致；没有新模型、梯度或 LP。[实际对偶分解](root_reference_dual_budget_20261222/v1/actual_result_v1/)

设弱约束旧问题
\[
V=\max_{\|d\|_\infty\le r,\,Ad\ge0}a_0^\top d
=\min_{\lambda\ge0}r\|a_0+A^\top\lambda\|_1.
\]
三个 seed 的 V 仅为无约束盒上界的约 2.75%、1.69%、2.99%。当前接受步的参考预测约占同半径弱约束最优值的 49.84%、49.97%、49.65%。差额可精确分为未用盒空间与约束裕量占用；后一项主要来自 MAC 参考约束。这是旧 64 维线性参考的分析，不是实际非线性网络的全局上界。

### 3.2 上下文风险项

固定上下文概率 p、风险参数 5，记每个上下文的条件 CE 为 C_i：
\[
J=-\frac15\log\sum_i p_i e^{-5C_i},\quad
w_i=\frac{p_i e^{-5C_i}}{\sum_jp_je^{-5C_j}},\quad
\Pi=\sum_i p_iC_i-J=\frac15D_{KL}(p\|w).
\]
因此实际增量满足 \(\Delta J=\Delta\operatorname{mean}(C)-\Delta\Pi\)。

保存区间的精确后处理 H `1a2a6f2b3af-d253-196b7` 已退出 0、双 EOF 完整。三 seed 的风险项增量分别消耗平均条件 CE 增量的约 91.28%、93.82%、89.00%。它解释了平均条件 CE 改善到根 CE 改善之间的差额，尚未识别具体哪些输入主导风险权重。[实际风险分解](context_risk_decomposition_20261222/v1/) · [比例区间的正分子条件修正](context_risk_decomposition_20261222/v1/CONTEXT_RISK_CORRECTION_ZH.md)

LP 约束占用与风险项属于不同分解，不能把上述百分比相乘当作独立因果贡献。风险倾斜权重 w 也不是结算物理 MAC 的 q+ 概率律。

## 4. 下一方法：扩展有价值的控制维度

E96 在原 image_refiner 末层 64 个 bias 之外增加首层 32 个 bias。它保持 encoder 与原上游表，改变 I/TI 图像、I 后 actor 和 IT 文本。E80 增加 encoder 的 16 维 bias，会改变上游与路由，因此必须使用完整叶期望成本；不能沿用 E96 的窄成本恒等式。[参数图与扩块推导](expanded_control_block_20261222/v1/)

对新增盒 \(\|u\|_\infty\le\rho\)，新行 b_0、B：
\[
V_{ext}(\rho)=\min_{\mu\ge0}
\{r\|a_0+A^\top\mu\|_1+\rho\|b_0+B^\top\mu\|_1\}.
\]
令 \(\Lambda_*\) 为全部旧最优对偶，则
\[
V_{ext}(\rho)=V
\iff\exists\mu\in\Lambda_*:\ b_0+B^\top\mu=0.
\]
一个保存对偶的残差非零不能证明扩块有收益。

进一步定义
\[
\Gamma=\min_{\mu\in\Lambda_*}\|b_0+B^\top\mu\|_1.
\]
整个旧最优对偶面可由一个已核旧 primal 点的 slack、互补与箱边界符号线性刻画；当前只涉及三个对偶变量。Gamma 与联合切锥问题对偶。正的有理可行方向可构造严格正参考收益及正半径 rho_0；最优见证给出小半径区间内 \(V_{ext}=V+\rho\Gamma\)。更便宜的充分条件是找到 \(Bz=0,b_0^\top z>0\)。[完整充要条件、反例和有限半径构造](expanded_control_block_20261222/strict_gain_v1/)

这些条件指导接下来的算法选择。它们不保证 binary64 实际存储步、曲率、q+ 量化和原五门通过。特别是零空间方向不增加三个参考约束的一阶裕量，仍可能遇到此前实际 pixel/MAC 的边界二阶效应。

E96 四核心已全文审阅并发表，包括同图三次 reverse 同时返回 64+32 梯度、原 64 维精确相等门、锚定成本的精确 dyadic 延拓和旧对偶投影。主审 与独立审阅均未发现核心的确定阻断。完整 driver 的逐行复现、输入读取和恢复层已全文审阅并发表；独立 owner 与有限资格继续接线，新梯度尚未执行。[四核心及独立审阅](e96_reference_projection_20261222/core_v1/)

计划仍为三 seed×512 图、4608 次新 reverse，原 64 维每行 moment/梯度、320 叶字值及 hidden 输入身份必须逐项复现。成本新 32 维使用原同一 STEP600 的 output weight；旧成本切片相等本身不能验证这个新乘子。核心静态计数为 67,875,840 次 dyadic 操作及 1,135,929 次受检 Fraction；实际时间、IO、driver 附加算术与反向费用另计。

## 5. 分阶段 CE 评价真实对照已完成

新 revision_02 先完成全部 512 行的 quality、pixel、物理 MAC；三项全过后才计算 CE 与 Armijo。便宜门失败时 CE 保持 not_evaluated，错误保持 failed_incomplete。原 24 槽、五门与首过顺序不变，本轮没有加入 baseline forward 缓存。

88 项资格实际通过；装配、metadata、完整源码发布与 prelaunch 均已 actual0。124 件冻结文件通过完整路径映射在同一提交 `25bf188261c28bd02aff01ad4dbac23101ae6a3a` 的正常 ref 下逐件核全文、长度、SHA256 与 Git blob；实际 git ls-remote 随后确认该提交。[完整冻结映射](endpoint_efficiency_20261222/revision_02/frozen_publication_v1/) · [真实准入与 prelaunch](endpoint_efficiency_20261222/revision_02/frozen_publication_v1/actual_admission/)

科学任务 `1a2a70903b1-d253-199f6` 已实际退出 0，持久化终态、stdout 842 B 与 stderr 0 B 的双 EOF 均完整。外层 RESULT 779901 B 已全文核 SHA。原16次试验顺序、三个选点、8192对逐行廉价指标、16384次概率与 Dense 输入输出字节，以及三个接受候选的全部五门均与旧原件一致。13个廉价门拒绝的候选 CE 保持未评价；1536对输入完成 CE。

CE interval 调用从32800降至6150，exp interval从229376降至43008，均减少81.25%；forward仍为10592931840 MAC，新增 reverse仍为0。child墙钟本轮观测从1152.319205251s降至1055.683494932s，约8.39%；child CPU从1148.255241524s降至1050.602776919s。父端历史比较另耗160.597061390s墙钟、155.285345063s CPU；其与保存数组重折叠计时有重叠，不能再次相加。258个旧原件共516次完整读取2738673056 B，未重跑旧模型。

完成最终 RESULT/MANIFEST 写入与实际库存扫描的外层区间为1231.718831708s，728件、1920733006 B。这里只报告一次真实比较及精确计数，不据此宣称重复基准上的稳定加速；728件大体积原件仍在绑定主机保存。完整外层结果、库存与主审比对随本次发布。[真实对照结果](endpoint_efficiency_20261222/revision_02/actual_result_v1/)

## 6. HIA 的可用位置与下一实际入口

普通 worker 的真实 12+4 已完成，H `1a2a6d41e46-d253-19274` 退出 0、双 EOF 完整：12 个字值案例、24 Reference、24 Native、4 个非法 ABI 拒绝、5 个真实 SMT 查询。全部 499 原件已逐成员比对、打包并正常 ref 全文读回。baseline 与 candidate 的 Core/ELF 相同，评价 outcome=unchanged。[真实 12+4 与全部原件](hia_repaired_word_isolated_workflow_20261222/v1/actual_result_v1/)

这些结果使 HIA 可用于有明确输入、返回和生命周期的控制部件。下一事务绑定真实 JointLowCost STEP600 的 21 个参数/缓冲角色、119864 B，计划以正常 lease 做 64 字替换、隔离副本提交及 64 字逆向恢复，并检查全部角色字节。它不执行完整模型 forward，也不提供硬件或整批原子 CAS。

原上下文的 180000ms 总预算已经过期。新入口通过正常 context、Core verify、emit、machine verify、evaluate、adopt 取得新绑定；原 context、created_ns、journal 和 receipts 不修改。新预算覆盖准入及完整 128 字事务，不以复制旧 store 重新计算旧期限。

revision_02 尚未派发。独立静态审查发现其最终文件库存门未计入最后两件元数据，可能超出协议 2048 件上限；正在 create-only 后继修订中增加实际最终计数检查。原语法检查通过与这个语义缺陷同时保留。新真实模型事务、全模型 HIA 后端和全局 NDU 部署收益仍各自等待实际结果。

## 7. 原件、资源与验证范围

六旧失败诊断的两代 26 原件共 31,918,133 B 已完整发表。主审 全文读回 163 分片并重组 31,948,800 B USTAR，SHA256 为 `05e63a0c817ee384d799104434da8583de91a508997a561609d452f1b81b0eb8`。全部 178 件分组发布后正常 ref 核同。v1 的算术预算失败、r2 的保存数据重折叠成功和六原科学候选拒绝均保留。[全部原件和原失败结果](hard_mac_six_failure_diagnosis_20261222/results_v1/)

Colab 原诊断 `5e92790d-ceae-4cf4-b47e-47f96a344d76` 仍为 UNKNOWN，Kaggle OAuth 的未知效果也保持原身份。现有 Colab status 路由可能补交已持久化的取消意图；空 inventory 或 FIXED_RUNTIME_NOT_FOUND 均不能证明原脚本停止。没有重放未知任务或更换账号来替代原回执。可执行的有限工作在当前已绑定 ROG 环境继续。[原 UNKNOWN 的源码恢复边界](omni_fulltext_20261222/provider_cuda_copy_v1/original_unknown_source_review_v1/)

ba1f 完整模型任务实际 exit1，首错是 official-reference CUDA 目录的来源/权限门。326 原件及失败证据已经完整发表；离线 78 案例、318 检查不能代替真实 GPU 科学任务通过。完整四模态 encoder/codec、同步、联合评价与模型 checkpoint 后续执行继续保留为独立出口。[ba1f 完整原件](omni_fulltext/ba1f_complete_evidence_v1/)

本轮输入绑定仍是已使用的 512 条训练数据，没有新未曝光保留集 pin。历史报告中的 USPS2007 已曝光，可用于预先固定候选的外部分布复测；应如实记录这个角色，不能重新称为首次独立测试。既有公开外部结果不自动继承到这次严格三候选。

## 8. 当前推进顺序

分阶段真实比较和全部终态已收齐。接着完成 HIA 后继源和真实模型副本事务，同时完成 E96 的逐行新梯度与旧切片复现。随后用精确零空间或全部旧对偶面诊断决定新控制块是否提供参考增益，再独立冻结新候选与实际端点。原五门、负结果和真实费用继续保留。

已曝光外部分布的复测与未曝光保留集资格分别处理；真实四模态后端、一般递归 NDU 与完整训练优势也各有实际出口。上述进展持续以可复查源码、推导和真实实验结果推送 GitHub。
