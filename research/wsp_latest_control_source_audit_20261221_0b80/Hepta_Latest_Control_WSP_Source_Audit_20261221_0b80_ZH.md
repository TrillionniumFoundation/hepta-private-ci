# 最新控制策略 Weight-Space Programming：源码核查与 Hepta 适配

资料核查至 2026-12-22 05:15 UTC（纽约时间 12 月 22 日 00:15）。文件名沿用本轮 20261221 批次。论文作者结果、本轮真实复核和未执行方案分别注明。

## 1. 结论

最新成果支持把 WSP 建成有结构依据的局部程序变换、明确的评价目标和实际参数字验证系统。它们尚未证明 GPT 任意读取大模型权重就能稳定补足缺失能力。Hepta 更有价值的起点是已有解析结构：状态编码、终端支付、累计费用、合法动作、First-Passage/Reset、双通道和 continuation 都能给出可检查的局部修改条件。Agent 提出电路假设和编辑族，数值与收益由独立执行路径检查。

本轮取得 AgentMimic 固定提交的 33 个文件、119,458 字节，保存逐文件 Git blob、SHA256 与 MIT 许可；尚未运行其拟合或机器人模型。ALTER 已完成官方小型解析程序、15,000 条公开机器人评估记录及配对区间复核；这些执行不是新的机器人 rollout。

## 2. 最新主要成果

