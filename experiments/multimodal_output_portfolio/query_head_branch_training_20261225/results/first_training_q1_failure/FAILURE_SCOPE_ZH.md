# Head-only 首训练失败与原件覆盖

原科学任务在两臂各16次迭代、全部96个试探已计算并保存后，因选择菜单日志字段 `scope` 与继承 `Sink.event` 注入字段重名而退出1。原任务不是成功训练运行，不能将后续只读恢复结果回写成原成功。

已保存 query 头从 CE 0.4980482225795244 / NDU 0.4529730409828608 到 CE 0.4993421918770078 / NDU 0.4541339773765358；16次更新均处 Phase I，仅恢复外部CE，仍低于固定原 B19=0.5069809708285984。已保存 static 对照头从 CE=NDU=0.5069809708285984 到 0.5083465875960572；16次更新均处 Phase II。两臂皆16次接受，48个试探各自保留，不删拒绝候选。

最后的 `complete_menu_before_selection` 已有完整五项。原进程没有成功写入 `selection_sealed`、最终 RESULT 或事后完整联合律汇总。固定规则的后续选择与联合律复核必须由独立冻结的只读 finalizer 执行，并明确其是 failed-first-run 的恢复，不是新的训练或原运行成功。

独立只读覆盖核验了原 ZIP 的1456 payload+manifest、science880项、876个NPZ：546个完整算子返回及330个显式数组。32个完整iteration、96个trial、所有 terminal/head/gradient 返回均有原字和布局；四本地账本 entered=completed，return retention failures 为空。该检查只解析原文件/数组头/typed tree并核SHA、CRC与journal身份，没有重新执行模型、optimizer、VJP、exp/log、选择或联合律。

首次失败原件完整保留在 ROG 原独立目录。新 Library 上传没有重试，按 root 授权项目 Git 存储例外发布小证据与归档定位。输入仍是两个已暴露 development contexts，未读取517，不是泛化或自然四模态性能证据。完整评分为 categorical token + continuous pre-codec image；没有PNG效用声明。
