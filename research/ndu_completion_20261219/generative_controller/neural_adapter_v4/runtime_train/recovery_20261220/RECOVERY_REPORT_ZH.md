# v4 真实神经输出头训练：基础设施未决记录

## 当前结论

本次已授权的第一阶段没有收回可验证的训练轨迹、参数更新记录或四份合格 checkpoint。原请求仍为 `RECONCILIATION_REQUIRED`，`submit_local` 的历史效果为 `unknown`。这不是训练成功，也不是一个可以赋零分的模型负结果。

正式 provider 查询返回 `FIXED_RUNTIME_NOT_FOUND`。对已安装源码逐字节核验后，其精确含义是：当前 assignments 中匹配原 endpoint 的条目数**不等于一**。它不能单独证明匹配数为零、资源已释放、任务从未执行或历史费用为零。详见 [RECOVERY_STATUS.json](RECOVERY_STATUS.json) 和 [INSTALLED_RECOVERY_CONTRACT.json](INSTALLED_RECOVERY_CONTRACT.json)。

## 先冻结的实验保持不变

训练源码与两阶段方案在提交 `918a6b0d6fa21008e44ad83b87f4c161dd3dad43` 固定，独立评分器在训练前的 `be70ed422f66280d3cb77d95e1ef39cdc44f10cb` 固定。训练源码 SHA256 为 `e5aaefe5feccaf40b48d37f61f81ae8e3fb18b820c086ccb5026fe33cf9df0d1`，方案 SHA256 为 `9c3d88d2d978868301a94f5bc09c905718c32b05a764a0063430e1d4c68f3fcc`；回收期间再次核验，未发生改动。

预定第一阶段是固定 Qwen3-0.6B backbone、仅训练 rank-4 输出头 adapter：32 个训练标签、32 条缓存 teacher feature paths、8 步共同 warmup、三个各 16 步继续分支，共 56 次更新、256 条当步策略采样轨迹，保留四份预指定 checkpoint。第二阶段预定四臂 × 96 个已使用过的 development 输入，共 384 次生成。两个阶段各有独立的 600 秒 actor 上限；这些是预定计数，不能当作已完成计数。

第一阶段没有取得合格 checkpoint，因此第二阶段绑定与执行源码尚未物化，没有申请第二阶段资源。没有按结果挑选 checkpoint、调整超参数或重跑模型。

## 原请求与可观察时序

原业务请求为 `ndu-adapter-train-cbdf-20261219-v4`，provider 为 Colab、账户别名为 `sunfo`，原 provision key 为 `hc-3e7ddac0429a22b7d7c7ba4d19e01fbe99e0c632`。以下时间为 UTC，来自原回执。

| 时间 | 已保留观察 | 含义 |
| --- | --- | --- |
| 2026-12-20 05:32:33 | `planned` | 固定源被纳入原请求 |
| 05:33:49 | allocation response confirmed | 原 T4 分配得到确认 |
| 05:34:10 | binding response confirmed | 原 kernel/profile 绑定得到确认 |
| 05:35:06 | `DISPATCH_LEDGER_INVALID` | `submit_local` 结果未确认，保留 unknown |
| 05:35:17 | 原 submit key 查询 `found=false`, `absence_verified=true` | 保留该时点的原 ledger 查询；不能据此追溯归零所有历史效果 |
| 05:52:25 | 正式 manage observer 完成，exit 2 | 原 endpoint 未能被唯一核对；没有 release 成功回执 |

完整 observer stdout 为 60 字节，stderr 为空；均已按工具给出的原始十六进制字节重建，并核对 text、长度和 EOF。原件为 [PROVIDER_OBSERVATION.stdout.log](PROVIDER_OBSERVATION.stdout.log) 与 [PROVIDER_OBSERVATION.stderr.log](PROVIDER_OBSERVATION.stderr.log)。该 observer 的终态回执明确 `output_durable=true`、`output_complete=true`、`timed_out=false`、`automatic_retry=false`。

## 回收尝试与未知状态

两个 collector operator helper 在启动结果不明、后续 status 无法找到原 job 目录后，经正式 `process_retire_unobserved` 接口建立了不可重放的 future-launch fence。第一份 fence SHA256 为 `8eeb20b01e6f32acc2a1c086feb4430aa906cd8d2709bc88f60e3344195053f7`；第二份为 `844465ac1be091dd4bb392aab999b19f04e2c222fcad2d77a226bc48fb92c90e`。

两份回执只确认原 helper 未来启动被隔离；它们同时明确历史执行仍为 unknown、没有证明当前进程 quiescence、没有撤销业务效果。不能把 fence 解释为 provider release，也不能用新 operator identity 隐藏重试。另一次只读 inventory helper 仍为 launch-unknown/状态查询缺失，未产生可接受的 inventory 结果。

后续远端 mutation 已暂停。根代理接续核对工具契约后确认没有另外发出 collect、execute 或 allocate 操作。只允许继续读取原身份的已存在状态或回执；本报告不把尚未取得的清理证明补写为成功。

## 已安装恢复契约的核验范围

只读核验了已安装 account launcher、release dispatcher 和 management control 源文件，并以完整原始 UTF-8 字节验证工具返回的长度及 SHA256。正式 `manage` 使用经过完整 closure 校验的 control 路由，与 `run` 的 job-ledger 路由不同；这不代表可以跳过任何检查。正常 `close-unstarted` 仍要求原归属、原 ledger、没有已 dispatch/active job，以及只存在本任务拥有的 idle kernel。

没有修改安装源、共享 ledger、账户配置、凭据、release map 或 scoped stale-bound 白名单。已安装的特殊 stale-bound 入口只支持其预声明 key，本实验没有扩展或调用该入口。

## 成本与证据边界

已确认发生 T4 分配和绑定；未确认神经 actor 是否产生过任何历史效果。已收回训练轨迹数和合格 checkpoint 数均为零，但**实际训练轨迹数、实际更新数、GPU 运行秒数、分配计费与资源释放状态仍未知**。不能把未知实际成本填成零。没有生成新的 v4 语义比较，也没有对缺失输出补零。

[PUBLIC_RECEIPT_MANIFEST.json](PUBLIC_RECEIPT_MANIFEST.json) 逐项绑定 17 份派生工具回执和两份原始 process stream。派生回执明确标记路径/邮箱脱敏、嵌套 JSON 重新序列化，以及冗余 raw hex 的省略；保留原工具返回表示与原 stdout 字节的 SHA256/长度。公开脱敏文件不冒充逐字节原工具返回，完整原始表示仍在任务私有临时目录保留。此报告只关闭“证据未保存”的缺口，不宣称已关闭基础设施、神经训练、全模态训练或全局最优性 blocker。
