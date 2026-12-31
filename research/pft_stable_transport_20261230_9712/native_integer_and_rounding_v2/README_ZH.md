# 原生整数核验与完整 κ 存储界

本批承接 Git 提交 63800947d6bf23cc01b1eb2e099a11d3462eeb3e 中的同源联合编辑实例。

## 已完成的两项实际工作

- HIA 四个 u32 输入的完整整数乘积比较：一次真实 direct ELF 链，独立模型核验通过，baseline/candidate 各 96 次 native 和各 96 条 VM 参考观察完全相符。baseline/candidate 使用同一 ELF，outcome 为 unchanged，没有 adoption 或优化收益主张。
- 同一候选的全 κ 存储次优性上界：新输出范数舍入公式一次实例化，将上界从约 0.009982 收紧到 0.000372418505，约 0.168 ppm。没有改权重、模型前向或重新训练。

HIA 证明查询为 1 SAT（前提非空）和 4 UNSAT（模型内反例不存在）；五个角色见报告。直接生成的 u32 代码、精确 SMT 原件、当前已观察的验证配置和来源摘要一并提交。任意 u64 乘积比较及多精度有理数求解器的 HIA 化仍未完成；所评估的无 shift 方案超过当前展开预算，未提交执行。

output_rounding 中的准备记录按准备时原样保留，故其中 new_actual_bound_calls=0、prepared_actual_not_executed 指的是历史准备阶段。actual 子目录和实际报告才是之后唯一一次真实实例化的记录。两份记录不可混用为重复或互相矛盾的执行。

## 证据保管

原数学资格详细 trace 的一次丢失及获准恢复资格的两轮成本分别保留。HIA 原 55 文件 source freeze 的原件丢失也继续记录；新清单未冒充旧原件。原执行输入、关键远端 proof/measurement/cost 原件均按已知身份恢复。

完整私有证据在 Library 的 HIA_INTEGER_ACTUAL_COMPLETE_V1.private.zip 与 PFT_Output_Rounding_Actual_V2_20261231.private.zip 中。Git 只发布已列明的源码、理论、资格与公开结果，原始模型、密集权重和全局服务成本历史不在此批。

复核真实执行时应按原协议绑定的 SHA 和资源限制恢复输入。历史绝对路径记录的是原执行位置；移动文件后不能直接改路径并声称原冻结身份不变。全部数值证明的范围为固定基底和指定有限流水线，未覆盖任意完整大模型或去中心化持续学习收益。
