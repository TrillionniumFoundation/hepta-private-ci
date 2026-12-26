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

固定短根 /home/qian-qi/.cache/n35c6-282018167c22-v1 为一次 create-only mkdir，0700、UID1000、实/有效 UID 一致、canonical、与 RUN_ROOT 同设备。
native_cli6.py:25–109 记录身份/fsync，并在每项前后观察完整空目录。正常 14 次观察、帽 20；单次最多 128 条，任何残留拒绝。没有 rmtree/unlink 清理来制造通过。

必要 Rust 边界已核：
- 原 async 三例及 concrete/continuation loops 均在 tempfile 下建 agent，并独立 tempfile 建 authority。
- 六例 AgentId 均 018f4f72-5f8f-7cc1-8f55-df9fb3aa2c13。
- fleet.rs:283–323 的 UUID base32 规则独立静态得到 aaghu64s7r56mdd2v36p3hkrmcm。
- CognitiveTestHost 原 control/app 与 final_use_authorizer_tests.rs:234 后的 cognitive-authority.sock 对应三类名称。
- utils/home-dir 的 OnceLock 对不同 home 再设值拒绝，独立进程有源码依据，未改 OnceLock。

新 ctl/app 代表长度 101 B，authority 78 B。旧 startup error 在 wiremock Drop 前没有被保存，仍 null；静态路径分析不是失败时 syscall 事实回填。
tempfile 六位 ASCII 后缀的版本依赖由包内来源列明，本次未新增该依赖的运行资格。

native35_disk.py:183–294 只有非 strict 且 root/label 恰为 cli_short_tmp，才允许：
.tmp[六位字母数字]/agent/fleet/run/固定key.ctl 或 .app；
.tmp[六位字母数字]/cognitive-authority.sock。
同时必须是 socket、UID1000、nlink1、size0、canonical，单次最多三条，并保存 metadata。
其他根/名字/链接没有例外。strict 扫描完全不容 socket；测试间和最终空目录门不放宽。新根完整纳入 active/aggregate 计量。

## 5. 原成功与失败链

run_native35.py:568–592 要求原 unit29 RESULT/tree/compiler 首末及 H 完整闭合：29 测、1 Cargo、9 Owner、v5 freeze、10494 文件/110737433 B 树。
unit29 保持 c6bdbc3a…，没有误用新 CLI freeze。
retained_cli6_failure:334–396 消费旧 CLI6 v5 RESULT/stdout/receipt/argv 四固定原件，要求 first_error=actual_expected_exit、0pass/3fail/3unattempted、2Owner、run101，并与原 unit29 artifact/tree 接合。
旧失败不被新源码审批抹除。这里是原件消费逻辑和 pins 复核；Root 已报告并发表实际来源，本轮不冒称重读全部旧实际或观察当前 H。

## 6. 预算与 metadata

独立重算：10 payload177244 B；加 freeze11件184344 B；map 的 blob/bytes/SHA/destination 与 freeze/索引逐条一致；22 external 全同。AUTH freeze SHA 与全文相符，AUTH/BUDGET limits 完全同。
source/input 首末门保留；bootstrap17次<32/2MiB。REQUEST roots/argv 对应新源；approved=false、新实际 null。
8Owner最大双流16MiB，40 command files+2compiler+RESULT+MF=44正常文件，仍受256files/1GiB及8MiB metadata约束。
完整 tree/cache/备份/三 artifact/CLI 的读取继续入8GiB/200000 call。旧失败约5.2GB仅观测，不是六项成功的完成上界。
22计量根=18retained+base+3active；active12GiB/aggregate20GiB/reserve2GiB。准入用本H strict完整A，要求F≥L−A+reserve。
1秒free与10秒目录采样是软件观察节律，没有硬反应时限或排除外部writer保证。

## 7. 后继边界

未修改冻结源。本审阅只做 Git 完整读取、文本/JSON/SHA、精确差分与固定路径静态算术。
CLI6实际成功仍由 Root 本次真实 H/六项/8Owner/source/input/树和磁盘收尾决定。
Native26 必须消费新的真实 CLI6 成功及8Owner；不能以本源码审阅代替。其 review 另交。
