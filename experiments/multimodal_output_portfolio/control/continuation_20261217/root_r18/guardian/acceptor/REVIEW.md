# Guardian 原始流接受器修复与离线复核

## 结论

固定 Guardian 子测试在原 H job 1a29b23102f-d253-6ab8 中实际返回 exit 0，原始 libtest 输出是 1 passed、0 failed、0 ignored。外层 H 任务返回 exit 1，原 RESULT 的 status=failed、one_case_accepted=false 均保持原样。本交付仅增加独立离线重解析结果，不能把历史 H 任务改写为 success。

误判已定位于接受器的旧跳过正则：test .*ignored 匹配了正常汇总行中的“0 ignored”。完整旧源、新源仅有这一处正则替换；逆向替换精确还原原 H_PROCESS 内嵌的全部 11,585 B 源码。修复后仅将真正的 libtest 忽略状态行识别为 ignored；显式 skipping/skipped test、汇总 ignored 非零、错误测试名、运行数错误、失败状态、非零退出、输入变化、重复测试行或汇总仍被拒绝。

## 实际证据与核对

- 原 H_PROCESS：22ec9e1a428a92d3585ec8f599c0cd9b479f8d16，27,290 B。
- 原 INPUT：03a3f3fca7e26f5ace7c17b4fff0f0cd974d3984，12,148 B。
- 原完整 wrapper stdout：8b64ded2220470b6fe5ac9fe7151b05f6a5e8cae，39,008 B。
- 原 child stdout：8bd993b7e96eaff523f8986c752a7f556daa3d00，211 B。
- 原 child stderr：e69de29bb2d1d6434b8b29ae775ad8c2e48c5391，0 B。
- 原执行源现已独立正常保存：ec83a87ec0aa30a9aa0b447bff8413ac7adf1acd，11,585 B。
- 修复源：8f905093ad34ff1a0b965a22ee022e9783a7f579，11,606 B。
- 一行完整 diff：4b5cff86c1dd9d8e39ed2135591a79ac8dd58920，931 B。

实际子调用是固定原二进制 all-e3acc66d3692d7ea，参数为 --exact suite::network_approval::guardian_receives_exact_trigger_for_single_network_request --nocapture。目录、记录的显式环境、全部 31 个输入 pin 都与冻结 INPUT 一致。31 个 pin 每阶段合计 3,545,389,840 B；此次失败接受器路径实际记录了 before、after、failure_postimages 三次完整哈希阶段，三阶段元数据相等。本复核将大于 JavaScript 安全整数范围的纳秒整数无损解析后比较；不把浮点舍入后的相等冒充原整数相等。

我们在本轮完整接收的是上述正常 Git 原件及其原生记录，并没有独立下载 3.545 GB 的宿主二进制。主机文件未变化的证据来自实际执行源码的完整读取/稳定文件属性检查以及原生三阶段记录，与冻结 INPUT 的逐项比较；这一区别明确保留。

原始子流包含恰好一个目标测试 ok 行、running 1 test、唯一 ok/1/0/0/0/1425 汇总。旧正则精确复现一个误报行；新正则无跳过标记，其他接受字段完全相同。实际短目录 /home/qian-qi/n7 的前后 mode、device、inode、路径一致，记录为 0700、16 B 路径，最坏 socket 总长 106 B。原结果时资源记录为 wall 7.122356056934223 s、self CPU 5.098035 s、已等待子 CPU 0.3859 s、cgroup CPU 5,568,550 us、memory.peak 1,340,030,976 B。该时点记录不替代 ROOT 的最终 H 遥测接收。

## 实际离线回归

functions 纯 JavaScript 执行了 485 项断言，其中 16 个成功/拒绝场景全部符合预期。验证器从实际修复源码抽取四个正则，并对全部 ASCII/LF 原始输出及反例进行同义解析；它没有运行 Python、产品二进制或科学实验。

验证器：5b97ce297a196754f2a2e070f9dfe39d121b316e。
完整实际结果：0e003477a70875686ed2ceabf51063a4c6c207f4。
16 个场景包括原始成功流、远程/seatbelt 早退标记、两种 ignored 状态行、ignored 非零汇总、错误测试名、running 0、非零退出、pin 变化、重复 case、重复 summary、非状态文本中的 ignored、FAILED 状态、failed 非零和 passed 为零。

另有可执行 Python 标准库回归源码 b98b42278da3d9690dbd2928d3b2576ce457c168，6,744 B，含 10 个 unittest 方法。它只从修复源码提取六条纯 AST 接受语句，不 import 或运行源模块 main，不启动子测试、不访问网络、不写原输出。其输入 SHA 和原始 211 B fixture SHA 均冻结。尝试本地运行时 exec-server 在创建进程前报 -32603 / No such file or directory，因此 Python 回归未执行，不能声称 Python 编译或十测试通过。该失败状态已收入实际回归结果；没有改用 H 重跑。

## 使用与边界

Python 离线回归的可选执行方式为：
python3 -I -B guardian_acceptor_regression.py run_guardian_direct.py

这只运行接受器回归；本交付不提供新 H_PROCESS，不授权复用旧 v2 身份或在已存在的 v2/n7 目录启动修复源。历史 H_PROCESS 保留旧源，修复源中的历史路径不代表新的可执行任务。

固定子测试成功支持这个直接固定二进制、短私有 TMP 诊断。启动方式和调度与原 nextest 全回归不同，因此不能当成严格“仅 TMP”因果实验；不把 23 个失败统一归因，不声明完整 core gate 通过，不把 Docker/remote 早退计为覆盖。原 fullcore 3799/3822 与 23 个失败历史保持不变。此项也不修改任何产品/审批机制/安全门。外层 H exit 1 和内层 child exit 0 分别记录，最终 H 终态原件由 ROOT 接收；本轮未独立收到另一个完整 H 遥测 blob。

本交付由修复作者完成源级审阅和可复现离线核对，不冒充另一位审阅人的独立签名。H 调用 0，产品/科学测试重跑 0，分支/ref 更新 0。
