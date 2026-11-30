# Hepta 模块证据与剩余阻断矩阵

日期：2026-11-30。用途：供最终综合报告引用的证据审计。本文只读取已保存的源码、实际报告和公开安全汇总；没有访问新鲜样本质量、恢复或重发未知进程，也没有新增模型、DP、训练或求解调用。

## 结论与证据边界

本研究已经关闭若干局部问题：原 Renewal 的事件语义被实际检查过；特定算子实现错误有真实修复；固定表示上的若干权重编辑有完整原件和价值证书；当前 ScaleNet、Laya 的真实权重比较也确有已完成结果。尚未关闭的是这些结果之间的适用边界，以及从固定历史样本上的改进到独立确认、实际服务采用和交易收益的最后几层。不能将研究 DAG 的 NDU、检索的 R@10、Laya 的 NLL 或纯算子误差当作同一种最终收益。[E01](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/5669aa349fde9eb0b6692dbfaa55a1b9897f6e69/tools/hcsn/wsp_event_semantics_20261105/execution_r1/run/RESULTS.json) [E09](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/c98dcf4d116ef5a06cb82c3d2bf32579c2b44f35/research/scalenet-complete-comparison-20261130-v1/README.md) [E16](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/e39e80efe94ef5eb1f446ada35c5bde4e2f422dd/qualification/wsp_renewal_f64_rays_results_20261130/README.md) [E21](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/576c34307f0b8adad2e12fe01b5da7f99132444c/qualification/wsp_laya_actual_low_rank_audit_20261130/README.md)

特别纠正三种容易产生的误读：

- **First-Passage/Reset 与 Call/Panic 并非从未做过实验。** PR4840 有同一组五个 Renewal checkpoint 的实际事件诊断；PR6744、6958、7067 有不同历史模型的训练消融；PR6750 有真实 reset 引用别名错误的代码修复。这些记录不能证明当前 ScaleNet 的每项 proposed causal intervention 已执行，更不能合成一次 weights-only 修复成功。[E01](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/5669aa349fde9eb0b6692dbfaa55a1b9897f6e69/tools/hcsn/wsp_event_semantics_20261105/execution_r1/run/RESULTS.json) [E03](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/b5bed98f9db33eede1afe065e2812bffd462ca09/qualification/hcsn_research_review_20261119/README.md) [E04](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/4939bf7cbefaae9f9f71533b36580c6b81327e45/qualification/hcsn/campaign_audits/hx-wall-20261119/README.md) [E05](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/0307d62f4d4226a979692cb4420746e8c84af0d4/qualification/hcsn_flow_integration_v1/RESULTS.md) [E06](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/3492e35a40737512760409452ac461de5d84465b/qualification/hcsn_closure_20261124/RESULTS_CLOSURE_ZH.md)
- **ScaleNet 当前两份独立实际比较不是我们自己的 7634 DRAFT。** PR7676 与 PR7706 绑定相同的两份原 checkpoint；它们已有实际结果，应完整保留。我们单独准备的两阶段 owner/causal/full-BP 源资格不能替代或覆盖这两条执行身份。[E29](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/e4f71f4971ed347fbe46f8ea9aa862f707142403/qualification/wsp_scalenet_owned_study_20261130/PROTOCOL.json)[E07](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/6891c810e221202ab43106873e1b6537e142f80a/qualification/wsp_scalenet_original_audit_20261130/PUBLIC_SUMMARY.json) [E09](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/c98dcf4d116ef5a06cb82c3d2bf32579c2b44f35/research/scalenet-complete-comparison-20261130-v1/README.md) [E10](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/2d34c37aead2a9aa2a97ac462a74f1c4820ea4a6/research/scalenet-affine47552-20261130-v1/REPORT.md) [E11](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/2d34c37aead2a9aa2a97ac462a74f1c4820ea4a6/research/scalenet-affine47552-20261130-v1/PUBLIC_EVIDENCE.json)
- **Fresh 四臂确认仍不能给统计结论。** 最后完整协调的是 103 个已保存批次、6,592 个世界；103–127 的唯一续跑在执行通道断开后为 UNKNOWN。所有 128 批闭合之前没有运行家族统计，也没有查看中期质量。[E20](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/6b6984ef3a8bcc0a3d7e041ce12bc833cdcd56bb/qualification/wsp_fit53_primary64_confirmation_20261130/evidence/resource_pause_and_storage_v1/PUBLIC_STATUS.json)

本文采用五类证据：源码/数学证明；制造或算子控制；实际 checkpoint 诊断；实际任务质量比较；完整部署/经济结果。前一类通过不自动升级后一类。所有“通过”均限定到所列模型、数值实现、样本和权限范围。

## 一、模型身份与参数映射

