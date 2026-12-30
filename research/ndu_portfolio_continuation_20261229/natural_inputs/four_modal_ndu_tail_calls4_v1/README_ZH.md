# Calls4：真实 TAIL 提交后崩溃恢复的独立审阅

## 冻结源码恢复入口

本阶段的嵌套源码树已从当前 checkout 归入固定 Git 历史，避免 Windows checkout 的路径长度失败。原文件逐项的 Git 对象、字节数、SHA256 和完整目录树身份保存在 [冻结源码索引说明](../../../source-snapshots/README.md)。以下原研究结论、freeze、执行回执和旧公共包路径保持其历史含义；独有源码也可恢复。

在仓库根目录执行（目标必须是 checkout 外尚不存在的短目录）：

```bash
python3 scripts/hepta_research_snapshots.py export \
  --snapshot four-modal-ndu-tail-calls4-v1 --destination /tmp/four-modal-ndu-tail-calls4-v1 --fetch
```

Windows 可将 `/tmp/` 换成已存在的 `C:/hs/`。`--fetch` 仅在对象缺失时拉取索引固定提交，不切换或改写当前源码。导出的目录对应下表旧前缀的内部内容；原相对 import 与冻结字节均不变。

| 快照 | 原目录前缀 |
|---|---|
| `four-modal-ndu-tail-calls4-v1` | `frozen_repo` |

复现或复核时用导出目录替换原源码根路径；实际运行仍需原合同中的私有输入与资格二进制。源码身份核验可独立执行 `python3 scripts/hepta_research_snapshots.py verify --fetch`，任何缺失或不匹配均直接报错。

## 结论

冻结 Calls4 配置的真实资格通过，独立只读核对 **2,688 项通过**。实际原生表先选择 `speech.initialize → speech.readout → image.initialize → image.readout`，然后选择 TAIL。首个 WAIT 真正提交后，进程在 bridge 返回前以 `os._exit(75)` 退出；新 OS 进程仅从持久 owner 状态恢复，继续实际提交剩余 31 个 WAIT，再执行必要的 stop 与 close。恢复阶段新增 raw 读取、神经根调用和原生求解器启动均为零。

这关闭的是**新 Calls4 配置**的 TAIL 恢复覆盖。原 H36 完整预算实验的 `tail_recovery_observed=false`、`coverage_complete=false` 没有改写。Calls4 仍有 36 个真实槽；只把硬神经调用上限从 28 改成明确冻结的 4 次，采用新的目标、支持和控制器身份，不替换或修改旧表。

## 实际路径与费用

最终进度为 `(text,image,speech,video)=(0,2,2,0)`，完成图片和语音。文字与视频始终未初始化，结束时执行零模型资源的 stop。四种 capability 已注册，但不能说本次运行了四种模型或完成全模态生成。

| 部分 | 真实数量或费用 |
|---|---:|
| 每条完整模型路径 | 1,238,528 MAC / 4 神经根 / 92 events / 19,520 字节 |
| 两条完整路径合计 | 2,477,056 MAC / 8 神经根 / 184 events / 39,040 字节 |
| 正常路径真实 WAIT | 32 |
| 崩溃前已提交 WAIT | 1 |
| 恢复后真实 WAIT | 31 |
| 每个 WAIT 声明费用 | 9,618,104 ticks |
| 恢复后 WAIT 总费用 | 298,161,224 ticks |
| 崩溃前 owner 操作 | 10 |
| 恢复后新增 owner 操作 | 35 = 31 WAIT + 3 cleanup + 1 close |
| 每条完整路径 owner 操作 | 45 |
| 成功路径启动费 | 10,656,779 ticks |
| 全部 36 槽费用 | 490,231,530 ticks |
| 未完成偏好损失及末端 stop/close | 11,003,000,000 ticks |

币值为 10,000,000,000 ticks/CU。WAIT 没有神经 MAC、调用、事件或输出字节支出，但仍有原合同声明的 holding 与 dispatch 费用。每一步均原子准入并提交，所有模型 frontier 和硬余额保持不变；没有把宏观 TAIL 搜索简化成运行时跳过真实 WAIT，也没有通过恢复重置余额。

## 提交与恢复边界

