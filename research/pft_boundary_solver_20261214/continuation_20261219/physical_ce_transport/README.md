# ROG + Colab physical owner 首次 transport 调度器

这是本轮**新的首次 transport 执行**。它承接已冻结的 physical_ce_owners 六源协议，不恢复历史不明的 process_start、云 job 或 metric refinement job，也不分配新的 Colab runtime。本目录目前只完成本地实现和合成自检，没有在 ROG 或 Colab 执行，也没有读取真实 TRAIN、模型、calibration 或 final。

## 两个冻结点分别管理

| 对象 | SHA256 |
|---|---|
| 科学六源 SOURCE_FREEZE.json | 2b7cd7c9b65e76428bd7727f7b5430a9c4130cbbacb537658e4cb8cdcf81add4 |
| 调度三源 TRANSPORT_SOURCE_FREEZE.json | 9fdcbde242a6b091a38d55f4bc39c76ba37789d9cb96cfbba77b80690f2402d1 |
| supervise.py | 2e128b81769410c5326591de01a169b8cd169bb29ee8ed9d8d72a993696ed018 |
| verified_entry.py | c13b1ae812e79a2056175389a3020f565dbc173ead711f733dd5034bddc9d9bb |
| PROTOCOL.json | 0cab27c4fccf5d0446329b0628bc4de9687ed5e57c7e1a6eb35c2352cc25d35e |

科学六源没有修改。若文件不存在、SHA 不匹配，或安装的 adapter 与固定契约不一致，调度器留下停止记录，不放宽来源检查。

## 固定问题和原 runtime

问题为 colab_bounded：64 条训练行、32 条 protected training 行、16 个可写类别、128 维 hidden、完整 50,304 类归一化。这是独立的小目标，不能继承原 2048 / 256 / 846 问题的最优性或质量结论。

唯一数据输入是 /home/qian-qi/HeptaRuntimeTasks/pft66c-natural14m-scientific-fit-v1/fit/TRAINING_OBSERVATIONS.npz，SHA256 为 ce7a47f71ab6ff97e147ae10d0ed4d7c53205776b85554256b7eb366b6f37fa4。准备阶段重新生成当前小目标的 Q 方向和 even/odd packets，不计算 alpha、不读取旧解。后续 alpha 只由冻结 controller 接受本轮两份 fresh owner 回执后产生。

Owner 0 使用 ROG 的 /usr/bin/python3.14 启动新的有界子进程。Owner 1 只使用已有 provision key pft-ce-ray-53fa14228509-cloud-v1，账号 alias 为 qiqian。调度器不安装依赖，不发 authorize / manage / bind / release，不切换 runtime 或 host。

## 已读取的 CLI 契约