| 研究对象 | State / 算子实际含义 | 可编辑 learned tensor 或已声明编辑族 | 不应混同的量 |
|---|---|---|---|
| Renewal 五父模型，fit 11/23/37/53/71 | 85 维输入由 43 个公共量、33 维有限 CTMC mass、9 个 endpoint bank 值组成；48 维 tanh 表示加常数形成 H49。有限 CTMC 为 31 个内部状态加两个 refractory 状态，恢复为指数等待后的 reset 注入。 | 本次 Q147 为 WAIT、READ、REPAIR 各一行 49 个 F64 参数；第四行 Belief49 与全部 nonhead 冻结。另一 B49 实验编辑第四行并保护原 Q147。原物理 law 的参数在这些 head 实验中受保护。 | 33 维 mass 不是任意连续 Brownian/reset-history 的完整状态；它对当前有限、无记忆 CTMC 的目标才有规定语义。CALL/PUT 类终端分数不是另两行独立参数。[E24](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/def96748960a30eaf917bd43a368cfddddfd547f/tools/hcsn/wsp_20261122_next/semantic/joint_deploy.py) [E25](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/36e9ddd099e09688593bccf2c32d1dfabc39ac99/tools/hcsn/digital_joint_20261102/joint_law.py) |
| 当前 ScaleNet 两个 4,200,045-byte PT | 三个输入映射、两个宽 346 的 cell、mean/last 汇聚、692×64 投影 P、三个 16 维归一化 head。cell 内 equity/put bank、reset 分布以及“先发 mark、后推进物理状态”的顺序由源程序和 buffer 决定。 | 原 PT 共 30 个 F32 tensor：17 个参数、13 个 buffer。full-BP 的原比较固定 P；后续 47,552-word 族显式开放 P/W/c。模型源中的 reset 释放常数和操作顺序并非可直接编辑的 learned tensor。 | 两父全部 17 个 learned tensor 都不同；full vs noprice 不是保持其他权重不变的单通道因果消融。修改执行顺序、释放常数或隔离 reset 注入属于新的算子/程序实验。[E07](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/6891c810e221202ab43106873e1b6537e142f80a/qualification/wsp_scalenet_original_audit_20261130/PUBLIC_SUMMARY.json) [E08](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/8d5d2f98522dc714db70d47c9dab848aa1a84fcd/qualification/wsp_scalenet_repair_boundaries_20261130/PROOF.md) [E09](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/c98dcf4d116ef5a06cb82c3d2bf32579c2b44f35/research/scalenet-complete-comparison-20261130-v1/README.md) [E10](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/2d34c37aead2a9aa2a97ac462a74f1c4820ea4a6/research/scalenet-affine47552-20261130-v1/REPORT.md) |
| 真实 HeptaTrader / Laya | 冻结基础模型加 2,379 个 adapter 因子；实际 scorer 与 ACT/ESCALATE wrapper 有各自的输入、缓存、预算和标签时序。 | 六个 factor tensor，分布在 scorer.1、scorer.3、act_head.2；最后一行的受限族已有单独不翻类证书。 | Laya 的 PRICE 分类与 ACT/ESCALATE 不等于 Renewal 的 Belief/Q/NDU，也不等于金融 Call/Put 算子。[E21](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/576c34307f0b8adad2e12fe01b5da7f99132444c/qualification/wsp_laya_actual_low_rank_audit_20261130/README.md) [E22](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/11f12ddd7beccd23ef5aae070025ea5abd2de1ef/qualification/wsp_laya_last_row_certificate_20261130/PUBLIC_SUMMARY.json) |

当前 ScaleNet 两父的完整 SHA256 为 full：79afa01977a492080f97022849071cdb5af9e29abea5445a7a51301a3de1fdd3；noprice：b454fc2115e0be1b5df7e2ac0d7a2ad2e638a178fcad989e7b7601261e267a19。原完整源为 434c0cab40491d6049b44ee74d3b7ab57b07bd2676d2a6e365a7f2caf96ae3bb。后文两个当前 ScaleNet 实验使用的是这一身份，不是旧 HX、小型 sensor 网络或 AVText 变体。[E07](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/6891c810e221202ab43106873e1b6537e142f80a/qualification/wsp_scalenet_original_audit_20261130/PUBLIC_SUMMARY.json) [E09](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/c98dcf4d116ef5a06cb82c3d2bf32579c2b44f35/research/scalenet-complete-comparison-20261130-v1/README.md) [E10](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/2d34c37aead2a9aa2a97ac462a74f1c4820ea4a6/research/scalenet-affine47552-20261130-v1/REPORT.md)

在 Renewal 源中，四个 raw logit 的前三项分别是 WAIT/READ/REPAIR，第四项生成 \(p=1/(1+\exp(-\operatorname{clip}(\ell_B,-700,700)))\)。六个动作分数固定为 \((0,\ell_W,\ell_R,\ell_{repair},1-2p,2p-1)\)。因此编辑 Q147 不直接编辑 Belief，也不新增独立的 Call/Put tensor。当前 ScaleNet 的 inp/fb 等 learned 映射决定状态输入与反馈，equity/put/reset 属于原 bank/buffer 与执行规则；P 原先是固定 buffer，47552 实验开放它是显式扩大的参数族。[E24](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/def96748960a30eaf917bd43a368cfddddfd547f/tools/hcsn/wsp_20261122_next/semantic/joint_deploy.py) [E08](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/8d5d2f98522dc714db70d47c9dab848aa1a84fcd/qualification/wsp_scalenet_repair_boundaries_20261130/PROOF.md) [E10](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/2d34c37aead2a9aa2a97ac462a74f1c4820ea4a6/research/scalenet-affine47552-20261130-v1/REPORT.md)

## 二、七模块 blocker 矩阵

