# 四模态 NDU 联合控制：首次真实执行结果

## 冻结源码恢复入口

本阶段的嵌套源码树已从当前 checkout 归入固定 Git 历史，避免 Windows checkout 的路径长度失败。原文件逐项的 Git 对象、字节数、SHA256 和完整目录树身份保存在 [冻结源码索引说明](../../../source-snapshots/README.md)。以下原研究结论、freeze、执行回执和旧公共包路径保持其历史含义；独有源码也可恢复。

在仓库根目录执行（目标必须是 checkout 外尚不存在的短目录）：

```bash
python3 scripts/hepta_research_snapshots.py export \
  --snapshot four-modal-ndu-joint-v1 --destination /tmp/four-modal-ndu-joint-v1 --fetch
```

Windows 可将 `/tmp/` 换成已存在的 `C:/hs/`。`--fetch` 仅在对象缺失时拉取索引固定提交，不切换或改写当前源码。导出的目录对应下表旧前缀的内部内容；原相对 import 与冻结字节均不变。

| 快照 | 原目录前缀 |
|---|---|
| `four-modal-ndu-joint-v1` | `frozen_repo` |

复现或复核时用导出目录替换原源码根路径；实际运行仍需原合同中的私有输入与资格二进制。源码身份核验可独立执行 `python3 scripts/hepta_research_snapshots.py verify --fetch`，任何缺失或不匹配均直接报错。

## 结论与范围

本阶段已经把冻结的有限 NDU 计划、共同持久 owner 和真实模型适配器接在一起，完成正常执行、提交后崩溃、独立进程恢复以及实际求解失败的资格。核心功能通过；原协议单列的 TAIL 恢复覆盖没有通过。实际选中策略的终态是 p=(32,2,2,0)：完成文字、图像和语音请求，视频没有初始化或生成。不能把四种能力可用写成此次产生了四份输出。

这里是四个独立历史请求，共同受 H=36 槽及资源预算约束。完成损失和费用是预声明的偏好单位 CU，不是四模态语义质量分数。确定成功的有限阶段模型中条件方差为零。本阶段不训练、不改变权重或旧质量结果，也未验证共同语义上下文或自然随机转移风险。

唯一实际科学作业为 1a2c350a1c0-49c7-196bc，authoritative succeeded、exit 0。原 QUALIFICATION.json 为 723,851 B，SHA256 863286b12741248769ab81accc9f4e8866d1fb003e91712760e4fa6fd1ffab88。以下数值均来自该原件、原运行回执和独立只读核验，没有重新运行模型或求解器。

## 实际服务与资源

原始硬预算为 4,726,272 dense MAC、28 neural calls、619 events、68,688 logical output bytes，owner 操作额度 80。服务按固定 KINDS=(text,image,speech,video) 记录进度。实际 36 槽全部是服务，没有 WAIT 或 TAIL。

最初六步依次为 text.initialize、speech.initialize、speech.readout、image.initialize、image.readout、text.readout；随后是十五组 text.advance/text.readout。每个模型只读取自己的已有授权输入。截止后，未服务的视频执行明确的零模型工作 stop，随后 close；终端偏好和清理费用仍计入声明目标。

| 过程 | 完成进度 | dense MAC | neural calls | events | logical output bytes |
| --- | ---: | ---: | ---: | ---: | ---: |
| 文字 | 32/32 | 1,294,336 | 16 | 79 | 16 |
| 图像 | 2/2 | 312,832 | 2 | 28 | 3,136 |
| 语音 | 2/2 | 925,696 | 2 | 64 | 16,384 |
| 视频 | 0/8 | 0 | 0 | 0 | 0 |
| 合计 | (32,2,2,0) | 2,532,864 | 20 | 171 | 19,536 |

剩余资源为 2,193,408 MAC、8 neural calls、448 events、49,152 bytes。它们恰是完整视频过程的报价，但剩余时间槽不足；本结果不允许据此免费追加生成。实际 owner 使用 76 次操作，未超过 80。文字输出为此次固定 16 字节过程；它不能被扩大为任意长度生成质量结论。

各次真实神经 root 进入前，都核对 controller 与被服务模型的两个 ticket 已处于同一 pending batch，余额和累计操作已经扣减。正常路径有 20 条这种独立 admission 观察，崩溃前 4 条，恢复后 16 条。逻辑输出字节、序列化 outbox 字节和存储空间分别报告。

## 原生计划、数值区间与费用

此次使用的宏求解器原二进制为 23,773,000 B，SHA256 cd732feaf4d8dc832e2da074b73c6af3ab1149eabea8a23882e2dfc8e47768c4。图有 37 层、2,478 状态、7,844 服务边和 2,415 TAIL 选项，共 10,259 条边。求解器只输出受约束的数值计划，AUTHORITY 始终为 DENY_ALL；执行权来自真实 owner 的逐步准入。

两个成功 setup 返回完全相同的原始输入和输出字节，各报告 2,313,211 个 completed_operations。选中策略的 generation 值区间为 [-0.29946342817202226,-0.2994634281720027]，认证 generation gap 为 1.9539925233402758e-14，达到原 1e-8 精度门。完整原始 F64 端点及其精确位表示保留在原件和独立审计中。

单位固定为 10^10 ticks/CU，成功 setup 的费用为基础 10,000,000 ticks 加实际 W，因此为 12,313,211 ticks。36 槽费用合计 555,315,754 ticks。终端借项为 5,002,000,000 ticks，其中视频未完成偏好 5,000,000,000、视频 stop 1,000,000、close 1,000,000。

这些整数费用属于已声明目标；物理预算只由 owner 扣一次。native 的工作单位不是全部 CPU 指令或宿主时间，哈希、载入、Python 和数据库操作不因 W 的定义而消失。当前区间针对 generation 图。本阶段没有运行包含 setup 的 27 策略完整对照，不能从该区间单独推断全目标相对基线优势、语义质量提升或延迟加速。

