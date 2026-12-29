# 真实源码接线与本包的权限边界

所有旧源来自同点 V1R1 的原字依赖：
`58b6b8de988f271dcb033c8bfeff6691a044492d196bde5658170118dcf19353`。
本包 inputs/reference_source 为只读证据副本，不是修改/替换原包，也不自动成为可独立启动的
完整 GC import closure。metadata/SOURCE_IDENTITIES.json 给出逐文件原相对路径、长度与SHA。

| 原源 / 函数 | 实际含义 | 新库如何使用 |
|---|---|---|
| eg_point.run_point | 两实际F输入、原GC生成、72seal后旧target、同点五列反向 | 仅来源/范围依据；本新profile需要独立144 seal，不调用旧point冒充新法 |
| gh_terminal.hard_provider | 实际hard joint+4quality，derivatives五个None | 证明held生成路径的零种子，不改旧provider |
| gc_contract.scaled | None变完整raw/output/state零数组 | 明确零路径，无straight-through |
| gc_terminal.validate | terminal_view来源、5列、Fraction共同盒与显式kinds | 新terminal返回同一ABI，kind注明新有限律的连续概率路径 |
| gc_forward.generate_row / terminal_view | 同parent真实16ticks、active flow、原state/raw/output、三clock | 新emit仅消费该真实terminal_view，不复制伪Frame或重置live tape |
| gc_objective._native_forward | 新child→同一native C0，原fee位置 | 保留；新增输出law在gross terminal内部，不另拼独立J |
| gc_reverse.consume | 同图一次5列，J原native VJP，law/p/ψ及raw/output两路求和 | 新两坐标text bar沿此真实链返回T_bias |
| gc_active_reverse | 一次转移5列，inactive identity与raw/output分别回传 | 生成律bar是output bar；不再手乘第二次tanh |
| gc_cells.evaluate/pullback | 原负指数η4 raw/zero与概率、payoff两路 | 相异回报直接复用；相等exact Fraction独立解析恒等分支 |
| visible_modal_critic.forward | 16root readout+4missing+2budget | 当前不读取生成raw/output，故held不绕回生成块 |
| text_block.positions/forward/pullback_affine | 首4原missing、94ASCII、真实16feature仿射与original-head VJP | 首槽固定两结果law；只训练94 bias，非hard argmax梯度 |
| modal_proposals.arrays/propose | 原11完整数组、固定≤1/16步、盒投影、完整返回 | 新wrapper只94方向非零，逐字核其它10块与3槽不变 |
| natural400_media.compose/exact_reward | 原输入长度、94类argmax、round、4payload、原完整硬质量 | 每指定输出实际调用原codec；质量从真实payload重读，不从旧scalar J倒推 |
| gh_codec.emit_and_seal/score | 旧18bundle/72payload的先生成后target顺序 | 只作顺序/计数参照；不冒充适配新144 gate |
| ndu_weighted_driver | 固定标准化law下的C0与ψ/implicit导数 | 概念交叉来源；新固定span公式和p改变span的链分开 |
| mm4_fees | 规范PRICE/whole block/critic、部署抽样未实现、离线账 | 旧位置与价词不改，新增selector增量tariff0是新profile明示假设而非硬件估价 |

## 新增模块

* law_algebra.py：仅有限Fraction局部代数，给定正factor，不求exp/log/cubic。
* law_qualification.py：固定6组、28关系；不是整个text-law/GC资格。
* run_qualification.py：纯标准库一次入口；源SHA前后/原返回先落盘/绝对截止/原ZIP。
* text_law_bridge.py：冻结support、强制一个真实文本字节、原compose/reward调用、真实同点
  terminal概率种子。外部144seal与target release完整来源由caller另审；库没有授权能力。
* bias_proposal.py：原完整16255×5返回的J列→仅94bias的一次固定提案；不运行模型/codec。

原propose的枚举字符串只允许continuous_surrogate_VJP或preregistered_finite_direction，
本wrapper使用前者作继承ABI标签，同时另列新有限输出律语义。数学改变来自完整实际
两结果概率/回报图，不来自这个字符串；没有把旧SSE改名当接通真实回报。

## 未完成且不能靠标签关闭的接口

生成实验还需要独立完整outer：真实18-node到36bundle的全批seal、旧target新消费者、
原fees/owner/非训练输出同一性、before实际反向、after全部重生，以及完整预算/normal。
本包没有借其它profile的PASS补这些字段。纯A资格通过也不能补闭包。

新terminal值使用保留数值CE词，数学实数命题与F64实现误差分开。严格实数接受还需
涵盖额外生成CE的独立endpoint evaluator；普通端点实验可按预声明word目标比较，
但不能把它叫全IEEE或uniform-real改进证书。

## 费用稿窄审

已完整读入 inputs/roots/COST_MODEL_AND_EXECUTION_ZH.md 的保存副本与其SOURCE_SCOPE。
固定图/同域逐输入Lipschitz递推、固定law CE的sup范数1-Lipschitz、逐费用位置传播、
以及 `Delta > delta_trial + delta_base` 排序条件在其明示假设下未见实质漏洞。
没有据此把C0常数设为1或把固定规范价格当实测硬件价；不追加资格门。
