# 固定主干 31d 的增量全路径审计与研究状态

## 审计覆盖

本次固定主干为 `31d260c8bfb49391f11be8cf73d928e331c7e391`，完整增量基线为 `26b5b860643ba82f8ce475b364257d4a92e355b2`。Git compare 接口只返回300个路径，不能代表完整变化。逐树核对最终取得 **612个变化叶路径：587新增、25修改、0删除**；读取108个 tree 对象，核对90个 tree pair，通过完全相同身份跳过507个不变子树，待处理队列为零。本增量没有修改 `codex-rs/hepta-ndu/`。

`CHANGED_PATHS.jsonl` 每行保留一个路径的新旧 Git 身份、mode、type和已返回大小；`INVENTORY_SUMMARY.json` 记录范围。这里完成的是固定两提交之间的全部路径清单，不把树遍历称为全仓逐文件语义审计。原 AGENTS 的 under-500 Rust 目标明确排除 tests；617行点服务测试不是该条硬违规，拆分属于维护事项。

## 已读取的研究与开发证据

| 主线 | 固定主干已提供的证据 | 当前可据此确认的范围 |
|---|---|---|
| 动态 entropic HCSN 分配 | 同质两日期解析全局解、实际 affine/scan、12次固定种子训练、Colab原回执 | 五个分配logit的小模型；原最大目标差约1.37e-14 |
| 非 entropic finite NDU bridge | 完整八事件/七创新、网格DP、五套实际Torch flow资格 | 五套均通过；实际算子与解析值最大差约1.67e-15；训练步数为零 |
| 残差 neural controller | 24训练/36公开开发配置、四个98参数allocator、完整失败及SLSQP改进 | 四个allocator均未过原开发残差门；后处理117次均达到原改进门，保留原失败 |
| 一般非线性 NDU | 周期状态、三动作、完整协方差/正交余项、有限DP与条件误差递推 | 一般driver的有限模型；不能由此跳到未知高维语义law |
| moment 与 one-sided risk | 完整创新的方差等价、尖锐单调条件、固定菜单浓缩界 | 不完整创新仍须保留正交余项；固定菜单浓缩不等于自适应critic全域保证 |
| 原生 HIA budget guard | checked u32预算的原生ELF、有限行为对照及限定SMT验证 | 已有原生预算守卫；不是全部HCSN/decoder/控制器原生化 |
| 自然文本输入 | Alice字节任务的真实prefix→HCSN→decode、三训练臂、独立reload与梯度接线 | 小型文本链路成立；原训练bigram测试NLL 2.2894仍优于HCSN 2.4388，保留该结果 |
| 数值记忆稳定性 | 三角Jacobian界与近分支扰动界、长时数值资格 | 原P3切换有极小实数跳差；扰动地板与FP误差不能省略 |

上述数字源于固定提交的已保存报告，不是本工作流新跑的实验。关键路径可在以下固定目录查阅：
[dynamic HCSN](https://github.com/TrillionniumFoundation/hepta-private-ci/tree/31d260c8bfb49391f11be8cf73d928e331c7e391/experiments/multimodal_output_portfolio/dynamic_hcsn_portfolio_20261229)、
[finite bridge](https://github.com/TrillionniumFoundation/hepta-private-ci/tree/31d260c8bfb49391f11be8cf73d928e331c7e391/experiments/multimodal_output_portfolio/finite_ndu_hcsn_bridge_20261229)、
[residual controller](https://github.com/TrillionniumFoundation/hepta-private-ci/tree/31d260c8bfb49391f11be8cf73d928e331c7e391/experiments/multimodal_output_portfolio/residual_controller_20261229)、
[natural inputs](https://github.com/TrillionniumFoundation/hepta-private-ci/tree/31d260c8bfb49391f11be8cf73d928e331c7e391/research/ndu_portfolio_continuation_20261229/natural_inputs)。

自然文本 memory_v2 与本次路径清单中其他新增文件仍须按其实际内容分别审阅；没有依据目录名将其自动标成已审或通过。

## 本分支新增的实质结果

保存轨迹的有限公共控制分析已完成：原两个NDU模型相对均值基线的评估差距，有76.34%和78.47%留在固定生成器项；各快照的最优控制均为STOP。选择只使用训练路径表，历史评估没有重新挑选策略。

直接MM预测及原模型权重构造也已执行：不调用反向传播，四次原模型显式STOP输出实现所拟合预测，历史评估NDU为−0.10010849992714656，较训练均值预测改善0.00004093303004004678。四组精确目标直径条件通过；最终浮点残差仍单独记录。详见相邻 `coarsened_mm_v1` 与 `public_tree_control_v1/saved_analysis`。

一维连续控制的解析晚期配置、正确接缝与严格凹性证明已完成独立审阅，代码已保留在 `scalar_recourse_v1`。截至本报告冻结，新控制器尚未执行数值资格，不能把理论和源码状态写成云实验已通过。

动态价值阈值已补齐真实公共观测时序、加性效用费用、终端/资源边界及可拼接控制类。任意输入编码、任意神经参数族和逐状态Bellman上确界并非自动等价。

## 距原全模态目标的实际边界

下一步须以各自的模型与验收门推进：一维控制的独立完整20维资格；原始浮点输出的严格全局差距界；encoder及共享参数的训练梯度；真实四模态decoder与跨模态一致性；具有真实观测/资源演化的公共状态和未知law；物理延迟、显存、费用与逻辑预算的绑定；对应HIA浮点内核与运行时执行。

固定有限模型的解析结论和源代码改进已具体化，但没有把开放研究问题、自然任务质量或整个foundation model训练标成全部完成。此清单的证据会随真实后继结果更新。
