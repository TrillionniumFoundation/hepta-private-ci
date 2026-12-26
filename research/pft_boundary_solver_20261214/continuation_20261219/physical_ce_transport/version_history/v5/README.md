# Physical CE transport v5：已退役原任务与预先绑定的新 CPU

本版只改变 transport 的前驱准入和固定运行身份。Science v2 六源及清单逐字不变，SOURCE_FREEZE 仍为 e04bdff8aa4a90dd47d51bbb80c9a4baf142c1040de9b864639772b7e5ebc9cd。v4 的 18 份顶层文件原样保存在 version_history/v4；其旧运行输出、账本和失败不被覆盖。本版尚未远端执行或推送。

## 为什么另建 v5

v4 的真实准备已通过原 Q 残差门，ROG owner0 完成 round0。唯一 Colab run 本地命令以 returncode 2 结束，原 stdout 精确为 IntegrityError / fixed_cloud_runtime_no_longer_exists；未取得 owner1 结果。后续只读 inspect-key 仍见原 submit 整对象 queued、submit_attempts 0、dispatch / worker / receipt 全为空。root 随后按原 job 身份请求取消，原适配器只执行 queued 分支的本地事务，返回 cancelled、local_only_cancel true。

这证明的是该固定原 job 没有 claim / dispatch 且已本地退役。cloud_execution_stopped=false 在此不是未结束云任务的成功凭证；它来自没有云 receipt。不能把本次特定证据扩大成任意 unknown 任务可重放。

## 新命令之前的强制门

PROTOCOL.json 固定原 v4 的 32 份必要证据：STOP、完整 49-event LEDGER、8 条命令的 RECEIPT / stdout / stderr、旧三份 v3 前驱记录、已生成 Colab source、原键观察及取消回执。完整 123 成员 archive 的 SHA 也保留作归档定位。

supervisor 首先核所有原字节、规范事件链、8 组 intent / PID / receipt / 原 argv 身份、raw stream 与成本、所有本地组已知停止、前七条 return 0 和末条 return 2、精确最后错误。source/transport/training 身份和旧 v3 的九事件失败准入继续绑定。按原代码和 adapter payload 重新算提交身份，核唯一原 key / job / payload / code / endpoint / kernel / session / remote_dir。

然后原 submit 与 inspect 的 job 必须整对象相同，queued0；取消必须相同身份、cancelled0、local_only_cancel true、无 dispatch / worker / receipt，其他字段仅允许本地取消所需变化。任何 hash、数量、状态、身份或链差异都在新命令前停止。

## 新 CPU 已由 root 创建和绑定

只接受 key pft-ce-ray-53fa14228509-cloud-v2。root 的原 CREATE / BIND 回执均固定 SHA，并要求创建和绑定实际完成、owned_runtime / owned_kernel true、各一次提交、CPU NONE / STANDARD / DEFAULT 的请求与实得一致、旧 resource contract 不变。

四项运行绑定直接固定在协议中。run session_id 必须取 bind 的 client_session_id，不是 server_session_id。首次和每轮 inspect-key 都须匹配这四项；不可从新的观察静默接受替代 runtime。

调度器不能调用 manage、create、bind、authorize、release、cancel 或 status。实际 CLI 子进程仍为原 shell wrapper；wrapper / system Python / dispatcher / selected release 五源、原 payload、fresh receipt、fetch、unknown handling 与 v4 相同，不改 installed 文件。

## 新执行与成本

新 run ID 固定 pft-phys-twoowners-53fa-v5，新输出固定私有任务根下 physical_ce_transport_run_v5，create-only。先通过前驱及 CPU 两个门，再复制证据并从真实 TRAIN 重新准备、重新执行 ROG owner0、提交 owner1。旧 owner0 的结果只保留在旧账本，不复用。每个后续 alpha 仍由两份 fresh owner 回执驱动，科学问题仍是同一 64 / 32 / 16 小问题。

整体 1,800 秒；owner / preparation / controller 为 1 GiB、120 CPU / wall 秒、单线程；CLI 2 GiB 与 metadata 60 / run 180 秒。WNOWAIT 保留 leader、最后 wait4、pending signal 延后到 cleanup / receipt 的实现逐字保留。

旧 v3、Q 诊断、v4 八条命令及未复用 owner0、原键观察 / 取消、新 CPU create / bind、初始部署和本次运行分别留成本。管理回执中的 wall 保存在准入事件，不能与嵌套部署耗时重复相加。新 supervisor 总计只统计自己的新命令；未提供的完整云 CPU 仍明确缺失。

## 本地复核与部署

test_v5_predecessor.py 只读固定回执，不调用 CLI / 模型 / 真训练数据；包括精确正例，重新绑定测试 hash 后仍拒绝 unknown、额外事件、未停止组、错误身份、派发痕迹、未退役原任务、假 CPU 绑定与 server/client session 混用，以及准入失败前零命令检查。

    python -B -m unittest -v test_transport.py test_v4_predecessor.py test_v5_predecessor.py

实际本地结果见 LOCAL_VALIDATION.json / .txt；不是远端成功声明。root 先核 TRANSPORT_SOURCE_FREEZE、supervise.py 和既有科学六源，再从持有的 PTY 首次启动。LAUNCH_ARGV_TEMPLATE 只允许替换已部署 transport / science 目录；新 run / out 已写定。所有前驱和 CPU 回执在原 ROG 路径已存在，不需要新管理动作。
