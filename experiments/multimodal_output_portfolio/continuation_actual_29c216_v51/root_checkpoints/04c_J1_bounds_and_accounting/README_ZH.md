# ck04c 候选：J1 读回、两 scope 账目与文本上界

本批只建议新增 `root_checkpoints/04c_J1_bounds_and_accounting/`，基线为 `ce783ff54e60d892133de621b7f030fb610b3d31`。04a、04b、旧核心及先前失败原件保持原字。此处是供 root 审阅的候选，尚不代表已发布。

## 已完成事实

| 对象 | 实际结果 | 结论范围 |
|---|---|---|
| J1 935c reader | `1a2c015d78e-49c7-1159e` PASS，完整消费 producer 61,538,327 B／5,277 成员、1,031 typed 图、3,117 CAS、1,054 own ACK，0 新科学调用。 | 原选取 J 两端均 0.7191079909160465。paid joint 从 0.6558853681140263 升至 0.6558856144726931，仍低于共同 Stop；原 HOLD、0 接受、无外部采纳保持。 |
| c851 两 scope 账目 | `1a2c00b8029-49c7-113ab` PASS；完整 346,601 B ACCOUNTING，18 hard pairs、8 native pairs、47 CE pairs、72 payload pairs。 | 复用旧 J R2 typed 准入，分析 `00_current`／`00_trial` 保存关系；不是因果干预或新接受。 |
| 9440 文本界 | Desktop `1a2c0236ed3-49c7-11837` 正常完成，0.411071656 s，722 DP cells／128 有理二分／16 word operations。 | 结论 BOUND_INCONCLUSIVE。Colab plan 成功，但 execute busy、inspect PLANNED；没有 Colab 数学执行。 |

## 旧 J 下降的账目

旧 shared-W J 从 0.7458153603670373 降至 0.7330747738449443，原 HOLD_NO_STRICT_J_PROGRESS 保持。第二开发行九个 hard 文本质量均精确下降 `1/11`，瓶颈从 V 变为 T；这是旧 shared-W 实验，与 J1 的共同 Stop 不同。

该行 hard Stop joint 约下降 0.0477080546665：平均质量项约下降 0.01136342124，min 项约下降 0.03634463343。八个 C0 系数变化账目项都为正；剩余 E 项的最大值差贡献约 4.742e-16，固定费用没有变化。完整精确分数及记录关系在 `accounting/ACCOUNTING.actual.json.gz` 和解释包中。

这是定量伴随，不证明文本变化独立造成全部 J 下降，也不把 E 当作精确风险扣减或完整误差界。条件提案方向为正不能代替真实完整 J 端点验收。

## DP 未排除改善

当前 J1 文本 actuator 只改 input missing 的前四处，其他 output 从同一 parent carry。DP 将这四处放松为独立 ASCII 集合，求可达输出超集的最小字节编辑距离。实际 Stop 距离 8，放松值 4，归一化长度 19；文本质量上界 `15/19`，joint gross 上界 `33/38`。

理想 active 上界约 0.7779077171778371，机器上界 `1785141816800253/2251799813685248`，约 0.7927622188931296，均未排除原 Stop 0.7191079909160465。因此不能发布“这四处必然构成无法改善的瓶颈”，松弛 witness 也不是可达 allocation。

最近的方法问题是利用当前 parent/head/flow 原件收紧四槽中可能成为第一 argmax 的 ASCII 集合及其统一机器界。扩大真实可控支持是另一新 profile，不能从本次未判定推出它必需或已正确；其 forward/VJP 与完整 J 接受须另验证。

## 原件与边界

三个 `ROOT_ORIGINALS.zip` 保留 J1 reader、c851、DP root 的固定完整文件快照，工具封套原字不经 JS 解析再序列化。完整源 ZIP、历史 null 交接、source-only peer 与实际结果分层。新 DP 由明确的 Desktop wrapper 执行，wrapper/normal/资源/结果均保留，不冒称执行了 Colab entry 或同一 profile。

J1 reader own ZIP 9,873,317 B／58 成员与 c851 own ZIP 7,493,187 B／47 成员仍只有原远端 pin，未在本候选重新下载。c851 本地快照没有单独 ACTUAL_LOGS 文件，不由 STATUS 字节计数重构 stdout。旧 tuple ABI 等失败通过确切 04b 路径保留，不被 PASS 覆盖。

`INDEX.json` 给出候选 pins；`CANDIDATE_ORIGINALS_INDEX.json.gz` 给出所有原件到新容器的完整映射；缺件及范围见 `MISSING_AND_BOUNDARY_ZH.md`。每阶段保守新增文本不超过 489 行。本批只读取保存结果并打包 immutable blobs，最终 tree/commit/ref 由 root 审核写入。
