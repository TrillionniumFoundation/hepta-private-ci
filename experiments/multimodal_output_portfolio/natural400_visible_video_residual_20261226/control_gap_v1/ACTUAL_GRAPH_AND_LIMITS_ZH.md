# GenV3 的实际控制图、负结果与接线位置

## 已执行结果

本报告只分析已完成的 GenV3：源码 commit `1e5f5ab2039fd42b43124a0441edeb4f876d7b7d`，源码清单 SHA256 `bf6ee97c714432e53f594b57b787700d039ca52fd6b4f9ded7c695340c3bd254`，正常作业 `1a2b51f09fe-d253-378a0`。原 RESULT 为 106034 B / `14a2fdf22e3fbefb903633cefedb5df2ce763190a457d40d76d145aa53b5a736`。逐字源码与原件身份列于 `SOURCE_PINS.json` 和 `ACTUAL_EVIDENCE.json`。

16 个 context 各产生三个实际 bundle，共 48 bundle、192 payload。router 全部 16 次修复。保存的 F64 external CE 为 no repair 0.7200228504772992、fixed repair 0.7235995631317638、paid router 0.7230995631317637。每行 router 的硬输出与 fixed repair 相同；它多付精确 1/2000，所以同一实数 law 下 CE 恰好低 1/2000。F64 汇总差值末位的舍入不改变这个以原 Fraction 净值和同 payload 为依据的结论。

fixed repair 在全部 16 行相对 no repair 的精确净值严格增加；增加区间为 `[6740207/10653696000, 2063191/235008000]`。router 相对 no repair 也逐行增加，但它的增加区间少 1/2000。这里支持的是本次可见插值算子的收益，未支持收费选择器比固定修复更好。

本次实际调用量是 generation 848、scoring 176，合计 1024 个包装调用；0 foundation、0 QVI tick、0 actor、0 innovation、0 C0、0 参数更新。原 16 个 context 在本次评分后已暴露，今后只能称开发数据。此结果不是未偏的 population 收益估计。

## 逐函数执行图

| 位置 | 真正消费的输入和返回 | 对动态控制的含义 |
|---|---|---|
| `fresh_generate.run` | 既有64个 embedding，16个原 observed packet，原 d891 完整 owner | 原始模型参数未更新；没有新编码 |
| `anchored_prefix.make_anchor` | missing → `input.forward` → `q.initial_state` → 原 readout/composed 四头 | 每 context 只建立冷初态和根输出 |
| `fresh_generate.execute` | 原根输出、可见首尾帧、固定 mode | 显式拒绝 `decision.physical_edge`；不调用旧 `anchored_prefix.execute` |
| `conditional_repair.choose` | 可见首尾差值 r、预先固定的仿射 conditional-CE 假设 | 没有 actor、belief 更新、目标反馈或 C0 反解 |
| `video_residual.repair_block` | 首尾 RGB8 字节、前一个 video 数组、block 序号 | 16 个整数插值块；它们不是16个物理 tick |
| `media.compose` | 前三模态根输出和插值后的 video；原 observed bytes | 四种真实硬格式，保持 visible，不接触 target |
| generation close/readback | 全部实际 typed 返回和192 payload的完整读回 | 此后才释放16 descriptor及64 target payload |
| `fresh_score.score` | 原硬质量 Fraction、原完整 fee、原 exp/log 返回 | stop-only external CE；本任务里 NDU 字段与该 CE 相同 |
| `fresh_score.analytic_matched_policy` | 已保存 gross 与另一固定决策的费用 | Hepta 与 policy-matched Direct 都只是解析对照，不是新执行 |

`q.initial_state` 确实使用输入和边界 adapter，不等于完全没有神经/状态计算；但 `q.step` 的 call/put、first-passage flux、FIFO reset、escape 和16步演化在本次全部未调用。多生成一个 mode 只重做可见修复/compose，不会让物理状态更有信息。

## 为什么全部选择修复

