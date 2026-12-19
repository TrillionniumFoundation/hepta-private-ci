# 实际云入口、原件回收与资源边界

本记录补充此前云入口检查，默认云入口的实际读取发生在 2026-12-17 21:56–22:03 纽约时间（2026-12-18 02:56–03:03 UTC）；后续回收事件分别保留各自原时间和回执。它不把过去的网络故障写成永久不可用，也不把新的 source/工具表当作旧任务已经成功。

## 已实际读取的 ROG 默认入口

ROG host_health 在该时点成功完成正常认证挑战。正常 hepta-compute CLI 为原用户目录中的公开入口；它经 v13 adoption bootstrap 校验固定发行文件后进入原 router。发行映射原件、jobs runner、profile、CLI、bootstrap、adoption 和 runtime-files manifest 的完整小文件读取均随附。

release-map 的默认 jobs current 是 research-30ec7cd-20261130，目录为 /home/qian-qi/.hepta-colab-releases/20261130-research-resource-profiles-30ec7cd。其他 WSP registry 项不是这条默认 jobs 路线。

该发行 jobs_runner.py 实际 11401 B，SHA256 e5c1ab1259a466772f91254f4ca2d87323083fab54ade944a795fe4eba73d9a7；resource_profiles.json 实际 2591 B，SHA256 f037d5b1b2bc9faeead014a19fd00d3c69d1183ebf270b6f9677331e4e7512f1。已读 runner 会把资源 profile 的 max_artifact_bytes 设置为 child 的 RLIMIT_FSIZE soft/hard，而不只检查最终列出的 artifact。

- legacy profile：600 秒，32 MiB 单文件限制，8 MiB 输出。
- research profile：3600 秒，128 MiB 单文件限制，8 MiB 输出。
- 正常 compute CLI 的 Colab intent 又限制 timeout 不超过 600 秒、源文本不超过 262144 B。不能把底层 profile 上限直接写成该 CLI 的可申请能力。
- 本次完整读取没有找到这条正常 CLI 的任意 input-ref/network 参数。源码其他入口或其他 registry 的存在不能自动提升当前任务能力。

MUNI 原权重 1315848919 B，CLIP 原权重 932768134 B，均超过此默认发行的单文件上限。未找到适用于本任务的已准入云端完整权重缓存。因此当前“由科学 child 自行物化这两个完整权重文件”的方案不能在该 profile 下正常完成。这里没有分割权重绕过限制、改 profile、换账户或直连内部 adapter。将来若提供正式支持的模型输入/缓存/profile，应按那个实际入口另行核验；不能由本记录推断所有 Colab/Kaggle 方案均不可能。

本轮随后使用已完整审阅的 ordinary desktop CPU 路线，12 个原资产、14 个固定 wheel 和原科学 300 秒窗口分别验收；科学作业原 job 1a286f5a904-774e-3f92 已成功退出，36 组结果独立记录。下载和依赖准备不计作训练或科学收益。

## 旧 Colab 原科学结果仍沿原身份恢复

原 router request-id 是 ndu-generator-step-projection-20261216-attempt2；原 provider job 是 b41fd542-fcf8-4e60-9016-5abd8bfecb11。旧正常 inspect 给出 REMOTE_TERMINAL、compute_succeeded、cloud_execution_stopped=true，原 manifest 声明 19 件合计 529038200 B。完整字节回收与实际 GPU 使用仍需任务原件，不能仅凭 provider success 字段代替。

当前实际安装的 compute base 已通过两个固定版本 chunk 完整读回，115383 B，SHA256 bd9096289d9e1a8612488f96fb0c91c984e504fef07c0a77d5e7c3050c5ee5e9，Git blob 7b440647992d6a19747b72552a3be602a9542584。根代理与独立审阅读取相关 collect/observe/锁/retained-output/release 分支；未声称这份 115 KB 的所有功能均已逐行审过。

原 H collector 1a286b7e60c-774e-3caa 的 launch 状态未知。正式 process_retire_unobserved 只围住这个旧 H 身份将来的启动；其成功也不证明历史未执行。当前已返回的管理回执仍为 retirement_unknown，故没有据此开始另一个 collector 或重放科学任务。原摘要、请求 digest 和管理回执保留在同目录。

独立审阅还发现具体回收边界：collect 对 truthy outputs 只复核现有条目的路径/大小/哈希，不证明名称集合等于原 intent.artifacts；终态早返也不会重新取齐文件。因此必须先从原正常 inspect fresh 核 outputs 分支，分别验收 19 件字节、原科学 outcome 和正常 release，不能从 CLI ok 或 COLLECTED 推导缺件已经补齐。该发现未通过删账本/锁、换 state-dir 或改原 record 绕开。

## Natural36 原件上传的实际失败

最初正常 Git archive V1 在 write-tree 的 30 秒上限失败，没有构建 commit。V2 使用已审 write-tree --missing-ok 保留完整 parent tree 中既有 OID，成功构建候选 cc721153114aed5a126b0c725157244695b2b54c，但正常非 force push 在 60 秒超时。原 push_intent、失败、H 原回执保留。

随后对同一候选进行一次非 force 的数据传输 reconciliation：git -c pack.window=0 push --no-thin origin <同一 commit>:<同一 ref>。这只改变打包选项，不改变树或科学字节。实际外层 timeout/exit124，stdout/stderr 均为空；GitHub 复核仍未见候选或其中 outputs.npz blob，研究分支仍在原 parent。不能把这一过程称为成功归档。

此后根代理正常 CAS 推送新研究提交；原数组改由 H binary_read 固定 version 分块回收，再按完整原 SHA 和 Git blob 创建对象。每次读取都是同一科学输出的只读传输，不重新执行模型、metric 或 RNG。当前进度由后续实际 delivery 和 CURRENT_STATUS 更新；本历史记录不预写“11 件已回收”。

本文件只说明实际正常入口及恢复边界；没有取消未完成的科学目标，没有设置定时续研任务，也没有把排队、下载或未确认的管理请求计为主动研究完成。
