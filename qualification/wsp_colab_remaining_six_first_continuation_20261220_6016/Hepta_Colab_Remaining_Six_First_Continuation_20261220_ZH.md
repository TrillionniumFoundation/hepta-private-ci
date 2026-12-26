# Colab 完整入口：剩余六项第一次续验真实终态

2026-12-20。新续验未通过；没有完成任何新增测试。保留之前八项整轮的失败事实，以及其中两项明确 ok、第三项未知和五项未启动的原始状态。

## 本次唯一准入与真实执行

父协调者逐字审查最终源码和全部 42 个输入 pins 后，只准入两个固定顺序的 child，各选择三个尚未完成的原测试方法。每 child CPU soft/hard 为 5/6 秒、wall 15 秒、AS 256 MiB；最多两次 child，A 未通过便不启动 B，没有重试。

实际仅启动 group_a 一次，parent exit 1；child returncode -9，timeout true，launch_error null。Popen wall 为 15.108071085996926 秒，user CPU 为 0.35368499999999997 秒，system CPU 为 0.1154 秒，总 CPU 0.469085 秒。controller elapsed 为 15.209491994999553 秒。group_b 未创建、未启动。

stdout 和 stderr 均为 0 字节。全部 42 输入在 parent 结束时重新核 SHA，均未改变。

## 每项耐久证据与结论边界

此 child 没有留下 CHILD_PROFILE、SETUP_STARTED、SETUP_COMPLETED、任何 case STARTED/COMPLETED、TEST_RESULT 或 ENTRY_OBSERVATIONS。没有 fixture 文件。可观察到的只包括 parent 的 launch intent、原空两流、group execution receipt，以及 aggregate claim/receipt。

源码次序规定：输入核验、resource profile 写入、导入选定测试、SETUP_STARTED、夹具构造、SETUP_COMPLETED、每项 STARTED，之后才执行测试 body。当前没有已完成 profile 写入的证据，也没有任何新增 case 开始或完成证据。不能称六项已执行失败，更不能称已通过；这次只是 group_a child 在首个耐久阶段之前 wall timeout。没有实时栈或逐操作时间证据，不能把原因认定为某个文件系统调用、具体 import、或测试断言。

CPU 显著小于 wall 是观测，不构成已定位阻塞位置的证明。此次没有重试，没有放宽资源限制，没有启动 group_b。

## 保留项与未发生的动作

历史 15 项 FakeProvider 与 7 项桥接测试未重跑；之前明确 ok 的两项入口测试未重跑。原科学 job、SDK、账号、云端、原 ledger、生产 registry 的操作均为 0。安装脚本仅在准备，不具备本次失败结果所缺的完整入口资格。

完整源包的 47 个成员已先保存于 Hepta_Colab_Remaining_Six_Frozen_Source_Preparation_20261220.private.zip。当前证据包嵌入该原 ZIP，并保存全部六个真实 execution 文件。后续任何续验需要新的明确范围、来源与准入，不能改写这次 timeout。
