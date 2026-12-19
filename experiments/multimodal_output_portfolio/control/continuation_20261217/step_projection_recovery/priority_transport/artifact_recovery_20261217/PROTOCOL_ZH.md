# 原 priority CI ZIP 的 Actions 内部运输与核验协议

## 1. 唯一目标与原始失败

本入口只回收原 run 50141019854、attempt 1、job 154613164265 的已有制品。
原 integration 步骤失败，scope 步骤成功；原 job 日志只含 integration passed=false，
尚不能据此定位内层失败。不得重跑 integration、scope、任何旧 gate 或模型。

固定制品为 artifact 17158357988，name ndu-priority-interfaces-50141019854-1，
2794076 bytes，SHA256：
0b1c9674d422d015094729220d4905c05aab849d9c6224e15e07d0e4b520ceed。
原 source commit 为 e226be5debb3fce0dff3cfe1c3c8c70bae51695f。
原 36-source RUN 的 Git blob 为 83012e9931be1957551425aa2f5e04e299a115ad。

Mac 原读操作已权威结束：timeout、integrity_complete=false，原件保留。
ai395 替代运输的 historical execution unknown 仍保留；正常 retire 已返回
future_original_launch_fenced=true，current_quiescence=false，不可据此宣称它执行或停止。
其所用工具转存 URL 与 GitHub 官方 API 的 302 URL 是不同对象；已报告的
转存 URL 过期不能解释 launch_unknown，也不能反推 Mac timeout 的原因。
本新入口不接收、复用或保存任何工具转存 URL。它不是旧未知 job 的恢复执行。

## 2. 新入口及触发权限

新 workflow 是 .github/workflows/ndu-priority-artifact-recovery.yml。
只在 research/ndu-controlled-generation-20261213 分支的新
artifact_recovery_20261217/RUN_PRIORITY_ARTIFACT_RECOVERY_20261217.json
push 时触发。没有 workflow_dispatch、schedule、automatic retry 或旧触发文件修改。
程序拒绝 run_attempt != 1。Root 是唯一发布和首次触发者；候选本身不触发任何操作。

权限仅 contents:read、actions:read。checkout 绑定 event SHA，关闭持久凭据。
CPython 固定 3.12.16/x64；仅标准库，没有 pip、NumPy、Torch、just、RNG 或训练。
checkout/setup-python/upload-artifact 均使用原已审的完整 action SHA。
job 外层为 6 分钟，运输 step 外层为 3 分钟，均不是研究运行时长。

## 3. 认证首跳与签名 URL 隔离

程序仅向下列固定 API 路径发送 GITHUB_TOKEN：
https://api.github.com/repos/TrillionniumFoundation/hepta-private-ci/actions/artifacts/17158357988
及其 /zip 路径。API version 为 2026-03-10，首次响应不自动跟随重定向。

先以一次 metadata GET 核 id、name、bytes、digest、expired=false、原 run/head；
原始 metadata JSON 原字节保留，最大 128KiB。随后仅接受 /zip 的 HTTP302。
其他状态失败并保留安全错误类型/状态；不打印完整网络异常或响应头。

302 Location 仅在内存中验证 HTTPS、无 userinfo、无 fragment、443/default port。
新请求由冻结 reader 的 download() 创建，不带 Authorization、Cookie 或原 API
Request 对象。其后至多三个 HTTPS redirect 均仍是无授权头的下载链。
API token 不写 argv、源码快照、JSON、日志或 URL；父进程传给唯一子进程后移除自身副本，
子进程完成两次 API 请求后清空其局部引用。此处不声称 Python 内存的安全擦除。

官方 API 文档明确该接口返回临时下载地址：
https://docs.github.com/en/rest/actions/artifacts#download-an-artifact
其有效期说明仅适用于 GitHub 的 302 地址，不能套用于 OpenAI 工具转存地址。
每次 API 操作和下载链均零 retry；HTTP、超时、过期或 checksum 失败都不换 artifact。
自动跟随的 provider redirect 不计作新的科学执行，也不隐瞒为“单个 wire HTTP 请求”。

## 4. 固定 reader、源码闭包与实际执行边界

frozen_archive_reader.py 精确复用 Git blob
311e9e9d6a0c68e875b2ddb1a8740d3b8296189b，其 Mac main() 不调用。
仅调用其严格 JSON、下载、ZIP 安全检查、exact-member/source 校验与 streaming hash。
该源按实际同次读取的 raw bytes 核 Git blob 后 compile；不从 ZIP 中导入模块。

frozen_priority_phase.py 精确复用 b6e6ffa8e1fad77d9f23b217582d38409198567e，
用于唯一运输 child 的日志、deadline 和 owned-process-group 收尾。
原 83012e RUN 按原字节存为 original_RUN_PRIORITY_INTERFACES_20261217.json。

