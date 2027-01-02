# Calculator032 r8 management：实际两构建已绑定

最终入口：53615 B，SHA256 3639cf0b7b8cb0d32ba213f7b32d80a29540aa1813e78f4a2c2d7c6d80090e14。
相对于上一份 r8 入口只填写 NATIVE_BUILD_PIN；全部函数体逐字节不变。
完整生产差异在 SOURCE-r8-to-bound-r1.patch。
未变 WM gate 为 5359 B / SHA256 4aefae824da4aa354b389153a921c0e0c94add88b6cd9918a3f96d9a8fab9f39。

## 部署及下一步

只需把目录根部两份生产文件 calculator032_emergency_candidate.py 和 effective_destroy_gate032.py
放在固定 HOST 目录：
/home/qq/hepta-razr-d1b5e200-r8-calculator032-management-r1/operator-r1

root 已报告真实 AI MAX 的 check-evidence 作业 1a2d4fcbc3f-2493-f9 成功：
authoritative succeeded、exit0、stdout409 B、stderr0、phone_calls0。
它已实际读取全部 load() 原路径与构建引用。此记录来自 root 消息，子代理没有调用 h。

入口调用格式：
python3 -B /home/qq/hepta-razr-d1b5e200-r8-calculator032-management-r1/operator-r1/calculator032_emergency_candidate.py MODE

各模式副作用：
- check-evidence：读取两份固定构建报告、31个报告引用以及冻结 controller 准备依赖；不构造 wrapper 的 Phone 对象，也不执行产物。root 已完成真实 HOST 校验。
- signal-original-once：写新 HOST intent/命令/结果；在原固定手机目录独占暂存 DEX 与 native；执行原 fresh 私有域、进程、display/task/physical census 和有效 WM getter；只有全部原约束通过才交付固定 held-pidfd broker 信号。随后必须取得独立资源释放证据。原 journal 保持不动；该阶段不宣称 cleanup_known。
- archive-original-once：先验证同一入口产生的真实 SIGNAL-RESULT，再取得新的完整缺席/物理保全证据；原 native 在同一预算内仅原子归档精确原 journal。会写 HOST 结果及手机任务目录 intent/receipt；不会重写原失败、普通 session 或 NPU latch。
- verify-proof：只重读并验证已有的最终 ARCHIVE-RESULT 及其所有证据，不产生新的手机观测或动作。不是一次新的 fresh census。

只有 root 负责后续真实模式调用。原 1500ms 最终 census 与5000ms绝对 native预算、硬件/boot/task/full argv/journal、固定手机路径和解析约束全部保持。
先前 UNKNOWN 作业未被改写；两次成功属于新的 getter/native 作业身份。

## 实际 HOST 测试

在独立 cloud /tmp 目录执行，未运行 AI MAX、h、ADB、Binder、native 或 getter：
- 原 baseline：6 个正向检查、29 个预期拒绝，exit0。
- 原 targeted replay：9 个正向检查、18 个预期拒绝，exit0。
- 两套 stderr 均为0；候选源码执行前后 SHA 相同；外部进程/网络尝试为0。
- 测试显式临时设空构建 pin，并恢复原实际 pin。两个未知构建门禁的 capability read 次数为0。
- 每个拒绝均检查预先定义的精确异常类型和消息；没有把任意 AssertionError 当成通过。
- 原三个确实用 AssertionError 的负例各自绑定精确来源消息；完整测试差异在 host-tests/TEST-SOURCE-DIFF.patch。
- 测试仅导入顶层常量/函数定义的候选和纯 parser，在模拟 HOST 输入上调用其函数；未导入 Phone-capability controller 模块。

完整报告、实际命令及 stdout/stderr 保存在 host-tests/evidence/cloud-run-r1。
evidence/BUILD-REPORT-COMPATIBILITY.json 校验了两份真实报告原字节及 load 需要的全部字段、路径和31个引用结构。
该子代理的报告合同检查不冒充远端逐文件读取；真实逐文件校验由上面的 root check-evidence 负责。

## 最短依赖范围

生产入口新增文件只有上述 wrapper 和 gate。
此外保留：
1. 两份实际构建报告，以及 BUILD-REPORT-COMPATIBILITY.json 列出的31个精确引用。包括 getter 源、工具、class、stdout/stderr 与 DEX，和 native C/header/binary/compile/diff及原身份记录；不能只留二进制与 DEX 后再运行 unchanged load()。
2. 原 PREF observer 与其已冻结的 actual032 controller/source-r2/runtime-base-r1 准备闭包、原 STATE/journal/source pins。
3. 原 FAILED/cleanup-attempt.json、FAILED/RESULT.json 和 HISTORY_PROC；其中部分与31个引用重复。所有路径仍使用原有值，root 的 check-evidence 已实际通过。
本包不会复制或更改这些生产依赖。

独立重跑原 HOST 测试只需要六份冻结源码，精确源/目标路径、大小、SHA在 host-tests/DEPENDENCY-PINS.json；
host-tests/prepare_host_test_inputs.py 会从 AI MAX 原 controller 根读取并核 hash，然后复制到新独占测试子目录。
准备后依次执行：
python3 -B HOST_TEST_ROOT/source/run_host_suite.py baseline
python3 -B HOST_TEST_ROOT/source/run_host_suite.py targeted

准备命令：
python3 -B HOST_TEST_ROOT/prepare_host_test_inputs.py --root HOST_TEST_ROOT
默认原 controller 根：
/home/qq/hepta-razr-d1b5e200-controller032-readonly-r1

HOST_TEST_ROOT 应是一份新隔离的 host-tests 目录；source 已含脚本、同一最终 wrapper 和 gate，
restored-parser、frozen-actual032 与模拟输出目录必须不存在。不可复用已有运行目录。
冻结源码原始 Library 归档：
libfile_fde3_f-ff7f8b703b6c81919ba36e70c6283013_8da960a3c0b48191a74898256d846263，
SHA256 2657e765c7603473dc4c3b4211a5e9d879f6f757aca1efc4b1bd9c232014f4cd。
