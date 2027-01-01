# 原第五差异公式有限规则消费者：独立结果审查

## 结论与绑定

只读核查原 `qualification/RESULT.json`（32,140 B，SHA `f1489ae8948d62daa061d37482de08f334cb383b862242f21ebf1fbacc3c8cae`）、`DERIVATION.json`（442,745 B，SHA `8e69c829dc758d474acb69070ecf4d88455537d4205bf6001d97675fed0007bf`）、进度、输出清单和原工具执行回执，结果相互一致。协议仍为 `f69debce8358dfc53f33983b777f326154a8b7a8a388d2d164d292e6d7e7db40`；42 个原输入的当前 SHA/大小均与协议及 before/after 相同。

本审查没有导入消费者模块，没有再运行原查询规范化、ROBDD apply、控制、求解器、模型或原生工件。相邻 `INDEPENDENT_PUBLIC_TABLE_READBACK.json` 保存了独立的公开表一致性检查；这里的“核查”不表示重跑了一次语义证明。

## 六项记录及原公式链接

| 固定检查 | 原记录 |
| --- | --- |
| simultaneous let 的外层绑定 | BDD 0 |
| 错误 sequential let 声明 | BDD 1 |
| 原完整第五差异公式 | **BDD 0** |
| 非法域返回 2 改为 0，仅一个叶子 | **BDD 65，非零，拒绝证明** |
| 最终 unsigned 比较反向，两个 guard | **BDD 3478，非零，拒绝证明** |
| 未支持 bvslt | 构造时明确拒绝 |

DERIVATION 的 `all_checks` 与 RESULT 的六条记录逐项相同。原四个 assert 中最后一个，通过导出的 normalized-node map，再到 Boolean-node/BDD map，实际连接到终态0；不是只读一个独立成功字段。两个错误变体的非零 ID 都在导出 BDD 表中。它们仍是抽象未证明结果，没有升级为程序生成的具体位向量反例。

## 导出表的结构与计数

逐项检查全部 3,479 个 BDD 节点：0/1 是两个唯一终态，另外3,477项均有合法且向前存在的孩子引用，low/high不同，内部边的变量 tuple 严格递增，`(variable,low,high)` 没有重复。共44个变量、22个 unsigned term pair，与统计相同；每个 pair 指向同位宽的合法 typed DAG 项。

577个 typed DAG 节点的引用均指向先前节点，节点记录无重复。308条规范化映射和125条 Boolean/BDD 映射的引用范围及类型相符；98条 rewrite trace 的 source/target 均有效、类型不变，逐规则计数与 RESULT 一致。这些是原表的结构检查，没有重新执行任意 rewrite。

两侧各17条 outcome 的 guard/normalized guard/BDD引用都与 DERIVATION 相符；每侧14 abort、3 return，返回常量分布为15个0、一个1、一个2，memory均指向原 initial_caller_bytes。两侧 `(guard_BDD, kind, returned_word, memory)` 多重集合相同，17项对应关系是完整双射，未丢失任何终态。原记录给出每侧 coverage_BDD=1、136个互斥对；136等于C(17,2)。本次检查了这些原记录、引用和计数，没有再次计算两侧 union 或272次交集。

## 终态、资源和旧结果

原工具回执绑定 session14150，实际最终 exit0，stdout 的 complete/status 与 RESULT 一致。三条原进度记录依次为读取34分支、原公式BDD0、六检查与终态对应完成；输出清单的三件文件大小/SHA全部匹配。

原程序记录 wall0.466045613秒、CPU0.352373677秒、最大RSS19,264 KiB；Python3.12.16、RLIMIT_AS软/硬均512 MiB、CPU90/95秒、affinity[0]、nice10。未观测cgroup OOM计数的字段明确为false，不能把进程资源观察改称整棵进程树/cgroup资格。

旧前四个 solver 结果逐字结构等于旧四件原结果JSON，原第五件仍为 UNKNOWN / out of memory。新结果没有把旧v2退出或旧第五查询改成成功，也没有重新生成模型、查询或工件。记录中的 solver import/query、native、model/training、retry均为0，forbidden_attempts为空。

本次支持“旧四项既有结果 + 同原第五文件的新有限规则结果”在原独立Core/x86/ELF模型和既有caller/loader假设内组合完成。硬件完整语义、整个HIA语言、并发/信号/故障、执行授权等旧边界保持；没有由此推出模型能力、checkpoint质量、训练收益或生产部署资格。