| 成果 | 固定论文版本 | 对 Hepta 的启发 | 本轮复现边界 |
|---|---|---|---|
| WISP | [2612.29333v1，12月17日](https://arxiv.org/abs/2612.29333v1) | Agent 在轨迹之间修复小策略，策略独立闭环运行 | 官方代码待发布；未做机器人实验 |
| AstraForge | [2612.21586v2，12月16日](https://arxiv.org/abs/2612.21586v2) | 从规格构造权重，再用保存观察检查修改 | 论文协议核查；未取得完整作者运行源码 |
| AgentMimic | [2612.12289v1，12月8日](https://arxiv.org/abs/2612.12289v1) | 解析坐标变换、网络增广及控制增益修复 | 固定完整源码；论文原始上游资产尚未绑定 |
| Sim-to-Real Policy Repair | [2612.17806v1，12月11日](https://arxiv.org/abs/2612.17806v1) | 从训练与部署轨迹诊断结构性失配 | 审计公开日志；没有本轮模型前向或机器人执行 |
| Edits Without Abilities | [2611.39858v1，11月29日](https://arxiv.org/abs/2611.39858v1) | 检查代理指标、生成评价和真实能力差异 | 论文及固定源码核查；不打包无明确许可的完整日志 |
| ALTER | [固定官方源码](https://github.com/lzrbit/ALTER/tree/770e482888011db216801645a3971f4627831254) | 用二阶统计量约束低秩更新的旧行为损失 | 官方 toy、公开结果与配对统计已复核；未重跑机器人 |

arXiv 资料是预印本；本报告没有把它们写成已正式同行评审的成果。

## 3. WISP：实时策略与推理 Agent 分离

[官方项目页](https://um-arm-lab.github.io/wisp/)展示 VLM 在 rollout 之间修改策略，由小网络以 20 Hz 使用关节和触觉反馈控制。作者报告真实硬件每项任务用 2–13 次开发 rollout；3.3–20 分钟是开发时间，不能把后续每策略 30 次评价算进同一数字。本次读取时项目页仍写 Code · Coming soon。

迁移到 HeptaRuntime 的合理方式是：高延迟 Agent 工作在权重版本之间，低延迟 HIA 策略留在实时路径。每次修改绑定轨迹、策略版本、实际调用预算与验收目标。解析算子的单元正确性可以复用，新策略的动作和回报仍要重新验证。小网络控制结果不能直接推导出 Pocket4 数亿参数编码器或交易收益的提升。

## 4. AstraForge：准确区分协议和成本

v2 论文先根据任务描述和环境代码构造策略，再查看每任务一个 episode，在保存观察上执行候选，按固定初始条件的平均分保留修改。所有任务在构造阶段已经可见，不能等同于任务逐个到来的严格持续学习。作者报告 Atari 平均 capped human-normalized score 由 12.08 提升至 54.22，同设置最强基线为 17.01。

Hepta 可以借用相同观察上的局部变化检查，但平均分不能替代 NDU、逐世界风险、独立法和全局混合风险。Agent 反复尝试权重仍在优化；没有 BP 不代表零优化成本。LLM、前向、求解器、轨迹和失败修改都应计账。用于选择的固定条件已经是开发数据，最终结论需要候选封存后的新样本。

## 5. AgentMimic：具体的编辑程序

源码固定为 [jasoon-chen/AgentMimic@b2baf96a0524dbcc39cce464fffa33aabe3d5c28](https://github.com/jasoon-chen/AgentMimic/tree/b2baf96a0524dbcc39cce464fffa33aabe3d5c28)。本包 `agentmimic/SOURCE_PINS.json` 保存全部 33 个路径、长度、SHA256 与 Git blob；`agentmimic/upstream/` 保留原 MIT LICENSE。

### 5.1 发布程序实际改变什么

`scripts/build_h2_policy.py` 经 `edits/h2_release.py` 依次应用 reference frame、hip map、ankle map、lean correction、ankle damping、offset 和 time scaling。输出包含策略权重及控制增益，部分步骤增加网络层。这是多种干预的组合。

发布参数包含 reference_pitch=-0.0449、lean_back=0.15、ankle_pitch_damping_factor=1.25、time_scale=1.1976。迁移实验应分别记录参数修改、状态编码、网络增广和外部增益；将它们合并成一个“编辑”分数无法解释贡献。

### 5.2 无梯度仍包含拟合

`fits.py`、`exact_hip_map.py` 和 `exact_ankle_map.py` 使用随机 SiLU 特征、加权线性最小二乘和带值/Jacobian 约束的拟合。hip 构造 60,000 box、40,000 range 样本，另有 10,000 个生成后未进入该拟合返回结果的样本；ankle 相应为 20,000、20,000 和 5,000。不能仅凭变量名把后者当独立评价。拟合工具还包含 6,000 点三角函数拟合，以及 241×241 网格的乘法拟合；发布参数将 product_features 设为 256。

这些没有 BP 训练原策略，但包含采样、线性代数和策略试验成本。SiLU(x)-SiLU(-x)=x 是实数恒等式；用 40/80 偏置构造的局部线性近似则需要输入域和误差界。函数名称里的 exact 不能代替浮点实现核验。

### 5.3 上游资产与论文版本尚未绑定

获取脚本引用 [NVIDIA GEAR-SONIC](https://huggingface.co/nvidia/GEAR-SONIC/tree/main) 的可变 main，机器人仓库也未绑定论文原始版本。本次页面显示后续 deployment tuning，decoder 历史还含此前重复 encoder 的修正。当前能下载的文件不能自动视为论文资产。复现前需要固定 encoder、decoder、机器人描述、依赖、控制频率和增益；本轮没有下载这些模型或运行构建。

### 5.4 Hepta 适配

可借用输入尺度/坐标修复、解析通道变换、保留旧映射的旁路和局部状态补偿。Pocket4 的 W3 是作用于多个 marker 位置的共享标量评分头，不能误当七个独立类别行。Hepta Neuron 的三个 Continuation 行与 Belief 行也有不同用途，编辑族必须绑定实际 decoder。

## 6. Sim-to-Real：日志支持的结论

固定日志仓库提交为 `7623497dde94632a123a68e380f855a2993fb17f`。公开 README 说明只发布各设置首个会话，不能把单份日志当全部重复实验。代表性 lift/actuation 会话固定 60→256→256→8 的 tanh 策略和观察标准化，从保存的训练、目标环境轨迹推断失配。

最后回复提出由 ARX、有限差分策略增益和运动学分析得出的七个输出通道缩放，保留 gripper 通道；其中 85–92% 是未来成功率预测，不能填进实测表。保存提示的调用/轮次预算与论文可读取部分也有差异，需按版本保留。

对 Hepta，先检查观察编码或动作效果的变化，再选输入、通道或读出修复。Pocket4 原始 token、attention mask、marker 和编码器版本尤其重要；只有隐藏层尾部时，不能排除前端或编码器因素。

## 7. Edits Without Abilities：用于设置实验门

作者发现部分闭式编辑改善格式或读出，却未补足原模型缺失的识别能力；teacher-forced 检查、短输出预算和代理指标会高估质量。论文版本为 11 月 29 日，12 月 2 日是相关博客日期。固定仓库 [misraj-ai/wsp-vlm@8490d5bd3fa3f40d7f9548bc4e42e4675191db31](https://github.com/misraj-ai/wsp-vlm/tree/8490d5bd3fa3f40d7f9548bc4e42e4675191db31) 当前 README 的 Baseer 3.8B 设置不同于论文 0.8B 设置。

Hepta 应评价实际生成或动作、能力目标、有效参数字和独立数据。压低某错误 token 可能将概率转给另一错误答案；Brier 降低也不等于收益增加。编辑写回目标 dtype 后可能被舍入消除，因此必须评价实际落盘参数。最终评价之后继续选候选，就不能再把该数据称为未见数据。

## 8. ALTER：已完成的真实复核

完整结果在 [private-ci@2ab6b604e32ba201ef10403bf54b60d6e3ac7a96](https://github.com/TrillionniumFoundation/hepta-private-ci/tree/2ab6b604e32ba201ef10403bf54b60d6e3ac7a96/research/wsp_alter_replication_20261221_0b80)。55 个文件已逐字回读。

官方解析 toy 一次通过稠密解、低秩结构及退化检查，CPU 1.1704 秒。固定公开结果 51 个输入文件、79,139,517 字节；核验 15,000 个 episode、15,000 个动作块和 15,000 个 integration state，身份、有限值、汇总一致。该审计 CPU 1.8048 秒，配对 bootstrap CPU 4.0168 秒；下载和前期处理另计。没有新增机器人 rollout。

标准口径新任务成功率为 LoRA 72.6667%、解析编辑 N 74.8333%、R 71.6667%、四个 Agent 会话均值 54.3333%。N 相对 LoRA +2.1667 个百分点，95% 配对区间 [-3.5,7.6667]；Agent 会话均值 -19.3333，区间 [-26.4167,-12.0833]。旧任务保留明显较好，但新任务不是普遍更强。区间以公开 checkpoint/任务为条件，不含重新训练 seed 或新 Agent 会话的不确定性。

解析式 T*=D Cn(Cn+sCg+μI)^(-1)，若 D=BA 且 B 固定，更新秩不超过原秩，而非必然严格保持。固定 μ 时可证明增大 s 降低旧分布二次代价、提高新分布代价加 μ 正则项；不能去掉正则项后声称同样单调。不同发布程序的矩阵与 μ 规则需分别还原。

Hepta 可使用受保护状态的激活二阶矩生成局部编辑，但真实 argmax、合法 mask、费用、首次到达和支付分布还需独立检查。更小的二次误差不保证端到端收益，本轮既有 196 参数实验已经呈现这种分离。

## 9. 六个模块的修改对象与验收

| 模块 | 先定位的对象 | 受限编辑方向 | 行为检查 |
|---|---|---|---|
| 状态表示 | token、marker、mask、编码器和 H | 尺度/坐标修复、保留父映射的增广 | 同版本 no-op、别名状态的行为冲突 |
| First-Passage/Reset | 首次到达、复位、累计费和历史 | 明确的边界或状态通路 | 路径事件、费用和完整 PMF |
| Call/Put | 双路支付与真实 decoder | 对称约束、独立双路/联动消融 | 两路混淆、mask、动作与支付 |
| Belief | 校准与提交决策的耦合 | 固定特征读出、受保护低秩更新 | proper score、提交、费用、回报和风险 |
| Continuation Q | own-law 父策略值与排序间隔 | 旧 q147 参考编辑向父安全动作集投影 | 真实 F64 producer；两 law 分开 |
| NDU 控制 | 全局分布、调用成本和尾部目标 | 固定目标的 retention/提交控制 | pooled 与逐世界风险、Q64 舍入损失 |

此表是研究方向，不是全部完成声明。own-law 局部保证不自动适用于 independent law、另一基线或 pooled CVaR。相关数学见 [全局 NDU 风险合同](https://github.com/TrillionniumFoundation/hepta-private-ci/commit/92ae308) 和本轮行动间隔证明；新参数仍需要执行证据。

## 10. 原生子系统与下一步

HeptaRuntime 需要五层合同：观测层固定模型、输入、张量语义与数值 producer；候选层固定编辑程序、范围、目标和成本；执行层由 HIA 产生实际参数字并用 CAS 绑定父版本；评价层同输入同环境比较 no-op、父模型、编辑及训练；事务层在失败后恢复并逐字确认。无法确认的写入保留未知状态，不重复发起。

HIA 字级、数值和分区证明已有分立证据。真实 49/196 权重由 HIA 输出接入 MCP 的完整桥接仍待构建及一次执行闭合。v1 构建资源失败、v2 取消均保留；源码或 staging 完成不是事务成功。Agent 的语言解释也不能代替电路因果证据。

ALTER 作为本轮可重复基线。AgentMimic 下一步先绑定资产，再选择有边界的解析编辑验证；WISP 等待源码不妨碍 Hepta 自身约束推进。Sim-to-Real 日志可帮助轨迹诊断，未测量预测不进入质量表。本交付保留 AgentMimic 的 MIT 源码与身份，不复制无明确许可的完整外部日志。后续实验独立冻结协议，保留实际成本与失败记录。