| 模块 | 已证数学 / 算子层 | 已有真实 checkpoint 或任务结果 | 仍未关闭，及最小下一依赖 |
|---|---|---|---|
| **State** | 原 Renewal 输入分解、CTMC 构造和真实 target 已有源身份；当前 ScaleNet 的状态更新、bank 读出与 mark 先后顺序有明确源证明。 | 全 160 个原图、72,374 行的完整 417-byte 决策键审计找到 9,731 个重复组，记录的最优动作集合交均非空。没有发现这种严格别名冲突。当前 ScaleNet 的原 PT/源审计已完成。[E13](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/8337fc87326f5024dd2e2f5ecf871b17a405bcfc/qualification/wsp_recorded_oracle_full_alias_20261130/evidence/actual_20261130/RESULT.original.json) [E07](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/6891c810e221202ab43106873e1b6537e142f80a/qualification/wsp_scalenet_original_audit_20261130/PUBLIC_SUMMARY.json) | “无严格别名冲突”不证明线性 head、共享参数、球内可实现性或初始最优值。需要分别考虑表示能力、实际可达性与约束几何；不能由该阴性审计宣布 state 无缺陷。当前 ScaleNet 的末时刻物理变量不可影响已发 mark 是结构事实，是否应改变取决于任务时序，尚无该改法的质量成功证据。[E08](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/8d5d2f98522dc714db70d47c9dab848aa1a84fcd/qualification/wsp_scalenet_repair_boundaries_20261130/PROOF.md) |
| **First-Passage / Reset** | 同一有限 CTMC 上 endpoint、首次命中、累计进入次数和 reset 次数是不同量；sensor REPAIR 与 latent reset 是不同操作。旧 reset 保存引用导致历史事件变化的实现缺陷确已修复。[E01](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/5669aa349fde9eb0b6692dbfaa55a1b9897f6e69/tools/hcsn/wsp_event_semantics_20261105/execution_r1/run/RESULTS.json) [E03](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/b5bed98f9db33eede1afe065e2812bffd462ca09/qualification/hcsn_research_review_20261119/README.md) | 原五父 320 TRAIN 初态、2,880 个 endpoint/strict-first-hit 比较均有差异；320 个失败 READ 状态的同 tick REPAIR 保持 mass/bank，却改变 Q、Belief 和 READ 合法性。独立 transient/ODE 复核通过限定范围。[E01](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/5669aa349fde9eb0b6692dbfaa55a1b9897f6e69/tools/hcsn/wsp_event_semantics_20261105/execution_r1/run/RESULTS.json) [E02](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/5669aa349fde9eb0b6692dbfaa55a1b9897f6e69/tools/hcsn/wsp_event_semantics_20261105/independent_semantic_review_r3/REVIEW.md) | 这些不证明当前 endpoint target 错误，也不证明替换成 first-passage 能改善 NDU。当前 ScaleNet 的固定初态 reset 注入干预、最后 tick/tick0 干预尚缺该预注册实际 checkpoint 的完整质量闭包；源路径或制造控不补这个缺口。[E08](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/8d5d2f98522dc714db70d47c9dab848aa1a84fcd/qualification/wsp_scalenet_repair_boundaries_20261130/PROOF.md) |
| **Call / Put** | Renewal 两终端分数由一个 Belief 经固定公式产生。当前 ScaleNet 的 price bank 使用明确的 equity 与 matched perpetual-American-put；历史 HX Call/Panic、value/risk 的定义并不相同。[E24](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/def96748960a30eaf917bd43a368cfddddfd547f/tools/hcsn/wsp_20261122_next/semantic/joint_deploy.py) [E08](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/8d5d2f98522dc714db70d47c9dab848aa1a84fcd/qualification/wsp_scalenet_repair_boundaries_20261130/PROOF.md) | 历史 Call/first-hit 特征、value-risk feedback、Call/Panic drift 的实际消融存在，未显示对应优势。当前 ScaleNet 两父及其直接编辑/BP 比较已执行，但不是隔离 E/P 通道的单因素因果试验。[E04](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/4939bf7cbefaae9f9f71533b36580c6b81327e45/qualification/hcsn/campaign_audits/hx-wall-20261119/README.md) [E05](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/0307d62f4d4226a979692cb4420746e8c84af0d4/qualification/hcsn_flow_integration_v1/RESULTS.md) [E06](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/3492e35a40737512760409452ac461de5d84465b/qualification/hcsn_closure_20261124/RESULTS_CLOSURE_ZH.md) [E09](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/c98dcf4d116ef5a06cb82c3d2bf32579c2b44f35/research/scalenet-complete-comparison-20261130-v1/README.md) | 尚无证据表明在当前同一 PT、其他状态固定时，指定 Call/Put 因果修改带来稳定任务增益。算子函数正确和金融 PnL 有效是两层不同门。 |
| **Belief** | 对固定 continuation/STOP，修终端方向与修置信度影响不同：方向改动可保持动作类别和占据，置信度会改变继续/停止权衡。 | 新原 160 世界 SIGN/CONF/FULL 因子诊断完整：SIGN 无负世界；CONF 24 个负世界；FULL 21 个负世界。另 B49 单次 QP 五父均因固定 fallback cap 弃权，无候选 head/DP。[E12](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/8036d6cafafe86ce1dd02b1698c6ccc41b0e4fc0/qualification/wsp_renewal_posterior_factorial_20261130/evidence/actual_20261130/ACTUAL_SUMMARY.json) [E14](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/5598c8ebd6adaa8c6b535d537626d69d2ea649b6/qualification/wsp_renewal_b49_actual_results_20261130/SAFE_AGGREGATE.json) | SIGN 诊断使用原 graph.posterior，不是已编译的 B49 权重修复；B49 弃权不证明不可行。需要同父可序列化候选、原球/保护门、真实 strict/DP 和独立确认。后续弱安全 LP 草稿不能被记成已执行。 |
| **Continuation Q** | 固定 B 的合法最小索引 winner 与 Bellman 目标可精确定义；aligned target 的尺度处理有数学依据。原球中 joint upper 不可同时达到的必要行证书，与现有 incumbent 是否最优是不同问题。[E26](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/da594f3fd431b338c8a1ffde101d35d6e845e345/qualification/wsp_fit53_full657_proof_audit_20261130/ARITHMETIC_READBACK.json) | 五父 RAW/ALIGNED × DIRECT/GD128：20 个编辑臂均改善自己的二次目标，却均降低历史 mean NDU。原生注册链在 fit53 单图达到同 native fixed-B 初值上界，事务和逆恢复实际通过。[E15](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/db34f49060ff7553106bfb6a3e309857d9f31a01/qualification/wsp_renewal_fixed_b_calibration_results_20261130/README.md) [E19](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/f4a2e77f0883aa90f1705994541ca83ce065ac1f/qualification/wsp_registered_fixed_b_actual_20261130/RESULT.original.json) | LS 更优不推出 NDU 更优；原生单图不证明原 NumPy parity 或多世界泛化。固定 B、原数值/必要性前提下，1.14R 仍不足达到 joint upper；这不意味着所有改进都不可能，也不证明更大球已可行。[E27](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/54e3014a29d1d308ba4ea90478b8ec6a4b3d271e/qualification/wsp_fit53_expanded_radius_20261130/evidence/actual_20261130/RESULT.original.json) |
| **NDU** | ordered-F64 目标、exact-DAG PDI 和共享 alpha 四射线界分开处理；已有真实补偿例，不能把逐状态 A≥0 当必要条件。 | fit53 历史 32 GEN 的 RAW_DIRECT α=1/8：mean +0.006254811763615，8 世界改善、0 退化、24 不变。随后在明确数值前提下证明该候选达到四条既定射线全部有限 F64 alpha 的最优值，非全 147 维最优。[E16](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/e39e80efe94ef5eb1f446ada35c5bde4e2f422dd/qualification/wsp_renewal_f64_rays_results_20261130/README.md) [E17](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/e39e80efe94ef5eb1f446ada35c5bde4e2f422dd/qualification/wsp_renewal_f64_rays_results_20261130/NEGATIVE_ADVANTAGE.json) [E18](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/4e1ed7fdc25bb0df2ac71bab6a600c4b89da4449/qualification/wsp_affine_ray_bound_20261130/event_sweep_v4/evidence/README.md) | 新鲜 IID/OOD 对照四臂仍 UNKNOWN 后缀，尚无全家族统计。历史 GEN 搜索和有限射线最优均不等于新样本效益，更不是交易 PnL。[E20](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/6b6984ef3a8bcc0a3d7e041ce12bc833cdcd56bb/qualification/wsp_fit53_primary64_confirmation_20261130/evidence/resource_pause_and_storage_v1/PUBLIC_STATUS.json) |
| **真实 Laya / live wrapper** | 原 adapter 与数据时序身份已认证；固定 earlier-path/特征/球的 last-row 族，84 行、1,008 个比较均有严格不翻 PRICE 类下界。 | 已完成的 12 臂真实 CPU 比较改善部分 NLL，但 PRICE argmax/ACT 不变；DIRECT 与 proxy-GD 的所选 adapter 字节相同。当前 live 的一次保存快照显示无新 admitted/running job、行情不可用。原件锚点见第五节。[E21](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/576c34307f0b8adad2e12fe01b5da7f99132444c/qualification/wsp_laya_actual_low_rank_audit_20261130/README.md) [E22](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/11f12ddd7beccd23ef5aae070025ea5abd2de1ef/qualification/wsp_laya_last_row_certificate_20261130/PUBLIC_SUMMARY.json) | 受限族不翻类不代表全模型无可改进方向。实际采用仍受完整 wrapper、未泄漏时序数据、资源、可用行情、授权执行和经济评价约束；当前没有部署收益或正 PnL 结论。共同 A/B 证书的新独立读回仍 UNKNOWN。[E23](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/11f12ddd7beccd23ef5aae070025ea5abd2de1ef/qualification/wsp_laya_joint_factor_20261130/OBSERVED_RESULT.md) |

