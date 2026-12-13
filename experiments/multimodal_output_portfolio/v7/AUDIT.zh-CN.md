# Hepta Neuron 与 NDU 的仓库审计

审计以纽约时间 2026-12-12 的 [main 03d4c780](https://github.com/TrillionniumFoundation/hepta-private-ci/tree/03d4c78009b7bf05cb228671362ca09264eb29a2) 为准。项目的实质进展分散在主干控制接口、独立训练分支和受限实验主机。把三者合起来看，项目已有小型生成器和条件风险训练的可复核结果。当前最值得投入的是同时验证**观察的价值、四头内容选择、真实计算成本**，并把三者接到同一状态机。

## 覆盖与可重复性

- [主干清单](audit/main.json) 覆盖 12,531 个路径、12,311 个不同 Git blob、175,504,699 字节、6,817 个 Rust 文件和 49 个顶层 Hepta crate。逐路径核对 Git 对象头、长度及内容，包含二进制。路径、模式、Git 摘要和内容 SHA-256 合并后的摘要为 `5b723b5a541bbe2f71df30507e4885b6abed1e7de0428e6d78afd7b7992f1a03`。
- 全树内容筛查中，模态词命中 735 个文件，递归目标 55 个，组合控制 10 个，编码器入口 9 个，HIA 8 个。关键词用于导航，不能据此计数功能或排除其他命名的实现。`codex-rs` 有 10,312 项，`docs` 有 244 项，`qa` 有 31 项，`experiments` 有 37 项。分别检查了核心实现、测试、规范、跨版本实验和结果归属。
- 起始枚举 7,234 个远端分支引用。按 Merton、NDU、输出组合及关联实现选定 [38 个版本](audit/heads.tsv)，逐树对照 [路径和差异统计](audit/branches.json)。同一个路径的内容修改也计入变化。未逐行审读所有历史分支。没有变更 HIA 分支。
- 复核用 `python3 -B audit/snapshot.py`。加 `--branches` 需要本地对象库有清单列出的提交和树。程序会重写对应的 JSON。远端分支名会移动，复核用 SHA。受限训练侧的 [复核脚本](audit/verify_rr.py) 按原机任务目录结构运行，只输出统计量及身份摘要。

## 按依赖关系检查主干

下表中的文件相对仓根。状态是本次新增实验之前的能力。

| 层 | 源文件或实验 | 已成立的部分 | 缺口及集成判断 |
|---|---|---|---|
| 输入和时间 | `codex-rs/hepta-neuron/src/multimodal_stem.rs` | 文、声、图、视频数值块投影及缺失掩码 | 需要前端明确采样时钟、时间裁剪和可见范围。第一条决策之前不得混入未来帧。 |
| 表征和读出 | 同目录 `shared_encoder.rs`、`cell_head.rs`、`head_learning_contract.rs` | 共享数值向量、每 Cell 的动作价值和固定表征下的学习统计量 | 输入上限 4,096 维、每头最多 16 个动作分量，需按模态和解码行分块。原生学习统计量限宽 64，不能直接装入本次整网。 |
| 任务语义 | 同目录 `task_head_native.rs` | 文图关系的任务分类和掩码 | 四路生成还需要各自的序列解码器、同期约束和实际发送回执。 |
| 状态和偏好 | `docs/learning/NDU_FBSDE_SPEC.md` 第 3、11 节 | 状态包含 $X,H,P,B,\theta$。偏好、预算及稳定性可单列 | 推理中冻结模型和任务效用。控制器若能自行修改偏好，会产生虚假收益。上线仍要满足独立验证和资源条件。 |
| 递归价值 | `codex-rs/hepta-ndu/src/recursive.rs`、`conditional_moments.rs`、`covariance.rs` | 路径反推、条件矩及协方差建模 | 路径上的 Q32 截断反推和未知结果的条件风险聚合语义不同。离散创新要检验正交残差。 |
| 运行态选择 | 同目录 `modality_portfolio.rs`、`feedback_generation.rs` | MP1 接收外部五项分数，固定交付四头。另一协议仅有二元决定 | 现有协议不负责从条件转移解出最优表。MP1 总额 351,232 MAC 包含初始化 3,584、两次 8,704 和交付 330,240。不能直接加入新动作或把规划计算记作免费。 |
| 规划及整合 | `codex-rs/hepta-bellman-operator`、`hepta-prompt-optimizer`、`hepta-agentd`、`hepta-runtime` | 已有值算子、预算规划、代理及器官组合基础 | 需要统一动作语义、费用单位、版本和观察回执。模块依赖存在并不保证生成控制闭环已启用。云路由位于独立 HeptaRuntime 工程。 |
| 先前对照 | `experiments/multimodal_output_portfolio/v6/CONTINUATION_NATIVE.md`、`qa/ndu-grounded-generation`、`qa/ndu-v2-readiness` | v6 保留两行四续值头夹具。生成回归套件本轮通过 50 项 | 零分 STOP 需要其他头也用相对优势。回归通过不能取代新任务上的质量检验。 |

另一个 [12 月 12 日的 Rust 合并候选](https://github.com/TrillionniumFoundation/hepta-private-ci/tree/7ed6aac41cc91b50233d075eed0c9e0c4b17cbf4) 与基准相差 5 个路径。其 `output_portfolio.rs` 按权重有界贪心选择，超过当前可用量的项目可以被跳过。它没有解决后续观察改变策略的最优停止问题。本次另建 `output_bellman.rs`，保留两个问题各自的语义，未替换前者。

## 研究证据如何衔接

1. 10 至 11 月的 Merton 系列分别研究预算、条件分布、协方差和物理生成，对照表见分支清单。后续的 [递归生成 v4](https://github.com/TrillionniumFoundation/hepta-private-ci/tree/9c6c18cec8c56260d633de5a6adf321de2a4e3d4/qualification/ndu-generation-v4-20261108) 将折现置于风险聚合内。比较时必须变换风险系数。
2. [12 月 8 日调和目标](https://github.com/TrillionniumFoundation/hepta-private-ci/tree/f3a172526a895a1d87f50a9832be9932b1d88458/experiments/multimodal_output_portfolio/recursive_ndu_20261208) 需要正域。[上下文策略](https://github.com/TrillionniumFoundation/hepta-private-ci/tree/ac6a427e102968748292c6aa8c73070f3cda968b/experiments/multimodal_output_portfolio/context_portfolio_20261208) 可按输入预选完整程序。后者是动态策略应挑战的强对照。
3. [B388 记录](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/7010e79ad01c8bd989b3803aa8c0e3776a3152d9/research/ndu-portfolio-control/20261209/BLOCKERS_B388.zh-CN.md) 的训练恢复失败及动态策略优势不足需要分开处理。[后续 RR v2](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/1b589b66b4e342200ef595b4c49cd1fad2de4e63/research/ndu-portfolio-control/20261209/observable-control-f5db/RR_TRAINING_RESULT.zh-CN.md) 通过版本字段字符串化恢复训练，完成 101 个任务、8 个候选共 960 次更新，另保留祖先。各端点 589,968 个生成参数。这个结果解决了恢复故障。
4. 本次在原机核对模型、选择记录、数组与 101 个任务身份，对 9 个模型的均值、64 项配对比较及区间做[独立读回](results/rr.json)。固定候选 `cv_fixed_risk-seed202612091801` 的逆效用损失从 0.671985 降至 0.663189，联合替代风险从 0.664899 降至 0.627715。采样文字的联合差为 −0.013344，区间 [−0.041369, 0.014379] 仍跨零。
5. [另一项独立预登记检验](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/1b589b66b4e342200ef595b4c49cd1fad2de4e63/research/ndu-portfolio-control/20261209/observable-control-f5db/compute/primary-joint-gate-v1/README.zh-CN.md) 对同一冻结模型检验风险绝对上限 0.65 和相对 NDU 改善。风险于 307 块、NDU 于 541 块越线。本次核对通过标记、模型、结果与清单摘要。这里引用原检验，没有重复 541 块训练或逐一重验全部媒体。该检验限定于注册任务及生成律。
6. [真实 GRID 存量数据复核](GRID_RISK.zh-CN.md) 表明，遗漏连续温度旧策略会高估候选策略表现。加入第 55 列后旧策略在 FIT 的 $J_0$ 上唯一最优。两外部组更低风险同时伴随更低的正确配对概率。新研究沿用原比较对象，另做时间截断、三次观察和稀疏解码的直接实验。

## 本次改动的边界

主代码改动仅位于 `codex-rs/hepta-ndu`。新增求解器及其测试，模型参数、GPU/CPU 执行、HIA、媒体写出和授权流程与主仓分开。原生投影器、CellHead、MP1 及合成教师的对照在 [runtime](runtime/README.zh-CN.md) 和 [求解器文档](OUTPUT_BELLMAN.md) 中。训练数据、模型权重和逐例媒体留在原任务机。公开可复核的是聚合结果、推导、算法、生成式夹具及验证程序。

## 与原生成验收项目的对应关系

`qa/ndu-grounded-generation` 的就绪测试列出以下八个科学问题。本次没有更改验收状态，表内只给出可核对的新增证据。

| 原问题 | 增量与剩余验证 |
|---|---|
| 实际控制时域 | 新增 1.0、1.25、1.5 秒的按需观测执行。还需长上下文、异步批次及到期中断。 |
| 协方差因果识别 | 给出收益项相加的消融和噪声载荷反例。需要随机干预区分共享冲击与直接机制。 |
| 独立文字与像素生成 | 文字经过采样，真实文件读回。视觉以输入画面加残差，开放语义独立生成尚需验证。 |
| 每个 Cell 的反事实归因 | 穷举四个输出头的 16 种更新并计算 Shapley 分解。内部 Cell 与共享状态依赖仍待干预。 |
| 重复解码与检验功效 | 三种子训练、积分评分与固定种子交付。尚无独立的大规模多解码种子确认试验。 |
| 确认性前沿优势 | 有限模型证明、FIT 风险前沿、同价打乱对照和动态实跑均已提供。新语料确认性优势仍开放。 |
| 未接触的独立群体 | FIT 与留出分离，现有留出已参与研究迭代。新确认性任务必须另取独立样本。 |
| 完整状态与连续 FBSDE | 已给出充分状态条件、离散递推和光滑极限形式。真实跳跃、首达、重置核的极限和解的唯一性未证明。
