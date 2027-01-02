# 后续最小模块：带版本绑定的 diag-SSM 导数 eligibility

本文件是根据本轮已完成梯度实验提出的待实现接口。它没有在本 PR 中接入产品，也没有追加训练或任务评估。优先 diag-SSM 的理由是其真实递归 Jacobian 对角、参数拥有明确输出坐标，精确导数痕迹可以压缩；这不是宣称它比 GRU/CfC 更强。

## 必须保持的数学对象

对固定本地编码器 θ，输入 x 不随 θ 改变，初始 h₀ 与 θ 无关，定义每参数所属坐标 j(p)：

    e_t[p] = α_j(p) e_(t−1)[p] + ∂F_j(p)/∂θ_p
    g_θ[p] = Σ_batch λ_T[j(p)] e_T[p]

该式的精确性依赖真实 `diag_ssm` 算子、固定参数版本、正确初始导数和完整观测顺序。读出参数梯度另算，不能混入 e 的参数 layout。若输入由同一 θ 控制的上游网络产生，额外输入链式项不在此本地合同内，必须显式拒绝此种“全系统梯度”声明。

## 一个可实施的状态与调用边界

| 对象 / 调用 | 最少内容与不变量 |
| --- | --- |
| `DerivativeTraceIdentity` | operator/loss 版本、encoder checkpoint 原字节摘要、参数 layout 与 owner 映射、dtype、cell/sequence ID、初始态及初始导数的语义 |
| `DerivativeTraceState` | h、逐参数 e、已处理 step ordinal、输入/前态摘要链；状态与 trace 同步持久化 |
| `advance(observation)` | 验证唯一且连续的 step；调用真实算子计算 h 和即时导数；在同一参数版本内更新 e；缺失或重排步骤必须可见 |
| `freeze_terminal(action, head)` | 固定 terminal h/e、action、读出参数与 loss/mask/weight 定义的标识；延迟标签必须引用此 snapshot |
| `teach(target_evidence)` | 从冻结读出和实际目标计算 λ 与全部 head 直接梯度；产生逐参数原始导数记录，不自行提交更新 |
| `propose_quantized_update` | 独立记录 Q32 编码、乘积、clamp、信任域后的差异；只产生受既有权限和证据规则约束的候选 |

这不是新的任意广播入口。精确浮点梯度先保留，然后才映射到现有 `ParameterPlasticitySignalV3` 的逐参数记录；每参数 e、modulator 与步长的分工必须写定。Q32 输出即使合法，也不应再标成与原浮点 BPTT 逐位相同。既有参数数目上限、mutation allowlist、证据和独立 EVAL 继续生效。

若标签延迟到达，需要保存相应 terminal snapshot。一个时间点的 trace 为 O(P)，不意味着任意多个未决标签或 episode 都只需 O(P) 总存储。batch、多个 cell、多个待教事件以及日志分别计入成本。

## 明确拒绝与截断语义

编码器参数改变后，旧 trace 不再是新参数版本对其历史状态的导数。最小实现应拒绝继续宣称精确；调用方只能选择对固定数据重放，或显式开启 truncated 模式并将边界态视为常量。简单清零 e 而继续使用旧 h 是一个截断目标，不能冒充原始全序列目标。读出参数在 terminal snapshot 后被修改，同样不能使用新 head 偷换旧教学事件。

同一 terminal 事件重复提交、跨 sequence/cell 混用 snapshot、错误 parameter layout、改变模型版本、缺失观测、过期教学 head、不同 action/mask/weight 等都必须产生可审计的拒绝或明确模式转换；不得悄悄复用活动痕迹。持久化恢复须恢复 h 与 e 的共同版本，不能只恢复其中一项。

## 最小后续验收与停止条件

1. 先实现上述纯状态与导数模块，用本轮保留的固定输入和原 BPTT/有限差分比较。这里的额外执行须独立冻结计划；本轮结果不作为未来模块已经通过的证据。
2. 下一阶段只增加一组短的 streaming / snapshot / restore / delayed-teaching 路径，确认与同一固定目标的批处理梯度一致；记录所有实际调用和状态原字节。
3. 参数版本变更的处理必须区分“拒绝”“重放精确”“明确截断”。任何一条版本或目标绑定不明确，停止进入更新候选阶段。
4. 再验证浮点导数到 Q32 proposal 的误差和限制。若量化、裁剪或信任域破坏预登记误差预算，保留拒绝结果，不调整门槛使其通过。
5. 最后才做 matched-budget 学习比较：同初始化、同目标、同样本顺序、同更新次数、同参数与计算预算，BPTT 是强基线。只有留出任务的独立 EVAL 才能支持能力收益；梯度等价本身预期给出同一学习轨迹。

GRU/CfC 的候选后续模式应另行命名为 dense-exact 或 approximate-credit，并公开保留本轮反例。对角时间近似的梯度误差不自动证明任务表现差；反过来，单个任务学习成功也不能把该近似说成精确导数。随机反馈、learned teaching signals、低秩 trace、eligibility 本身的元学习都需要新的单一差异实验，不能从本轮顺带推出。
