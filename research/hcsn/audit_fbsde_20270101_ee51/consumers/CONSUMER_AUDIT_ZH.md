# HCSN 实际消费者与 FBSDE 接线审阅

固定主仓提交：1533030be50eb790c62095c4c766a631a43329f4。

## 来源与恢复口径

此前已完整审阅33份消费者源码、规范及结果入口，共371,110字节、6,963行；20份Rust中有1份测试辅助，其余19份为实现，另有6份规范/注册、4份研究入口和3份结果入口。33份原文准确字节仍保留并已重新核对Git blob，来源见 [SOURCE_READ_RECEIPTS.json](SOURCE_READ_RECEIPTS.json) 与 [SOURCE_INDEX.md](SOURCE_INDEX.md)。本稿是执行环境中断后根据保留的原文身份和已完成审阅结论重新整理的派生稿，未冒充丢失旧稿字节。新增科学执行、native调用和owner写入均为0。

这33份是明确消费者路径的有限读集，不是所有Rust/HIA文件。先前research整体请求失败与搜索100/3304、其他搜索100/223及162→165索引漂移仍属于真实历史记录；随后固定research树已通过分区元数据复核补全，不能把旧搜索截断继续当成该固定树未清点。目录元数据完成也不代表全部源码已读。

## 状态与动作合同

| 消费者 | 当前已读语义 | fixed-dual接线条件 |
|---|---|---|
| HCSNQ001 / QVI | 8 cell；40活动格、8年龄FIFO概率格；Euler传播，移动边界消息与期望计数 | 分布/观察状态不是Brownian点态加真实整数count。必须说明充分belief、观察律、联合相关性与离散误差，不能把均值当完整状态 |
| Pen / HCSNPD01 | 24 cell；每次8个二维点输入从零状态起步，确定阈值/reset与F32十类读出 | 本模型没有自动携带随机活动状态、真实不应期年龄或跨调用历史。需要独立持久状态接口 |
| PhaseBeliefConfigV1 | 四态Erlang-2后验，17个F32配置数；forecast只读、不推进保存状态 | Erlang驻留律与确定不应期Brownian模型不同；滤波器身份、真实绝对时钟和owner/journal必须保留 |
| Phase HIA桥 | 200字节输入、72字节输出，无workspace；elapsed/horizon以整数跨ABI | 原owner持有绝对时钟。新V/J/q/u/Z和joint count需要独立typed ABI、范围与数值误差合同 |
| Cell owner | sealed kernel variants，prepare/infer/decide/commit及CAS/journal；已有Q24值域 | 新控制器需真实variant与持久状态接线；不得通过返回相同尺寸数组冒充同一kernel身份 |
| NDU owner/value/planner | CurrentNduEvaluation绑定owner世代、预算、截止及合法候选；现有candidate_value().read()为Q32 [0,1]合同 | 有符号且带费用单位的J/V不能直接塞入该标量；风险q也不是原效用。需明确新类型、标度、费用方向和合法动作 |
| BP候选发布 | 要求真实optimizer_steps、gradient覆盖与DatasetDerived证据 | 解析值的Z是Brownian方向暴露，不自动是权重梯度；不能用零训练痕迹冒充已有BP合同 |
| Authored stopping | 已有不同来源的解析停止头发布与冷读路径 | 限定停止格、lineage/测试权限与消费者仍保留；不能转授为任意FBSDE候选已采用 |

NDU的一般递归效用/协方差驱动不是本轮路径熵加计数势的特殊模型。原假设中的世界转移律、输入信息、输出动作域、共享截止和真实费用必须先一致，才可讨论最优值或费用差。

## 已有工程能力和仍缺的接线

Phase后端和持久owner并非只有设计稿。对应源码已经将有限Phase接口接到真实Cell/Agentd与HIA桥；同滤波器forecast、冷恢复和当前状态需按各自冻结执行身份引用。HIA可减少求值/调用开销并承载typed边界，但新增Python fixed-dual反馈没有因此取得HIA原生或设备资格。

QVI、Pen、Phase及Brownian reset的状态域不同；最先需要的不是统一名称，而是明确哪个观察/状态能充分决定后续分布。部分观察下未知环境参数仍不可由策略任意倾斜，控制不能使用未观察信息。价值、费用、时间、风险、动作和回执在同一owner上组合，才能闭合真实控制问题。

在数值层，Q32 [0,1]、Q24范围、F32配置与有符号连续费用分别声明单位、量化和误差传播；输出尺寸相同不是语义等价。若误差能改变动作margin或尾部风险，必须在实际consumer上保持相应界和失败状态，不能靠裁剪或重命名消除。

## 结果入口的时间语义

HCSN differentiable目录的CURRENT仍保留早先缺localization v2而HOLD的历史层；README又列后续721检查/82次Colab方法报告。两者应按各自源与实际运行身份解读，不相加成一次当前主树全绿。本次没有重新执行这些科学面板。

有限多模态输出组合桥、NDU规范和Cell计划明确提供可比较的数学/工程方向，但不能据此宣布自然多模态encoder、所有输出decoder或完整RSI已经完成。针对本轮控制器，退出条件是：原输入与观察校准、完整状态、固定终点、实际可行动作、真实费用和原owner采用，同时在未暴露任务/保持集上通过原评价。

## 来源入口

以下全部链接固定到本次提交；详细SHA256、字节与阅读身份见来源索引。

- [QVI源码](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/1533030be50eb790c62095c4c766a631a43329f4/codex-rs/hepta-neuron/src/hcsn_qvi.rs)
- [Pen源码](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/1533030be50eb790c62095c4c766a631a43329f4/codex-rs/hepta-neuron/src/hcsn_pen_phase.rs)
- [Phase状态](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/1533030be50eb790c62095c4c766a631a43329f4/codex-rs/hepta-neuron/src/phase_belief_cell.rs)
- [Phase forecast](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/1533030be50eb790c62095c4c766a631a43329f4/codex-rs/hepta-neuron/src/phase_belief_forecast.rs)
- [HIA Phase ABI](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/1533030be50eb790c62095c4c766a631a43329f4/codex-rs/utils/hia-native/src/neuron_phase_belief.rs)
- [Cell owner](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/1533030be50eb790c62095c4c766a631a43329f4/codex-rs/hepta-neuron/src/cell_owner.rs)
- [NDU值消费](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/1533030be50eb790c62095c4c766a631a43329f4/codex-rs/hepta-agentd/src/intelligence_ndu_value.rs)
- [候选发布](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/1533030be50eb790c62095c4c766a631a43329f4/codex-rs/hepta-learning-artifacts/src/hcsn_candidate.rs)
- [NDU/FBSDE规范](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/1533030be50eb790c62095c4c766a631a43329f4/docs/learning/NDU_FBSDE_SPEC.md)
