# 既有 evaluator 结果的只读摘录

这份补充只读取已封存 q1/q2 ZIP 的 JSON 与 SQLite 副本，新增 model、HIA、训练调用均为 0。原执行结果、协议和 archive 不变。逐文件来源 pin、完整数值和表计数见 [READONLY_DESCRIPTIVE_EXTRACT.json](READONLY_DESCRIPTIVE_EXTRACT.json)。

## 已有描述性概率指标

| ACT40 指标 | 固定清零候选 | inverse 后 / 原基线 |
|---|---:|---:|
| raw diagnostic cost | 1.5 | 1.5 |
| recommendation diagnostic cost | 0.5 | 0.5 |
| Brier（有概率的 40 行） | 0.30190348535755496 | 0.3018084734660983 |
| NLL（有概率的 40 行） | 0.8095083982243667 | 0.8092686059703672 |
| 非 `None` 概率数 | 40 | 40 |
| OOD abstention 数 | 0 | 0 |

清零控制的 Brier/NLL 稍高，但这两个量不属于本次接受门；不能事后把它们加入门再解释本次拒绝。真实拒绝仍来自预声明的 PRICE32 输入 ACT2 logits 保持失败。这些指标只描述已暴露缓存，不构成新校准实验。

## evaluator 内部成本

| 阶段 | candidate | restored |
|---|---:|---:|
| import + numeric setup wall | 1.5554173169657588 s | 1.3344179328996688 s |
| 72 次 head + v2 inference 循环 wall | 0.013027909910306334 s | 0.004987091990187764 s |
| evaluator 内部总 wall | 4.0237372810952365 s | 2.8337545020040125 s |
| evaluator CPU | 2.3281611300000002 s | 2.07835249 s |

这些内部测量嵌套在主报告的子进程 wall 中，不能重复相加。循环差异来自单次已测运行，不能视作两种算法的速度比较；本次没有 native head evaluator 的对照。它表明依赖加载与完整包核验值得单独优化，但若替换算术后端，必须另行验证实际 F32 舍入和决策边界。

## SQL 与摘录过程

q1 原库的 contexts、requests、costs、execution_budgets、slots、leases 均为 0，完整性检查为 `ok`。q2 原库完整性为 `ok`，有 3 条 leases，全部 `active=0`。这些是 archive 内原始数据库副本的只读观察，不覆盖完整 owner/request/plan 关联审计。

最初的摘录尝试将 WAL-mode SQLite bytes 用 `deserialize` 加载进内存，查询 schema 时因 backing-file 不可用而报错，未产生描述性 stdout；原失败 source、stderr 与可信 exit 1 已单独保留。恢复尝试将同一原 bytes 放入新的私有目录，以 `mode=ro&immutable=1` 打开，查询后再次确认 DB bytes 未变，可信 exit 0。两次均未调用模型或 native 服务；该摘录错误不属于 q1 科学运行，也没有改变 q2 的成功身份。