## 三、First-Passage、Reset 与 Call/Put：实际做过什么

### 3.1 原 Renewal 的语义已经实际核过，结论不是“所有 target 都错了”

PR4840 的五份 gzip checkpoint 与当前五父逐 SHA 一致。实际比较使用每父 64 个旧 TRAIN schedule，共 320 初态，3 个 horizon × 3 个 threshold，得到 2,880 个比较。所有 endpoint 与 strict-first-hit 差异均超过 2×10⁻⁸。以 tick6、K=0 为例，均值约 0.49506465 与 0.88802365，相差约 0.39295901。源 target 是 deadline6 处严格正号事件，包括提前 submit 对同一终点的预测；bank 也是 endpoint 的严格阈值概率。严格上方与严格下方的和还会因边界原子小于 1。[E01](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/5669aa349fde9eb0b6692dbfaa55a1b9897f6e69/tools/hcsn/wsp_event_semantics_20261105/execution_r1/run/RESULTS.json)

原 generator 已含 endogenous reset：第一次下/上边界命中概率、expected boundary entries、expected reset departures 和 refractory occupancy 各有独立定义。320 个已到达失败 READ 状态中，sensor REPAIR 清 broken、改变公共 charges 与动作合法性，而同 tick 的 latent mass/bank 原字节保持相同。这证明把 REPAIR 直接解释成“物理粒子立即 reset”不符合原程序；它没有证明模型需要另一种物理 reset 才能解决原任务。独立 reviewer r3 的 transient/ODE 最大残差约 1.315×10⁻¹³，属于该有限 CTMC 数值复核，不是连续 Brownian 任意历史的严格外包证明。[E01](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/5669aa349fde9eb0b6692dbfaa55a1b9897f6e69/tools/hcsn/wsp_event_semantics_20261105/execution_r1/run/RESULTS.json) [E02](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/5669aa349fde9eb0b6692dbfaa55a1b9897f6e69/tools/hcsn/wsp_event_semantics_20261105/independent_semantic_review_r3/REVIEW.md)

因此下一步若提出 first-passage/history 特征，必须先声明新的可观测事件和任务目标。不能把未来随机真实终点标签当作当前状态应当可确定恢复的信息，也不能因为 endpoint 与 first-hit 不等就宣布 endpoint 模型错误。

### 3.2 历史真实实验清单

