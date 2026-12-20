# 固定 677d 的真实回合列接口：独立窄审

## 范围与结论

已全文读 adapter 6523f1269da702d8f3be54c7b53662bae7cb89f9（220 行），T 初版 848d 的新增 208 行及 final a9c4e497b6122a04097b6d2d5dee30fe85f50ab9 的全部新增记录块，caller 5e4b0b7414a66ba292151a42d2455d8d97db8117（292 行）。final T 共 715 行，旧 ae8ae 的前 474 行原字保留；builder 在 848d→a9c4e497 之间全字不变。所读接口范围内没有剩余静态阻断。

另独立读取固定 failed59 XZ/ZIP 及其八棵 train_candidate JSON，只核身份、schema 和 caller 实际访问字段，25 项通过；12 项字面/计数核通过。没有 import 模型/控制器、AST、codec 重评分、LP/DP、exp/log、随机或远程执行。实际运行、外层限额与完整出版要由后续 carrier 单独保证，本 peer 不预填真实通过。

## 动作与观察

- begin 的真实参数是 h0、mask、四个实际输出词和完成的预动作来源结果；没有 target、context ID、隐藏 sigma 或枚举 node ordinal。原公开 root 查表键仍是 h0/mask，完整新 ROOT 事件另含四个实际 raw、valid/status/complete。
- counts 仅在 READY、实际 h/remaining/mask 与状态匹配、四模态 complete、原五合法动作全部存在时返回正整数 D16/P50 行。feature 域仍用完整公共 history 作目录准入，但动作值按声明 feature＋J；同公共别名匹配多个行时要求 counts 相等，不能据隐藏分支挑行。
- act 调用原控制器并核 ticket 对应同整数桶；branch 只用每动作区间首票枚举完整树，没有随机抽样。计数未被 counts/16→Hamilton 再量化。旧 NN policy/概率/counts 只保存为 reference 字段。
- 持久 J 存在 frozen EpisodeState 的 native tuple；replace 返回新分支状态，不原地改旧状态。根四生成 action 的两个物理分支共享同一 pending 状态的不可变前像，各自真实 emission/advance 后才 observe。
- observe 消费刚产生的实际 raw/status/complete 与实际 h1；同时核原公开 history 和 feature 目录。末步生成不再 advance，只有 observe_terminal。STOP 与 BUDGET_EXHAUSTED 的 framing 不同，包含完整既有事件、最后 action/输出、剩余预算与当前四 payload。
- 状态不符或目录外结果抛 Unknown，不伪造某个失败 payoff。当前固定目录从 all-complete 根开始；它不是任意失败/新 kernel 的完备控制器。未知前缀如何保全与是否形成正常终态是 carrier 的职责。

## 真正调用链与原模型界

caller 在真实生成前绑定 source module bytes、实际 plan、原 59 XZ/ZIP/manifest、完整 677d checkpoint/layout、408 缓存、原两域矩阵与 train bank。模型由固定 from_checkpoint 加载，before/after checkpoint 全字一致；没有把后来的 55 checkpoint 混入这个目录。

每个 context 首先以固定完成票选择 A；仅双列根再以最大 unsigned word选择 B，完整共 22 列。每列全部 76 head/decoder 完成后才调用原 T.evaluate_tree 接 target。随后用保存目录核 76 raw 字节、head SHA、decode/feedback/quality、所有公共 h、参考 NN 词/规范概率/counts、全部 73 终端 quality/fee/net reward/Q32，以及 branch 结构。参考原件不会代替新生成 payload。

单列只要求结构/minmass/P50 可行，不误要求每个 J 的 floor；success 与 all-error-A 的完整 occupancy 混合才用原四条件均值 floor。两域各八根用原 1/8 权重和共同缓存中心汇总 cost；没有重新 exp/log、没有 optimizer，也没有将成本区间当新 CE 数值。source_uniformity_or_independence_verified=false、actual_preaction_source_cost=null、acceptance_or_deployment=false 均保留。

此调用者会做 22×76=1672 次真实 head/decoder、22×9=198 次参考 policy、22×45=990 次枚举 act；这些是未来执行工作，当前尚未运行。W.load_bank 的 input/target 解码另外 64 次，不能只报生成 decode 数。

## 事件图和后继 promise/R

每列 1 BEGIN＋45 ACTION＋8 OBSERVE＋73 TERMINAL=127 事件；45 decision 边和 81 physical 边共 126，满足完整有根事件树数量。每 node 的五 decision 概率是 counts/16；STOP 的物理后继概率 1，生成的两个后继各 1/2。逐 leaf 由此恢复 rootSTOP=64k4、firstSTOP=2kaℓ4、depth2=kaℓb 的总 1024 质量。

事件索引、payload索引和带 sigma 的 audit path 只作记录引用，不送 adapter。full typed frame 可由保存 raw_hex、decode/status/complete、初始 payload、history/current引用重建，SHA只是索引。private J 单列条件 law 显式标注；这些事件不是每过一行状态就增加一次效用聚合或物理时间。

记录中 promise 仍为 null，new_recursive_utility_evaluations=0。后继一般 R 必须另冻结信息时点、terminal reward/费用位置和递归核，不得把这里的合成/实际事件计数冒称一般 NDU 已运行。持久 J 的公开程度也需显式选择。

## 已修的负审记录与剩余边界

初版 848d 的新记录器继承旧 markov_state 文本“actor uses original h only”，会错误描述新策略类。final a9c4e497 已仅在新 record.update 覆写：c/current h＋完整公开事件/持久 J，counts 使用声明域，h-only 仅属于 reference NN。原字历史保留；同期新增的显式事件图块已完整读，未改 builder 或旧默认函数。

已独核原八树包含 verify_physical 所访问的全部字段，包括 normalized_represented_probabilities 与原 terminal reward_q32_raw；caller 是在 evaluate_tree 后调用 recorder，因此 quality/fee/reward 前置条件成立。没有把记录器单独调用的成功作为假设。

caller 是可消费的函数组件，没有自行提供进程限额、正常退出/失败前缀出版或完整接收契约。模块身份检查发生在模块导入之后，受信任的冻结安装与先建立的运行资源边界必须由 carrier 保证；本报告不是对尚未给出的 launcher 的通过结论。
