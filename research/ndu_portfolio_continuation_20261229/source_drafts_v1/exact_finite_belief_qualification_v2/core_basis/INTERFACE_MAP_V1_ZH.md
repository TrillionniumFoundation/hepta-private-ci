# 从可见输入到控制状态：本包已实现与后继责任

状态：SOURCE_ONLY；本表描述代码接口，不报告已经运行的 encoder、模型、过滤器或策略。

| 环节 | 本包的真实输入/输出 | 已有与待接范围 |
|---|---|---|
| 初始可见证据 | context.history_sha256、visible_state、step、task/model SHA | 核只绑定声明；同episode、实际暴露时刻与future隔离由调用方原件门证明 |
| 初始 belief | 严格 Fraction tuple prior | 精确验证非负/位数/和1；未把HCSN hidden state解释成概率，也不自动量化网络logits |
| 联合动态模型 | K[a][x][x′][(s′,o)] | 校验全部动作/状态行；无各模态似然乘法；实际自然核仍未知 |
| 已发生动作 | selected_action + action_origin SHA | 必须在共同声明actions中；真实owner准入/费用/失败权限未实现 |
| 新联合观察 | observed_outcome + observation_origin SHA | 字母表外提前拒绝；q=0明确SUPPORT_MISMATCH；不读取媒体或未来标签 |
| 预测记录 | q、reachable、正质量各posterior、完整canonical输入 | 精确有限分布；不可把预测的零质量分支当实际样本 |
| 新统计状态 | UPDATED时posterior/s′/step+1 | 只提出结果，不写owner或自动递归；下一调用仍全量验证来源/核/动作 |
| 控制器 continuation | 未提供 | 必须在(s′,posterior)上使用同一冻结完整critic；隐藏均值不是NDU continuation |
| 统计/部署误差 | result中的None | 没有delta0/eta/filter误差/覆盖保证；两份数学界须另有可识别数据与共同有效事件 |

## 公开API

唯一算法入口是 `exact_finite_belief_v1.exact_update.update`。
`BeliefResult` 的 q/posterior 使用 Fraction；容器为tuple/frozen dataclass；证据为不可变 bytes。
`BeliefContractError` 只代表已识别的输入/计数错误，附code/work/可用request SHA；未知系统异常原样传播。
消费者只能在 `status == 'UPDATED'` 时使用 posterior 提议新状态。其余两个status不提供新state；不能靠检查“对象存在”而忽略状态。

## 不自动承诺的桥接

源码没有以一个 `certified=True` 或填写任意hash自动授予权限。外部来源SHA仅作关联，真实原件核对、actor filtration、共同可行动作、计费、epoch/antirollback须由新适配器实接。

下一步如将神经encoder输出接入：先冻结观测/目标时间、模型和量化规则，再把量化后的实际有理prior原件绑定到本核。缺失概率不设0、支持不足不补epsilon后继续沿用旧保证。错误的但归一化的prior仍是错误模型，不由本核的通过条件变正确。

若后续接同一critic的矩，必须记录同一critic版本及每个 `(s′,posterior)` 的 continuation 原值/误差，并用q求均值与二阶矩。当前选择不实现该可选接口，以避免把未取得的critic值包装成可信NDU目标。

固定28案例仍只是手工输入与预期设计，未有可执行资格runner、独立oracle、transport/RUN或实际结果。不得将本源码封存改写成28/28通过。完整候选交独立peer后，实际资格另冻并由Runtime唯一执行。
