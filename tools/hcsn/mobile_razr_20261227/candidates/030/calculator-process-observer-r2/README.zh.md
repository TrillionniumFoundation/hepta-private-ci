# Calculator030 原失连后的独立只读续观察

这份入口仅供手机 USB 恢复后由根代理决定执行。HOST 资格不探测手机连接，不运行 Phone，不提前武装真实观察的 once。

## 原失败及绑定

原 r1 作业是 `1a2d3ce1d7d-5600-2fb4`。实际终态为 exit 1，输出完整且已持久化。其 `RESULT.json` 为 42,242 字节，SHA-256 `f1e95e8216f74b0dc9c51ad725095c5d9ceda7d8e92235473fda27a4e30dd1a2`。

实际目录只有 RESULT、STATE-REVIEWED 和一组三个 `0001-phone-boot` 命令文件。该命令 stdout 为空、exit 1，stderr 原文为 `adb: device 'ZY22LS7WZT' not found`。保存的 diagnostic_state 与原 STATE-REVIEWED JSON 相同；未产生 installed_before、进程读取或 census 字段。新入口每次准备都会重新验证这些原件及完整目录集合，不能把其他失败当作本次断连续观察。

固定设备 serial `ZY22LS7WZT`、phone boot `bb5a93d4-42c9-4b5c-98fa-b56646967ade`、host boot `3109d6b9-26d5-41de-bdd4-cc4d33db41b0`。原内层 task `4691460428fa49019072b74e5685cc16`、generation `a77fd68b-04ff-4e20-9291-e1306ef522b2`、once `f21164bae212f0eb87ad1fbdb5dc1dd07ddc13024085cd5cc3cdb1ce8e1ae071`、peer PID `27566` 和原 scope 均保持。

`PARENT-JOB-STATUS.json` 与 `PARENT-JOB-OUTPUT.json` 是本轮通过 h 工具读取的原作业记录副本，入口固定它们的真实 SHA。它们与原结果原件共同联结，不声称新执行了 r1。

## 最小实现

入口读取 SHA `48e860377419dad245e345f5310f162550337e51b4146a4c3ca3de40c41b8f13` 的原 `calculator030_process_observer.py`。所有原读取函数、身份/物理屏/锁/产品 guards、精确 `/proc` 读取以及原 8 秒内两次 census 的函数对象完全复用。

仅重绑定四个固定输出元数据：ROOT、CANONICAL、SCHEMA、`__file__`。因此原读取流程写入新的 `calculator-process-observer-r2` 域；原 r1 源、once、结果和 session 状态均不变。

真实 observe 入口先用 `O_EXCL` 持久化新的 `RECONNECT-BINDING.json`，其中记录原 r1 的证据、任务身份与本入口源码。随后由原观察器在新域创建自己的 `OBSERVATION-ATTEMPT.json`。任何一次失败都会保留已创建的 once；相同域不能再次运行，不删除、不重置，也不自动重试。

所有输出始终是诊断。即使两次 census 均看不到原进程和显示，结果仍不自动认定内层 cleanup、journal 退休或 owned release。发现 PID 复用只记录当前精确 `/proc` 身份，不能将相同 PID 当作原 broker。

## 操作入口

HOST 只读前检：

```sh
python3 /home/qq/hepta-razr-d1b5e200-controller030-readonly-r1/calculator-process-observer-r2/calculator030_reconnect_observer.py check-evidence
```

手机恢复后，根代理复核当前 STATE 仍为原 pin，才可决定执行以下一次观察：

```sh
python3 /home/qq/hepta-razr-d1b5e200-controller030-readonly-r1/calculator-process-observer-r2/calculator030_reconnect_observer.py observe --state-sha256 e0bb02c1d74a518e558121e13a202f47fc37efac30af2d27f12665373f2e41a6
```

建议这一唯一外层作业使用固定 idempotency key `calculator030-reconnect-observe-r2`。若 launch 不明，先核原 job；不能更换 key 重试。原任务、boot 或 reviewed STATE 变化会拒绝，不提供 override/reset 参数。

## 验证范围

HOST 资格验证真实 r1 断连原件联结，覆盖不匹配 serial/boot、不同错误、后续 process/census 痕迹、非零输入、原 job 不持久化、不同 result hash、错误 reviewed state、重复一次性入口等拒绝情况。测试只在独立临时目录验证 once 行为；真实观察入口尚未执行。

原观察器 33 项解析/范围回归已在 r1 完成，本次复用其冻结源与既有资格，不重复扩大测试。这里没有 Open、Stop、cleanup、helper 创建、kill、session 写入或释放动作。
