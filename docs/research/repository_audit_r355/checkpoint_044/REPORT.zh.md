# 固定 85f 检查点 044：authority lease 真实 owner 与 crate 接线

本次全文读取 authority_lease.rs、Windows 适配与 contracts/lib.rs，覆盖 2,281 行。owner 的持久化 CAS、精确 token 重检、局部 dispatch 锁边界、撤销与 bounded prune 均有实际实现。对应测试只读未运行。

现有生产 trust 构造器要求外部 frontier 精确一致；兼容构造器仅接受其约定的 floor。写路径有实际文件同步与 rename 后父目录同步；已有快照的恢复路径则只读验证，不能把别的存储 owner 的恢复 barrier 继承给它。AuthBus B3 adapter 与 B4/B5 调度/WAL 的实际注册受 local-qualification feature 限制。

累计 428 新读 + 385 独占继承 = 813；hepta/src 380 + 185 = 565/917，余 352。全树 28,857 件仍身份或未读。本次没有新 H、编译、测试、科学或普通 refs。
