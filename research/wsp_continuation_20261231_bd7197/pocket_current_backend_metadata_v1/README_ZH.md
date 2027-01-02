# Pocket20 实际只读观察与保全

本包保存 Root 已实际执行的 20 秒上限只读观察，不启动新观察。原 stdout 为 43,209 B，外层原工具返回对象转录 JSON 为 29,214 B；两者完整原字仅入私有包。公共 JSON 是显式字段投影。

控制器前后均报告 HOLD_NEW_TRAINING_FORWARD_WINDOW / TRAINING_AND_FORWARD_WINDOW_DO_NOT_FIT，job registry 为 RUNNING 0、COMPLETED 114、FAILED 2。内存/PSI 资源保持与日历窗口保持分别保留；canonical_agentd_owner_connected 为 false。mature_rows 与 new_mature_rows 字段不存在，保持 null，不能记作零。

当前 feed 状态段记录 7 次 SOCKET_CONNECT_FAILED、0 QUOTE。source-health 仍报告最后权威 quote 不新鲜、历史跨度及端点/路径覆盖不足；它不是新的标签 census。checkpoint 只验证登记信息和不透明 adapter 原字哈希，不加载模型。

当前登记 child 是 generation 3 的 8fe51f…，adapter 9,988 B / 94a8a227…；配置 parent 为 76d6b1…，adapter 9,572 B / 52adec4b…。这些登记不是实际 serving 证明。进程扫描因上限不完整，不能将 registry RUNNING=0 外推为完整系统进程普查。

本次 model load、tensor decode、forward、训练、服务变更和下单均为零；没有建立历史 captured72 的真实 backend 统一误差资格，actual_ACT_excluded 仍为 null。原工具外层成功与这些未闭合条件分别列明。