## 真正的崩溃与恢复

正常路径 A 和崩溃后恢复路径 B 使用同一冻结计划和模型。B 在最后一次 initialize，也就是槽 3 的 image.initialize 已经提交后、bridge 返回前，以 os._exit(74) 实际退出。数据库已经提交 slot=4、p=(1,1,2,0)，而进程内 bridge 仍是 slot=3 且 pending；没有在崩溃点另写 Tensor snapshot 来替代数据库恢复。

| 范围 | dense MAC | neural calls | events | logical output bytes |
| --- | ---: | ---: | ---: | ---: |
| 崩溃前已提交前缀 | 2,228,736 | 4 | 156 | 16,384 |
| 独立进程恢复后后缀 | 304,128 | 16 | 15 | 3,152 |
| 完整路径 | 2,532,864 | 20 | 171 | 19,536 |

恢复进程 PID 与退出进程不同。文字、图像、语音 PCM、语音有效长度、视频 context 这五份原始输入在新的输入目录里实际不存在。恢复只从共同数据库取当前提交状态，全部五成员的 epoch 在同一事务从 0 变为 1，原绑定、revision 和 state digest 在 fencing 时保持对应一致。恢复没有原始输入读取、没有再求解 native，也没有重新执行已经提交的神经前缀。

原资格实际比较了四份 payload、实际输出、模型状态与 RNG，正常/恢复结果 bitwise 一致，controller 的声明语义和账本亦一致。视频一致性指本次已经停止但从未初始化的视频 payload；它不是视频生成的对照。独立审阅核对了这些原始资格结果及其绑定，没有再次反序列化私人 Tensor 来冒充第二次科学比较。

两条完整路径总物理工作为 5,065,728 MAC、40 neural calls、342 events 和 39,072 logical output bytes。恢复没有免费消除崩溃前成本。

## 实际失败与尚未覆盖的分支

本次共启动三次 native：两次成功 setup，一次实际失败 setup。失败把请求首版本行变为预声明的非法值，原二进制真正启动并返回 1；stdout 为 0 B，stderr 为 256 B。它消耗一个 owner 操作，未产生模型或 raw 输入调用。失败路径的 numerical work 与成功效用 U 都保留为 null；不能将未知 W 当作零，也不能把失败当作未发生。

16 个 decoder 变异、一次实际 stale-frontier 拒绝，以及失败 owner 的 retry/restore 两次拒绝全部保留，共 19 项。拒绝前后没有额外模型/native 工作。失败 native 的逐调用 postcheck 标志仍为 false；运输层独立的原始与隔离输入前后全量 hash 检查通过。这两个事实分开保留。

原始标志为：

- execution_complete=true；
- core_functional_passed=true；
- tail_recovery_observed=false；
- coverage_complete=false；
- tail_recovery_coverage_missing=true。

所选 H36 路径从未进入 TAIL，因此实际崩溃发生在服务阶段。本阶段不能声称测试了 TAIL 中尚有 WAIT 时的崩溃恢复。下一步如要覆盖该分支，须另冻真实偏好/资源问题并由原生计划自然进入 TAIL；不得改本次计划表、偷偷延长时域或重写本次 false 结果。

## 执行环境、原件与隐私

本次使用已授权 ROG 隔离后备。新一轮正式路由核验显示私有 Colab 合同没有整树 cgroup 保证，且原二进制超过该合同的单件/总输入帽；没有把二进制拆进公开源码绕过准入，也没有把此作业写成 Colab 成功。

实际 affinity 为 [0,1]，CPU quota 为 200%，每进程 AS 上限 2 GiB；整树 cgroup 的 memory.max 在前后均读回 2,147,483,648 B。科学子树用时 13.712519341 秒，含归档运输用时 14.456571886 秒。原 240 秒整树/180 秒内部科学门未改变。独立 subreaper 确认 ECHILD 后才读取最终日志和归档，未把 AS 冒认总树内存保证。

独立审计逐字核对 57 科学源、72 包内来源、15 模型输入及 7 实际前置原件，共 22 输入；公共原 ZIP 有 119 成员，另外两个安全 operator sidecar 构成 121 个审阅文件。全部三个 ZIP 及输出分片都有原操作方 CRC/hash 记录；独立审阅再次核对三个原 ZIP hash/中央目录和所有已提取公共文件的 CRC/长度，没有解压私人状态或 Tensor。

私人 Tensor ZIP 有 6 成员，私人 state ZIP 有 62 成员。4,418,089 B 的原 state ZIP 原样留私有，再按输出合同产生 byte parts，重组 hash 相同；这不是入站绕限。原输入、权重、SQLite、私有状态与输出不进入公开 Git。原始 provider 秘密或 lease key 不加入公开归档。

实际保留 snapshot 共 975,589 B，尚未确认的序列化 emission 为 47,906 B，总 retained payload 1,023,495 B；该量不是数据库物理文件大小，也不是 19,536 个逻辑输出字节。系统没有收到外部 delivery acknowledgement，本阶段不宣称跨主机或外部消费者 exactly-once。

完整独审 INDEPENDENT_REVIEW_V1.json 的 SHA256 为 702887c8c246e8df7e89a7b9f9cc04cc1051eda66b6479fe100f993494b5bb19；ACTUAL_PUBLIC_AUDIT_V1.json 的 SHA256 为 de42a385ee668dc0fac05f9a9eaa0e1d1b88a16e0dabf5c7336c3b05048f8e05。其 727 项是对既有原件的一致性检查，不是新增科学案例。最初只读 inventory reader 的类型错误及修正原件同时保留，没有因此重跑模型。