新 RUN 精确列六个源：新 helper、冻结 reader、冻结 phase、原 RUN、本协议、新 workflow。
RUN 自身由此次 Git event 与另存 identity 锚定，不伪造自引用 hash。
成功 preflight 会复制全部六源及新 RUN，前后重核原工作树和快照。
原 ZIP 内所有 Python 只作为字节保存和 hash，绝不 import、exec、pickle-load 或调用。

## 5. 有界运输资源

父程序从源读取前计时，成功最终 publication 及末次有界 stdout 后观察须在 150 秒以内。
唯一 child 从其入口开始计 120 秒；原 socket timeout 上限 10 秒不变。
phase deadline 至多 child 启动前 125 秒且不超过父 deadline；5 秒只是解释器启动、
child 最后输出和 receipt 的外层收集余量，不扩大 child 自己的 120 秒成功条件。
超时后的 phase 仅有一次共享 2 秒 kill/reap/absence 收尾；收尾永远不能把超时改为成功。

父、子进程分别设置并记录：单一 allowed CPU affinity、nice15、
RLIMIT_AS 256MiB、RLIMIT_CPU soft15/hard16、RLIMIT_CORE0、isolated=1、optimize=0。
这是每进程 address-space/CPU 限制，不是总 RSS、cgroup MemoryMax 或合计 CPU 承诺。
若真实导入/运输环境超出限制，首次执行失败且保留原件，不能自动放大预算重试。
无 GPU；唯一 child 无进一步子进程，原 phase 在 leader 退出后仍检查其 process group。

父输出目录位于本 job 的 RUNNER_TEMP/ndu-priority-artifact-recovery-20261217-v1，
必须不存在、canonical、create-only；不触碰 Mac、ai395 或任何旧 job 目录。
可用空间只做观察性预检，不把 statvfs 当配额保证。源码总量不超过1MiB。
ZIP 最大32MiB，所有解压成员合计最大32MiB、最多8192个。
新运输归档成功前载荷上限68MiB；inventory/receipt 各预留2MiB，
因此最终成功留存上限72MiB。它是写入准入/最终核验，不是磁盘实时 quota。

## 6. 原件核验与输出

先核原 ZIP 的固定 size/SHA，再解压到全新普通文件目录。冻结 reader 拒绝重复、
危险路径、大小写冲突、文件父目录冲突、symlink/special、加密和不支持的压缩。
逐件完成 CRC、大小、SHA256、Git blob 核验；与原 artifact_manifest 的 exact files
及 expected_zip_members 逐项一致，核原总 bytes、source_inventory_status。
继续核原 RUN 原字节、36 source pins、隐藏的原 workflow、原 run/attempt/head。
所有解压文件、ZIP、源快照在成功前再次复核。

original_read/original.zip 及 original_read/members/ 下全部原件保留。
无删除或规范化原 receipt/result；原 integration failure 不改写为通过。
reader 的 integrity_complete 与 gate_receipts_reported 是不同字段。
本运输 exit0 只表示原件身份/结构核验完成，不表示原 integration 成功，
不表示任何新的数值复算，也不证明新 upload 出去的 ZIP 已被独立下载核验。

为定位原失败，将以下原件的有界原文视图输出到 CI 日志：
execution_identity.json；integration/scope 的 launcher receipt/stdout/stderr，
inner receipt/stdout/stderr，以及 integration_gate/verification.json 和
scope_gate/fixtures/verification.json。不存在的原件明确 available=false。
所有输出按 JSON string 转义，不把文件内容中的 :: 当作 Actions workflow command。
child 每行最多12KiB、合计192KiB；父仅转送已核 SHA 的 captured stdout，
其有界显示不超过512KiB。较长文件显示首尾并明确 truncation；完整原字节仍在归档。
child 两日志各最多256KiB。显示截断不等于原件截断；缺失数据不可合成。

父将 source identity、API metadata、完整 ZIP、全部原成员、child receipt、
phase receipt/logs、inventory 和最终 receipt 一并保留；always upload 含隐藏文件。
任何失败均 exit nonzero，保留已拥有的 partial；晚到只允许 failure-only receipt 重写。
child 与 parent 均在末次 print 后再观察原 deadline；stdout 若阻塞跨界，最终 receipt
改 false 且 exit1，不能用较早日志中的 true 替代最终 receipt 与实际退出码。
若 source/网络/进程在 receipt 前失败，缺失的链条明确未验证，不借外层 exit 代替。
原 GitHub job 的完整日志 blob63c7d9deac06a2bbd32db325fafeb5ddd06d147b 为单独历史证据。

## 7. 候选状态

这是前瞻运输代码与协议，尚未 AST、import、下载或执行。
静态文本检查、源码 hash 与 source manifest 只证明候选身份，不是实际门通过。
完成独立静审、Root 冻结新 RUN 后，才能正常触发唯一运输运行。
