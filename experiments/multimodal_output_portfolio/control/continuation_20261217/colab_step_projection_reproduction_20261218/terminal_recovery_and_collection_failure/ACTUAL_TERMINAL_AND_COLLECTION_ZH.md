# 新 Colab 原终态恢复与实际回收失败

## 本次实际结果

同一业务 `ndu-generator-step-projection-20261218-reproduction-v1` 的普通 inspect-v5 已恢复原科学终态；普通 collect-v2 随后明确失败。科学完成、数据回收与资源释放分别记录。

- provider job：a21fb569-6f02-4442-bbbf-7edd99090b06；source SHA256 6b09ad437608897f05be1b18be7b21bfbcdaf951285deea862603ee66cab7866，16229 B。
- 原 payload SHA256 87ecbc34a37fac495940859cca41d20b39f58b696846ddefc28bd13f88a0aeb8；endpoint gpu-t4-s-ft-usc1f2-35xy718hltmeg；kernel 96691c19-59a3-4131-abaa-b65584dbee0c；session c65e96d6-c201-4e70-b86a-b5467d1a0f0b。
- 正常 CLI --help 的管理诊断 H job 1a288bf835c-774e-5014 实际 exit 0；它没有请求科学执行。随后 v4 的原未知 launch 通过正常 retirement 仅阻断未来原启动，不改写未知历史，不证明进程静止；原身份不得重放。
- inspect-v5 H job 1a288c00c6d-774e-501b，2026-12-18 10:43:37.197 UTC 创建，10:44:48.031 UTC exit 0。原 stdout 8629 B、stderr 0 B 完整。业务观测时间 10:44:47.990795 UTC：REMOTE_TERMINAL、compute_succeeded=true、cloud_execution_stopped=true、原 provider state=succeeded、submit_attempts=1。该 retained observation 的 updated_at=1797585884.0601885 是原科学状态时间，不能改写为这次 inspect 时间，也不证明这时固定 runtime 仍在线。
- 原 artifact manifest 有 21 项，合计 529038631 B：17 ZIP、delivery JSON、transport JSON、stdout 449 B、stderr 0 B。清单和每项 SHA 在 inspect-v5.stdout.json 的原字节中完整保留。清单不是已取回内容。

## 普通 collect 的实际失败

第一次 collection 请求使用非绝对 executable=python3，在 H 参数验证阶段被拒，没有分配执行身份。该拒绝原件保留。随后从实际 /home/qian-qi/.local/bin/hepta-compute 读取其正常绝对 SDK interpreter，用同一已冻结 helper 开始唯一实际 collection。

collect-v2 H job 1a288c4e821-774e-505a，10:48:55.585 UTC 创建，10:49:04.667 UTC 完成，exit 2、timed_out=false；stdout 88 B、stderr 722 B 全部保留。stdout 原错误：COLAB_FIXED_CLOUD_RUNTIME_NO_LONGER_EXISTS。

预检原源 size/SHA 成功；原 job root 和正常 CAS 所在路径均有 308028084224 B 可用空间，要求为 2147483648 B。当前失败不是这些路径的空间不足。

实际 collect 调用保留同一个 request、正常 CLI、max-bytes=536870912 和正常身份；没有再次 execute、allocate 或训练。正常 CLI/adapter 的原固定-runtime错误没有被绕过，未修改 profile、锁、状态库或账户。19 个科学 payload 尚未完整取回；没有 COLLECTED 或 release 成功主张。

## 审计与下一步的准确范围

安装 base 的实际顺序为 execute/observe 保留终态与 manifest，collect 才 fetch bytes；只有全部核完才写 outputs 并开始正常 release。已读源不支持其在 collect 前主动 release 的结论。已读 remote runner 把 status/manifest 和产物留在云内 owned job root，并未把全部 bytes 自动持久化到 ROG。

新读的 reservation_retirement.py 对已 run 的记录还要求 outputs 非空，之后只读取正常 inventory 和验证已留文件；它没有 release/create/kill 分支。实际 dispatcher 对 run/status/read/fetch 按原 ledger runner 选 retained release，manage 使用独立 control closure；正在沿普通安装链检查原 adapter 的 cache/status/fetch 行为。实际消失时间及主体仍未知。

本包仅保留真实原终态、实际失败、完整过程原件及源码审计。下一步按实际路径契约核本次 manifest 对应的正常本地 CAS/部分原件；只有完整原件到齐才运行 transport/science reader。旧业务的数据、旧 hashes、元数据或新的同源重跑均不能补成本次缺失 bytes。后续独立研究工作将把正常 execute→同 ID inspect（如需）→collect 接在同一有界 owner 控制流程，减少管理交接间隔；这不创造 provider 未承诺的保留期。

## 原件说明

*.original.json 直接保存工具原 text，不经 JSON 数值重编码，避免 64 位 fingerprint 失真。stdout/stderr 文件是独立提取的完整原文本；空 stderr 亦按实际保留。normal-help、inspect 与 collect 属于管理/回收操作，不计为新增科学实验。所有科学结论仍以实际取回并审阅的数据为准。