崩溃时数据库控制器已到 slot 5、`tail_mode=true`、`tail_remaining=31`；本地 bridge 仍停在 slot 4、pending 为真、tail 尚为 false。资格程序在原 `complete_batch` 返回后，读取实际数据库 BLOB，确认与该次提交字节相等，随后退出。它没有写独立 Tensor 快照来替代数据库恢复。

新进程的五个 raw 文件实际缺失；十件必要权重/配置仍保持原身份。恢复同一数据库时，controller、text、image、speech、video 的 epoch 同事务从 0 变 1。两个已完成的成员也参与 fencing。已持久化的原生计划和 tail 模式直接恢复，未再次求解，未再读输入，未再做模型前向。

正常与恢复路径的控制器语义、四份 payload、RNG/history 和实际 emissions 在原冻结科学程序中进行了逐 Tensor 比较，全部相等。本次独审核对其源码身份、完整公开比较原件、状态摘要、账本和费用；没有反序列化私有 Tensor 重跑比较。跨运行的管理 epoch、run ID 与控制器计时摘要按协议单列，不能把这些管理差异混进模型语义结论。

## 原生表与拒绝证据

两次成功求解使用同一原始 progress-tail ELF，SHA-256 为 `cd732feaf4d8dc832e2da074b73c6af3ab1149eabea8a23882e2dfc8e47768c4`，大小 23,773,000 字节。其真实输出逐字相同，plan SHA 为 `a5b0e9f34b919fcae9d8f574de8bfa34d767dde16edb335b494b10c7abc7ccb6`。实际选择来自该表，没有强插 TAIL 或改写动作。

该数值输入有 93 个物理进度状态、28 个不可达格式 padding 状态，共 121 个状态、200 条 service 和 120 条 tail 边，37 层、最大宽度 27。padding 不能成为实际模型状态；它的数值工作仍计入求解成本。每次成功求解返回 656,779 个工作单位，生成阶段区间为 [-0.6147862308082216, -0.6147862308081801]，报告的 gap 上界为 4.152234112098086e-14。

第三次原生启动是预声明的真实失败路径：损坏的版本头使原生进程 exit 1，原 stderr/stdout/input 全保留。owner 保留一次已准入操作且 controller 标记 failed；同实例重试与新实例恢复该失败 owner 都拒绝。失败没有返回完成工作计数，因此 W 与成功效用 U 仍为 null，不能填零或声称只支付了已知成功启动费。

原 19 个拒绝案保留，另加入错误 objective 的 restore，合计 20 个。16 份 decoder mutant 在调用前保存原字节及身份，均命中声明守卫，前后 runner/meter/owner 观察不变。错误目标在 fencing 前拒绝，旧 frontier 随后被实际恢复产生的新 epoch 拒绝。partial JSONL 与最终记录逐项一致。

## 资源、隐私与适用范围

唯一实际作业 `1a2c3bc6d48-49c7-1a480` 为 succeeded / exit 0。科学树用时 6.288363518 秒，运输含归档 6.667338545 秒；实际 affinity [0,1]，逐进程 AS 和整树 cgroup 均为 2 GiB，整树科学上限 240 秒。所有子孙退出并达到 ECHILD 静止门后才归档。该结果不与完整预算的不同动作数量实验直接作速度比较。

57 件科学源码、72 件完整包来源、15 件模型输入和 7 件实际依赖身份不变。原公共 ZIP 119 项，加两份安全回执共 121 项；私有 Tensor ZIP 的 6 项和 state ZIP 的 62 项留在私有执行目录。权重、raw、DB、Tensor 与私有 ZIP 没有进入报告或公共仓。私有包只核身份和中央目录，CRC 来源于精确绑定的执行方原回执。

本阶段条件方差仍为零，只证明声明完成偏好及费用下的功能恢复，不证明自然内容质量、共同语义、全模态完成或新训练效果，也没有计算成功路径的完整 setup value。此前完整费用比较的 23 赢 / 3 输保持不变。提交前执行情况不明的 pending 崩溃、任意系统掉电和外部交付 exactly-once 仍不由本资格覆盖。

独审原件为 `ACTUAL_PUBLIC_AUDIT_V1_1.json`，252,651 字节，SHA-256 `d67766bfd48f5153409f239e505cdcac0901261c77fcfe857e9c8b058646f8f0`。审阅器的一个 AST 括号错误与一次 list/dict schema 错误均保留原稿/失败和修订记录；它们没有触发科学重跑或修改原结果。
