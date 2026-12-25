# 全局 NDU 联合生成：主干原语接续与机制实验

本轮将已有研究分支中的经验联合模型和固定风险 entropic backup 接回主干，补充了 frozen dataset ingress、动作排序与 continuation 梯度回归，并重新核查研究进度、实际接线和运行边界。

## 已发布代码

| main 提交 | 实际改动 | 验证 |
|---|---|---|
| [`5b8a332f…`](https://github.com/TrillionniumFoundation/hepta-private-ci/commit/5b8a332fd508204fccb837e7bda1567e57e135d2) | 不可变 outcome/successor 联合经验律，保留计数、样本身份与配对 | 49/49 crate tests；Clippy fix 和 fmt 完成 |
| [`fdf5fe17…`](https://github.com/TrillionniumFoundation/hepta-private-ci/commit/fdf5fe1738fc9adc81e34357f9913c5a6a77e485) | 冻结 continuation 的 entropic backup、既有 evidence membership 入口、两项新的数值/排序回归 | 58/58 crate tests；Clippy fix 和 fmt 完成 |
| [`6a2f35d4…`](https://github.com/TrillionniumFoundation/hepta-private-ci/commit/6a2f35d4ae7a89732aeeffea12bfd8e0de093981) | 一般控制形式、限定 profile 的误差与梯度推导、现有 owner 的接线约束 | 独立数学和架构审读后的修订 |
| [`868c6503…`](https://github.com/TrillionniumFoundation/hepta-private-ci/commit/868c650335f0adfbe83f6b260da9f18fc5ed4557) | 同一冻结 model/state/target 的完整候选表与整轮结构预算；任一失败整体拒绝 | 65/65 crate tests；Clippy fix 和 fmt 完成 |

三个代码提交的 Git tree 与本地被检查的对应提交完全一致。测试按仓库要求在 fix/fmt 之前执行；没有声称之后又跑过一轮，也没有运行整个 Rust workspace。原始命令输出保留在 `verification/`，摘要和字节身份见 [SCOPE.json](SCOPE.json)。GitHub Actions 的最终通过状态另需观察，不以本地 scoped pass 代替。

这些是有界研究/资格原语。旧 mean-outcome API 保留其加性 baseline 语义；新增接口不是对该 API 的错误指控，也不把经验预测升级为真实观察或 production authority。

## 数学与实现入口

- [THEORY_ZH.md](THEORY_ZH.md)：encoder 初值、完整状态、NDU/HJB 条件、Merton 类比的范围、精确联合配对、梯度、TV/continuation 误差与 root 评价。
- [FINITE_HORIZON_SPLIT_ZH.md](FINITE_HORIZON_SPLIT_ZH.md)：分阶段独立数据、随机学习 continuation 的条件集中、价值与贪心策略两条归纳，以及保守误差算例。
- [INTEGRATION_ZH.md](INTEGRATION_ZH.md)：复用 MP1/FG owner，状态和模态映射、Emit、decoder reserve、量纲、工作量和 latency 的具体接口要求。
- [BLOCKERS_ZH.md](BLOCKERS_ZH.md)：原始目标的已关闭、部分完成与未关闭项及其验收出口。
- [cloud/README.md](cloud/README.md)：本轮一阶段机制实验的完整设计、配置、执行与结果文件说明。

复现原生 crate 检查，在 `codex-rs` 下执行：

```sh
just test --locked -p codex-hepta-bellman-operator
```

## 大型证据恢复

四个大型历史证据文件由仓库根目录下的
[固定清单](../../../qualification/native-joint-20261223/EVIDENCE.json)和
[恢复器](../../../qualification/native-joint-20261223/restore_evidence.py)保留来源、Git blob、
完整字节数和 SHA-256。恢复器从提交
`8ff72549f6972c29fa4466e1b77be918ad353b83` 读取原件，在仓库外的新目录中
重建原路径，并同时保留四个原始读取器输入。ZIP 与 gzip 字节不重新打包，
科学读取器和已记录结果保持原样。

具体命令见[原始读取器的恢复与复核步骤](independent/README.md#restore-and-audit-the-archived-inputs)。
恢复只物化固定证据；随机抽样、云执行状态和多模态质量的验证范围沿用原始记录。

## 本轮机制实验的观察

实验固定四个 outcome/successor 原子、正风险 eta=1、STOP=-0.2。41 个 context 只改变联合配对概率，两个总体边际始终各半。每个样本量使用 2048 个独立训练流种子；所有学习方法读取相同训练 counts，已知真分布只用于 oracle 和动作选定后的解析评价。

最终本地执行保留 **335872 个训练数据集、57098240 个采样 transition**。这是同一个小型四原子模型的重复采样，不能将其解释为自然媒体训练样本量。最终 run manifest 记录墙钟 21.982213 秒。完整工程预跑与最终运行的关系由执行回执另行保留，不把重复相同种子当成新的独立确认。

下表是**各训练种子对应策略的 root CE 的算术平均**，值越大越好。每个策略的 root CE 均先对完整初始 context 分布的指数矩求平均，再取负对数；没有用条件 CE 的均值替代。

| 每 context 样本数 | 经验联合律 | 经验边际独立积 | 经验风险中性 | 联合律相对 oracle 的 root regret |
|---:|---:|---:|---:|---:|
| 8 | -0.1881914002 | -0.2185887381 | -0.2199531886 | 0.0272317516 |
| 32 | -0.1764132095 | -0.2224892753 | -0.2329153359 | 0.0154535609 |
| 128 | -0.1650883679 | -0.2198829447 | -0.2397012961 | 0.0041287193 |
| 512 | -0.1619205419 | -0.2099517074 | -0.2402290139 | 0.0009608932 |

已知联合律的 oracle root CE 是 **-0.1609596486**；预先固定的 always-STOP baseline 是 **-0.2**。N=512 时，联合律相对经验边际独立积的配对均值差为 **+0.0480311656**，训练重复上的近似 95% Monte Carlo 区间为 **[0.0477592037, 0.0483031274]**。这些区间衡量训练采样的重复变异，不是自然多模态任务的置信区间。

若还把训练种子本身混入初始随机性，需再对其指数矩聚合。对应 N=512 的 joint `training_seed_mixture_root_ce` 是 **-0.1619208818**，与上表的种子均值略有不同；原始输出保留两者。

![保留联合配对的一阶段机制实验](figures/joint_law_control.png)

数值部分采用 100 位 Decimal 参考；网格真 CE 最大差约 `1.04e-16`，512 个梯度差分的最大误差约 `2.62e-11`，平移检验最大误差约 `1.14e-13`。有限测试不提供全域数值误差界。此 Python 实验也没有重新执行 Rust crate；原生与参考实验的验证范围分别保留。

独立程序未导入 producer，改用有界指数矩直接重算全部 counts 对应的动作和评价。
10/10 项 checker 测试通过后冻结程序，第一次完整包复核核对了 335872 行 counts、
32768 行 seed/method 结果、1343488 个动作位和 656 项 context 记录。
171712 次浮点比较的最大绝对差为 `1.7763568394002505e-15`，低于 `1e-11` 容差。
见 [独立复核记录](independent/full_local_fallback_audit/audit_summary.json)。
复核作者事前已见 producer 源码和部分汇总结果，记录明确不是盲预注册；它没有重放随机抽样、
认证平台执行或验证自然多模态质量。

结果支持一个明确结论：在这个固定风险敏感控制问题中，保留联合配对能改善动作选择，增加数据可以逐步降低该经验估计的决策误差。它没有验证自然生成质量、完整长时域 NDU、实际 decoder 预算或 HIA 训练优势。

有限时域附录进一步给出限定模型下的训练方法：每层数据独立于形成下一层 continuation
的数据，对全部有限动作同时控制该随机冻结目标处的残差。由真实算子的 1-Lipschitz 性，
分别控制最优值与学得策略价值，得到根策略损失至多两倍逐层误差和（含终端误差）。
该结果要求完整覆盖与事先固定的总体 payoff 界；当前原生 API 不因此获得一般 NDU、
连续状态或自然模型的 population/numerical error bound。

## 项目进度应复用的已有成果

研究快照 `7d005e3801343c6b154477c6ffb9909d0a495109` 已报告 E64 完成：16 个自然上下文、文字/图像/音频/视频各 16 次实际 encoder forward，以及 `16×4×768` 特征 bank。其公开聚合回执明确没有训练或 NDU 收益；完整媒体和逐样本原件仍保留于私有位置。本轮审阅了公开回执，未重新取得并验证私有原包。

同一研究线保留 joint-digit continuation、初值/phase 训练和实际时延结果。应沿用这些结果与负结果，继续解决自然任务 adapter、实际 decoder、反馈和端到端成本；不重复宣称项目仍完全没有真实 encoder 或训练工件。

原始 main 的结构盘点覆盖 18322 个 Git leaf paths；语义审计集中于与本目标有关的 encoder/neuron/NDU/Bellman/generation/Agentd 链路及指定研究分支。没有将路径盘点或 5882 个远端 head 名称计为逐行审完全部代码和所有分支。