| 已执行研究 | 实际干预与样本 | 结果与可用范围 |
|---|---|---|
| PR6750 / 原修复源 PR6748 | Atom/Flux 保存 reset Tensor 引用，之后 inplace 修改会改变历史事件；两处 clone 修复。原前向误差 0.55 / 0.08598435087199 降到 0，VJP [1,2] 保留；真实 reset 控制及旧兼容门通过。 | 已关闭特定实现 bug。它修改程序，不是对当前五父或 ScaleNet 只改权重；旧长实验不能被事后标成使用修复后内核。[E03](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/b5bed98f9db33eede1afe065e2812bffd462ca09/qualification/hcsn_research_review_20261119/README.md) |
| PR6744 HX 固定时间实验 | 两个合成任务 × 六臂 × 三 seed，共 36 fits；Call 为 equity/V，risk 为 first-passage probability。HX 小替身不含当前完整 density/reset/refractory cell。 | 真实完成，dual 特征没有胜过 gate/GRU；固定时间下更新次数不同。该阴性属于此模型/任务。[E04](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/4939bf7cbefaae9f9f71533b36580c6b81327e45/qualification/hcsn/campaign_audits/hx-wall-20261119/README.md) |
| PR6958 flow integration | UCI occupancy 的因果 16-window，45 trials，真实 finite-state flow 与 no-feedback/drop-value-risk/tanh 等对照。value 是冻结 policy continuation，risk 是 interval-first-event。 | full HCSN MSE约 0.079779；no-feedback约 0.065905；drop-value-risk约 0.073444；small Transformer约 0.033770。未证明 feedback/解析 value-risk 提高质量，也不是金融 Put 消融。[E05](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/0307d62f4d4226a979692cb4420746e8c84af0d4/qualification/hcsn_flow_integration_v1/RESULTS.md) |
| PR7067 dual-training-v1 | zero/call/panic/both 四臂 × 三 seed，N8、512 次更新；Call QVI gradient 是滞后 drift 项，Panic 是 prior first-hit 概率。 | accuracy 约 88.704% / 88.411% / 88.346% / 88.314%，无臂胜过 zero。12 臂属完整 177 fits 中的预声明子集，不能将其叫当前 ScaleNet matched-American-put 消融。[E06](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/3492e35a40737512760409452ac461de5d84465b/qualification/hcsn_closure_20261124/RESULTS_CLOSURE_ZH.md) |
| 当前 ScaleNet 源/机制边界 | 真正的 equity/put bank、先 mark 后 transition、reset 初始分布与后续注入的双用途已有源证明；固定 signal HALF/DOUBLE/POS 研究及观察记录需按其独立身份解释。 | 当前本文已核的公开报告没有把建议的 E/P 干预、reset±、最后 tick physical 干预当作已完成的同一实际实验。新 causal_probe 的五个制造控制仅用 width2 人工数据；其实际 checkpoint/source/profile 绑定为 null，width346 原件调用为 0，必须与原 checkpoint efficacy 分开。[E28](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/fcc92e73c7162bd56c60ee91850d0a01206c58ac/qualification/wsp_model_causal_probe_20261130/PROTOCOL.json)[E08](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/8d5d2f98522dc714db70d47c9dab848aa1a84fcd/qualification/wsp_scalenet_repair_boundaries_20261130/PROOF.md) |

当前 ScaleNet 的“最终 tick physical 后状态变化但 pooled mark 不变”是执行图路径限制。把 transition 移到发 mark 前，或让最后状态参与汇聚，会改变模型程序。reset buffer 又同时影响初始 live 与注入分布；只改变注入且保持初始 live 的研究干预，需要明确的内部干预接口。它们都不能悄称为原权重空间中的 tensor 赋值。[E08](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/8d5d2f98522dc714db70d47c9dab848aa1a84fcd/qualification/wsp_scalenet_repair_boundaries_20261130/PROOF.md)

### 3.3 当前 ScaleNet 已完成的质量比较必须完整保留

**PR7676：** 两父 × ORIGINAL/TRAIN_MEAN center × 三训练方法 × 三 order seed，共 36 trials；step128 是主端点，step32 是次端点。4/36 通过固定 DEV 规则：full/original/FULL_BP 三个 seed 全部通过，full/original/SCALE_AWARE_BP 一个通过。full/original/FULL_BP 的三 seed 平均 DEV R@10/MRR 较 KEEP 提高；历史 held R@10 约 0.0205 对 0.02026667，但 MRR约 0.01162852 低于 0.01184659。两个 TRAIN 选择的有限 grid 直接编辑均失败 DEV。60 个 grid 点和 batch24 BP 的 negative-gallery/计算预算不同，不能据耗时直接宣称公平加速。[E09](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/c98dcf4d116ef5a06cb82c3d2bf32579c2b44f35/research/scalenet-complete-comparison-20261130-v1/README.md)

**PR7706：** 后续显式开放 P/W/c 的 47,552-word 族，足以在实数代数下表达任意三个指定的 affine readout；这不是原 F32 分解逐字等价定理。两父的十个优化端点全部增加原 TRAIN InfoNCE，全部失败 DEV。Direct ridge 在所有六个同目标二次问题上优于 GD128，却没有任务质量优势。原报告保存完整 source/result/outer commitments；本审计还取得公开数学和 owner packet，与 PUBLIC_EVIDENCE 中的完整 source SHA 相同。[E10](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/2d34c37aead2a9aa2a97ac462a74f1c4820ea4a6/research/scalenet-affine47552-20261130-v1/REPORT.md) [E11](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/2d34c37aead2a9aa2a97ac462a74f1c4820ea4a6/research/scalenet-affine47552-20261130-v1/PUBLIC_EVIDENCE.json)

这两个实际负结果排除了本次固定候选/目标/训练设置的成功，不能排除其他表示或优化目标；也不能用它们代替 First-Passage/Reset/Put 算子修复的因果证据。

## 四、Belief、ContinuationQ 与 NDU 的结果不能互相替代

### 4.1 Belief 的“方向”和“置信度”有不同后果

新 posterior 因子诊断对 160 个旧 GEN 世界保留 KEEP，使用 graph.posterior 构造 SIGN、CONF、FULL。原 strict-F64 utility 字均值为：

