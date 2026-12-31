# 正常 Colab 文件元数据诊断 V1R1：来源校验前置失败

## 实际终态

Runtime 外层已经明确终态 failed、退出码 2，终态发布确认，输出完整且持久。诊断器同样返回 failed。实际错误为 `pin_size_or_type`；收尾身份复核再次返回 `post_identity_pin_size_or_type`。

tracer 启动尝试和完成数均为 0，run marker=false，normal projection=null。正常 CLI / plan 没有启动，科学 execute、collect、模型和前向均未执行。这个结果没有定位或修复此前的 Backend 依赖问题。

## 来源与失败边界

操作器 18,562 B，SHA256 `d35d24bf55cc27e04221e38e0f32b2d78dc6908fc877a5530486a2aba7d4be3d`；source freeze `030fce2f296b6e97256a6e06221e6379ae0d72f3766228c739d440b6e3935ab9`。诊断 stdin SHA 为 `c613597edd1d8db23bccececf2b04c60e3be9393d648a5698fe53a813ff99c2e`，外层请求文件 SHA 为 `92ae5c20cddd8b74f280e2a55acae07b84d288adb899228c0851a860c978e245`。文件 hash 不冒充 Runtime 另外产生的请求 digest。

前置成功记录只有 bootstrap 与 cleanup。按实际冻结请求和源码的读取顺序，下一项是 colab_entry，要求为 1,030 B / `2f0870956f5236d030a34cbcbcaaf3098898af17e385780ddcd31419e13df658`；源码在“常规文件且大小相符”门拒绝，还没有完成这项的内容 hash。

原结果没有保存失败文件的真实大小、类型或内容 SHA，因此这些值继续未知。后续版本的入口观测不能倒填为本次失败时刻的原始证据。收尾取得其余 14 项的成功记录；`source_prepost_equal=false` 表示两次记录集合不完整一致，不表示所有来源都变化。

实际工作量为 18 次 pin read 尝试、16 次完成、读取 10,140,232 B，包含失败后的收尾。其余身份与匹配来源均在公开 JSON 中按角色、字节数、SHA 完整列出。

## 日志、成本与保全

Runtime 外层 stdout 为 3,226 B / `6bc763b1d16293f2acfa1dd885a842b664a2062cce097200561536fd056cdb8c`，stderr 为 0 B。工具回执的 text、hex、本地原件三者逐字相符，stdout 的 JSON 与原结果相同。内部三个流计数为 0、streams_complete=false，原因是内部管道未开启；这不否定外层日志完整持久。cleanup completed、terminal unknown=false。

操作器 body 成本：user CPU `0.004941000000000008 s`、system CPU `0.00708 s`、wall `0.012983068998437375 s`、最大 RSS `35,648 KiB`。计量截止于最终结果序列化/写出前，排除解释器启动和外部服务。全树 cgroup 成本与外部服务费用保留 null，不宣称已测完整作业总成本。

原结果 JSON 为 3,942 B / `bb9ea4cb18f64aafa4930d68d823a4b28a8ca024548a0f9eae17834d4d8e9b3d`。完整 prepared、源码、freeze、准入、start/status/read 原回执与日志均已保全到私有 Library 包；公开文件是有原字节身份绑定的投影，原件不改。

本次 165 项是本地证据一致性检查，不是新的执行资格。保全工作没有新 H、SDK、认证、plan、测试、模型或 Git 调用，也没有重跑旧 8 组资格、kernel toy 或任何 UNKNOWN 任务。V1 与 V1R1 的已知失败历史继续保留。
