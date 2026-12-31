# Native-head wrapper V3：本地固定生命周期资格

## 结果

固定六项一次执行全部通过，0 失败、0 未捕获错误、0 重跑。实际加载原字 V3 模块六次、调用原 main 六次、创建五个受控 Python 子进程，另一次 Popen 工厂故障没有创建子进程。五个实际 child 的 returncode 依次为 -9、-9、-9、0、0；未使用 harness 的应急 kill。全部九件冻结源 before/after 完全相等。

资格 RESULT：4,411 B / SHA256 60746fcb0cb79bd713327e03be05080fef15a217bd83f8a2affa373c15d73cd5。

外层本地 OWNER_RESULT：3,983 B / SHA256 2ea4c3245960fb6e32dd5ef54572d058555cddf7375d7a6f6c3cfb8da3d11189，退出 0。资格进程 stdout 163 B / 614685856087b9e6bdc389ed1a336f9e169fc3976c4e09ffc547c0cffcf05df5；stderr 0 B。harness elapsed 1.1582770559998607 s；本地外层 1.4583007909986918 s。

## 正确限定

这是 **LOCAL_LIFECYCLE_PASS**，不是 normal Colab、真实输入 admission、完整科学收集、native 或 NDU 资格。stage 与 pack_outputs 是明确的测试夹具；fixture collector 固定返回 False。因此六份被测 owner 回执均为 FAILED_OR_INCOMPLETE / owner return1，独立资格 RESULT 的通过表示这些预期生命周期结果符合冻结断言，绝不是把 fixture 当科学 PASS。

本轮 native / 模型 / NDU / root / 编译器 / H / provider 调用全部 0。实际 Python 为当前本地运行时 3.12.16；没有伪称 Colab 环境或原 ROG 科学运行环境一致。五个 child 实际回报原 limits：CPU 500/505、AS 8 GiB、FSIZE 4 MiB；不宣称 cgroup 或聚合资源资格。正式 540/20 秒 wait 参数没有改，测试在调用边界注入错误，所以并未真实等待 540 秒。

## 逐项结果

| case | 实际行为 | 保存结果 |
|---|---|---|
| C1 wait primary | READY 时 child 存活；wait 调用边界注入 WaitFailure；wrapper 实际 killpg 并 wait | 首错仍是同一个原异常对象；child -9；两个流关闭后才进入最终观察 |
| C2 timeout + cleanup | READY 存活；注入 TimeoutExpired 与 poll 错；真实 kill、wait、两个 close 返回后分别再注错 | 六个错误顺序完整；TimeoutExpired 首位。harness 观察到实际 child -9，但 owner 的 candidate_returncode 仍 null、cleanup_wait_completed 未设，未伪造已收到返回 |
| C3 formatter | 原 BadMessage 的 __str__ 抛 MessageFormatFailure；traceback formatter 抛 TracebackFormatFailure | 原 stage/type 保留，两个格式化错误分开；无虚构 message/traceback；实际 child -9 |
| C4 normal exit | child 正常 exit0；原 poll/wait 和双 close 实际完成 | 生命周期 errors 为空；未发送 kill；科学 fixture 仍拒绝 PASS |
| C5 no handle | 工厂在真实 Popen 前抛 LaunchFailure，没有 OS child | owner 保留 start_attempted 与 launch_outcome_unobserved，不编造 started/pid/returncode |
| C6 close-only | child exit0；stdout 真 close 完成后注入错误 | returncode0 保留；close 错使 owner 失败；stderr close 仍实际完成 |

所有 live child 在完整两个 11 B prefix 写完、READY 文件 fsync 并发布之后才注错。原 prefix、READY、六份 HEAD_OUTER_RECEIPT、六份 OWNER.stdout、完整事件和错误对象接合记录均保存。该握手没有复用此前存在 READY 竞态的 toy 源。

## 独立源码结论

Root V2→V3 的精确 78 行 patch 与实际 before/after 全文相等。INPUT_PIN、EXPECTED、PART、SLOTS、MAX_DATA、MAX_LOG 未变；pin/write/dump/filebytes/limits/stage/pack_outputs 七个函数 AST 均未变。有限维护集中于 error formatter 与 main 生命周期，未改变科学 driver 或数学。

V3 先把执行异常登记为 errors 第一项，再统一 poll、必要的 owned-group kill、wait、逐流 close。格式化分别受保护。attempt 无 handle 保持未知；poll 不被写成全组 quiescence。此前所指出的 wrapper 层主缺口在这些固定用例中得到实际检查，没有发现需要继续修改这份 V3 的新阻断。

范围仍有边界：本菜单没有注入真实 OS kill 失败、持续不可回收的进程、后代进程组存活、最终 receipt 磁盘失败或整个文件系统失败；没有再次资格原 run_head.py 内部的异常格式化。MAX_LOG 的 256 KiB 仍是事后接纳帽，继承 FSIZE 4 MiB 是实际写入硬帽。真实科学正常执行及完整 provider 收口由 Root 独占。

## 冻结和留存

运行前完整源码已封 Git blob 36194ad7a002f955fb79f307c408f4bbd1b6ab92（89,401 B / f8d14db14472f817d05e83f5c7e096c30113e193b258803ff991c3e7343e70f0），10 成员，全文回读相等。freeze 1,781 B / 463449c6dba94b6be18da90bd284259a00231f603253afb7ca37f5589f236738 保持原 SOURCE_ONLY_UNRUN_AT_FREEZE，不回写历史。

本地原始启动 session66007 与随后终态 exit0 单独保存；没有重新派发该执行。所有写入位于任务自有 workspace 新目录；源文件和运行证据随后以独立 immutable bundle 封存，未修改普通 refs。
