# 最新控制策略 WSP：本轮核查的原始来源

在既有 CoreWSP、WeightBench、WeightCode、ALTER 和 REA 相关审计基础上，再核查以下来源。论文作者结果与本项目实际执行分开，均不自动外推到 Pocket4。

## WISP

[arXiv:2612.29333v1](https://arxiv.org/abs/2612.29333v1) 标记提交于2026-12-17；[作者项目页](https://um-arm-lab.github.io/wisp/)仍显示代码待发布。作者让 VLM 在 rollout 之间写小网络权重，网络以20Hz本地控制。六项硬件任务开发用了2–13次rollout、3.3–20分钟；这些数字不包含后续每任务30次评价。三个任务30/30成功，其余为11/30、26/30、17/30。

对 Hepta 的启发是将编辑 Agent 与实时策略分开，保存每次轨迹及候选版本。这是结构化小控制器的作者实验，不是任意大模型自动修复能力的证明。本轮未取得作者代码或运行机器人。

## AstraForge

[arXiv:2612.21586](https://arxiv.org/abs/2612.21586) 的原始论文搜索记录可核对摘要；本轮直接打开全文入口失败，不将新增检索称为全文复现。摘要描述从任务规格构造权重，再用每任务一个episode的保存观察检查修改，以固定初始条件平均分保留编辑。它报告 Atari10 分数12.08%至54.22%，CW10平均成功率94.13%；均为作者结果。

这支持保存观察上的程序化比较；平均分是否足够仍取决于 Hepta 预先固定的 NDU 与风险目标。没有梯度不等于没有候选选择和前向成本。

## AgentMimic

[arXiv:2612.12289v1](https://arxiv.org/abs/2612.12289v1) 提交于2026-12-08，摘要已直接读取。四类 Agent 分别研究网络、在仿真中定位功能、编辑结构、测试部署失配，完成不同人形机器人之间的策略迁移。

main 已保存[固定作者源码](https://github.com/jasoon-chen/AgentMimic/tree/b2baf96a0524dbcc39cce464fffa33aabe3d5c28)与MIT许可的33文件身份；其拟合、坐标变换、网络增广和控制增益应分别计账。上游资产还需固定到同一模型与机器人描述，不能用可变main自动替代论文资产。本轮没有执行其拟合、策略前向或机器人rollout。

Hepta 的状态编码、双通道、Reset与继续价值提供结构先验。Agent 应提出可由实际干预否证的电路假设，再由固定输入、实际参数字、动作和收益验证。语言解释与局部拟合不单独作为电路理解证据。main 的具体源码核查见[固定报告](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/674a3ceb9ea47d9fcbe77bbeb17d55006e67d8ac/research/wsp_latest_control_source_audit_20261221_0b80/Hepta_Latest_Control_WSP_Source_Audit_20261221_0b80_ZH.md)。
