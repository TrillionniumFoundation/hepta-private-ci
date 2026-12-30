# Checkpoint 46：联合梯度有限实证闭合、共享 actor 接线与主仓增量审计

本批延续 encoder → 初始状态 → 多输出 forward → 全局 NDU 控制的研究与实现。已经完成新的两进程数学验证，保存完整源码、输入、结果和终态；同时完成共享 actor 保存输入路线的根审阅，以及固定 main 提交之间的增量审计。动态份额原科学任务仍在运行，后续真实模型导数接入和首步份额配置并行开发。

## 1. 本批实际闭合的梯度验证

数学父源为 `8cd860734a7916d6ecab40a86a6be08f38075dde56ad225e04f1011471b11486`；新的完整验证源为 `d2bece59af5ee9ffa58d9661a88a9f7b9af2dc83c8353616a2b50d3e59fbabe2`。根完整阅读了 19 个活跃模块，并核同四个原数学模块、完整父源和独立 peer；随后实际安装和执行。

| 阶段 | 实际 job | 实际结果 |
|---|---|---|
| create-only 源安装 | `1a2c716c3a5-49c7-229fc` | 43 文件、417750 B，完整 readback、exit 0 |
| producer | `1a2c717d45b-49c7-22a36` | 1.0234689170029014 秒，64 成员完整档，exit 0 |
| 独立 saved reader | `1a2c71bffa8-49c7-22af0` | 1.586910233949311 秒，24 成员完整档，exit 0 |

producer 原档为 847224 B / `98f2f11337d16fe8b7fff892a4adf54c0ed64a241aa7f903e45bff2abc1a5634`；saved 原档为 1226013 B / `8cfd8a273137ed942e1b34667e6dbfc3b90d9ccc2d32e684e832f324ede6484a`。两档均完整按固定版本回收、逐页核 SHA、逐成员核 CRC/原字/EOF，完整 report、receipt、源码前后与 H 原件闭合。saved 的最后一批读取遇到一次工具文本解析失败；保留了准确的失败观察，重新读取缺失页时使用相同版本，未重跑任何科学阶段。没有保全的失败完整封套明确标为 unavailable。

独立 reader 实际核验 2751 条关系、17 次全图前向的 170 个节点、85 个风险节点记录、一次共享反向的全部 11 条边、4 次独立 raw-moment JVP、8 次完整有限差分、295 个平方根端点，以及局部 16 原子 law 的 176 个中心矩关系。reader 不导入 producer，不求平方根。八种保存字段错误全部由预定关系拒绝：q 冒充概率余切 g、漏值路径、reset 错折扣、覆盖共享种子、用 μ 代替根风险 q、漏相关导数、错 A/I 置换和重复状态导数。

核心链式关系为

\[
dG=\sum_i q_i\,dv_i+\sum_i g_i\,dp_i,
\quad q_i=p_i\left(1-\beta\frac{v_i-m}{S}\right),
\quad g_i=v_i-\frac{\beta(v_i-m)^2}{2S}.
\]

值路径、概率路径与共享节点累加均有实际保存关系支持。有限差分和方向区间相交仍只作必要一致性检查；本批结论还依赖全字段关系、原图域条件和端点平方验证。

原精确有理区间保存在完整结果中。显示近似为初始值 0.2665626703455205、三个参数梯度 −0.009048486347125347、0.014470420558557791、0.0025556199241399454。浮点显示不能代替原区间端点。

本批数学实际的适用域是冻结十节点 affine-data 图及局部 law/exposure/softmax 接口。真实 encoder、共享 W、400-state 物理模型、hard codec 和动态份额 actor 的联合训练继续作为独立接线任务。根最终实际准入见 `joint_gradient_validation/actual/ROOT_COMPLETE_SAVED_ADMISSION.json`，完整原件随同发布。

## 2. 共享 actor 已有的实现与当前实际前置

`7787a9b6…` 路线已经根与独立 peer 完整审阅。其顺序是：完整成功 DS producer/reader → 原图提取 → 共享 5×9 当前特征 actor → 各策略自己的 children 递归区间 → 独立 route → 原区间 gate。

三张表分别保存 baseline、proposal 和全合法动作 optimal。原 gate 使用 pairwise 方差与保存平方端点；新 witness 使用 centered 方差和有限 isqrt，算术路径不同。固定外部请求测度为 μ=(1/2,1/2)，reset 不折扣，entry/controller/root 费用按原位置计入。九维 actor 输入只含当前资源和已发生历史；内容状态的充分性、泛化和在线 current-state adapter 仍待验证。

