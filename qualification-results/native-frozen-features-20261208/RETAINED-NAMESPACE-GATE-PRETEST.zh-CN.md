# 原命名空间保留句柄检查（PRETEST）

代码审查发现此前 `namespace.learning()/observer()/evaluator()` 只在导出时检查原 root；已保留的 Arc 可能在 data root 被替换后继续使用旧 ledger。只检查 signer 的 custody journal 无法覆盖另一 data root。

本阶段让明确新建的 research sink 持有同一个非外部可构造 gate：原两 root 的打开 FD 克隆、完整命名路径、dev/ino/uid/private mode 和同一永久失效状态。namespace 和所有派生 signer 经同一原 learning sink 共享它。两个 writer 入口在获取锁前、等待锁后均检查，具体签名器在原签名/原 journal 读写前后再次检查。普通其他 sink 的构造路径保持原行为。

检测到替换后，恢复路径不会复活原句柄；只能明确重开同一原件、同一外部 pin 和原 witness。新负例丢弃 namespace 本体后持有旧 signer/ledger Arc，真实 rename data root、建私有空替代、直接调用保留句柄，要求具体 root-fenced 错误且 callback 未执行，再恢复原路径验证仍拒绝。原签名与 ledger 字节必须不变。没有签署执行事实、运行模型或重建 genesis。

这仍是可观察目录身份检查和应用入口约束，不声称阻止全部同 UID rename 竞态。一个已开始的 writer callback 产生的原 ACK 不会被这个 admission gate 改写成“没有发生”；具体操作仍需其原有当前性/结果保留协议。所有新增源码和测试尚未执行。