| 臂 | 160 世界均值 | 比 KEEP 退化的世界数 |
|---|---:|---:|
| KEEP | 0.2377466527289763 | — |
| SIGN | 0.2383131793284697 | 0 |
| CONF | 0.23735753747879315 | 24 |
| FULL | 0.23831429802046555 | 21 |

全部输入、326-member archive 和 3,680 arrays 独立读回通过；160 cached-head 与 640 policy DP 是实际工作量，0 encoder。SIGN 改正方向、保留幅度时可保持行为类别/占据；CONF/FULL 改幅度可以改变付费继续行为。因此“更接近真实 posterior”不自动等于更高决策效用。以上是 oracle 诊断，尚没有把 SIGN oracle 逐状态值编译为一份通过 B49 球与保护门的网络。[E12](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/8036d6cafafe86ce1dd02b1698c6ccc41b0e4fc0/qualification/wsp_renewal_posterior_factorial_20261130/evidence/actual_20261130/ACTUAL_SUMMARY.json)

另一个强充分 B49 cell 实验有五次真实单次 solver 调用，但均触达原 dependent-row exact fallback support cap 后弃权。没有输出候选，候选 head/DP 为 0，全部 KEEP。将其写成“B49 数学不可行”或“信念模块修不好”均不成立。[E14](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/5598c8ebd6adaa8c6b535d537626d69d2ea649b6/qualification/wsp_renewal_b49_actual_results_20261130/SAFE_AGGREGATE.json)

### 4.2 更小的 Q 拟合损失不能当作 NDU 优化

RAW/ALIGNED × DIRECT/GD128 的五父固定-B 对照共 20 个编辑臂，均改善自己的 quadratic loss，均降低各父的 mean NDU；所有十个 DIRECT 数值 KKT 检查通过且 loss 优于对应 GD。聚合 KEEP约 0.23774665；RAW_DIRECT约 0.18249660；RAW_GD约 0.16989875；ALIGNED_DIRECT约 0.18080248；ALIGNED_GD约 0.16623559。这是相同目标、同初始化、同 147 球的实际负结果。[E15](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/db34f49060ff7553106bfb6a3e309857d9f31a01/qualification/wsp_renewal_fixed_b_calibration_results_20261130/README.md)

对 fit53，完整 657 行必要约束的旧非负 multiplier 有 48 个正支持行，证明原球不可能同时满足 joint-upper 所需条件。46 行删减 relaxation 的 exact primal 确实存在，但它违反被删掉的原行 591、596，因此不能用它推翻完整系统证书。新范围证明进一步确认原 RHS 在扩大坐标包络内有效，固定 1.14R 仍被排除，必要半径比例下界至少 1.143692592902710。证书不证明临界或更大球可行，不证明 incumbent 已最优，也不是无半径 Farkas 不可行性。[E26](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/da594f3fd431b338c8a1ffde101d35d6e845e345/qualification/wsp_fit53_full657_proof_audit_20261130/ARITHMETIC_READBACK.json) [E27](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/54e3014a29d1d308ba4ea90478b8ec6a4b3d271e/qualification/wsp_fit53_expanded_radius_20261130/evidence/actual_20261130/RESULT.original.json)

旧定量 fixed-B 全局 gap 约 3.47×10⁻²⁰，属于 stored exact-DAG，不是已越过 ordered-F64 舍入后的可观测增益保证。应保留这一很小的量级，不能把严格正数包装成实用差距。[E26](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/da594f3fd431b338c8a1ffde101d35d6e845e345/qualification/wsp_fit53_full657_proof_audit_20261130/ARITHMETIC_READBACK.json)

### 4.3 已有真正历史 NDU 改进，但独立确认仍未结束

fit53 的 α=1/8 候选完整 HEAD 为 1568 bytes / 38f5053e221f69c041b89dfc7de6df62f2c6ca88ff2f6096a9bf5c2034199cf2；MODEL 为 162370 bytes / 1263fca2868ff54750f04ad1b2c7ae8573397ba28704b9fa530d9f0188470466。32 GEN 的平均由 0.224402678680369 提高到 0.230657490443984；8 改善、0 退化。fit11/23/71 虽各有 mean-best 提升，却违反预声明 worst≥−0.05 门而选 KEEP；fit37 不变。没有事后挑掉负世界。[E16](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/e39e80efe94ef5eb1f446ada35c5bde4e2f422dd/qualification/wsp_renewal_f64_rays_results_20261130/README.md)

它包含实质的局部负 advantage 补偿：world47 的 node467 贡献约 −0.13889906，后续正贡献约 +0.18603520，总 exact 改善约 +0.04713613，残差为 0。量级不是 10⁻¹⁶ 的舍入噪声。这解释了为何 A≥0 是有用的充分安全条件，却不能作为完整 NDU 搜索的必要筛选。[E17](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/e39e80efe94ef5eb1f446ada35c5bde4e2f422dd/qualification/wsp_renewal_f64_rays_results_20261130/NEGATIVE_ADVANTAGE.json)

后续共享 alpha envelope、事件 partition 和 incremental ordered-DP 证明了四条既定射线全有限 F64 alpha 的 upper=lower：
1063719923726071029 / 4611686018427387904。
它依赖明确的 literal49 score 与有序 F64 运算前提，覆盖原 32 GEN，不能提升为全部 147 参数全局最优。[E18](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/4e1ed7fdc25bb0df2ac71bab6a600c4b89da4449/qualification/wsp_affine_ray_bound_20261130/event_sweep_v4/evidence/README.md)

原生 MCP 的一图编译、stored-radius/argmax、initial-attainment、整 gzip 逆恢复和 owner 边界已实际通过；同 native 单图初值约 0.1708727867→0.2790407909。原记录同时明确 independent quality=false、original NumPy parity=false、old five-parent gate=0/5 unchanged。这是原生事务/同-profile 数值证书成功，不能借用成五父 NumPy 端到端已通过。[E19](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/f4a2e77f0883aa90f1705994541ca83ce065ac1f/qualification/wsp_registered_fixed_b_actual_20261130/RESULT.original.json)