新 `e322461c…` 训练包已冻结源码：16 轮、每轮最多两个候选，共享整数 head 的有限 margin 更新。每个候选完整重算自身策略值并过原 gate，接受条件是候选 own lower 严格高于 current own upper；保留所有 HOLD/FAILED、排序、参数与未接受候选。此发布快照中训练包正在独立 peer，尚无训练 actual。

这些控制学习保持 W 与 ordinary J 原件固定。它们能验证有限图内的策略学习子问题；原 shared-W 联合训练的双门结果保持原字，后续另做真实 W/encoder 更新与同目标端点比较。

动态份额唯一科学 job `1a2c6f4dd2e-49c7-222f6` 的最新已保存观察仍为 running，stdout/stderr 当时均为空。日志的当前 EOF 不是终态。没有新增同一科学任务、没有预填成功 reader、没有用源审阅替代实际结果。根审阅的 witness 执行仍等待该确切 DS 全档和独立 saved actual。

## 3. 新发现的训练信号边界与正在实现的修复

冻结 DS 的 root 只允许固定 U，TA/IV 变化发生在最后 flow。固定 hard 输出表和离散策略后，law 在该次 flow 之前计算，之后只有 Stop。因此末次 exposure 没有通向后续可导收益的路径，其条件梯度为零。任意 α 的局部 VJP 正确，并不足以使这个被冻结的末端路径产生非零训练信号。

并行后继正在实现共享首步 simplex 参数 α，使其先改变真实 exposure、物理状态/cache，再进入后续真实 law。当前设计保持两请求完整原图规模：422 个动态节点、416 条分支、26 个 flow context；与 ordinary 部分合计 440 节点和 6912 次 q.step。该设计使用新源身份、新 forward 与独立 reader；本批未宣称它已运行或已获得非零梯度。

另一条接线工作保留原末步零梯度结论，扩展任意 α 的 law/exposure VJP-JVP 和共享 DAG 累加，明确 encoder 初值、共享 W、观测/采样、hard 决策以及 keep_live/tape 的边界。后继非零导数与质量提升必须由新 actual 验证。

## 4. 固定 main 增量：实际进展与部署缺口

本次增量固定 `2d7c12b29d5f1149c3ee8d6d7517c1d68ad3498b` → `025e3b3fd4ab83b703ba1e8a26ee711d2ec8303d`。完整树重建核对 5113 个 tree 对象；37,918 个路径中，本次 882 个非目录变化全部为新增，既存文件修改/删除均为零。codex-rs 树保持 `899b9ba2c526fecd19c99c462736d79f7cbf3166`。

正文范围是 277 个完整取回路径、249 个不同 blob，其中 56 个源/文稿全文语义审阅；完整路径审计与全文语义范围分开列出。3345 条保存关系在独立整数/Fraction 脚本中核对，没有重跑原模型/native/VM。

Copy15 的实际冻结模型推理、owner 生命周期及恢复有原件支持；四组 ex-post NDU−direct 净值差均约为 −4.4×10⁻⁵，训练更新为零。新增校准和 15→5 剪枝仍是条件定理/提案。最具体的部署缺口是：实际 133 依赖路径对照规范 main，仅 53 个存在且同 blob，另外 80 个规范路径缺失。实际快照资格成立的范围与当前 main 入口的部署完整性分别保留。

HIA 当前新增实证是六个 u64 输入的必要准入谓词，16 个案例的 native/VM 功能对照。baseline/candidate 为同一产物，outcome=unchanged、adoption=false。四轴资源、epoch/state、原子扣费与真实模型内核接入仍需实现，单次 FFI 时间不能被解释为性能收益。

完整结论、准确读集、固定提交原封套及源码见 `repository_audit`。本批不会把其他目标、费用、图和模型的数值直接拼成同目标提升。

## 5. 后续执行方向

继续完成唯一 DS 运行的完整回收与独立 saved 验证，随后执行已审的三例 actor/witness/route/gate 与有限 actor 训练；同步实现首步份额真实后继、动态梯度与模型 VJP 接线。以明确模型、数据、费用、目标和 actual 区分各项结果，逐项推进全模态 NDU 训练/推理闭环。没有创建小时续研任务，没有将本批局部闭合宣称为全目标或全部 blocker 已闭合。
