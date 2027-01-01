# 四个真实边界实例（SOURCE_ONLY）

新增 update_tests.rs 的两个函数各用 test_case 展开 Prefix、NetworkDeny，共四个预定实例。未执行、未编译；test_case 属性和真实 manager API 已按原源码连接。

## A. dropped_append_keeps_serialization_and_publishes_policy

current_thread runtime 中建立真实默认规则文件，以独立 File handle 持有原 writer 需要的文件锁。第一 poll 之前没有 await。手动 poll 生产 append future 到 Pending，核 permits 1→0，然后 drop 该 future，仍必须为0。第二次真实前缀追加的 future 被 poll 为 Pending。

随后明确 unlock 并 drop 文件 handle，再 await 第二次追加（原定义 5 秒资格 watchdog）。完整文件必须恰为先前缀或网络 deny 的那一行、再第二前缀的那一行；重新 PolicyParser parse，并与 manager.current 同时核两个规则有效；最后 permit 为1。

旧代码在 first future drop 后 permit 变为1，因此在进入后半段前就失败。该 fixture 不依赖 yield_now 推断调度，也不要求首 worker 已进入 lock syscall；它可能尚在 blocking queue。真实文件锁保证它在锁释放前不可能成功完成 append。第二次完成和真实文件/内存双读证明成功提交前缀已被同一 owner 串行发布。所有 file-lock 生命周期在 awaited second 之前结束。

## B. failed_append_preserves_typed_error_and_releases_owner

将默认规则文件位置设为真实目录，分别调用前缀/网络追加。要求收到原 ExecPolicyUpdateError::AppendRule，其中是 AmendError::OpenPolicyFile；两个真实 path 必须相同；current Arc 身份不变、permit 为1。仅移除 fixture 自建的目录阻断，再调用生产 append，要求成功且实际 policy 包含对应规则。

此回归区分写前失败、typed 原因保留和 permit 释放，不是单纯测 semaphore 静态数值。原空前缀、普通成功追加及所有旧测试原字保留。

## 范围

这些是直接触达真实文件/manager 的功能回归，未创建新 agent decision 逻辑；没有用 model/mock 网络或 production test-only gate。运行菜单不会过滤为仅这四例，正常 core 和 full suite 均须先过。5 秒只约束测试等待，不是生产硬实时保证。原 I/O writer 无 fsync；这里的“重新读取/parse”不是掉电恢复资格。