## 五、真实 Laya 与 live wrapper

### 5.1 实际 12 臂比较：有 NLL 改善，没有决策改善

该实际实验的完整原件保存在 原授权私域。公开后续证书绑定其内层 196-member archive：8,273,897 bytes / d3ba1b0d2efec6c77a1f8c00fe2765ca3d0ff234e57b23908d5485831bc75432，原 RESULT：633,155 bytes / 8af319ba1edfeec7ddc51482b9744e5a8c68af02837d33351e37b6ec71b4564d。完整外包 8,413,471 bytes 是另一个对象，不与内 ZIP 混用。PR7679 仅是 factor-execution/margin 理论与制造控制，不能用作 12 臂实际锚点。[E22](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/11f12ddd7beccd23ef5aae070025ea5abd2de1ef/qualification/wsp_laya_last_row_certificate_20261130/PUBLIC_SUMMARY.json)

以下实际汇总由主审从完整原件取得；本轮没有重开私有数组或复跑：

| 输入形态 / 臂 | TRAIN NLL | 10 个 purged 历史行 NLL | 正确分类数 |
|---|---:|---:|---|
| RAW KEEP | 2.3504296748074505 | 2.425763370899392 | 1/32；0/10 |
| RAW DIRECT = proxy-GD（所选字节相同） | 2.339327094831637 | 2.410720639076854 | 不变 |
| COMPACT KEEP | 2.2862351556062395 | 1.8191091438250797 | 2/32；4/10 |
| COMPACT DIRECT = proxy-GD（所选字节相同） | 2.2774302807472306 | 1.818522195391259 | 不变 |

Adam/gauge 臂也没有 PRICE argmax 或 ACT 改变。实际工作包括 152 次完整前向、184 rows、116 cache parity 与 36 selected full 验证；128 proxy-GD steps、384 neural backward，20 次应用、364 次 norm 拒绝后恢复。完整成本为 447.141265 CPU s / 249.066835263 wall s，其中 encoder 349.881194878 CPU s 已包含在总数，不能重复相加。先前 layout assert 失败 7.527779 CPU s、0 forward 另保留。DIRECT 没有被声明比 matched proxy-GD 更快。

原数据审计已确认：480 个未用于梯度的 primary 行中，470 与训练信息窗口重叠，只有 10 个 disjoint 历史行，0 个在全部已用标签之后的严格 prospective 行。因此上述 purged 行仍不等于真正未来收益验证。[E21](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/576c34307f0b8adad2e12fe01b5da7f99132444c/qualification/wsp_laya_actual_low_rank_audit_20261130/README.md)

### 5.2 不翻类证书关闭的是一个受限编辑族

固定 current B、earlier path、原 singleton G 和 effective-weight 球时，84 行 × 6 rival × 2 半径共 1,008 个 exact 比较均严格正。以下值直接取自固定-B 原 E22 PUBLIC_SUMMARY，而非后续 joint 扩大族：原 layer 球下 RAW/COMPACT 最低 margin 下界分别为 0.009624911363053577 / 0.03510245886917962；只保 global budget 的更大反事实球下分别为 0.003567188361490114 / 0.014088002008749606。证书明确计入原、新 F32 低秩与最后加法误差。它解释这些保存行上受限 last-row 方向为何只能校准概率而不能翻 PRICE 类；不覆盖新 G、其他层、任意 gauge、ACT 或实际交易收益。[E22](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/11f12ddd7beccd23ef5aae070025ea5abd2de1ef/qualification/wsp_laya_last_row_certificate_20261130/PUBLIC_SUMMARY.json)

共同 A/B 的后续扩大族实际观察到同样 1,008 个正比较，child exit0/reaped，6.023749 CPU s；随后独立读回通道失联。该扩展必须保留“结果已观察、独立完整读回 UNKNOWN”的状态，不能覆盖原固定-B 已闭合证书。[E23](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/11f12ddd7beccd23ef5aae070025ea5abd2de1ef/qualification/wsp_laya_joint_factor_20261130/OBSERVED_RESULT.md)

### 5.3 live 状态只是当时的观测

保存的 live 身份原件为 198,824 bytes / 81cda41a0781edc507700553ae6183b7225896418e96938bf921a74b30c4ca35。主审保存的当时观测为 RUNNING=0、ADMITTED=0、COMPLETED=114、FAILED=2；MemAvailable=7,723,470,848 bytes，低于 8 GiB 门；24 条 quote 中 usable=0，数据约 26.7 天旧。本报告不重新探测，也不把该快照说成此刻实时状态。

这些是服务/资源/数据门，不是神经元数学定理。即使某个 head 在研究任务上改进，仍需满足真实输入与服务身份、可用市场数据、正常授权/资源、风险和成本契约，以及前瞻评价；现有材料不构成生产采用或正交易收益证据。

## 六、最小后续依赖图

下图表达依赖关系，不授权任何新执行。已有完成部分应复用；UNKNOWN 必须先协调原身份，不能另起同一科学任务。

```mermaid
flowchart TD
    I["完整 checkpoint、源码、目标身份"] --> P["明确可编辑参数与受保护状态"]
    P --> N["实际数值、序列化与算子资格"]
    N --> G["固定历史任务质量与失败全部保留"]
    G --> F["原 Fresh 后缀身份协调"]
    F --> C["全128批保存后一次统计"]
    C --> D["真实 wrapper、行情、资源与授权"]
    D --> V["前瞻质量、成本及经济评价"]
    I --> S["新的 First-Passage/Reset/Put 假设"]
    S --> A["单独因果协议与真实 checkpoint 对照"]
    A --> G
```

最小操作次序如下：

