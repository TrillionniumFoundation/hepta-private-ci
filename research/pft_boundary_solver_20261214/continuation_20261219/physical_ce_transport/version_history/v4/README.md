# Physical CE transport v4：固定数值修复与已知失败准入

v4 尚未执行远端。注册 science v2，保留原 Colab provision 和实际 wrapper/interpreter/dispatcher/release 的来源门。原 science v1 与 transport v3 各 14 文件分别原样保存在各自 version_history/v1、version_history/v3。

## 为什么需要 v4

v3 的唯一 preparation 以 returncode=1 结束且组已停止，发生在任何 owner/cloud key/job 之前。原因是原 Q 直接解 F64 残差略高于原门。已注册只读诊断支持同一 Q 的 LU/longdouble 残差改进。Science v2 只增加固定最多五步、首个原门通过即停的数值修复；rho、beta、子集、完整词表、控制器与 owner 科学计算不变。

任何新命令之前必须核固定 STOPPED、精确九事件 LEDGER、原 stderr 的 SHA、规范编码与完整链。要求恰一 preparation intent/PID/result，原 argv 和科学/transport 身份，failed/return1、无信号、已停已回收组、原 Q residual 异常，1 local command、0 cloud jobs、空 keys/identity。旧零命令前驱准入仍绑定在该 v3 链内。拒绝 unknown、额外执行、旧输出和旧 run ID。旧成本单列。

首个 v4 本地候选回归发现 verified_entry 仍固定旧 science SHA，已改为仅固定新 SHA，失败源码/清单/日志保留 validation_history/v4_candidate_1。最终 28 项通过；该修复没有远端执行或放宽准入。

## 实际入口与来源

PROTOCOL.json 分别固定原 shell wrapper、/usr/bin/python3.14 系统解释器、private-inputs-process-dispatch-v1/release_dispatcher.py，并固定 selected release private-inputs-process-v1 的名称、绝对目录与 account_launcher.py、hepta_colab.py、remote_runner.py、resource_profiles.py、colab_private_protocol.py 五份源码。这些是本轮实际安装只读字节，不冒称等同参考 commit 818d8625。OBSERVED_RUNTIME_CONTRACT_REVIEW.md 与 CHECKS.json 记录审阅。系统 shell、stdlib、SDK 和 NumPy 仍为现有可信依赖，不声称全部逐字节固定。

supervisor 仅为只读 admission 从已核字节编译 dispatcher 并调用 make_plan。原 dispatcher 验证 ledger 路由、完整 release closure 和 SDK interpreter，调度器额外验证本轮五份源码及 release 身份。实际子进程 argv[0] 保持原 wrapper，shell=False；计划中的 SDK argv 只记录为 planned_effective_argv，不直接替代已安装入口。原 wrapper 再核系统 Python / dispatcher，随后由原 dispatcher 执行原 SDK command。前后复查来源；任何差异立即停止，不改 installed 文件、release map 或 SHA 门。

普通 submit/run 必须显式返回 private_inputs=null，CLI 禁止 private-input flags。不走新增 private stage，不调用 manage / authorize / bind / allocate / release。

## 固定科学问题和反馈

colab_bounded 是独立小问题：64 训练行、32 protected training 行、16 可写类别、128 维 hidden、完整 50,304 类归一化。它不继承原 2048 / 256 / 846 问题的最优性和质量结论。唯一实际输入为固定 TRAINING_OBSERVATIONS.npz，SHA ce7a47f71ab6ff97e147ae10d0ed4d7c53205776b85554256b7eb366b6f37fa4。

准备阶段生成该问题 Q 方向（仅原门失败时使用固定数值改进）与 even/odd packets，不先求 alpha，不读取旧解。Owner 0 在 ROG 使用固定 /usr/bin/python3.14 的 fresh 有界子进程；owner 1 仅用本轮已有 key pft-ce-ray-53fa14228509-cloud-v1，alias qiqian。后续 alpha 只由冻结 controller 接受本轮两份 fresh owner 回执后产生。

