# 窗口状态与任务守卫增量核验

[前一次](MAIN_40_ZH.md) 截止 7be73a1。新取 [83a71aa](https://github.com/TrillionniumFoundation/hepta-private-ci/tree/83a71aaa19411041c75cffcec19d756046f53ef1)，逐个复算两者之间 254 个变更路径的 Git 对象、长度和 SHA256。[清单](main_41.json) 共 6,704,601 字节，253 个新增路径、一个修改路径、250 个不同目标对象。下列分类仅覆盖这段增量。

| 路径 | 路径数 | 本次判断 |
|---|---:|---|
| [自由边界研究](https://github.com/TrillionniumFoundation/hepta-private-ci/tree/83a71aaa19411041c75cffcec19d756046f53ef1/research/hcsn_free_boundary_audit_20261230) | 7 | 新证据摘要和阻碍清单。固定快照树计数与逐项语义审阅需分开 |
| [两层窗口](https://github.com/TrillionniumFoundation/hepta-private-ci/tree/83a71aaa19411041c75cffcec19d756046f53ef1/tools/hcsn/free_boundary_renewal_network_20261230_r2) | 9 | 原运行 14 项过门，四条控制平均损失仍从 0.02328225 上升到 0.02372037。新增了状态测度证明 |
| [后验任务](https://github.com/TrillionniumFoundation/hepta-private-ci/tree/83a71aaa19411041c75cffcec19d756046f53ef1/tools/hcsn/task_margin_edit_20261230_r3) | 10 | 已修正 LP 返回后发生异常的记录顺序。此处只看到接入和机械故障测试，未将新 48 维协议计为已获科学结果 |
| [不应期编辑](https://github.com/TrillionniumFoundation/hepta-private-ci/tree/83a71aaa19411041c75cffcec19d756046f53ef1/tools/hcsn/window_task_edit_20261230_r3) | 9 | 旧正向计数改动被四项识别为损失，提交保持原权重。新协议的单点方向取自已知目标，四个已见控制负责接受或拒绝 |
| [NDU 端点投影](https://github.com/TrillionniumFoundation/hepta-private-ci/tree/83a71aaa19411041c75cffcec19d756046f53ef1/research/ndu_portfolio_continuation_20261229/dyadic32_actual_v1) | 219 | 原 24 个候选、8 次验证，非本分支重新执行。把记录方式用于检查拒绝和落盘边界，未并入神经任务准确率 |

## 对当前实验的影响

- [完整状态流](https://github.com/TrillionniumFoundation/hepta-private-ci/tree/83a71aaa19411041c75cffcec19d756046f53ef1/tools/hcsn/free_boundary_renewal_network_20261230_r2/STATE_FLOW_ZH.md) 在固定系数下用活动距离测度和不应期年龄测度闭合。只保存末端期望计数、流量会漏掉尚在等待的质量。继续计算时不能用刚开始的同均值单元代替。
- [本分支的连续盒排除](window/WINDOW_ZH.md) 限定了固定通道的同时改写。另加绝对年龄和 [命中后的切换](window/TAIL_ZH.md) 才能在保留整个前缀的条件下改变长期输出。该证明为固定系数、特定策略服务，没有处理任意移动边界。
- 对正式任务，应把目标损失、保存后输出与原正确项损伤分别测量。即使长期指标得到精确逆解，也不会自动改善只读保护区的分类器。

本次确认了增量对象身份并审阅上述接口和结果。没有在此复跑封存资格，也未把其他分支在此提交后的变化计入。
