# 第三次正常入口：原任务和预算不变

固定源码 6cb367e72dec0074609503cd25917f3b8539ee5f。
完整 CONFIG 4075 B，SHA
08c91941a20986928c775f642b5ba9182c2ac968def1bac28912f130e140c03e。
29 个静态合同检查通过，上传后的远端完整 CONFIG 也已逐字回读。

两份完整 workload、原 episode 标识、模型/Python 源、4 梯度步、
学习率0.25、L2=0.01以及所有生产期限、源读取和数值预算均不变。
只换新的 namespace/output/run/attempt/snapshot/model-lease 身份；
前两次原失败及各自2个 Qwen forward的成本保留。
本次不复用它们的 grant 或旧执行目录。

已取得645个核心测试、另2个显式CLI测试和当前6cb的真实规范排序回归
证据。原核心 gate 因漏选CLI targets而FAILED、原单测wrapper因只匹配
复数tests而漏计单数，两个原状态都保留；所缺CLI在同原source独立
执行，单数计数则仅核完整原日志，没有重跑。

唯一启动身份：
ca1a-native-normal-readout-third-identity-6cb367e-v4-20261208。
启动请求和随后只读 durable inventory 都遭 MCP request timed out。
当前没有 job id/终态回执，因此实际执行、forward、fit、发布及后续
任务状态均 UNKNOWN；不能填写0，也不能当运行成功。
下一步仅定位这一个原身份或读取其原件，不新发另一份相同科学任务。

原固定测试外壳已是30秒×20（600秒），本次没有修改；这只覆盖整条
5 CLI流程，生产Memory/Replay/ModelUpdate/actor时限保持原值。
即使正常流程成功，其目标也只是数值真实变化、发布、冷恢复和下一
任务的shadow消费；fixed-left仍是实际策略，资格采用与B收益仍未证明。
