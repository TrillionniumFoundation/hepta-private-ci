# 当前普通 Colab CPU 路线与精确资产

2026-12-18 10:57:24 UTC，一次普通 evaluate 显示 qiqian / CPU ready、authenticated、eligible、profile_binding_ready 均为 true；active_runtime_count=0，无 blocker。这只是当时申请资格。本轮没有 plan、allocation、profile bind 或模型执行。

## 实际接口

四个 hepta-compute 帮助和账户 adapter 的 create / submit 帮助已经实际读取。普通 plan 使用 --request-id、--source 绝对普通 UTF-8 文件、--provider colab、--account qiqian、--accelerator cpu、--timeout 600，并逐个 --artifact 声明产物。execute / inspect / collect 均使用同一个 request-id；collect 带预先冻结的 --max-bytes。源码显示 execute 先确认账户身份，再分配任务专属 CPU、bind、submit、run；collect 核权威终态、日志/产物完整性后走既有 release 流程。下载成功不能代替 release 回执。

当前普通 router 源上限 262,144 B，产物至多 32 件，wall 至多 600 s；不暴露 resource-profile 参数。Kaggle 的 internet / dataset / kernel / model / competition / private-input-manifest 参数在 Colab 分支明确拒绝。它没有为 Colab 提供单独 input upload 或桌面目录/venv 挂载。

## 已明确的资产冲突

普通 readiness 返回 legacy-600s-32m-v1 和 research-3600s-128m-v1；create 帮助允许新 allocation 显式选择已支持 profile。本轮没有改选 profile。

当前 remote_runner 在任务代码运行前，把 RLIMIT_FSIZE soft/hard 设置为 max_artifact_bytes；限制同时适用于任务写入的输入文件和继承限额的子进程。legacy 是 33,554,432 B，research 是 134,217,728 B。

冻结科学源 63c8b045b4478c9899cd1198a450214af02670c4 要求原样普通文件 MUNI checkpoint：1,315,848,919 B，SHA256 067063aa20bfd2c78f00557e21458228aa7e6db5c1542661b9fd3d13912ad523。原 loader 使用原文件路径，协议没有内存代理、分块替代权重或新的 loader。该文件大于两种 hard limit；公开固定 URL 的存在不会解决普通任务不能创建精确文件的问题。当前观察到的普通接口没有独立大输入预置入口。因此这个冻结实验的当前普通 Colab 资产准入不成立，不能将 ready 当作科学任务可执行；这并非断言 Colab 硬件不可用或未来合法大资产接口不可能实现。

科学源还要求 Linux Python 3.12.3、torch 2.14.1+cpu、torchvision 0.29.2+cpu、NumPy 2.4.6、Pillow 13.0.0、einops 0.8.2，原 CPU float32 单线程精度。精确 wheels 既有 blob 53b105f4246ef1d842ff2ee06d7f2671235384cf；新 Colab 的这些版本及路径尚未绑定。没有换 CUDA、放宽限额、改账户/锁/额度或协议。

## 具体可执行后续

已完成现有桌面原 CPU venv 的只读预检：99 次身份检查、96 个不同路径，包含完整 1.316 GB checkpoint 的实际 SHA256、原依赖 metadata 和所有固定 prefix / FINISH / 原数组；新实验目录当时不存在。该预检没有模型导入或调用。完整源绑定、实际回执和可直接交 H 的一次科学请求在 B/terminal_finish/equal_nfe_integrators_v1/execution_preparation_v1。请求尚未 scientific dispatch，交 ROOT 审核固定 launcher 后继续。

另已阅读 6aee2ae5488d5a9a3dedc758c91972127f570bf6 的旧 Colab reproduction plan；那是不同的合成 step-projection wrapper，不包含本次 MUNI / 原 CPU venv 准入，也不复用其请求身份或改变旧缺失数据状态。

## 保存范围

originals/ 直接保存 55 份原始响应/请求/stdout，包括瞬时 SSH 读取错误与同身份只读成功。native JSON 原文本未经过 JS number round-trip，64 位 fingerprint 不丢位。实际保存检查已核 12 个 binary-read chunk、11 份完整源/配置；当前 compute base 与原 Git blob 7b440647992d6a19747b72552a3be602a9542584 字节相同。两份资源源文件的实际 SHA 与当前 release-map 对应条目一致。PRESERVATION_CHECK.original.json 是已运行的原字节/CRC 检查回执；本次 durable Git 保存采用原文文件，不依赖本地 ZIP。执行器随后断连，Git 原件创建仍成功。旧目录、provider 账户和配置均未修改。
