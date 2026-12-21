# v4 独立 CPU autograd 资格：实际通过

原来仅冻结源码、缺少执行证据的独立 CPU 资格已按原协议完成一次。本轮使用原隔离环境、原生产函数、原容差和种子，取得成功终态、完整日志、journal 及完整结果。闭合范围为：**指定有限 output-head 生产函数上的真实 PyTorch CPU autograd 资格尚无可回收证据**。

## 执行身份与范围

| 项目 | 实际记录 |
|---|---|
| 主机与目录 | `desktop`，原 `HeptaRuntimeTasks/ndu-v4-cpu-qualification-20261220-cbdf` |
| 原安装 job | `1a2924c89b6-774e-ba69`，succeeded / exit 0 |
| 本轮资格 job | `1a296b17127-d253-2161` |
| 固定资格 key | `ndu-v4-cpu-autograd-qualification-cbdf-20261220-1` |
| 本轮 dispatch | 1 次，launch `reused=false` |
| 启动时间 | 2026-12-20 22:42:20.967 America/New_York；2026-12-21 03:42:20.967 UTC |
| 原资格源码发布 | `5030a5af`，原 `cpu_autograd_qualification_20261220/` 目录 |
| 生产函数来源 | 原 commit `918a6b0d6fa21008e44ad83b87f4c161dd3dad43` 的 AST 原样提取模块 |
| 实际环境 | Python 3.12.3、Torch 2.14.1+cpu、NumPy 2.4.6；CPU 单线程，CUDA=null |
| 请求上限 | 180 秒、4 GiB、CPU quota 100% |
| 终态 | succeeded / exit 0；terminal publication、output complete、output durable 均为 true |
| 实际日志 | stdout 907 字节、stderr 0 字节，无超时 |
| checker 墙钟耗时 | 8.018507039640099 秒，包含导入与记录，并非独立 CPU 时间计量 |

本轮未重新安装。原安装回执单列 328.6680688946508 秒；没有峰值内存、CPU 秒、实际货币费用或下载线速证据，不能把请求上限当作实际消耗。源码、协议、生产 payload 的完整 SHA256 见 `QUALIFICATION_SUMMARY.json`、原冻结文件及 `PREFLIGHT_OBSERVATIONS_REDACTED.json`；三者经过远端与本地绑定核对。

## 实际结果

夹具 hidden size 3、vocabulary 12、rank 4，共 60 个可训练标量。合成冻结 backbone 为 float16、adapter 为 float32、log-normalizer 为 float64；生产 FSA、adapter、objective 和 policy 函数原样调用。

| 检查 | 结果 |
|---|---|
| 初始化 | 仅 A/B 可训练；随机 A/零 B 精确保留 base logits；初始 A 梯度零而 B 非零；未准入行梯度零 |
| 4 条固定完整路径 | 每条 60 坐标；覆盖合法竞争 token、多字节位置推进和终止 EOS |
| 固定路径 autograd 对独立解析导数 | 最大绝对误差 `4.420250228343026e-9` |
| 固定路径独立解析导数对有限差分 | 最大绝对误差 `9.294905123358177e-11` |
| 8 条预定种子的 production rollout | 参数固定；执行原采样、重建与完整路径分数 |
| 采样路径 autograd 对独立解析导数 | 最大绝对误差 `5.284493155566228e-9` |
| same-logits 分数对冻结前缀重放 | 8 条路径的差均为 0 |
| 两种 detached surrogate | 固定及采样八路径的 4 个 60 坐标对照全部通过 |
| 分组精确期望 | 2 contexts、每组 2 条条件独立路径、4 个独立组，完整枚举 4096 个 joint batches |
| M 期望 raw score 梯度对精确目标 | 最大绝对误差 `2.428936275201965e-10` |
| 独立精确 M 梯度对有限差分 | 最大绝对误差 `3.830599682938529e-12` |
| 常奖励 fresh Adam | 两个 arm 的梯度、参数变化均精确为 0 |
| NLL 两个 fresh Adam 首步 | scale 1 / 100；最大参数误差 `9.132588074667325e-9` |
| scale 100 clipping 夹具 | 梯度范数 `5.648763656616211` → `0.9999998768504766` |
| 冻结参数 | 前后 SHA256 完全一致 |

保留 38 个数值对照记录、1572 个比较坐标及额外断言；它们共享有限夹具，**不是 1572 次独立实验**。实际执行 83 次合成 backbone forward、4 次合成 optimizer step。

枚举 law 的 `M=0.486122588909807`，batch 总概率 `1.0000000000000346`。SN 期望 raw score 梯度与独立同 law 系数枚举的最大差为 `1.4903768670582185e-10`，但它对 `grad(log(M)/2)` 的有限 batch 最大坐标偏差为 **`0.0005996119053983187`**。实现符合参考不等于该 estimator 对目标无偏。M 结果只支持当前固定分组 law 的 raw score 梯度关系；未验证任意相关 law 或 clip/Adam 后更新无偏。常奖励零变化只适用于 fresh Adam，已有动量仍可能移动参数。

## 完整读回与脱敏

原结果 162696 字节，SHA256 `1bb2d2b7494044fbacfb505a15bdcc44dd0fa66f213f9abffdb12ba14a3e33c2`。以相同 file version 分 3 块读完，本地标准库逐块及整体重算 SHA256，核对源码/协议/payload 身份。

`CPU_AUTOGRAD_RESULT_REDACTED.json` 仅将 `environment.executable` 中账号目录替换为 `<remote_home>`，其余 JSON 值独立核对完全不变。公开副本 SHA256 `ebafb7f19d4299f197de6af0f68a1c1f9286b389c271840c72b9012d09de1026`。原完整结果仍在原远端目录，脱敏副本不是原字节文件。

743 字节 journal 的 SHA256 `a52603c0e945b1007b3163f3cc9268bbb6509f4df780b1b35a89110eb4acc701` 与结果记录一致。完整 stdout 与空 stderr 已分别保存；`ARTIFACT_READBACK_IDENTITY.json` 保留逐块读取和脱敏绑定。`QUALIFICATION_SUMMARY.json` 是机器可读结果入口，request/launch/status 文件保留稳定执行身份。

## 观察限制与剩余门

全机 durable job inventory 未完整枚举：旧 host-filtered 接口超出 1 MiB 响应预算，新分页接口报告 `durable inventory source entry bound exceeded`。限制保留于 `INVENTORY_LIMIT.json`，不声称历史上从未执行，也不把枚举失败推断为某项 `launch_unknown`。

本次依据已发布的未派发 source freeze、安装成功回执、三份源身份、固定结果与 journal 的不存在观察，以及原程序 `journal.open('x')`/结果 `open('xb')` 排他保护，在既有授权下发起一次。没有换 key 重放未知业务、覆盖旧结果或修改原云请求。当前资格身份已有确定成功终态。

本资格没有运行原完整 `tensor_checks.verify`，没有加载真实 Qwen 权重，没有验证真实 tokenizer/ByteLevel、Qwen KV-cache、padding/batched 行为、T4 CUDA、原 56-update 训练或 384 生成评估。它不改变原云请求的未决状态，不证明语义提升、训练收敛、独立参与者风险、全模态联合 encoder/decoder 或全局最优控制。
