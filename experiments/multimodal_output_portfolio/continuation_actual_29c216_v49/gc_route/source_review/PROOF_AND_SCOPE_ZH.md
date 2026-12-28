# 旧实际 GC 保存图上的三个确定采样路径

## 1. 本次解决的缺口

冻结 sampler `2b7a2ca5…` 已有纯合成八组资格，但它的 `gc_retained_route.sample_and_emit` 要求真实 live GC 行：`gc_forward.validate_row` 会核 `ActiveStep`、issued tape 和对象别名。旧 58b6 图已经关闭，保存的 Python 类字段不构成该能力。本包没有调用该入口，也没有补造 tape、handle、旧 ACK 或 `validate_row` 成功记录。

新 `route_origin` 用同一已审 `open_point` 验证真正完成的 58b6 normal、原 binding、SOURCE 前后、完整 archive namespace 和所消费成员的 SHA/CRC/EOF。新 `RouteEvidence` 只允许九个 terminal view 中的一个 inert `qvi_batch.State` 或 `natural400_readout.StateWords`；其余选定图不得含 class。所有原 typed 验证报告仍逐字对原 pre-ACK comparison。State 留作原物理状态字，永不构造模型实例。

新计算是：保存的 policy/log words → 原 Q192 law 编译 → 固定 u128 分区取值 → 选中完整旧节点 → 原始四模态 codec。本次没有重新生成 child、运行 C0/VJP、更新 owner、打开 target 或执行原 reward。它是先前实际输出族的真实字节发出功能，不是 lazy online generator 或新训练。

## 2. 唯一来源和确定矩阵

原来源固定 job `1a2bd0a8d65-49c7-97b0`、source `58b6b8de988f271dcb033c8bfeff6691a044492d196bde5658170118dcf19353`，只取原 row0/unit02。

| 消费对象 | 个数 | 原标签/关联 |
|---|---:|---|
| 完整输入文件 return | 4 | 八个 `encoder_gc.observed_file:return` 的前四个；与原 `binding.observed[0]` 全字匹配 |
| row index | 1 | `gc.complete_row_index`，phase `fresh_f_row0` |
| policy / fee / offline ledger | 3 | 同 phase 的原完整 return |
| Stop 和八 child terminal views | 9 | 原 row index 的九个六字段 ACK；各自完整 state/raw/output/budget/time |
| event log 的输入数组 | 4 | `gc.event_log_words.0.m.request`，同原 `fresh_f_objective` |
| 合计 | 21 | 不读其它 graph，不称全 16,775 原档的独立重解码 |

完整 archive 报告及原 RESULT 会被来源准入器解析，其中有历史质量信息；不能声称这些文件从来没有评分字段。路由函数只获得预声明的 input/policy/event/node/fee/ledger 投影，旧 objective/terminal score 不参与 support、概率、固定词或路径选择。未打开任何 target body，没有调用 `quality`/`exact_reward`。

`M=2^128`，按源码固定：Stop 的 action/text 为 0；V− 的 action 为 M−1、event 为 0、text 为 M−1；V+ 的 action/event 为 M−1、text 为 M/2。没有重试、补抽、目标适应或读取结果后改词。

## 3. 精确机器律及参考对象

对每个已保存有限 F64 log word，以该词表示的精确实数 ℓ 为输入。参考律为 `exp(ℓ_i)/Σ exp(ℓ_j)`。Q192 exp/log 的严格包络和有限项数来自原字 sampler；不是 libm 的错误模型，也不是对模型生成 ℓ 的实数值证明。Action 使用保存 log_policy，不用其近似 F64 policy 直接代替 exp(log)。Text 使用实际输出 slot0 的全部 94 个词，恰与 full94 库的有限输出族 logit 定义相同，未乘另一个 temperature。

设编译器得到正整数 a_i，A=Σa_i，n 为支持大小。切点

`c_0=0, c_i=i+floor((M−n)Σ_{j≤i}a_j/A)`。

