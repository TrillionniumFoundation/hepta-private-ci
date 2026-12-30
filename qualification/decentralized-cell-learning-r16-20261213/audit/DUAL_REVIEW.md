# R16 query-dual 残差细化的独立二审

审阅日期：2026-12-13（America/New_York）。审阅对象：hepta_r16/dual_guard.py、POSTHOC_PROTOCOL.md、posthoc_refine.py、posthoc_results.json、相关测试和原始拒绝面板。二审未修改研究源码，未重跑原八组合，也没有重新拟合36个查询的候选。

## 结论

query 方向残差界的代数成立；整数实现的严格比较和精确并列规则保守。浮点 solve 只产生待验证提案，不是 oracle。单线程、调用期间状态不变是明确的实现前提；本实现没有并发原子快照资格。

原36个 Q24 拒绝全部保留在独立 posthoc 记录中。36项均先复现原拒绝，随后获得 dual 证书；没有剩余拒绝，没有改变记录中的拟议动作。二审独立只读检查确认了选定集合无遗漏、无重复、来源哈希一致、原预测产物未变、事件/phase/live-row 数一致、CPU 会计精确相加。通过范围仅为这些条件和记录一致性，不是业务效用、泛化、整体训练加速或部署验收。

一项计时执行偏差已明确披露并完成复核：协议要求分项 CPU/wall，实际只有分项 CPU 和总体 wall；源与输入验证/加载在计时前，最终结果序列化/写入在计时后。最终 POSTHOC.md 的“执行相对协议的偏差与排除项”及 README 均如实记录这些限制，冻结协议未被倒改。

## 1. 保守界的独立推导

同一精确快照中，设 G=λI+XᵀX，λ>0，T=XᵀY，W*=G⁻¹T。候选为 Q/D，D>0，R=GQ−DT。对 query x、拟议动作 a 和竞争动作 b，令 r=R_a−R_b、m=xᵀ(Q_a−Q_b)。双侧数值提案为 S/E，E>0，精确残差 e=GS−Ex，中心 c=Em−Sᵀr。

先有 D xᵀ(W*_a−W*_b)=m−xᵀG⁻¹r。因 G 对称且 Ex=GS−e，

DE xᵀ(W*_a−W*_b)=c+eᵀG⁻¹r。

由 G≽λI，误差绝对值至多 ||e||₂||r||₂/λ。因此 c>0 且

c²λ²>(Σ e_i²)(Σ r_i²)

严格保证真实差值为正。D、E 为正，乘除不改变排序。代码用严格 >，没有从界相等推出严格顺序。

若 c=0 且误差平方界为0，则真实差值精确为0；只有拟议索引小于竞争索引才通过该并列。所有竞争类逐项通过，才确认 first-index argmax。该条件充分而非必要，可以保守拒绝，不保证任何正确动作都能高效取得证书。

## 2. 实现与拒绝保留

- G 的下界来自验证后的有界二值 live-row 状态、正 ridge 和合法撤回，不来自浮点 Gram 的数值估计。
- primal numerator/residual、dual numerator/residual、中心与平方界均为精确整数。有限 binary64 通过 as_integer_ratio 转录为 dyadic。数值 solve 的精度不进入接受假设。
- 原先成功的 decision 不改写；只处理未确定 query。q24_exact 目标仍是原理想 ridge 动作，不是 Q24 网格最优或业务正确性。
- 初版 witness 与 moments 两次读取没有原子一致性保证；最终 docstring 与协议已明确 single-threaded / state unchanged 前提。并发学习使用仍须另做一致快照。
- 非有限、错误形状及已列明的数值异常保持 action=None，并记录 primal_proposal_rejected 或 dual_proposal_rejected reason。
- 原拒绝重现失败保留 original_refusal_not_reproduced，不计为成功，也不删行。
- driver 先按冻结 abstention_ids 选行并比对原 statuses==0；每组断言 attempted==original_refusals，每行保存 width/profile/phase/row_id/event/live_rows/action/reason/重现标志。
- float_resolve 只写入 float_diagnostic 与分歧计数，未进入接受条件。

二审提供的严格边界案例已纳入作者 test_posthoc_contract.py：λ=1，唯一样本 x=(1,0),y=0，query=(0,1)，候选 [[.5,0],[0,1]]，零 dual 提案。理想 query 两类分数均0，拟议类1错误；平方界正好相等，必须拒绝。测试还保留 primal/dual 异常和原拒绝不重现的结果。二审未重复执行这些作者测试。

