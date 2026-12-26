# CLI6 v6 独立限定源码复核

## 结论与准确范围

限定源码范围内未发现新的确定正常路径阻断。本结论不是 CLI6 实际通过；本次没有 H、host、Cargo、CLI、模型、测试执行或 ref 写入。
对象：DELIVERY_INDEX 4af62060cc1d34ce83ecd8f905fe8944aee66fdd（10796 B，b806a39b59401dac70c1ba4434ba9a4d205ffaeaee35f839edd09790a745a692）。
最终 helper 是 native_cli6.py 的 247 行 ebc4db9ad429737755ce3801e77adb52aa362b11；freeze 是 213b0251e74fc749a8ee15345563785edf3acf65（7100 B，41c01dcf0b3c0923f900070d3476a4a8e0af9766036adfd9a2919f005f2dd0bf）。

47 个不同 Git 对象、669205 B 首末完整回读相等。包括 23 payload、清单/索引、两个代码父件、计数修订父件、六 metadata 父件及其索引、两个原 IO/command 依赖、十个 socket/测试边界 Rust 文件。
本次语义审阅集中于新增三核、原 Owner/command 接口、父收据消费、metadata 接线和必要 Rust 边界；不重审全 Cargo 库。旧实际大 RESULT 和当前二进制未在本轮重新现场读取。逐文件 pins 见 READ_IDENTITIES.json。

## 1. 差分与原六项

CLI6_SUCCESSOR.patch 三文件 24 hunks、+383/−35 独立零模糊正反重构相等：run_native35.py 15 hunks +112/−25，native35_disk.py 8 hunks +24/−10，新 native_cli6.py 247 行。
OBSERVED_PASS_COUNT_FIX.patch 两 hunks +2/−0 精确从 245 行中间稿得到最终 helper。
六 metadata 的 12 hunks +941/−343 亦正反相等。TEST_PLAN 的原 groups/cases 与父件逐值相同。
native35_install/tests/proc、SOURCE_TARGET_MAP/CANDIDATES、owned_command.py 字节保持原 v5。
run_native35.py:431–443 在创建输出前拒绝非 cli6；AUTH 要求 Cargo_allowed=false、source_overlay_allowed=false。保留的旧 stage 分支不由本 stage 进入。

## 2. 两 inventory、六独立 exact、共享时间帽

native_cli6.py:119–199 核两个三项 group、各 180 秒、空 skip。两个完整 inventory 先执行，再按固定顺序运行六个独立进程。
inventory 必须匹配准确三条完整名称及尾部计数、stderr 空；不是非空过滤即通过。
每项使用完整名称、--exact、--test-threads=1、--color never、--format pretty，并核真实一项/通过一项输出及完整 Owner。
group_deadline 每组只建立一次；原 worker_checks.command 的 min(deadline, now+seconds) 使同组三次共享 180 秒，没有扩大到 3×180。
两 inventory 各 10 秒，外层 work/final/H 仍 540/580/600。源码不保证帽内一定完成。
最终命令列表必须准确为 2 list+6 exact 且全 complete，六个原测试没有跳过或拿历史结果充数。

## 3. 原 Owner、部分通过计数和晚期失败

owned_command.py add9c9520cfbf54fa8cacab0e5a03dda94cb9120 与 v5 同字。原 worker_checks.command 先预约输出，再委托原 Owner；returncode、wait、ECHILD、group absence、双 EOF、清理和保存 receipt 继续校验。
没有更改原生命周期回收链；free/sample 回调异常仍走原收尾。
最终 helper :185 和 :223 分别在正常、失败 stdout 观察后立即刷新 state.passed_cases；最终还重新求和要求 6。旧 245 行中间稿的部分通过内层计数缺口已落实修订。
except 保留首错、已观察名称与未完成组；finally 仍复读三 artifact 和 CLI。after 异常不会把已有首错改成通过。
run_native35.py:692–735 的 passed 要求完整阶段/数量/树收尾；结果写后若最终 strict scan 或持久化失败，非零终态及 FINALIZATION_FAILED 范围仍保留。后继不能仅看先写 RESULT 的 passed。

## 4. 短目录及三类 socket