固定假设是 `CE_no=11/16+5r/16`、`CE_repair=1−25r/288`。故预测增量为 `5/16−115r/288`。paid router 的局部门为严格增量大于修复费 `P=1/2000`，即 `r<11232/14375`；相等时停止。controller 自身费用在其两动作比较里已经沉没，但与免费 static bypass 比较时仍须计入。

从原保存 scalar 返回精确重读得到本次 r 的范围 `[20561/391680, 199/544]`，均低于这个阈值。这解释了 r=16；不是遗漏执行某个分支，也不是从真实 target 在线选动作。这个仿射假设的源码明确 `natural_conditional_law_validated=False`，当前数据没有把它校准成自然总体的条件 CE。

旧仿射假设只作为当时冻结的路由模型保留。若未来要选动作，应比较同一可见条件下的 stop/continue moment 与真实费用，而不是把一个已观察到的 target 质量塞回在线路由。旧阈值不能在看见这16行结果后更改，再冒称同一次实验。

## 旧可选16 tick为什么仍无输出贡献

`anchored_prefix.execute` 另有一条未被 GenV3 调用的兼容路径：它推进 `state`，保存每个 tick 和最后状态；但 `repair_block` 的参数只有可见几何、旧 video、序号。末尾仍是根的前三输出加整数插值 video。最后状态只进入返回元数据/identity，没有进入 head 或 repair 数值。

因此，对相同 repair/stop 决定和 observed 输入，它产生的硬 payload 与直接实现逐字相同。多付18P的路线不能因“发生了16步”而有质量收益。policy-matched Direct 必须采用那条路线的同一19P阈值，不能用实际 paid router 的1P阈值偷换它的决策。我们不建议执行这条源码上已知被更便宜同输出实现支配的兼容路线。

## 新源候选改变什么

`source/prefix_output_control.py` 使用已发表 actor24/learned-readout/initial-Walsh 核心，在 N=1 上真实执行选择的历史：当前完整 state → learned readout → 原 actor → 原 innovation → 原 driver offset →16个原 `q.step`。发生继续之后，终端 `composed.forward` 的输入是这条历史的实际末状态；它不接受旧 Tree、缓存 leaf、手填 path 或 target。

静态 `static_head` 保留同一完整新 owner 的根状态输出。`direct_visible_repair` 用同一根 readout，但只计算 text/image/audio 三个 head；video 的全部 missing 坐标由原可见插值算子决定，因此跳过无用 video-head matmul。新增 `direct_root_actor` 是一个明确不同动作语义的廉价对照：根 actor 的 Emit 用根 head，A/B都使用可见修复。它不是物理 A/B 的同 law 实现，不能拿它的结果替代 actor72 硬缓存目标。

在 `state_prefix` 的非终止点不计算四头；depth2强制 Emit时不再算 actor。所有实际 tick、完整 signal、readout、head、硬 payload 都先经保全接口返回，再做返回后的断言。四种 mode 的一次部署成本与离线21路枚举成本分开；代码不调用原 `core.work()` 的未准入 tariff，也不伪造旧 Tree seal。

## 没有闭合的部分

这个源级变化确保 state 对输出有一条实际数值通路，不保证推进后的 state 对任务有用。learned8 只更换16维投影中的8维，不使392维合法状态可逆。A/B仍是同一个物理系统的两种驱动，不是四模态资源 portfolio。actor读取的 learned mass 能影响选择，但 kernel仍只读boundary8+encoded5+clock2；C0系数在另一评价器中由固定映射产生，推理本身不求 C0。

当前完整硬 N2/21路 producer 由 ndu_theory 唯一维护。本片不复制其目标门或产生第二份硬 cache。先取得该 producer 的真实完整结果；如果所有已存终端净值仍不超过同 owner 根静态，继续只调 actor 不能解决瓶颈。若存在有成本的有利路径，再谈 actor72 路由或本 prefix 的真实执行资格。

即使新路径的实际输出变好，还必须分别通过 hard external CE、固定参考评价器下的 recursive NDU、同 owner 静态、廉价 Direct 与实际算量比较。不能把 driver 改状态所引起的风险系数变化解释成固定偏好下的生成质量收益。