每段长度 N_i≥1，c_n=M。若 U 条件于可见过去均匀分布在 `[0,M)`，则区间查找输出的概率恰为 N_i/M，无 modulo 偏差、拒绝采样或无限循环。完全固定的本次 U 不满足这个随机前提；它们只验证三个实际路由和 codec 接口，不能证明分布、熵、安全随机性或 Monte Carlo 性能。

原库逐 law 给出 machine-to-reference 的精确 TV 与 reference-to-ideal 严格上界：`TV(machine,ideal) ≤ min(1, TV(machine,reference)+ε_interval)`；通用分配项 `(3n−2)/(2M)`。四个 law 的完整包络、计数和词源均保留，未预填上界很小。

Event 采用原 request 保存的 q/p 词；强制 q 的原词等于 RN64(1−p)，p∈[1/16,15/16]。参考是这些正词的精确归一律，非保存 event-log 的 exp 再归一律。这两个语义不能因为旧程序写过 `log` 就称完全相等。未来若要与四 H 的 event-log CE 比较，须另算原库的两个参考间误差；本轮不执行那个新比较。

## 4. 与有限输出族的等价

输入 packet 的 missing 几何由原 `media.admit_packet` 重建并核完整 packet identity。位置是原 `text_block.positions` 的前四个 missing 中第一个；新函数仅复制该输入结构规则，不导入原模型模块。支持固定为 ASCII33…126，不看 target，不取 top-k。

对 selected character c，把整段 `[33:127]` 先置 0、再把 c 置 1，因此原 argmax 唯一返回 c。其余 text 行、该行窗口外和 I/A/V 三个完整数组不改。所有 missing 和 visible byte/sample 仍经原 serialize/decode/assert_visible；完整输入与完整输出都保全。这与 full94 库强制该窗口的输出族在字节操作上相同，不是硬 argmax 的导数。

本轮只准备 Stop、V−、V+ 的三个 text law，未准备其余六个节点。虽然各已准备 law 有严格 TV 值，本结果不能给整行九叶的一个实际 TV 数字。若以后全部条件 law 都具上界，标准耦合才给：路径 TV ≤ action-TV + max_event-TV + max_terminal-TV，再与同定义的 CE/C0 有限图传播界组合。这里保留该条件，不把未知六项填零。

## 5. 状态、时间、停止和费用

原 row index、physical400、raw/output、parent/physics/flow/event identities、全部 path budget 和三个 clock 字段完整保存。新 context 的 observation_identity 明确使用原 `root_identity`，不是伪造 fresh adapter 所要求的 `input_tape.identity`。该新 schema 的含义在 source 中固定。

采样前为五行动检查原 `reserved + controller + finish` 或原 child reserved+finish 不超原 limits。Stop 不执行 dynamic branch；V± 选择已有原 16-tick child。原 C0 的 h=1、physical DT/ticks 与 flow duration 继续分列。未来真正 lazy driver 必须以同可见 filtration 在相同 event law 下生成相同状态/时间/退出/预算结果；本包没有实现首次穿越、连续噪声或 lazy state step，不能从一次 categorical draw 推出 FBSDE 推理闭合。

原规范 Stop fee 为 `static_total[15]+critic`；paid 为 `dynamic_root+current[m]+terminal[m]+critic`。逐 Fraction 核原 fee record，终端整块 P 只计一次。原八 child 离线枚举、原公共 preparation 和原完整 point 工作量仍保留且不退费。本次又实际执行 packet admission、law 编译、取值、三个完整 compose 和全部保全 I/O；其时间/CPU/字节另报，未凭原规范 tariff 给新增 sampler 赋硬件价格。

## 6. 可作何种结论

PASS 只表示指定真实输入/保存节点/固定词下，来源关系、严格有限 law 编译、完整 codec 输出和资源/保全门均完成。失败保留 durable prefix，不增精度、延长预算或换词重试。本轮没有 H/J 值评估，没有新端点价值接受门，没有新 holdout、策略最优或生成质量改善结论。

全局 NDU 是原主目标。逐模态质量 floor 仍是可选额外规范，不从本包无 target 的路由功能推出任何 floor。有限预算 Bellman 的状态充分性、共同单调域、最优 policy 可实现性和真实随机轨迹相容性仍是各自独立前提。