## 3. 原面板与事后选择

二审先独立只读提取全部原结果中的 -1，确认与 abstention_ids 一致，记录在 dual_expected_panel.json。随后以该独立面板核对新结果：

| 批宽 | binary64_exact 原拒绝 | q24_exact 原拒绝 | 新证书 | 新结果剩余拒绝 |
| --- | ---: | ---: | ---: | ---: |
| 1 | 0 | 8 | 8 | 0 |
| 8 | 0 | 15 | 15 | 0 |
| 64 | 0 | 7 | 7 | 0 |
| 256 | 0 | 6 | 6 | 0 |
| 合计 | 0 | 36 | 36 | 0 |

POSTHOC_PROTOCOL.md 如实说明先看到批宽1、Q24的8个拒绝才提出细化，其他组合当时仍在完成；metadata 也标记 adaptive development selection。因此不能称为新泛化面板或独立任务效果验证。

driver 仅重建选定时刻：加入时在 alive 更新前预测，撤回时先移除 ids 再预测。二审重新遍历同一固定事件流，只验证每个 case 的事件、成员和 live-row 数，没有执行候选求解或证书重放。全部36项一致。

## 4. 成本与不能外推的结论

| 项目 | CPU 秒 |
| --- | ---: |
| 精确状态重建 | 9.589390703 |
| primal 浮点 fallback | 0.012989966 |
| 原拒绝重现 | 0.104729065 |
| dual 细化 | 0.148201292 |
| 其余计时内开销 | 0.392684989 |
| 总计 | 10.247996015 |

总体 wall 为10.341100602秒。分项与其余开销精确相加等于总体 CPU。只有一次计时。原完整实验成本仍需保留，不能把0.148秒 dual 子步骤当作全部附加成本，更不能从36个事后选定行推导整体训练加速。

记录范围：初始原结果读取、源/测试/协议哈希验证、load_inputs 发生在 started 之前；最后结果 JSON 序列化/写入在结束计时之后。分项没有 wall。该范围差异应在事后说明中明确记录，不能倒改已冻结协议来掩盖差异。

## 5. 已完成的独立只读检查与版本

机器可读回执为 dual_review_checks.json，scope 为 read-only panel/result/event/cost consistency; no candidate fit or certificate replay：

- 36个 case，0遗漏，0重复，集合精确等于原拒绝面板。
- 全部原预测 NPZ 的 SHA256 与先前记录一致；原 results.json 未变化。
- 最终 source、runner、protocol 文件 SHA256 与新结果 metadata 一致。
- 每个原 event、phase、row membership 和 live_rows 一致。
- 总 CPU 等于所有分项加 other_cpu_ns，后者非负。

| 对象 | 核对的 SHA256 |
| --- | --- |
| 原 results/results.json | aad1b56d52838ca22ac2e55b37f811516ca84936e60dec7a5956dde9d800484e |
| posthoc_results.json | 38182c144fee0d3b622f74068de48ef4149cde63595a3e3c0d101e6968741efd |
| dual_guard.py | da39c1c91aae5038da1a824ed27c95e342808f883092a53781f8d3e32c8654bc |
| posthoc_refine.py | 5337cda23cae56b8f0181760ef8c4443df7fe6e5d2f7f2ab65202a3843942992 |
| POSTHOC_PROTOCOL.md | 79c70dc92fd4ce23d2321e2f33fb3bf21b3b9f22d234151918c753916957d504 |
| 原 PROTOCOL.md | de4b0311a04bce0050523b031dd7f7fa65a9a2c9bccfee1bb93f45924f68d6bb |
| 原 residual_guard.py | 03c2efcd0eb7a7a34401e04247aa2b93a450b564ac05b8a68008322beacd8227 |
| 原 replay.py | a7b454f62499e5692f79cb34fa920aa6fceb25f16297d6454087faa76138094d |

第一次拟执行只读检查时，exec-server transport disconnected 导致命令在创建进程前失败，没有产出通过记录。环境恢复后，重新发起相同只读检查并成功完成；本报告的 PASS 仅指恢复后已执行的检查。

本审阅不提供业务效用、泛化、原生16动作 CellHead 集成、分布式并发状态、FinalUse 或共识资格。
