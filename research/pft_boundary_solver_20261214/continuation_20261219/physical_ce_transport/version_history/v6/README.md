# Physical CE transport v6：owner 登记与已知 v5 失败准入

Science freeze：`20d94a790c94888dcfd78dd29d7181190499d096ea7f19e5e8f029165d8ae7a6`。Transport freeze：`12ab48d936c1083e4c3c618a41b3a9e53d2ab85c355d8aec32b25ce7222ab702`。

## 失败事实及修复范围

v5 真实 preparation 成功，controller init 随后以 exit 1 抛出 `ValueError: unregistered owner pair`。实际绑定是 cloud-v2，科学协议却仍登记 cloud-v1。原 STOP SHA 为 `f8fc650a68ea927269370bbcb9748e21b10a02fb7e2720a683aaa4681ac3bffc`；原 1,418 B stderr SHA 为 `f295832497e00fccafa108ae519ee2551a336cd4393589e326fbf0e3afa24373`。

原 15 个事件准确记录两条本地命令（exit 0/1）、两个已停止进程组、零 owner、零云 key/job。它是已知本地登记失败，不是云任务失败、unknown 重放资格或训练结果。先前 v5 审阅遗漏了真实 init 的跨协议配对；原审阅保留，本版用真实入口回归和前置 gate 关闭该具体缺口。

Science v3 只修正明确资源登记及版本证据，五份 Python 计算文件逐字不变。v6 新增 `verify_science_owner_registration`，在任何命令前将实际 transport provision origin 与已核 SHA 的科学 pair/key 比较，后续 coordinator 原检查仍保留。

`verify_failed_controller_predecessor` 固定 v5 的 14 份原始证据：STARTED/STOPPED/LEDGER、两条命令的 INTENT/RECEIPT/stdout/stderr，以及 PREPARATION/PROBLEM/Q_PROPOSAL。核验完整 15-event 规范链、原 argv/source、明确退出和停止、原错误、空云身份、成本及旧准备记录。它不重新计算 Q，也不使用旧 packet 求解。

原 v4 的 32 份证据、49-event/8-command 退役门和同一 CPU 的 create/bind 门仍完整执行。历史 v4/v5 science 单独固定为旧 e04bd…，不误用当前 science 身份。新 v6 输出、run ID 都固定且 create-only；历史证据被复制，新问题重新准备。

## 执行和成本边界

仅使用现有 `pft-ce-ray-53fa14228509-cloud-v2` CPU，四项 profile/endpoint/kernel/client-session 绑定保持。每轮 inspect-key 必须证明新 round key 不存在且绑定相同。允许分支仍只有 inspect-key、submit、run、fetch；没有 manage/create/bind/cancel/status、自动资源替换或未知重放。

原 wrapper/解释器/dispatcher/release 闭包、WNOWAIT 保留 leader、最后 wait4、信号延后至 cleanup/receipt 的源码保持。样本、数值目标、gate、预算和 alpha 求解规则未改变。新 run ID 为 `pft-phys-twoowners-53fa-v6`，目录尾名为 `physical_ce_transport_run_v6`。

v5 两条命令 wall 合计 1.7380234519951046 秒、CPU 合计 1.498519 秒；supervisor 会话 wall 1.9247838729061186 秒、自身 CPU 0.162880719 秒。内部准备 wall 0.831710014026612 秒/CPU 0.772803801 秒属于外层准备命令的子区间，不能重复相加。v5 初始部署和 v4、v3、Q 诊断、原键取消、CPU create/bind 等既往成本继续单列。没有把未测 provider 费用、完整云 CPU 或 TCP 字节写成零。

## 实际检查、恢复与部署

43 项本地 transport 检查通过（原 36 项加新 7 项），unittest 9.539 秒、外层 10.951293903002806 秒。新用例检查精确正例、缺失/变字节、重新绑定 fixture hash 后仍拒绝 unknown/未停止组/额外派发/错误退出/成本篡变、错误 stderr、历史身份冒换、配对错误及完整 prepare 前缀到首条准备调用边界。后者用 stub；原套件另包含合成 owner 的本地子进程，不是物理两主机实验。

环境重连随后清空了临时 checkout。全部运行源、两个新测试及原日志已逐 SHA 精确恢复；原 transport 日志 SHA 为 `972237234b0f72966440372d92925ac40a9a7826198bcfcdefd4034c73005318`。恢复没有重新执行这些检查。`LOCAL_VALIDATION.json` 明示重新整理的记录元数据，历史核心源/原 36 项记录保存在 `version_history/v5`；完整旧提交仍可由固定 Git f0680c8beb900e3456a586760edafe43c32f1bf4 取得。

root 审阅运行源、独立 review 和 ZIP 字节后，按 `LAUNCH_ARGV_TEMPLATE.json` 首次派发。只替换两个已确认的部署目录占位符；本次没有 provider/model/真实缓存求解或远端 launch，不预报 v6 成功或分布式加速。
