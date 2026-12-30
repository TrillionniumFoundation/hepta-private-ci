# 固定 85f 主干语义审计：第六个增量封包

固定提交 85f378d4738b655294ff3b31647a2817ba87232c，完整树 eee74624a5298d89daeb1000a3ded54535275ee8。父增量 09c5d160ab1de4342923b1fa27cdeb2b8a549341。

本包增加 20 件完整源码语义阅读，沿真实认证输入、Core 队列、production writer、automation owner、prompt runtime 追踪。保存每件原字、逐路径结论、累计账和精确未读列表。没有 H、编译、测试、候选导入、模型或普通 ref 操作。

## 生产接合与边界

- 已有真实认证文本进入 durable Core 队列及 native provider 的调度路径。队列接受不是模型成功；后续只沿原 request 身份观察和恢复，不把 Missing/Cancelled 重新发成旧操作。
- production writer 取得精确 FinalUse 授权后才将实际目标操作排入队列；资格 feature 的 writer 明确不代表生产授权。主干不是只有状态枚举或 mock。
- prompt runtime 实际消费编译后的 DeveloperInstruction，并将 exact source/model/dispatch/terminal binding 持久化。未知持久化结果 poison，未决尝试阻止新派发。它没有自行引入真实四模态 encoder，也不把 prompt exercise receipt 当全局质量改进。
- topology_plasticity_host 在 anchor journal 失败时 poison 写入者，补上先前 journal 文件自身无 poison 的生产调用前件。proposal 仍不等于权重或拓扑已应用。
- 签名证据和独立防回滚 frontier 的时钟、托管与真实外部事实由各实际 owner 提供。正常 Ed25519 验证被审阅；没有密码分析。

## 新的具体错误保留问题

operations_host.rs::apply_and_reconcile 的 create_task_from_operation 返回 Err(error) 后，reconcile_destination_receipt、automation.task 或 observe_terminal 的第二个错误可经问号提前返回，使原 error 未进入返回值。observe_task_operation 的 Err 分支反而明确保留原错。成功观察到已经提交的 task 后返回 Ok 是合法恢复，不归为缺陷。

建议 Root 独立核这三个双错分支，按现有协议保留 primary 与 cleanup，并继续保留实际不确定/已应用状态；本包不改代码、不运行故障测试、不改变成功恢复或授权规则。上一批 native_run_control 的类似问题独立保留。

## 覆盖计数

29670 路径是身份清单。当前完整阅读累计 133 件，加逐路径同 blob 继承全文 385 件，共 518 个唯一路径；29152 路径仍仅身份或未读。917 个 hepta/src 实现候选中，继承 185、当前新增 123，共 308，剩 609。并发 main 漂移独立记录，所有旧失败和负结果不变。

本批没有把源码存在或签名成功升级成条件矩校准、四模态质量真值、完整神经训练费用或生产采用资格。
