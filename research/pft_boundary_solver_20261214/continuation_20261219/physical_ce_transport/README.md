# Physical CE transport v3：固定实际启动链

本目录只实现调度与证据留痕。科学六源保持原固定身份，Colab 仍使用已有 provision key。v3 尚未执行远端；它不是对未知云任务的重试。

## 为什么需要 v3

v2 首次真实启动停止于 installed_dispatcher_differs_from_reviewed_contract，发生在任何子命令之前。原 STOPPED 和三事件 LEDGER 记录 local_commands=0、original_keys=[]、original_identity={}。实际 CLI 是固定的 17 行 shell bootstrap，而 v2 预期 CLI 解析到 dispatcher Python 文件。v2 十文件原样保存在 version_history/v2，旧 v1 也保留。

v3 在 prepare 的任何命令之前检查原 STOPPED 和 LEDGER 的固定 SHA、完整哈希链、运行身份、停止原因和零命令事实，并把原证据复制进新输出。只允许新目录首次运行；旧目录不恢复、不覆盖。此门只证明所列原 v2 运行没有派发任务，不能为以后未知的 v3 运行提供重试授权。

## 实际入口与来源

PROTOCOL.json 分别固定原 shell wrapper、/usr/bin/python3.14 系统解释器、private-inputs-process-dispatch-v1/release_dispatcher.py，并固定 selected release private-inputs-process-v1 的名称、绝对目录与 account_launcher.py、hepta_colab.py、remote_runner.py、resource_profiles.py、colab_private_protocol.py 五份源码。这些是本轮实际安装只读字节，不冒称等同参考 commit 818d8625。OBSERVED_RUNTIME_CONTRACT_REVIEW.md 与 CHECKS.json 记录审阅。系统 shell、stdlib、SDK 和 NumPy 仍为现有可信依赖，不声称全部逐字节固定。

supervisor 仅为只读 admission 从已核字节编译 dispatcher 并调用 make_plan。原 dispatcher 验证 ledger 路由、完整 release closure 和 SDK interpreter，调度器额外验证本轮五份源码及 release 身份。实际子进程 argv[0] 保持原 wrapper，shell=False；计划中的 SDK argv 只记录为 planned_effective_argv，不直接替代已安装入口。原 wrapper 再核系统 Python / dispatcher，随后由原 dispatcher 执行原 SDK command。前后复查来源；任何差异立即停止，不改 installed 文件、release map 或 SHA 门。

普通 submit/run 必须显式返回 private_inputs=null，CLI 禁止 private-input flags。不走新增 private stage，不调用 manage / authorize / bind / allocate / release。

## 固定科学问题和反馈

colab_bounded 是独立小问题：64 训练行、32 protected training 行、16 可写类别、128 维 hidden、完整 50,304 类归一化。它不继承原 2048 / 256 / 846 问题的最优性和质量结论。唯一实际输入为固定 TRAINING_OBSERVATIONS.npz，SHA ce7a47f71ab6ff97e147ae10d0ed4d7c53205776b85554256b7eb366b6f37fa4。

准备阶段生成该问题 Q 方向与 even/odd packets，不先求 alpha，不读取旧解。Owner 0 在 ROG 使用固定 /usr/bin/python3.14 的 fresh 有界子进程；owner 1 仅用本轮已有 key pft-ce-ray-53fa14228509-cloud-v1，alias qiqian。后续 alpha 只由冻结 controller 接受本轮两份 fresh owner 回执后产生。

科学 SOURCE_FREEZE 为 2b7cd7c9b65e76428bd7727f7b5430a9c4130cbbacb537658e4cb8cdcf81add4。verified_entry 在 import 前核 SHA，从已核字节编译，不读旧 pycache，结束后复核。

## 单次调用与停止

每轮顺序调用原 wrapper inspect-key、submit、run、fetch。inspect-key 必须证明原有效 ledger 中新 key 不存在，所有轮次 profile/endpoint/kernel/session 绑定一致。submit 只接受 queued、零 attempts、无云回执，独立重算 schema-1 六字段 payload SHA。run 不仅要求进程零退出，还要求 fresh succeeded 云回执、一次 dispatch、实际启动、零退出码、已停止进程组、全身份和重建 artifact manifest 匹配。fetch 必须匹配原 job、实际 path/bytes/SHA。

任何 unknown、running、failed、超时、来源/格式/身份差异立即停止，保留原 key/job/raw output。没有自动 retry、resume、poll、cancel、换 key/runtime/host。本地 CLI 超时不证明云进程停止，未知身份保持原样。

## 资源与成本

本地 preparation/controller/owner 用新子进程、1 GiB 地址空间、120 CPU / 120 wall seconds、单 BLAS/OpenMP 线程。Colab 科学 body 不变，transport prefix 在 NumPy import 前设 1 GiB / 120 CPU seconds；原 adapter 执行 120 wall seconds。完整 code <=262,144 bytes。

CLI 自身 2 GiB，metadata 60 / run 180 wall seconds。整体 1,800 seconds，清理保留 6 seconds。v2 生命周期修复保持：waitid WNOWAIT 保留 leader 至所有组观察/清理完成，最后 wait4；信号只置 pending flag，不能异常打断 cleanup/receipt fsync；丢失 leader reservation 后停止对数字 PGID 的操作。

LEDGER / events 是 fsync 哈希链，保留意图、PID、原 argv、计划 argv、源码、raw stdout/stderr、SHA/bytes、returncode、wait4 CPU/RSS、wall。成本包括原 wrapper 哈希/dispatch、准备、controller、source/packet、全部 CLI、失败。旧停止和初始部署单列。远端完整 CPU 未提供，保持缺失，不用 owner CPU 冒充。application bytes 不是 TCP bytes，重叠 wall 不可相加，没有加速比结论。

## 复核与首次部署

三源身份见 TRANSPORT_SOURCE_FREEZE.json；root 先核清单与 supervise.py，再从已确认持有的 PTY 首次启动。LAUNCH_ARGV_TEMPLATE.json 保留 SHA bootstrap，仅替换已部署目录、新 run ID 和尚不存在的私有输出路径。旧输出 create-only，不存在恢复入口。

本地回归：

    python -B -m unittest -v test_transport.py

25 项实跑通过，包含原 18 项生命周期/动态反馈/未知停止及新增 bootstrap 三身份漂移、symlink、release/依赖、private 分支、执行后漂移、原零命令链的拒绝。

实际源码离线兼容检查（新输出路径）：

    python -B validate_observed_contract.py \
      --source-root /workspace/scratch/53fa14228509/audit/actual_colab_bootstrap_v1 \
      --out /tmp/pft_observed_contract_checks_new.json

该检查只使用 /tmp SQLite 与内存 provider double，确认普通 payload、同 key 身份、未决 session 阻断、legacy resource profile、无 private stage、实际 parser。没有执行 installed CLI/SDK/真实 ledger/模型/远端。真实 Colab 兼容性仍由 root 受控首次调用验证。