依据 [hepta-runtime 固定 commit 818d86257d05f859e81ceff25f2f86e8f78e9d4c](https://github.com/TrillionniumFoundation/hepta-runtime/tree/818d86257d05f859e81ceff25f2f86e8f78e9d4c/tools/cloud-compute/colab)。四份源码均已读取，并以 Git blob 和 SHA256 核对；完整摘要在 PROTOCOL.json。

固定入口 /home/qian-qi/.local/bin/hepta-colab-account 必须解析到已固定的 release_dispatcher.py 字节。supervisor 从已核字节加载 dispatcher，调用其只读 make_plan，让它验证私有 release allowlist、原 ledger、选中 release 的所有源文件和解释器。随后额外核对 account_launcher.py、hepta_colab.py、remote_runner.py 与本次审阅的 commit 一致，再启动该计划返回的原 isolated command。逻辑 CLI argv 和实际 argv 均进入台账，原账号、provision key、profile、job、runner 路由保持原有语义，没有改动已安装文件。

每轮等价逻辑 CLI 命令：

1. qiqian --provision-key KEY run inspect-key --key FRESH_ROUND_KEY
2. qiqian --provision-key KEY run submit --key FRESH_ROUND_KEY --code-file FILE --wall-seconds 120 --artifact OWNER_RESPONSE.json
3. qiqian --provision-key KEY run run --job-id ORIGINAL_JOB_ID
4. qiqian --provision-key KEY run fetch --job-id ORIGINAL_JOB_ID --artifact OWNER_RESPONSE.json --destination NEW_FILE

inspect-key 必须证明有效原 ledger 中该 key 不存在。profile、endpoint、kernel 和 session 在所有轮次保持一致。submit 只接受新的 queued / 0 attempts；payload SHA 按原 adapter 的 JSON 序列化、profile hash、完整源码、artifact、wall=120 和 runner SHA 独立重算。

run 的退出码 0 本身不构成成功。还必须有 fresh succeeded 云回执、一次 dispatch、确实启动、零退出码、停止的进程组、全部身份匹配，以及可重建并核对 SHA 的完整 artifact manifest。fetch 必须匹配实际读回的 bytes、SHA、path 和 job。

任何 failed、unknown、running、非成功返回、超时、SHA 或身份差异，都立即结束并保留原 key / job。没有自动 retry、poll、cancel、resume 或替换 provision key。

## 资源、源码与导入

ROG owner、准备阶段、controller 都是 fresh subprocess，shell=False、1 GiB address space、120 CPU seconds、120 wall seconds，设置三个 BLAS/OpenMP 单线程变量。wait4 提供该子进程 CPU 与 peak RSS；超时仅停止自己创建的进程组。SIGINT、SIGTERM、SIGHUP 走同一停止路径。

所有科学文件先核 SHA，再由 verified_entry.py 从已核字节编译 wire 和所需脚本，不加载旧 pycache；结束后再次核源码。现有 NumPy 的实际版本由回执记录，不把本地 Python 3.12 测试视为 ROG Python 3.14 或 Colab 环境验证。

冻结 builder 生成的 Colab body 不变。transport 只在前面增加 resource limit，在 NumPy 导入前设置 1 GiB address space 和 120 CPU seconds。记录 base SHA、最终 wrapper SHA、length 和 prefix bytes；最终完整提交必须小于等于 262,144 bytes。owner 回执的 launch source SHA 指向完整 wrapper。原 adapter 负责 120 wall seconds。

CLI 自身单独设 2 GiB，metadata 60 / run 180 wall seconds。整体预算 1,800 seconds，为自己已创建子进程的清理保留 6 seconds。这是实测操作系统边界，不声称硬实时保证。本机 CLI 超时停止并不证明云进程已停止；STOPPED 保留原云 job 身份。

## 首次启动

root 只从自己确认持有的 PTY 首次启动，本目录没有运行启动命令。

LAUNCH_ARGV_TEMPLATE.json 保存不经 shell 的入口 argv。部署后，root 替换路径标记和新 run ID，确认输出路径尚不存在。模板先通过标准库 SHA bootstrap 核对 supervise.py，再执行它；supervisor 随后核三源 manifest 和全部科学六源。不要省略 bootstrap 的 SHA 检查。

参数：

- --science-root：本轮科学六源实际部署目录。
- --out：私有任务根内尚不存在的输出目录。
- --run-id：1–80 个字母、数字、下划线或连字符。
- --transport-freeze-sha256：上表调度冻结摘要。
- 可选成对提供 --initial-deployment-receipt 和 --initial-deployment-sha256，让 root 的初始部署实测回执进入同一目录。

输出目录和 STARTED.json 都采用 create-only。已有目录即拒绝，包括只有 STARTED 的中断目录。这里没有继续执行或重试入口。看到 STOPPED.json 后，只读核对原 identity 和原始输出，不能重启该目录或把未知 job 换成新 job。

## 成本台账

LEDGER.jsonl 和 events/ 是逐事件 fsync 的哈希链。每个命令在启动前写 intent，启动后写 PID / argv；保留原始 stdout、stderr、SHA、长度、return code、wall、wait4 CPU、peak RSS 和本机进程组停止状态。JSON 解析失败也保留原输出。

准备、每轮 request / packet / source、只读 adapter plan、inspect / submit / run / fetch、controller 导入和前缀重建、失败和超时都有记录。科学结果由原 controller 写出；调度层只在它明确数值收敛后写 COMPLETED.json。

初始部署由 root 另补，未传回执时结果明确 initial_deployment_included=false。supervisor 的最初 Python 启动及此前 staging 不在首次事件 timer 内。云 receipt 的 start / finish 覆盖远端进程和导入 wall；adapter 不提供远端完整进程 CPU，因此明确缺失，不能用 owner 内部 CPU 替代。不同 wall 可能重叠，不能相加为端到端延迟。application bytes 不是 TCP bytes，没有加速比结论。

## 本地验证

命令：python -B -m unittest -v test_transport.py

v2 最终 18 项通过。覆盖 payload 序列化、未知状态与身份/停止/manifest 错配、fetch bytes、重复 JSON key / NaN、source cap、真实 fresh PID / wait4、timeout 后无重试、失败输出留存、导入前源码和软链拒绝、create-only、冻结 controller 由反馈分别走 0.25 / 0.75、unknown 原身份停止，以及真实本地子进程执行合成 packet 的完整 resource wrapper。最后一项仍是本机合成运行，不是 Colab。

新增 wrapper 测试初次失败是测试先设 CPU hard limit=15，再要求 prefix 设 120，Linux 正确拒绝提升 hard limit。测试改为协议的 120，wall 仍为 15；没有放宽运行代码和科学源码。LOCAL_VALIDATION.json 保留该历史。

## v2 独立审阅修复

旧 v1 的八文件原样保留在 version_history/v1，旧 freeze 为 cfc3970c5a8ebfef3ce66d1ddae8bd6dec75ab940cdae9bf38381d0796762844；不能把 v2 当成旧冻结身份。科学六源不变。

waitid 的 WNOWAIT 先观察退出并保留 leader，所有进程组观察和 TERM/KILL 都发生在 leader 尚未 reap 时；最后才用一次 wait4 获取状态与 rusage。/proc 扫描排除 zombie，命名空间或成员观测不完整时 fail closed。若发现 leader 已被其他 reaper 消耗，停止对该数字 PGID 的全部操作。

三个信号 handler 仅记录 pending flag，不抛异常。普通执行循环响应停止，cleanup 与 receipt fsync 完成后才由普通控制流结束。重复信号不能用异常打断清理。新增四项本地回归实际验证：reap 前 leader 仍是可 wait 的 zombie；TERM 后再次收到信号仍完成 KILL 和留痕；receipt fsync 期间重复信号延迟处理；失去 leader reservation 后绝不再 signal/observe 该数字组。18 tests 通过，4.635 秒；没有远端执行。
