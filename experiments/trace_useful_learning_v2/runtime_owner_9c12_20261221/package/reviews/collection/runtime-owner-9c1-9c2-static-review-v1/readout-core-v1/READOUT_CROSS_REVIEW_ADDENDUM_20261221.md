# §9C.2 接口与持久层交叉审阅补记

本补记接续 6,674 字节、SHA256 `f93400b18b463eb26546af9a34f7d90d5c2e45823e8d43f13cf4cb3a1d79fb3f` 的接口审稿；不覆盖原稿或原源码。

joint_review 已完成三个持久模块与原生 `CellHeadV1::evaluate` 的静审，反馈恢复 Output 的 ±8·2^24 数值界、action 维度及 uncertainty 非负约束与实际 native 输出一致。action_digest 保留历史原输出，恢复不再次 forward。该项是并行独审结论，不能计作本分工重复读过全部持久代码。

`binding_digest` 单独仅为模型 binding；实际文件对与容量进入 header，header 进入各 frame checkpoint，ticket 比较完整 pending.anchor。因此应报告完整 version/checkpoint 绑定存储对，不能把单字段当作完整文件身份。

容量下限 3 可以建立 bootstrap 历史，但 bootstrap 后 begin 所需 reserve(3) 不成立，会拒绝并关闭 consumer。不能称容量 3 足以完成一次 readout。恢复门槛仍需实际覆盖完整 unACK Complete 补 witness 后回读、真正 pending 被 Aborted 并进 epoch、完整 unACK 后又附部分第二尾被拒绝，以及跨文件对 ticket 被拒绝。

据已读接口与并行持久层结论，当前未见直接源码阻断。真实 Rust 门槛、A/B 进程范围、取消观测与最终源身份仍待实施者实际结果；本审阅未启动测试。源文件开头的双时钟说明校准已交实施者，不作为生产算法失败。
