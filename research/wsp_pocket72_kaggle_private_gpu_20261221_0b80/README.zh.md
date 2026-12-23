# Pocket4 原三输入、六次完整前向：Kaggle 私有 GPU 封套与正式拒绝

## 本轮结论

本轮完成了独立、可执行的 Kaggle 私有 T4 路径，以及 **35 项 CPU 工程资格、create-only 字节运输和 18 文件安装**。随后唯一正式 `plan` 返回 `NO_READY_ACCOUNT`；qiqian 的本次认证观察为 `authenticated=false`、`ready=false`，阻塞码为 `HTTP_ERROR`。尚未获得正式资源准入，**没有执行 GPU kernel、模型前向或数据集上传**。这不是六次前向实验的失败，也不是模型改善结果。

原回执观察区间为 `2026-12-22T10:52:30.312895+00:00` 至 `10:52:31.872985+00:00`，完整 stdout 544 B、stderr 0 B，原 H job `1a29d619c90-d253-99fe` durable exit 2。回执没有暴露 HTTP 状态或更具体安全原因，不能归因为 Colab keyring、推测令牌失效，或用先前 ready 快照代替本次结果。没有更换账户、后端、身份或重新提交；未调用 `execute`。

## 精确范围

科学对象仍是已冻结的原 base、9,988 B adapter、原开发输入 0/15/31，各重复两次，总计六次完整 encoder/model/scorer/ACT 前向。adapter SHA 为 `94a8a2275e92fa6343b5c2b662c3a440c3cc870f067d73e86bb1c0069b880ee0`，新协议 SHA 为 `ed1bd7d125f2382772d5e1a5a033db0c8a9c2e571f7611616fe996a34d30c8f7`。七个私有输入共 784,386 B；六份原数据/源码包原字不变，第七份是新事件/平台/资源协议。

保持 FP32、未合并 LoRA、禁用 autocast/TF32，仅允许已批准的 Torch/Transformers 兼容范围。缺依赖、API 不兼容、strict load 不通过或精度不符均须保留失败，不能安装依赖后悄悄重跑。新 T4 epoch 不冒称原 ROCm epoch；历史缓存字比较仅作诊断。没有用 WATCH 226 拟合、选参或挑选输入，没有扩大到 72 条全量或训练。

## 新路径与原有能力的关系

新 host 入口只接收本事件的 `plan/execute/inspect/collect`，复用固定的原 Kaggle account launcher、私有输入 dataset 合同、intent/owner/lease/manifest/收集逻辑。十三个旧 runtime 文件在安装前后逐字校验；原 map、wrapper、公共拒绝私有输入规则、旧 CPU profile 和旧 Colab UNKNOWN 未修改。

它不接管现有 notebook 或其他任务 runtime。正式 `plan` 可以经已有本人授权通道进行普通 OAuth refresh，但不应上传 dataset、分配 GPU 或提交 kernel。本轮在 readiness 阶段拒绝，没有得到 `execute` 所需准入或货币报价；不能得出经济 NDU 为正。

## 资源合同与限制

新 profile 为 `private-kaggle-t4-process-160-v1`。32 GiB 是新实例可观测容量上界，不是 provider API 硬 RAM quota 或 child 独占内存。Torch 前须有至少 8 GiB 可用容量/相关 ancestor headroom，记录实际分支。自有科学组 RSS 采样阈值 6 GiB，Torch allocator 限制 3 GiB；采样可能遗漏瞬峰、共享页可重复计数，driver/context 不完全包含于 allocator。没有写共享父 cgroup。

科学 child 固定两 CPU affinity、240/241 CPU 秒、160 秒 wall、nice 15；父限制在 Popen 后降低，避免将有限 VA/hard CPU 上限误传 CUDA child。父绑定自有 PID/PGID/SID/start ticks，未知身份不授权信号；leader 退出仍检查同组残留。每条 pipe 独立 64 KiB，超限保留前缀并清理本次拥有的组。该合同不保证防止任意恶意新 session 逃逸。

科学 source 必须正常返回；SystemExit(0)、finalization failure、缺字节、未完整同步或晚到 bootstrap failure 都不能冒充 PASS。ZIP、六调用及 observers、输入后核、真实 resource/supervision receipts、原 wrapper manifest 和九个正常工件共同构成收集门。provider COMPLETE 或 outer exit 0 单独不够。

## 实际事件与成本

| 事件 | 原身份与终态 | 保存的成本和结果 |
| --- | --- | --- |
| 唯一 CPU 工程资格 | local exec `6522b2`，exit 0 | 35 项通过；父 post-fsync CPU 0.142466825 s、子 CPU 0.024622 s、wall 0.157864830 s。34 项为合成回执，仅一个实际 CPU pipe 超限小进程。 |
| 安装输入运输 | H `1a29d5ef58f-d253-99b6`，durable exit 0 | 旧六输入只读 769,181 B；22 新文件 946,010 B 全字读回；CPU 0.020655722 s、wall 0.033236035 s。 |
| create-only 安装 | H `1a29d60520f-d253-99d4`，durable exit 0 | 18 新文件 928,557 B 全字读回；旧十三 pin 前后不变；CPU 0.020393014 s、wall 0.033143073 s。 |
| 唯一正式 plan | H `1a29d619c90-d253-99fe`，durable exit 2 | readiness elapsed 1.561 s；NO_READY_ACCOUNT/HTTP_ERROR；未核准 quota/货币成本，没有科学派发。 |

tiny child 实际写 65,537 B、保留 65,536 B 前缀，仅发送 SIGTERM，保存 exit −15 和 group gone。获审且未改的 runner 没有序列化子 PID，只保存 root start ticks、实际输出和停止结果；这是明确记录缺口，不补造 PID、不再次运行。父/子 CPU 分列，不把 5+1 秒称共同 hard cap。H 的 memory/CPUQuota 是请求配置，未另作现场 cgroup 实测。

运输准备曾因本地压缩上限及共享 workspace ENOSPC 失败，均发生于远端提交前，不是科学失败。原记录保留；最终采用有界 stdin，避免大 argv。工程、stage、install、plan 均未自动重跑。

## 交付与下一门槛

FORMAL_PLAN_TERMINAL_PROJECTION.json 及原 PLAN_ORIGINAL_H_* 保留具体拒绝身份；工程报告、独立字节检查、冻结/审批和 peer note 保留来源链。新增科学封套可从固定原输入与 packager 重建；原大模型与私有输入不重复上传 Git。

后续只沿正常本人账户诊断通道查明安全 HTTP 原因；本次拒绝不能自动重派或转为 execute。另可独立审阅合法本地平台是否满足原门槛，不改变既有失败或偷换 T4 实验。将来六前向即便通过，也只建立该 epoch 的完整模型观察条件，不能替代模型质量、保护域、费用与风险验证。

Library 配额限制下，保留完整本地/ROG 原始记录，并在私有 Git 发表新增源、工程结果和身份索引；不删除用户旧 Library 文件，不声称尚未成功的 Library 上传。
