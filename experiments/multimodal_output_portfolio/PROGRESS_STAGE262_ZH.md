# NDU 输出组合：截至阶段 262 的研究与实现进度

日期：2026-12-25，America/New_York。研究分支 `research/ndu-output-control-20261225-29c216`；持续研发 PR [#8806](https://github.com/TrillionniumFoundation/hepta-private-ci/pull/8806)。

## 1. 原目标与当前判断

encoder 将文字、声音、图像、视频映射到 forward 状态初值，再用全局递归 NDU 控制输出生成、模态选择、query 和计算预算，作为训练与推理框架在数学结构上可以成立。其核心是受控随机生成系统，不能仅凭 Merton 类比就得到闭式最优配置，也不能将有限状态最优策略直接等同于共享神经网络参数的全局最优。

已经落实的结构包括：输入和可见信息的状态接口、带费用的生成分支、递归 NDU 与外部 CE 风险预算、有限可见树上的精确优化部件、连续时间缩放和参数导数、局部 HIA 原生算子与来源绑定。原目标中的真实全模态收益、完整生成器受约束训练、自然条件 law 校准、reset/first-passage 理论及完整浮点 HIA 后端仍需实证和证明。不能把已有局部资格写成全部 blocker 已闭合。

## 2. 连续 NDU 已得到的训练导数

[阶段 257：完整参数梯度推导](https://github.com/TrillionniumFoundation/hepta-private-ci/commit/aff8358511f06df758b65dcf24e698bd4a74ec2d) 处理固定 Brownian 概率空间、固定可见 filtration 与终止时间上的
`X0=Eθ(input)` 和闭环 `dX=Bθ dt+Σθ dW`。递归 driver 为
`f=r−ρY−κY³−A|Z|²`，主结果使用固定正常数 A、非负有界 ρ/κ、有界 reward/terminal 和明确的光滑/Lipschitz 条件。

指数变换 `U=exp(−2AY)` 消去二次 Z 项，得到正区间内的 Lipschitz BSDE。完整参数切向包含 encoder 初值、策略经 state 与参数的导数、漂移和扩散导数、running reward 与 terminal head 导数。正区间延拓、差商收敛和原 Y/Z 导数恢复均在正文证明。物理伴随允许避免对每个参数分别解前向切向；改变扩散系数时不能只套漂移的 likelihood-ratio 公式。

内部递归 NDU 信用权重一般具有折扣/质量损失；外部 CE 梯度使用归一化的指数终值权重。两者不能混用。固定基线 B 的约束写成指数矩 `Mθ≤B`，其梯度含离散结果概率和结果值两项。样本指数矩梯度和样本 CE 比值梯度的总体无偏性不同。这里没有把可微性或 KKT 必要条件写成神经训练的全局收敛。

独立有限 Fourier 制造解资格正在实现：六参数同时覆盖 encoder、drift、diffusion、running reward、terminal head 和常数 Markov policy；分别比较连续 Fourier 真值、离散 stencil 特征值真值、实际切向/伴随与固定有限差分，并保留漏项负控制。其数值结果在本阶段尚未产生。

## 3. 连续时钟：首次实验与错误缩放对照

[阶段 255：完整公开结果](https://github.com/TrillionniumFoundation/hepta-private-ci/commit/0d3f251aa8340a10beed7e4c0424f1862586db37)。固定一维周期制造解、四网格和三变体，首次执行 898652 个隐式根、299652 个局部公式。完整返回层先保存，再进行比较；独立只读核查未重新调用科学求解器。

| M | 正确缩放最大误差 | 错误额外 hA 缩放 | 错误反应项未缩放 |
| --- | ---: | ---: | ---: |
| 8 | 0.010553329784145693 | 0.04867844326905019 | 0.31761672096594085 |
| 16 | 0.0026309791568804863 | 0.04495069356699610 | 0.36446505603322465 |
| 32 | 0.0006573067439117897 | 0.04465848360693181 | 0.38899239649796863 |
| 64 | 0.00016429969459302862 | 0.04465234635069848 | 0.39707374250560390 |

正确变体观察空间阶约 2；两个错误变体与目标解的偏差均保留。实际科学墙钟 23.871362541 秒、CPU 2.830224 秒；归档 supervisor 墙钟 24.392908547 秒。原 ZIP 11083917 B，SHA256 `48f86c959c86d47fd9fb43bb8b71fedfb75a38d74e68249fa09806025855e64e`。这是有限制造解的值检验，不能替代参数梯度资格、一般 comparison 或真实模态实验。

## 4. 为什么训练任务已从 gate 转向生成能力

[阶段 253：精确 gate 可行性界](https://github.com/TrillionniumFoundation/hepta-private-ci/commit/9c84c90dc98c9a6eab3072cc3b3661ffa7662b3e) 使用明确归一化的 180 原子保存字 law，而非声称未知总体 law。逐 context 的 query 指数矩均大于 stop；允许全部 free gate 的最佳指数矩仍比固定 static19 高严格正间隔，故只训练 gate 无法满足 B19。精确 Taylor/dyadic 外包络和独立 BigInt 分子/分母核查均已保存。

[阶段 256：生成头训练接口与条件证明](https://github.com/TrillionniumFoundation/hepta-private-ci/commit/cb5ff0b1f0117fd63820997cd6770bc10015fd6e) 明确 bare19、付费 stop20 和 query37。gate=0 时 query 参数没有部署目标梯度，counterfactual 分支训练梯度须单独定义和计费。所有费用进入真实 reward 或硬预算，不能把 query 费用移出指数风险。

当前实现合同设置两组独立的 378 参数 head：query arm 与匹配训练预算的 static arm，均从相同密封 anchor 开始。每组固定 16 次更新和每步 3 个投影候选，所有候选、拒绝和完整计算费用保存。CE 未达到固定 B19 时先恢复可行性，达到后才执行受约束 NDU 更新。两个旧 context 仅作探索开发，517 确认集不读取。

旧档案含完整轨迹、输入输出和梯度，但没有建立独立 847 参数快照的来源。新实现会声明 derived-anchor 身份，保存全部 847 字并逐字/数值对照旧输出；不冒称恢复原参数。训练读取首次资格密封后的同一个快照。当前没有新的参数训练结果，也没有宣称 query 已战胜匹配训练后的 static arm。

## 5. HIA：已确认的实际失败和新冻结版本

v3 科学源 `1cf2598d` 与 remote v2 adapter `5e892feb` 的 56 纯预检、一次真实多页 I/O、fresh345 oracle/14 host 类型检查均完成。Core admission、同 Core 身份 equivalence、encoding 和限定 profile 的独立 lowering 已返回；独立 lowering 的五 obligations 为 SAT、UNSAT、UNSAT、UNSAT、UNSAT，实际 validator 时间 1.6249506350141019 秒。

唯一 evaluate 原 worker 已确认终结，返回 `E_HIA_BUDGET`、phase=context。context sampled 22:33:19.167172Z，实际 evaluate 提交 22:43:19.363Z，跨端 UTC 诊断差约 600.195828 秒，超过请求的 600 秒窗口。该差值含控制往返、持久化、必要读取与交互间隙，不是 native 算术耗时。

未返回完整 measurement 或 cost ledger，实际 native/VM 评价数量和相关费用保持 null。计划 690+690 不能充当实际运行数量。完整原母档 1482749 B、257 payload 加 manifest，SHA256 `802a46ba71a5a9462a60bfbd876c2df5f2d93d83cef9bcb8cb2938589862dac5`。所有效应型阶段请求/返回和 26 服务工件已保全；部分未落盘的瞬时 discovery/read 观察在工具内存替换后不可恢复，覆盖说明明确保留这一限制。本阶段整理原件没有重跑科学。

[阶段 261：新 v4 科学源](https://github.com/TrillionniumFoundation/hepta-private-ci/commit/53ff686b7077bcffc27117cebc9b6c1ba5902630) 已完整推送并回读 45 源文件和 2 审阅文件。context 上限改为正常接口允许的 1200000 ms，原 30000 ms native、256 MiB、345 案例、8277 B executor 和算术核均不变。37 个 payload 原字沿用，4 个修改和 3 个新增逐项核验。新版本 key 与旧 v3 拒绝检查明确分离。新 adapter 绑定、纯预检、一次新 I/O 和实际 HIA 资格尚在推进；没有将新预算当作完成保证。

HIA 已用于可验证的局部整数/有理 primitive，并有主分支历史有限 RN32 资格。完整浮点非线性 400-state 后端、真实 tensor/codec 对接与同语义端到端性能仍须另行完成。语言本身不提供全局 NDU 优化解，也不替代真实条件 law 和训练效果证据。

## 6. 主分支审计同步

[阶段 258](https://github.com/TrillionniumFoundation/hepta-private-ci/commit/4f962416623e8eafc007c1c04414cca460f1cb6d) 保留合入 0ba77 的全部 46 原文件和 7 审计文件，全部回读核同。有限 RN32 的原始计数和调用范围与当前 MCP/full400 明确区分；localized WSP、Adam 和 QP 各自成功与失败及完整成本保留。

[阶段 259](https://github.com/TrillionniumFoundation/hepta-private-ci/commit/16b23e938bb7e02d31c07012c44ee8b7bcc9e2fe) 保留合入 66c444b 的全部 25 原文件和 8 审计文件；原 25 blob 身份在工具内存替换后再次核验。审阅了共同可见历史策略覆盖的条件、401 等式、39 不等式的原系统、Farkas 严格负间隔及实际 WSP 成本。公开矩阵元数据复核没有冒充私有完整矩阵新执行。既有有限上界保持正数，不改成精确零。

[阶段 260](https://github.com/TrillionniumFoundation/hepta-private-ci/commit/d671e6b0d7f97c32eaddcb744fce35465caeeeaa) 修正唯一文案：精确预算 `75660473739824333/72057594037927936` 来自相同 Q64 上下端点，不是单个 F64 字。数值、原始结果和 21/20 不可替换关系均保持。

## 7. 执行资源与继续工作

所有新数值实验按实际 ROG CPU 记录。最近已保存的 Colab/Kaggle 正常入口观察仍无 ready；未获得新的云执行证据，不虚构 GPU 或 cloud 成本。当前本地工作区 offline，既有项目 Git/ROG 保存源码和完整私有原件；官方 Library upload bridge 未验证可用，Library id 保持 null。

当前 CI 快照为 queued/pending 且无 conclusion，不写成通过。ROOT_CHECKPOINT_260.json 已实际保存到授权宿主；后续不可变提交继续作为恢复依据。未创建周期续研任务，未把实验运行时长充当持续研究时长。

下一步继续完成三项正在实现的工作：完整 source-frozen head-only 实际训练；六参数 Fourier 梯度资格；v4 HIA 原始评价和 ledger 回读。随后依据实际收益与失败定位更新生成器、控制和参数梯度。任何扩大结论均需要对应 proof/原始结果，不用更换费用口径、提前读取确认集或删去负对照来达成。
