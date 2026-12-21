# B54：两个普通功能修复设计与范围限制

本文件是固定源码静态设计。没有写入生产 postimage、启动进程、构造故障运行或执行测试。全部原科学菜单、门限、结果、历史失败及 UNKNOWN 保留，ROOT 负责决定并执行后续独立候选。

## F54-01：固定结果比较缺少基数核验

原文件：`qualification/cell_circuit_route_20261208/qualify_identity.py`，Git `0b26eb3a18abfe4bd29b270fb127137aa844824d`，134 行。[64–69](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/9b849ab60cb26677831b3fcac409317093e9585e/qualification/cell_circuit_route_20261208/qualify_identity.py#L64) 读取两个结果列表后直接用 `zip(a, b)` 做逐字段比较；[123–128](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/9b849ab60cb26677831b3fcac409317093e9585e/qualification/cell_circuit_route_20261208/qualify_identity.py#L123) 写固定两 case、四 head comparisons。zip 只遍历较短列表，所以仅由这段代码无法证明固定全部比较已经发生。此结论不声称已有实际作业错误通过。

最小修改应先核两侧都是预期完整结果序列，长度均精确为固定请求数，并核每个位置或明确 request identity 与冻结菜单一致；随后逐项比较。summary 的比较数由接受的记录导出，或与固定期望值再次核等。不改变字段相等标准、head 序列化规则或其他身份门。

正常回归设计可以用原两请求合法 fixture 检查完整比较及准确计数，并将普通采集不完整状态明确分类为“不可形成完整比较”，不出具 PASS summary。它不需要运行原科学模型或重现攻击。若抽出纯数据比较 helper，只有 helper 的回归不能伪装整段 native prepare/resume 已通过。

## F54-02：异常 wait 的子进程责任与观察记录

原文件：`qualification/cell_circuit_route_20261208/qualify_native.py`，Git `1685d242ef70acc4960c3d4a7aabb5a34ed81fa5`，184 行。[65–81](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/9b849ab60cb26677831b3fcac409317093e9585e/qualification/cell_circuit_route_20261208/qualify_native.py#L65) 在 Popen 后直接 `wait(timeout=120)`，只有正常返回后才加入 PROCESS_RECEIPTS 与时间记录。wait 异常分支没有保留这次尝试的完整责任/终态观察，也没有有限 stop/wait 的 owner 路径。不能仅因抛异常便把 child 认作已经停止。

最小生产候选应当在启动后立即持有一个责任对象并记录 attempt；正常返回记录原 exit status、时长和日志。异常等待记录原异常与最后可知状态，发出有限的终止请求并有限等待；若仍无法观察终态，继续标 UNKNOWN，不能伪造已关闭或重启相同科学请求。单个 owner 统一关闭本进程持有的文件描述符；收到 stop 请求与实际退出分开记录。

原 120 秒正常执行等待保持。清理本身需要单独明确、有限的终态观察预算，并纳入外层合同；不得悄然延长原科学预算，不能因新增 finally 就宣称任意退出或宿主崩溃都已保证清理。原 driver 菜单、profile、输入、拒绝控制、比较和资源限制均不变化。

最小正常回归设计以受控 process adapter 验证：正常退出只写一份 receipt；正常等待取消时 owner 保留且产生一次清理请求；显式 wait 错误保留原异常；已观察停止与仍未知分别输出。另一次真实普通短命 child 可验证所选清理接口的正常闭合，但必须由 ROOT 独立派发，不能把此静态设计算实际进程结果。

## 不修复的观察

P54-01 已被真实 producer 合同排除：`learning.py` 的最新 source 撤销会永久 tombstone key，writer 不接受该 key 新事件，auditor 的保留行为一致。原疑问和解答都留在 OBSERVATION_RESOLUTION.json；没有修改原合同。

O54-02/03 是 V24/V25 active32 选择范围限制。全 bank 包含两份旧 head，active32 全部为 head0。若未来要评价两份 head 的 active-set 性能，应先声明新的采样合同与独立运行，保留旧结果；本批不偷偷更换 active IDs 或改写旧实验解释为新覆盖。

四个 automation schema 还补齐旧 F27 的持久背景。本批没有把已交付的 F27 修复重新当作新发现，也没有由 SQL 字段存在推断生产数值训练已接通。

## 原门与可执行边界

上述两项都位于独立 research qualification Python 路径。实际修复前应核根 AGENTS 和该目录是否还有更近规则；不得猜测它们已纳入某条 CI。原 NativeInferencePort、Rust build 与 prepare/resume 资格门仍需由 ROOT 按明确依赖运行。若只执行纯 helper 回归，报告必须明确其有限范围。

F52 的 Cargo.lock 已另有独立静态包 `835325dabefff64a0e1ff3f5fb8f3f36facc1d6c`。该包保留 actual just fmt 正常及原 --locked 失败，建议先正常刷新 standalone lock 后再重跑全部原 --locked 门，并按根规则运行 just bazel-lock-update。它没有改本批源码，也没有给本批增加全文件信用。
