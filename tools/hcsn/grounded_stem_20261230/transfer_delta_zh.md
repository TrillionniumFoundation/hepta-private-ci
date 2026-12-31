# 主线六组增量与 Predictor 接入条件

[31c959d1 至 150d8673](https://github.com/TrillionniumFoundation/hepta-private-ci/compare/31c959d1f5e25e6bd8399aba1e321dad7fbd489d...150d86734f323326bdee2cc64099614ad49a31c8) 有连续 44 个单亲提交。始末树仅 `research/ndu_portfolio_continuation_20261229/` 变化，全部新增。[传输协议第 19–34 行](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/150d86734f323326bdee2cc64099614ad49a31c8/research/ndu_portfolio_continuation_20261229/physical_kernel_transfer_theory_v1/SOURCE_REVIEW_PROTOCOL_V1_ZH.md#L19) 将执行权固定为 DENY_ALL。六份最新审阅均限定在数学或源码，未提交实际模型训练、资格运行或部署结果。

## 证据范围

[清单](transfer_delta.tsv) 固定 92 件、76 种 Git blob，共 680,214 字节和 13,746 行。逐件核对 UTF-8 字节数、行数、SHA-256 与 Git blob。按原件记录，六个入口继续钉住另 86 条路径，重复内容仍按路径计。主线 `codex-rs` 和 `tools` 树保持原对象。未见新的 Hepta Neuron、Cell、RSI 执行接口、PFT 或 Theta Theory 合同。论文中 θ 泛指可变参数。下表的审阅项数是原文记录，不能用来统计实际执行例数。

| 分组 | 文件 | 最新审阅项 | 本轮影响 |
|---|---:|---:|---|
| joint_mass_sensitivity_v1 | 29 | [30](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/150d86734f323326bdee2cc64099614ad49a31c8/research/ndu_portfolio_continuation_20261229/joint_mass_sensitivity_v1/ROOT_INDEPENDENT_SOURCE_REVIEW_V2.json#L279) | 精确有理方向导数的实现和独立参考。还缺正式验收入口 |
| physical_kernel_transfer_theory_v1 | 7 | [20](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/150d86734f323326bdee2cc64099614ad49a31c8/research/ndu_portfolio_continuation_20261229/physical_kernel_transfer_theory_v1/ROOT_INDEPENDENT_MATHEMATICAL_REVIEW_V1.json#L202) | 给出了跨版本迁移校准和净价值比较的条件，缺真实生成器证据 |
| exact_finite_belief_qualification_v2 | 43 | [24](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/150d86734f323326bdee2cc64099614ad49a31c8/research/ndu_portfolio_continuation_20261229/source_drafts_v1/exact_finite_belief_qualification_v2/reviews/ROOT_QUALIFICATION_DELTA_REVIEW_V2.json#L165) | 许可推进到元数据冻结阶段。实际更新调用记录为零 |
| belief_mass_adjoint_v2 | 7 | [10](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/150d86734f323326bdee2cc64099614ad49a31c8/research/ndu_portfolio_continuation_20261229/theory_drafts_v1/belief_mass_adjoint_v2/DELTA_REVIEW_V2.json#L251) | 修复零支持和参数共同变化的正则性前提 |
| ctmc_uniformization_transfer_v1 | 3 | [32](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/150d86734f323326bdee2cc64099614ad49a31c8/research/ndu_portfolio_continuation_20261229/theory_drafts_v1/ctmc_uniformization_transfer_v1/reviews/INDEPENDENT_MATH_REVIEW_V1.json#L262) | 已知有限生成元的有界截断与导数误差。尚无合格 HIA 算子 |
| exact_semigroup_rare_moments_v1 | 3 | [15](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/150d86734f323326bdee2cc64099614ad49a31c8/research/ndu_portfolio_continuation_20261229/theory_drafts_v1/exact_semigroup_rare_moments_v1/ROOT_INDEPENDENT_MATH_REVIEW_V1.json#L96) | 真实末状态的稀有变化统计界。未获得自然条件独立样本 |

## 哪种编辑可以继承旧证据

[物理分布和预测分布](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/150d86734f323326bdee2cc64099614ad49a31c8/research/ndu_portfolio_continuation_20261229/physical_kernel_transfer_theory_v1/PHYSICAL_KERNEL_TRANSFER_V1_ZH.md#L7) 分开记账。对旧真实条件分布的同时覆盖集合，仅在选择后仍有效的映射和误差下才能传输。同一真实观测与费用合同、全部合法动作和联合后继一致时，[坐标双射](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/150d86734f323326bdee2cc64099614ad49a31c8/research/ndu_portfolio_continuation_20261229/physical_kernel_transfer_theory_v1/ENCODER_HCSN_VALUE_TRANSFER_V1_ZH.md#L21) 可以保留价值，本身没有质量增益。粗化须证明同类旧状态推送后行律一致或给出新的占据混合。细化后的新行无法由旧总计唯一恢复。这和 Predictor 新增用户轮数分段的分母约束一致。保留原子记录后仍需预冻结分区、有限菜单同时覆盖或其他选择有效证明。

[HCSN 条件耦合](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/150d86734f323326bdee2cc64099614ad49a31c8/research/ndu_portfolio_continuation_20261229/physical_kernel_transfer_theory_v1/ENCODER_HCSN_VALUE_TRANSFER_V1_ZH.md#L50) 要求相同可见历史和动作、对全部相关分支有效的状态扰动常数，以及完整的实际联合发射分布界。持续 context、reset、首达、阈值和停止事件都要纳入。不同的确定输出即使只差极小量，两点质量的总变差仍为 1。若实际执行仅取量化标签，应另外测量离阈值的余量或跨阈值概率。[历史归一化边界](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/150d86734f323326bdee2cc64099614ad49a31c8/research/ndu_portfolio_continuation_20261229/physical_kernel_transfer_theory_v1/PHYSICAL_KERNEL_TRANSFER_V1_ZH.md#L168) 还要求两个版本的目标历史质量都为正。仅凭 NLL、Brier、校准均值、遗憾界或参数距离，无法决定下一代实际执行的合法性。

[严格净增益](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/150d86734f323326bdee2cc64099614ad49a31c8/research/ndu_portfolio_continuation_20261229/physical_kernel_transfer_theory_v1/ENCODER_HCSN_VALUE_TRANSFER_V1_ZH.md#L156) 要在同一有效事件、同一任务、真实费用和完整可行策略下满足新下界严格大于旧上界。尚未纳入的误差必须先扣除，不重复扣费。缺新解码输出、物理映射、停止分支或费用时，保留 UNKNOWN，不能用旧模型回放填补。[限制条件](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/150d86734f323326bdee2cc64099614ad49a31c8/research/ndu_portfolio_continuation_20261229/physical_kernel_transfer_theory_v1/SOURCE_REVIEW_PROTOCOL_V1_ZH.md#L69) 还指出旧 Completion-TV 算子不直接覆盖一般加权或多面体集合。

## 两条程序路径的界限

1. [单步有限后验](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/150d86734f323326bdee2cc64099614ad49a31c8/research/ndu_portfolio_continuation_20261229/source_drafts_v1/exact_finite_belief_qualification_v2/PRE_RUN_PROTOCOL_V2_ZH.md#L7) 复用的三件运行源码与本组 [belief_mix.py](belief_mix.py) 钉住的 f1ed9b4 逐项同字节。N≤8、A≤8、Y≤16 和 64 位输入概率上限原样保留。以前的多次单点先验分解没有因此变成一次正式单步资格。[原核](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/150d86734f323326bdee2cc64099614ad49a31c8/research/ndu_portfolio_continuation_20261229/source_drafts_v1/exact_finite_belief_qualification_v2/science_repo/exact_finite_belief_v1/exact_update.py#L95) 仅在 UPDATED 时可提出新状态。零支持实际观察仍是 SUPPORT_MISMATCH。
2. [元数据入口](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/150d86734f323326bdee2cc64099614ad49a31c8/research/ndu_portfolio_continuation_20261229/source_drafts_v1/exact_finite_belief_qualification_v2/freeze_qualification.py#L115) 需要 41 件清单内容与草稿、审阅两件本体，共 43 件原始文件。草稿 SHA-256 为 `0c3c15eca8a2870a6cdd48a5bbd167a891a8742841b16188c23a43f6d808293a`，审阅为 `1e475d14779d84b4fa70e82c4f3455823b457658aa60b7116df1537472223c5b`。[V2 差异审阅](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/150d86734f323326bdee2cc64099614ad49a31c8/research/ndu_portfolio_continuation_20261229/source_drafts_v1/exact_finite_belief_qualification_v2/reviews/ROOT_QUALIFICATION_DELTA_REVIEW_V2.json#L165) 接受最终留存期限和首错诊断修复。原历史两件缺失元数据依然缺失。还需 AST 与导入闭合、运输和环境核定、唯一一次 8 项功能加 20 项拒绝、候选输出先封存再做 8 次整数参考，最后同时核验实际退出与归档。没有做这些运行。
3. [联合质量伴随](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/150d86734f323326bdee2cc64099614ad49a31c8/research/ndu_portfolio_continuation_20261229/theory_drafts_v1/belief_mass_adjoint_v2/BELIEF_MASS_ADJOINT_V2_ZH.md#L129) 在参数与分支质量共同变化时要求评价函数对后验和参数联合连续。新生分支不能一律用零梯度。[directional_moments](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/150d86734f323326bdee2cc64099614ad49a31c8/research/ndu_portfolio_continuation_20261229/joint_mass_sensitivity_v1/science_repo/joint_mass_sensitivity_v1/core.py#L65) 只接受声明的单动作、至多四状态四观察、固定二次评价函数。需要对实际 HCSN 的 b、K 和方向 db、dK 单独给出依据。没有接上完整 NDU 逆函数、策略切换或全图训练。
4. 依 [输入验证](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/150d86734f323326bdee2cc64099614ad49a31c8/research/ndu_portfolio_continuation_20261229/joint_mass_sensitivity_v1/science_repo/joint_mass_sensitivity_v1/contract.py#L84)、[分支计算](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/150d86734f323326bdee2cc64099614ad49a31c8/research/ndu_portfolio_continuation_20261229/joint_mass_sensitivity_v1/science_repo/joint_mass_sensitivity_v1/core.py#L48) 和 [独立多项式参考](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/150d86734f323326bdee2cc64099614ad49a31c8/research/ndu_portfolio_continuation_20261229/joint_mass_sensitivity_v1/qualification_reference/polynomial_reference.py#L94) 的循环逐项复算最大正例的纸面计数。候选为 1170 + 4 × 278 + 39 = 2321，参考为 4 × (16 × 11 + 12 + 16 × 27 + 17) + 21 = 2569。两者单位不同。预算 1500 时第 1501 次尝试落在第二分支的 96 次质量计算之内。[8 正例、18 拒绝例的计划](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/150d86734f323326bdee2cc64099614ad49a31c8/research/ndu_portfolio_continuation_20261229/joint_mass_sensitivity_v1/QUALIFICATION_PLAN_V1_ZH.md#L7) 和上述计数均未在此执行。

## 连续动态与采样

[有限 CTMC](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/150d86734f323326bdee2cc64099614ad49a31c8/research/ndu_portfolio_continuation_20261229/theory_drafts_v1/ctmc_uniformization_transfer_v1/CTMC_UNIFORMIZATION_TRANSFER_V1_ZH.md#L112) 要求固定时钟和统一区间速率，概率尾界用 J+1，导数尾界用 J。虚拟自环不增加决策层。[HIA 范围](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/150d86734f323326bdee2cc64099614ad49a31c8/research/ndu_portfolio_continuation_20261229/theory_drafts_v1/ctmc_uniformization_transfer_v1/CTMC_UNIFORMIZATION_TRANSFER_V1_ZH.md#L214) 仍缺已知物理生成元、首达对应、位宽和序列化预算的实际算子。[末状态统计](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/150d86734f323326bdee2cc64099614ad49a31c8/research/ndu_portfolio_continuation_20261229/theory_drafts_v1/exact_semigroup_rare_moments_v1/EXACT_SEMIGROUP_RARE_MOMENTS_V1_ZH.md#L121) 的充分缩放为固定有限模型和总时长下 nΔ/log(8J/α) 趋于无穷，这里的 J 是固定条目总数。每行须有条件独立同分布的完整末状态样本。隐藏起点混合、无跳转的随机发射、样本后选及未观测路径费用均可能破坏条件。对话窗口计数不能直接转用这一界。

## 复验

本轮在 V8 对 GitHub 插件逐件回读的原文字节执行 [校验器](transfer_delta_check.cjs) 的纯函数。清单改一字节和候选 core.py 增一字节均被拒绝。未运行独立 Node 进程、Python 或上游科学模块。源码计数是手工展开后的独立整数复算。命令中的 MAIN_TREE 指向固定主线工作树，当前目录保留本组四件。

~~~sh
set -eu
sha256sum -c transfer_delta.sha256
test "$(git -C "$MAIN_TREE" rev-parse HEAD)" = 150d86734f323326bdee2cc64099614ad49a31c8
test "$(git -C "$MAIN_TREE" rev-list --count 31c959d1f5e25e6bd8399aba1e321dad7fbd489d..HEAD)" = 44
git -C "$MAIN_TREE" diff --shortstat 31c959d1f5e25e6bd8399aba1e321dad7fbd489d HEAD
node transfer_delta_check.cjs "$MAIN_TREE"
~~~