1. **当前四臂确认：** 只协调原 103..127 continuation、owner/readback/保存 ACK。全部 128 批完整后才按原 fixed_statistics 一次计算；任何真实科学失败沿原停止规则处理，不能补抽世界、换候选或重复执行。[E20](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/6b6984ef3a8bcc0a3d7e041ce12bc833cdcd56bb/qualification/wsp_fit53_primary64_confirmation_20261130/evidence/resource_pause_and_storage_v1/PUBLIC_STATUS.json)
2. **算子因果研究：** 先从旧研究区分已做和未做的干预；对当前同一 PT 固定完整源码、可编辑参数、初态、reset 注入与 mark 观测时序。若修改程序，明确为程序/算子研究。数学路径证明不代替实际效益控制。[E03](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/b5bed98f9db33eede1afe065e2812bffd462ca09/qualification/hcsn_research_review_20261119/README.md) [E08](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/8d5d2f98522dc714db70d47c9dab848aa1a84fcd/qualification/wsp_scalenet_repair_boundaries_20261130/PROOF.md)
3. **新的权重方案：** 不再把减小同一个 surrogate loss、重复历史 Safe-Q 或已穷尽的四条射线当成新成果。新假设必须解释已有负结果和球/表示约束，再规定可序列化候选及完整质量门。[E15](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/db34f49060ff7553106bfb6a3e309857d9f31a01/qualification/wsp_renewal_fixed_b_calibration_results_20261130/README.md) [E18](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/4e1ed7fdc25bb0df2ac71bab6a600c4b89da4449/qualification/wsp_affine_ray_bound_20261130/event_sweep_v4/evidence/README.md) [E26](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/da594f3fd431b338c8a1ffde101d35d6e845e345/qualification/wsp_fit53_full657_proof_audit_20261130/ARITHMETIC_READBACK.json)
4. **真实服务：** 研究成功后仍需独立验证 live wrapper 的完整字节、输入时序与可用市场数据，再进入授权的前瞻评价。Laya 旧 10 个 purged 历史行和 Renewal GEN 不能充当未来交易结果。[E21](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/576c34307f0b8adad2e12fe01b5da7f99132444c/qualification/wsp_laya_actual_low_rank_audit_20261130/README.md)

## 七、成本、阴性与身份的统一记账规则

| 执行 | 已报告成本范围 | 不可重复累计或外推的部分 |
|---|---|---|
| Renewal SIGN/CONF | waited science 5.033566 CPU s；owner+science 5.593372 CPU s，原 final-write tail 由外终态另闭；只读 readback 0.673669561 CPU s。 | owner-inclusive 不是新增独立 science；160 cached-head/640DP 不能叫 0计算。[E12](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/8036d6cafafe86ce1dd02b1698c6ccc41b0e4fc0/qualification/wsp_renewal_posterior_factorial_20261130/evidence/actual_20261130/ACTUAL_SUMMARY.json) |
| Q147 五臂校准 | owner 25.629846 CPU s / 30.639147 wall s；只读读回 2.757975 CPU s。 | 20 个负质量臂、KKT 原 bool 和所有失败保留；0H 不等于 0head/DP。[E15](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/db34f49060ff7553106bfb6a3e309857d9f31a01/qualification/wsp_renewal_fixed_b_calibration_results_20261130/README.md) |
| 原五父四射线 | 五 owner 合计 107.490863 CPU s / 121.87973323 wall s；后续证明链单列。 | 2720 strict 与2720DP 是实际计算，不把 exact 复核说成新 forward。[E16](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/e39e80efe94ef5eb1f446ada35c5bde4e2f422dd/qualification/wsp_renewal_f64_rays_results_20261130/README.md) |
| 四射线全域证明 | event science 3.417752 CPU s；完整 reader 3.284782441 CPU s；此前 bound-refinement 非重叠 science 总计343.543441 CPU s。 | 既含此前失败与阶段时长，不能再与其每阶段相加制造更长工作时数。[E18](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/4e1ed7fdc25bb0df2ac71bab6a600c4b89da4449/qualification/wsp_affine_ray_bound_20261130/event_sweep_v4/evidence/README.md) |
| ScaleNet 36 trial / 有限 grid | 梯度3338.037719 CPU s /2525.846434 wall s；有限 grid50.302180 CPU s /53.321311 wall s。 | gallery 与计算预算不同；不是严格相同工作量的速度比较。[E09](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/c98dcf4d116ef5a06cb82c3d2bf32579c2b44f35/research/scalenet-complete-comparison-20261130-v1/README.md) |
| ScaleNet affine47552 | 新研究39.889449794 CPU s /57.128134411 wall s，0 encoder；复用的 pooled capture168.087931 CPU s单列。 | 新读出计算不能隐去旧特征成本；不重复计已保存的 encoder 工作。[E10](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/2d34c37aead2a9aa2a97ac462a74f1c4820ea4a6/research/scalenet-affine47552-20261130-v1/REPORT.md) |
| Fresh primary64 | 103批后 metadata 保留028..102外loop inclusive CPU2102.351614 s /wall2502.903872056 s；未知后缀和旧027保存helper未知成本均保留。 | 这些是运行/持久化范围，不是已知质量结果；不得以未知等待、配额或重复累计宣称已完成20小时科学工作。[E20](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/6b6984ef3a8bcc0a3d7e041ce12bc833cdcd56bb/qualification/wsp_fit53_primary64_confirmation_20261130/evidence/resource_pause_and_storage_v1/PUBLIC_STATUS.json) |

完整引用清单、逐文件 bytes/SHA256、证据层级和本次访问范围见同目录 EVIDENCE_CATALOG.json。原始报告的字符数没有被当作 UTF-8 bytes；目录中的大小来自本次完整 Git 文件字节。

本次审计只新增文档和读取既有 Git 对象。没有给任何模块新授 model-write、provider、promotion 或 production adoption 权限。
