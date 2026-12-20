# 在线准入的同任务时间序补充

独立审阅发现，v1 已验证 ticket 不晚于 refinement dispatch，并验证各 ticket
有序，却没有约束本 slot 的 initial dispatch 不晚于自己的 ticket。
该遗漏不改变实际 actor 的执行顺序，但会使一类内部不一致的人工回执被 parser 接受。

v2 只把一个 `need` 调用收紧为：

```
previous_ticket_time <= initial_dispatch_time <= ticket_time <= runtime_wall
```

这些字段均以同一 task 的 monotonic start 为零点。真实 actor 串行完成每个 slot，
故上式不改变任何合法动作、费用定义或科学方案。原来的 ticket≤refine dispatch
和全体 dispatch 有序检查继续保留。此处不把 generation wall 加到 dispatch 时点：
generation wall 从更早的 prompt 准备开始，那样相加会错误地重复计算一段时间。

验证先固定保存 v1 源码和提交分组清单，随后逐字节确认唯一变更就是这个 guard。
原版和新版对一个含 128 个人工调用、96 个 slot 的合法流程返回相同结果。两个定向
反例分别让 ticket 早于自己的 initial，或让下一 initial 早于前一 ticket；原版接受，
新版必须只因新增 causal-clock guard 拒绝。先前 27 项验证及其精确源码身份保留，
没有无意义地重跑与此差异无关的测试，也没有将它们写成在 v2 上重新执行过。

这些检查验证回执的内部一致性，不证明时间戳由独立主体认证。actor 观察到了
文件 fsync、replace 与归档过程；未验证目录 fsync 或断电后的元数据存活，不宣称
对断电故障提供额外的持久性保证。没有模型调用或真实评分标签读取。