科学 SOURCE_FREEZE 为 e04bdff8aa4a90dd47d51bbb80c9a4baf142c1040de9b864639772b7e5ebc9cd。verified_entry 在 import 前核 SHA，从已核字节编译，不读旧 pycache，结束后复核。

## 单次调用与停止

每轮顺序调用原 wrapper inspect-key、submit、run、fetch。inspect-key 必须证明原有效 ledger 中新 key 不存在，所有轮次 profile/endpoint/kernel/session 绑定一致。submit 只接受 queued、零 attempts、无云回执，独立重算 schema-1 六字段 payload SHA。run 不仅要求进程零退出，还要求 fresh succeeded 云回执、一次 dispatch、实际启动、零退出码、已停止进程组、全身份和重建 artifact manifest 匹配。fetch 必须匹配原 job、实际 path/bytes/SHA。

任何 unknown、running、failed、超时、来源/格式/身份差异立即停止，保留原 key/job/raw output。没有自动 retry、resume、poll、cancel、换 key/runtime/host。本地 CLI 超时不证明云进程停止，未知身份保持原样。

## 资源与成本

本地 preparation/controller/owner 用新子进程、1 GiB 地址空间、120 CPU / 120 wall seconds、单 BLAS/OpenMP 线程。Colab 科学 body 不变，transport prefix 在 NumPy import 前设 1 GiB / 120 CPU seconds；原 adapter 执行 120 wall seconds。完整 code <=262,144 bytes。

CLI 自身 2 GiB，metadata 60 / run 180 wall seconds。整体 1,800 seconds，清理保留 6 seconds。v2 生命周期修复保持：waitid WNOWAIT 保留 leader 至所有组观察/清理完成，最后 wait4；信号只置 pending flag，不能异常打断 cleanup/receipt fsync；丢失 leader reservation 后停止对数字 PGID 的操作。

LEDGER / events 是 fsync 哈希链，保留意图、PID、原 argv、计划 argv、源码、raw stdout/stderr、SHA/bytes、returncode、wait4 CPU/RSS、wall。成本包括原 wrapper 哈希/dispatch、准备、controller、source/packet、全部 CLI、失败。旧停止、失败 preparation、只读诊断和初始部署单列。Q/g/逐步方向与修正、残差和成本另存，PREPARATION 绑定其回执 SHA。远端完整 CPU 未提供，保持缺失，不用 owner CPU 冒充。application bytes 不是 TCP bytes，重叠 wall 不可相加，没有加速比结论。

## 复核与首次部署

三源身份见 TRANSPORT_SOURCE_FREEZE.json；root 先核清单与 supervise.py，再从已确认持有的 PTY 首次启动。LAUNCH_ARGV_TEMPLATE.json 保留 SHA bootstrap，仅替换已部署目录、新 run ID 和尚不存在的私有输出路径。旧输出 create-only，不存在恢复入口。

本地回归：

    python -B -m unittest -v test_transport.py test_v4_predecessor.py

最终 28 项实跑通过：原 25 项及新增真实固定九事件失败回执准入、重新绑定测试 SHA 后仍拒绝 unknown/额外执行、精确链/原错误/字节身份检查。该回执测试不读取真实 TRAIN 或执行 CLI。

v3 实际源码离线兼容检查的原结果保留，契约未改，本次未重复运行。可重建命令（新输出路径）：

    python -B validate_observed_contract.py \
      --source-root /workspace/scratch/53fa14228509/audit/actual_colab_bootstrap_v1 \
      --out /tmp/pft_observed_contract_checks_new.json

该检查只使用 /tmp SQLite 与内存 provider double，确认普通 payload、同 key 身份、未决 session 阻断、legacy resource profile、无 private stage、实际 parser。没有执行 installed CLI/SDK/真实 ledger/模型/远端。真实 Colab 兼容性仍由 root 受控首次调用验证。
