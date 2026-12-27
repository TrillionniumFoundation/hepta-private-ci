# Physical CE transport v2：独立静态复核

审阅日期：2026-12-19（用户时区 America/New_York）。本记录来自独立阅读源码、差异和作者测试记录；**没有重复运行作者18项测试，没有调用远端工具／CLI，没有访问真实训练缓存或模型**。

## 被审身份

- v1 freeze：`cfc3970c5a8ebfef3ce66d1ddae8bd6dec75ab940cdae9bf38381d0796762844`。
- v2 freeze：`9fdcbde242a6b091a38d55f4bc39c76ba37789d9cb96cfbba77b80690f2402d1`。
- v2 supervise.py：`2e128b81769410c5326591de01a169b8cd169bb29ee8ed9d8d72a993696ed018`。
- v2 PROTOCOL.json：`0cab27c4fccf5d0446329b0628bc4de9687ed5e57c7e1a6eb35c2352cc25d35e`。
- verified_entry.py保持 `c13b1ae812e79a2056175389a3020f565dbc173ead711f733dd5034bddc9d9bb`。
- 科学六文件的 freeze 保持 `2b7cd7c9b65e76428bd7727f7b5430a9c4130cbbacb537658e4cb8cdcf81add4`。

上列四个v2文件摘要已在本地独立重算。旧v1源码保存于 version_history/v1；本次新增审阅记录不改变执行manifest。

## F1：进程组所有权的保留

v1在主循环中用wait4回收leader，随后仍按原数字PGID观察或清理，无法继续用该leader保留的身份支撑“仅操作自建组”的保证，因此首次部署前被判为阻断。

v2的peek_child_exit改用waitid(WNOWAIT)。finish_owned_child在全部组观察、TERM/KILL及停止核验期间保留leader，唯一一次最终wait4之后没有PGID操作；发现reservation丢失就停止操作该数字组。组观察排除Z/X，未知观察不被当成停止成功。

独立阅读了两个对应回归：test_waitid_keeps_zombie_leader_reserved_until_last_group_observation核waitable zombie及末尾唯一reap；test_lost_leader_reservation_never_signals_or_observes_numeric_group核失去reservation后零组动作。**结论：原F1在该冻结版本中闭合。**

## F2：信号不能打断清理与持久化

v1的handler直接抛Stopped，重复信号可能从finally清理或receipt写入中再次退出。

v2的request_stop仅记录首个信号和次数。普通执行循环响应该标志；cleanup、fsync和原始command receipt先完成，随后记录stop_signal_observed并延后停止，不由handler抛异常。

独立阅读了两个实际信号回归源码：test_repeated_signals_during_cleanup_preserve_kill_and_receipt覆盖TERM/KILL清理期间重复信号；test_signals_during_receipt_fsync_are_deferred_until_after_persistence覆盖receipt fsync期间重复信号。**结论：原F2在该冻结版本中闭合。**

## 其余链路与证据边界

v1审阅已将dispatcher只读make_plan、额外adapter源码校验、双argv记录、严格inspect-key absence、独立submit payload重算、fresh成功及完整停止receipt、manifest和fetch真实字节与固定vendor实现逐项对照。v2差异未改变这些身份与内容契约。

作者LOCAL_VALIDATION报告18项本地合成检查通过、4.635秒。本审阅只读其结果和新增测试源码，**不称第二次独立实跑**。没有发现新增的静态阻断；真实Runtime/CLI/kernel兼容性、实际Colab完成及科学数值结果仍须由首次真实执行证明。SIGKILL、宿主丢失或观察未知也不因本审阅而获得停止证明。

完整字段和测试名见同名JSON。
