# Prospective Colab FREE T4：实际分配、专用绑定与只读环境

## 已完成的实际闭环

固定账户 qiqian 经既有 `hepta-colab-account` 正常入口，实际取得了一个新 T4 STANDARD runtime，并绑定本任务专用 kernel/profile。唯一 provisioning key 是 `ndu-prospective-encoder-29c21622-v1`，owner 是本次未来 prospective encoder / expanded experiment 29c21622。保留的新资源未被释放，未把它接入已经冻结的 A/R/B 或 native ROG 实验。

| 项目 | 实际身份或结果 |
|---|---|
| Runtime endpoint | `gpu-t4-s-ft-usc1a1-2fp2eprl2islm` |
| Kernel | `98b1db15-dfba-4739-894f-c8a772b071e4` |
| Client session | `6f0a836c-20de-458c-91ea-86f4014bc1bb` |
| Managed phase / ownership | `bound`; `owned_runtime=true`; `owned_kernel=true` |
| Allocation / kernel creation | 各 1 次；无重试、无其他 account |
| Resource profile | `research-3600s-128m-v1` |
| Profile fingerprint | `35a9a9e6a7114d3bb243b482660dcfc914b82f1e031cd6f5be01b9d306a351ec` |
| Resource contract SHA | `9f75cbf3fc26a1b8f99e79fd89c6446f5d021cd4e94cfc6bcab66dcbc9143eb3` |
| Environment cloud job | `b164c845-b8a4-45f2-8db3-f3c7e4af386c` |
| Environment original | 1,814 B; `7d0cc407a0c1aa3c349ef02574d4e550951fd6379f193749492ce38002237555` |

完整 create、bind、probe 请求和原始返回分别位于 `queries/create`、`queries/bind`、`queries/environment_submit`、`queries/environment_run`。所有 15 个本轮 normal 控制作业均有 REQUEST/START/STATUS/LOGS、完整 stdout/stderr 原字及独立计数验证；normal 成功与 provider 结果分别检查。Kaggle 的 normal 返回 0，但 provider 实际仍是 `HTTP_ERROR` / not ready，未做任何 Kaggle 分配。

## 免费证据和原 CPU 的观察差异

分配前、分配后的正式 inventory 均报告 `SUBSCRIPTION_TIER_FREE`、`paid_compute_units_balance=0`，T4 STANDARD eligible。当前 SDK assign 实现、manager create 和实际请求均未调用购买、升级、unassign、stop、restart 或 takeover；manager 将 assign retries 固定为 0。本次正常请求明确 GPU/T4/STANDARD，实际返回的 requested/actual spec 均匹配，并确认 `owned_runtime=true` 后才调用 bind。

必须保留一个不能归因的观察：前置 inventory 曾列 CPU endpoint `m-s-usw3b5-h8w2afk5it19`，后置 inventory 只列新 T4。我们没有取得其消失的原因，不能声称旧 CPU 在整个时间段连续可用，也不能断言是本次分配导致其终止。源码无自动 unassign 分支、实际没有请求停止或接管该 CPU，是本轮能够证明的操作边界。该差异已即时报告 root，原件未修改。

`consumption_rate_hourly=0.08` 是 API 返回的计量数值，不在此解释为货币费用；本次没有购买或升级。免费状态是已保存时点的正式观察，不是未来计费政策保证。

## 只读环境的实际结果

环境 probe 只运行一次，cloud receipt 为 succeeded/exit 0、process group 已停止；代码无网络调用、模型/数据/目标加载、安装或 GPU 计算。它通过 `nvidia-smi` 读取设备元数据，读取 Python executable、选定 distribution metadata、内存和文件系统元数据，并仅写自己的报告。普通 SDK 用于这次 metadata job 的通用事件名即使含 `science_wrapper_execute`，也不能将该标签解释为完成科学实验。

| 环境项 | 实际读数 |
|---|---|
| GPU | Tesla T4；15,360 MiB；driver 580.82.07 |
| CPU | 2；affinity `[0,1]` |
| Memory | MemTotal 13,286,932 kB；SwapTotal 0 |
| Python | 3.13.18；`/usr/bin/python3.13` |
| Python binary SHA | `dc9c6efba6e3583b8a2570140928b5278d8d39858dfcfe3792ca39daba7e045f` |
| NumPy / Torch | 2.4.6 / 2.14.1+cu130 |
| Torchvision / Transformers | 0.29.1+cu130 / 5.24.1 |
| Safetensors / Accelerate | 0.8.0 / 1.16.0 |
| Pillow / PyAV | 13.0.0 / distribution absent |
| Probe time | 0.071853148 s；GPU metadata subprocess 0.021963210 s |

CUDA `cu130` 是 Torch distribution 的版本标签；没有导入 Torch、建立 CUDA context 或测量实际 dtype/数值算子。模型权重、架构资产和 encoder 数值兼容性均未验证。当前资源就绪不等同于 frozen encoder 环境就绪。

## 后续使用的真实边界

正规 scoped 入口为：

```text
/home/qian-qi/.local/bin/hepta-colab-account qiqian --provision-key ndu-prospective-encoder-29c21622-v1 run <subcommand> ...
```

当前 profile 上限是单 job 3,600 s、artifact 128 MiB、output 8 MiB；本次 probe 自身只申请 60 s，并设 CPU 15/20 s 与 AS 1 GiB。profile 的 wall cap 不是 lease TTL，实际 API 没有返回可核的 runtime 到期时刻，不虚构 expiry。后续任务应沿真实 binding 重新确认当时可达性。

当前一般 runner 还将 work 的单文件上限设为 artifact cap 128 MiB。当前 task key 与 research profile 也不是 private-owned-encoder 的专用协议绑定；launcher 对 private input task key/schema 另有严格门。未来模型资产与 GPU encoder 必须有显式、合法的新执行/输入/资源合同及环境锁，不能修改当前 hashlock、冒用旧 CPU encoder pin，或把当前 probe 当作模型资格通过。

## 核验与保存

`SAVED_EVIDENCE_AUDIT.json` 的 83 条检查全部通过，逐个核对：15 normal 原始身份与完整两流、FREE/T4 观察、owned create→bind 身份、唯一 cloud dispatch、真实 cloud terminal、原 stdout/stderr 字节、独立 fetch 和 H 读回报告的共同 SHA。`ENVIRONMENT.original.json` 与已验证 cloud stdout 原字相等。所有旧 evidence 保持不动；本目录无 Git 操作、无科学运行。
